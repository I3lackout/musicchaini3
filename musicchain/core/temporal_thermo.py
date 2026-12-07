"""i+3 Temporal Thermo & 310-Minute Temporal ThermoBoost Engine.

Introduces elapsed-time consistency between consecutive Daily Claims and 3-Day GENs
as a bounded economic dimension of the MusicChain Multi-ThermoDynamic Field:
- Humane anti-alarm-clock timing plateaus:
    * Daily Claim: full 100% credit across 20h–32h (plus valid early new-Berlin-day claims >= 4h),
      smooth decay across 32h–72h, soft floor beyond 72h.
    * 3-Day GEN: full 100% credit across 72h–96h (24h grace plateau after cooldown),
      smooth decay across 96h–168h, soft floor beyond 168h.
- Bounded +/-1.45 percentage-point regulation per activation (modulated by Thermo-GOV scalar):
    * Daily Claim Boost (310 min): 3.55% (Very Cold) .. 5.00% (Stable) .. 6.45% (Maximum)
    * 3-Day GEN Boost (310 min):   6.05% (Very Cold) .. 7.50% (Stable) .. 8.95% (Maximum)
    * Combined overlap ceiling:    9.60% .. 12.50% .. 15.40% (hard cap 1.154x)
- Global MusicChain ThermoField telemetry:
    * Mean/median collection delay after eligibility
    * Daily Claim & 3-Day GEN consistency across active members
    * Active personal 310-minute ThermoBoost fields
    * Marginal resource issuance attributable to Temporal ThermoBoost
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import statistics
from typing import Any, Dict, List, Optional, Tuple

from extensions import db


TEMPORAL_THERMO_VERSION = "temporal-thermo-i+3-v1.0"
TEMPORAL_BOOST_DURATION_MINUTES = 310
TEMPORAL_BOOST_DURATION = timedelta(minutes=TEMPORAL_BOOST_DURATION_MINUTES)

DAILY_CLAIM_BASE_BOOST_PCT = 5.00
THREE_DAY_GEN_BASE_BOOST_PCT = 7.50
MAX_THERMO_ADJUSTMENT_PP = 1.45

DAILY_MIN_BOOST_PCT = 3.55
DAILY_MAX_BOOST_PCT = 6.45
GEN_MIN_BOOST_PCT = 6.05
GEN_MAX_BOOST_PCT = 8.95
HARD_MIN_COMBINED_BOOST_PCT = 9.60
HARD_MAX_COMBINED_BOOST_PCT = 15.40

# Humane timing windows (hours)
DAILY_ELIGIBLE_HOURS = 20.0
DAILY_GRACE_PLATEAU_MAX_HOURS = 32.0
DAILY_DECAY_FLOOR_HOURS = 72.0

GEN_ELIGIBLE_HOURS = 72.0
GEN_GRACE_PLATEAU_MAX_HOURS = 96.0
GEN_DECAY_FLOOR_HOURS = 168.0

DEFAULT_EMA_ALPHA = 0.30
DEFAULT_INITIAL_CONSISTENCY = 0.50  # Starts in Stable band (5.00% / 7.50%)

TEMPORAL_THERMO_BANDS: Tuple[Dict[str, Any], ...] = (
    {
        "key": "very_cold",
        "label": "Very Cold",
        "min_score": 0.00,
        "max_score": 0.20,
        "daily_boost_pct": 3.55,
        "gen_boost_pct": 6.05,
        "combined_boost_pct": 9.60,
    },
    {
        "key": "cold",
        "label": "Cold",
        "min_score": 0.20,
        "max_score": 0.40,
        "daily_boost_pct": 4.25,
        "gen_boost_pct": 6.75,
        "combined_boost_pct": 11.00,
    },
    {
        "key": "stable",
        "label": "Stable",
        "min_score": 0.40,
        "max_score": 0.65,
        "daily_boost_pct": 5.00,
        "gen_boost_pct": 7.50,
        "combined_boost_pct": 12.50,
    },
    {
        "key": "warm",
        "label": "Warm",
        "min_score": 0.65,
        "max_score": 0.85,
        "daily_boost_pct": 5.75,
        "gen_boost_pct": 8.25,
        "combined_boost_pct": 14.00,
    },
    {
        "key": "maximum",
        "label": "Maximum",
        "min_score": 0.85,
        "max_score": 1.01,
        "daily_boost_pct": 6.45,
        "gen_boost_pct": 8.95,
        "combined_boost_pct": 15.40,
    },
)


def _naive_utc(value: Optional[datetime] = None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _format_remaining(seconds: int) -> str:
    if seconds <= 0:
        return "0m"
    hours, rem = divmod(int(seconds), 3600)
    minutes = rem // 60
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{max(1, minutes)}m"


class UserTemporalThermoState(db.Model):
    """Per-user Temporal Thermo consistency & active 310-minute boost ledger."""

    __tablename__ = "user_temporal_thermo_state"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, unique=True, nullable=False, index=True)

    daily_consistency = db.Column(db.Float, nullable=False, default=DEFAULT_INITIAL_CONSISTENCY)
    gen_consistency = db.Column(db.Float, nullable=False, default=DEFAULT_INITIAL_CONSISTENCY)
    daily_claim_samples = db.Column(db.Integer, nullable=False, default=0)
    gen_claim_samples = db.Column(db.Integer, nullable=False, default=0)

    last_daily_elapsed_hours = db.Column(db.Float, nullable=True)
    last_gen_elapsed_hours = db.Column(db.Float, nullable=True)
    last_daily_delay_hours = db.Column(db.Float, nullable=True)
    last_gen_delay_hours = db.Column(db.Float, nullable=True)

    daily_boost_pct = db.Column(db.Float, nullable=False, default=0.0)
    daily_boost_starts_at = db.Column(db.DateTime, nullable=True)
    daily_boost_ends_at = db.Column(db.DateTime, nullable=True)

    gen_boost_pct = db.Column(db.Float, nullable=False, default=0.0)
    gen_boost_starts_at = db.Column(db.DateTime, nullable=True)
    gen_boost_ends_at = db.Column(db.DateTime, nullable=True)

    gov_scalar_applied = db.Column(db.Float, nullable=False, default=1.0)

    issued_mccc_total = db.Column(db.Float, nullable=False, default=0.0)
    issued_fuel_total = db.Column(db.Float, nullable=False, default=0.0)
    issued_gas_total = db.Column(db.Float, nullable=False, default=0.0)

    updated_at = db.Column(db.DateTime, nullable=False, default=_naive_utc)


def ensure_temporal_thermo_tables(session=None) -> None:
    """Create user_temporal_thermo_state lazily if migrations have not run yet."""
    session = session or db.session
    try:
        bind = session.get_bind()
        if bind is not None:
            UserTemporalThermoState.__table__.create(bind=bind, checkfirst=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Pure Timing & Boost Math
# ---------------------------------------------------------------------------


def score_daily_claim_elapsed(elapsed_hours: Optional[float]) -> Tuple[float, Optional[float]]:
    """Return (step_consistency_score [0, 1], delay_after_eligibility_hours) for a Daily Claim.

    Grants a generous 12-hour grace plateau (20h..32h, plus valid Berlin-day drift claims >= 4h)
    so members never need midnight alarms or minute-exact claiming.
    """
    if elapsed_hours is None or elapsed_hours < 0:
        return DEFAULT_INITIAL_CONSISTENCY, None
    hrs = float(elapsed_hours)
    delay = max(0.0, hrs - DAILY_ELIGIBLE_HOURS)
    if hrs < 4.0:
        return DEFAULT_INITIAL_CONSISTENCY, delay
    if hrs <= DAILY_GRACE_PLATEAU_MAX_HOURS:
        return 1.0, delay
    if hrs >= DAILY_DECAY_FLOOR_HOURS:
        return 0.0, delay
    span = DAILY_DECAY_FLOOR_HOURS - DAILY_GRACE_PLATEAU_MAX_HOURS
    score = (DAILY_DECAY_FLOOR_HOURS - hrs) / span
    return round(_clamp(score, 0.0, 1.0), 4), round(delay, 4)


def score_three_day_gen_elapsed(elapsed_hours: Optional[float]) -> Tuple[float, Optional[float]]:
    """Return (step_consistency_score [0, 1], delay_after_eligibility_hours) for a 3-Day GEN.

    Grants a generous 24-hour grace plateau (72h..96h) after the 72h cooldown completes.
    """
    if elapsed_hours is None or elapsed_hours < 0:
        return DEFAULT_INITIAL_CONSISTENCY, None
    hrs = float(elapsed_hours)
    delay = max(0.0, hrs - GEN_ELIGIBLE_HOURS)
    if hrs <= GEN_GRACE_PLATEAU_MAX_HOURS:
        return 1.0, round(delay, 4)
    if hrs >= GEN_DECAY_FLOOR_HOURS:
        return 0.0, round(delay, 4)
    span = GEN_DECAY_FLOOR_HOURS - GEN_GRACE_PLATEAU_MAX_HOURS
    score = (GEN_DECAY_FLOOR_HOURS - hrs) / span
    return round(_clamp(score, 0.0, 1.0), 4), round(delay, 4)


def update_ema_consistency(
    previous_consistency: Optional[float],
    step_score: float,
    *,
    samples_before: int = 0,
    alpha: float = DEFAULT_EMA_ALPHA,
) -> float:
    """Smooth consistency across consecutive claims so one late day never wipes out history."""
    base = DEFAULT_INITIAL_CONSISTENCY if previous_consistency is None else _clamp(previous_consistency, 0.0, 1.0)
    step = _clamp(step_score, 0.0, 1.0)
    if samples_before <= 0:
        # First recorded claim blends baseline Stable (0.50) toward the observed step
        blended = 0.65 * base + 0.35 * step
        return round(_clamp(blended, 0.0, 1.0), 4)
    a = _clamp(alpha, 0.05, 1.0)
    return round(_clamp((1.0 - a) * base + a * step, 0.0, 1.0), 4)


def classify_temporal_thermo_band(score: float, *, gov_scalar: float = 1.0) -> Dict[str, Any]:
    """Map a consistency score [0, 1] onto the 5-band Temporal Thermo table."""
    s = _clamp(score, 0.0, 1.0)
    g = _clamp(gov_scalar, 0.50, 1.00)
    matched = TEMPORAL_THERMO_BANDS[2]  # Stable fallback
    for band in TEMPORAL_THERMO_BANDS:
        if band["min_score"] <= s < band["max_score"]:
            matched = band
            break

    # Apply Thermo-GOV scalar strictly to the +/- deviation around Stable (5.00% / 7.50%)
    daily_delta = (float(matched["daily_boost_pct"]) - DAILY_CLAIM_BASE_BOOST_PCT) * g
    gen_delta = (float(matched["gen_boost_pct"]) - THREE_DAY_GEN_BASE_BOOST_PCT) * g
    daily_pct = round(_clamp(DAILY_CLAIM_BASE_BOOST_PCT + daily_delta, DAILY_MIN_BOOST_PCT, DAILY_MAX_BOOST_PCT), 2)
    gen_pct = round(_clamp(THREE_DAY_GEN_BASE_BOOST_PCT + gen_delta, GEN_MIN_BOOST_PCT, GEN_MAX_BOOST_PCT), 2)
    combined_pct = round(_clamp(daily_pct + gen_pct, HARD_MIN_COMBINED_BOOST_PCT, HARD_MAX_COMBINED_BOOST_PCT), 2)
    return {
        "key": matched["key"],
        "label": matched["label"],
        "score": round(s, 4),
        "daily_boost_pct": daily_pct,
        "gen_boost_pct": gen_pct,
        "combined_boost_pct": combined_pct,
        "gov_scalar": round(g, 4),
    }


def simulate_temporal_thermo(
    daily_consistency_pct: float,
    gen_consistency_pct: float,
    *,
    gov_scalar: float = 1.0,
    mode: str = "linear",
) -> Dict[str, Any]:
    """Interactive simulator model for 0..100% Daily Claim & 3-Day GEN Temporal Thermo."""
    d_norm = _clamp(float(daily_consistency_pct) / 100.0, 0.0, 1.0)
    g_norm = _clamp(float(gen_consistency_pct) / 100.0, 0.0, 1.0)
    gov = _clamp(float(gov_scalar), 0.50, 1.00)

    if mode == "stepped":
        d_band = classify_temporal_thermo_band(d_norm, gov_scalar=gov)
        g_band = classify_temporal_thermo_band(g_norm, gov_scalar=gov)
        daily_pct = d_band["daily_boost_pct"]
        gen_pct = g_band["gen_boost_pct"]
    else:
        # Linear +/-1.45 pp around 5.00% and 7.50%
        daily_pct = round(
            _clamp(
                DAILY_CLAIM_BASE_BOOST_PCT + gov * MAX_THERMO_ADJUSTMENT_PP * (2.0 * d_norm - 1.0),
                DAILY_MIN_BOOST_PCT,
                DAILY_MAX_BOOST_PCT,
            ),
            2,
        )
        gen_pct = round(
            _clamp(
                THREE_DAY_GEN_BASE_BOOST_PCT + gov * MAX_THERMO_ADJUSTMENT_PP * (2.0 * g_norm - 1.0),
                GEN_MIN_BOOST_PCT,
                GEN_MAX_BOOST_PCT,
            ),
            2,
        )

    combined_pct = round(_clamp(daily_pct + gen_pct, 0.0, HARD_MAX_COMBINED_BOOST_PCT), 2)
    avg_band = classify_temporal_thermo_band((d_norm + g_norm) / 2.0, gov_scalar=gov)
    return {
        "version": TEMPORAL_THERMO_VERSION,
        "mode": mode,
        "duration_minutes": TEMPORAL_BOOST_DURATION_MINUTES,
        "daily_consistency_pct": round(d_norm * 100.0, 1),
        "gen_consistency_pct": round(g_norm * 100.0, 1),
        "daily_boost_pct": daily_pct,
        "gen_boost_pct": gen_pct,
        "combined_boost_pct": combined_pct,
        "combined_multiplier": round(1.0 + combined_pct / 100.0, 5),
        "band_key": avg_band["key"],
        "band_label": avg_band["label"],
        "gov_scalar": round(gov, 4),
        "hard_cap_pct": HARD_MAX_COMBINED_BOOST_PCT,
    }


def _resolve_default_gov_scalar(session=None) -> float:
    """Fetch bounded Thermo-GOV scalar [0.75, 1.00] if available, defaulting to 1.0."""
    try:
        from musicchain.core.penta_nexus import resolve_thermo_gov_regulation

        reg = resolve_thermo_gov_regulation(session=session)
        return _clamp(float(reg.get("temporal_gov_scalar", 1.0) or 1.0), 0.50, 1.00)
    except Exception:
        return 1.0


# ---------------------------------------------------------------------------
# Stateful Claim Recording & Active Snapshot
# ---------------------------------------------------------------------------


def record_claim_temporal_thermo(
    session,
    user_id: int,
    *,
    daily_claimed: bool,
    gen_claimed: bool,
    prev_last_daily: Optional[datetime] = None,
    prev_last_gen: Optional[datetime] = None,
    now: Optional[datetime] = None,
    gov_scalar: Optional[float] = None,
) -> Dict[str, Any]:
    """Update user Temporal Thermo consistency and activate 310-minute boost window(s)."""
    session = session or db.session
    # Schema is installed by migration; runtime DDL can break claim atomicity.
    now_dt = _naive_utc(now)
    gov = _clamp(
        float(gov_scalar) if gov_scalar is not None else _resolve_default_gov_scalar(session),
        0.50,
        1.00,
    )

    state = (
        session.query(UserTemporalThermoState)
        .filter_by(user_id=int(user_id))
        .first()
    )
    if state is None:
        state = UserTemporalThermoState(
            user_id=int(user_id),
            daily_consistency=DEFAULT_INITIAL_CONSISTENCY,
            gen_consistency=DEFAULT_INITIAL_CONSISTENCY,
            daily_claim_samples=0,
            gen_claim_samples=0,
        )
        session.add(state)

    if daily_claimed:
        prev_d = _naive_utc(prev_last_daily) if (prev_last_daily and prev_last_daily != datetime.min) else None
        elapsed_d = ((now_dt - prev_d).total_seconds() / 3600.0) if prev_d else None
        step_d, delay_d = score_daily_claim_elapsed(elapsed_d)
        samples_before = int(state.daily_claim_samples or 0)
        state.daily_consistency = update_ema_consistency(
            state.daily_consistency,
            step_d,
            samples_before=samples_before,
        )
        state.daily_claim_samples = samples_before + 1
        state.last_daily_elapsed_hours = round(elapsed_d, 4) if elapsed_d is not None else None
        state.last_daily_delay_hours = delay_d
        d_band = classify_temporal_thermo_band(state.daily_consistency, gov_scalar=gov)
        state.daily_boost_pct = float(d_band["daily_boost_pct"])
        state.daily_boost_starts_at = now_dt
        state.daily_boost_ends_at = now_dt + TEMPORAL_BOOST_DURATION

    if gen_claimed:
        prev_g = _naive_utc(prev_last_gen) if (prev_last_gen and prev_last_gen != datetime.min) else None
        elapsed_g = ((now_dt - prev_g).total_seconds() / 3600.0) if prev_g else None
        step_g, delay_g = score_three_day_gen_elapsed(elapsed_g)
        samples_before_g = int(state.gen_claim_samples or 0)
        state.gen_consistency = update_ema_consistency(
            state.gen_consistency,
            step_g,
            samples_before=samples_before_g,
        )
        state.gen_claim_samples = samples_before_g + 1
        state.last_gen_elapsed_hours = round(elapsed_g, 4) if elapsed_g is not None else None
        state.last_gen_delay_hours = delay_g
        g_band = classify_temporal_thermo_band(state.gen_consistency, gov_scalar=gov)
        state.gen_boost_pct = float(g_band["gen_boost_pct"])
        state.gen_boost_starts_at = now_dt
        state.gen_boost_ends_at = now_dt + TEMPORAL_BOOST_DURATION

    state.gov_scalar_applied = gov
    state.updated_at = now_dt
    session.flush()
    return active_temporal_thermo_snapshot(int(user_id), session=session, now=now_dt)


def active_temporal_thermo_snapshot(
    user_id: Optional[int],
    *,
    session=None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Return active 310-minute Temporal ThermoBoost state & consistency preview for a user."""
    now_dt = _naive_utc(now)
    default_d_band = classify_temporal_thermo_band(DEFAULT_INITIAL_CONSISTENCY)
    default_g_band = classify_temporal_thermo_band(DEFAULT_INITIAL_CONSISTENCY)
    empty: Dict[str, Any] = {
        "version": TEMPORAL_THERMO_VERSION,
        "server_now_iso": f"{now_dt.isoformat()}Z",
        "active": False,
        "daily_active": False,
        "gen_active": False,
        "active_daily_boost_pct": 0.0,
        "active_gen_boost_pct": 0.0,
        "active_combined_boost_pct": 0.0,
        "active_multiplier": 1.0,
        "daily_remaining_seconds": 0,
        "daily_remaining_label": "",
        "daily_ends_at_iso": None,
        "gen_remaining_seconds": 0,
        "gen_remaining_label": "",
        "gen_ends_at_iso": None,
        "daily_consistency": DEFAULT_INITIAL_CONSISTENCY,
        "daily_consistency_pct": 50.0,
        "gen_consistency": DEFAULT_INITIAL_CONSISTENCY,
        "gen_consistency_pct": 50.0,
        "composite_consistency": DEFAULT_INITIAL_CONSISTENCY,
        "band_key": default_d_band["key"],
        "band_label": default_d_band["label"],
        "next_daily_boost_pct": default_d_band["daily_boost_pct"],
        "next_gen_boost_pct": default_g_band["gen_boost_pct"],
        "next_combined_boost_pct": default_d_band["combined_boost_pct"],
        "duration_minutes": TEMPORAL_BOOST_DURATION_MINUTES,
        "hard_cap_pct": HARD_MAX_COMBINED_BOOST_PCT,
        "bands": list(TEMPORAL_THERMO_BANDS),
        "tolerance": {
            "daily_plateau_hours": f"{int(DAILY_ELIGIBLE_HOURS)}h–{int(DAILY_GRACE_PLATEAU_MAX_HOURS)}h",
            "gen_plateau_hours": f"{int(GEN_ELIGIBLE_HOURS)}h–{int(GEN_GRACE_PLATEAU_MAX_HOURS)}h",
        },
    }
    if not user_id:
        return empty

    session = session or db.session
    # Schema is installed by migration; runtime DDL can break claim atomicity.
    state = (
        session.query(UserTemporalThermoState)
        .filter_by(user_id=int(user_id))
        .first()
    )
    if state is None:
        return empty

    gov = _clamp(float(state.gov_scalar_applied or 1.0), 0.50, 1.00)
    d_cons = _clamp(float(state.daily_consistency if state.daily_consistency is not None else DEFAULT_INITIAL_CONSISTENCY), 0.0, 1.0)
    g_cons = _clamp(float(state.gen_consistency if state.gen_consistency is not None else DEFAULT_INITIAL_CONSISTENCY), 0.0, 1.0)
    comp_cons = round((d_cons + g_cons) / 2.0, 4)

    d_band = classify_temporal_thermo_band(d_cons, gov_scalar=gov)
    g_band = classify_temporal_thermo_band(g_cons, gov_scalar=gov)
    comp_band = classify_temporal_thermo_band(comp_cons, gov_scalar=gov)

    d_end = _naive_utc(state.daily_boost_ends_at) if state.daily_boost_ends_at else None
    g_end = _naive_utc(state.gen_boost_ends_at) if state.gen_boost_ends_at else None

    d_rem = max(0, int((d_end - now_dt).total_seconds())) if (d_end and d_end > now_dt) else 0
    g_rem = max(0, int((g_end - now_dt).total_seconds())) if (g_end and g_end > now_dt) else 0

    d_active = d_rem > 0
    g_active = g_rem > 0
    act_d_pct = round(float(state.daily_boost_pct or 0.0), 2) if d_active else 0.0
    act_g_pct = round(float(state.gen_boost_pct or 0.0), 2) if g_active else 0.0
    act_comb_pct = round(_clamp(act_d_pct + act_g_pct, 0.0, HARD_MAX_COMBINED_BOOST_PCT), 2)

    return {
        **empty,
        "active": bool(d_active or g_active),
        "daily_active": d_active,
        "gen_active": g_active,
        "active_daily_boost_pct": act_d_pct,
        "active_gen_boost_pct": act_g_pct,
        "active_combined_boost_pct": act_comb_pct,
        "active_multiplier": round(1.0 + act_comb_pct / 100.0, 5),
        "daily_remaining_seconds": d_rem,
        "daily_remaining_label": _format_remaining(d_rem),
        "daily_ends_at_iso": f"{d_end.isoformat()}Z" if d_end and d_active else None,
        "gen_remaining_seconds": g_rem,
        "gen_remaining_label": _format_remaining(g_rem),
        "gen_ends_at_iso": f"{g_end.isoformat()}Z" if g_end and g_active else None,
        "daily_consistency": round(d_cons, 4),
        "daily_consistency_pct": round(d_cons * 100.0, 1),
        "gen_consistency": round(g_cons, 4),
        "gen_consistency_pct": round(g_cons * 100.0, 1),
        "composite_consistency": comp_cons,
        "band_key": comp_band["key"],
        "band_label": comp_band["label"],
        "next_daily_boost_pct": d_band["daily_boost_pct"],
        "next_gen_boost_pct": g_band["gen_boost_pct"],
        "next_combined_boost_pct": round(
            _clamp(d_band["daily_boost_pct"] + g_band["gen_boost_pct"], HARD_MIN_COMBINED_BOOST_PCT, HARD_MAX_COMBINED_BOOST_PCT),
            2,
        ),
        "daily_claim_samples": int(state.daily_claim_samples or 0),
        "gen_claim_samples": int(state.gen_claim_samples or 0),
        "gov_scalar": gov,
        "issued_totals": {
            "mccc": round(float(state.issued_mccc_total or 0.0), 10),
            "fuel": round(float(state.issued_fuel_total or 0.0), 10),
            "gas": round(float(state.issued_gas_total or 0.0), 10),
        },
    }


