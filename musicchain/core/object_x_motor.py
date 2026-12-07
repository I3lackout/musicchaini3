"""I3 ObjectXMotor — Reusable Thermodynamic Evaluation Architecture (Phase 2).

Conceptual Architecture:
- Thermodynamic Objects (what we measure) vs. Thermodynamic States (their evaluated condition).
- 3 Core Thermodynamic Domains + 1 Global Aggregation Domain:
    1. track_thermo       (Domain A: individual music tracks)
    2. user_thermo        (Domain B: ecosystem participants, including creator component)
    3. field_thermo       (Domain C: extensible ecosystem fields & resources, incl. 25 Penta fields)
    4. musicchain_thermo  (Global Domain: overarching aggregation without signal double-counting)
- 3 Core Evaluation Axes per Domain (3 × 3 = 9 core domain-axis definitions):
    * Energy    (activity and intensity, normalized [0, 100])
    * Momentum  (direction and rate of change, signed [-100, +100] and normalized [0, 100])
    * Stability (persistence and resilience, normalized [0, 100])
- Seven-State Thermal Scale preserved:
    +3 Hot | +2 Emerging | +1 Rising | 0 Neutral | -1 Cooling | -2 Cold | -3 Frozen

Notice:
- A high-energy object can be Cooling (-1) if its trend (momentum) is declining.
- A low-energy object can be Rising (+1) if its trend (momentum) is positive.
- Missing metrics are explicitly marked unavailable/provisional rather than fabricated.
- Purely informational / diagnostic: never mutates XP, TrustLedger, or resource balances.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import UniqueConstraint

from extensions import db
from musicchain.core.thermal_status_labels import STATUS as LEGACY_THERMAL_STATUS


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Seven-State Thermal Scale & Domain Definitions
# ---------------------------------------------------------------------------

OBJECTXMOTOR_RULE_VERSION = "objectxmotor-v1.0"

THERMAL_STATE_NAMES: Dict[int, str] = {
    3: "Hot",
    2: "Emerging",
    1: "Rising",
    0: "Neutral",
    -1: "Cooling",
    -2: "Cold",
    -3: "Frozen",
}

THERMAL_NAME_TO_LEVEL: Dict[str, int] = {
    "hot": 3,
    "emerging": 2,
    "uplifting": 2,
    "rising": 1,
    "neutral": 0,
    "balanced": 0,
    "cooling": -1,
    "cooling down": -1,
    "cold": -2,
    "frozen": -3,
}

CORE_THERMO_DOMAINS: Tuple[str, ...] = (
    "track_thermo",
    "user_thermo",
    "field_thermo",
)

GLOBAL_THERMO_DOMAIN = "musicchain_thermo"
ALL_THERMO_DOMAINS: Tuple[str, ...] = CORE_THERMO_DOMAINS + (GLOBAL_THERMO_DOMAIN,)

OBJECTX_AXES: Tuple[str, ...] = ("energy", "momentum", "stability")


@dataclass(frozen=True)
class DomainAxisDefinition:
    """One of the 9 core domain-axis definitions (3 core domains × 3 axes)."""

    domain: str
    axis: str
    half_saturation_k: float
    window_days: int
    frost_days: int
    description: str


CORE_DOMAIN_AXIS_DEFINITIONS: Dict[Tuple[str, str], DomainAxisDefinition] = {
    ("track_thermo", "energy"): DomainAxisDefinition(
        domain="track_thermo",
        axis="energy",
        half_saturation_k=15.0,
        window_days=7,
        frost_days=103,
        description="Qualified listening volume, listener diversity, and track interaction intensity.",
    ),
    ("track_thermo", "momentum"): DomainAxisDefinition(
        domain="track_thermo",
        axis="momentum",
        half_saturation_k=8.0,
        window_days=7,
        frost_days=103,
        description="7-day vs prior 7-day pressure velocity and reactivation trajectory.",
    ),
    ("track_thermo", "stability"): DomainAxisDefinition(
        domain="track_thermo",
        axis="stability",
        half_saturation_k=1.0,
        window_days=14,
        frost_days=103,
        description="13/14-day resonance persistence and listener retention.",
    ),
    ("user_thermo", "energy"): DomainAxisDefinition(
        domain="user_thermo",
        axis="energy",
        half_saturation_k=20.0,
        window_days=13,
        frost_days=90,
        description="Qualified participation, listening, creator output, and community contributions.",
    ),
    ("user_thermo", "momentum"): DomainAxisDefinition(
        domain="user_thermo",
        axis="momentum",
        half_saturation_k=10.0,
        window_days=13,
        frost_days=90,
        description="Rate of change in qualified user participation across rolling windows.",
    ),
    ("user_thermo", "stability"): DomainAxisDefinition(
        domain="user_thermo",
        axis="stability",
        half_saturation_k=1.0,
        window_days=13,
        frost_days=90,
        description="Engagement stability (ES), reciprocity (IR), and day-to-day consistency.",
    ),
    ("field_thermo", "energy"): DomainAxisDefinition(
        domain="field_thermo",
        axis="energy",
        half_saturation_k=25.0,
        window_days=13,
        frost_days=60,
        description="Active throughput and verified signal magnitude in the ecosystem field.",
    ),
    ("field_thermo", "momentum"): DomainAxisDefinition(
        domain="field_thermo",
        axis="momentum",
        half_saturation_k=12.0,
        window_days=13,
        frost_days=60,
        description="Net directional drift of the ecosystem field against its baseline window.",
    ),
    ("field_thermo", "stability"): DomainAxisDefinition(
        domain="field_thermo",
        axis="stability",
        half_saturation_k=1.0,
        window_days=13,
        frost_days=60,
        description="Resilience, low volatility, and structural equilibrium of the field.",
    ),
}


# ---------------------------------------------------------------------------
# SQLAlchemy Persistence Models (ThermodynamicObject & ThermodynamicSnapshot)
# ---------------------------------------------------------------------------

class ThermodynamicObject(db.Model):
    """Canonical registry of evaluated thermodynamic objects across domains."""

    __tablename__ = "thermodynamic_objects"
    __table_args__ = (
        UniqueConstraint("domain", "object_key", name="uq_thermo_object_domain_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    domain = db.Column(db.String(32), nullable=False, index=True)
    object_key = db.Column(db.String(96), nullable=False, index=True)
    display_name = db.Column(db.String(160), nullable=False, default="")
    current_level = db.Column(db.Integer, nullable=True, index=True)
    current_state = db.Column(db.String(32), nullable=False, default="Neutral")
    energy_score = db.Column(db.Float, nullable=True)
    momentum_score = db.Column(db.Float, nullable=True)
    stability_score = db.Column(db.Float, nullable=True)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    is_provisional = db.Column(db.Boolean, nullable=False, default=False)
    rule_version = db.Column(db.String(32), nullable=False, default=OBJECTXMOTOR_RULE_VERSION)
    last_evaluated_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        lvl = self.current_level
        badge = LEGACY_THERMAL_STATUS.get(int(lvl), ("⚖️", "Balanced", "Harmonic", "Steady-Flow", "→")) if lvl is not None else ("•", "Unavailable", "No-Data", "Zero-Pulse", "•")
        return {
            "id": self.id,
            "domain": self.domain,
            "object_key": self.object_key,
            "display_name": self.display_name,
            "thermal_level": lvl,
            "thermal_state": self.current_state,
            "icon": badge[0],
            "legacy_label": badge[1],
            "energy_score": round(float(self.energy_score), 2) if self.energy_score is not None else None,
            "momentum_score": round(float(self.momentum_score), 2) if self.momentum_score is not None else None,
            "stability_score": round(float(self.stability_score), 2) if self.stability_score is not None else None,
            "is_available": bool(self.is_available),
            "is_provisional": bool(self.is_provisional),
            "rule_version": self.rule_version,
            "last_evaluated_at": self.last_evaluated_at.isoformat() if self.last_evaluated_at else None,
        }


class ThermodynamicSnapshot(db.Model):
    """Append-only historical snapshot of an I3 ObjectXMotor evaluation."""

    __tablename__ = "thermodynamic_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    thermo_object_id = db.Column(
        db.Integer,
        db.ForeignKey("thermodynamic_objects.id"),
        nullable=False,
        index=True,
    )
    domain = db.Column(db.String(32), nullable=False, index=True)
    object_key = db.Column(db.String(96), nullable=False, index=True)
    thermal_level = db.Column(db.Integer, nullable=True, index=True)
    thermal_state = db.Column(db.String(32), nullable=False, default="Neutral")
    energy_score = db.Column(db.Float, nullable=True)
    momentum_score = db.Column(db.Float, nullable=True)
    momentum_index = db.Column(db.Float, nullable=True)
    stability_score = db.Column(db.Float, nullable=True)
    window_days = db.Column(db.Integer, nullable=False, default=13)
    hysteresis_applied = db.Column(db.Boolean, nullable=False, default=False)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    is_provisional = db.Column(db.Boolean, nullable=False, default=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    metrics_hash = db.Column(db.String(64), nullable=False, default="")
    raw_metrics_json = db.Column(db.JSON, nullable=False, default=dict)
    rule_version = db.Column(db.String(32), nullable=False, default=OBJECTXMOTOR_RULE_VERSION)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "thermo_object_id": self.thermo_object_id,
            "domain": self.domain,
            "object_key": self.object_key,
            "thermal_level": self.thermal_level,
            "thermal_state": self.thermal_state,
            "energy_score": round(float(self.energy_score), 2) if self.energy_score is not None else None,
            "momentum_score": round(float(self.momentum_score), 2) if self.momentum_score is not None else None,
            "momentum_index": round(float(self.momentum_index), 2) if self.momentum_index is not None else None,
            "stability_score": round(float(self.stability_score), 2) if self.stability_score is not None else None,
            "window_days": self.window_days,
            "hysteresis_applied": bool(self.hysteresis_applied),
            "is_available": bool(self.is_available),
            "is_provisional": bool(self.is_provisional),
            "explanation": self.explanation,
            "metrics_hash": self.metrics_hash,
            "rule_version": self.rule_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def ensure_objectxmotor_tables(session=None) -> None:
    target = session or db.session
    bind = target.get_bind()
    for model in (ThermodynamicObject, ThermodynamicSnapshot):
        model.__table__.create(bind=bind, checkfirst=True)


# ---------------------------------------------------------------------------
# Metric Input & Evaluation Result Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ThermodynamicMetricInput:
    """Normalized or raw metric input for I3ObjectXMotor."""

    domain: str
    object_key: str
    display_name: str = ""
    current_activity: Optional[float] = None
    previous_activity: Optional[float] = None
    daily_series: Sequence[float] = ()
    unique_participants: int = 0
    reactivation_responders: int = 0
    days_since_last_activity: int = 0
    is_available: bool = True
    is_provisional: bool = False
    window_days: Optional[int] = None
    frost_days: Optional[int] = None
    event_ids: Sequence[str] = ()
    extra_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ObjectXEvaluationResult:
    """Deterministic output of I3ObjectXMotor evaluation."""

    domain: str
    object_key: str
    display_name: str
    thermal_level: Optional[int]
    thermal_state: str
    energy_score: Optional[float]
    momentum_score: Optional[float]
    momentum_index: Optional[float]
    stability_score: Optional[float]
    is_available: bool
    is_provisional: bool
    hysteresis_applied: bool
    deduplicated_event_count: int
    window_days: int
    rule_version: str
    explanation: str
    metrics_hash: str
    badge: Tuple[str, str, str, str, str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "object_key": self.object_key,
            "display_name": self.display_name,
            "thermal_level": self.thermal_level,
            "thermal_state": self.thermal_state,
            "icon": self.badge[0],
            "legacy_label": self.badge[1],
            "pressure_label": self.badge[2],
            "velocity_label": self.badge[3],
            "direction_arrow": self.badge[4],
            "energy_score": round(self.energy_score, 2) if self.energy_score is not None else None,
            "momentum_score": round(self.momentum_score, 2) if self.momentum_score is not None else None,
            "momentum_index": round(self.momentum_index, 2) if self.momentum_index is not None else None,
            "stability_score": round(self.stability_score, 2) if self.stability_score is not None else None,
            "is_available": self.is_available,
            "is_provisional": self.is_provisional,
            "hysteresis_applied": self.hysteresis_applied,
            "deduplicated_event_count": self.deduplicated_event_count,
            "window_days": self.window_days,
            "rule_version": self.rule_version,
            "explanation": self.explanation,
            "metrics_hash": self.metrics_hash,
        }


# ---------------------------------------------------------------------------
# I3 ObjectXMotor Core Implementation
# ---------------------------------------------------------------------------

def _saturating_norm_100(value: float, k: float) -> float:
    """Deterministic saturating normalization [0, 100]: 100 * x / (x + k)."""
    x = max(0.0, float(value or 0.0))
    denom = x + max(1e-6, float(k))
    return max(0.0, min(100.0, 100.0 * (x / denom)))


def _compute_series_stability_100(series: Sequence[float]) -> float:
    """Compute persistence & resilience score [0, 100] from day-bucketed activity series."""
    if not series:
        return 0.0
    clean = [max(0.0, float(v or 0.0)) for v in series]
    n = len(clean)
    total = sum(clean)
    if total <= 1e-12:
        return 0.0
    active_days = sum(1 for v in clean if v > 0)
    active_ratio = active_days / n
    sum_sq = sum(v * v for v in clean)
    inv_cv_sq = (total * total) / (n * sum_sq) if sum_sq > 1e-12 else 0.0
    score = 100.0 * (0.55 * active_ratio + 0.45 * max(0.0, min(1.0, inv_cv_sq)))
    return max(0.0, min(100.0, score))


class I3ObjectXMotor:
    """Reusable thermodynamic evaluation motor across Track, User, Field, and Global domains."""

    def __init__(
        self,
        *,
        hysteresis_margin: float = 3.5,
        cooldown_seconds: int = 300,
        reactivation_min_participants: int = 3,
        reactivation_min_responders: int = 2,
    ) -> None:
        self.hysteresis_margin = float(hysteresis_margin)
        self.cooldown_seconds = int(cooldown_seconds)
        self.reactivation_min_participants = int(reactivation_min_participants)
        self.reactivation_min_responders = int(reactivation_min_responders)

    def evaluate(
        self,
        metric_input: ThermodynamicMetricInput,
        *,
        previous_level: Optional[int] = None,
        previous_momentum: Optional[float] = None,
        previous_evaluated_at: Optional[datetime] = None,
        now: Optional[datetime] = None,
    ) -> ObjectXEvaluationResult:
        """Evaluate an object into Energy, Momentum, Stability, and a 7-state Thermal condition."""
        domain = metric_input.domain
        if domain not in ALL_THERMO_DOMAINS:
            raise ValueError(f"Unsupported thermodynamic domain: {domain}")

        energy_def = CORE_DOMAIN_AXIS_DEFINITIONS.get(
            (domain if domain in CORE_THERMO_DOMAINS else "field_thermo", "energy")
        )
        momentum_def = CORE_DOMAIN_AXIS_DEFINITIONS.get(
            (domain if domain in CORE_THERMO_DOMAINS else "field_thermo", "momentum")
        )
        window_days = int(metric_input.window_days or (energy_def.window_days if energy_def else 13))
        frost_days = int(metric_input.frost_days or (energy_def.frost_days if energy_def else 103))

        # Replay deduplication
        unique_events = set(metric_input.event_ids) if metric_input.event_ids else set()
        dedup_count = len(unique_events)
        replay_ratio = (
            (len(unique_events) / len(metric_input.event_ids))
            if metric_input.event_ids
            else 1.0
        )

        # Missing data handling: never fabricate scores
        if not metric_input.is_available or (
            metric_input.current_activity is None and not metric_input.daily_series
        ):
            payload_hash = hashlib.sha256(
                f"{domain}:{metric_input.object_key}:unavailable".encode("utf-8")
            ).hexdigest()
            return ObjectXEvaluationResult(
                domain=domain,
                object_key=metric_input.object_key,
                display_name=metric_input.display_name or metric_input.object_key,
                thermal_level=None,
                thermal_state="Unavailable",
                energy_score=None,
                momentum_score=None,
                momentum_index=None,
                stability_score=None,
                is_available=False,
                is_provisional=metric_input.is_provisional,
                hysteresis_applied=False,
                deduplicated_event_count=dedup_count,
                window_days=window_days,
                rule_version=OBJECTXMOTOR_RULE_VERSION,
                explanation="Insufficient verified source data; scores not fabricated.",
                metrics_hash=payload_hash,
                badge=("•", "Unavailable", "No-Data", "Zero-Pulse", "•"),
            )

        # Derive current and previous activity
        series = [max(0.0, float(v or 0.0)) for v in metric_input.daily_series]
        if metric_input.current_activity is not None:
            cur_raw = max(0.0, float(metric_input.current_activity)) * replay_ratio
        elif series:
            half = max(1, len(series) // 2)
            cur_raw = sum(series[-half:]) * replay_ratio
        else:
            cur_raw = 0.0

        if metric_input.previous_activity is not None:
            prev_raw = max(0.0, float(metric_input.previous_activity))
        elif len(series) >= 2:
            half = max(1, len(series) // 2)
            prev_raw = sum(series[:-half])
        else:
            prev_raw = cur_raw

        k_energy = energy_def.half_saturation_k if energy_def else 20.0
        k_mom = momentum_def.half_saturation_k if momentum_def else 10.0

        energy_score = _saturating_norm_100(cur_raw, k_energy)
        delta_raw = cur_raw - prev_raw
        # Signed momentum in [-100, +100] scaled by baseline magnitude so high-activity moderate declines map to Cooling (-1)
        effective_k_mom = max(1e-6, float(k_mom), 0.5 * (cur_raw + prev_raw))
        momentum_score = 100.0 * math.tanh(delta_raw / effective_k_mom)
        momentum_index = 50.0 + 0.5 * momentum_score

        if series:
            stability_score = _compute_series_stability_100(series)
        else:
            # Estimate stability from activity continuity between previous and current windows
            if cur_raw <= 0 and prev_raw <= 0:
                stability_score = 0.0
            else:
                denom = max(cur_raw, prev_raw, 1e-6)
                continuity = 1.0 - min(1.0, abs(cur_raw - prev_raw) / denom)
                stability_score = max(0.0, min(100.0, 100.0 * (0.6 * continuity + 0.4 * (energy_score / 100.0))))

        # Frost & reactivation check
        is_frozen = False
        if metric_input.days_since_last_activity >= frost_days:
            reactivated = (
                metric_input.unique_participants >= self.reactivation_min_participants
                and metric_input.reactivation_responders >= self.reactivation_min_responders
                and cur_raw > 0
            )
            if not reactivated:
                is_frozen = True

        # Classify into the 7 thermal states {-3, -2, -1, 0, +1, +2, +3}
        raw_level = self._classify_level(
            is_frozen=is_frozen,
            energy=energy_score,
            momentum=momentum_score,
            stability=stability_score,
        )

        # Hysteresis / cooldown protection near threshold boundaries
        hysteresis_applied = False
        final_level = raw_level
        eval_now = now or _utcnow()
        if (
            previous_level is not None
            and previous_level != raw_level
            and not is_frozen
            and previous_level != -3
        ):
            in_cooldown = (
                previous_evaluated_at is not None
                and (eval_now - previous_evaluated_at).total_seconds() < self.cooldown_seconds
            )
            near_boundary = (
                previous_momentum is not None
                and abs(momentum_score - previous_momentum) < self.hysteresis_margin
            )
            if abs(raw_level - previous_level) == 1 and (near_boundary or in_cooldown):
                final_level = int(previous_level)
                hysteresis_applied = True

        thermal_state = THERMAL_STATE_NAMES[final_level]
        badge = LEGACY_THERMAL_STATUS[final_level]
        explanation = self._build_explanation(
            domain=domain,
            object_key=metric_input.object_key,
            level=final_level,
            state=thermal_state,
            energy=energy_score,
            momentum=momentum_score,
            stability=stability_score,
            is_frozen=is_frozen,
            hysteresis_applied=hysteresis_applied,
        )

        metrics_payload = {
            "domain": domain,
            "object_key": metric_input.object_key,
            "cur_raw": round(cur_raw, 6),
            "prev_raw": round(prev_raw, 6),
            "energy": round(energy_score, 4),
            "momentum": round(momentum_score, 4),
            "stability": round(stability_score, 4),
            "level": final_level,
            "rule_version": OBJECTXMOTOR_RULE_VERSION,
        }
        metrics_hash = hashlib.sha256(
            json.dumps(metrics_payload, sort_keys=True).encode("utf-8")
        ).hexdigest()

        return ObjectXEvaluationResult(
            domain=domain,
            object_key=metric_input.object_key,
            display_name=metric_input.display_name or metric_input.object_key,
            thermal_level=final_level,
            thermal_state=thermal_state,
            energy_score=energy_score,
            momentum_score=momentum_score,
            momentum_index=momentum_index,
            stability_score=stability_score,
            is_available=True,
            is_provisional=metric_input.is_provisional,
            hysteresis_applied=hysteresis_applied,
            deduplicated_event_count=dedup_count,
            window_days=window_days,
            rule_version=OBJECTXMOTOR_RULE_VERSION,
            explanation=explanation,
            metrics_hash=metrics_hash,
            badge=badge,
        )

    @staticmethod
    def _classify_level(
        *,
        is_frozen: bool,
        energy: float,
        momentum: float,
        stability: float,
    ) -> int:
        """Map (energy, momentum, stability, frost) to {-3, -2, -1, 0, +1, +2, +3}.

        Enforces Section 4.4:
        - A high-scoring object (high energy) is still Cooling (-1) or Cold (-2)
          if its trend (momentum) is declining.
        - A low-scoring object (low energy) is still Rising (+1) or Emerging (+2)
          if its development trend (momentum) is positive.
        """
        if is_frozen:
            return -3

        # Declining trend takes precedence so high-scoring declining objects are Cooling/Cold
        if momentum <= -45.0 or (energy < 5.0 and momentum < -5.0):
            return -2  # Cold
        if momentum <= -8.0:
            return -1  # Cooling

        # Positive development trend:
        if momentum >= 55.0 and energy >= 55.0:
            return 3  # Hot
        if momentum >= 28.0 and energy >= 25.0:
            return 2  # Emerging
        if momentum >= 8.0:
            return 1  # Rising (even for low-energy objects with positive trend!)

        # Near-zero momentum: check if completely dormant & unstable
        if energy < 2.0 and stability < 5.0:
            return -2  # Cold

        return 0  # Neutral

    @staticmethod
    def _build_explanation(
        *,
        domain: str,
        object_key: str,
        level: int,
        state: str,
        energy: float,
        momentum: float,
        stability: float,
        is_frozen: bool,
        hysteresis_applied: bool,
    ) -> str:
        if is_frozen:
            return (
                f"[{domain}:{object_key}] Classified as Frozen (-3): inactivity exceeded frost horizon "
                "without community reactivation threshold."
            )
        trend_desc = (
            "accelerating upward"
            if momentum >= 28.0
            else "positive upward trend"
            if momentum >= 8.0
            else "declining steeply"
            if momentum <= -45.0
            else "cooling downward trend"
            if momentum <= -8.0
            else "steady equilibrium"
        )
        hyst_note = " (hysteresis stabilized near boundary)" if hysteresis_applied else ""
        return (
            f"[{domain}:{object_key}] {state} ({level:+d}){hyst_note}: "
            f"Energy={energy:.1f}/100, Momentum={momentum:+.1f} ({trend_desc}), "
            f"Stability={stability:.1f}/100."
        )

    def persist_evaluation(
        self,
        session,
        result: ObjectXEvaluationResult,
        *,
        raw_metrics: Optional[Mapping[str, Any]] = None,
    ) -> Tuple[ThermodynamicObject, ThermodynamicSnapshot]:
        """Upsert ThermodynamicObject and append an immutable ThermodynamicSnapshot."""
        ensure_objectxmotor_tables(session)
        now = _utcnow()
        obj = (
            session.query(ThermodynamicObject)
            .filter_by(domain=result.domain, object_key=result.object_key)
            .first()
        )
        if obj is None:
            obj = ThermodynamicObject(
                domain=result.domain,
                object_key=result.object_key,
                display_name=result.display_name,
                created_at=now,
            )
            session.add(obj)

        obj.display_name = result.display_name or obj.display_name
        obj.current_level = result.thermal_level
        obj.current_state = result.thermal_state
        obj.energy_score = result.energy_score
        obj.momentum_score = result.momentum_score
        obj.stability_score = result.stability_score
        obj.is_available = result.is_available
        obj.is_provisional = result.is_provisional
        obj.rule_version = result.rule_version
        obj.last_evaluated_at = now
        session.flush()

        snap = ThermodynamicSnapshot(
            thermo_object_id=int(obj.id),
            domain=result.domain,
            object_key=result.object_key,
            thermal_level=result.thermal_level,
            thermal_state=result.thermal_state,
            energy_score=result.energy_score,
            momentum_score=result.momentum_score,
            momentum_index=result.momentum_index,
            stability_score=result.stability_score,
            window_days=result.window_days,
            hysteresis_applied=result.hysteresis_applied,
            is_available=result.is_available,
            is_provisional=result.is_provisional,
            explanation=result.explanation,
            metrics_hash=result.metrics_hash,
            raw_metrics_json=dict(raw_metrics or {}),
            rule_version=result.rule_version,
            created_at=now,
        )
        session.add(snap)
        session.flush()
        return obj, snap


# ---------------------------------------------------------------------------
# Domain Evaluators & Global MusicChain Thermo Aggregation (No Double-Counting)
# ---------------------------------------------------------------------------

def evaluate_track_thermo(
    track_id: int,
    *,
    uploaded_at: Optional[date] = None,
    today: Optional[date] = None,
    listening_events: Sequence[Tuple[date, int]] = (),
    feedback_events: Sequence[Tuple[date, int]] = (),
    motor: Optional[I3ObjectXMotor] = None,
) -> ObjectXEvaluationResult:
    """Evaluate a Track Thermo object while preserving existing 7-state thermal lifecycle semantics."""
    from routes.helpers.thermal_lifecycle import FROST_DAYS, calculate_thermal_status

    eval_today = today or _utcnow().date()
    lifecycle = calculate_thermal_status(
        uploaded_at,
        eval_today,
        listening_events,
        feedback_events,
        history_days=14,
    )
    daily_pressures = [float(reading.pressure) for _, reading in lifecycle.history] if lifecycle.history else [float(lifecycle.pressure)]
    days_inactive = FROST_DAYS if lifecycle.level == -3 else 0

    eng = motor or I3ObjectXMotor()
    metric_in = ThermodynamicMetricInput(
        domain="track_thermo",
        object_key=f"track:{int(track_id)}",
        display_name=f"Track #{int(track_id)}",
        current_activity=float(lifecycle.pressure),
        previous_activity=float(lifecycle.previous_pressure),
        daily_series=daily_pressures,
        days_since_last_activity=days_inactive,
        window_days=7,
        frost_days=FROST_DAYS,
    )
    res = eng.evaluate(metric_in)
    # Align exact discrete level with canonical track thermal lifecycle,
    # keeping explanation and deterministic metrics_hash consistent with the returned state.
    final_level = int(lifecycle.level)
    final_state = THERMAL_STATE_NAMES[final_level]
    final_explanation = res.explanation
    final_hash = res.metrics_hash
    if final_level != int(res.thermal_level):
        final_explanation = (
            f"{final_state} (L{final_level:+d}, lifecycle-aligned from motor L{int(res.thermal_level):+d}); "
            f"{res.explanation}"
        )
        final_hash = hashlib.sha256(
            f"{res.metrics_hash}|lifecycle_level:{final_level}|state:{final_state}".encode("utf-8")
        ).hexdigest()

    return ObjectXEvaluationResult(
        domain=res.domain,
        object_key=res.object_key,
        display_name=res.display_name,
        thermal_level=final_level,
        thermal_state=final_state,
        energy_score=res.energy_score,
        momentum_score=res.momentum_score,
        momentum_index=res.momentum_index,
        stability_score=res.stability_score,
        is_available=True,
        is_provisional=False,
        hysteresis_applied=res.hysteresis_applied,
        deduplicated_event_count=res.deduplicated_event_count,
        window_days=7,
        rule_version=OBJECTXMOTOR_RULE_VERSION,
        explanation=final_explanation,
        metrics_hash=final_hash,
        badge=LEGACY_THERMAL_STATUS[final_level],
    )


def evaluate_user_thermo(
    user_id: int,
    *,
    current_window_activity: float,
    previous_window_activity: float,
    daily_activity_series: Sequence[float] = (),
    creator_activity_component: float = 0.0,
    days_since_last_activity: int = 0,
    is_available: bool = True,
    motor: Optional[I3ObjectXMotor] = None,
) -> ObjectXEvaluationResult:
    """Evaluate a User Thermo object (including creator activity as a component)."""
    eng = motor or I3ObjectXMotor()
    total_current = max(0.0, float(current_window_activity)) + 0.5 * max(0.0, float(creator_activity_component))
    metric_in = ThermodynamicMetricInput(
        domain="user_thermo",
        object_key=f"user:{int(user_id)}",
        display_name=f"User #{int(user_id)}",
        current_activity=total_current,
        previous_activity=max(0.0, float(previous_window_activity)),
        daily_series=daily_activity_series,
        days_since_last_activity=int(days_since_last_activity),
        is_available=is_available,
        window_days=13,
        frost_days=90,
        extra_metadata={"creator_activity_component": float(creator_activity_component)},
    )
    return eng.evaluate(metric_in)


def evaluate_field_thermo(
    field_key: str,
    *,
    display_name: str = "",
    current_activity: Optional[float] = None,
    previous_activity: Optional[float] = None,
    daily_series: Sequence[float] = (),
    days_since_last_activity: int = 0,
    is_available: bool = True,
    is_provisional: bool = False,
    motor: Optional[I3ObjectXMotor] = None,
) -> ObjectXEvaluationResult:
    """Evaluate any extensible ecosystem or Penta field using the shared I3ObjectXMotor."""
    eng = motor or I3ObjectXMotor()
    metric_in = ThermodynamicMetricInput(
        domain="field_thermo",
        object_key=f"field:{field_key}",
        display_name=display_name or field_key,
        current_activity=current_activity,
        previous_activity=previous_activity,
        daily_series=daily_series,
        days_since_last_activity=days_since_last_activity,
        is_available=is_available,
        is_provisional=is_provisional,
        window_days=13,
        frost_days=60,
    )
    return eng.evaluate(metric_in)


def aggregate_musicchain_thermo(
    *,
    track_evaluations: Sequence[ObjectXEvaluationResult],
    user_evaluations: Sequence[ObjectXEvaluationResult],
    field_evaluations: Sequence[ObjectXEvaluationResult],
    domain_weights: Tuple[float, float, float] = (0.35, 0.35, 0.30),
    motor: Optional[I3ObjectXMotor] = None,
) -> Dict[str, Any]:
    """Compute Global MusicChain Thermo strictly from the 3 core domains without double-counting.

    - Filters out unavailable evaluations and any accidentally passed global evaluations.
    - Deduplicates by `(domain, object_key)` within each core domain so an object passed
      twice is never double-counted.
    """
    def _summarize_domain(domain_name: str, evals: Sequence[ObjectXEvaluationResult]) -> Dict[str, Any]:
        seen_keys: Set[str] = set()
        valid: List[ObjectXEvaluationResult] = []
        for ev in evals:
            if ev.domain != domain_name or not ev.is_available:
                continue
            if ev.object_key in seen_keys:
                continue
            seen_keys.add(ev.object_key)
            if ev.energy_score is not None and ev.momentum_score is not None and ev.stability_score is not None:
                valid.append(ev)

        if not valid:
            return {
                "domain": domain_name,
                "is_available": False,
                "object_count": 0,
                "energy_score": None,
                "momentum_score": None,
                "stability_score": None,
                "thermal_level": None,
                "thermal_state": "Unavailable",
                "icon": "•",
            }

        avg_e = sum(float(v.energy_score) for v in valid) / len(valid)
        avg_m = sum(float(v.momentum_score) for v in valid) / len(valid)
        avg_s = sum(float(v.stability_score) for v in valid) / len(valid)
        all_frozen = all(v.thermal_level == -3 for v in valid)
        lvl = I3ObjectXMotor._classify_level(
            is_frozen=all_frozen,
            energy=avg_e,
            momentum=avg_m,
            stability=avg_s,
        )
        badge = LEGACY_THERMAL_STATUS[lvl]
        return {
            "domain": domain_name,
            "is_available": True,
            "object_count": len(valid),
            "energy_score": round(avg_e, 2),
            "momentum_score": round(avg_m, 2),
            "stability_score": round(avg_s, 2),
            "thermal_level": lvl,
            "thermal_state": THERMAL_STATE_NAMES[lvl],
            "icon": badge[0],
            "legacy_label": badge[1],
        }

    track_summary = _summarize_domain("track_thermo", track_evaluations)
    user_summary = _summarize_domain("user_thermo", user_evaluations)
    field_summary = _summarize_domain("field_thermo", field_evaluations)

    summaries = [
        (track_summary, float(domain_weights[0])),
        (user_summary, float(domain_weights[1])),
        (field_summary, float(domain_weights[2])),
    ]
    active_Domains = [(s, w) for s, w in summaries if s["is_available"]]
    if not active_Domains:
        return {
            "domain": GLOBAL_THERMO_DOMAIN,
            "is_available": False,
            "thermal_level": None,
            "thermal_state": "Unavailable",
            "icon": "•",
            "energy_score": None,
            "momentum_score": None,
            "stability_score": None,
            "core_domains": {
                "track_thermo": track_summary,
                "user_thermo": user_summary,
                "field_thermo": field_summary,
            },
            "double_counting_prevented": True,
        }

    total_w = sum(w for _, w in active_Domains) or 1.0
    global_e = sum(float(s["energy_score"]) * w for s, w in active_Domains) / total_w
    global_m = sum(float(s["momentum_score"]) * w for s, w in active_Domains) / total_w
    global_s = sum(float(s["stability_score"]) * w for s, w in active_Domains) / total_w
    all_frozen = all(s["thermal_level"] == -3 for s, _ in active_Domains)
    global_lvl = I3ObjectXMotor._classify_level(
        is_frozen=all_frozen,
        energy=global_e,
        momentum=global_m,
        stability=global_s,
    )
    global_badge = LEGACY_THERMAL_STATUS[global_lvl]

    return {
        "domain": GLOBAL_THERMO_DOMAIN,
        "is_available": True,
        "thermal_level": global_lvl,
        "thermal_state": THERMAL_STATE_NAMES[global_lvl],
        "icon": global_badge[0],
        "legacy_label": global_badge[1],
        "energy_score": round(global_e, 2),
        "momentum_score": round(global_m, 2),
        "stability_score": round(global_s, 2),
        "core_domains": {
            "track_thermo": track_summary,
            "user_thermo": user_summary,
            "field_thermo": field_summary,
        },
        "double_counting_prevented": True,
        "rule_version": OBJECTXMOTOR_RULE_VERSION,
    }


def build_i_plus_3_thermofield_summary(
    *,
    session=None,
    track_evaluations: Sequence[ObjectXEvaluationResult] = (),
    user_evaluations: Sequence[ObjectXEvaluationResult] = (),
    field_evaluations: Sequence[ObjectXEvaluationResult] = (),
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Assemble the complete 5-component i+3 Multi-ThermoDynamic Field & 3-horizon overview."""
    from musicchain.core.macro_thermo import (
        MACRO_CONTINUUM_DAYS,
        MACRO_MIN_STAGE_DAYS,
        MACRO_THERMO_STAGES,
        MAX_COMBINED_GOVERNANCE_SWAY_PCT,
        MAX_RELATIVE_AMPLIFICATION,
    )
    from musicchain.core.penta_nexus import resolve_thermo_gov_regulation
    from musicchain.core.temporal_thermo import (
        HARD_MAX_COMBINED_BOOST_PCT,
        TEMPORAL_BOOST_DURATION_MINUTES,
        build_global_temporal_thermofield_snapshot,
    )

    global_thermo = aggregate_musicchain_thermo(
        track_evaluations=track_evaluations,
        user_evaluations=user_evaluations,
        field_evaluations=field_evaluations,
    )
    temporal_field = build_global_temporal_thermofield_snapshot(session=session, now=now)
    thermo_gov = resolve_thermo_gov_regulation(session=session)

    return {
        "architecture": "MusicChain i+3 Multi-ThermoDynamic Field",
        "rule_version": OBJECTXMOTOR_RULE_VERSION,
        "components": {
            "user_thermo": {
                "responsibility": "Individual participation",
                "summary": global_thermo["core_domains"]["user_thermo"],
            },
            "track_thermo": {
                "responsibility": "Music and track activity",
                "summary": global_thermo["core_domains"]["track_thermo"],
            },
            "field_thermo": {
                "responsibility": "Global economic conditions",
                "summary": global_thermo["core_domains"]["field_thermo"],
            },
            "temporal_thermo": {
                "responsibility": "Claim and GEN consistency",
                "summary": temporal_field,
            },
            "thermo_gov": {
                "responsibility": "Regulation through the 5x5 matrix",
                "summary": thermo_gov,
            },
        },
        "time_horizons": {
            "micro_thermo": {
                "window": f"{TEMPORAL_BOOST_DURATION_MINUTES} minutes",
                "max_boost_pct": HARD_MAX_COMBINED_BOOST_PCT,
                "max_multiplier": round(1.0 + HARD_MAX_COMBINED_BOOST_PCT / 100.0, 4),
                "description": "Temporary Daily Claim and 3-Day GEN Boosts",
            },
            "meso_thermo": {
                "window": f"1–{MACRO_MIN_STAGE_DAYS} days",
                "description": "Dynamic Claims, GENs, participation, User Thermo and Track Thermo",
            },
            "macro_thermo": {
                "window": f"{MACRO_MIN_STAGE_DAYS}–{MACRO_CONTINUUM_DAYS} days (~3.1 years)",
                "stage_count": len(MACRO_THERMO_STAGES),
                "max_relative_amplification_pct": round(MAX_RELATIVE_AMPLIFICATION * 100.0, 2),
                "governance_sway_hard_cap_pct": MAX_COMBINED_GOVERNANCE_SWAY_PCT,
                "description": "Permanent Maturity, dynamic Vitality, On-Chain Upgrades & Stack Tiers",
            },
        },
        "mechanisms": {
            "thermo": "Dynamic resource distribution and perk efficiency",
            "boost": "Bounded temporary economic amplification",
        },
        "musicchain_thermo": global_thermo,
    }

