"""Simulation mode flag (avoids circular imports with epoch_finalization)."""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256

_simulation_bypass: bool = False
_simulation_epoch: int = 0


def set_simulation_bypass(enabled: bool = True) -> None:
    global _simulation_bypass
    _simulation_bypass = enabled


def is_simulation_bypass() -> bool:
    return _simulation_bypass


def reset_simulation_bypass() -> None:
    global _simulation_bypass, _simulation_epoch
    _simulation_bypass = False
    _simulation_epoch = 0


def set_simulation_epoch(epoch_id: int) -> None:
    """Bind deterministic clock to the active simulated epoch."""
    global _simulation_epoch
    _simulation_epoch = max(0, int(epoch_id))


def simulation_now(scope: str = "") -> datetime:
    """
    Deterministic timestamp for cluster simulation / replay.

    Same epoch + scope always yields the same instant.
    """
    offset = int.from_bytes(sha256(scope.encode("utf-8")).digest()[:2], "big") % 1000
    base = datetime(2000, 1, 1, 0, 0, 0)
    return base + timedelta(seconds=_simulation_epoch * 10_000 + offset)


def simulation_now_iso(scope: str = "") -> str:
    return simulation_now(scope).isoformat()
