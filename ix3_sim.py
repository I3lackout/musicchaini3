# musicchaini3/ix3_sim.py
"""
iX3 Simulation Runtime Log
A lightweight in-memory buffer for recent tunnel activity.
Used for the glowing activity feed in iX3.html.
"""

from datetime import datetime

# maximum log entries retained in memory
MAX_LOG_ENTRIES = 50

# in-memory circular buffer
_ix3_log = []


def log_event(event_type: str, details=None):
    """
    Append a new simulated tunnel log entry.

    Args:
        event_type (str): e.g. "convert.ascend", "swap", "return"
        details (dict|str): extra contextual info
    """
    entry = {
        "timestamp": datetime.utcnow().isoformat(timespec="seconds"),
        "event": event_type,
        "details": details if details else {},
    }

    _ix3_log.append(entry)
    # keep the buffer trimmed
    if len(_ix3_log) > MAX_LOG_ENTRIES:
        _ix3_log.pop(0)

    return entry


def show_log(limit=15):
    """
    Return the latest N log entries, newest first.
    """
    return list(reversed(_ix3_log[-limit:]))


def clear_log():
    """
    Purge all simulation logs (e.g. when restarting tunnel).
    """
    _ix3_log.clear()
    return {"status": "cleared", "count": 0}
