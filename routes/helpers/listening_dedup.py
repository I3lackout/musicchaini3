"""Pure helpers for listening playtime block deduplication (no Flask imports)."""
from datetime import datetime

MIN_BLOCK_SECONDS = 5.0
MIN_BLOCK_MINT_COOLDOWN_SECONDS = 30.0
BLOCK_DEDUP_WINDOW_SECONDS = 15.0


def is_duplicate_playtime_commit(
    user_listening,
    now: datetime,
    incremental_request: float,
    end_track: bool,
) -> bool:
    """True when the client replayed a chunk that was just committed (race / double POST)."""
    last_at = getattr(user_listening, "last_committed_at", None)
    if not last_at:
        return False

    elapsed = max((now - last_at).total_seconds(), 0.0)
    if elapsed >= BLOCK_DEDUP_WINDOW_SECONDS:
        return False

    pending = float(getattr(user_listening, "paused_pending_playtime", 0.0) or 0.0)
    if pending > 0.01:
        return False

    if incremental_request <= 0.01:
        return True

    if incremental_request >= MIN_BLOCK_SECONDS and elapsed < 5.0:
        return True

    if end_track and elapsed < BLOCK_DEDUP_WINDOW_SECONDS:
        last_listen = getattr(user_listening, "last_listen_at", None)
        if last_listen and (now - last_listen).total_seconds() < 3.0:
            return True

    return False


def mint_cooldown_active(user_listening, now: datetime) -> bool:
    last_at = getattr(user_listening, "last_committed_at", None)
    if not last_at:
        return False
    return (now - last_at).total_seconds() < MIN_BLOCK_MINT_COOLDOWN_SECONDS
