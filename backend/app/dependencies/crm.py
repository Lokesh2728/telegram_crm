"""FastAPI dependency for CrmService (Phase 7)."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.services.crm_service import CrmService


def get_crm_service(
    db: AsyncSession = Depends(get_db_session),
    client_manager: TelegramClientManager = Depends(get_telegram_client_manager),
) -> CrmService:
    """Dependency provider for CrmService."""
    return CrmService(db_session=db, client_manager=client_manager)

