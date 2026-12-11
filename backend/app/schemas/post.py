"""Pydantic schemas for Telegram Channel Posts & Analytics (Phase 5)."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field

from app.schemas.pagination import BasePaginatedResponse


class PostItem(BaseModel):
    """Schema representing an individual channel post."""

    id: int = Field(description="Internal post database ID")
    channel_id: int = Field(description="Channel database ID")
    telegram_message_id: int = Field(description="Telegram MTProto message ID")
    message_text: Optional[str] = Field(None, description="Post text or caption")
    media_type: Optional[str] = Field(None, description="Type: photo, video, document, audio, poll, etc.")
    media_mime_type: Optional[str] = Field(None, description="Media MIME type")
    media_file_size: Optional[int] = Field(None, description="File size in bytes")
    views_count: int = Field(0, description="Post view count")
    forwards_count: int = Field(0, description="Forwards or shares count")
    replies_count: int = Field(0, description="Replies or comments count")
    reactions_count: int = Field(0, description="Total reactions count")
    reactions_breakdown: Optional[dict[str, int]] = Field(None, description="Emoji reactions breakdown")
    post_author: Optional[str] = Field(None, description="Author or admin signature")
    is_pinned: bool = Field(False, description="Whether the post is pinned")
    edit_date: Optional[datetime] = Field(None, description="Timestamp when post was edited")
    posted_at: datetime = Field(description="Timestamp when post was published")
    created_at: datetime = Field(description="Record creation timestamp")


class PostListResponse(BasePaginatedResponse[PostItem]):
    """Dynamically paginated list of channel posts."""


class PostSyncData(BaseModel):
    """Result of post synchronization."""

    channel_id: int = Field(description="Internal channel database ID")
    channel_title: str = Field(description="Channel display title")
    synced_count: int = Field(description="Number of posts synchronized")
    posts: list[PostItem] = Field(description="List of synchronized posts")


class ChannelPostStatsData(BaseModel):
    """Aggregate engagement and analytics summary for a channel."""

    channel_id: int = Field(description="Internal channel database ID")
    channel_title: str = Field(description="Channel title")
    total_posts: int = Field(description="Total posts recorded in database")
    total_views: int = Field(description="Total views across all posts")
    total_forwards: int = Field(description="Total forwards across all posts")
    total_reactions: int = Field(description="Total reactions across all posts")
    avg_views_per_post: float = Field(description="Average views per post")

