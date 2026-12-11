"""Website Visitor SQLAlchemy ORM model for Meta CAPI identity matching."""

from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class WebsiteVisitor(Base):
    """Stores website landing page Meta tracking identifiers without fabricating matches."""

    __tablename__ = "website_visitors"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "mysql"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    visitor_token: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    fbclid: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    fbc: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    fbp: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    client_ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    client_user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    email_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    phone_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    invite_link: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    telegram_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
