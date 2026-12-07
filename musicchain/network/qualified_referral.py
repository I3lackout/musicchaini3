"""Growth Engine Phase 1 — pay inviter and invitee on the first successful discovery.

Signup stores the invitation. McCC and Fuel move only when MCIP-0009 emits the
invitee's first ``successful_discovery`` inside the referral window (30 days).
Friend Activation (node validation) stays a separate gate.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable, Mapping, Optional

logger = logging.getLogger(__name__)

QUALIFIED_REFERRAL_REASON = "growth.qualified_referral"

# Participation-scale grants. Not the legacy signup affiliate bonus.
QUALIFIED_REFERRAL_INVITER = {
    "mccc": Decimal("0.05"),
    "fuel": Decimal("0.02"),
}
QUALIFIED_REFERRAL_INVITEE = {
    "mccc": Decimal("0.03"),
    "fuel": Decimal("0.01"),
}


def _as_utc(raw: Any) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if isinstance(raw, str):
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def present_referral_rows(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Shape invitation rows for the referral screen. Pure."""
    presented: list[dict[str, Any]] = []
    for row in rows:
        rewards = row.get("rewards") or row.get("rewards_json") or {}
        if not isinstance(rewards, Mapping):
            rewards = {}
        grant = rewards.get("qualified_discovery") or {}
        if not isinstance(grant, Mapping):
            grant = {}
        inviter_paid = grant.get("inviter") or {}
        if not isinstance(inviter_paid, Mapping):
            inviter_paid = {}
        presented.append(
            {
                "invitee_id": row.get("invitee_id"),
                "invitee_name": row.get("invitee_name") or "Listener",
                "state": row.get("state") or "pending",
                "qualified": bool(grant),
                "awarded_at": grant.get("awarded_at"),
                "event_id": grant.get("event_id"),
                "mccc": inviter_paid.get("mccc"),
                "fuel": inviter_paid.get("fuel"),
            }
        )
    return presented


def referral_screen_payload(session, user) -> dict[str, Any]:
    """Invites this user sent, and whether each one's first discovery paid."""
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.network.node_activation import invite_code_for_user

    uid = int(user.id)
    invitations = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.inviter_id == uid)
        .order_by(NetworkNodeInvitation.created_at.desc())
        .limit(100)
        .all()
    )
    invitee_ids = [int(row.invitee_id) for row in invitations]
    names: dict[int, str] = {}
    if invitee_ids:
        for invitee_id, username in (
            session.query(User.id, User.username).filter(User.id.in_(invitee_ids)).all()
        ):
            names[int(invitee_id)] = username or "Listener"

    raw_rows = [
        {
            "invitee_id": int(row.invitee_id),
            "invitee_name": names.get(int(row.invitee_id), "Listener"),
            "state": row.state,
            "rewards": row.rewards_json or {},
        }
        for row in invitations
    ]
    presented = present_referral_rows(raw_rows)
    qualified = sum(1 for row in presented if row["qualified"])

    own = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == uid)
        .first()
    )
    own_grant = {}
    if own and isinstance(own.rewards_json, dict):
        own_grant = (own.rewards_json or {}).get("qualified_discovery") or {}
    invitee_paid = own_grant.get("invitee") if isinstance(own_grant, dict) else {}
    if not isinstance(invitee_paid, dict):
        invitee_paid = {}

    return {
        "invite_code": invite_code_for_user(user),
        "sent": presented,
        "sent_count": len(presented),
        "qualified_count": qualified,
        "waiting_count": len(presented) - qualified,
        "own_qualified": bool(own_grant),
        "own_mccc": invitee_paid.get("mccc"),
        "own_fuel": invitee_paid.get("fuel"),
        "own_awarded_at": own_grant.get("awarded_at") if isinstance(own_grant, dict) else None,
        "grant_inviter": {k: str(v) for k, v in QUALIFIED_REFERRAL_INVITER.items()},
        "grant_invitee": {k: str(v) for k, v in QUALIFIED_REFERRAL_INVITEE.items()},
    }


