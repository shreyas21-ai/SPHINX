"""
SPHINX Timezone Management Module.
Standardizes on Indian Standard Time (IST, UTC+05:30, Asia/Kolkata) for all
business-day calculations, appointment scheduling, and security monitoring,
while maintaining UTC-naive timestamps in database storage.
"""

from __future__ import annotations
from datetime import datetime, date, time, timedelta, timezone
from typing import Optional, Tuple

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo('Asia/Kolkata')
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30))

UTC = timezone.utc
IST_OFFSET = timedelta(hours=5, minutes=30)
DEFAULT_WORK_START_HOUR = 7   # 07:00 IST
DEFAULT_WORK_END_HOUR = 20    # 20:00 IST


def utcnow_naive() -> datetime:
    """
    Returns current UTC datetime as a naive datetime object.
    Replaces deprecated datetime.utcnow() for Python 3.12+ compatibility.
    """
    return datetime.now(UTC).replace(tzinfo=None)


def get_ist_now() -> datetime:
    """Returns the current timezone-aware datetime in IST."""
    return datetime.now(IST)


def get_ist_today() -> date:
    """Returns the current date in Indian Standard Time."""
    return get_ist_now().date()


def get_ist_day_bounds_utc(target_date: Optional[date] = None) -> Tuple[datetime, datetime]:
    """
    Returns (start_utc_naive, end_utc_naive) representing the full IST calendar day
    converted to naive UTC datetimes suitable for database range queries.
    
    Example for target_date = 2026-10-22:
      00:00:00 IST = 2026-10-21 18:30:00 UTC
      23:59:59.999999 IST = 2026-10-22 18:29:59.999999 UTC
    """
    if target_date is None:
        target_date = get_ist_today()

    start_ist = datetime.combine(target_date, time.min)
    end_ist = datetime.combine(target_date, time.max)

    start_utc_naive = start_ist - IST_OFFSET
    end_utc_naive = end_ist - IST_OFFSET

    return start_utc_naive, end_utc_naive


def to_ist(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Converts a datetime to timezone-aware IST.
    If naive, assumes it represents UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt_aware = dt.replace(tzinfo=UTC)
    else:
        dt_aware = dt.astimezone(UTC)
    return dt_aware.astimezone(IST)


def to_utc_naive(dt: Optional[datetime], assume_ist: bool = True) -> Optional[datetime]:
    """
    Converts a datetime to naive UTC suitable for database storage.
    If naive and assume_ist is True, treats the input as local IST.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        if assume_ist:
            return dt - IST_OFFSET
        return dt
    return dt.astimezone(UTC).replace(tzinfo=None)


def is_off_hours_ist(
    dt: Optional[datetime],
    work_start_hour: int = DEFAULT_WORK_START_HOUR,
    work_end_hour: int = DEFAULT_WORK_END_HOUR
) -> bool:
    """
    Evaluates whether a given datetime falls outside normal working hours in IST.
    Working hours: work_start_hour (inclusive) to work_end_hour (exclusive).
    Off-hours: hour < work_start_hour OR hour >= work_end_hour in IST.
    
    dt is treated as UTC if naive.
    """
    if dt is None:
        return False
    dt_ist = to_ist(dt)
    h = dt_ist.hour
    return h < work_start_hour or h >= work_end_hour


def format_iso_utc(dt: Optional[datetime]) -> Optional[str]:
    """
    Serializes a datetime as an ISO 8601 UTC string ending in 'Z'.
    Assumes naive datetimes represent UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.isoformat() + 'Z'
    utc_dt = dt.astimezone(UTC)
    return utc_dt.replace(tzinfo=None).isoformat() + 'Z'


def format_iso_ist(dt: Optional[datetime]) -> Optional[str]:
    """
    Serializes a datetime as an ISO 8601 IST string with '+05:30'.
    Assumes naive datetimes represent UTC.
    """
    if dt is None:
        return None
    ist_dt = to_ist(dt)
    return ist_dt.isoformat()

