"""Database repositories for data persistence layer."""

from app.repositories.telegram_repository import TelegramRepository
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.join_request_repository import TelegramJoinRequestRepository

__all__ = [
    "TelegramRepository",
    "TelegramChannelRepository",
    "TelegramJoinRequestRepository",
]

