"""Meta Ad Campaign ORM Model (Phase 6)."""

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
    from app.models.meta_ad import MetaAd
    from app.models.meta_ad_account import MetaAdAccount
    from app.models.meta_ad_set import MetaAdSet
    from app.models.telegram_channel import TelegramChannel


class MetaAdCampaign(Base):
    """Stores Meta Ads marketing campaigns, performance metrics, and linked Telegram invite links."""

    __tablename__ = "meta_ad_campaigns"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    ad_account_pk: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("meta_ad_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Foreign key to meta_ad_accounts.id",
    )
    ad_account_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Meta Ad Account ID (e.g. act_123456789)",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="Meta Campaign ID from Graph API",
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Marketing campaign name",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="ACTIVE",
        comment="Campaign status: ACTIVE, PAUSED, ARCHIVED, DELETED",
    )
    effective_status: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        comment="Meta effective_status from Graph API",
    )
    objective: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Campaign objective: OUTCOME_TRAFFIC, OUTCOME_LEADS, etc.",
    )
    associated_channel_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Linked Telegram Channel ID for attribution tracking",
    )
    associated_invite_link: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Specific Telegram campaign invite link (e.g. https://t.me/+AbCdEfGhIjK)",
    )
    spend: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Total ad spend amount in account currency",
    )
    currency: Mapped[str] = mapped_column(
        String(16),
        default="USD",
        nullable=False,
        comment="Ad account currency code",
    )
    impressions: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Total ad impressions",
    )
    clicks: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Total link clicks",
    )
    cpc: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Cost per click",
    )
    cpm: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Cost per 1,000 impressions",
    )
    reach: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Total unique users reached",
    )
    frequency: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Average impressions per person",
    )
    inline_link_clicks: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Inline link clicks",
    )
    outbound_clicks: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Outbound link clicks",
    )
    ctr: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Click-through rate percentage",
    )
    raw_actions: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw Meta actions breakdown JSON",
    )
    raw_conversions: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw Meta conversions breakdown JSON",
    )
    raw_cost_per_action_type: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw Meta cost_per_action_type breakdown JSON",
    )
    result_mode: Mapped[str] = mapped_column(
        String(32),
        default="auto",
        nullable=False,
        comment="Primary result calculation mode: auto, meta_event, telegram_metric, manual, formula",
    )
    result_event_name: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        comment="Selected Meta action/conversion key or Telegram metric key",
    )
    result_formula_events: Mapped[Optional[list[str]]] = mapped_column(
        JSON,
        nullable=True,
        comment="List of Meta/Telegram event keys summed in formula mode",
    )
    manual_results_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Manually entered custom results count for CPR calculation",
    )
    manual_result_label: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Custom human-readable label for primary result metric",
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent sync from Meta Graph API",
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
    ad_account: Mapped[Optional["MetaAdAccount"]] = relationship(
        "MetaAdAccount",
        back_populates="campaigns",
        lazy="selectin",
    )
    adsets: Mapped[list["MetaAdSet"]] = relationship(
        "MetaAdSet",
        back_populates="campaign",
        cascade="all, delete-orphan",
    )
    ads: Mapped[list["MetaAd"]] = relationship(
        "MetaAd",
        back_populates="campaign",
        cascade="all, delete-orphan",
    )
    channel: Mapped[Optional["TelegramChannel"]] = relationship(
        "TelegramChannel",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<MetaAdCampaign(id={self.id}, campaign_id='{self.campaign_id}', "
            f"name='{self.name}', spend={self.spend} {self.currency})>"
        )

