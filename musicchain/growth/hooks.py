"""Thin fail-safe lifecycle hooks connecting app routes to the Growth engine."""

from __future__ import annotations

import logging
from typing import Any, Optional

from musicchain.growth.service import (
    _load_role_meta,
    _save_role_meta,
    creator_onboarding_status,
    on_track_published,
    record_funnel_event,
)

logger = logging.getLogger(__name__)


def handle_signup_growth(
    session,
    new_user,
    *,
    referral_code: str = "",
    signup_role: str = "",
) -> None:
    """Attach signup referral, 72h invite window, creator intent & funnel events."""
    try:
        clean_ref = (referral_code or "").strip().upper()
        clean_role = (signup_role or "").strip().lower()
        if clean_role == "creator":
            _save_role_meta(new_user, {"signup_intent": "creator"})
            session.add(new_user)

        if clean_ref:
            try:
                from routes.network.seed_node_routes import register_invitation_from_signup

                register_invitation_from_signup(new_user, clean_ref)
            except Exception as exc:
                logger.debug("register_invitation_from_signup skipped: %s", exc)
            record_funnel_event(
                session,
                "referral_attributed",
                user_id=getattr(new_user, "id", None),
                referral_code=clean_ref,
                source="signup",
                commit=False,
            )

        try:
            from musicchain.continuity.invite_prompt import seed_invite_window_from_signup

            seed_invite_window_from_signup(new_user)
        except Exception as exc:
            logger.debug("seed_invite_window_from_signup skipped: %s", exc)

        record_funnel_event(
            session,
            "signup_completed",
            user_id=getattr(new_user, "id", None),
            referral_code=clean_ref or None,
            source="signup",
            metadata={"role": clean_role or "standard"},
            commit=False,
        )
        session.commit()
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass
        logger.exception("handle_signup_growth failed")


def handle_email_verified_growth(session, user) -> None:
    """Bootstrap baseline TrustBlocks & log verification in growth funnel."""
    try:
        from musicchain.core.trust_block_engine import bootstrap_trust_blocks_if_needed

        bootstrap_trust_blocks_if_needed(session, user)
        record_funnel_event(session, "email_verified", user_id=user.id, source="verify_email")
    except Exception:
        logger.debug("handle_email_verified_growth skipped", exc_info=True)


def handle_login_growth(session, user) -> Optional[str]:
    """Trigger session activity validation & return onboarding path for unactivated creators."""
    try:
        from routes.network.seed_node_routes import on_user_session_activity

        on_user_session_activity(user)
    except Exception:
        logger.debug("on_user_session_activity skipped", exc_info=True)

    try:
        meta = _load_role_meta(user)
        if meta.get("signup_intent") == "creator":
            status = creator_onboarding_status(session, user)
            if not status.get("is_activated"):
                return "/creator-onboarding"
    except Exception:
        logger.debug("creator login redirect check skipped", exc_info=True)
    return None


def handle_upload_growth(session, user, track) -> dict[str, Any]:
    """Run creator activation & creator-referral reward hooks on track publish."""
    try:
        return on_track_published(session, user, track)
    except Exception:
        logger.exception("handle_upload_growth failed")
        return {"tracked": False, "creator_referral": None}


def handle_playtime_discovery(
    session,
    *,
    listener_id: int,
    creator_id: int,
    track_id: int,
    seconds: float,
) -> Optional[dict[str, Any]]:
    """Record MCIP-0009 listen contact/discovery & North Star funnel event."""
    try:
        import uuid
        from datetime_utils import utc_now_naive
        from musicchain.core.discovery_events import CONTACT_MIN_SECONDS, consider_listen_discovery
        from musicchain.growth.bootstrap import ensure_growth_schema
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        ensure_growth_schema()
        triad_id: Optional[str] = None
        if int(listener_id) != int(creator_id) and float(seconds or 0.0) >= CONTACT_MIN_SECONDS:
            triad_id = str(uuid.uuid4())
            session.add(
                ListenTriadEventRow(
                    event_id=triad_id,
                    track_id=int(track_id),
                    listener_id=int(listener_id),
                    creator_id=int(creator_id),
                    seconds=float(seconds),
                    payload={"source": "playtime_growth_hook"},
                    genealogy={},
                    committed_at=utc_now_naive(),
                )
            )
            session.commit()

        discovery = consider_listen_discovery(
            session,
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=track_id,
            seconds=seconds,
            triad_event_id=triad_id,
        )
        if discovery:
            record_funnel_event(
                session,
                "discovery_completed",
                user_id=listener_id,
                track_id=track_id,
                source="playtime",
                metadata={"creator_id": creator_id, "seconds": float(seconds or 0)},
            )
        return discovery
    except Exception:
        logger.debug("handle_playtime_discovery skipped", exc_info=True)
        return None


def handle_followup_discovery(
    session,
    *,
    listener_id: int,
    creator_id: int,
    track_id: int,
    trigger: str,
) -> Optional[dict[str, Any]]:
    """Upgrade a >=60s listen contact into a SuccessfulDiscovery on save/follow."""
    try:
        from musicchain.core.discovery_events import consider_followup_discovery

        discovery = consider_followup_discovery(
            session,
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=track_id,
            trigger=trigger,
        )
        if discovery:
            record_funnel_event(
                session,
                "discovery_completed",
                user_id=listener_id,
                track_id=track_id,
                source=f"followup:{trigger}",
                metadata={"creator_id": creator_id},
            )
        return discovery
    except Exception:
        logger.debug("handle_followup_discovery skipped", exc_info=True)
        return None
