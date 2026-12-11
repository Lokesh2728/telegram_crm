"""Application configuration management using pydantic-settings."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load environment variables from .env file into os.environ
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application Information
    APP_NAME: str = "Telegram Channel Manager"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000

    # Telegram MTProto Credentials
    TELEGRAM_API_ID: int = Field(
        default=0,
        description="Telegram API ID from my.telegram.org",
        validation_alias="TELEGRAM_API_ID",
    )
    TELEGRAM_API_HASH: str = Field(
        default="",
        description="Telegram API Hash from my.telegram.org",
        validation_alias="TELEGRAM_API_HASH",
    )

    # Database Configuration
    DATABASE_URL: str = Field(
        default="mysql+asyncmy://root:password@localhost:3306/telegram_crm",
        description="Async SQLAlchemy database connection string",
    )
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Telethon Session Storage
    SESSION_STORAGE_DIR: str = Field(
        default="sessions",
        description="Path to store persistent Telethon session files",
    )

    # Logging and Monitoring
    LOG_LEVEL: str = "INFO"

    # Rate Limiting
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 5

    # Meta Ads Graph API Configuration
    META_ACCESS_TOKEN: Optional[str] = Field(
        default=None,
        description="Meta Graph API access token with ads_read permission",
    )
    META_AD_ACCOUNT_ID: Optional[str] = Field(
        default=None,
        description="Meta Ad Account ID (e.g. act_1649184795618582)",
    )
    META_GRAPH_VERSION: str = "v23.0"

    # Meta Conversions API (CAPI)
    META_CAPI_ENABLED: bool = Field(
        default=False,
        description="Enable sending TelegramJoined events to Meta Conversions API",
    )
    META_CAPI_DATASET_ID: Optional[str] = Field(
        default=None,
        description="Meta Dataset / Pixel ID for CAPI",
    )
    META_CAPI_ACCESS_TOKEN: Optional[str] = Field(
        default=None,
        description="Meta CAPI Access Token (never logged or exposed)",
    )
    META_CAPI_TEST_EVENT_CODE: Optional[str] = Field(
        default=None,
        description="Optional Meta Events Manager test_event_code (leave unset in production)",
    )

    # Telegram Bot API (for chat_member & chat_join_request updates)
    TELEGRAM_BOT_TOKEN: Optional[str] = Field(
        default=None,
        description="Telegram Bot API token for webhook/polling membership events",
    )
    TELEGRAM_BOT_WEBHOOK_SECRET: Optional[str] = Field(
        default=None,
        description="Optional secret token for verifying X-Telegram-Bot-Api-Secret-Token",
    )
    TELEGRAM_BOT_POLLING_ENABLED: bool = Field(
        default=False,
        description="Enable background Bot API getUpdates polling when token is set",
    )

    @field_validator("TELEGRAM_API_ID", mode="before")
    @classmethod
    def parse_api_id(cls, v: object) -> int:
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return 0
            try:
                return int(v)
            except ValueError:
                return 0
        if isinstance(v, int):
            return v
        return 0

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def is_testing(self) -> bool:
        return self.APP_ENV.lower() == "testing"

    def get_session_dir_path(self) -> Path:
        """Resolve and ensure session storage directory exists."""
        session_path = Path(self.SESSION_STORAGE_DIR)
        if not session_path.is_absolute():
            # Resolve relative to project root (directory containing app/)
            project_root = Path(__file__).resolve().parent.parent.parent
            session_path = project_root / session_path
        session_path.mkdir(parents=True, exist_ok=True)
        # Attempt secure permissions on POSIX systems
        if os.name == "posix":
            try:
                os.chmod(session_path, 0o700)
            except OSError:
                pass
        return session_path


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

