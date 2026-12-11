"""Service for managing Scheduled Jobs and Background Automation (Phase 8)."""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.scheduler_manager import SchedulerManager, get_scheduler_manager
from app.models.scheduled_job import ScheduledJob
from app.repositories.scheduled_job_repository import ScheduledJobRepository
from app.schemas.scheduler import (
    CreateOrUpdateJobRequest,
    JobTriggerResponse,
    ScheduledJobItem,
    ScheduledJobListResponse,
)

logger = get_logger(__name__)


def _map_job_to_item(job: ScheduledJob) -> ScheduledJobItem:
    """Helper to convert ORM model to Pydantic schema."""
    from datetime import timezone
    last_run = job.last_run_at
    if last_run and last_run.tzinfo is None:
        last_run = last_run.replace(tzinfo=timezone.utc)
    next_run = job.next_run_at
    if next_run and next_run.tzinfo is None:
        next_run = next_run.replace(tzinfo=timezone.utc)
    created = job.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)

    return ScheduledJobItem(
        id=job.id,
        job_name=job.job_name,
        job_type=job.job_type,
        interval_seconds=job.interval_seconds,
        is_enabled=job.is_enabled,
        status=job.status,
        last_run_at=last_run,
        next_run_at=next_run,
        total_runs=job.total_runs,
        total_failures=job.total_failures,
        last_run_duration_seconds=job.last_run_duration_seconds,
        last_error=job.last_error,
        target_channel_id=job.target_channel_id,
        parameters=job.parameters,
        created_at=created,
    )


class SchedulerService:
    """Orchestrates job registration, pausing/resuming, and manual triggering."""

    def __init__(
        self,
        db_session: AsyncSession,
        scheduler_manager: Optional[SchedulerManager] = None,
    ) -> None:
        self.session = db_session
        self.repo = ScheduledJobRepository(db_session)
        self.manager = scheduler_manager or get_scheduler_manager()

    async def list_jobs(self) -> ScheduledJobListResponse:
        """Fetch all registered scheduled jobs."""
        jobs = await self.repo.get_all_jobs()
        return ScheduledJobListResponse(
            total=len(jobs),
            items=[_map_job_to_item(j) for j in jobs],
        )

    async def upsert_job(self, data: CreateOrUpdateJobRequest) -> ScheduledJobItem:
        """Create or update a scheduled background job."""
        job = await self.repo.upsert_job(
            job_name=data.job_name,
            interval_seconds=data.interval_seconds,
            is_enabled=data.is_enabled,
            job_type=data.job_type,
            target_channel_id=data.target_channel_id,
            parameters=data.parameters,
        )
        return _map_job_to_item(job)

    async def toggle_job(self, job_name: str, enabled: bool) -> ScheduledJobItem:
        """Enable or pause a background job."""
        job = await self.repo.set_enabled(job_name, enabled)
        if not job:
            raise TelegramAppException(
                f"Scheduled job '{job_name}' not found.",
                status_code=404,
                error_code="JOB_NOT_FOUND",
            )
        return _map_job_to_item(job)

    async def trigger_job_now(self, job_name: str) -> JobTriggerResponse:
        """Immediately trigger execution of a background job."""
        result = await self.manager.execute_job(job_name)
        success = result["success"]
        duration = result["duration_seconds"]
        err = result.get("error")

        msg = (
            f"Job '{job_name}' executed successfully in {duration}s."
            if success
            else f"Job '{job_name}' failed after {duration}s: {err}"
        )

        return JobTriggerResponse(
            job_name=job_name,
            success=success,
            duration_seconds=duration,
            message=msg,
        )

