"""
Datetime utility functions for MusicChain application.
Centralized datetime handling to avoid import conflicts and provide consistent timezone handling.

Storage: timestamps are written as naive UTC in MariaDB/MySQL.
Calendar boundaries (scoreboard "today", daily stats): Europe/Berlin midnight converted to UTC.
"""

from __future__ import annotations

import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Optional, Union
from zoneinfo import ZoneInfo

# Application calendar timezone (CET/CEST with automatic DST).
BERLIN_TZ = ZoneInfo("Europe/Berlin")
APP_TIMEZONE = BERLIN_TZ
APP_TIMEZONE_NAME = "Europe/Berlin"


def configure_process_timezone() -> str:
    """
    Align OS process timezone with the application calendar timezone.
    Call once during app bootstrap (before scheduling / date.today() usage).
    """
    tz_name = os.environ.get("TZ", APP_TIMEZONE_NAME)
    os.environ["TZ"] = tz_name
    if hasattr(time, "tzset"):
        time.tzset()
    return tz_name


def now_berlin() -> datetime:
    """Current time as timezone-aware datetime in Europe/Berlin."""
    return datetime.now(BERLIN_TZ)


def today_berlin() -> date:
    """Current calendar date in Europe/Berlin."""
    return now_berlin().date()


def to_berlin(dt: Union[datetime, date]) -> datetime:
    """
    Convert a datetime or date to Europe/Berlin.

    Naive datetimes are treated as UTC (MariaDB storage convention).
    """
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return datetime.combine(dt, datetime.min.time(), tzinfo=BERLIN_TZ)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BERLIN_TZ)


def _calendar_date(value: Union[datetime, date, None] = None) -> date:
    if value is None:
        return today_berlin()
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return to_berlin(value).date()
    return today_berlin()


def berlin_day_bounds_naive(day: Union[datetime, date, None] = None) -> tuple[datetime, datetime]:
    """
    [start, end) for one Berlin calendar day, as naive UTC for SQL filters.
    """
    d = _calendar_date(day)
    local_start = datetime.combine(d, datetime.min.time(), tzinfo=BERLIN_TZ)
    local_end = local_start + timedelta(days=1)
    start_utc = local_start.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = local_end.astimezone(timezone.utc).replace(tzinfo=None)
    return start_utc, end_utc


def utc_now() -> datetime:
    """
    Get current UTC datetime with timezone info.

    Returns:
        datetime: Current UTC datetime with timezone awareness
    """
    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """
    Get current UTC datetime without timezone info (legacy compatibility).

    Returns:
        datetime: Current UTC datetime without timezone
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Normalize a datetime to naive UTC for legacy arithmetic/comparisons.

    MariaDB/SQLAlchemy may return aware values (e.g. last_daily_claim defaults)
    while older code paths still use utcnow() (naive). Mixing them raises TypeError.
    """
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def to_utc(dt: Union[datetime, date]) -> datetime:
    """
    Convert datetime to UTC timezone.

    Args:
        dt: datetime or date to convert

    Returns:
        datetime: UTC datetime with timezone info
    """
    if isinstance(dt, date) and not isinstance(dt, datetime):
        dt = datetime.combine(dt, datetime.min.time())

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def serialize_datetime(obj: Union[datetime, date]) -> str:
    """
    Serialize datetime/date to ISO format string.

    Args:
        obj: datetime or date object

    Returns:
        str: ISO formatted datetime string
    """
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError("Type not serializable")


def utc_timestamp() -> str:
    """
    Get current UTC timestamp as ISO string.

    Returns:
        str: Current UTC timestamp in ISO format
    """
    return utc_now().isoformat()


def days_ago(days: int) -> datetime:
    """
    Get datetime from specified days ago in UTC.

    Args:
        days: Number of days to go back

    Returns:
        datetime: UTC datetime from days ago
    """
    return utc_now() - timedelta(days=days)


def hours_ago(hours: int) -> datetime:
    """
    Get datetime from specified hours ago in UTC.

    Args:
        hours: Number of hours to go back

    Returns:
        datetime: UTC datetime from hours ago
    """
    return utc_now() - timedelta(hours=hours)


def minutes_ago(minutes: int) -> datetime:
    """
    Get datetime from specified minutes ago in UTC.

    Args:
        minutes: Number of minutes to go back

    Returns:
        datetime: UTC datetime from minutes ago
    """
    return utc_now() - timedelta(minutes=minutes)


def is_recent(dt: datetime, hours: int = 24) -> bool:
    """
    Check if datetime is within specified hours from now.

    Args:
        dt: datetime to check
        hours: Number of hours to consider as recent

    Returns:
        bool: True if datetime is within specified hours
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return utc_now() - dt < timedelta(hours=hours)


def start_of_day(dt: Union[datetime, date] = None) -> datetime:
    """
    Start of Berlin calendar day as timezone-aware UTC datetime.
    """
    start_naive, _ = berlin_day_bounds_naive(dt)
    return start_naive.replace(tzinfo=timezone.utc)


def start_of_day_naive(dt: Union[datetime, date] = None) -> datetime:
    """
    Start of Berlin calendar day as naive UTC (for MariaDB timestamp filters).
    """
    start, _ = berlin_day_bounds_naive(dt)
    return start


def parse_date(date_str: str) -> datetime:
    """
    Parse date string in YYYY-MM-DD format.

    Args:
        date_str: Date string in YYYY-MM-DD format

    Returns:
        datetime: Parsed datetime object
    """
    return datetime.strptime(date_str, '%Y-%m-%d')


def parse_iso_datetime(dt_str: str) -> datetime:
    """
    Parse ISO datetime string.

    Args:
        dt_str: ISO datetime string

    Returns:
        datetime: Parsed datetime object
    """
    return datetime.fromisoformat(dt_str)


def datetime_min() -> datetime:
    """
    Get minimum datetime value.

    Returns:
        datetime: Minimum datetime value
    """
    return datetime.min


def from_timestamp(timestamp: Union[int, float]) -> datetime:
    """
    Convert timestamp to datetime.

    Args:
        timestamp: Unix timestamp

    Returns:
        datetime: Datetime object from timestamp
    """
    return datetime.fromtimestamp(timestamp)


def utc_from_timestamp(timestamp: Union[int, float]) -> datetime:
    """
    Convert timestamp to UTC datetime.

    Args:
        timestamp: Unix timestamp

    Returns:
        datetime: UTC datetime object from timestamp
    """
    return datetime.utcfromtimestamp(timestamp)
