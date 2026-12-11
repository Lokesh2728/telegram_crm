"""Repository for ScheduledJob database operations (Phase 8)."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.scheduled_job import ScheduledJob
from app.core.logging import get_logger

logger = get_logger(__name__)


class ScheduledJobRepository:
    """Handles CRUD queries and execution metrics updates for background tasks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_name(self, job_name: str) -> Optional[ScheduledJob]:
        """Fetch job configuration by name."""
        stmt = select(ScheduledJob).where(ScheduledJob.job_name == job_name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all_jobs(self) -> list[ScheduledJob]:
        """Fetch all scheduled jobs."""
        stmt = select(ScheduledJob).order_by(ScheduledJob.id.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def upsert_job(
        self,
        job_name: str,
        interval_seconds: int = 300,
        is_enabled: bool = True,
        job_type: str = "interval",
        target_channel_id: Optional[int] = None,
        parameters: Optional[dict[str, Any]] = None,
    ) -> ScheduledJob:
        """Create or update a scheduled job record."""
        job = await self.get_by_name(job_name)

        if job is None:
            job = ScheduledJob(
                job_name=job_name,
                interval_seconds=interval_seconds,
                is_enabled=is_enabled,
                job_type=job_type,
                target_channel_id=target_channel_id,
                parameters=parameters,
            )
            self.session.add(job)
            await self.session.flush()
            await self.session.refresh(job)
        else:
            job.interval_seconds = interval_seconds
            job.is_enabled = is_enabled
            job.job_type = job_type
            if target_channel_id is not None:
                job.target_channel_id = target_channel_id
            if parameters is not None:
                job.parameters = parameters
            await self.session.flush()
            await self.session.refresh(job)

        return job

    async def set_enabled(self, job_name: str, enabled: bool) -> Optional[ScheduledJob]:
        """Enable or pause a background job."""
        job = await self.get_by_name(job_name)
        if job:
            job.is_enabled = enabled
            job.status = "idle" if enabled else "paused"
            await self.session.flush()
            await self.session.refresh(job)
        return job

    async def record_run_success(
        self, job_name: str, duration_seconds: float
    ) -> Optional[ScheduledJob]:
        """Record successful completion of a job run."""
        job = await self.get_by_name(job_name)
        now = datetime.now(timezone.utc)
        if job:
            job.status = "idle"
            job.last_run_at = now
            job.total_runs += 1
            job.last_run_duration_seconds = duration_seconds
            job.last_error = None
            await self.session.flush()
            await self.session.refresh(job)
        return job

    async def record_run_failure(
        self, job_name: str, error_msg: str, duration_seconds: float = 0.0
    ) -> Optional[ScheduledJob]:
        """Record failed execution of a job run."""
        job = await self.get_by_name(job_name)
        now = datetime.now(timezone.utc)
        if job:
            job.status = "failed"
            job.last_run_at = now
            job.total_failures += 1
            job.last_run_duration_seconds = duration_seconds
            job.last_error = error_msg
            await self.session.flush()
            await self.session.refresh(job)
        return job

