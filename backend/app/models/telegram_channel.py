"""Telegram Channel / Group SQLAlchemy ORM model (Phase 2)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.telegram_account import TelegramAccount
    from app.models.telegram_join_request import TelegramJoinRequest
    from app.models.telegram_post import TelegramPost


class TelegramChannel(Base):
    """Stores metadata, type, and administrator permissions for Telegram channels and groups."""

    __tablename__ = "telegram_channels"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    account_id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated TelegramAccount foreign key",
    )
    telegram_channel_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="MTProto peer channel/group ID",
    )
    access_hash: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Access hash for MTProto API operations",
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Display title of the channel or group",
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Public username handle without @, if public",
    )
    channel_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="broadcast",
        comment="Type: broadcast, supergroup, group",
    )
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="member",
        comment="User role: creator, administrator, member",
    )
    is_creator: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if the account is the creator / owner",
    )
    can_invite_users: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to invite users and manage join requests",
    )
    can_change_info: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to change channel metadata",
    )
    can_post_messages: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to post messages (broadcast channels)",
    )
    can_edit_messages: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to edit existing messages",
    )
    can_delete_messages: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to delete messages",
    )
    can_restrict_members: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to ban / restrict participants",
    )
    can_promote_members: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to promote other administrators",
    )
    can_manage_topics: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Permission to manage forum topics (supergroups)",
    )
    member_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Participant / subscriber count",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="True if account is currently still in this channel",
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
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent discovery sync",
    )

    # Relationships
    account: Mapped["TelegramAccount"] = relationship(
        "TelegramAccount",
        back_populates="channels",
    )
    join_requests: Mapped[list["TelegramJoinRequest"]] = relationship(
        "TelegramJoinRequest",
        back_populates="channel",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    posts: Mapped[list["TelegramPost"]] = relationship(
        "TelegramPost",
        back_populates="channel",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<TelegramChannel(id={self.id}, title='{self.title}', "
            f"type={self.channel_type}, role={self.role})>"
        )

