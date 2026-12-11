"""Meta Ad Account ORM Model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.meta_ad_campaign import MetaAdCampaign


class MetaAdAccount(Base):
    """Stores accessible Meta Ad Accounts discovered via /me/adaccounts and tracks sync state."""

    __tablename__ = "meta_ad_accounts"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    account_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="Normalized Meta Ad Account ID (e.g. act_1649184795618582)",
    )
    raw_account_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Numeric Meta Ad Account ID without act_ prefix",
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Ad Account display name",
    )
    account_status: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Meta account_status code (1=ACTIVE, 2=DISABLED, 3=UNSETTLED, etc.)",
    )
    currency: Mapped[str] = mapped_column(
        String(16),
        default="USD",
        nullable=False,
        comment="Configured account currency code",
    )
    timezone_name: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Ad account timezone (e.g. Asia/Kolkata)",
    )
    timezone_offset_hours_utc: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Timezone UTC offset in hours",
    )
    amount_spent: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Lifetime account spend in major currency units",
    )
    balance: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        comment="Current account balance in major currency units",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether this account is active in automated discovery sync",
    )
    sync_status: Mapped[str] = mapped_column(
        String(32),
        default="idle",
        nullable=False,
        comment="Last sync state: idle, syncing, success, failed",
    )
    last_sync_error: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message from most recent failed sync if any",
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of last successful Meta hierarchy sync",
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

    campaigns: Mapped[list["MetaAdCampaign"]] = relationship(
        "MetaAdCampaign",
        back_populates="ad_account",
    )

    def __repr__(self) -> str:
        return f"<MetaAdAccount(id={self.id}, account_id='{self.account_id}', name='{self.name}', sync_status='{self.sync_status}')>"
