"""Restore user resources after a platform refresh (by email)."""

from __future__ import annotations

import logging
from typing import Any

from musicchain.continuity.store import ContinuityStore, normalize_email
from musicchain.platform_version import PLATFORM_VERSION, PLATFORM_VERSION_LABEL

logger = logging.getLogger(__name__)


def _summary_lines(payload: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    resources = payload.get("resources") or {}
    if float(resources.get("mccc_balance") or 0) > 0:
        lines.append(f"💎 McCC — {float(resources['mccc_balance']):,.6f}")
    if float(resources.get("fuel_balance") or 0) > 0:
        lines.append(f"⛽ Fuel — {float(resources['fuel_balance']):,.2f}")
    if float(resources.get("gas_balance") or 0) > 0:
        lines.append(f"🛢️ Gas — {float(resources['gas_balance']):,.2f}")
    if float(resources.get("itc_balance") or 0) > 0:
        lines.append(f"✨ ITC — {float(resources['itc_balance']):,.6f}")
    if float(resources.get("pinteraction_balance") or 0) > 0:
        lines.append(f"⚡ PIA — {float(resources['pinteraction_balance']):,.0f}")
    if float(resources.get("tinteraction_balance") or 0) > 0:
        lines.append(f"📼 TIA — {float(resources['tinteraction_balance']):,.0f}")

    community = payload.get("community_rewards") or {}
    comm_parts = []
    for key, label in (("mccc", "McCC"), ("itc", "ITC"), ("fuel", "Fuel"), ("gas", "Gas")):
        val = float(community.get(key) or 0)
        if val > 0:
            comm_parts.append(f"{label} {val:,.6f}")
    if comm_parts:
        lines.append("🌱 Seed / Test Pilot rewards — " + " · ".join(comm_parts))

    pilot = payload.get("test_pilot") or {}
    if pilot.get("enrolled"):
        profile = pilot.get("profile") or {}
        lines.append(
            f"🧪 Test Pilot — Lv {profile.get('level', 1)} · "
            f"{pilot.get('contributions_count', 0)} contributions"
        )

    playtime = payload.get("playtime_snapshot") or {}
    if float(playtime.get("total_received_playtime") or 0) > 0:
        lines.append(
            f"🎧 Received playtime — {float(playtime['total_received_playtime']):,.0f}s"
        )
    if float(playtime.get("total_given_playtime") or 0) > 0:
        lines.append(
            f"🎧 Given playtime — {float(playtime['total_given_playtime']):,.0f}s"
        )

    interactions = payload.get("interaction_snapshot") or {}
    interaction_bits = []
    for key, label in (
        ("like_count", "likes recv"),
        ("likening_count", "likes given"),
        ("boost_count", "boosts recv"),
        ("boosting_count", "boosts given"),
        ("download_count", "downloads recv"),
        ("comment_count", "comments recv"),
    ):
        val = int(interactions.get(key) or 0)
        if val > 0:
            interaction_bits.append(f"{label} {val}")
    if interaction_bits:
        lines.append("⚡ Interactions — " + " · ".join(interaction_bits[:6]))

    tracks = payload.get("tracks_snapshot") or []
    if tracks:
        lines.append(f"🎵 Tracks — {len(tracks)} preserved")
    return lines


def continuity_status_for_user(
    user,
    store: ContinuityStore | None = None,
    session=None,
) -> dict[str, Any]:
    store = store or ContinuityStore()
    active = store.active_reset()
    if not active:
        return {"show_restore": False, "platform_version": PLATFORM_VERSION}

    email = normalize_email(getattr(user, "email", "") or "")
    row = store.snapshot_for_email(email, reset_id=active.reset_id)
    if not row:
        return {
            "show_restore": False,
            "platform_version": active.platform_version,
            "reset_at": active.reset_at,
        }

    payload = row.get("payload") or {}
    base = {
        "platform_version": active.platform_version,
        "platform_version_label": PLATFORM_VERSION_LABEL,
        "reset_at": active.reset_at,
        "legacy_username": row.get("username"),
        "legacy_user_id": row.get("legacy_user_id"),
        "summary_lines": _summary_lines(payload),
        "not_restored": payload.get("not_restored")
        or ["listenings", "playtime", "listening_history"],
        "test_pilot": payload.get("test_pilot") or {},
        "seed_node": payload.get("seed_node") or {},
        "community_rewards": payload.get("community_rewards") or {},
    }

    if not row.get("restored_at"):
        return {"show_restore": True, **base}

    from musicchain.continuity.claim_followup import continuity_followup_status

    followup = continuity_followup_status(session, user, store)
    return {
        "show_restore": False,
        "show_claim_upgrade": followup.get("show_claim_upgrade", False),
        "show_continuity_modal": followup.get("show_continuity_modal", False),
        "needs_invite_prompt": followup.get("needs_invite_prompt", False),
        "new_era_freebie": followup.get("new_era_freebie"),
        "invite_prompt": followup.get("invite_prompt"),
        **base,
    }


def _apply_resources(user, resources: dict[str, Any]) -> dict[str, Any]:
    from musicchain.continuity.resources import merge_restored_resources

    return merge_restored_resources(user, resources)


def _restore_test_pilot(session, user, pilot: dict[str, Any]) -> None:
    if not pilot.get("enrolled"):
        return
    try:
        from musicchain.models.test_pilot_store import TestPilotProfile

        profile_data = pilot.get("profile") or {}
        row = session.get(TestPilotProfile, int(user.id))
        if not row:
            row = TestPilotProfile(user_id=int(user.id))
            session.add(row)
        row.is_enrolled = True
        row.level = int(profile_data.get("level") or row.level or 1)
        row.xp = int(profile_data.get("xp") or row.xp or 0)
        row.reputation_score = int(profile_data.get("reputation_score") or row.reputation_score or 0)
        row.accepted_reports = int(profile_data.get("accepted_reports") or 0)
        row.suggestions_submitted = int(profile_data.get("suggestions_submitted") or 0)
        row.suggestions_implemented = int(profile_data.get("suggestions_implemented") or 0)
        row.member_since_version = str(profile_data.get("member_since_version") or PLATFORM_VERSION)
        row.badge_slug = str(profile_data.get("badge_slug") or "test_pilot")
        features = profile_data.get("features_helped")
        if features is not None:
            row.features_helped_json = {"features": features}
    except Exception as exc:
        logger.warning("Test pilot restore skipped: %s", exc)


def _restore_seed_node(session, user, seed_node: dict[str, Any]) -> dict[str, Any]:
    """Re-link invitation when inviter already re-registered."""
    result: dict[str, Any] = {"invitee_relinked": False, "pending_inviters": 0}
    try:
        from blockchain_models import User
        from musicchain.models.network_node_store import NetworkNodeInvitation
        from musicchain.network.node_activation import register_invitation

        invitee = seed_node.get("as_invitee")
        if invitee and invitee.get("inviter_email"):
            inviter = (
                session.query(User)
                .filter(User.email.ilike(invitee["inviter_email"]))
                .first()
            )
            existing = (
                session.query(NetworkNodeInvitation)
                .filter(NetworkNodeInvitation.invitee_id == int(user.id))
                .first()
            )
            if inviter and not existing:
                register_invitation(
                    session,
                    inviter,
                    user,
                    invitee.get("invite_code") or "",
                )
                row = (
                    session.query(NetworkNodeInvitation)
                    .filter(NetworkNodeInvitation.invitee_id == int(user.id))
                    .first()
                )
                if row and invitee.get("state"):
                    row.state = str(invitee["state"])
                    row.rewards_json = invitee.get("rewards") or {}
                result["invitee_relinked"] = True

        pending = 0
        for link in seed_node.get("as_inviter") or []:
            if not link.get("invitee_email"):
                continue
            invitee_user = (
                session.query(User)
                .filter(User.email.ilike(link["invitee_email"]))
                .first()
            )
            if not invitee_user:
                pending += 1
                continue
            exists = (
                session.query(NetworkNodeInvitation)
                .filter(NetworkNodeInvitation.invitee_id == int(invitee_user.id))
                .first()
            )
            if exists:
                continue
            register_invitation(
                session,
                user,
                invitee_user,
                link.get("invite_code") or "",
            )
        result["pending_inviters"] = pending
    except Exception as exc:
        logger.warning("Seed node restore skipped: %s", exc)
    return result


def _apply_continuity_profile(session, user, payload: dict[str, Any]) -> dict[str, Any]:
    from musicchain.continuity.snapshots import apply_playtime_to_user, restore_user_tracks

    apply_playtime_to_user(user, payload.get("playtime_snapshot") or {})
    track_result = restore_user_tracks(session, user, payload.get("tracks_snapshot") or [])
    return track_result


def apply_continuity_restore(session, user, store: ContinuityStore | None = None) -> dict[str, Any]:
    store = store or ContinuityStore()
    active = store.active_reset()
    if not active:
        return {"success": False, "error": "No active continuity reset."}

    email = normalize_email(getattr(user, "email", "") or "")
    row = store.snapshot_for_email(email, reset_id=active.reset_id)
    if not row:
        return {"success": False, "error": "No saved snapshot for this account."}
    if row.get("restored_at"):
        from musicchain.continuity.claim_followup import apply_pending_followups

        return apply_pending_followups(session, user, store, vault_row=row)

    payload = row.get("payload") or {}
    resources = payload.get("resources") or {}
    from musicchain.continuity.resources import apply_restored_account

    apply_restored_account(user, payload.get("account") or {})
    breakdown = _apply_resources(user, resources)
    _restore_test_pilot(session, user, payload.get("test_pilot") or {})
    seed_result = _restore_seed_node(session, user, payload.get("seed_node") or {})
    track_result = _apply_continuity_profile(session, user, payload)

    try:
        from musicchain.continuity.migration_ledger import record_protocol_migration_restore

        record_protocol_migration_restore(
            session,
            user,
            breakdown,
            reset_id=active.reset_id,
            legacy_user_id=row.get("legacy_user_id"),
        )
    except Exception as exc:
        logger.warning("Migration ledger skipped: %s", exc)

    try:
        from musicchain.users.economic_node import promote_to_active_node

        if str(resources.get("economic_node_state") or "") == "active":
            promote_to_active_node(user, reason="continuity_restore")
    except Exception:
        pass

    session.commit()
    store.mark_restored(active.reset_id, email, int(user.id))

    invite_deadline = None
    invite_status: dict[str, Any] = {}
    try:
        from musicchain.continuity.invite_prompt import (
            notify_seed_node_after_claim,
            open_invite_window,
            invite_prompt_status,
        )

        invite_deadline = open_invite_window(user)
        session.commit()
        try:
            notify_seed_node_after_claim(session, user)
            session.commit()
        except Exception as exc:
            logger.warning("Seed-node notification skipped: %s", exc)
        invite_status = invite_prompt_status(session, user)
    except Exception as exc:
        logger.warning("Post-restore invite window skipped: %s", exc)

    return {
        "success": True,
        "message": f"Welcome back — balances claimed ({PLATFORM_VERSION_LABEL}).",
        "platform_version": active.platform_version,
        "summary_lines": _summary_lines(payload),
        "not_restored": payload.get("not_restored") or [],
        "seed_node": seed_result,
        "tracks": track_result,
        "balances_claimed": True,
        "invite_deadline": invite_deadline,
        "invite_prompt": invite_status,
        "needs_invite_prompt": bool(invite_status.get("show_invite_prompt")),
        "balances": {
            "mccc": float(getattr(user, "mccc_balance", 0) or 0),
            "fuel": float(getattr(user, "fuel_balance", 0) or 0),
            "gas": float(getattr(user, "gas_balance", 0) or 0),
            "itc": float(getattr(user, "itc_balance", 0) or 0),
        },
    }
