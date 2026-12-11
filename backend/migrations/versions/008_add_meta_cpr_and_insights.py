"""Add Meta insights breakdown and custom CPR rule columns

Revision ID: 008_add_meta_cpr_and_insights
Revises: 007_create_scheduled_jobs
Create Date: 2026-12-02 15:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "008_add_meta_cpr_and_insights"
down_revision: Union[str, None] = "007_create_scheduled_jobs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("meta_ad_campaigns", sa.Column("reach", sa.Integer(), nullable=False, server_default=sa.text("0")))
    op.add_column("meta_ad_campaigns", sa.Column("frequency", sa.Float(), nullable=False, server_default=sa.text("0.0")))
    op.add_column("meta_ad_campaigns", sa.Column("inline_link_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")))
    op.add_column("meta_ad_campaigns", sa.Column("outbound_clicks", sa.Integer(), nullable=False, server_default=sa.text("0")))
    op.add_column("meta_ad_campaigns", sa.Column("ctr", sa.Float(), nullable=False, server_default=sa.text("0.0")))
    op.add_column("meta_ad_campaigns", sa.Column("raw_actions", sa.JSON(), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("raw_conversions", sa.JSON(), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("raw_cost_per_action_type", sa.JSON(), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("result_mode", sa.String(length=32), nullable=False, server_default="auto"))
    op.add_column("meta_ad_campaigns", sa.Column("result_event_name", sa.String(length=128), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("result_formula_events", sa.JSON(), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("manual_results_count", sa.Integer(), nullable=True))
    op.add_column("meta_ad_campaigns", sa.Column("manual_result_label", sa.String(length=64), nullable=True))


def downgrade() -> None:
    for col in [
        "manual_result_label",
        "manual_results_count",
        "result_formula_events",
        "result_event_name",
        "result_mode",
        "raw_cost_per_action_type",
        "raw_conversions",
        "raw_actions",
        "ctr",
        "outbound_clicks",
        "inline_link_clicks",
        "frequency",
        "reach",
    ]:
        op.drop_column("meta_ad_campaigns", col)
