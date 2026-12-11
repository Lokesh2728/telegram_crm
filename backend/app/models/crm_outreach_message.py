"""CRM Outreach Message ORM Model (Phase 7)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.crm_contact import CrmContact
    from app.models.telegram_account import TelegramAccount


class CrmOutreachMessage(Base):
    """Stores outreach messages sent directly to contacts via Telegram MTProto."""

    __tablename__ = "crm_outreach_messages"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    contact_id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated CRM Contact ID",
    )
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Recipient Telegram MTProto User ID",
    )
    sent_by_account_id: Mapped[Optional[int]] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        ForeignKey("telegram_accounts.id", ondelete="SET NULL"),
        nullable=True,
        comment="Sender Telegram account ID",
    )
    message_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Direct message content sent to recipient",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="sent",
        nullable=False,
        comment="Message delivery status: sent, failed, delivered",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if delivery failed",
    )
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    contact: Mapped["CrmContact"] = relationship(
        "CrmContact",
        back_populates="outreach_messages",
    )

    def __repr__(self) -> str:
        return (
            f"<CrmOutreachMessage(id={self.id}, recipient={self.telegram_user_id}, "
            f"status='{self.status}')>"
        )

