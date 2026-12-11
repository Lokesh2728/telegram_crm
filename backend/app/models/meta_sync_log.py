"""Meta Sync Status Log ORM Model."""

from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MetaSyncLog(Base):
    """Tracks historical and active Meta Graph API synchronization runs across accounts and hierarchy levels."""

    __tablename__ = "meta_sync_logs"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="running",
        nullable=False,
        index=True,
        comment="running, completed, partial, failed",
    )
    trigger_source: Mapped[str] = mapped_column(
        String(32),
        default="manual",
        nullable=False,
        comment="manual, scheduler, api",
    )
    ad_account_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Target account ID if scoped, or NULL when syncing all accessible accounts",
    )
    accounts_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accounts_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    campaigns_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    adsets_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ads_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<MetaSyncLog(id={self.id}, status='{self.status}', accounts={self.accounts_synced}, "
            f"campaigns={self.campaigns_synced}, adsets={self.adsets_synced}, ads={self.ads_synced})>"
        )
