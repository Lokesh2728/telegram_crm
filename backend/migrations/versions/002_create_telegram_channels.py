"""Create telegram_channels table for Phase 2

Revision ID: 002_create_telegram_channels
Revises: 001_initial_telegram_accounts
Create Date: 2026-11-24 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "002_create_telegram_channels"
down_revision: Union[str, None] = "001_initial_telegram_accounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "telegram_channels",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("account_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_channel_id", sa.BigInteger(), nullable=False, comment="MTProto peer channel/group ID"),
        sa.Column("access_hash", sa.BigInteger(), nullable=True, comment="Access hash for MTProto API operations"),
        sa.Column("title", sa.String(length=255), nullable=False, comment="Display title"),
        sa.Column("username", sa.String(length=255), nullable=True, comment="Public username handle"),
        sa.Column("channel_type", sa.String(length=32), nullable=False, server_default="broadcast", comment="Type: broadcast, supergroup, group"),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="member", comment="Role: creator, administrator, member"),
        sa.Column("is_creator", sa.Boolean(), nullable=False, server_default=sa.text("0"), comment="Creator / owner flag"),
        sa.Column("can_invite_users", sa.Boolean(), nullable=False, server_default=sa.text("0"), comment="Permission to invite users / manage join requests"),
        sa.Column("can_change_info", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_post_messages", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_edit_messages", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_delete_messages", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_restrict_members", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_promote_members", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("can_manage_topics", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("member_count", sa.Integer(), nullable=True, comment="Member or subscriber count"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", "telegram_channel_id", name="uq_account_telegram_channel"),
    )
    op.create_index(op.f("ix_telegram_channels_id"), "telegram_channels", ["id"], unique=False)
    op.create_index(op.f("ix_telegram_channels_account_id"), "telegram_channels", ["account_id"], unique=False)
    op.create_index(op.f("ix_telegram_channels_telegram_channel_id"), "telegram_channels", ["telegram_channel_id"], unique=False)
    op.create_index(op.f("ix_telegram_channels_username"), "telegram_channels", ["username"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_telegram_channels_username"), table_name="telegram_channels")
    op.drop_index(op.f("ix_telegram_channels_telegram_channel_id"), table_name="telegram_channels")
    op.drop_index(op.f("ix_telegram_channels_account_id"), table_name="telegram_channels")
    op.drop_index(op.f("ix_telegram_channels_id"), table_name="telegram_channels")
    op.drop_table("telegram_channels")

