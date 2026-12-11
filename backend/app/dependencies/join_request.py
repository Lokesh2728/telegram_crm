"""Dependency injection for JoinRequestService."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db_session
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.services.join_request_service import JoinRequestService


def get_join_request_service(
    db: AsyncSession = Depends(get_db_session),
    client_manager: TelegramClientManager = Depends(get_telegram_client_manager),
) -> JoinRequestService:
    """Provide JoinRequestService with active database session and client manager."""
    return JoinRequestService(db_session=db, client_manager=client_manager)

