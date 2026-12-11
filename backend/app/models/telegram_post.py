"""Telegram Post ORM Model (Phase 5)."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.telegram_channel import TelegramChannel


class TelegramPost(Base):
    """Stores channel message/post content, media metadata, and performance metrics."""

    __tablename__ = "telegram_posts"
    __table_args__ = (
        UniqueConstraint("channel_id", "telegram_message_id", name="uq_channel_post"),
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
    telegram_message_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Telegram MTProto message ID within the channel",
    )
    message_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Post caption or message body text",
    )
    media_type: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Media type: photo, video, document, audio, voice, poll, web_page",
    )
    media_mime_type: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        comment="MIME type of the media file",
    )
    media_file_size: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Size of media in bytes",
    )
    views_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="View count for broadcast channel posts",
    )
    forwards_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Number of times post was forwarded/shared",
    )
    replies_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Number of comments or replies on discussion group",
    )
    reactions_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Total reactions count (👍, ❤️, 🔥, etc.)",
    )
    reactions_breakdown: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Breakdown of reactions by emoji: {'👍': 10, '🔥': 5}",
    )
    post_author: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Author name or admin signature on post",
    )
    is_pinned: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if post is pinned in the channel",
    )
    edit_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last edited timestamp by channel admin",
    )
    posted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Publication timestamp",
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
        back_populates="posts",
    )

    def __repr__(self) -> str:
        return (
            f"<TelegramPost(id={self.id}, msg_id={self.telegram_message_id}, "
            f"views={self.views_count}, type={self.media_type})>"
        )

