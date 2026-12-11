"""Meta Ad ORM Model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.meta_ad_campaign import MetaAdCampaign
    from app.models.meta_ad_set import MetaAdSet
    from app.models.telegram_channel import TelegramChannel


class MetaAd(Base):
    """Stores individual Meta Ads linked to parent Ad Sets & Campaigns and optional Ad-level channel mappings."""

    __tablename__ = "meta_ads"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    ad_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="Meta Ad ID from Graph API",
    )
    ad_account_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    ad_account_pk: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("meta_ad_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    campaign_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    campaign_pk: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("meta_ad_campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    adset_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    adset_pk: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("meta_ad_sets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    effective_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    creative_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    associated_channel_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Explicit Ad-level Telegram channel mapping (highest priority: Ad -> Ad Set -> Campaign)",
    )
    associated_invite_link: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )
    spend: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reach: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    frequency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inline_link_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outbound_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ctr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cpc: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cpm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    raw_actions: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    raw_conversions: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    raw_cost_per_action_type: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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

    campaign: Mapped["MetaAdCampaign"] = relationship(
        "MetaAdCampaign",
        back_populates="ads",
        lazy="selectin",
    )
    adset: Mapped["MetaAdSet"] = relationship(
        "MetaAdSet",
        back_populates="ads",
        lazy="selectin",
    )
    channel: Mapped[Optional["TelegramChannel"]] = relationship(
        "TelegramChannel",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<MetaAd(id={self.id}, ad_id='{self.ad_id}', adset_id='{self.adset_id}', name='{self.name}')>"
