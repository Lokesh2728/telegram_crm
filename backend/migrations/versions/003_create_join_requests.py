"""Create telegram_join_requests table for Phase 3

Revision ID: 003_create_telegram_join_requests
Revises: 002_create_telegram_channels
Create Date: 2026-11-24 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "003_create_join_requests"
down_revision: Union[str, None] = "002_create_telegram_channels"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "telegram_join_requests",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("channel_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False, comment="Requester Telegram User ID"),
        sa.Column("first_name", sa.String(length=255), nullable=False, comment="Requester first name"),
        sa.Column("last_name", sa.String(length=255), nullable=True, comment="Requester last name"),
        sa.Column("username", sa.String(length=255), nullable=True, comment="Requester Telegram username without @"),
        sa.Column("phone_number", sa.String(length=64), nullable=True, comment="Requester phone number"),
        sa.Column("bio", sa.Text(), nullable=True, comment="Requester bio / about text"),
        sa.Column("is_bot", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_premium", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("invite_link", sa.String(length=255), nullable=True, comment="Invite link URL"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending", comment="pending, approved, declined"),
        sa.Column("approved_by", sa.BigInteger(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("channel_id", "telegram_user_id", name="uq_channel_requester"),
    )
    op.create_index(op.f("ix_telegram_join_requests_id"), "telegram_join_requests", ["id"], unique=False)
    op.create_index(op.f("ix_telegram_join_requests_channel_id"), "telegram_join_requests", ["channel_id"], unique=False)
    op.create_index(op.f("ix_telegram_join_requests_telegram_user_id"), "telegram_join_requests", ["telegram_user_id"], unique=False)
    op.create_index(op.f("ix_telegram_join_requests_username"), "telegram_join_requests", ["username"], unique=False)
    op.create_index(op.f("ix_telegram_join_requests_status"), "telegram_join_requests", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_telegram_join_requests_status"), table_name="telegram_join_requests")
    op.drop_index(op.f("ix_telegram_join_requests_username"), table_name="telegram_join_requests")
    op.drop_index(op.f("ix_telegram_join_requests_telegram_user_id"), table_name="telegram_join_requests")
    op.drop_index(op.f("ix_telegram_join_requests_channel_id"), table_name="telegram_join_requests")
    op.drop_index(op.f("ix_telegram_join_requests_id"), table_name="telegram_join_requests")
    op.drop_table("telegram_join_requests")
