"""FastAPI dependency for PostService (Phase 5)."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.services.post_service import PostService


def get_post_service(
    db: AsyncSession = Depends(get_db_session),
    client_manager: TelegramClientManager = Depends(get_telegram_client_manager),
) -> PostService:
    """Dependency provider for PostService."""
    return PostService(db_session=db, client_manager=client_manager)

