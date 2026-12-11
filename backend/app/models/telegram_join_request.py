"""Telegram Join Request SQLAlchemy ORM model (Phase 3)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.telegram_channel import TelegramChannel


class TelegramJoinRequest(Base):
    """Stores requester profiles and pending join requests for Telegram channels/groups."""

    __tablename__ = "telegram_join_requests"
    __table_args__ = (
        UniqueConstraint("channel_id", "telegram_user_id", name="uq_channel_requester"),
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
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Requester Telegram User ID",
    )
    first_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Requester first name",
    )
    last_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Requester last name",
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Requester Telegram username without @",
    )
    phone_number: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Requester phone number if shared",
    )
    bio: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Requester bio or about text",
    )
    is_bot: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if the requester is an automated bot",
    )
    is_premium: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if requester has Telegram Premium",
    )
    invite_link: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Invite link or campaign source URL used to request entry",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="Status: pending, approved, declined",
    )
    approved_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Admin Telegram ID who approved the request",
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timestamp when requester clicked join and submitted request",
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

    # Relationships
    channel: Mapped["TelegramChannel"] = relationship(
        "TelegramChannel",
        back_populates="join_requests",
    )

    def __repr__(self) -> str:
        return (
            f"<TelegramJoinRequest(id={self.id}, user_id={self.telegram_user_id}, "
            f"name='{self.first_name}', status='{self.status}')>"
        )

