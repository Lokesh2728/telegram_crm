"""Create meta_ad_campaigns table for Phase 6

Revision ID: 005_create_meta_attribution
Revises: 004_create_posts
Create Date: 2026-11-24 19:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "005_create_meta_attribution"
down_revision: Union[str, None] = "004_create_posts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "meta_ad_campaigns",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("ad_account_id", sa.String(length=64), nullable=False, comment="Meta Ad Account ID"),
        sa.Column("campaign_id", sa.String(length=64), nullable=False, comment="Meta Campaign ID"),
        sa.Column("name", sa.String(length=255), nullable=False, comment="Marketing campaign name"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE", comment="Campaign status"),
        sa.Column("objective", sa.String(length=64), nullable=True, comment="Campaign objective"),
        sa.Column("associated_channel_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_channels.id", ondelete="SET NULL"), nullable=True),
        sa.Column("associated_invite_link", sa.String(length=255), nullable=True, comment="Telegram campaign invite link"),
        sa.Column("spend", sa.Float(), nullable=False, server_default=sa.text("0.0"), comment="Ad spend"),
        sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD", comment="Currency"),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="Impressions"),
        sa.Column("clicks", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="Clicks"),
        sa.Column("cpc", sa.Float(), nullable=False, server_default=sa.text("0.0"), comment="Cost per click"),
        sa.Column("cpm", sa.Float(), nullable=False, server_default=sa.text("0.0"), comment="Cost per thousand"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", name="uq_meta_campaign_id"),
    )
    op.create_index(op.f("ix_meta_ad_campaigns_id"), "meta_ad_campaigns", ["id"], unique=False)
    op.create_index(op.f("ix_meta_ad_campaigns_ad_account_id"), "meta_ad_campaigns", ["ad_account_id"], unique=False)
    op.create_index(op.f("ix_meta_ad_campaigns_campaign_id"), "meta_ad_campaigns", ["campaign_id"], unique=True)
    op.create_index(op.f("ix_meta_ad_campaigns_associated_channel_id"), "meta_ad_campaigns", ["associated_channel_id"], unique=False)
    op.create_index(op.f("ix_meta_ad_campaigns_associated_invite_link"), "meta_ad_campaigns", ["associated_invite_link"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_meta_ad_campaigns_associated_invite_link"), table_name="meta_ad_campaigns")
    op.drop_index(op.f("ix_meta_ad_campaigns_associated_channel_id"), table_name="meta_ad_campaigns")
    op.drop_index(op.f("ix_meta_ad_campaigns_campaign_id"), table_name="meta_ad_campaigns")
    op.drop_index(op.f("ix_meta_ad_campaigns_ad_account_id"), table_name="meta_ad_campaigns")
    op.drop_index(op.f("ix_meta_ad_campaigns_id"), table_name="meta_ad_campaigns")
    op.drop_table("meta_ad_campaigns")

