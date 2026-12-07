"""
TrustBlock event emitters — best-effort appends from product hooks.

Never raise into the caller’s happy path. Idempotent via group_key where noted.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Design brief: verified listening micro-event
LISTENING_MIN_SECONDS = 90.0
LISTENING_DELTA = 0.08


def _safe_append(
    user_id: int,
    *,
    event_type: str,
    score_delta: float,
    reason: str,
    category: str,
    group_key: Optional[str] = None,
    metadata: Optional[dict] = None,
    commit: bool = True,
) -> Any:
    try:
        from extensions import db
        from musicchain.core.trust_block_engine import append_trust_block

        return append_trust_block(
            db.session,
            int(user_id),
            event_type=event_type,
            score_delta=float(score_delta),
            reason=reason,
            category=category,
            group_key=group_key,
            metadata=metadata or {},
            commit=commit,
        )
    except Exception as exc:
        logger.debug(
            "trust emitter skipped type=%s user=%s: %s",
            event_type,
            user_id,
            exc,
        )
        return None


def emit_listening_activity(
    user_id: int,
    *,
    seconds: float,
    event_id: Optional[str] = None,
    track_id: Optional[int] = None,
    commit: bool = True,
) -> Any:
    """Phase 3 — verified listen ≥ 90s → activity TrustBlock."""
    if float(seconds or 0) < LISTENING_MIN_SECONDS:
        return None
    gk = f"listen:{event_id}" if event_id else None
    return _safe_append(
        user_id,
        event_type="LISTENING_ACTIVITY",
        score_delta=LISTENING_DELTA,
        reason=f"Completed {int(seconds)}s verified listening",
        category="activity",
        group_key=gk,
        metadata={"track_id": track_id, "seconds": float(seconds), "event_id": event_id},
        commit=commit,
    )


def emit_email_verified(user_id: int, *, commit: bool = True) -> Any:
    return _safe_append(
        user_id,
        event_type="EMAIL_VERIFIED",
        score_delta=8.0,
        reason="Email verified",
        category="identity",
        group_key="email_verified",
        commit=commit,
    )


def emit_profile_avatar(user_id: int, *, commit: bool = True) -> Any:
    return _safe_append(
        user_id,
        event_type="PROFILE_AVATAR",
        score_delta=3.0,
        reason="Profile picture set",
        category="creator",
        group_key="profile_avatar_v1",
        commit=commit,
    )


def emit_profile_complete(user_id: int, *, commit: bool = True) -> Any:
    return _safe_append(
        user_id,
        event_type="PROFILE_COMPLETE",
        score_delta=4.0,
        reason="Creator profile completed",
        category="creator",
        group_key="profile_complete_v1",
        commit=commit,
    )


def emit_user_banned(
    user_id: int,
    *,
    reason: str = "",
    duration_days: int = 0,
    commit: bool = True,
) -> Any:
    return _safe_append(
        user_id,
        event_type="ACCOUNT_BAN",
        score_delta=-12.0,
        reason=(reason or "Account banned")[:500],
        category="security",
        group_key=None,  # each ban is a distinct audit event
        metadata={"duration_days": int(duration_days)},
        commit=commit,
    )


def emit_track_rejected(
    owner_user_id: int,
    *,
    track_id: int,
    reason: str = "",
    commit: bool = True,
) -> Any:
    return _safe_append(
        owner_user_id,
        event_type="SPAM_REPORT",
        score_delta=-6.4,
        reason=(reason or f"Track #{track_id} rejected")[:500],
        category="security",
        group_key=f"reject_track_{track_id}",
        metadata={"track_id": int(track_id)},
        commit=commit,
    )


def emit_cash_claim(user_id: int, *, commit: bool = True) -> Any:
    day = date.today().isoformat()
    return _safe_append(
        user_id,
        event_type="ECONOMY_CLAIM",
        score_delta=0.5,
        reason="Successful cash / generation claim",
        category="economy",
        group_key=f"cash_claim_{day}",
        commit=commit,
    )


def emit_live_session_started(
    user_id: int,
    *,
    session_id: Optional[int] = None,
    commit: bool = True,
) -> Any:
    return _safe_append(
        user_id,
        event_type="LIVE_SESSION_STARTED",
        score_delta=1.5,
        reason="Hosted a live session",
        category="community",
        group_key=f"live_session_{session_id}" if session_id else None,
        metadata={"session_id": session_id},
        commit=commit,
    )


def emit_governance_participation(
    user_id: int,
    *,
    kind: str = "vote",
    ref: Optional[str] = None,
    commit: bool = True,
) -> Any:
    return _safe_append(
        user_id,
        event_type="GOVERNANCE_PARTICIPATION",
        score_delta=1.0,
        reason=f"Governance {kind}",
        category="community",
        group_key=f"gov_{kind}_{ref}" if ref else None,
        metadata={"kind": kind, "ref": ref},
        commit=commit,
    )


__all__ = [
    "LISTENING_MIN_SECONDS",
    "emit_cash_claim",
    "emit_email_verified",
    "emit_governance_participation",
    "emit_listening_activity",
    "emit_live_session_started",
    "emit_profile_avatar",
    "emit_profile_complete",
    "emit_track_rejected",
    "emit_user_banned",
]
