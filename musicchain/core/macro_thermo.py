"""Macro-Thermo (103 – 1,132 Days / ~3.1 Years) Progression & Upgrade Efficiency Engine.

Connects long-term verified participation to On-Chain Upgrades and MC Stack Tiers:
- Seven characteristic Macro-Thermo maturity stages:
    01 Initiation      (103 days)
    02 Connection      (203 days)
    03 Stabilization   (310 days)
    04 Synchronization (513 days)
    05 Resonance       (730 days)
    06 Ascension       (1,031 days)
    07 Continuum       (1,132 days ~ 3.1 years)
- Distinguishes two long-term dimensions:
    * Thermo Maturity (permanent, monotonic verified active participation days; never lost on hiatus)
    * Thermo Vitality (dynamic recent 30-day participation cadence + Temporal Thermo consistency)
- Relative perk amplification up to +30.0% of the upgrade/stack perk itself (never flat +30 pp).
- Strict non-plutocratic governance sway cap: combined sway from Nexus Stack Tier + Council Key +
  Macro-Thermo is hard-capped and never bypasses Guardian standing or Council C0–C5 eligibility.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func

from extensions import db


MACRO_THERMO_VERSION = "macro-thermo-v1.0"

MACRO_MIN_STAGE_DAYS = 103
MACRO_CONTINUUM_DAYS = 1132
MAX_RELATIVE_AMPLIFICATION = 0.30  # +30.00% relative amplification ceiling
MATURITY_RETENTION_FLOOR = 0.70    # 70% of earned Maturity persists even at 0% recent Vitality
VITALITY_WINDOW_DAYS = 30
VITALITY_FULL_CADENCE_DAYS = 13    # 13 active days per 30-day window = 100% cadence

# Strict non-plutocratic governance guardrail
MAX_SINGLE_GOVERNANCE_SWAY_PCT = 6.50
MAX_COMBINED_GOVERNANCE_SWAY_PCT = 10.00

MACRO_THERMO_STAGES: Tuple[Dict[str, Any], ...] = (
    {"stage": 1, "code": "01", "name": "Initiation", "days": 103, "cap_rel_pct": 4.00},
    {"stage": 2, "code": "02", "name": "Connection", "days": 203, "cap_rel_pct": 8.00},
    {"stage": 3, "code": "03", "name": "Stabilization", "days": 310, "cap_rel_pct": 12.50},
    {"stage": 4, "code": "04", "name": "Synchronization", "days": 513, "cap_rel_pct": 17.50},
    {"stage": 5, "code": "05", "name": "Resonance", "days": 730, "cap_rel_pct": 22.00},
    {"stage": 6, "code": "06", "name": "Ascension", "days": 1031, "cap_rel_pct": 26.50},
    {"stage": 7, "code": "07", "name": "Continuum", "days": 1132, "cap_rel_pct": 30.00},
)

UPGRADE_THERMO_SPECS: Dict[str, Dict[str, Any]] = {
    "flow_boost_i": {
        "slug": "flow_boost_i",
        "title": "Flow Boost I",
        "effects": (
            {"key": "routing_efficiency", "label": "routing efficiency", "base_pct": 1.50, "is_governance": False},
        ),
    },
    "relay_overdrive": {
        "slug": "relay_overdrive",
        "title": "Relay Overdrive",
        "effects": (
            {"key": "passive_chunks", "label": "passive chunk accumulation", "base_pct": 3.00, "is_governance": False},
        ),
    },
    "council_key": {
        "slug": "council_key",
        "title": "Council Key",
        "effects": (
            {"key": "governance_sway", "label": "governance sway", "base_pct": 5.00, "is_governance": True},
            {"key": "swap_rebate", "label": "swap rebate", "base_pct": 2.00, "is_governance": False},
        ),
    },
}

STACK_TIER_THERMO_SPECS: Dict[str, Dict[str, Any]] = {
    "Spark": {"label": "Spark", "mc_required": 5, "effect_label": "passive yield", "base_pct": 0.50, "is_governance": False},
    "Pulse": {"label": "Pulse", "mc_required": 25, "effect_label": "swap efficiency", "base_pct": 1.50, "is_governance": False},
    "Flux": {"label": "Flux", "mc_required": 75, "effect_label": "live flow rewards", "base_pct": 3.00, "is_governance": False},
    "Nexus": {"label": "Nexus", "mc_required": 150, "effect_label": "governance sway", "base_pct": 5.00, "is_governance": True},
}


def _naive_utc(value: Optional[datetime] = None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _as_date_key(ts: Any) -> Optional[str]:
    if ts is None:
        return None
    if isinstance(ts, datetime):
        return _naive_utc(ts).date().isoformat()
    if isinstance(ts, date):
        return ts.isoformat()
    s = str(ts).strip()
    return s[:10] if len(s) >= 10 else None


class UserMacroThermoState(db.Model):
    """Permanent monotonic Maturity watermark + cached Macro-Thermo state per user."""

    __tablename__ = "user_macro_thermo_state"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, unique=True, nullable=False, index=True)

    highest_verified_active_days = db.Column(db.Integer, nullable=False, default=0)
    highest_stage_achieved = db.Column(db.Integer, nullable=False, default=0)

    last_vitality_score = db.Column(db.Float, nullable=False, default=0.5)
    last_recent_active_days_30d = db.Column(db.Integer, nullable=False, default=0)
    last_effective_amplification = db.Column(db.Float, nullable=False, default=0.0)

    updated_at = db.Column(db.DateTime, nullable=False, default=_naive_utc)


def ensure_macro_thermo_tables(session=None) -> None:
    """Create user_macro_thermo_state lazily if migrations have not run yet."""
    session = session or db.session
    try:
        bind = session.get_bind()
        if bind is not None:
            UserMacroThermoState.__table__.create(bind=bind, checkfirst=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Pure Stage, Maturity/Vitality & Amplification Calculations
# ---------------------------------------------------------------------------


def resolve_macro_stage(verified_days: int) -> Dict[str, Any]:
    """Return achieved Macro-Thermo stage, next stage target, and progress."""
    days = max(0, int(verified_days or 0))
    achieved: Optional[Dict[str, Any]] = None
    next_stage: Optional[Dict[str, Any]] = None

    for st in MACRO_THERMO_STAGES:
        if days >= st["days"]:
            achieved = st
        elif next_stage is None:
            next_stage = st

    prev_days = achieved["days"] if achieved else 0
    if next_stage is not None:
        span = max(1, next_stage["days"] - prev_days)
        stage_progress_pct = round(_clamp((days - prev_days) / span * 100.0, 0.0, 100.0), 1)
        days_to_next = max(0, next_stage["days"] - days)
    else:
        stage_progress_pct = 100.0
        days_to_next = 0

    return {
        "verified_active_days": days,
        "achieved_stage": achieved["stage"] if achieved else 0,
        "achieved_code": achieved["code"] if achieved else "00",
        "achieved_name": achieved["name"] if achieved else "Pre-Initiation",
        "next_stage": next_stage,
        "days_to_next_stage": days_to_next,
        "stage_progress_pct": stage_progress_pct,
        "continuum_progress_pct": round(_clamp(days / float(MACRO_CONTINUUM_DAYS) * 100.0, 0.0, 100.0), 2),
        "stages": [
            {
                **st,
                "unlocked": days >= st["days"],
            }
            for st in MACRO_THERMO_STAGES
        ],
    }


def compute_macro_amplification(
    verified_days: int,
    vitality_score: float,
    *,
    gov_scalar: float = 1.0,
    retention_floor: float = MATURITY_RETENTION_FLOOR,
) -> Dict[str, float]:
    """Compute Thermo Maturity M, Thermo Vitality V, and relative amplification [0, 0.30].

    Note: Account age alone never contributes to `verified_days`.
    Earned Maturity (M) is permanent; `retention_floor` (default 70%) preserves historical
    progression during temporary breaks while rewarding active Vitality (V) up to +30.0%.
    """
    days = max(0, int(verified_days or 0))
    maturity = _clamp(days / float(MACRO_CONTINUUM_DAYS), 0.0, 1.0)
    vitality = _clamp(float(vitality_score), 0.0, 1.0)
    gov = _clamp(float(gov_scalar), 0.50, 1.00)
    alpha = _clamp(float(retention_floor), 0.0, 1.0)

    utilization = alpha + (1.0 - alpha) * vitality
    raw_rel = MAX_RELATIVE_AMPLIFICATION * maturity * utilization * gov
    eff_rel = _clamp(raw_rel, 0.0, MAX_RELATIVE_AMPLIFICATION)
    maturity_floor_rel = _clamp(MAX_RELATIVE_AMPLIFICATION * maturity * alpha * gov, 0.0, MAX_RELATIVE_AMPLIFICATION)

    return {
        "maturity_score": round(maturity, 4),
        "maturity_pct": round(maturity * 100.0, 2),
        "vitality_score": round(vitality, 4),
        "vitality_pct": round(vitality * 100.0, 2),
        "relative_amplification": round(eff_rel, 6),
        "relative_amplification_pct": round(eff_rel * 100.0, 2),
        "permanent_floor_amplification_pct": round(maturity_floor_rel * 100.0, 2),
        "perk_multiplier": round(1.0 + eff_rel, 6),
    }


def amplify_perk_pct(base_pct: float, relative_amplification: float, *, is_governance: bool = False) -> float:
    """Apply relative Macro-Thermo amplification to a base percentage perk."""
    rel = _clamp(float(relative_amplification), 0.0, MAX_RELATIVE_AMPLIFICATION)
    amplified = float(base_pct) * (1.0 + rel)
    if is_governance:
        amplified = min(amplified, MAX_SINGLE_GOVERNANCE_SWAY_PCT)
    return round(amplified, 3)


def compute_bounded_governance_sway(
    *,
    has_nexus_stack_tier: bool,
    has_council_key: bool,
    relative_amplification: float,
    guardian_allowed: bool = True,
) -> Dict[str, Any]:
    """Enforce strict non-plutocratic ceiling on combined governance sway."""
    if not guardian_allowed:
        return {
            "nexus_sway_pct": 0.0,
            "council_key_sway_pct": 0.0,
            "uncapped_sway_pct": 0.0,
            "effective_sway_pct": 0.0,
            "cap_pct": MAX_COMBINED_GOVERNANCE_SWAY_PCT,
            "capped": False,
            "guardian_blocked": True,
            "bypasses_council_eligibility": False,
        }

    nexus_pct = amplify_perk_pct(5.00, relative_amplification, is_governance=True) if has_nexus_stack_tier else 0.0
    ckey_pct = amplify_perk_pct(5.00, relative_amplification, is_governance=True) if has_council_key else 0.0
    uncapped = round(nexus_pct + ckey_pct, 3)
    effective = round(min(uncapped, MAX_COMBINED_GOVERNANCE_SWAY_PCT), 3)
    return {
        "nexus_sway_pct": nexus_pct,
        "council_key_sway_pct": ckey_pct,
        "uncapped_sway_pct": uncapped,
        "effective_sway_pct": effective,
        "cap_pct": MAX_COMBINED_GOVERNANCE_SWAY_PCT,
        "capped": uncapped > MAX_COMBINED_GOVERNANCE_SWAY_PCT,
        "guardian_blocked": False,
        "bypasses_council_eligibility": False,
    }


def simulate_macro_thermo(
    participation_days: int,
    consistency_pct: float = 100.0,
    *,
    mode: str = "linear",
    gov_scalar: float = 1.0,
) -> Dict[str, Any]:
    """Interactive Macro-Thermo Upgrade & Stack Tier Simulator (0..1,132 days, 0..100% consistency)."""
    days = int(_clamp(float(participation_days), 0.0, float(MACRO_CONTINUUM_DAYS * 2)))
    cons = _clamp(float(consistency_pct) / 100.0, 0.0, 1.0)
    gov = _clamp(float(gov_scalar), 0.50, 1.00)

    if mode == "linear":
        # Experimental linear maturity model matching exact UI simulator preview
        maturity = _clamp(days / float(MACRO_CONTINUUM_DAYS), 0.0, 1.0)
        rel = _clamp(MAX_RELATIVE_AMPLIFICATION * maturity * cons * gov, 0.0, MAX_RELATIVE_AMPLIFICATION)
        amp_meta = {
            "maturity_score": round(maturity, 4),
            "maturity_pct": round(maturity * 100.0, 2),
            "vitality_score": round(cons, 4),
            "vitality_pct": round(cons * 100.0, 2),
            "relative_amplification": round(rel, 6),
            "relative_amplification_pct": round(rel * 100.0, 2),
            "permanent_floor_amplification_pct": round(
                _clamp(MAX_RELATIVE_AMPLIFICATION * maturity * MATURITY_RETENTION_FLOOR * gov, 0.0, MAX_RELATIVE_AMPLIFICATION) * 100.0,
                2,
            ),
            "perk_multiplier": round(1.0 + rel, 6),
        }
    else:
        amp_meta = compute_macro_amplification(days, cons, gov_scalar=gov)
        rel = amp_meta["relative_amplification"]

    stage_info = resolve_macro_stage(days)

    upgrades_preview = {
        "flow_boost_i": {
            "base_pct": 1.50,
            "effective_pct": amplify_perk_pct(1.50, rel),
            "max_continuum_pct": amplify_perk_pct(1.50, MAX_RELATIVE_AMPLIFICATION),
        },
        "relay_overdrive": {
            "base_pct": 3.00,
            "effective_pct": amplify_perk_pct(3.00, rel),
            "max_continuum_pct": amplify_perk_pct(3.00, MAX_RELATIVE_AMPLIFICATION),
        },
        "council_key_sway": {
            "base_pct": 5.00,
            "effective_pct": amplify_perk_pct(5.00, rel, is_governance=True),
            "max_continuum_pct": amplify_perk_pct(5.00, MAX_RELATIVE_AMPLIFICATION, is_governance=True),
        },
        "council_key_rebate": {
            "base_pct": 2.00,
            "effective_pct": amplify_perk_pct(2.00, rel),
            "max_continuum_pct": amplify_perk_pct(2.00, MAX_RELATIVE_AMPLIFICATION),
        },
    }

    stack_tiers_preview = {
        label: {
            "mc_required": spec["mc_required"],
            "effect_label": spec["effect_label"],
            "base_pct": spec["base_pct"],
            "effective_pct": amplify_perk_pct(spec["base_pct"], rel, is_governance=spec["is_governance"]),
            "max_continuum_pct": amplify_perk_pct(spec["base_pct"], MAX_RELATIVE_AMPLIFICATION, is_governance=spec["is_governance"]),
        }
        for label, spec in STACK_TIER_THERMO_SPECS.items()
    }

    gov_guard = compute_bounded_governance_sway(
        has_nexus_stack_tier=True,
        has_council_key=True,
        relative_amplification=rel,
    )

    return {
        "version": MACRO_THERMO_VERSION,
        "mode": mode,
        "participation_days": days,
        "consistency_pct": round(cons * 100.0, 1),
        **amp_meta,
        "stage": stage_info,
        "upgrades": upgrades_preview,
        "stack_tiers": stack_tiers_preview,
        "governance_guardrail": gov_guard,
    }


# ---------------------------------------------------------------------------
# Database-Backed Verified Participation Collection & User Evaluation
# ---------------------------------------------------------------------------


def collect_verified_participation_dates(
    session,
    user_id: int,
    *,
    now: Optional[datetime] = None,
) -> Tuple[int, int]:
    """Count (all_time_verified_active_days, recent_30d_active_days) from verified activity tables.

    Account age (`created_at`) is deliberately excluded: only days with verified blocks,
    listenings, uploaded tracks, or qualified interactions count toward Macro-Thermo.
    """
    if not user_id:
        return 0, 0

    now_dt = _naive_utc(now)
    cutoff_30d = (now_dt - timedelta(days=VITALITY_WINDOW_DAYS)).date().isoformat()
    all_dates: Set[str] = set()

    from blockchain_models import BlockModel, TInteraction, Track, UserListening

    queries = (
        (BlockModel, BlockModel.creator_id == int(user_id), BlockModel.timestamp),
        (UserListening, UserListening.user_id == int(user_id), getattr(UserListening, "timestamp", None)),
        (Track, Track.user_id == int(user_id), getattr(Track, "upload_date", None) or getattr(Track, "created_at", None)),
        (TInteraction, TInteraction.user_id == int(user_id), getattr(TInteraction, "timestamp", None)),
    )

    for model_cls, criterion, ts_col in queries:
        if ts_col is None:
            continue
        try:
            rows = (
                session.query(func.date(ts_col))
                .filter(criterion, ts_col.isnot(None))
                .distinct()
                .all()
            )
            for (d_val,) in rows:
                dk = _as_date_key(d_val)
                if dk:
                    all_dates.add(dk)
        except Exception:
            session.rollback() if hasattr(session, "rollback") else None

    recent_30d = sum(1 for dk in all_dates if dk >= cutoff_30d)
    return len(all_dates), recent_30d


def evaluate_user_macro_thermo(
    user_id: Optional[int],
    *,
    session=None,
    now: Optional[datetime] = None,
    persist: bool = True,
    override_verified_days: Optional[int] = None,
    override_recent_days_30d: Optional[int] = None,
) -> Dict[str, Any]:
    """Evaluate a member's permanent Macro-Thermo Maturity, dynamic Vitality, and perk multipliers."""
    now_dt = _naive_utc(now)
    if not user_id:
        base_sim = simulate_macro_thermo(0, 50.0, mode="maturity_vitality")
        return {
            **base_sim,
            "user_id": None,
            "verified_active_days": 0,
            "recent_active_days_30d": 0,
            "monotonic_protected": True,
        }

    session = session or db.session
    ensure_macro_thermo_tables(session)

    if override_verified_days is not None and override_recent_days_30d is not None:
        live_days = max(0, int(override_verified_days))
        recent_30d = max(0, int(override_recent_days_30d))
    else:
        live_days, recent_30d = collect_verified_participation_dates(session, int(user_id), now=now_dt)

    state = session.query(UserMacroThermoState).filter_by(user_id=int(user_id)).first()
    if state is None and persist:
        state = UserMacroThermoState(
            user_id=int(user_id),
            highest_verified_active_days=0,
            highest_stage_achieved=0,
        )
        session.add(state)

    prior_highest = int(state.highest_verified_active_days or 0) if state is not None else 0
    permanent_days = max(prior_highest, live_days)

    # Dynamic Vitality blends 30-day active cadence (65%) with Temporal Thermo consistency (35%)
    cadence_score = _clamp(recent_30d / float(VITALITY_FULL_CADENCE_DAYS), 0.0, 1.0)
    try:
        from musicchain.core.temporal_thermo import active_temporal_thermo_snapshot

        t_snap = active_temporal_thermo_snapshot(int(user_id), session=session, now=now_dt)
        temporal_cons = float(t_snap.get("composite_consistency", 0.5) or 0.5)
        gov_scalar = float(t_snap.get("gov_scalar", 1.0) or 1.0)
    except Exception:
        temporal_cons = 0.5
        gov_scalar = 1.0

    vitality = round(_clamp(0.65 * cadence_score + 0.35 * temporal_cons, 0.0, 1.0), 4)
    stage_info = resolve_macro_stage(permanent_days)
    amp = compute_macro_amplification(permanent_days, vitality, gov_scalar=gov_scalar)
    rel = amp["relative_amplification"]

    if state is not None and persist:
        state.highest_verified_active_days = permanent_days
        state.highest_stage_achieved = max(int(state.highest_stage_achieved or 0), int(stage_info["achieved_stage"]))
        state.last_vitality_score = vitality
        state.last_recent_active_days_30d = recent_30d
        state.last_effective_amplification = rel
        state.updated_at = now_dt
        try:
            session.flush()
        except Exception:
            pass

    sim_payload = simulate_macro_thermo(
        permanent_days,
        vitality * 100.0,
        mode="maturity_vitality",
        gov_scalar=gov_scalar,
    )
    return {
        **sim_payload,
        "user_id": int(user_id),
        "verified_active_days": permanent_days,
        "live_observed_days": live_days,
        "recent_active_days_30d": recent_30d,
        "cadence_score_30d": round(cadence_score, 4),
        "temporal_consistency": round(temporal_cons, 4),
        "monotonic_protected": True,
    }


