"""Read-only composition layer for the ITHREE economics engine.

The unified engine combines three existing systems without merging their
ownership or write paths: economic event intelligence, Test Pilot XP, and
I³ank global treasury analysis. Experience Pool calculations remain explicit
scenario projections. This module never awards XP or changes balances/policy.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import logging
from sqlalchemy import func

logger = logging.getLogger(__name__)

RESOURCES = ("mccc", "fuel", "gas", "itc")
LAYERS = ("runtime_tfps", "creation", "settlement", "unclassified")
DELTA_FIELDS = {
    "mccc": "mccc_delta",
    "fuel": "fuel_delta",
    "gas": "gas_delta",
    "itc": "itc_delta",
}


def _load_guardian_cloud_integration_status() -> dict[str, Any]:
    """Return non-PII Cloud Guardian bridge boundaries without side-effect imports."""
    try:
        from musicchain.security.guardian_cloud_bridge import get_guardian_cloud_status

        return get_guardian_cloud_status()
    except Exception:
        return {
            "configured": False,
            "connected_to_cloud_guardian": False,
            "protocol_version": "i3-guardian-v0.1",
            "target_project": "musicchain-i3-guardian",
            "pii_exported": False,
            "financial_write_access": False,
            "auto_enforcement_by_cloud": False,
        }


def _amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value or 0))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")
    return amount if amount.is_finite() else Decimal("0")


def _text_amount(value: Decimal) -> str:
    return format(value, "f")


def _user_economics_snapshot(session, user_id: int, start: datetime, end: datetime) -> dict:
    blank = {resource: Decimal("0") for resource in RESOURCES}
    layer_totals = {
        layer: {"event_count": 0, "deltas": dict(blank)}
        for layer in LAYERS
    }
    source_counts: dict[str, int] = {}
    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        filters = (
            EconomicLayerEventRow.user_id == int(user_id),
            EconomicLayerEventRow.committed_at >= start,
            EconomicLayerEventRow.committed_at <= end,
        )
        grouped_rows = (
            session.query(EconomicLayerEventRow)
            .with_entities(
                EconomicLayerEventRow.economic_layer,
                func.count(EconomicLayerEventRow.event_id),
                func.sum(EconomicLayerEventRow.mccc_delta),
                func.sum(EconomicLayerEventRow.fuel_delta),
                func.sum(EconomicLayerEventRow.gas_delta),
                func.sum(EconomicLayerEventRow.itc_delta),
            )
            .filter(*filters)
            .group_by(EconomicLayerEventRow.economic_layer)
            .all()
        )
        event_count = 0
        for layer_value, count, mccc, fuel, gas, itc in grouped_rows:
            layer = str(layer_value or "").strip().lower()
            if layer not in LAYERS:
                layer = "unclassified"
            bucket = layer_totals[layer]
            row_count = int(count or 0)
            bucket["event_count"] += row_count
            event_count += row_count
            for resource, value in (("mccc", mccc), ("fuel", fuel), ("gas", gas), ("itc", itc)):
                bucket["deltas"][resource] += _amount(value)
        source_rows = (
            session.query(
                EconomicLayerEventRow.source_type,
                func.count(EconomicLayerEventRow.event_id),
            )
            .filter(*filters)
            .group_by(EconomicLayerEventRow.source_type)
            .all()
        )
        source_counts = {
            str(source or "unknown").strip() or "unknown": int(count or 0)
            for source, count in source_rows
        }
        for layer in LAYERS:
            layer_totals[layer]["deltas"] = {
                resource: _text_amount(value)
                for resource, value in layer_totals[layer]["deltas"].items()
            }
        return {
            "available": True,
            "scope": "signed_in_user",
            "event_count": event_count,
            "layers": layer_totals,
            "source_counts": dict(sorted(source_counts.items())),
            "value_origin": "append_only event rows with float-backed resource deltas",
        }
    except Exception as exc:
        logger.info("ITHREE user economics snapshot unavailable: %s", exc)
        return {
            "available": False,
            "scope": "signed_in_user",
            "event_count": 0,
            "layers": {},
            "source_counts": {},
        }


def _xp_snapshot(session, user_id: int) -> dict:
    try:
        from musicchain.models.test_pilot_store import TestPilotProfile

        profile = session.get(TestPilotProfile, int(user_id))
        if profile is None:
            return {"available": True, "enrolled": False, "xp": 0, "level": 1}
        return {
            "available": True,
            "engine": "test_pilot_xp",
            "enrolled": bool(profile.is_enrolled),
            "xp": int(profile.xp or 0),
            "level": int(profile.level or 1),
            "reputation_score": int(profile.reputation_score or 0),
            "accepted_reports": int(profile.accepted_reports or 0),
            "suggestions_submitted": int(profile.suggestions_submitted or 0),
            "suggestions_implemented": int(profile.suggestions_implemented or 0),
        }
    except Exception as exc:
        logger.info("ITHREE XP snapshot unavailable: %s", exc)
        return {"available": False, "enrolled": False, "xp": 0, "level": 1}


def build_membership_progress_preview(session, user, reference, membership_xp_target=None, *, evaluation=None) -> dict:
    """Reuse the existing alternative-path membership requirements evaluator."""
    from musicchain.economics.membership_xp import TARGETS, preview_membership_xp

    try:
        from blockchain_models import TIER_ORDER, _tier_name_for_membership, evaluate_normal_membership_upgrade

        if evaluation is None:
            try:
                evaluation = evaluate_normal_membership_upgrade(user)
            except Exception:
                logger.warning("Normal membership path evaluation failed for user %s", user.id, exc_info=True)
                current_tier = _tier_name_for_membership(user.badge)
                next_index = TIER_ORDER.index(current_tier) + 1
                next_tier = TIER_ORDER[next_index] if next_index < len(TIER_ORDER) else None
                evaluation = {
                    "current_tier": current_tier,
                    "next_tier": next_tier,
                    "eligible": False,
                    "reason": "requirements_unavailable",
                }
        next_tier = evaluation["next_tier"]
        bonus_cap = max(0, 16 - TIER_ORDER.index(next_tier)) if next_tier else 0
        if next_tier == "Gold":
            bonus_cap = 14
        progress = {
            "available": True,
            "engine": "membership_requirements",
            "calculation_source": "existing alternative-path tier requirements",
            "evaluation": evaluation,
            "test_pilot_bonus": {
                "current_tier": evaluation["current_tier"],
                "next_tier": next_tier,
                "max_percent": bonus_cap,
                "qualifying_issue_statuses": ["accepted", "implemented"],
                "applied": False,
            },
        }
    except Exception as exc:
        logger.info("ITHREE membership requirements unavailable: %s", exc)
        return {"available": False, "engine": "membership_requirements"}

    stage_target = TARGETS.get((evaluation["current_tier"], next_tier))
    if stage_target is not None:
        progress["activity_preview"] = {"status": "missing_tier_start", "target_xp": stage_target}
    if not next_tier or (membership_xp_target is None and stage_target is None):
        return progress

    from routes.tier.tier_functions import get_tier_transition_snapshots, to_utc

    bonus = progress["test_pilot_bonus"]
    membership_xp_target = membership_xp_target or stage_target
    bonus["target_xp"] = membership_xp_target
    bonus["cap_xp"] = membership_xp_target * bonus_cap // 100
    try:
        starts = [
            to_utc(datetime.fromisoformat(item["effective_at"]))
            for item in get_tier_transition_snapshots(user)
            if item["integrity_valid"] and item.get("to_tier") == evaluation["current_tier"]
        ]
        history = getattr(user, "tier_history", None)
        legacy = history.get("legacy", history) if isinstance(history, dict) else None
        recorded = legacy.get(evaluation["current_tier"]) if isinstance(legacy, dict) else None
        start = max((date for date in starts if date <= reference), default=None)
        if start is None and isinstance(recorded, str):
            try:
                recorded_at = to_utc(datetime.fromisoformat(recorded))
                if recorded_at <= reference:
                    start = recorded_at
            except ValueError:
                logger.info("Invalid legacy membership stage start for user %s", user.id)
        signup = getattr(user, "signed_up_at", None)
        signup = to_utc(signup) if signup else None
        if start is None and evaluation["current_tier"] == "Iron" and signup and signup <= reference:
            start = signup
        activity_start = start or signup
        if stage_target is not None and activity_start and activity_start <= reference:
            try:
                import inspect

                preview_kwargs = {
                    "current_tier": evaluation["current_tier"],
                    "target": stage_target,
                }
                if "require_saved_tier" in inspect.signature(preview_membership_xp).parameters:
                    preview_kwargs["require_saved_tier"] = start is None
                progress["activity_preview"] = preview_membership_xp(
                    session, user.id, activity_start, reference,
                    **preview_kwargs,
                )
            except Exception as exc:
                logger.info("Membership activity XP preview unavailable: %s", exc)
                progress["activity_preview"]["status"] = "unavailable"
        if start is None:
            bonus["preview_status"] = "missing_tier_start"
            return progress

        from musicchain.models.test_pilot_store import TestPilotContribution
        from musicchain.test_pilot.service import KIND_XP

        issues = session.query(TestPilotContribution.kind).filter(
            TestPilotContribution.user_id == user.id,
            TestPilotContribution.status.in_(bonus["qualifying_issue_statuses"]),
            TestPilotContribution.created_at >= start.replace(tzinfo=None),
            TestPilotContribution.created_at <= reference.replace(tzinfo=None),
        ).all()
        reviewed_xp = sum(KIND_XP.get(kind, 0) for (kind,) in issues)
        bonus.update(
            preview_status="available",
            reviewed_issue_count=len(issues),
            reviewed_issue_xp=reviewed_xp,
            preview_xp=min(reviewed_xp, bonus["cap_xp"]),
        )
    except Exception as exc:
        logger.info("ITHREE Test Pilot bonus preview unavailable: %s", exc)
        bonus["preview_status"] = "unavailable"
    return progress


def build_ithree_engine_payload(
    session,
    user,
    *,
    as_of: datetime | None = None,
    window_days: int = 95,
    i3ank_payload: dict | None = None,
    xp_payload: dict | None = None,
    membership_xp_target: int | None = None,
) -> dict:
    """Compose user XP, user economics, and global I³ank observations.

    All components are read-only. I³ank recommendations remain proposals;
    Experience Pool calculations are available separately as explicit-input
    scenarios and are not invoked here.
    """
    if not isinstance(window_days, int) or isinstance(window_days, bool) or not 1 <= window_days <= 365:
        raise ValueError("window_days must be an integer from 1 through 365")
    reference = as_of or datetime.now(timezone.utc)
    if reference.tzinfo is None or reference.utcoffset() is None:
        raise ValueError("as_of must include a timezone")
    reference = reference.astimezone(timezone.utc)
    user_id = int(user.id)

    if i3ank_payload is None:
        from musicchain.core.i3ank_engine import load_i3ank_payload

        i3ank_payload = load_i3ank_payload(session)
    if xp_payload is None:
        xp_payload = _xp_snapshot(session, user_id)

    if membership_xp_target is not None and (
        type(membership_xp_target) is not int or not 1 <= membership_xp_target <= 1_000_000_000
    ):
        raise ValueError("membership_xp_target must be an integer from 1 through 1000000000")
    membership_progress = build_membership_progress_preview(session, user, reference, membership_xp_target)
    if membership_progress["available"] and membership_xp_target is None:
        from musicchain.economics.membership_xp import apply_membership_xp_requirement

        membership_progress["evaluation"] = apply_membership_xp_requirement(
            membership_progress["evaluation"], membership_progress,
        )
    return {
        "engine": "ITHREE",
        "engine_label": "I³ Economics · XP · I³ank",
        "as_of": reference.isoformat(),
        "window_days": window_days,
        "read_only": True,
        "user_balances_modified": False,
        "xp_awarded": False,
        "i3ank_policy_applied": False,
        "components": {
            "economics_intelligence": _user_economics_snapshot(
                session,
                user_id,
                reference - timedelta(days=window_days),
                reference,
            ),
            "xp_engine": {
                "available": membership_progress["available"],
                "engine": "membership_requirements_and_progress",
                "membership_progress": membership_progress,
                "separation_note": (
                    "Reviewed Test Pilot contributions can supplement Membership XP within the tier cap. "
                    "Upgrades require both the stage XP target and a normal membership path."
                ),
            },
            "test_pilot_xp": xp_payload,
            "boost_engine": {
                "available": True,
                "mode": "browser_local_scenario_only",
                "levels": ["level1", "level2", "level3"],
                "server_costs_configured": False,
                "server_uplifts_configured": False,
                "purchases_or_resource_changes_enabled": False,
            },
            "i3ank_engine": {
                "available": isinstance(i3ank_payload, dict),
                "mode": "observe_learn_recommend",
                "snapshot": i3ank_payload or {},
            },
            "experience_pool": {
                "available": True,
                "mode": "explicit_parameter_scenario",
                "endpoint": "/api/i3ank/experience/cycle",
                "scenario_run_in_this_snapshot": False,
                "preference_cycle": {
                    "duration_days": 132,
                    "full_periods": 26,
                    "full_period_days": 5,
                    "final_period_days": 2,
                    "decision_count": 27,
                    "choices": ["favourites", "neutral", "high"],
                    "historical_choices_persisted": False,
                },
                "signed_agreement_ledger_available": False,
                "individual_balance_adjustments_enabled": False,
                "claims_included": False,
                "experience_maker_awards_enabled": False,
            },
            "economics_intelligence_service": {
                "configured": True,
                "connected_to_ithree": False,
                "integration": "separate read-only Cloud Run API; no member events are sent",
                "service_url": "https://i3-economics-intelligence-gyl2dbeypq-ey.a.run.app",
                "analysis_endpoint": "/api/v1/economics/events/analyze",
                "reconciliation_endpoint": "/api/v1/economics/events/reconcile",
                "event_data_exported": False,
            },
            "guardian_cloud_service": _load_guardian_cloud_integration_status(),
        },
        "policy_note": (
            "The component engines are composed for observation. Reward rates, "
            "XP issuance, ledger writes, and global policy changes are not inferred or applied."
        ),
    }
