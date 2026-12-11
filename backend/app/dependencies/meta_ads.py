"""FastAPI dependency for MetaAdsService (Phase 6)."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.meta_ads_manager import MetaAdsManager, get_meta_ads_manager
from app.services.meta_ads_service import MetaAdsService


def get_meta_ads_service(
    db: AsyncSession = Depends(get_db_session),
    meta_manager: MetaAdsManager = Depends(get_meta_ads_manager),
) -> MetaAdsService:
    """Dependency provider for MetaAdsService."""
    return MetaAdsService(db_session=db, meta_manager=meta_manager)

