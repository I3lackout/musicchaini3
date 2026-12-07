"""Friend Activation Protocol — validate participants before seeding rewards."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from extensions import db
from sqlalchemy import desc, func

logger = logging.getLogger(__name__)

# Phase 1 — participation gates (all required for validation)
ACTIVATION_REQUIREMENTS = {
    "email_verified": True,
    "profile_picture": True,
    "listen_seconds": 30 * 60,
    "likes": 3,
    "comments": 1,
}

# Phase 2 — tiny rewards (not affiliate payouts)
REWARD_INVITEE = {
    "mccc": Decimal("0.05"),
    "itc": Decimal("0.01"),
    "fuel": Decimal("0.02"),
    "gas": Decimal("0.01"),
}
REWARD_INVITER_BASE = {
    "mccc": Decimal("0.02"),
    "itc": Decimal("0.013"),
    "fuel": Decimal("0.01"),
    "gas": Decimal("0.005"),
}
REWARD_CHAIN_EVENT = "network.node_validated"
REWARD_CASCADE_CHAIN_EVENT = "network.node_cascade"

# Cascade: −3% per hop beyond direct invite; floor 1% (depth 34).
CASCADE_DECAY_PER_DEPTH = Decimal("0.03")
CASCADE_MIN_MULTIPLIER = Decimal("0.01")
CASCADE_MAX_DEPTH = 34

# Rooted — invitee still active 30 days after validation
ROOTED_DAYS = 30
ROOTED_EXTRA_LISTEN_SECONDS = 5 * 60
REWARD_ROOTED_INVITEE = {"mccc": Decimal("0.02"), "gas": Decimal("0.005")}
REWARD_ROOTED_INVITER_BASE = {"mccc": Decimal("0.03"), "fuel": Decimal("0.01"), "gas": Decimal("0.004")}
REWARD_ROOTED_CHAIN_EVENT = "network.node_rooted"

# Top 313 network growers (one-time milestone)
TOP313_LIMIT = 313
REWARD_TOP313 = {
    "mccc": Decimal("0.0313"),
    "fuel": Decimal("0.013"),
    "gas": Decimal("0.013"),
}
REWARD_TOP313_EVENT = "network.top313_milestone"

INVITE_BADGES = (
    (3, "connector", "🥉 Connector"),
    (14, "network_builder", "🥈 Network Builder"),
    (81, "community_architect", "🥇 Community Architect"),
    (214, "chain_pioneer", "💎 Chain Pioneer"),
)

REWARD_RESOURCE_ORDER = (
    ("mccc", "McCC"),
    ("itc", "ITC"),
    ("fuel", "Fuel"),
    ("gas", "Gas"),
)


def invite_code_for_user(user) -> str:
    """Public code: username or MC-XXXX from user id."""
    meta = getattr(user, "role_in_music_industry", None) or {}
    if isinstance(meta, dict):
        custom = (meta.get("invite_link") or "").strip()
        if custom:
            return custom
    return _mc_invite_code_for_user_id(int(user.id))


def _mc_invite_code_for_user_id(user_id: int) -> str:
    digest = hashlib.sha256(f"mc-node:{user_id}".encode()).hexdigest()[:5].upper()
    return f"MC-{digest}"


def user_id_from_invite_code(code: str) -> int | None:
    """Resolve MC-XXXXX public node codes back to a user id."""
    raw = (code or "").strip()
    if not raw.upper().startswith("MC-"):
        return None
    suffix = raw[3:].strip().upper()
    if len(suffix) != 5 or not suffix.isalnum():
        return None

    from sqlalchemy import func

    from blockchain_models import User

    max_id = User.query.with_entities(func.max(User.id)).scalar() or 0
    for uid in range(1, int(max_id) + 1):
        if _mc_invite_code_for_user_id(uid).upper() == f"MC-{suffix}":
            return uid
    return None


def find_user_by_invite_code(code: str):
    """Lookup inviter by username, custom invite_link, or MC-XXXXX code."""
    from blockchain_models import User
    from sqlalchemy import func

    raw = (code or "").strip()
    if not raw:
        return None

    normalized = raw.lower()
    inviter = User.query.filter(func.lower(User.username) == normalized).first()
    if inviter:
        return inviter

    try:
        inviter = (
            User.query.filter(
                func.lower(User.role_in_music_industry["invite_link"].astext) == normalized
            ).first()
        )
        if inviter:
            return inviter
    except Exception:
        pass

    uid = user_id_from_invite_code(raw)
    if uid:
        return User.query.get(uid)
    return None


def invite_url_for_user(user, base_url: str) -> str:
    code = invite_code_for_user(user)
    return f"{base_url.rstrip('/')}/signup?ref={code}"


def _progress_for_user(session, user) -> dict[str, Any]:
    from blockchain_models import Commentings, UserLike, UserListening

    uid = int(user.id)
    listen_seconds = float(
        session.query(func.coalesce(func.sum(UserListening.playtime), 0))
        .filter(UserListening.user_id == uid)
        .scalar()
        or 0
    )
    likes = int(
        session.query(func.count(UserLike.id)).filter(UserLike.user_id == uid).scalar() or 0
    )
    comments = int(
        session.query(func.count(Commentings.id)).filter(Commentings.user_id == uid).scalar() or 0
    )
    has_avatar = bool(getattr(user, "profile_picture_path", None))
    email_ok = bool(getattr(user, "email_verified", False) or getattr(user, "is_verified", False))

    checks = {
        "email_verified": email_ok,
        "profile_picture": has_avatar,
        "listen_seconds": listen_seconds,
        "likes": likes,
        "comments": comments,
    }
    required_listen = ACTIVATION_REQUIREMENTS["listen_seconds"]
    complete = (
        checks["email_verified"]
        and checks["profile_picture"]
        and checks["listen_seconds"] >= required_listen
        and checks["likes"] >= ACTIVATION_REQUIREMENTS["likes"]
        and checks["comments"] >= ACTIVATION_REQUIREMENTS["comments"]
    )
    return {
        "checks": checks,
        "requirements": ACTIVATION_REQUIREMENTS,
        "complete": complete,
        "percent": round(
            (
                int(checks["email_verified"])
                + int(checks["profile_picture"])
                + min(1.0, checks["listen_seconds"] / max(required_listen, 1))
                + min(1.0, checks["likes"] / max(ACTIVATION_REQUIREMENTS["likes"], 1))
                + min(1.0, checks["comments"] / max(ACTIVATION_REQUIREMENTS["comments"], 1))
            )
            / 5
            * 100,
            1,
        ),
    }


def _primary_role(user) -> str:
    try:
        from routes.helpers.helpers_complete import build_user_status_payload

        status = build_user_status_payload(user)
        return str(status.get("primary") or "activist")
    except Exception:
        return "activist"


def _role_resource_amounts(base_fuel: Decimal, role: str) -> dict[str, Decimal]:
    """
    Creator → gas instead of fuel; activist → fuel; contributor → both.
    McCC is applied separately from base amounts.
    """
    amounts: dict[str, Decimal] = {}
    fuel_amt = base_fuel
    if role == "creator":
        amounts["gas"] = fuel_amt
    elif role == "activist":
        amounts["fuel"] = fuel_amt
    elif role == "contributor":
        amounts["fuel"] = fuel_amt
        amounts["gas"] = fuel_amt
    else:
        amounts["fuel"] = fuel_amt
    return amounts


def inviter_reward_amounts(user) -> dict[str, Decimal]:
    """Phase 2 inviter payout with role-based fuel/gas split."""
    role = _primary_role(user)
    amounts: dict[str, Decimal] = {
        "mccc": REWARD_INVITER_BASE["mccc"],
        "itc": REWARD_INVITER_BASE.get("itc", Decimal("0")),
    }
    amounts.update(_role_resource_amounts(REWARD_INVITER_BASE["fuel"], role))
    return amounts


def inviter_rooted_reward_amounts(user) -> dict[str, Decimal]:
    role = _primary_role(user)
    amounts: dict[str, Decimal] = {"mccc": REWARD_ROOTED_INVITER_BASE["mccc"]}
    amounts.update(_role_resource_amounts(REWARD_ROOTED_INVITER_BASE["fuel"], role))
    return amounts


def format_reward_lines(amounts: dict[str, Decimal] | dict) -> list[dict[str, str]]:
    """Ordered McCC / ITC / Fuel / Gas lines for UI (skips zero amounts)."""
    try:
        from routes.helpers.helpers_complete import format_signed
    except Exception:
        format_signed = lambda v: str(v)  # noqa: E731

    lines: list[dict[str, str]] = []
    for key, label in REWARD_RESOURCE_ORDER:
        raw = (amounts or {}).get(key)
        if raw is None:
            continue
        dec = Decimal(str(raw))
        if dec <= 0:
            continue
        lines.append({"key": key, "label": label, "amount": format_signed(dec)})
    return lines


def reward_amounts_ui(amounts: dict[str, Decimal]) -> dict[str, str]:
    """Flat reward map with every resource key for templates/API."""
    try:
        from routes.helpers.helpers_complete import format_signed
    except Exception:
        format_signed = lambda v: str(v)  # noqa: E731

    out = {key: "0" for key, _ in REWARD_RESOURCE_ORDER}
    for key, val in (amounts or {}).items():
        if key not in out:
            continue
        dec = Decimal(str(val))
        if dec > 0:
            out[key] = format_signed(dec)
    return out


def cascade_multiplier(depth: int) -> Decimal:
    """Depth 1 = direct inviter (100%). Depth 2 = 97%, depth 3 = 94%, … floor 1%."""
    if depth <= 1:
        return Decimal("1")
    mult = Decimal("1") - CASCADE_DECAY_PER_DEPTH * Decimal(depth - 1)
    return max(mult, CASCADE_MIN_MULTIPLIER)


def scale_reward_amounts(amounts: dict[str, Decimal], multiplier: Decimal) -> dict[str, Decimal]:
    """Scale each resource by multiplier (6 dp, skip zeros)."""
    if multiplier <= 0:
        return {}
    out: dict[str, Decimal] = {}
    for key, val in (amounts or {}).items():
        dec = Decimal(str(val))
        if dec <= 0:
            continue
        scaled = (dec * multiplier).quantize(Decimal("0.000001"))
        if scaled > 0:
            out[key] = scaled
    return out


def invitation_ancestor_chain(session, start_user_id: int) -> list[tuple[int, Any]]:
    """Walk invitee → inviter links. Returns [(depth, inviter_user), …]."""
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation

    chain: list[tuple[int, Any]] = []
    current = int(start_user_id)
    visited: set[int] = {current}
    depth = 0
    while depth < CASCADE_MAX_DEPTH:
        row = (
            session.query(NetworkNodeInvitation)
            .filter(NetworkNodeInvitation.invitee_id == current)
            .first()
        )
        if not row:
            break
        inviter_id = int(row.inviter_id)
        if inviter_id in visited:
            logger.warning("Seed-node cycle detected at user_id=%s -> inviter_id=%s", current, inviter_id)
            break
        inviter = session.query(User).filter(User.id == inviter_id).with_for_update().first()
        if not inviter:
            break
        visited.add(inviter_id)
        depth += 1
        chain.append((depth, inviter))
        current = inviter_id
    return chain


def _parse_amounts_dict(raw: dict | None) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for key, val in (raw or {}).items():
        if key not in {k for k, _ in REWARD_RESOURCE_ORDER}:
            continue
        if val is None:
            continue
        dec = Decimal(str(val))
        if dec > 0:
            out[key] = dec
    return out


def _add_to_totals(totals: dict[str, Decimal], amounts: dict[str, Decimal]) -> None:
    for key, val in amounts.items():
        totals[key] = totals.get(key, Decimal("0")) + val


def _append_cascade_earning(user, entry: dict) -> None:
    meta = getattr(user, "role_in_music_industry", None) or {}
    history = list(meta.get("seed_node_cascade_earnings") or []) if isinstance(meta, dict) else []
    history.append(entry)
    _merge_user_role_meta(user, seed_node_cascade_earnings=history[-500:])


def _pay_cascade_rewards(session, invitee, invitation_row) -> list[dict]:
    """Pay upstream inviters when a descendant validates (−3% per hop)."""
    chain = invitation_ancestor_chain(session, int(invitee.id))
    cascade_log: list[dict] = []

    for depth, ancestor in chain:
        if depth <= 1:
            continue
        mult = cascade_multiplier(depth)
        if mult < CASCADE_MIN_MULTIPLIER:
            break
        amounts = scale_reward_amounts(inviter_reward_amounts(ancestor), mult)
        if not amounts:
            continue

        _record_chain_event(
            session,
            ancestor,
            REWARD_CASCADE_CHAIN_EVENT,
            amounts,
            invitation_id=int(invitation_row.id),
            role="cascade",
            extra={
                "depth": depth,
                "multiplier": str(mult),
                "descendant_id": int(invitee.id),
                "descendant_username": str(invitee.username or ""),
            },
        )

        entry = {
            "invitation_id": int(invitation_row.id),
            "descendant_id": int(invitee.id),
            "descendant_username": str(invitee.username or ""),
            "depth": depth,
            "multiplier_pct": str(int(mult * 100)),
            "amounts": {k: str(v) for k, v in amounts.items()},
            "at": datetime.utcnow().isoformat(),
        }
        cascade_log.append(entry)
        _append_cascade_earning(ancestor, entry)

        try:
            from musicchain.network.community_reward_pipeline import format_reward_alert
            from musicchain.test_pilot.service import notify_seed_node_event

            notify_seed_node_event(
                session,
                int(ancestor.id),
                f"🌱 Cascade reward — {invitee.username} validated at depth {depth}",
                format_reward_alert(amounts),
            )
        except Exception:
            pass

    if cascade_log:
        rewards = dict(invitation_row.rewards_json or {})
        rewards["cascade"] = cascade_log
        invitation_row.rewards_json = rewards

    return cascade_log


def cascade_depth_preview(user, *, max_rows: int = 5) -> list[dict[str, Any]]:
    """Show inviter-rate payouts at depth 2+ for UI."""
    rows: list[dict[str, Any]] = []
    base = inviter_reward_amounts(user)
    for depth in range(2, max_rows + 2):
        mult = cascade_multiplier(depth)
        if mult < CASCADE_MIN_MULTIPLIER:
            break
        scaled = scale_reward_amounts(base, mult)
        pct = int((mult * 100).to_integral_value())
        rows.append(
            {
                "depth": depth,
                "pct": pct,
                "lines": format_reward_lines(scaled),
            }
        )
    return rows


def build_earnings_breakdown(session, user) -> dict[str, Any]:
    """Aggregate seed-node rewards: as invitee, direct invites, cascade."""
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation

    uid = int(user.id)
    totals: dict[str, Decimal] = {key: Decimal("0") for key, _ in REWARD_RESOURCE_ORDER}

    as_invitee = None
    my_row = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == uid)
        .first()
    )
    if my_row and my_row.state in ("validated", "rooted", "dormant"):
        inv = _parse_amounts_dict((my_row.rewards_json or {}).get("invitee"))
        rooted = _parse_amounts_dict((my_row.rewards_json or {}).get("rooted", {}).get("invitee"))
        combined = dict(inv)
        for key, val in rooted.items():
            combined[key] = combined.get(key, Decimal("0")) + val
        if inv or rooted:
            as_invitee = {
                "validated_at": my_row.validated_at.isoformat() if my_row.validated_at else None,
                "validation": format_reward_lines(inv),
                "rooted": format_reward_lines(rooted) if rooted else [],
                "totals": format_reward_lines(combined),
            }
            _add_to_totals(totals, inv)
            _add_to_totals(totals, rooted)

    direct_invites: list[dict[str, Any]] = []
    invite_rows = (
        session.query(NetworkNodeInvitation)
        .filter(
            NetworkNodeInvitation.inviter_id == uid,
            NetworkNodeInvitation.state.in_(("validated", "rooted", "dormant")),
        )
        .order_by(NetworkNodeInvitation.validated_at.asc())
        .all()
    )
    for row in invite_rows:
        rewards = row.rewards_json or {}
        inviter_amt = _parse_amounts_dict(rewards.get("inviter"))
        rooted_amt = _parse_amounts_dict((rewards.get("rooted") or {}).get("inviter"))
        invitee_user = session.get(User, int(row.invitee_id))
        direct_invites.append(
            {
                "username": invitee_user.username if invitee_user else "?",
                "state": row.state,
                "validated_at": row.validated_at.isoformat() if row.validated_at else None,
                "validation": format_reward_lines(inviter_amt),
                "rooted": format_reward_lines(rooted_amt) if rooted_amt else [],
            }
        )
        _add_to_totals(totals, inviter_amt)
        _add_to_totals(totals, rooted_amt)

    cascade_entries: list[dict[str, Any]] = []
    meta = getattr(user, "role_in_music_industry", None) or {}
    if isinstance(meta, dict):
        for item in meta.get("seed_node_cascade_earnings") or []:
            amounts = _parse_amounts_dict(item.get("amounts"))
            if not amounts:
                continue
            cascade_entries.append(
                {
                    "username": item.get("descendant_username") or "?",
                    "depth": item.get("depth"),
                    "multiplier_pct": item.get("multiplier_pct"),
                    "at": item.get("at"),
                    "lines": format_reward_lines(amounts),
                }
            )
            _add_to_totals(totals, amounts)

    return {
        "totals": format_reward_lines({k: v for k, v in totals.items() if v > 0}),
        "as_invitee": as_invitee,
        "direct_invites": direct_invites,
        "cascade": cascade_entries,
        "direct_count": len(direct_invites),
        "cascade_count": len(cascade_entries),
        "has_any": bool(as_invitee or direct_invites or cascade_entries),
    }


def mobile_seed_node_status(session, user, base_url: str) -> dict[str, Any]:
    """Compact payload for mobile tutorial, share links, and earnings copy."""
    dash = dashboard_payload(session, user)
    my_act = dash.get("my_activation") or {}
    p2 = (dash.get("rewards") or {}).get("phase2") or {}
    progress = dash.get("my_progress") or {}
    earnings = dash.get("earnings") or {}
    rewards_root = dash.get("rewards") or {}

    state = str(my_act.get("state") or "")
    show_invitee_tutorial = state == "pending"

    requirements_checklist: list[dict[str, Any]] = []
    checks = progress.get("checks") or {}
    req = dash.get("requirements") or ACTIVATION_REQUIREMENTS
    if checks:
        listen_need = int(req.get("listen_seconds") or 1800)
        like_need = int(req.get("likes") or 3)
        comment_need = int(req.get("comments") or 1)
        listen_sec = float(checks.get("listen_seconds") or 0)
        requirements_checklist = [
            {
                "id": "email_verified",
                "label": "Verify email",
                "done": bool(checks.get("email_verified")),
                "detail": "",
            },
            {
                "id": "profile_picture",
                "label": "Profile picture",
                "done": bool(checks.get("profile_picture")),
                "detail": "",
            },
            {
                "id": "listen_seconds",
                "label": "Listen 30 minutes",
                "done": listen_sec >= listen_need,
                "detail": f"{round(listen_sec / 60, 1)}m",
            },
            {
                "id": "likes",
                "label": "Like 3 tracks",
                "done": int(checks.get("likes") or 0) >= like_need,
                "detail": str(int(checks.get("likes") or 0)),
            },
            {
                "id": "comments",
                "label": "Comment once",
                "done": int(checks.get("comments") or 0) >= comment_need,
                "detail": str(int(checks.get("comments") or 0)),
            },
        ]

    return {
        "show_tutorial": show_invitee_tutorial,
        "tutorial_kind": "invitee" if show_invitee_tutorial else None,
        "invite_code": dash.get("invite_code"),
        "share_url": invite_url_for_user(user, base_url),
        "inviter_username": p2.get("your_inviter_username"),
        "activation_state": state or None,
        "activation_id": my_act.get("id"),
        "progress_percent": progress.get("percent"),
        "requirements_checklist": requirements_checklist,
        "rewards": {
            "you_as_invitee": p2.get("you_receive_as_invitee") or [],
            "your_inviter_gets": p2.get("your_inviter_receives") or [],
            "friends_get_when_you_invite": p2.get("friend_receives") or [],
            "you_get_per_invite": p2.get("you_receive_as_inviter") or [],
            "cascade_note": p2.get("cascade_note"),
            "cascade_preview": (p2.get("cascade_depth_preview") or [])[:4],
            "rooted_invitee": rewards_root.get("rooted_invitee"),
            "rooted_inviter": rewards_root.get("rooted_inviter"),
            "top313": rewards_root.get("top313"),
        },
        "earnings": earnings,
        "stats": {
            "validated_nodes": dash.get("validated_nodes"),
            "pending_nodes": dash.get("pending_nodes"),
            "rooted_nodes": dash.get("rooted_nodes"),
            "network_rank": dash.get("network_rank"),
        },
        "primary_role": dash.get("primary_role"),
    }


def _decimal_dict(amounts: dict) -> dict[str, Decimal]:
    return {k: Decimal(str(v)) for k, v in amounts.items() if v}


def _merge_user_role_meta(user, **updates) -> None:
    """Preserve list-style signup roles while adding seed-node flags."""
    try:
        from routes.helpers.helpers_complete import _normalize_role_meta
        from sqlalchemy.orm.attributes import flag_modified

        meta = _normalize_role_meta(getattr(user, "role_in_music_industry", None))
        meta.update(updates)
        user.role_in_music_industry = meta
        flag_modified(user, "role_in_music_industry")
    except Exception:
        logger.debug("role_in_music_industry merge skipped", exc_info=True)


def _record_chain_event(
    session,
    user,
    reason: str,
    amounts: dict[str, Decimal],
    *,
    invitation_id: int | None = None,
    role: str | None = None,
    extra: dict | None = None,
    action_block=None,
) -> None:
    """Mint balances + Isystem3 txs + logs (via community reward pipeline)."""
    from musicchain.network.community_reward_pipeline import mint_community_reward

    mint_community_reward(
        session,
        user,
        amounts,
        reason=reason,
        role=role or "",
        invitation_id=invitation_id,
        extra=extra,
        action_block=action_block,
    )


def register_invitation(session, inviter, invitee, invite_code: str):
    from musicchain.models.network_node_store import NetworkNodeInvitation

    existing = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == int(invitee.id))
        .first()
    )
    if existing:
        return existing

    row = NetworkNodeInvitation(
        inviter_id=int(inviter.id),
        invitee_id=int(invitee.id),
        invite_code=(invite_code or "").strip()[:64],
        state="pending",
        progress_json=_progress_for_user(session, invitee),
    )
    session.add(row)
    try:
        from routes.helpers.system_alerts import notify_new_user_invite

        notify_new_user_invite(
            session,
            int(inviter.id),
            int(invitee.id),
            str(getattr(invitee, "username", "") or "New user"),
        )
    except Exception:
        logger.debug("new-user system alert skipped", exc_info=True)
    return row


def repair_invitation_from_meta(session, invitee):
    """
    Backfill invitation rows when signup stored referrer_code but lookup failed
    (e.g. MC- codes before find_user_by_invite_code existed).
    """
    from musicchain.models.network_node_store import NetworkNodeInvitation

    if not invitee:
        return None

    existing = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == int(invitee.id))
        .first()
    )
    if existing:
        return existing

    meta = getattr(invitee, "role_in_music_industry", None) or {}
    if not isinstance(meta, dict):
        return None

    referral_code = (meta.get("referrer_code") or meta.get("referral_code") or "").strip()
    if not referral_code:
        return None

    inviter = find_user_by_invite_code(referral_code)
    if not inviter or int(inviter.id) == int(invitee.id):
        return None

    return register_invitation(session, inviter, invitee, referral_code)


def try_validate_invitation(session, invitee) -> dict[str, Any] | None:
    """Run Phase 1 checks; mint small Phase 2 rewards once when complete."""
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation

    row = (
        session.query(NetworkNodeInvitation)
        .filter(
            NetworkNodeInvitation.invitee_id == int(invitee.id),
            NetworkNodeInvitation.state == "pending",
        )
        .with_for_update()
        .first()
    )
    if not row:
        return None
    if int(row.inviter_id) == int(invitee.id):
        logger.warning("Seed-node self-referral rejected for user_id=%s", invitee.id)
        return None

    progress = _progress_for_user(session, invitee)
    row.progress_json = progress
    if not progress.get("complete"):
        return {"state": "pending", "progress": progress}

    inviter = session.query(User).filter(User.id == int(row.inviter_id)).with_for_update().first()
    if not inviter:
        logger.warning("Seed-node validation missing inviter_id=%s", row.inviter_id)
        return None

    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed
    if not enforce_guardian_or_fail_closed(session, user_id=int(inviter.id), scope="referral").allowed:
        return {"state": "guardian_restricted"}
    if not enforce_guardian_or_fail_closed(session, user_id=int(invitee.id), scope="referral").allowed:
        return {"state": "guardian_restricted"}

    try:
        with session.begin_nested():
            now = datetime.utcnow()
            invitee_amounts = _decimal_dict(REWARD_INVITEE)
            inviter_amounts = inviter_reward_amounts(inviter)
            invitee_reward_str = {k: str(v) for k, v in invitee_amounts.items()}
            inviter_reward_str = {k: str(v) for k, v in inviter_amounts.items()}

            _record_chain_event(
                session,
                invitee,
                REWARD_CHAIN_EVENT,
                invitee_amounts,
                invitation_id=int(row.id),
                role="invitee",
                extra={"inviter_id": int(inviter.id)},
            )
            _record_chain_event(
                session,
                inviter,
                REWARD_CHAIN_EVENT,
                inviter_amounts,
                invitation_id=int(row.id),
                role="inviter",
                extra={
                    "invitee_id": int(invitee.id),
                    "inviter_role": _primary_role(inviter),
                },
            )

            try:
                from action_block_factory import ActionBlockFactory

                seed_block = ActionBlockFactory.create_seed_node_validated_block(
                    invitee_id=int(invitee.id),
                    inviter_id=int(inviter.id),
                    invitation_id=int(row.id),
                    invitee_username=str(invitee.username or ""),
                    inviter_username=str(inviter.username or ""),
                    invitee_rewards=invitee_reward_str,
                    inviter_rewards=inviter_reward_str,
                )
                ActionBlockFactory.stage_action_block(session, seed_block)
                try:
                    from action_block_transactions import enrich_action_block_with_transactions

                    enrich_action_block_with_transactions(seed_block, commit=False)
                except Exception:
                    logger.debug("Seed-node ActionBlock enrich skipped", exc_info=True)
            except Exception:
                logger.warning("Seed-node ActionBlock skipped", exc_info=True)

            _pay_cascade_rewards(session, invitee, row)

            row.state = "validated"
            row.validated_at = now
            existing_rewards = dict(row.rewards_json) if isinstance(row.rewards_json, dict) else {}
            existing_rewards.update({
                "invitee": invitee_reward_str,
                "inviter": inviter_reward_str,
                "inviter_role": _primary_role(inviter),
                "validated_listen_seconds": progress["checks"]["listen_seconds"],
            })
            row.rewards_json = existing_rewards

            try:
                from musicchain.network.community_reward_pipeline import format_reward_alert
                from musicchain.test_pilot.service import notify_seed_node_event

                notify_seed_node_event(
                    session,
                    int(inviter.id),
                    f"🌱 Node validated — {invitee.username} joined your network tree",
                    format_reward_alert(inviter_amounts),
                )
                notify_seed_node_event(
                    session,
                    int(invitee.id),
                    "🌱 Your node is validated on the MusicChain network",
                    format_reward_alert(invitee_amounts),
                )
            except Exception:
                pass

            _merge_user_role_meta(
                invitee,
                referral_awarded=True,
                node_validated_at=now.isoformat(),
            )

            try_rooted_promotion(session, invitation=row)
            try_top313_milestone(session, inviter)

        return {
            "state": "validated",
            "progress": progress,
            "rewards": row.rewards_json,
        }
    except Exception:
        logger.exception("Seed-node validation failed for invitee_id=%s", invitee.id)
        return {"state": "error", "progress": progress, "message": "Validation could not complete. Try again."}


def _invitee_still_rooted(session, invitee, row) -> bool:
    progress = _progress_for_user(session, invitee)
    checks = progress.get("checks") or {}
    if not checks.get("email_verified") or not checks.get("profile_picture"):
        return False
    baseline = float((row.rewards_json or {}).get("validated_listen_seconds") or 0)
    if baseline <= 0:
        baseline = float(ACTIVATION_REQUIREMENTS["listen_seconds"])
    return float(checks.get("listen_seconds") or 0) >= baseline + ROOTED_EXTRA_LISTEN_SECONDS


def try_rooted_promotion(session, invitation=None, user=None) -> dict[str, Any] | None:
    """30-day rooted bonus when invitee stays active."""
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.security.reward_guard import acquire_reward_idempotency_key

    if invitation is None and user is not None:
        invitation = (
            session.query(NetworkNodeInvitation)
            .filter(
                NetworkNodeInvitation.invitee_id == int(user.id),
                NetworkNodeInvitation.state == "validated",
            )
            .with_for_update()
            .first()
        )
    elif invitation is not None:
        invitation = (
            session.query(NetworkNodeInvitation)
            .filter(NetworkNodeInvitation.id == int(invitation.id))
            .with_for_update()
            .first()
        )
    if not invitation or invitation.state != "validated" or not invitation.validated_at:
        return None

    rooted_cutoff = invitation.validated_at + timedelta(days=ROOTED_DAYS)
    if datetime.utcnow() < rooted_cutoff:
        return {"state": "validated", "rooted_in_days": (rooted_cutoff - datetime.utcnow()).days}

    invitee = session.query(User).filter(User.id == int(invitation.invitee_id)).with_for_update().first()
    inviter = session.query(User).filter(User.id == int(invitation.inviter_id)).with_for_update().first()
    if not invitee or not inviter:
        return None
    if not _invitee_still_rooted(session, invitee, invitation):
        invitation.state = "dormant"
        return {"state": "dormant"}

    claimed, _ = acquire_reward_idempotency_key(
        session,
        scope="seed_node_rooted",
        idempotency_key=f"invitation:{int(invitation.id)}",
        user_id=int(inviter.id),
        event_type=REWARD_ROOTED_CHAIN_EVENT,
    )
    if not claimed:
        return {"state": invitation.state, "rewards": (invitation.rewards_json or {}).get("rooted")}

    now = datetime.utcnow()
    invitee_amounts = _decimal_dict(REWARD_ROOTED_INVITEE)
    inviter_amounts = inviter_rooted_reward_amounts(inviter)

    _record_chain_event(
        session,
        invitee,
        REWARD_ROOTED_CHAIN_EVENT,
        invitee_amounts,
        invitation_id=int(invitation.id),
        role="invitee",
    )
    _record_chain_event(
        session,
        inviter,
        REWARD_ROOTED_CHAIN_EVENT,
        inviter_amounts,
        invitation_id=int(invitation.id),
        role="inviter",
        extra={"inviter_role": _primary_role(inviter)},
    )

    invitation.state = "rooted"
    invitation.rooted_at = now
    rewards = dict(invitation.rewards_json or {})
    rewards["rooted"] = {
        "invitee": {k: str(v) for k, v in invitee_amounts.items()},
        "inviter": {k: str(v) for k, v in inviter_amounts.items()},
    }
    invitation.rewards_json = rewards

    try_top313_milestone(session, inviter)
    return {"state": "rooted", "rewards": rewards.get("rooted")}


def inviter_growth_rank(session, inviter_id: int) -> tuple[int | None, int]:
    """Rank by validated + rooted nodes (1 = highest)."""
    from musicchain.models.network_node_store import NetworkNodeInvitation

    cnt_expr = func.count(NetworkNodeInvitation.id)
    rows = (
        session.query(
            NetworkNodeInvitation.inviter_id,
            cnt_expr.label("cnt"),
        )
        .filter(NetworkNodeInvitation.state.in_(("validated", "rooted")))
        .group_by(NetworkNodeInvitation.inviter_id)
        .order_by(desc(cnt_expr))
        .all()
    )
    for rank, (uid, cnt) in enumerate(rows, start=1):
        if int(uid) == int(inviter_id):
            return rank, int(cnt)
    return None, 0


def try_top313_milestone(session, inviter) -> dict[str, Any] | None:
    """One-time reward when inviter ranks in top 313 network growers."""
    from blockchain_models import User
    from musicchain.security.reward_guard import acquire_reward_idempotency_key

    if not inviter:
        return None
    inviter = session.query(User).filter(User.id == int(inviter.id)).with_for_update().first()
    if not inviter:
        return None

    meta = getattr(inviter, "role_in_music_industry", None) or {}
    if not isinstance(meta, dict):
        meta = {}
    if meta.get("network_top313_awarded"):
        return None

    rank, count = inviter_growth_rank(session, int(inviter.id))
    if rank is None or rank > TOP313_LIMIT or count < 1:
        return None

    claimed, _ = acquire_reward_idempotency_key(
        session,
        scope="seed_node_top313",
        idempotency_key=f"user:{int(inviter.id)}",
        user_id=int(inviter.id),
        event_type=REWARD_TOP313_EVENT,
    )
    if not claimed:
        return None

    amounts = _decimal_dict(REWARD_TOP313)
    _record_chain_event(
        session,
        inviter,
        REWARD_TOP313_EVENT,
        amounts,
        role="inviter",
        extra={"rank": rank, "validated_nodes": count},
    )

    _merge_user_role_meta(
        inviter,
        network_top313_awarded=True,
        network_top313_rank=rank,
        network_top313_at=datetime.utcnow().isoformat(),
    )

    return {"state": "top313", "rank": rank, "rewards": {k: str(v) for k, v in amounts.items()}}


def process_inviter_lifecycle(session, inviter) -> list[dict[str, Any]]:
    """Check rooted promotions + Top313 for all branches of an inviter."""
    from musicchain.models.network_node_store import NetworkNodeInvitation

    results: list[dict[str, Any]] = []
    rows = (
        session.query(NetworkNodeInvitation)
        .filter(
            NetworkNodeInvitation.inviter_id == int(inviter.id),
            NetworkNodeInvitation.state == "validated",
        )
        .all()
    )
    for row in rows:
        outcome = try_rooted_promotion(session, invitation=row)
        if outcome:
            results.append(outcome)

    top313 = try_top313_milestone(session, inviter)
    if top313:
        results.append(top313)
    return results


def count_validated_nodes(session, inviter_id: int) -> int:
    from musicchain.models.network_node_store import NetworkNodeInvitation

    return int(
        session.query(func.count(NetworkNodeInvitation.id))
        .filter(
            NetworkNodeInvitation.inviter_id == int(inviter_id),
            NetworkNodeInvitation.state.in_(("validated", "rooted")),
        )
        .scalar()
        or 0
    )


def count_rooted_nodes(session, inviter_id: int) -> int:
    from musicchain.models.network_node_store import NetworkNodeInvitation

    return int(
        session.query(func.count(NetworkNodeInvitation.id))
        .filter(
            NetworkNodeInvitation.inviter_id == int(inviter_id),
            NetworkNodeInvitation.state == "rooted",
        )
        .scalar()
        or 0
    )


def badge_for_validated_count(count: int) -> dict | None:
    earned = None
    for threshold, slug, label in INVITE_BADGES:
        if count >= threshold:
            earned = {"threshold": threshold, "slug": slug, "label": label}
    return earned


def build_network_tree(session, root_user_id: int, depth: int = 3) -> dict:
    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation

    visited: set[int] = set()

    def node_for(user_id: int, level: int) -> dict:
        uid = int(user_id)
        if uid in visited:
            return {"id": uid, "username": "?", "children": []}
        visited.add(uid)
        user = session.get(User, uid)
        if not user:
            return {"id": uid, "username": "?", "children": []}
        children = []
        if level < depth:
            rows = (
                session.query(NetworkNodeInvitation)
                .filter(
                    NetworkNodeInvitation.inviter_id == uid,
                    NetworkNodeInvitation.state.in_(("validated", "rooted", "pending", "dormant")),
                )
                .order_by(NetworkNodeInvitation.created_at.asc())
                .all()
            )
            for row in rows:
                child_id = int(row.invitee_id)
                if child_id in visited:
                    continue
                child = node_for(child_id, level + 1)
                child["state"] = row.state
                children.append(child)
        return {
            "id": int(user.id),
            "username": user.username,
            "state": "root",
            "children": children,
        }

    return node_for(int(root_user_id), 0)


def dashboard_payload(session, user) -> dict[str, Any]:
    from musicchain.models.network_node_store import NetworkNodeInvitation

    uid = int(user.id)
    repair_invitation_from_meta(session, user)
    try:
        process_inviter_lifecycle(session, user)
    except Exception:
        logger.exception("Seed-node inviter lifecycle skipped for user_id=%s", uid)

    validated = count_validated_nodes(session, uid)
    rooted = count_rooted_nodes(session, uid)
    rank, rank_count = inviter_growth_rank(session, uid)
    meta = getattr(user, "role_in_music_industry", None) or {}
    top313_awarded = bool(isinstance(meta, dict) and meta.get("network_top313_awarded"))

    pending = int(
        session.query(func.count(NetworkNodeInvitation.id))
        .filter(
            NetworkNodeInvitation.inviter_id == uid,
            NetworkNodeInvitation.state == "pending",
        )
        .scalar()
        or 0
    )
    my_invitation = (
        session.query(NetworkNodeInvitation)
        .filter(NetworkNodeInvitation.invitee_id == uid)
        .first()
    )
    my_progress = _progress_for_user(session, user) if my_invitation else None
    primary_role = _primary_role(user)
    invitee_amounts = _decimal_dict(REWARD_INVITEE)
    inviter_amounts = inviter_reward_amounts(user)

    phase2: dict[str, Any] = {
        "friend_receives": format_reward_lines(invitee_amounts),
        "you_receive_as_inviter": format_reward_lines(inviter_amounts),
        "show_as_invitee": False,
    }
    if my_invitation:
        from blockchain_models import User

        inviter_user = session.get(User, int(my_invitation.inviter_id))
        if inviter_user:
            inviter_of_me = inviter_reward_amounts(inviter_user)
            phase2["show_as_invitee"] = True
            phase2["your_inviter_username"] = inviter_user.username
            phase2["your_inviter_role"] = _primary_role(inviter_user)
            phase2["you_receive_as_invitee"] = format_reward_lines(invitee_amounts)
            phase2["your_inviter_receives"] = format_reward_lines(inviter_of_me)

    phase2["cascade_depth_preview"] = cascade_depth_preview(user)
    phase2["cascade_note"] = (
        "Friends of friends pay upstream too: −3% of your inviter rate per hop (min 1%). "
        "Example: you invite B, B invites C — when C validates you earn 97% of your direct inviter payout."
    )

    earnings = build_earnings_breakdown(session, user)

    return {
        "invite_code": invite_code_for_user(user),
        "validated_nodes": validated,
        "rooted_nodes": rooted,
        "pending_nodes": pending,
        "badge": badge_for_validated_count(validated),
        "badges": [
            {"threshold": t, "slug": s, "label": l, "earned": validated >= t}
            for t, s, l in INVITE_BADGES
        ],
        "my_activation": my_invitation.to_dict() if my_invitation else None,
        "my_progress": my_progress,
        "tree": build_network_tree(session, uid, depth=4),
        "requirements": ACTIVATION_REQUIREMENTS,
        "primary_role": primary_role,
        "network_rank": rank,
        "network_rank_nodes": rank_count,
        "top313": {
            "limit": TOP313_LIMIT,
            "in_top": rank is not None and rank <= TOP313_LIMIT,
            "awarded": top313_awarded,
            "rank": rank,
        },
        "rewards": {
            "invitee": reward_amounts_ui(invitee_amounts),
            "inviter_base": reward_amounts_ui(_decimal_dict(REWARD_INVITER_BASE)),
            "inviter_for_you": reward_amounts_ui(inviter_amounts),
            "rooted_invitee": reward_amounts_ui(_decimal_dict(REWARD_ROOTED_INVITEE)),
            "rooted_inviter": reward_amounts_ui(inviter_rooted_reward_amounts(user)),
            "top313": {k: str(v) for k, v in REWARD_TOP313.items()},
            "phase2": phase2,
        },
        "earnings": earnings,
        "role_reward_hint": {
            "creator": "Gas instead of fuel on your inviter bonus",
            "activist": "Fuel on your inviter bonus",
            "contributor": "Fuel and gas on your inviter bonus",
            "label": "Fuel on your inviter bonus",
        },
    }