def award_qualified_referral(session, payload: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    """Mint both sides once. Returns the stored grant, or None when the plan skips."""
    from blockchain_models import User
    from musicchain.core.discovery_events import first_discovery_referral_plan
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.network.community_reward_pipeline import mint_community_reward
    from musicchain.network.node_activation import repair_invitation_from_meta
    from sqlalchemy.orm.attributes import flag_modified

    listener_id = int(payload["listener_id"])
    discovery_at = _as_utc(payload.get("created_at"))
    if discovery_at is None:
        return None

    invitee = session.get(User, listener_id)
    if invitee is None:
        return None

    row = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == listener_id)
        .first()
    )
    if row is None:
        row = repair_invitation_from_meta(session, invitee)
    if row is None:
        return None

    discovery_count = int(
        session.query(SuccessfulDiscoveryRow)
        .filter(SuccessfulDiscoveryRow.listener_id == listener_id)
        .count()
        or 0
    )
    rewards = dict(row.rewards_json or {})
    signup_at = _as_utc(getattr(invitee, "signed_up_at", None)) or _as_utc(row.created_at)
    plan = first_discovery_referral_plan(
        discovery_count=discovery_count,
        signup_at=signup_at,
        discovery_at=discovery_at,
        already_awarded=bool(rewards.get("qualified_discovery")),
        inviter_id=int(row.inviter_id),
        invitee_id=listener_id,
    )
    if plan != "award":
        logger.debug("qualified referral %s listener=%s", plan, listener_id)
        return None

    try:
        locked = (
            session.query(NetworkNodeInvitation)
            .filter(NetworkNodeInvitation.id == int(row.id))
            .with_for_update()
            .one()
        )
        row = locked
    except Exception:
        logger.debug("qualified referral row lock skipped", exc_info=True)

    rewards = dict(row.rewards_json or {})
    if rewards.get("qualified_discovery"):
        return None

    inviter = session.get(User, int(row.inviter_id))
    if inviter is None or int(inviter.id) == listener_id:
        return None

    extra = {
        "invitee_id": listener_id,
        "inviter_id": int(inviter.id),
        "discovery_event_id": payload.get("event_id"),
        "creator_id": payload.get("creator_id"),
    }
    with session.begin_nested():
        inviter_paid = mint_community_reward(
            session,
            inviter,
            QUALIFIED_REFERRAL_INVITER,
            reason=QUALIFIED_REFERRAL_REASON,
            role="inviter",
            invitation_id=int(row.id),
            extra=extra,
        )
        invitee_paid = mint_community_reward(
            session,
            invitee,
            QUALIFIED_REFERRAL_INVITEE,
            reason=QUALIFIED_REFERRAL_REASON,
            role="invitee",
            invitation_id=int(row.id),
            extra=extra,
        )
        grant = {
            "event_id": payload.get("event_id"),
            "creator_id": payload.get("creator_id"),
            "awarded_at": discovery_at.isoformat(),
            "inviter": inviter_paid,
            "invitee": invitee_paid,
        }
        rewards["qualified_discovery"] = grant
        row.rewards_json = rewards
        flag_modified(row, "rewards_json")

    try:
        from musicchain.network.community_reward_pipeline import format_reward_alert
        from musicchain.test_pilot.service import notify_seed_node_event

        notify_seed_node_event(
            session,
            int(inviter.id),
            f"Discovery referral — {getattr(invitee, 'username', 'your invite')} found a new artist",
            format_reward_alert(QUALIFIED_REFERRAL_INVITER),
        )
        notify_seed_node_event(
            session,
            listener_id,
            "Your first discovery unlocked your referral reward",
            format_reward_alert(QUALIFIED_REFERRAL_INVITEE),
        )
    except Exception:
        logger.debug("qualified referral notify skipped", exc_info=True)

    return grant
