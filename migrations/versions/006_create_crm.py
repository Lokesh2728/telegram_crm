"""Create crm_contacts and crm_outreach_messages tables for Phase 7

Revision ID: 006_create_crm
Revises: 005_create_meta_attribution
Create Date: 2026-11-24 20:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "006_create_crm"
down_revision: Union[str, None] = "005_create_meta_attribution"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crm_contacts",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False, comment="Telegram MTProto User ID"),
        sa.Column("first_name", sa.String(length=255), nullable=False, comment="Contact first name"),
        sa.Column("last_name", sa.String(length=255), nullable=True, comment="Contact last name"),
        sa.Column("username", sa.String(length=255), nullable=True, comment="Telegram username"),
        sa.Column("phone_number", sa.String(length=64), nullable=True, comment="Phone number"),
        sa.Column("bio", sa.Text(), nullable=True, comment="Bio text"),
        sa.Column("is_premium", sa.Boolean(), nullable=False, server_default=sa.text("0"), comment="Telegram Premium"),
        sa.Column("lifecycle_stage", sa.String(length=32), nullable=False, server_default="lead", comment="Lifecycle stage"),
        sa.Column("tags", sa.JSON(), nullable=True, comment="Array of tags"),
        sa.Column("notes", sa.Text(), nullable=True, comment="CRM notes"),
        sa.Column("first_source_link", sa.String(length=255), nullable=True, comment="First campaign link"),
        sa.Column("associated_channel_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_channels.id", ondelete="SET NULL"), nullable=True),
        sa.Column("last_contacted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("telegram_user_id", name="uq_crm_contact_user_id"),
    )
    op.create_index(op.f("ix_crm_contacts_id"), "crm_contacts", ["id"], unique=False)
    op.create_index(op.f("ix_crm_contacts_telegram_user_id"), "crm_contacts", ["telegram_user_id"], unique=True)
    op.create_index(op.f("ix_crm_contacts_username"), "crm_contacts", ["username"], unique=False)
    op.create_index(op.f("ix_crm_contacts_lifecycle_stage"), "crm_contacts", ["lifecycle_stage"], unique=False)
    op.create_index(op.f("ix_crm_contacts_first_source_link"), "crm_contacts", ["first_source_link"], unique=False)

    op.create_table(
        "crm_outreach_messages",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("contact_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("crm_contacts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False, comment="Recipient User ID"),
        sa.Column("sent_by_account_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_accounts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("message_text", sa.Text(), nullable=False, comment="Direct message text"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="sent", comment="Status: sent, failed"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_crm_outreach_messages_id"), "crm_outreach_messages", ["id"], unique=False)
    op.create_index(op.f("ix_crm_outreach_messages_contact_id"), "crm_outreach_messages", ["contact_id"], unique=False)
    op.create_index(op.f("ix_crm_outreach_messages_telegram_user_id"), "crm_outreach_messages", ["telegram_user_id"], unique=False)


def downgrade() -> None:
    op.drop_table("crm_outreach_messages")
    op.drop_table("crm_contacts")

