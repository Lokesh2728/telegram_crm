"""Campaign-to-Invite-Link Mapping ORM model (Dashboard V2)."""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class CampaignInviteLinkMapping(Base):
    """Stores persistent & historical Meta Campaign -> Telegram Invite Link mappings."""

    __tablename__ = "campaign_invite_link_mappings"
    __table_args__ = (
        Index("ix_v2_mapping_campaign_status", "campaign_id", "status"),
        Index("ix_v2_mapping_channel_link", "channel_id", "invite_link"),
    )

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    ad_account_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Meta Ad Account ID (e.g. act_123456)",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Meta Campaign ID",
    )
    channel_id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Internal TelegramChannel ID",
    )
    invite_link: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Telegram invite link URL",
    )
    invite_link_title: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Invite link label/title",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        index=True,
        comment="active or unmapped",
    )
    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    valid_to: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
