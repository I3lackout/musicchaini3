"""Short-lived in-process caches for expensive dashboard aggregates."""

from __future__ import annotations

import copy
import time
from typing import Any, Dict, Optional

_DEFAULT_TTL = 300


class _TTLBucket:
    __slots__ = ("data", "expires_at")

    def __init__(self) -> None:
        self.data: Any = None
        self.expires_at: float = 0.0


_buckets: Dict[str, _TTLBucket] = {}


def get_cached(key: str) -> Optional[Any]:
    bucket = _buckets.get(key)
    if bucket is None or bucket.data is None:
        return None
    if time.time() >= bucket.expires_at:
        bucket.data = None
        return None
    return copy.deepcopy(bucket.data)


def set_cached(key: str, value: Any, *, ttl: int = _DEFAULT_TTL) -> None:
    bucket = _buckets.setdefault(key, _TTLBucket())
    bucket.data = copy.deepcopy(value)
    bucket.expires_at = time.time() + max(30, int(ttl))


def clear_cached(key: str | None = None) -> None:
    if key is None:
        _buckets.clear()
        return
    bucket = _buckets.get(key)
    if bucket is not None:
        bucket.data = None
        bucket.expires_at = 0.0


def network_terminal_ttl() -> int:
    import os
    try:
        return int(os.environ.get("DASHBOARD_NETWORK_TERMINAL_TTL", "180"))
    except ValueError:
        return 180


def dashboard_stats_ttl() -> int:
    import os
    try:
        return int(os.environ.get("DASHBOARD_STATS_TTL", "300"))
    except ValueError:
        return 300
