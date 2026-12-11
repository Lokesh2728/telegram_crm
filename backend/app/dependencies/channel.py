"""Dependency injection for ChannelService."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db_session
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.services.channel_service import ChannelService


def get_channel_service(
    db: AsyncSession = Depends(get_db_session),
    client_manager: TelegramClientManager = Depends(get_telegram_client_manager),
) -> ChannelService:
    """Provide ChannelService with active database session and client manager."""
    return ChannelService(db_session=db, client_manager=client_manager)

