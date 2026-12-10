"""Create telegram_posts table for Phase 5

Revision ID: 004_create_posts
Revises: 003_create_join_requests
Create Date: 2026-11-24 19:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "004_create_posts"
down_revision: Union[str, None] = "003_create_join_requests"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "telegram_posts",
        sa.Column("id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), autoincrement=True, nullable=False),
        sa.Column("channel_id", sa.BigInteger().with_variant(sa.BigInteger(), "mysql"), sa.ForeignKey("telegram_channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_message_id", sa.BigInteger(), nullable=False, comment="Telegram MTProto message ID within the channel"),
        sa.Column("message_text", sa.Text(), nullable=True, comment="Post caption or message body text"),
        sa.Column("media_type", sa.String(length=64), nullable=True, comment="Media type: photo, video, document, audio, poll"),
        sa.Column("media_mime_type", sa.String(length=128), nullable=True, comment="MIME type of the media file"),
        sa.Column("media_file_size", sa.BigInteger(), nullable=True, comment="Size of media in bytes"),
        sa.Column("views_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="View count for broadcast channel posts"),
        sa.Column("forwards_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="Number of times post was forwarded"),
        sa.Column("replies_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="Comments or replies count"),
        sa.Column("reactions_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="Total reactions count"),
        sa.Column("reactions_breakdown", sa.JSON(), nullable=True, comment="Emoji reactions breakdown"),
        sa.Column("post_author", sa.String(length=255), nullable=True, comment="Author or signature"),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("0"), comment="True if pinned"),
        sa.Column("edit_date", sa.DateTime(timezone=True), nullable=True, comment="Last edited timestamp"),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=False, comment="Publication timestamp"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("channel_id", "telegram_message_id", name="uq_channel_post"),
    )
    op.create_index(op.f("ix_telegram_posts_id"), "telegram_posts", ["id"], unique=False)
    op.create_index(op.f("ix_telegram_posts_channel_id"), "telegram_posts", ["channel_id"], unique=False)
    op.create_index(op.f("ix_telegram_posts_telegram_message_id"), "telegram_posts", ["telegram_message_id"], unique=False)
    op.create_index(op.f("ix_telegram_posts_media_type"), "telegram_posts", ["media_type"], unique=False)
    op.create_index(op.f("ix_telegram_posts_posted_at"), "telegram_posts", ["posted_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_telegram_posts_posted_at"), table_name="telegram_posts")
    op.drop_index(op.f("ix_telegram_posts_media_type"), table_name="telegram_posts")
    op.drop_index(op.f("ix_telegram_posts_telegram_message_id"), table_name="telegram_posts")
    op.drop_index(op.f("ix_telegram_posts_channel_id"), table_name="telegram_posts")
    op.drop_index(op.f("ix_telegram_posts_id"), table_name="telegram_posts")
    op.drop_table("telegram_posts")

