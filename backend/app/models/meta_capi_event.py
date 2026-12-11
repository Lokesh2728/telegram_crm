"""Meta CAPI Event SQLAlchemy ORM model."""

from datetime import datetime
from typing import Any, Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MetaCapiEvent(Base):
    """Tracks Meta Conversions API (CAPI) delivery for confirmed TelegramJoined events."""

    __tablename__ = "meta_capi_events"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    telegram_event_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_member_events.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
        index=True,
        comment="Optional reference to TelegramMemberEvent",
    )
    join_request_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_join_requests.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
        index=True,
        comment="Unique reference to TelegramJoinRequest",
    )
    event_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="TelegramJoinRequest",
    )
    event_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    dataset_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        index=True,
        comment="pending, processing, sent, failed, unmatched",
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    meta_response: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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
