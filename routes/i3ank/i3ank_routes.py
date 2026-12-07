"""I³ank — Intelligent MusicChain Bank (observe · learn · simulate · apply policy)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, make_response, render_template, request
from flask_login import current_user, login_required

from extensions import csrf, db

logger = logging.getLogger(__name__)

from routes.helpers.guardian_guard import register_guardian_write_guard

i3ank_bp = Blueprint("i3ank", __name__)
register_guardian_write_guard(i3ank_bp, "rewards", label="I3ank")


def _load_payload():
    try:
        from musicchain.core.i3ank_engine import load_i3ank_payload

        return load_i3ank_payload(db.session)
    except Exception as exc:
        logger.warning("I³ank payload failed: %s", exc, exc_info=True)
        from musicchain.core.i3ank_engine import empty_i3ank_payload

        payload = empty_i3ank_payload()
        payload["active_policy"] = {
            "multipliers": {"MCCC_PER_SEC": 1.0, "FUEL_PER_SEC": 1.0, "GAS_PER_SEC": 1.0},
            "history": [],
        }
        return payload


def _is_admin() -> bool:
    return bool(getattr(current_user, "is_admin", False))


def _test_pilot_xp_snapshot() -> dict:
    """Return only the signed-in user's Test Pilot XP summary."""
    try:
        from musicchain.models.test_pilot_store import TestPilotProfile

        profile = db.session.get(TestPilotProfile, int(current_user.id))
        if not profile:
            return {"available": True, "enrolled": False, "xp": 0, "level": 1}
        return {
            "available": True,
            "enrolled": bool(profile.is_enrolled),
            "xp": int(profile.xp or 0),
            "level": int(profile.level or 1),
            "reputation_score": int(profile.reputation_score or 0),
            "accepted_reports": int(profile.accepted_reports or 0),
            "suggestions_submitted": int(profile.suggestions_submitted or 0),
            "suggestions_implemented": int(profile.suggestions_implemented or 0),
        }
    except Exception as exc:
        logger.debug("Test Pilot XP snapshot unavailable: %s", exc, exc_info=True)
        return {"available": False, "enrolled": False, "xp": 0, "level": 1}


@i3ank_bp.route("/i3ank/", strict_slashes=False)
@i3ank_bp.route("/I3ank/", strict_slashes=False)
@login_required
def i3ank_page():
    payload = _load_payload()
    xp_snapshot = _test_pilot_xp_snapshot()
    from musicchain.economics.ithree_engine import build_ithree_engine_payload

    ithree_engine = build_ithree_engine_payload(
        db.session,
        current_user,
        i3ank_payload=payload,
        xp_payload=xp_snapshot,
    )
    return render_template(
        "i3ank/i3ank.html",
        title="I³ank — Intelligent MusicChain Bank",
        i3ank=payload,
        test_pilot_xp=xp_snapshot,
        ithree_engine=ithree_engine,
        is_admin=_is_admin(),
    )


@i3ank_bp.route("/api/i3ank/status")
@login_required
def i3ank_status_api():
    payload = _load_payload()
    xp_snapshot = _test_pilot_xp_snapshot()
    payload["test_pilot_xp"] = xp_snapshot
    from musicchain.economics.ithree_engine import build_ithree_engine_payload

    ithree_snapshot = build_ithree_engine_payload(
        db.session,
        current_user,
        i3ank_payload=dict(payload),
        xp_payload=xp_snapshot,
    )
    payload["ithree_engine"] = ithree_snapshot
    response = make_response(jsonify(payload))
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _compute_membership_xp_payload(user):
    from musicchain.economics.ithree_engine import build_membership_progress_preview
    from musicchain.economics.membership_xp import apply_membership_xp_requirement

    progress = build_membership_progress_preview(db.session, user, datetime.now(timezone.utc))
    evaluation = progress.get("evaluation")
    upgrade = apply_membership_xp_requirement(evaluation, progress) if evaluation is not None else None
    return progress, upgrade


