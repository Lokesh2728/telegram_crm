"""Security helpers for input sanitization and rate limiting."""

import time
from collections import defaultdict
from app.core.exceptions import TelegramRateLimitExceededError


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter per key (e.g. phone number or IP)."""

    def __init__(self, max_requests: int = 5, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._history: dict[str, list[float]] = defaultdict(list)

    def check_and_record(self, key: str) -> None:
        """Record an attempt and raise TelegramRateLimitExceededError if rate limit is exceeded."""
        now = time.time()
        timestamps = self._history[key]

        # Prune old timestamps
        cutoff = now - self.window_seconds
        self._history[key] = [t for t in timestamps if t > cutoff]

        if len(self._history[key]) >= self.max_requests:
            retry_after = int(self._history[key][0] + self.window_seconds - now) + 1
            raise TelegramRateLimitExceededError(
                f"Rate limit exceeded for this operation. Retry after {retry_after} seconds."
            )

        self._history[key].append(now)

    def reset(self, key: str) -> None:
        """Clear rate limit history for a specific key."""
        if key in self._history:
            del self._history[key]

