"""Meta Playground Snapshot ORM Model."""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MetaPlaygroundSnapshot(Base):
    """Stores saved dynamic attribution evaluations pairing a Meta campaign, Telegram channel, and date range."""

    __tablename__ = "meta_playground_snapshots"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="User-defined or auto-generated label for this saved calculation",
    )
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Optional annotation or notes for this snapshot",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Meta Campaign ID evaluated in playground",
    )
    campaign_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Meta Campaign name at evaluation time",
    )
    channel_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Selected Telegram Channel DB ID",
    )
    channel_title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Telegram Channel title at evaluation time",
    )
    date_start: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        comment="Evaluated start date (YYYY-MM-DD), null for All-Time",
    )
    date_end: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        comment="Evaluated end date (YYYY-MM-DD), null for All-Time",
    )
    is_live_data: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Whether evaluation pulled live date-bounded data",
    )
    currency: Mapped[str] = mapped_column(
        String(16),
        default="INR",
        nullable=False,
        comment="Ad account currency code",
    )

    # Meta campaign metrics at evaluation time
    total_spend: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_reach: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ctr_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cpc: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cpm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    primary_results: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    primary_result_label: Mapped[str] = mapped_column(String(128), default="Results", nullable=False)
    cost_per_result: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Telegram channel funnel metrics at evaluation time
    total_join_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_pending_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_approved_members: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_declined_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Calculated unit economics
    cost_per_pending_request: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_per_join: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_per_approved_member: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    click_to_join_rate_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<MetaPlaygroundSnapshot(id={self.id}, title='{self.title}', "
            f"campaign_id='{self.campaign_id}', spend={self.total_spend})>"
        )
