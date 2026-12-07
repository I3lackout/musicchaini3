"""Export user economic + community state before a MySQL refresh."""

from __future__ import annotations

import logging
from typing import Any

from musicchain.continuity.analytics_snapshot import capture_analytics_aggregates
from musicchain.continuity.filters import is_junk_username, should_preserve_member
from musicchain.continuity.store import ContinuityStore, normalize_email
from musicchain.platform_version import PLATFORM_VERSION

logger = logging.getLogger(__name__)


def _resource_snapshot(user) -> dict[str, float | int]:
    return {
        "mccc_balance": float(getattr(user, "mccc_balance", 0) or 0),
        "fuel_balance": float(getattr(user, "fuel_balance", 0) or 0),
        "gas_balance": float(getattr(user, "gas_balance", 0) or 0),
        "itc_balance": float(getattr(user, "itc_balance", 0) or 0),
        "money_balance": float(getattr(user, "money_balance", 0) or 0),
        "pinteraction_balance": int(getattr(user, "pinteraction_balance", 0) or 0),
        "tinteraction_balance": int(getattr(user, "tinteraction_balance", 0) or 0),
        "purchased_pinteractions": int(getattr(user, "purchased_pinteractions", 0) or 0),
        "purchased_tinteractions": int(getattr(user, "purchased_tinteractions", 0) or 0),
        "generated_pinteractions": int(getattr(user, "generated_pinteractions", 0) or 0),
        "generated_tinteractions": int(getattr(user, "generated_tinteractions", 0) or 0),
        "max_pinteraction_balance": int(getattr(user, "max_pinteraction_balance", 0) or 0),
        "max_tinteraction_balance": int(getattr(user, "max_tinteraction_balance", 0) or 0),
        "total_available_interaction_balance": int(
            getattr(user, "total_available_interaction_balance", 0) or 0
        ),
        "profile_interactions": int(getattr(user, "profile_interactions", 0) or 0),
        "track_interactions": int(getattr(user, "track_interactions", 0) or 0),
        "ad_interaction_points": float(getattr(user, "ad_interaction_points", 0) or 0),
        "ad_creator_interaction_points": float(
            getattr(user, "ad_creator_interaction_points", 0) or 0
        ),
        "free_mccc": float(getattr(user, "free_mccc", 0) or 0),
        "free_fuel": float(getattr(user, "free_fuel", 0) or 0),
        "free_gas": float(getattr(user, "free_gas", 0) or 0),
        "generated_fuel": float(getattr(user, "generated_fuel", 0) or 0),
        "generated_gas": float(getattr(user, "generated_gas", 0) or 0),
        "free_pinteractions": int(getattr(user, "free_pinteractions", 0) or 0),
        "free_tinteractions": int(getattr(user, "free_tinteractions", 0) or 0),
        "freebie_claimed_at": (
            user.freebie_claimed_at.isoformat()
            if getattr(user, "freebie_claimed_at", None)
            else None
        ),
        "economic_node_state": str(getattr(user, "economic_node_state", "ghost") or "ghost"),
    }


def _community_reward_totals(session, user_id: int) -> dict[str, float]:
    totals = {"mccc": 0.0, "itc": 0.0, "fuel": 0.0, "gas": 0.0}
    try:
        from musicchain.network.community_reward_pipeline import COMMUNITY_REWARD_REASONS
        from blockchain_models import MusicChainLog

        rows = (
            session.query(MusicChainLog)
            .filter(
                MusicChainLog.user_id == int(user_id),
                MusicChainLog.reason.in_(COMMUNITY_REWARD_REASONS),
            )
            .all()
        )
        for row in rows:
            totals["mccc"] += float(getattr(row, "mccc_delta", 0) or 0)
            totals["itc"] += float(getattr(row, "itc_delta", 0) or 0)
            totals["fuel"] += float(getattr(row, "fuel_delta", 0) or 0)
            totals["gas"] += float(getattr(row, "gas_delta", 0) or 0)
    except Exception as exc:
        logger.debug("community reward totals skipped: %s", exc)
    return totals


def _test_pilot_snapshot(session, user_id: int) -> dict[str, Any]:
    out: dict[str, Any] = {"enrolled": False}
    try:
        from musicchain.models.test_pilot_store import (
            TestPilotCampaignJoin,
            TestPilotContribution,
            TestPilotProfile,
            TestPilotSurveyResponse,
        )

        profile = session.get(TestPilotProfile, int(user_id))
        if profile:
            out["enrolled"] = bool(profile.is_enrolled)
            out["profile"] = profile.to_dict()
        contributions = (
            session.query(TestPilotContribution)
            .filter(TestPilotContribution.user_id == int(user_id))
            .count()
        )
        surveys = (
            session.query(TestPilotSurveyResponse)
            .filter(TestPilotSurveyResponse.user_id == int(user_id))
            .count()
        )
        joins = (
            session.query(TestPilotCampaignJoin)
            .filter(TestPilotCampaignJoin.user_id == int(user_id))
            .count()
        )
        out["contributions_count"] = int(contributions)
        out["surveys_count"] = int(surveys)
        out["campaign_joins_count"] = int(joins)
    except Exception as exc:
        logger.debug("test pilot snapshot skipped: %s", exc)
    return out


