"""Initial migration creating telegram_accounts table

Revision ID: 001_initial_telegram_accounts
Revises: 
Create Date: 2026-11-24 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "001_initial_telegram_accounts"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "telegram_accounts",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=True, comment="Unique Telegram user ID assigned by MTProto"),
        sa.Column("phone_number", sa.String(length=32), nullable=False, comment="Normalized international phone number"),
        sa.Column("username", sa.String(length=255), nullable=True, comment="Telegram handle without @"),
        sa.Column("first_name", sa.String(length=255), nullable=True, comment="User first name"),
        sa.Column("last_name", sa.String(length=255), nullable=True, comment="User last name"),
        sa.Column("session_name", sa.String(length=255), nullable=True, comment="Reference identifier for persistent Telethon session file"),
        sa.Column("auth_status", sa.String(length=32), nullable=False, server_default="unauthenticated", comment="Status: unauthenticated, pending_otp, pending_2fa, authenticated, disconnected, logged_out"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1"), comment="Whether the account is currently marked active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column("last_connected_at", sa.DateTime(timezone=True), nullable=True, comment="Timestamp of most recent successful client connection"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_telegram_accounts_id"), "telegram_accounts", ["id"], unique=False)
    op.create_index(op.f("ix_telegram_accounts_phone_number"), "telegram_accounts", ["phone_number"], unique=True)
    op.create_index(op.f("ix_telegram_accounts_telegram_user_id"), "telegram_accounts", ["telegram_user_id"], unique=True)
    op.create_index(op.f("ix_telegram_accounts_username"), "telegram_accounts", ["username"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_telegram_accounts_username"), table_name="telegram_accounts")
    op.drop_index(op.f("ix_telegram_accounts_telegram_user_id"), table_name="telegram_accounts")
    op.drop_index(op.f("ix_telegram_accounts_phone_number"), table_name="telegram_accounts")
    op.drop_index(op.f("ix_telegram_accounts_id"), table_name="telegram_accounts")
    op.drop_table("telegram_accounts")

