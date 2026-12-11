"""FastAPI dependency for SchedulerService (Phase 8)."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.scheduler_manager import SchedulerManager, get_scheduler_manager
from app.services.scheduler_service import SchedulerService


def get_scheduler_service(
    db: AsyncSession = Depends(get_db_session),
    scheduler_manager: SchedulerManager = Depends(get_scheduler_manager),
) -> SchedulerService:
    """Dependency provider for SchedulerService."""
    return SchedulerService(db_session=db, scheduler_manager=scheduler_manager)