def _sanitize_upgrade_check(upgrade: dict | None, *, include_exact_xp: bool) -> dict | None:
    if upgrade is None:
        return None
    xp_req = upgrade.get("xp_requirement")
    sanitized_xp = None
    if isinstance(xp_req, dict):
        total_xp = float(xp_req.get("total_xp") or 0.0)
        target_xp = float(xp_req.get("target_xp") or 0.0)
        progress_pct = min(100.0, round((total_xp / target_xp) * 100.0, 1)) if target_xp > 0 else 0.0
        sanitized_xp = {
            "status": xp_req.get("status"),
            "met": bool(xp_req.get("met")),
            "listening_week_required": bool(xp_req.get("listening_week_required")),
            "listening_week_qualified": bool(xp_req.get("listening_week_qualified")),
            "progress_pct": progress_pct,
        }
        if include_exact_xp:
            sanitized_xp["total_xp"] = xp_req.get("total_xp")
            sanitized_xp["target_xp"] = xp_req.get("target_xp")
            sanitized_xp["test_pilot_xp"] = xp_req.get("test_pilot_xp", 0)
    return {
        "current_tier": upgrade.get("current_tier"),
        "next_tier": upgrade.get("next_tier"),
        "eligible": bool(upgrade.get("eligible")),
        "normal_path_eligible": bool(upgrade.get("normal_path_eligible")),
        "xp_requirement": sanitized_xp,
    }


def _build_public_economics_snapshot(subject, activity_preview: dict | None) -> dict:
    """Return non-private economic context (never wallet, EUR/USD or private balances)."""
    triad_fingerprint = {}
    try:
        from musicchain.core.economic_efficiency import build_user_economic_fingerprint

        raw_fp = build_user_economic_fingerprint(db.session, int(subject.id)) or {}
        if isinstance(raw_fp, dict):
            triad_fingerprint = {
                "window_days": raw_fp.get("window_days", 13),
                "shares": raw_fp.get("shares") or {},
                "labels": raw_fp.get("labels") or {},
            }
    except Exception:
        triad_fingerprint = {}

    xp_mix_pct = {}
    stage_listening_hours = None
    stage_listening_commits = None
    if isinstance(activity_preview, dict) and activity_preview.get("status") in ("available", "saved_tier_only"):
        seconds = float(activity_preview.get("listening_seconds") or 0.0)
        stage_listening_hours = round(seconds / 3600.0, 1)
        stage_listening_commits = int(activity_preview.get("listening_commits") or 0)
        l_xp = float(activity_preview.get("listening_xp") or 0.0)
        i_xp = float(activity_preview.get("interaction_xp") or 0.0)
        t_xp = float(activity_preview.get("thermal_xp") or 0.0)
        total = l_xp + i_xp + t_xp
        if total > 0:
            xp_mix_pct = {
                "listening": round((l_xp / total) * 100.0, 1),
                "interactions": round((i_xp / total) * 100.0, 1),
                "thermal": round((t_xp / total) * 100.0, 1),
            }

    tier_multipliers = {}
    try:
        m = subject.get_tier_multipliers()
        if isinstance(m, (tuple, list)) and len(m) >= 5:
            # User.get_tier_multipliers() returns (mccc, pia, tia, fuel, gas).
            tier_multipliers = {
                "mccc_listener": float(m[0]),
                "mccc_creator": float(m[0]),
                "pia": float(m[1]),
                "tia": float(m[2]),
                "fuel": float(m[3]),
                "gas": float(m[4]),
            }
    except Exception:
        tier_multipliers = {}

    evolution_snapshot_count = 0
    try:
        from routes.tier.tier_functions import get_tier_transition_snapshots

        evolution_snapshot_count = sum(
            1 for snap in get_tier_transition_snapshots(subject) if snap.get("integrity_valid")
        )
    except Exception:
        evolution_snapshot_count = 0

    return {
        "triad_fingerprint": triad_fingerprint,
        "stage_listening_hours": stage_listening_hours,
        "stage_listening_commits": stage_listening_commits,
        "xp_mix_pct": xp_mix_pct,
        "tier_multipliers": tier_multipliers,
        "evolution_snapshot_count": evolution_snapshot_count,
    }


