"""Post-restore + new-user invite prompt — link inviter within 72h (username or MC-XXXXX)."""

from __future__ import annotations

import copy
import json
import logging
from datetime import datetime, timezone
from typing import Any

from musicchain.continuity.freebie_policy import CONTINUITY_INVITE_WINDOW

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _as_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _user_meta(user) -> dict[str, Any]:
    raw = getattr(user, "role_in_music_industry", None)
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


def _save_meta(user, meta: dict[str, Any]) -> None:
    user.role_in_music_industry = meta


def _has_existing_invitation(session, user_id: int) -> bool:
    from musicchain.models.network_node_store import NetworkNodeInvitation

    return (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == int(user_id))
        .first()
        is not None
    )


def _signup_invite_deadline(user) -> datetime | None:
    """72h window anchored at account creation (for signups without ?ref=)."""
    created = getattr(user, "created_at", None)
    if not created:
        return None
    return _as_utc_naive(created) + CONTINUITY_INVITE_WINDOW


def _effective_invite_deadline(user, meta: dict[str, Any]) -> datetime | None:
    deadline_raw = meta.get("continuity_invite_deadline")
    if deadline_raw:
        try:
            return datetime.fromisoformat(str(deadline_raw))
        except Exception:
            return None
    return _signup_invite_deadline(user)


def seed_invite_window_from_signup(user) -> str | None:
    """Start 72h invite question at account creation when no ?ref= was used."""
    deadline = _signup_invite_deadline(user)
    if not deadline:
        return None
    meta = _user_meta(user)
    meta["continuity_invite_deadline"] = deadline.isoformat(timespec="seconds")
    meta["continuity_new_user_invite"] = True
    meta.pop("continuity_invite_skipped", None)
    _save_meta(user, meta)
    return meta["continuity_invite_deadline"]


def open_invite_window(user) -> str:
    """Start 72h window to link an inviter after continuity claim."""
    meta = _user_meta(user)
    now = _utc_now()
    deadline = now + CONTINUITY_INVITE_WINDOW
    meta["continuity_restored_at"] = now.isoformat(timespec="seconds")
    meta["continuity_invite_deadline"] = deadline.isoformat(timespec="seconds")
    meta.pop("continuity_invite_skipped", None)
    _save_meta(user, meta)
    return meta["continuity_invite_deadline"]


def ensure_new_user_invite_window(session, user) -> str | None:
    """Backfill invite deadline for recent signups (lazy, on login/activity)."""
    meta = _user_meta(user)
    if meta.get("continuity_invite_skipped") or meta.get("continuity_invite_linked_at"):
        return None
    if meta.get("continuity_invite_deadline"):
        return meta["continuity_invite_deadline"]
    if _has_existing_invitation(session, int(user.id)):
        return None

    deadline = _signup_invite_deadline(user)
    if not deadline or _utc_now() > deadline:
        return None

    meta["continuity_invite_deadline"] = deadline.isoformat(timespec="seconds")
    meta["continuity_new_user_invite"] = True
    _save_meta(user, meta)
    return meta["continuity_invite_deadline"]


def invite_prompt_status(session, user) -> dict[str, Any]:
    """Whether to show 'Were you invited?' (continuity claim or new account <72h)."""
    meta = _user_meta(user)
    skipped = bool(meta.get("continuity_invite_skipped"))
    out: dict[str, Any] = {
        "show_invite_prompt": False,
        "invite_deadline": meta.get("continuity_invite_deadline"),
        "invite_hours_left": 0,
        "seed_node_url": "/seed-a-node",
        "new_user_invite": bool(meta.get("continuity_new_user_invite")),
    }

    if skipped:
        return out

    deadline = _effective_invite_deadline(user, meta)
    if not deadline:
        return out

    now = _utc_now()
    if now > deadline:
        return out

    if _has_existing_invitation(session, int(user.id)):
        return out

    delta = deadline - now
    out["invite_deadline"] = deadline.isoformat(timespec="seconds")
    out["show_invite_prompt"] = True
    out["invite_hours_left"] = max(0, int(delta.total_seconds() // 3600))
    return out


def merge_invite_prompt_into_status(status: dict[str, Any], session, user) -> dict[str, Any]:
    """Attach invite prompt flags for modal + API consumers."""
    invite = invite_prompt_status(session, user)
    status = dict(status or {})
    status["invite_prompt"] = invite
    if invite.get("show_invite_prompt"):
        status["needs_invite_prompt"] = True
        status["show_continuity_modal"] = True
        status["new_user_invite"] = bool(invite.get("new_user_invite"))
    return status


def skip_invite_prompt(user) -> None:
    meta = _user_meta(user)
    meta["continuity_invite_skipped"] = True
    _save_meta(user, meta)


def apply_inviter_code(session, user, code: str) -> dict[str, Any]:
    """Link inviter by username or MC-XXXXX (same as signup ?ref=)."""
    from musicchain.network.node_activation import find_user_by_invite_code
    from routes.network.seed_node_routes import register_invitation_from_signup

    raw = (code or "").strip()
    if not raw:
        return {"success": False, "error": "Enter a username or invite code (e.g. MC-8523B)."}

    meta = _user_meta(user)
    if not meta.get("continuity_invite_deadline") and not meta.get("continuity_invite_skipped"):
        from musicchain.continuity.claim_followup import vault_row_restored
        from musicchain.continuity.store import ContinuityStore

        if vault_row_restored(ContinuityStore(), getattr(user, "email", "") or ""):
            open_invite_window(user)
        else:
            ensure_new_user_invite_window(session, user)

    status = invite_prompt_status(session, user)
    if not status.get("show_invite_prompt"):
        return {"success": False, "error": "Invite linking window closed or already linked."}

    inviter = find_user_by_invite_code(raw)
    if not inviter:
        return {"success": False, "error": f"No member found for {raw!r}."}
    if int(inviter.id) == int(user.id):
        return {"success": False, "error": "You cannot invite yourself."}

    meta = _user_meta(user)
    meta["referrer_code"] = raw
    _save_meta(user, meta)

    register_invitation_from_signup(user, raw)
    meta["continuity_invite_linked_at"] = _utc_now().isoformat(timespec="seconds")
    _save_meta(user, meta)

    return {
        "success": True,
        "message": f"Linked to {getattr(inviter, 'username', raw)} — Seed a Node validation continues from here.",
        "inviter_username": getattr(inviter, "username", ""),
        "invite_code": raw,
    }


def notify_seed_node_after_claim(session, user) -> None:
    try:
        from musicchain.test_pilot.service import notify_seed_node_event

        notify_seed_node_event(
            session,
            int(user.id),
            "Balances claimed — Seed a Node is ready.",
            "Were you invited? Link your inviter within 72h (username or MC-code), or grow your own node.",
        )
    except Exception as exc:
        logger.debug("Seed-node notification skipped: %s", exc)
