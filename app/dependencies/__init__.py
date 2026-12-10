"""Dependencies package."""

from app.dependencies.telegram import get_telegram_service
from app.dependencies.channel import get_channel_service
from app.dependencies.join_request import get_join_request_service

__all__ = [
    "get_telegram_service",
    "get_channel_service",
    "get_join_request_service",
]

