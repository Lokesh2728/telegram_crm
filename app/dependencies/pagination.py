"""Global pagination query parameters and dependency."""

from typing import Optional
from fastapi import Query
from pydantic import BaseModel, Field


class PaginationParams(BaseModel):
    """Normalized pagination parameters for service and repository queries."""

    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page (default: 20, max: 100)")

    @property
    def offset(self) -> int:
        """Calculate zero-based database query offset."""
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """Alias for page_size for database queries."""
        return self.page_size


def get_pagination(
    page: int = Query(1, ge=1, description="Page number (1-indexed, default: 1)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (default: 20, dynamic: 10, 20, 50, 100)"),
    skip: Optional[int] = Query(None, ge=0, description="Legacy pagination offset (overrides page if provided)"),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Legacy items limit (overrides page_size if provided)"),
) -> PaginationParams:
    """Dependency that extracts and normalizes pagination parameters.

    Supports both modern `page` / `page_size` and legacy `skip` / `limit`.
    Defaults to 20 items per page and allows dynamic selection up to 100.
    """
    effective_page_size = limit if limit is not None else page_size
    if skip is not None:
        effective_page = (skip // effective_page_size) + 1
    else:
        effective_page = page

    return PaginationParams(page=effective_page, page_size=effective_page_size)