def enrich_upgrade_rows_with_macro_thermo(
    upgrade_rows: List[Dict[str, Any]],
    macro_snapshot: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Attach Macro-Thermo effective and Continuum-max perk descriptions to Upgrade Catalog rows."""
    rel = float(macro_snapshot.get("relative_amplification", 0.0) or 0.0)
    enriched: List[Dict[str, Any]] = []
    for row in upgrade_rows:
        slug = str(row.get("slug", ""))
        spec = UPGRADE_THERMO_SPECS.get(slug)
        item = dict(row)
        if spec:
            eff_parts = []
            max_parts = []
            for eff in spec["effects"]:
                cur_val = amplify_perk_pct(eff["base_pct"], rel, is_governance=eff["is_governance"])
                max_val = amplify_perk_pct(eff["base_pct"], MAX_RELATIVE_AMPLIFICATION, is_governance=eff["is_governance"])
                eff_parts.append(f"+{cur_val:.2f}% {eff['label']}")
                max_parts.append(f"+{max_val:.2f}% {eff['label']}")
            item["thermo_effective_bonus"] = " & ".join(eff_parts)
            item["thermo_continuum_max_bonus"] = " & ".join(max_parts)
            item["thermo_amplification_pct"] = macro_snapshot.get("relative_amplification_pct", 0.0)
        enriched.append(item)
    return enriched


def enrich_stack_tiers_with_macro_thermo(
    tiers: List[Dict[str, Any]],
    macro_snapshot: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Attach Macro-Thermo effective and Continuum-max perk values to MC Stack Tier rows."""
    rel = float(macro_snapshot.get("relative_amplification", 0.0) or 0.0)
    out: List[Dict[str, Any]] = []
    for tier in tiers:
        label = str(tier.get("label", ""))
        spec = STACK_TIER_THERMO_SPECS.get(label)
        item = dict(tier)
        if spec:
            cur_val = amplify_perk_pct(spec["base_pct"], rel, is_governance=spec["is_governance"])
            max_val = amplify_perk_pct(spec["base_pct"], MAX_RELATIVE_AMPLIFICATION, is_governance=spec["is_governance"])
            item["base_pct"] = spec["base_pct"]
            item["thermo_effective_pct"] = cur_val
            item["thermo_max_pct"] = max_val
            item["thermo_effective_bonus"] = f"+{cur_val:.2f}% {spec['effect_label']}"
            item["thermo_max_bonus"] = f"+{max_val:.2f}% {spec['effect_label']}"
        out.append(item)
    return out