def _build_next_tier_benefits(current_tier: str | None, next_tier: str | None) -> dict:
    """Build transparent current-vs-next tier multipliers, cost discounts, and trust protection notice."""
    from types import SimpleNamespace
    from routes.constants.constants import TIER_MULTIPLIERS
    from routes.tier.tier_functions import normalize_tier_name, split_mults

    cur = normalize_tier_name(current_tier or "Iron")
    nxt = normalize_tier_name(next_tier) if next_tier else None
    cur_mults = split_mults(SimpleNamespace(badge=cur, tier=cur))
    cur_tuple = TIER_MULTIPLIERS.get(cur, TIER_MULTIPLIERS["Iron"])

    payload = {
        "current_tier": cur,
        "next_tier": nxt,
        "current": {
            "mccc_gain": float(cur_mults["mccc_gain"]),
            "pia_tia_mult": float(cur_tuple[1]),
            "fuel_gain": float(cur_mults["fuel_gain"]),
            "fuel_cost_discount_pct": int(round((1.0 - float(cur_mults["fuel_cost"])) * 100)),
            "gas_gain": float(cur_mults["gas_gain"]),
            "gas_cost_discount_pct": int(round((1.0 - float(cur_mults["gas_cost"])) * 100)),
        },
        "next": None,
        "trust_protection": {
            "active": True,
            "summary": "Tier upgrade costs are recorded in your hash-linked membership history and remain neutral to wallet trust & cohort score.",
        },
    }
    if nxt and nxt in TIER_MULTIPLIERS:
        nxt_mults = split_mults(SimpleNamespace(badge=nxt, tier=nxt))
        nxt_tuple = TIER_MULTIPLIERS[nxt]
        payload["next"] = {
            "mccc_gain": float(nxt_mults["mccc_gain"]),
            "pia_tia_mult": float(nxt_tuple[1]),
            "fuel_gain": float(nxt_mults["fuel_gain"]),
            "fuel_cost_discount_pct": int(round((1.0 - float(nxt_mults["fuel_cost"])) * 100)),
            "gas_gain": float(nxt_mults["gas_gain"]),
            "gas_cost_discount_pct": int(round((1.0 - float(nxt_mults["gas_cost"])) * 100)),
        }
    return payload


