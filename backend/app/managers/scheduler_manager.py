"""Scheduler Manager implementing non-blocking native background loops (Phase 8)."""

import asyncio
from datetime import datetime, timezone
import time
from typing import Any, Callable, Coroutine, Optional
from app.core.database import async_session_factory
from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.repositories.scheduled_job_repository import ScheduledJobRepository

logger = get_logger(__name__)


class SchedulerManager:
    """Manages periodic execution of background jobs without external queue dependencies."""

    def __init__(self) -> None:
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._handlers: dict[str, Callable[..., Coroutine[Any, Any, Any]]] = {}

    def register_handler(
        self, job_name: str, handler: Callable[..., Coroutine[Any, Any, Any]]
    ) -> None:
        """Register an async handler callable for a specific job name."""
        self._handlers[job_name] = handler
        logger.info("Registered background job handler for '%s'", job_name)

    async def execute_job(self, job_name: str) -> dict[str, Any]:
        """Execute a job handler directly and log its metrics in the database."""
        handler = self._handlers.get(job_name)
        if not handler:
            raise TelegramAppException(
                f"No handler registered for job '{job_name}'.",
                status_code=404,
                error_code="JOB_HANDLER_NOT_FOUND",
            )

        start_time = time.monotonic()
        error_msg: Optional[str] = None
        success = False

        try:
            logger.info("Executing scheduled job '%s'...", job_name)
            await handler()
            success = True
        except Exception as e:
            error_msg = str(e)
            logger.error("Job '%s' failed during execution: %s", job_name, e)
        finally:
            duration = round(time.monotonic() - start_time, 3)

        # Update job database records
        try:
            async with async_session_factory() as session:
                repo = ScheduledJobRepository(session)
                if success:
                    await repo.record_run_success(job_name, duration)
                else:
                    await repo.record_run_failure(job_name, error_msg or "Unknown error", duration)
                await session.commit()
        except Exception as db_err:
            logger.warning("Could not record job metrics in database: %s", db_err)

        return {
            "job_name": job_name,
            "success": success,
            "duration_seconds": duration,
            "error": error_msg,
        }

    async def _loop(self) -> None:
        """Main non-blocking scheduler loop."""
        logger.info("Background scheduler loop started.")
        while self._running:
            try:
                # Query jobs from database
                async with async_session_factory() as session:
                    repo = ScheduledJobRepository(session)
                    jobs = await repo.get_all_jobs()

                now = datetime.now(timezone.utc)
                for job in jobs:
                    if not job.is_enabled:
                        continue
                    if job.job_name not in self._handlers:
                        continue

                    # Check if interval elapsed
                    should_run = False
                    if job.last_run_at is None:
                        should_run = True
                    else:
                        last_run = job.last_run_at
                        if last_run.tzinfo is not None:
                            elapsed = (now - last_run).total_seconds()
                        else:
                            elapsed = (now.replace(tzinfo=None) - last_run).total_seconds()
                        if elapsed >= job.interval_seconds:
                            should_run = True

                    if should_run:
                        asyncio.create_task(self.execute_job(job.job_name))

            except Exception as e:
                logger.error("Error in scheduler main loop: %s", e)

            # Sleep 15 seconds between checks
            await asyncio.sleep(15)

    def start(self) -> None:
        """Start the background scheduler."""
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._loop())
            logger.info("Scheduler task created.")

    async def stop(self) -> None:
        """Gracefully stop the background scheduler."""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            logger.info("Scheduler stopped successfully.")


_scheduler_manager: Optional[SchedulerManager] = None


def get_scheduler_manager() -> SchedulerManager:
    """Return the global SchedulerManager singleton."""
    global _scheduler_manager
    if _scheduler_manager is None:
        _scheduler_manager = SchedulerManager()
    return _scheduler_manager

