"""Telegram Account SQLAlchemy ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.telegram_channel import TelegramChannel


class TelegramAccount(Base):
    """Stores metadata and authentication status for connected Telegram accounts.
    
    Session credentials (auth keys) are never stored in this table; only the
    session identifier / file reference is persisted.
    """

    __tablename__ = "telegram_accounts"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    telegram_user_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        unique=True,
        index=True,
        nullable=True,
        comment="Unique Telegram user ID assigned by MTProto",
    )
    phone_number: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False,
        comment="Normalized international phone number (e.g. +1234567890)",
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Telegram handle without @",
    )
    first_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="User first name",
    )
    last_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="User last name",
    )
    session_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Reference identifier for the persistent Telethon session file",
    )
    auth_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unauthenticated",
        comment="Status: unauthenticated, pending_otp, pending_2fa, authenticated, disconnected, logged_out",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the account is currently marked active",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    last_connected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent successful client connection",
    )

    # Relationship to discovered channels
    channels: Mapped[list["TelegramChannel"]] = relationship(
        "TelegramChannel",
        back_populates="account",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<TelegramAccount(id={self.id}, phone={self.phone_number}, "
            f"user_id={self.telegram_user_id}, status={self.auth_status})>"
        )

