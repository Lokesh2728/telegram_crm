"""CRM Contact ORM Model (Phase 7)."""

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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.crm_outreach_message import CrmOutreachMessage
    from app.models.telegram_channel import TelegramChannel


class CrmContact(Base):
    """Stores unified CRM contact profiles, lifecycle stages, notes, and marketing tags."""

    __tablename__ = "crm_contacts"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        unique=True,
        index=True,
        comment="Telegram MTProto User ID",
    )
    first_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Contact first name",
    )
    last_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Contact last name",
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Telegram handle without @",
    )
    phone_number: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Phone number if shared or known",
    )
    bio: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Telegram profile bio or about text",
    )
    is_premium: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if contact has Telegram Premium",
    )
    lifecycle_stage: Mapped[str] = mapped_column(
        String(32),
        default="lead",
        nullable=False,
        index=True,
        comment="Lifecycle stage: lead, join_requested, member, vip, unsubscribed, churned",
    )
    tags: Mapped[Optional[list[str]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Array of marketing tags: ['gold_lead', 'meta_c1']",
    )
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Internal sales or CRM agent notes",
    )
    first_source_link: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Ad campaign invite link where user first originated",
    )
    associated_channel_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Primary associated Telegram channel",
    )
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent outreach message sent",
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
    channel: Mapped[Optional["TelegramChannel"]] = relationship(
        "TelegramChannel",
        lazy="selectin",
    )
    outreach_messages: Mapped[list["CrmOutreachMessage"]] = relationship(
        "CrmOutreachMessage",
        back_populates="contact",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<CrmContact(id={self.id}, user_id={self.telegram_user_id}, "
            f"name='{self.first_name}', stage='{self.lifecycle_stage}')>"
        )

