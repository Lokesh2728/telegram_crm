"""Create scheduled_jobs table for Phase 8

Revision ID: 007_create_scheduled_jobs
Revises: 006_create_crm
Create Date: 2026-11-24 20:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "007_create_scheduled_jobs"
down_revision: Union[str, None] = "006_create_crm"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scheduled_jobs",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("job_name", sa.String(length=64), nullable=False, comment="Job name"),
        sa.Column("job_type", sa.String(length=32), nullable=False, server_default="interval"),
        sa.Column("interval_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="idle"),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_failures", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_run_duration_seconds", sa.Float(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("target_channel_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_channels.id", ondelete="SET NULL"), nullable=True),
        sa.Column("parameters", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_name", name="uq_scheduled_job_name"),
    )
    op.create_index(op.f("ix_scheduled_jobs_id"), "scheduled_jobs", ["id"], unique=False)
    op.create_index(op.f("ix_scheduled_jobs_job_name"), "scheduled_jobs", ["job_name"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_scheduled_jobs_job_name"), table_name="scheduled_jobs")
    op.drop_index(op.f("ix_scheduled_jobs_id"), table_name="scheduled_jobs")
    op.drop_table("scheduled_jobs")

