"""Custom exceptions for Telegram operations and API error handling."""

from typing import Any, Optional


class TelegramAppException(Exception):
    """Base class for all application-level Telegram exceptions."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "TELEGRAM_ERROR",
        data: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.data = data or {}


class TelegramConfigurationError(TelegramAppException):
    """Raised when Telegram API credentials or configurations are missing."""

    def __init__(self, message: str = "Telegram API ID and Hash must be configured.") -> None:
        super().__init__(
            message=message,
            status_code=500,
            error_code="CONFIGURATION_ERROR",
        )


class TelegramInvalidPhoneError(TelegramAppException):
    """Raised when an invalid phone number format is provided."""

    def __init__(self, message: str = "Invalid phone number format. Include country code (e.g. +1234567890).") -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_PHONE_NUMBER",
        )


class TelegramOTPInvalidError(TelegramAppException):
    """Raised when an invalid OTP verification code is provided."""

    def __init__(self, message: str = "Invalid verification code.") -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_OTP",
        )


class TelegramOTPExpiredError(TelegramAppException):
    """Raised when the OTP verification code has expired."""

    def __init__(self, message: str = "Verification code has expired. Please request a new code.") -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="EXPIRED_OTP",
        )


class TelegramTwoFactorRequiredError(TelegramAppException):
    """Raised when 2FA password verification is required to complete authentication."""

    def __init__(
        self,
        message: str = "Two-factor authentication (2FA) is enabled on this account. Password required.",
        hint: Optional[str] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=200,  # Return 200 with structured 2FA flag for clean client handling
            error_code="TWO_FACTOR_REQUIRED",
            data={"two_factor_required": True, "password_hint": hint},
        )


class TelegramInvalidPasswordError(TelegramAppException):
    """Raised when the provided 2FA password is incorrect."""

    def __init__(self, message: str = "Invalid two-factor authentication password.") -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_2FA_PASSWORD",
        )


class TelegramFloodWaitError(TelegramAppException):
    """Raised when Telegram rate limits an action (FloodWait)."""

    def __init__(self, seconds: int, message: Optional[str] = None) -> None:
        msg = message or f"Telegram rate limit exceeded. Please retry after {seconds} seconds."
        super().__init__(
            message=msg,
            status_code=429,
            error_code="FLOOD_WAIT",
            data={"retry_after_seconds": seconds},
        )
        self.seconds = seconds


class TelegramConcurrentLoginError(TelegramAppException):
    """Raised when an authentication process is already in progress for this phone number."""

    def __init__(self, message: str = "An authentication request is already in progress for this phone number.") -> None:
        super().__init__(
            message=message,
            status_code=409,
            error_code="CONCURRENT_LOGIN_CONFLICT",
        )


class TelegramAlreadyAuthenticatedError(TelegramAppException):
    """Raised when the phone number is already actively authenticated."""

    def __init__(self, message: str = "Account is already authenticated and active.") -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="ALREADY_AUTHENTICATED",
        )


class TelegramSessionExpiredError(TelegramAppException):
    """Raised when an existing session is invalid or revoked by Telegram."""

    def __init__(self, message: str = "Telegram session has expired or was revoked. Please log in again.") -> None:
        super().__init__(
            message=message,
            status_code=401,
            error_code="SESSION_EXPIRED",
        )


class TelegramAccountNotFoundError(TelegramAppException):
    """Raised when the requested Telegram account does not exist in local records."""

    def __init__(self, message: str = "Telegram account not found.") -> None:
        super().__init__(
            message=message,
            status_code=404,
            error_code="ACCOUNT_NOT_FOUND",
        )


class TelegramClientUnavailableError(TelegramAppException):
    """Raised when Telethon client cannot reach Telegram servers."""

    def __init__(self, message: str = "Unable to connect to Telegram servers. Check network connectivity.") -> None:
        super().__init__(
            message=message,
            status_code=503,
            error_code="TELEGRAM_UNAVAILABLE",
        )


class TelegramRateLimitExceededError(TelegramAppException):
    """Raised when application-level rate limit for an operation is exceeded."""

    def __init__(self, message: str = "Rate limit exceeded. Please wait before retrying.") -> None:
        super().__init__(
            message=message,
            status_code=429,
            error_code="RATE_LIMIT_EXCEEDED",
        )

