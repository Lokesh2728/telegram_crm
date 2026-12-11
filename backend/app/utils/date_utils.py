"""Date and timezone helpers (IST UTC+05:30 to UTC conversion)."""

from datetime import datetime, time, timedelta, timezone
from typing import Optional

IST = timezone(timedelta(hours=5, minutes=30))


def parse_ist_date_range(
    start_date: Optional[str],
    end_date: Optional[str],
) -> tuple[Optional[datetime], Optional[datetime]]:
    """Parse YYYY-MM-DD (or ISO) start/end strings in IST and return UTC-aware bounds.

    Returns (start_utc, end_utc) inclusive of the full IST calendar days.
    Returns (None, None) when both inputs are missing or empty.
    """
    if not start_date and not end_date:
        return None, None

    start_utc: Optional[datetime] = None
    end_utc: Optional[datetime] = None

    if start_date and start_date.strip():
        raw = start_date.strip()[:10]
        d = datetime.strptime(raw, "%Y-%m-%d").date()
        start_ist = datetime.combine(d, time(0, 0, 0), tzinfo=IST)
        start_utc = start_ist.astimezone(timezone.utc)

    if end_date and end_date.strip():
        raw = end_date.strip()[:10]
        d = datetime.strptime(raw, "%Y-%m-%d").date()
        end_ist = datetime.combine(d, time(23, 59, 59, 999999), tzinfo=IST)
        end_utc = end_ist.astimezone(timezone.utc)

    return start_utc, end_utc
