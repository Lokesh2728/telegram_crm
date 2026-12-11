"""Managers package for client and session orchestration."""

from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager

__all__ = ["TelegramClientManager", "get_telegram_client_manager"]

