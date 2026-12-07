"""Globally unique Birth Certificate identifiers."""

from __future__ import annotations

from datetime import datetime

SERIAL_PREFIX = "MC3-BC"


def format_certificate_serial(main_index: int, born_at: datetime | None = None) -> str:
    """Canonical serial: MC3-BC-000000284 (zero-padded main index)."""
    return f"{SERIAL_PREFIX}-{int(main_index):09d}"


def parse_certificate_serial(serial: str) -> int | None:
    raw = (serial or "").strip().upper()
    if not raw.startswith(SERIAL_PREFIX):
        return None
    suffix = raw[len(SERIAL_PREFIX) :].lstrip("-")
    try:
        return int(suffix)
    except ValueError:
        return None