def record_temporal_boost_issuance(
    session,
    user_id: int,
    *,
    mccc_delta: float = 0.0,
    fuel_delta: float = 0.0,
    gas_delta: float = 0.0,
) -> None:
    """Track marginal resource issuance caused by active personal Temporal ThermoBoost fields."""
    if not user_id:
        return
    if mccc_delta <= 0 and fuel_delta <= 0 and gas_delta <= 0:
        return
    session = session or db.session
    ensure_temporal_thermo_tables(session)
    state = session.query(UserTemporalThermoState).filter_by(user_id=int(user_id)).first()
    if state is None:
        return
    state.issued_mccc_total = float(state.issued_mccc_total or 0.0) + max(0.0, float(mccc_delta))
    state.issued_fuel_total = float(state.issued_fuel_total or 0.0) + max(0.0, float(fuel_delta))
    state.issued_gas_total = float(state.issued_gas_total or 0.0) + max(0.0, float(gas_delta))
    state.updated_at = _naive_utc()


def build_global_temporal_thermofield_snapshot(
    session=None,
    *,
    now: Optional[datetime] = None,
    active_window_days: int = 30,
) -> Dict[str, Any]:
    """Aggregate global MusicChain Temporal ThermoField participation & issuance metrics."""
    session = session or db.session
    ensure_temporal_thermo_tables(session)
    now_dt = _naive_utc(now)
    cutoff = now_dt - timedelta(days=max(1, int(active_window_days)))

    rows: List[UserTemporalThermoState] = (
        session.query(UserTemporalThermoState)
        .filter(UserTemporalThermoState.updated_at >= cutoff)
        .all()
    )

    daily_delays = [float(r.last_daily_delay_hours) for r in rows if r.last_daily_delay_hours is not None]
    gen_delays = [float(r.last_gen_delay_hours) for r in rows if r.last_gen_delay_hours is not None]
    daily_cons = [float(r.daily_consistency) for r in rows if r.daily_consistency is not None]
    gen_cons = [float(r.gen_consistency) for r in rows if r.gen_consistency is not None]

    band_counts = {b["key"]: 0 for b in TEMPORAL_THERMO_BANDS}
    active_fields = 0
    active_daily_fields = 0
    active_gen_fields = 0

    for r in rows:
        comp = ((float(r.daily_consistency or 0.5)) + (float(r.gen_consistency or 0.5))) / 2.0
        b = classify_temporal_thermo_band(comp)
        band_counts[b["key"]] = band_counts.get(b["key"], 0) + 1
        d_on = bool(r.daily_boost_ends_at and _naive_utc(r.daily_boost_ends_at) > now_dt)
        g_on = bool(r.gen_boost_ends_at and _naive_utc(r.gen_boost_ends_at) > now_dt)
        if d_on:
            active_daily_fields += 1
        if g_on:
            active_gen_fields += 1
        if d_on or g_on:
            active_fields += 1

    all_rows: List[UserTemporalThermoState] = session.query(UserTemporalThermoState).all()
    total_mccc = sum(float(r.issued_mccc_total or 0.0) for r in all_rows)
    total_fuel = sum(float(r.issued_fuel_total or 0.0) for r in all_rows)
    total_gas = sum(float(r.issued_gas_total or 0.0) for r in all_rows)

    return {
        "version": TEMPORAL_THERMO_VERSION,
        "window_days": int(active_window_days),
        "tracked_active_members": len(rows),
        "avg_daily_delay_hours": round(statistics.mean(daily_delays), 3) if daily_delays else None,
        "median_daily_delay_hours": round(statistics.median(daily_delays), 3) if daily_delays else None,
        "avg_gen_delay_hours": round(statistics.mean(gen_delays), 3) if gen_delays else None,
        "median_gen_delay_hours": round(statistics.median(gen_delays), 3) if gen_delays else None,
        "avg_daily_consistency": round(statistics.mean(daily_cons), 4) if daily_cons else None,
        "avg_gen_consistency": round(statistics.mean(gen_cons), 4) if gen_cons else None,
        "band_distribution": band_counts,
        "active_personal_thermoboost_fields": active_fields,
        "active_daily_boost_fields": active_daily_fields,
        "active_gen_boost_fields": active_gen_fields,
        "additional_resource_issuance": {
            "mccc": round(total_mccc, 10),
            "fuel": round(total_fuel, 10),
            "gas": round(total_gas, 10),
        },
    }