def _seed_node_snapshot(session, user, email_by_id: dict[int, str]) -> dict[str, Any]:
    out: dict[str, Any] = {"as_inviter": [], "as_invitee": None}
    try:
        from musicchain.models.network_node_store import NetworkNodeInvitation

        uid = int(user.id)
        as_inviter = (
            session.query(NetworkNodeInvitation)
            .filter(NetworkNodeInvitation.inviter_id == uid)
            .all()
        )
        for row in as_inviter:
            invitee_email = email_by_id.get(int(row.invitee_id))
            out["as_inviter"].append(
                {
                    "invitee_email": invitee_email,
                    "invite_code": row.invite_code,
                    "state": row.state,
                    "rewards": row.rewards_json or {},
                    "validated_at": row.validated_at.isoformat() if row.validated_at else None,
                    "rooted_at": row.rooted_at.isoformat() if row.rooted_at else None,
                }
            )
        invitee_row = (
            session.query(NetworkNodeInvitation)
            .filter(NetworkNodeInvitation.invitee_id == uid)
            .first()
        )
        if invitee_row:
            out["as_invitee"] = {
                "inviter_email": email_by_id.get(int(invitee_row.inviter_id)),
                "invite_code": invitee_row.invite_code,
                "state": invitee_row.state,
                "rewards": invitee_row.rewards_json or {},
                "validated_at": invitee_row.validated_at.isoformat() if invitee_row.validated_at else None,
                "rooted_at": invitee_row.rooted_at.isoformat() if invitee_row.rooted_at else None,
            }
    except Exception as exc:
        logger.debug("seed node snapshot skipped: %s", exc)
    return out


def _account_snapshot(user) -> dict[str, Any]:
    return {
        "email": normalize_email(getattr(user, "email", "") or ""),
        "username": (getattr(user, "username", "") or "").strip(),
        "password_hash": getattr(user, "password_hash", "") or "",
        "is_verified": bool(getattr(user, "is_verified", False)),
        "email_verified": bool(getattr(user, "email_verified", False)),
        "is_admin": bool(getattr(user, "is_admin", False)),
    }


def build_user_payload(session, user, email_by_id: dict[int, str]) -> dict[str, Any]:
    from musicchain.continuity.member_row import (
        playtime_snapshot_for_user,
        resource_summary_from_dict,
    )
    from musicchain.continuity.snapshots import (
        capture_interaction_snapshot,
        capture_tracks_snapshot,
    )

    community = _community_reward_totals(session, int(user.id))
    test_pilot = _test_pilot_snapshot(session, int(user.id))
    seed_node = _seed_node_snapshot(session, user, email_by_id)
    resources = _resource_snapshot(user)
    playtime = playtime_snapshot_for_user(user)
    tracks = capture_tracks_snapshot(session, int(user.id))
    interactions = capture_interaction_snapshot(user)
    from musicchain.continuity.epochs import current_epoch, migration_context
    from musicchain.continuity.resources import decompose_pre_balance

    return {
        "account": _account_snapshot(user),
        "resources": resources,
        "resource_summary": resource_summary_from_dict(resources),
        "pre_balance_snapshot": decompose_pre_balance(resources),
        "playtime_snapshot": playtime,
        "interaction_snapshot": interactions,
        "tracks_snapshot": tracks,
        "epoch_snapshot": {
            "captured_epoch": 1,
            "captured_epoch_label": migration_context(from_epoch=1)["from_epoch_label"],
            "target_epoch": current_epoch(),
        },
        "analytics_aggregates": capture_analytics_aggregates(user),
        "community_rewards": community,
        "test_pilot": test_pilot,
        "seed_node": seed_node,
        "not_restored": [
            "listening_history_rows",
            "session_tokens",
            "per_track_ledger_replay",
            "interaction_ledger_rows",
        ],
    }


def export_continuity_snapshot(
    session,
    *,
    platform_version: str = PLATFORM_VERSION,
    previous_platform_version: str | None = None,
    notes: str | None = None,
    store: ContinuityStore | None = None,
) -> dict[str, Any]:
    from blockchain_models import User

    store = store or ContinuityStore()
    reset_id = store.begin_reset(
        platform_version,
        previous_platform_version=previous_platform_version,
        notes=notes,
    )

    users = session.query(User).filter(User.is_deleted.is_(False)).all()
    email_by_id = {
        int(u.id): normalize_email(getattr(u, "email", "") or "")
        for u in users
        if getattr(u, "email", None)
    }

    exported = 0
    skipped_unverified = 0
    skipped_junk = 0
    for user in users:
        username = (getattr(user, "username", "") or "").strip()
        if not should_preserve_member(user):
            if is_junk_username(username):
                skipped_junk += 1
            elif not getattr(user, "is_verified", False):
                skipped_unverified += 1
            continue

        username = (getattr(user, "username", "") or "").strip()
        email = normalize_email(getattr(user, "email", "") or "")
        payload = build_user_payload(session, user, email_by_id)
        store.upsert_user_snapshot(
            reset_id,
            email=email,
            username=username,
            legacy_user_id=int(user.id),
            payload=payload,
        )
        exported += 1

    store.finalize_reset(reset_id, exported)
    logger.info(
        "Continuity export reset_id=%s preserved=%s skipped_unverified=%s skipped_junk=%s version=%s",
        reset_id,
        exported,
        skipped_unverified,
        skipped_junk,
        platform_version,
    )
    return {
        "reset_id": reset_id,
        "platform_version": platform_version,
        "exported_users": exported,
        "skipped_unverified": skipped_unverified,
        "skipped_junk": skipped_junk,
        "store_path": str(store.path),
    }