@i3ank_bp.get("/api/ithree/membership-xp")
@login_required
def membership_xp_preview_api():
    progress, upgrade = _compute_membership_xp_payload(current_user)
    pilot = progress.get("test_pilot_bonus") or {}
    cur_tier = (upgrade or {}).get("current_tier") or pilot.get("current_tier")
    nxt_tier = (upgrade or {}).get("next_tier") or pilot.get("next_tier")
    tier_benefits = _build_next_tier_benefits(cur_tier, nxt_tier)
    response = jsonify(
        available=progress["available"],
        activity_preview=progress.get("activity_preview"),
        test_pilot_bonus=progress.get("test_pilot_bonus"),
        next_tier_benefits=tier_benefits,
        trust_protection=tier_benefits["trust_protection"],
        upgrade_check={key: upgrade.get(key) for key in (
            "current_tier", "next_tier", "eligible", "normal_path_eligible", "xp_requirement",
        )} if upgrade is not None else None,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


@i3ank_bp.get("/api/ithree/profile-membership/<username>")
@login_required
def profile_membership_api(username: str):
    """Audience-aware membership progress & non-private economics for user profiles."""
    from blockchain_models import User
    from routes.helpers.profile_visibility import effective_visibility_for_viewer
    from routes.helpers.user_badges import membership_display_tier

    subject = User.query.filter_by(username=username).first()
    if not subject or getattr(subject, "is_deleted", False):
        resp = jsonify(available=False, error="User not found")
        resp.status_code = 404
        return resp

    visibility = effective_visibility_for_viewer(
        subject, current_user, preview_role=request.args.get("as_role")
    )
    current_tier = membership_display_tier(subject)

    if not (visibility["next_tier"] or visibility["stage_xp"] or visibility["public_economics"]):
        response = jsonify(
            available=True,
            username=subject.username,
            current_tier=current_tier,
            visibility=visibility,
            upgrade_check=None,
            activity_preview=None,
            test_pilot_bonus=None,
            public_economics=None,
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    progress, upgrade = _compute_membership_xp_payload(subject)
    show_next = bool(visibility["next_tier"])
    show_xp = bool(visibility["stage_xp"])
    show_econ = bool(visibility["public_economics"])

    upgrade_check = (
        _sanitize_upgrade_check(upgrade, include_exact_xp=show_xp)
        if (show_next or show_xp)
        else None
    )

    activity_preview = None
    if show_xp and isinstance(progress.get("activity_preview"), dict):
        raw_ap = progress["activity_preview"]
        activity_preview = {
            key: raw_ap.get(key)
            for key in (
                "status",
                "target_xp",
                "listening_xp",
                "interaction_xp",
                "thermal_xp",
                "activity_xp",
                "xp_by_thermal_state",
            )
            if key in raw_ap
        }

    test_pilot_bonus = None
    if show_xp and isinstance(progress.get("test_pilot_bonus"), dict):
        raw_tp = progress["test_pilot_bonus"]
        test_pilot_bonus = {
            key: raw_tp.get(key)
            for key in ("max_percent", "preview_status", "preview_xp", "cap_xp")
            if key in raw_tp
        }

    public_economics = (
        _build_public_economics_snapshot(subject, progress.get("activity_preview"))
        if show_econ
        else None
    )

    response = jsonify(
        available=bool(progress.get("available")),
        username=subject.username,
        current_tier=current_tier,
        visibility=visibility,
        upgrade_check=upgrade_check,
        activity_preview=activity_preview,
        test_pilot_bonus=test_pilot_bonus,
        public_economics=public_economics,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


@i3ank_bp.route("/api/ithree/engine")
@login_required
def ithree_engine_api():
    """Return the unified read-only Economics + XP + I³ank snapshot."""
    target = request.args.get("membership_xp_target")
    if target is not None:
        target = request.args.get("membership_xp_target", type=int)
        if target is None or not 1 <= target <= 1_000_000_000:
            return jsonify({"error": "membership_xp_target must be an integer from 1 through 1000000000"}), 400
    i3ank_payload = _load_payload()
    xp_snapshot = _test_pilot_xp_snapshot()
    from musicchain.economics.ithree_engine import build_ithree_engine_payload

    response = make_response(jsonify(build_ithree_engine_payload(
        db.session,
        current_user,
        i3ank_payload=i3ank_payload,
        xp_payload=xp_snapshot,
        membership_xp_target=target,
    )))
    response.headers["Cache-Control"] = "private, no-store"
    return response


@i3ank_bp.route("/api/i3ank/experience/cycle")
@login_required
def i3ank_experience_cycle_api():
    """Run the current member's explicit-parameter 132-day Experience Pool scenario."""
    signup_at = getattr(current_user, "signed_up_at", None)
    if not signup_at:
        return jsonify({"ok": False, "error": "Signup date is unavailable."}), 422

    raw_sources = request.args.get("eligible_source_types", "")
    eligible_sources = [item.strip() for item in raw_sources.split(",") if item.strip()]
    if not eligible_sources:
        return jsonify({"ok": False, "error": "Enter at least one eligible runtime event source."}), 400
    if len(eligible_sources) > 30 or any(len(item) > 80 for item in eligible_sources):
        return jsonify({"ok": False, "error": "Use at most 30 event source names, each no longer than 80 characters."}), 400
    eligible_sources = list(dict.fromkeys(eligible_sources))

    def required_decimal_arg(name: str):
        raw = request.args.get(name)
        if raw is None or not raw.strip():
            raise ValueError(f"Missing scenario value: {name}")
        return raw.strip()

    try:
        from musicchain.economics.i3ank_experience_simulator import (
            load_user_cycle_events,
            simulate_experience_cycle,
        )

        preference_rates = {
            name: required_decimal_arg(f"rate_{name}")
            for name in ("favourites", "neutral", "high")
        }
        inactivity_rate = required_decimal_arg("inactivity_rate")
        pool_shares = {
            name: required_decimal_arg(f"share_{name}")
            for name in ("sustainability", "experience", "reserve", "fees")
        }
        as_of_raw = request.args.get("as_of")
        if as_of_raw:
            as_of = datetime.fromisoformat(as_of_raw.replace("Z", "+00:00"))
            if as_of.tzinfo is None or as_of.utcoffset() is None:
                raise ValueError("as_of must include a timezone")
        else:
            as_of = datetime.now(timezone.utc)

        events = load_user_cycle_events(
            db.session,
            user_id=int(current_user.id),
            signup_at=signup_at,
            eligible_source_types=eligible_sources,
        )
        result = simulate_experience_cycle(
            events,
            signup_at=signup_at,
            as_of=as_of,
            eligible_source_types=eligible_sources,
            preference_rates=preference_rates,
            inactivity_rate=inactivity_rate,
            pool_shares=pool_shares,
        )
        response = make_response(jsonify({
            "ok": True,
            "simulation": result,
            "test_pilot_xp": _test_pilot_xp_snapshot(),
            "financial_write_access": False,
            "ledger_write_access": False,
        }))
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 422
    except Exception as exc:
        logger.warning("I³ank Experience Pool scenario failed: %s", exc, exc_info=True)
        return jsonify({"ok": False, "error": "Experience Pool scenario is temporarily unavailable."}), 500


@i3ank_bp.route("/api/i3ank/balance-equivalence")
@login_required
def i3ank_balance_equivalence_api():
    try:
        from musicchain.economics.balance_equivalence import build_balance_equivalence

        return jsonify({"ok": True, "equivalence": build_balance_equivalence(db.session)})
    except Exception as exc:
        logger.warning("balance equivalence failed: %s", exc, exc_info=True)
        return jsonify({"ok": False, "error": str(exc)}), 500


@i3ank_bp.route("/api/i3ank/twin-preview")
@login_required
def i3ank_twin_preview_api():
    """Memory-only digital twin — GET, no persistence."""
    mode = str(request.args.get("mode") or "adaptive")
    trigger = str(request.args.get("trigger") or "recommendation")
    horizon_days = int(request.args.get("horizon_days") or 31)

    payload = _load_payload()
    recommendation = (payload.get("balance") or {}).get("primary")
    if not recommendation:
        return jsonify({"ok": False, "error": "No recommendation to simulate."}), 400

    from musicchain.economics.economy_simulator import run_memory_simulation

    try:
        result = run_memory_simulation(
            db.session,
            recommendation,
            mode=mode,
            trigger=trigger,
            horizon_days=horizon_days,
        )
        return jsonify({"ok": True, "simulation": result, "memory_only": True})
    except Exception as exc:
        logger.warning("I³ank twin preview failed: %s", exc, exc_info=True)
        return jsonify({"ok": False, "error": str(exc)}), 500


@i3ank_bp.route("/api/i3ank/simulate", methods=["POST"])
@login_required
@csrf.exempt
def i3ank_simulate_api():
    body = request.get_json(silent=True) or {}
    recommendation = body.get("recommendation")
    if not recommendation:
        payload = _load_payload()
        recommendation = (payload.get("balance") or {}).get("primary")
    if not recommendation:
        return jsonify({"ok": False, "error": "No recommendation to simulate."}), 400

    from musicchain.economics.economy_simulator import run_memory_simulation

    try:
        result = run_memory_simulation(
            db.session,
            recommendation,
            mode=str(body.get("mode") or "adaptive"),
            trigger=str(body.get("trigger") or "recommendation"),
            horizon_days=int(body.get("horizon_days") or 31),
        )
        return jsonify({"ok": True, "simulation": result, "memory_only": True})
    except Exception as exc:
        logger.warning("I³ank simulate failed: %s", exc, exc_info=True)
        return jsonify({"ok": False, "error": str(exc)}), 500


@i3ank_bp.route("/api/i3ank/apply", methods=["POST"])
@login_required
@csrf.exempt
def i3ank_apply_api():
    if not _is_admin():
        return jsonify({"ok": False, "error": "Admin approval required to apply policy."}), 403

    body = request.get_json(silent=True) or {}
    recommendation = body.get("recommendation")
    if not recommendation:
        payload = _load_payload()
        recommendation = (payload.get("balance") or {}).get("primary")

    from musicchain.economics.economic_policy import apply_recommendation_policy

    snapshot, err = apply_recommendation_policy(
        db.session,
        recommendation,
        mode=str(body.get("mode") or "adaptive"),
        trigger=str(body.get("trigger") or "recommendation"),
        user_id=int(current_user.id),
        notes=body.get("notes"),
        auto_approve=True,
    )
    if err:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "policy": snapshot, "message": "Policy applied to global rate parameters."})


@i3ank_bp.route("/api/i3ank/policies")
@login_required
def i3ank_policies_api():
    from musicchain.economics.economic_policy import get_active_multipliers, list_policy_snapshots

    return jsonify(
        {
            "ok": True,
            "active_multipliers": get_active_multipliers(db.session),
            "snapshots": list_policy_snapshots(db.session, limit=int(request.args.get("limit") or 25)),
        }
    )


@i3ank_bp.route("/api/i3ank/policies/<int:snapshot_id>/approve", methods=["POST"])
@login_required
@csrf.exempt
def i3ank_approve_policy_api(snapshot_id: int):
    if not _is_admin():
        return jsonify({"ok": False, "error": "Admin only."}), 403

    from musicchain.economics.economic_policy import approve_pending_policy

    snapshot, err = approve_pending_policy(db.session, snapshot_id, int(current_user.id))
    if err:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "policy": snapshot})
