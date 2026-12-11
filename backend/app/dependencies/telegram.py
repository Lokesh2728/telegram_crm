"""FastAPI dependency injection providers for Telegram services."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db_session
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.services.telegram_service import TelegramService


def get_telegram_service(
    db: AsyncSession = Depends(get_db_session),
    client_manager: TelegramClientManager = Depends(get_telegram_client_manager),
) -> TelegramService:
    """Dependency that instantiates TelegramService with active database session and client manager."""
    return TelegramService(db_session=db, client_manager=client_manager)

