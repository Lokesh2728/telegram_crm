"""Telegram Channel Daily Stats SQLAlchemy ORM model."""

from datetime import date, datetime
from typing import Optional
from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class TelegramChannelDailyStat(Base):
    """Stores daily joined, left, and total followers from Telegram Broadcast Stats."""

    __tablename__ = "telegram_channel_daily_stats"
    __table_args__ = (
        UniqueConstraint("channel_id", "date_utc", name="uq_channel_daily_stat_date"),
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
    )
    date_utc: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )
    joined_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    left_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_followers: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    views_per_post: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    shares_per_post: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notifications_enabled_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
