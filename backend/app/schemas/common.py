"""Standardized API response wrappers."""

from typing import Generic, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Standard success API response schema."""

    success: bool = Field(default=True, description="Indicates request success")
    message: str = Field(description="User-friendly status or outcome message")
    data: Optional[T] = Field(default=None, description="Payload data")


class ApiErrorResponse(BaseModel):
    """Standard error API response schema."""

    success: bool = Field(default=False, description="Always false for errors")
    message: str = Field(description="Descriptive error message")
    error_code: str = Field(description="Machine-readable error classification code")
    detail: Optional[dict] = Field(default=None, description="Optional diagnostic details or hints")

