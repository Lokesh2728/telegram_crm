"""Global pagination schemas and response models."""

import math
from typing import Generic, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Metadata describing the pagination state."""

    total: int = Field(description="Total count of matching records across all pages")
    page: int = Field(default=1, description="Current page number (1-indexed)")
    page_size: int = Field(default=20, description="Number of items per page")
    total_pages: int = Field(default=1, description="Total number of available pages")
    has_next: bool = Field(default=False, description="True if a subsequent page exists")
    has_prev: bool = Field(default=False, description="True if a previous page exists")
    skip: int = Field(default=0, description="Offset count for backward compatibility")
    limit: int = Field(default=20, description="Items limit for backward compatibility")


class BasePaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated payload wrapper.

    Maintains total, skip, limit, and items for full backward compatibility
    while exposing page, page_size, total_pages, has_next, and has_prev.
    """

    total: int = Field(description="Total matching items across all pages")
    page: int = Field(default=1, description="Current page number (1-indexed)")
    page_size: int = Field(default=20, description="Items per page")
    total_pages: int = Field(default=1, description="Total pages available")
    has_next: bool = Field(default=False, description="True if next page exists")
    has_prev: bool = Field(default=False, description="True if previous page exists")
    skip: int = Field(default=0, description="Pagination offset for backward compatibility")
    limit: int = Field(default=20, description="Items per page for backward compatibility")
    items: list[T] = Field(default_factory=list, description="List of items on current page")


def build_pagination_meta(total: int, page: int, page_size: int) -> PaginationMeta:
    """Construct a PaginationMeta instance with computed page boundaries."""
    effective_page_size = max(1, page_size)
    total_pages = math.ceil(total / effective_page_size) if total > 0 else 1
    effective_page = max(1, page)
    offset = (effective_page - 1) * effective_page_size

    return PaginationMeta(
        total=total,
        page=effective_page,
        page_size=effective_page_size,
        total_pages=total_pages,
        has_next=effective_page < total_pages,
        has_prev=effective_page > 1,
        skip=offset,
        limit=effective_page_size,
    )

