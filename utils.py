import hashlib
import json
import uuid
from datetime import datetime


def calculate_hash(data) -> str:
    """
    Returns a SHA-256 hash of the provided data.
    Handles serialization to ensure consistent hashing.
    """
    data_string = json.dumps(data, sort_keys=True, default=format_timestamp)
    return hashlib.sha256(data_string.encode()).hexdigest()


def format_timestamp(ts) -> str:
    """
    Formats a datetime object or ISO string to consistent ISO8601 string format.
    Used before JSON serialization in blockchain objects.
    """
    if isinstance(ts, datetime):
        return ts.isoformat()
    elif isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts).isoformat()
        except ValueError:
            return ts  # Already formatted
    return str(ts)


def generate_uuid(prefix: str = "") -> str:
    """
    Generates a UUID string, optionally with a prefix.
    Example: "tx_32a8f17e-c09c-4b2a-9a2e-6f8cc118dd3a"
    """
    return f"{prefix}_{uuid.uuid4()}" if prefix else str(uuid.uuid4())


def current_utc_timestamp() -> str:
    """
    Returns current UTC time as ISO-formatted string.
    """
    return datetime.utcnow().isoformat()


def deep_sort(obj):
    """
    Recursively sort lists and dictionaries to ensure consistent hashing.
    """
    if isinstance(obj, dict):
        return {k: deep_sort(obj[k]) for k in sorted(obj)}
    if isinstance(obj, list):
        return sorted(deep_sort(x) for x in obj)
    return obj
