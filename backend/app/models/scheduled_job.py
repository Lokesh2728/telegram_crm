"""Scheduled Background Job ORM Model (Phase 8)."""

from datetime import datetime
from typing import Any, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class ScheduledJob(Base):
    """Tracks background automated task definitions, intervals, and execution logs."""

    __tablename__ = "scheduled_jobs"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    job_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique identifier for job: sync_join_requests, auto_approve_requests, sync_posts, sync_meta_ads",
    )
    job_type: Mapped[str] = mapped_column(
        String(32),
        default="interval",
        nullable=False,
        comment="Type: interval, cron, one_off",
    )
    interval_seconds: Mapped[int] = mapped_column(
        Integer,
        default=300,
        nullable=False,
        comment="Execution frequency in seconds (default 300 = 5 minutes)",
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="True if job is actively running on schedule",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="idle",
        nullable=False,
        comment="Current execution state: idle, running, failed, paused",
    )
    last_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent run",
    )
    next_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Scheduled timestamp for next run",
    )
    total_runs: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Lifetime successful or attempted runs",
    )
    total_failures: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Lifetime failed runs",
    )
    last_run_duration_seconds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Duration of last execution in seconds",
    )
    last_error: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message from most recent failure",
    )
    target_channel_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_channels.id", ondelete="SET NULL"),
        nullable=True,
        comment="Target channel ID if task is channel-specific",
    )
    parameters: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Job configuration parameters (e.g. {'auto_approve': true})",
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

    def __repr__(self) -> str:
        return (
            f"<ScheduledJob(id={self.id}, name='{self.job_name}', "
            f"interval={self.interval_seconds}s, enabled={self.is_enabled})>"
        )

