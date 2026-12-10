"""Add Meta Ad Accounts, Ad Sets, Ads, Sync Logs, and hierarchical FK links.

Revision ID: 009_add_meta_hierarchy_and_sync
Revises: 008_add_meta_cpr_and_insights
Create Date: 2026-12-04 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "009_add_meta_hierarchy_and_sync"
down_revision: Union[str, None] = "008_add_meta_cpr_and_insights"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "meta_ad_accounts" not in existing_tables:
        op.create_table(
            "meta_ad_accounts",
            sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
            sa.Column("account_id", sa.String(length=64), nullable=False),
            sa.Column("raw_account_id", sa.String(length=64), nullable=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("account_status", sa.Integer(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD"),
            sa.Column("timezone_name", sa.String(length=64), nullable=True),
            sa.Column("timezone_offset_hours_utc", sa.Float(), nullable=True),
            sa.Column("amount_spent", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("balance", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("sync_status", sa.String(length=32), nullable=False, server_default="idle"),
            sa.Column("last_sync_error", sa.Text(), nullable=True),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("account_id", name="uq_meta_ad_account_id"),
        )
        op.create_index("ix_meta_ad_accounts_id", "meta_ad_accounts", ["id"])
        op.create_index("ix_meta_ad_accounts_account_id", "meta_ad_accounts", ["account_id"], unique=True)
        op.create_index("ix_meta_ad_accounts_raw_account_id", "meta_ad_accounts", ["raw_account_id"])

    existing_camp_cols = {c["name"] for c in inspector.get_columns("meta_ad_campaigns")}
    if "ad_account_pk" not in existing_camp_cols:
        op.add_column(
            "meta_ad_campaigns",
            sa.Column(
                "ad_account_pk",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                sa.ForeignKey("meta_ad_accounts.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.create_index("ix_meta_ad_campaigns_ad_account_pk", "meta_ad_campaigns", ["ad_account_pk"])
    if "effective_status" not in existing_camp_cols:
        op.add_column("meta_ad_campaigns", sa.Column("effective_status", sa.String(length=32), nullable=True))

    if "meta_ad_sets" not in existing_tables:
        op.create_table(
            "meta_ad_sets",
            sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
            sa.Column("adset_id", sa.String(length=64), nullable=False),
            sa.Column("ad_account_id", sa.String(length=64), nullable=False),
            sa.Column("ad_account_pk", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("meta_ad_accounts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("campaign_id", sa.String(length=64), nullable=False),
            sa.Column("campaign_pk", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("meta_ad_campaigns.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
            sa.Column("effective_status", sa.String(length=32), nullable=True),
            sa.Column("optimization_goal", sa.String(length=64), nullable=True),
            sa.Column("daily_budget", sa.Float(), nullable=True),
            sa.Column("lifetime_budget", sa.Float(), nullable=True),
            sa.Column("associated_channel_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("telegram_channels.id", ondelete="SET NULL"), nullable=True),
            sa.Column("associated_invite_link", sa.String(length=255), nullable=True),
            sa.Column("spend", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD"),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("reach", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("frequency", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("inline_link_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("outbound_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("ctr", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("cpc", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("cpm", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("raw_actions", sa.JSON(), nullable=True),
            sa.Column("raw_conversions", sa.JSON(), nullable=True),
            sa.Column("raw_cost_per_action_type", sa.JSON(), nullable=True),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("adset_id", name="uq_meta_adset_id"),
        )
        op.create_index("ix_meta_ad_sets_id", "meta_ad_sets", ["id"])
        op.create_index("ix_meta_ad_sets_adset_id", "meta_ad_sets", ["adset_id"], unique=True)
        op.create_index("ix_meta_ad_sets_ad_account_id", "meta_ad_sets", ["ad_account_id"])
        op.create_index("ix_meta_ad_sets_ad_account_pk", "meta_ad_sets", ["ad_account_pk"])
        op.create_index("ix_meta_ad_sets_campaign_id", "meta_ad_sets", ["campaign_id"])
        op.create_index("ix_meta_ad_sets_campaign_pk", "meta_ad_sets", ["campaign_pk"])
        op.create_index("ix_meta_ad_sets_associated_channel_id", "meta_ad_sets", ["associated_channel_id"])
        op.create_index("ix_meta_ad_sets_associated_invite_link", "meta_ad_sets", ["associated_invite_link"])

    if "meta_ads" not in existing_tables:
        op.create_table(
            "meta_ads",
            sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
            sa.Column("ad_id", sa.String(length=64), nullable=False),
            sa.Column("ad_account_id", sa.String(length=64), nullable=False),
            sa.Column("ad_account_pk", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("meta_ad_accounts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("campaign_id", sa.String(length=64), nullable=False),
            sa.Column("campaign_pk", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("meta_ad_campaigns.id", ondelete="CASCADE"), nullable=False),
            sa.Column("adset_id", sa.String(length=64), nullable=False),
            sa.Column("adset_pk", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("meta_ad_sets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
            sa.Column("effective_status", sa.String(length=32), nullable=True),
            sa.Column("creative_id", sa.String(length=64), nullable=True),
            sa.Column("associated_channel_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("telegram_channels.id", ondelete="SET NULL"), nullable=True),
            sa.Column("associated_invite_link", sa.String(length=255), nullable=True),
            sa.Column("spend", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD"),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("reach", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("frequency", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("inline_link_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("outbound_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("ctr", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("cpc", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("cpm", sa.Float(), nullable=False, server_default=sa.text("0.0")),
            sa.Column("raw_actions", sa.JSON(), nullable=True),
            sa.Column("raw_conversions", sa.JSON(), nullable=True),
            sa.Column("raw_cost_per_action_type", sa.JSON(), nullable=True),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("ad_id", name="uq_meta_ad_id"),
        )
        op.create_index("ix_meta_ads_id", "meta_ads", ["id"])
        op.create_index("ix_meta_ads_ad_id", "meta_ads", ["ad_id"], unique=True)
        op.create_index("ix_meta_ads_ad_account_id", "meta_ads", ["ad_account_id"])
        op.create_index("ix_meta_ads_ad_account_pk", "meta_ads", ["ad_account_pk"])
        op.create_index("ix_meta_ads_campaign_id", "meta_ads", ["campaign_id"])
        op.create_index("ix_meta_ads_campaign_pk", "meta_ads", ["campaign_pk"])
        op.create_index("ix_meta_ads_adset_id", "meta_ads", ["adset_id"])
        op.create_index("ix_meta_ads_adset_pk", "meta_ads", ["adset_pk"])
        op.create_index("ix_meta_ads_associated_channel_id", "meta_ads", ["associated_channel_id"])
        op.create_index("ix_meta_ads_associated_invite_link", "meta_ads", ["associated_invite_link"])

    if "meta_sync_logs" not in existing_tables:
        op.create_table(
            "meta_sync_logs",
            sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
            sa.Column("trigger_source", sa.String(length=32), nullable=False, server_default="manual"),
            sa.Column("ad_account_id", sa.String(length=64), nullable=True),
            sa.Column("accounts_discovered", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("accounts_synced", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("campaigns_synced", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("adsets_synced", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("ads_synced", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("errors_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("error_summary", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("duration_seconds", sa.Float(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_meta_sync_logs_id", "meta_sync_logs", ["id"])
        op.create_index("ix_meta_sync_logs_status", "meta_sync_logs", ["status"])


def downgrade() -> None:
    op.drop_table("meta_sync_logs")
    op.drop_table("meta_ads")
    op.drop_table("meta_ad_sets")
    op.drop_column("meta_ad_campaigns", "effective_status")
    op.drop_column("meta_ad_campaigns", "ad_account_pk")
    op.drop_table("meta_ad_accounts")
