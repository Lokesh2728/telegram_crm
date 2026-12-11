"""Telegram Member Event SQLAlchemy ORM model (append-only historical log)."""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class TelegramMemberEvent(Base):
    """Append-only historical log of Telegram channel membership events."""

    __tablename__ = "telegram_member_events"
    __table_args__ = (
        Index("ix_member_events_channel_time", "channel_id", "event_timestamp"),
        Index("ix_member_events_channel_user", "channel_id", "telegram_user_id"),
    )

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    channel_id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated TelegramChannel foreign key",
    )
    telegram_chat_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Telegram chat/channel ID (e.g. -100...)",
    )
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Member Telegram User ID",
    )
    event_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="Event type: approved, joined, left, removed, banned, rejoined",
    )
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Exact UTC timestamp when the event occurred",
    )
    admin_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
        comment="Admin Telegram User ID who approved/removed/banned (when available)",
    )
    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="bot_api_webhook",
        comment="Origin: bot_api_webhook, bot_api_polling, or telethon_mtproto",
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique key to prevent duplicate event insertion",
    )
    raw_payload: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Optional JSON metadata (invite link, old/new status)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
