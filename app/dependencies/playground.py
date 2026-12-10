"""FastAPI dependency for PlaygroundService."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.meta_ads_manager import MetaAdsManager, get_meta_ads_manager
from app.services.playground_service import PlaygroundService


def get_playground_service(
    db: AsyncSession = Depends(get_db_session),
    meta_manager: MetaAdsManager = Depends(get_meta_ads_manager),
) -> PlaygroundService:
    """Dependency provider for PlaygroundService."""
    return PlaygroundService(db_session=db, meta_manager=meta_manager)
