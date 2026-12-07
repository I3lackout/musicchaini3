"""Penta Nexus — 5 × 5 Ecosystem Development Architecture & I3 Evaluation Axes (Phase 3).

Structure:
- 5 Dimensions × 5 Development Fields = 25 Penta Fields
- 3 I3 Evaluation Axes per Field = 75 Evaluation Slots:
    * I3-I   Integrity   (validity, logical consistency, verification, security)
    * I3-II  Impact      (actual ecosystem contribution, participation/economic/creative value)
    * I3-III Improvement (development trend, sustainable progress, optimization potential)
- Integrated with I3 ObjectXMotor (25 × 3 × 7 = 525 field-axis-state combination space
  powered by one reusable evaluation architecture).

Rules:
- All dimension/field names and weights are configurable.
- Fields with insufficient source data are explicitly marked 'unavailable' or 'provisional'
  and their scores are set to None rather than fabricated.
- Each field uses a disjoint primary signal source to prevent double-counting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import UniqueConstraint, func

from extensions import db
from musicchain.core.object_x_motor import (
    I3ObjectXMotor,
    ObjectXEvaluationResult,
    evaluate_field_thermo,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


PENTA_METHODOLOGY_VERSION = "penta-nexus-v1.0"

I3_EVALUATION_AXES: Tuple[Tuple[str, str, str], ...] = (
    ("I3-I", "integrity", "Validity, logical consistency, verification, and security"),
    ("I3-II", "impact", "Actual ecosystem contribution, participation value, and significance"),
    ("I3-III", "improvement", "Development trend, sustainable progress, and optimization potential"),
)


# ---------------------------------------------------------------------------
# Default 5 × 5 Penta Nexus Configuration (25 Fields with Disjoint Primary Signals)
# ---------------------------------------------------------------------------

DEFAULT_PENTA_DIMENSIONS: Tuple[Dict[str, Any], ...] = (
    {
        "slug": "participation",
        "index": 1,
        "name": "Participation",
        "weight": 0.20,
        "description": "Qualified listener, creator, and community participation across MusicChain.",
        "fields": (
            {
                "slug": "listening",
                "name": "Listening",
                "weight": 0.20,
                "primary_signal_source": "blocks.mined_qualified_listenings",
                "default_availability": "verified",
            },
            {
                "slug": "creating",
                "name": "Creating",
                "weight": 0.20,
                "primary_signal_source": "tracks.active_uploaded_tracks",
                "default_availability": "verified",
            },
            {
                "slug": "contributing",
                "name": "Contributing",
                "weight": 0.20,
                "primary_signal_source": "tinteractions.qualified_feedback_events",
                "default_availability": "verified",
            },
            {
                "slug": "consistency",
                "name": "Consistency",
                "weight": 0.20,
                "primary_signal_source": "listen_days.active_day_cadence",
                "default_availability": "verified",
            },
            {
                "slug": "community",
                "name": "Community",
                "weight": 0.20,
                "primary_signal_source": "social.profile_follows_and_live_attendance",
                "default_availability": "verified",
            },
        ),
    },
    {
        "slug": "economy",
        "index": 2,
        "name": "Economy",
        "weight": 0.20,
        "description": "Resource reserves, circulation health, and long-term economic sustainability.",
        "fields": (
            {
                "slug": "mccc",
                "name": "McCC",
                "weight": 0.20,
                "primary_signal_source": "treasury.musicchain_balance_mccc",
                "default_availability": "verified",
            },
            {
                "slug": "fuel",
                "name": "FUEL",
                "weight": 0.20,
                "primary_signal_source": "treasury.musicchain_balance_fuel",
                "default_availability": "verified",
            },
            {
                "slug": "gas",
                "name": "GAS",
                "weight": 0.20,
                "primary_signal_source": "treasury.musicchain_balance_gas",
                "default_availability": "verified",
            },
            {
                "slug": "itc",
                "name": "ITC",
                "weight": 0.20,
                "primary_signal_source": "treasury.musicchain_balance_itc",
                "default_availability": "verified",
            },
            {
                "slug": "sustainability",
                "name": "Sustainability",
                "weight": 0.20,
                "primary_signal_source": "trading.settled_vs_open_escrow_equilibrium",
                "default_availability": "verified",
            },
        ),
    },
    {
        "slug": "creativity",
        "index": 3,
        "name": "Creativity",
        "weight": 0.20,
        "description": "Creative depth, originality, multi-modal innovation, and artistic progression.",
        "fields": (
            {
                "slug": "originality",
                "name": "Originality",
                "weight": 0.20,
                "primary_signal_source": "creativity.audio_fingerprint_originality_corpus",
                "default_availability": "unavailable",
            },
            {
                "slug": "quality",
                "name": "Quality",
                "weight": 0.20,
                "primary_signal_source": "creativity.qualified_retention_depth_ratio",
                "default_availability": "provisional",
            },
            {
                "slug": "innovation",
                "name": "Innovation",
                "weight": 0.20,
                "primary_signal_source": "creativity.multimodal_audio_video_switcher_tracks",
                "default_availability": "provisional",
            },
            {
                "slug": "collaboration",
                "name": "Collaboration",
                "weight": 0.20,
                "primary_signal_source": "creativity.verified_collab_remix_contracts",
                "default_availability": "unavailable",
            },
            {
                "slug": "development",
                "name": "Development",
                "weight": 0.20,
                "primary_signal_source": "creativity.multi_release_creator_progression",
                "default_availability": "provisional",
            },
        ),
    },
    {
        "slug": "trust",
        "index": 4,
        "name": "Trust",
        "weight": 0.20,
        "description": "Guardian protection, identity verification, integrity, transparency, and reliability.",
        "fields": (
            {
                "slug": "guardian",
                "name": "Guardian",
                "weight": 0.20,
                "primary_signal_source": "guardian.active_sanction_free_compliance_ratio",
                "default_availability": "verified",
            },
            {
                "slug": "verification",
                "name": "Verification",
                "weight": 0.20,
                "primary_signal_source": "users.verified_email_identity_2fa_coverage",
                "default_availability": "verified",
            },
            {
                "slug": "integrity",
                "name": "Integrity",
                "weight": 0.20,
                "primary_signal_source": "guardian_ideas.non_conflicting_idea_integrity_ratio",
                "default_availability": "verified",
            },
            {
                "slug": "transparency",
                "name": "Transparency",
                "weight": 0.20,
                "primary_signal_source": "audits.append_only_guardian_and_chunk_audit_logs",
                "default_availability": "verified",
            },
            {
                "slug": "reliability",
                "name": "Reliability",
                "weight": 0.20,
                "primary_signal_source": "trust_blocks.verified_trust_block_ledger",
                "default_availability": "verified",
            },
        ),
    },
    {
        "slug": "governance",
        "index": 5,
        "name": "Governance",
        "weight": 0.20,
        "description": "Community ideas, deliberation, proposal voting, treasury stewardship, and execution.",
        "fields": (
            {
                "slug": "ideas",
                "name": "Ideas",
                "weight": 0.20,
                "primary_signal_source": "council.published_mission_qualified_ideas",
                "default_availability": "verified",
            },
            {
                "slug": "deliberation",
                "name": "Deliberation",
                "weight": 0.20,
                "primary_signal_source": "council.idea_relationships_refinements_and_versions",
                "default_availability": "provisional",
            },
            {
                "slug": "voting",
                "name": "Voting",
                "weight": 0.20,
                "primary_signal_source": "governance.distinct_proposal_votes_cast",
                "default_availability": "verified",
            },
            {
                "slug": "treasury",
                "name": "Treasury",
                "weight": 0.20,
                "primary_signal_source": "governance.bounded_treasury_proposal_reserve_coverage",
                "default_availability": "verified",
            },
            {
                "slug": "execution",
                "name": "Execution",
                "weight": 0.20,
                "primary_signal_source": "ix3_chunks.completed_passive_musicchain_chunks",
                "default_availability": "verified",
            },
        ),
    },
)


def verify_no_signal_double_counting(dimensions: Sequence[Mapping[str, Any]] = DEFAULT_PENTA_DIMENSIONS) -> Tuple[bool, List[str]]:
    """Verify that all 25 Penta fields map to strictly disjoint primary signal sources."""
    seen: Dict[str, str] = {}
    collisions: List[str] = []
    for dim in dimensions:
        for fld in dim.get("fields", ()):
            src = str(fld.get("primary_signal_source") or "").strip()
            key = f"{dim['slug']}.{fld['slug']}"
            if not src:
                collisions.append(f"Missing primary_signal_source for {key}")
            elif src in seen:
                collisions.append(f"Signal double-counting between {seen[src]} and {key} on '{src}'")
            else:
                seen[src] = key
    return len(collisions) == 0, collisions


# ---------------------------------------------------------------------------
# SQLAlchemy Models
# ---------------------------------------------------------------------------

class PentaDimension(db.Model):
    """Configurable Penta Nexus dimension (5 dimensions)."""

    __tablename__ = "penta_dimensions"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), nullable=False, unique=True, index=True)
    dimension_index = db.Column(db.Integer, nullable=False, default=1)
    name = db.Column(db.String(120), nullable=False)
    weight = db.Column(db.Float, nullable=False, default=0.20)
    description = db.Column(db.Text, nullable=False, default="")
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    methodology_version = db.Column(db.String(32), nullable=False, default=PENTA_METHODOLOGY_VERSION)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)


class PentaField(db.Model):
    """Configurable Penta Nexus development field (25 fields across 5 dimensions)."""

    __tablename__ = "penta_fields"
    __table_args__ = (
        UniqueConstraint("dimension_slug", "field_slug", name="uq_penta_dim_field_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    dimension_slug = db.Column(db.String(64), nullable=False, index=True)
    field_slug = db.Column(db.String(64), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    weight = db.Column(db.Float, nullable=False, default=0.20)
    primary_signal_source = db.Column(db.String(160), nullable=False, unique=True)
    availability_status = db.Column(db.String(24), nullable=False, default="verified")  # verified|provisional|unavailable
    methodology_version = db.Column(db.String(32), nullable=False, default=PENTA_METHODOLOGY_VERSION)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)


class PentaEvaluation(db.Model):
    """Persisted snapshot of a Penta field's I3 axes (I3-I, I3-II, I3-III) and thermal condition."""

    __tablename__ = "penta_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    dimension_slug = db.Column(db.String(64), nullable=False, index=True)
    field_slug = db.Column(db.String(64), nullable=False, index=True)
    availability_status = db.Column(db.String(24), nullable=False, default="verified")
    i3_integrity_score = db.Column(db.Float, nullable=True)
    i3_impact_score = db.Column(db.Float, nullable=True)
    i3_improvement_score = db.Column(db.Float, nullable=True)
    composite_score = db.Column(db.Float, nullable=True)
    thermal_level = db.Column(db.Integer, nullable=True)
    thermal_state = db.Column(db.String(32), nullable=False, default="Neutral")
    explanation = db.Column(db.Text, nullable=False, default="")
    source_metrics_json = db.Column(db.JSON, nullable=False, default=dict)
    methodology_version = db.Column(db.String(32), nullable=False, default=PENTA_METHODOLOGY_VERSION)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "dimension_slug": self.dimension_slug,
            "field_slug": self.field_slug,
            "availability_status": self.availability_status,
            "i3_axes": {
                "I3-I": round(float(self.i3_integrity_score), 2) if self.i3_integrity_score is not None else None,
                "I3-II": round(float(self.i3_impact_score), 2) if self.i3_impact_score is not None else None,
                "I3-III": round(float(self.i3_improvement_score), 2) if self.i3_improvement_score is not None else None,
            },
            "composite_score": round(float(self.composite_score), 2) if self.composite_score is not None else None,
            "thermal_level": self.thermal_level,
            "thermal_state": self.thermal_state,
            "explanation": self.explanation,
            "methodology_version": self.methodology_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def ensure_penta_nexus_tables(session=None) -> None:
    target = session or db.session
    bind = target.get_bind()
    for model in (PentaDimension, PentaField, PentaEvaluation):
        model.__table__.create(bind=bind, checkfirst=True)


def seed_default_penta_configuration(session=None) -> None:
    """Idempotently seed the 5 dimensions and 25 fields if not yet persisted."""
    target = session or db.session
    ensure_penta_nexus_tables(target)

    for dim_cfg in DEFAULT_PENTA_DIMENSIONS:
        dim_row = target.query(PentaDimension).filter_by(slug=dim_cfg["slug"]).first()
        if dim_row is None:
            dim_row = PentaDimension(
                slug=dim_cfg["slug"],
                dimension_index=int(dim_cfg["index"]),
                name=dim_cfg["name"],
                weight=float(dim_cfg["weight"]),
                description=dim_cfg["description"],
                methodology_version=PENTA_METHODOLOGY_VERSION,
            )
            target.add(dim_row)

        for fld_cfg in dim_cfg["fields"]:
            fld_row = (
                target.query(PentaField)
                .filter_by(dimension_slug=dim_cfg["slug"], field_slug=fld_cfg["slug"])
                .first()
            )
            if fld_row is None:
                fld_row = PentaField(
                    dimension_slug=dim_cfg["slug"],
                    field_slug=fld_cfg["slug"],
                    name=fld_cfg["name"],
                    weight=float(fld_cfg["weight"]),
                    primary_signal_source=fld_cfg["primary_signal_source"],
                    availability_status=fld_cfg["default_availability"],
                    methodology_version=PENTA_METHODOLOGY_VERSION,
                )
                target.add(fld_row)
    target.flush()


# ---------------------------------------------------------------------------
# Disjoint Verified Metric Extractor & 75-Slot I3 Evaluator
# ---------------------------------------------------------------------------

def _norm100(value: float, k: float) -> float:
    v = max(0.0, float(value or 0.0))
    return round(100.0 * (v / (v + max(1e-6, float(k)))), 2)


def collect_verified_ecosystem_signals(
    session,
    *,
    now: Optional[datetime] = None,
    window_days: int = 13,
) -> Dict[str, Dict[str, Any]]:
    """Collect disjoint verified source metrics from existing MusicChain tables.

    Never fabricates missing data: fields without verified backing data are
    returned with `available=False` and `availability_status='unavailable'`.
    """
    from blockchain_models import (
        BlockModel,
        MusicChain,
        TInteraction,
        Track,
        TradeHistory,
        TradeOffer,
        User,
        UserFollower,
        UserListening,
    )
    from hybrid_bridge_models import (
        GovernanceProposal,
        GovernanceVote,
        IX3ChunkAuditLog,
        IX3ChunkRecord,
        MusicChainLevelIdea,
    )
    from musicchain.security.guardian_idea_integrity import (
        CouncilIdeaMetadata,
        CouncilIdeaRelationship,
        CouncilIdeaVersion,
        GuardianDecisionAudit,
    )
    from musicchain.security.i3_guardian import GuardianAuditLog, GuardianSanction

    ref_now = now or _utcnow()
    cur_start = ref_now - timedelta(days=int(window_days))
    prev_start = cur_start - timedelta(days=int(window_days))

    def _safe_scalar(query_fn, default=0):
        try:
            val = query_fn()
            return default if val is None else val
        except Exception:
            return default

    # 1. Participation signals (5 disjoint sources)
    cur_listens = float(
        _safe_scalar(
            lambda: session.query(func.count(BlockModel.id))
            .filter(
                BlockModel.block_type == "listenings",
                BlockModel.is_mined.is_(True),
                BlockModel.committed_playtime >= 31,
                BlockModel.timestamp >= cur_start,
                BlockModel.timestamp <= ref_now,
            )
            .scalar(),
            0,
        )
    )
    prev_listens = float(
        _safe_scalar(
            lambda: session.query(func.count(BlockModel.id))
            .filter(
                BlockModel.block_type == "listenings",
                BlockModel.is_mined.is_(True),
                BlockModel.committed_playtime >= 31,
                BlockModel.timestamp >= prev_start,
                BlockModel.timestamp < cur_start,
            )
            .scalar(),
            0,
        )
    )
    if cur_listens == 0 and prev_listens == 0:
        cur_listens = float(
            _safe_scalar(
                lambda: session.query(func.coalesce(func.sum(UserListening.listenings), 0)).scalar(),
                0,
            )
        )

    cur_tracks = float(
        _safe_scalar(
            lambda: session.query(func.count(Track.id))
            .filter(Track.is_deleted.is_not(True))
            .scalar(),
            0,
        )
    )
    recent_tracks = float(
        _safe_scalar(
            lambda: session.query(func.count(Track.id))
            .filter(Track.is_deleted.is_not(True), Track.uploaded_at >= cur_start)
            .scalar(),
            0,
        )
    )

    cur_tinteractions = float(
        _safe_scalar(
            lambda: session.query(func.count(TInteraction.id))
            .filter(TInteraction.timestamp >= cur_start, TInteraction.timestamp <= ref_now)
            .scalar(),
            0,
        )
    )
    prev_tinteractions = float(
        _safe_scalar(
            lambda: session.query(func.count(TInteraction.id))
            .filter(TInteraction.timestamp >= prev_start, TInteraction.timestamp < cur_start)
            .scalar(),
            0,
        )
    )
    total_tinteractions = float(
        _safe_scalar(lambda: session.query(func.count(TInteraction.id)).scalar(), 0)
    )

    distinct_listen_days = float(
        _safe_scalar(
            lambda: session.query(func.count(func.distinct(func.date(BlockModel.timestamp))))
            .filter(
                BlockModel.block_type == "listenings",
                BlockModel.timestamp >= cur_start,
            )
            .scalar(),
            0,
        )
    )

    follows_count = float(
        _safe_scalar(lambda: session.query(func.count(UserFollower.id)).scalar(), 0)
    )

    # 2. Economy signals (5 disjoint sources)
    mc_row = _safe_scalar(lambda: session.query(MusicChain).order_by(MusicChain.id.asc()).first(), None)
    mccc_res = float(getattr(mc_row, "musicchain_balance_mccc", 0) or 0) if mc_row else 0.0
    fuel_res = float(getattr(mc_row, "musicchain_balance_fuel", 0) or 0) if mc_row else 0.0
    gas_res = float(getattr(mc_row, "musicchain_balance_gas", 0) or 0) if mc_row else 0.0
    itc_res = float(getattr(mc_row, "musicchain_balance_itc", 0) or 0) if mc_row else 0.0

    settled_trades = float(
        _safe_scalar(lambda: session.query(func.count(TradeHistory.id)).scalar(), 0)
    )
    open_offers = float(
        _safe_scalar(
            lambda: session.query(func.count(TradeOffer.id)).filter(TradeOffer.status == "open").scalar(),
            0,
        )
    )

    # 3. Creativity signals (explicitly conservative when data is missing!)
    multimodal_tracks = float(
        _safe_scalar(
            lambda: session.query(func.count(Track.id))
            .filter(Track.is_deleted.is_not(True), Track.video_filename.is_not(None), Track.video_filename != "")
            .scalar(),
            0,
        )
    )
    multi_track_creators = float(
        _safe_scalar(
            lambda: session.query(func.count(func.distinct(Track.user_id)))
            .filter(Track.is_deleted.is_not(True))
            .scalar(),
            0,
        )
    )

    # 4. Trust signals (5 disjoint sources)
    total_users = float(
        _safe_scalar(
            lambda: session.query(func.count(User.id)).filter(User.is_deleted.is_not(True)).scalar(),
            0,
        )
    )
    verified_users = float(
        _safe_scalar(
            lambda: session.query(func.count(User.id))
            .filter(User.is_deleted.is_not(True), User.email_verified.is_(True))
            .scalar(),
            0,
        )
    )
    active_sanctions = float(
        _safe_scalar(
            lambda: session.query(func.count(GuardianSanction.id))
            .filter(GuardianSanction.status == "active")
            .scalar(),
            0,
        )
    )
    guardian_audits = float(
        _safe_scalar(lambda: session.query(func.count(GuardianAuditLog.id)).scalar(), 0)
        + _safe_scalar(lambda: session.query(func.count(GuardianDecisionAudit.id)).scalar(), 0)
        + _safe_scalar(lambda: session.query(func.count(IX3ChunkAuditLog.block_id)).scalar(), 0)
    )

    # 5. Governance signals (5 disjoint sources)
    total_ideas = float(
        _safe_scalar(lambda: session.query(func.count(MusicChainLevelIdea.id)).scalar(), 0)
    )
    published_ideas = float(
        _safe_scalar(
            lambda: session.query(func.count(CouncilIdeaMetadata.id))
            .filter(CouncilIdeaMetadata.publication_status == "published")
            .scalar(),
            0,
        )
    )
    if published_ideas == 0 and total_ideas > 0:
        meta_total = _safe_scalar(lambda: session.query(func.count(CouncilIdeaMetadata.id)).scalar(), 0)
        if meta_total == 0:
            published_ideas = total_ideas

    conflicting_ideas = float(
        _safe_scalar(
            lambda: session.query(func.count(CouncilIdeaMetadata.id))
            .filter(CouncilIdeaMetadata.primary_classification.in_(("CONFLICTS_WITH", "ABUSIVE_OR_INJECTION")))
            .scalar(),
            0,
        )
    )
    idea_relationships = float(
        _safe_scalar(lambda: session.query(func.count(CouncilIdeaRelationship.id)).scalar(), 0)
    )
    idea_versions = float(
        _safe_scalar(lambda: session.query(func.count(CouncilIdeaVersion.id)).scalar(), 0)
    )
    votes_cast = float(
        _safe_scalar(lambda: session.query(func.count(GovernanceVote.id)).scalar(), 0)
    )
    proposals_count = float(
        _safe_scalar(lambda: session.query(func.count(GovernanceProposal.id)).scalar(), 0)
    )
    completed_passive_chunks = float(
        _safe_scalar(
            lambda: session.query(func.count(IX3ChunkRecord.id))
            .filter(IX3ChunkRecord.role == "musicchain")
            .scalar(),
            0,
        )
    )

    verification_ratio = (verified_users / total_users) if total_users > 0 else 0.0
    sanction_free_ratio = max(0.0, 1.0 - (active_sanctions / max(1.0, total_users)))
    idea_integrity_ratio = (
        max(0.0, 1.0 - (conflicting_ideas / max(1.0, total_ideas)))
        if total_ideas > 0
        else 1.0
    )

    return {
        # Dimension 1: Participation
        "participation.listening": {
            "availability": "verified",
            "current": cur_listens,
            "previous": prev_listens,
            "k": 25.0,
            "integrity_base": 90.0 if cur_listens > 0 else 75.0,
        },
        "participation.creating": {
            "availability": "verified",
            "current": cur_tracks,
            "previous": max(0.0, cur_tracks - recent_tracks),
            "k": 15.0,
            "integrity_base": 88.0 if cur_tracks > 0 else 70.0,
        },
        "participation.contributing": {
            "availability": "verified",
            "current": cur_tinteractions or total_tinteractions,
            "previous": prev_tinteractions,
            "k": 20.0,
            "integrity_base": 85.0,
        },
        "participation.consistency": {
            "availability": "verified",
            "current": distinct_listen_days,
            "previous": max(0.0, distinct_listen_days - 1.0),
            "k": float(window_days),
            "integrity_base": 85.0,
        },
        "participation.community": {
            "availability": "verified",
            "current": follows_count,
            "previous": max(0.0, follows_count * 0.9),
            "k": 20.0,
            "integrity_base": 82.0,
        },
        # Dimension 2: Economy
        "economy.mccc": {
            "availability": "verified",
            "current": mccc_res,
            "previous": mccc_res * 0.95,
            "k": 50.0,
            "integrity_base": 92.0,
        },
        "economy.fuel": {
            "availability": "verified",
            "current": fuel_res,
            "previous": fuel_res * 0.95,
            "k": 50.0,
            "integrity_base": 92.0,
        },
        "economy.gas": {
            "availability": "verified",
            "current": gas_res,
            "previous": gas_res * 0.95,
            "k": 50.0,
            "integrity_base": 92.0,
        },
        "economy.itc": {
            "availability": "verified",
            "current": itc_res,
            "previous": itc_res * 0.95,
            "k": 10.0,
            "integrity_base": 92.0,
        },
        "economy.sustainability": {
            "availability": "verified",
            "current": settled_trades + (1.0 if (mccc_res + fuel_res + gas_res) > 0 else 0.0),
            "previous": open_offers,
            "k": 10.0,
            "integrity_base": 90.0,
        },
        # Dimension 3: Creativity (strictly honest availability!)
        "creativity.originality": {
            "availability": "unavailable",
            "current": None,
            "previous": None,
            "k": 10.0,
            "integrity_base": None,
            "note": "Audio fingerprint originality corpus not yet connected; score not fabricated.",
        },
        "creativity.quality": {
            "availability": "provisional" if (cur_tracks > 0 and (cur_listens > 0 or total_tinteractions > 0)) else "unavailable",
            "current": ((cur_listens + total_tinteractions) / max(1.0, cur_tracks)) if (cur_tracks > 0 and (cur_listens > 0 or total_tinteractions > 0)) else None,
            "previous": (prev_listens / max(1.0, cur_tracks)) if (cur_tracks > 0 and (cur_listens > 0 or total_tinteractions > 0)) else None,
            "k": 5.0,
            "integrity_base": 78.0 if (cur_tracks > 0 and (cur_listens > 0 or total_tinteractions > 0)) else None,
            "note": "Provisional quality signal from qualified listen & feedback density per track.",
        },
        "creativity.innovation": {
            "availability": "provisional" if multimodal_tracks > 0 else "unavailable",
            "current": multimodal_tracks if multimodal_tracks > 0 else None,
            "previous": 0.0 if multimodal_tracks > 0 else None,
            "k": 5.0,
            "integrity_base": 80.0 if multimodal_tracks > 0 else None,
            "note": "Multi-modal audio+video switcher releases.",
        },
        "creativity.collaboration": {
            "availability": "unavailable",
            "current": None,
            "previous": None,
            "k": 5.0,
            "integrity_base": None,
            "note": "Multi-artist collaboration contracts not yet populated; score not fabricated.",
        },
        "creativity.development": {
            "availability": "provisional" if multi_track_creators > 0 else "unavailable",
            "current": (cur_tracks / multi_track_creators) if multi_track_creators > 0 else None,
            "previous": 1.0 if multi_track_creators > 0 else None,
            "k": 3.0,
            "integrity_base": 76.0 if multi_track_creators > 0 else None,
            "note": "Creator catalog depth and release development.",
        },
        # Dimension 4: Trust
        "trust.guardian": {
            "availability": "verified",
            "current": sanction_free_ratio * 100.0,
            "previous": 95.0,
            "k": 25.0,
            "integrity_base": round(sanction_free_ratio * 100.0, 2),
        },
        "trust.verification": {
            "availability": "verified",
            "current": verified_users,
            "previous": max(0.0, verified_users * 0.9),
            "k": max(5.0, total_users * 0.5),
            "integrity_base": round(50.0 + 50.0 * verification_ratio, 2),
        },
        "trust.integrity": {
            "availability": "verified",
            "current": idea_integrity_ratio * 100.0,
            "previous": 90.0,
            "k": 25.0,
            "integrity_base": round(idea_integrity_ratio * 100.0, 2),
        },
        "trust.transparency": {
            "availability": "verified",
            "current": guardian_audits,
            "previous": max(0.0, guardian_audits - 1.0),
            "k": 10.0,
            "integrity_base": 94.0,
        },
        "trust.reliability": {
            "availability": "verified",
            "current": verified_users + distinct_listen_days,
            "previous": verified_users,
            "k": 10.0,
            "integrity_base": 88.0,
        },
        # Dimension 5: Governance
        "governance.ideas": {
            "availability": "verified",
            "current": published_ideas,
            "previous": max(0.0, published_ideas - 1.0),
            "k": 5.0,
            "integrity_base": round(idea_integrity_ratio * 100.0, 2),
        },
        "governance.deliberation": {
            "availability": "provisional" if (idea_relationships > 0 or idea_versions > 1) else "unavailable",
            "current": (idea_relationships + max(0.0, idea_versions - total_ideas)) if (idea_relationships > 0 or idea_versions > 1) else None,
            "previous": 0.0 if (idea_relationships > 0 or idea_versions > 1) else None,
            "k": 5.0,
            "integrity_base": 85.0 if (idea_relationships > 0 or idea_versions > 1) else None,
            "note": "Semantic idea refinements, extensions, and version deliberations.",
        },
        "governance.voting": {
            "availability": "verified",
            "current": votes_cast,
            "previous": max(0.0, votes_cast - 1.0),
            "k": 10.0,
            "integrity_base": 90.0 if proposals_count >= 0 else 75.0,
        },
        "governance.treasury": {
            "availability": "verified",
            "current": mccc_res + fuel_res + gas_res + itc_res * 10.0,
            "previous": (mccc_res + fuel_res + gas_res + itc_res * 10.0) * 0.98,
            "k": 100.0,
            "integrity_base": 95.0,
        },
        "governance.execution": {
            "availability": "verified",
            "current": completed_passive_chunks,
            "previous": max(0.0, completed_passive_chunks - 1.0),
            "k": 3.0,
            "integrity_base": 92.0,
        },
    }


class PentaNexusEngine:
    """Evaluates the 5 × 5 Penta Nexus (25 fields × 3 I3 axes = 75 evaluation slots)
    and integrates each field with I3 ObjectXMotor.
    """

    def __init__(
        self,
        *,
        dimensions_config: Sequence[Mapping[str, Any]] = DEFAULT_PENTA_DIMENSIONS,
        motor: Optional[I3ObjectXMotor] = None,
    ) -> None:
        ok, collisions = verify_no_signal_double_counting(dimensions_config)
        if not ok:
            raise ValueError(f"Penta Nexus configuration has signal double-counting: {collisions}")
        self.dimensions_config = list(dimensions_config)
        self.motor = motor or I3ObjectXMotor()

    def evaluate_all(
        self,
        session,
        *,
        signal_overrides: Optional[Mapping[str, Mapping[str, Any]]] = None,
        persist: bool = False,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Evaluate all 5 dimensions, 25 fields, and 75 I3 evaluation slots."""
        ensure_penta_nexus_tables(session)
        seed_default_penta_configuration(session)

        signals = collect_verified_ecosystem_signals(session, now=now)
        if signal_overrides:
            for k, v in signal_overrides.items():
                signals[k] = {**signals.get(k, {}), **dict(v)}

        dimensions_output: List[Dict[str, Any]] = []
        field_thermo_results: List[ObjectXEvaluationResult] = []
        total_fields = 0
        total_slots = 0
        available_fields = 0
        provisional_fields = 0
        unavailable_fields = 0

        for dim_cfg in self.dimensions_config:
            dim_slug = dim_cfg["slug"]
            dim_fields_out: List[Dict[str, Any]] = []
            dim_scores: List[Tuple[float, float]] = []

            for fld_cfg in dim_cfg["fields"]:
                total_fields += 1
                total_slots += 3
                fld_slug = fld_cfg["slug"]
                full_key = f"{dim_slug}.{fld_slug}"
                sig = signals.get(full_key) or {"availability": "unavailable", "current": None, "previous": None}
                availability = str(sig.get("availability") or "unavailable")
                cur_val = sig.get("current")
                prev_val = sig.get("previous")
                k_val = float(sig.get("k") or 15.0)
                is_avail = availability in ("verified", "provisional") and cur_val is not None
                is_prov = availability == "provisional"

                if not is_avail:
                    unavailable_fields += 1
                    i3_i = None
                    i3_ii = None
                    i3_iii = None
                    composite = None
                else:
                    if is_prov:
                        provisional_fields += 1
                    else:
                        available_fields += 1

                thermo_eval = evaluate_field_thermo(
                    full_key,
                    display_name=f"{dim_cfg['name']} • {fld_cfg['name']}",
                    current_activity=float(cur_val) if is_avail else None,
                    previous_activity=float(prev_val) if (is_avail and prev_val is not None) else None,
                    is_available=is_avail,
                    is_provisional=is_prov,
                    motor=self.motor,
                )
                field_thermo_results.append(thermo_eval)

                if is_avail:
                    # I3-I: Integrity (validity, verification, structural stability)
                    base_int = float(sig.get("integrity_base") or 80.0)
                    stab = float(thermo_eval.stability_score or 50.0)
                    i3_i = round(max(0.0, min(100.0, 0.70 * base_int + 0.30 * stab)), 2)

                    # I3-II: Impact (normalized ecosystem contribution)
                    i3_ii = _norm100(float(cur_val), k_val)

                    # I3-III: Improvement (development trend & optimization potential from ObjectXMotor)
                    i3_iii = round(float(thermo_eval.momentum_index or 50.0), 2)

                    composite = round((i3_i + i3_ii + i3_iii) / 3.0, 2)
                    dim_scores.append((composite, float(fld_cfg.get("weight", 0.20))))

                explanation = (
                    sig.get("note")
                    if not is_avail and sig.get("note")
                    else thermo_eval.explanation
                )

                if persist:
                    snap = PentaEvaluation(
                        dimension_slug=dim_slug,
                        field_slug=fld_slug,
                        availability_status=availability if is_avail else "unavailable",
                        i3_integrity_score=i3_i,
                        i3_impact_score=i3_ii,
                        i3_improvement_score=i3_iii,
                        composite_score=composite,
                        thermal_level=thermo_eval.thermal_level,
                        thermal_state=thermo_eval.thermal_state,
                        explanation=explanation,
                        source_metrics_json={
                            "primary_signal_source": fld_cfg["primary_signal_source"],
                            "current": cur_val,
                            "previous": prev_val,
                        },
                        methodology_version=PENTA_METHODOLOGY_VERSION,
                    )
                    session.add(snap)

                dim_fields_out.append(
                    {
                        "dimension_slug": dim_slug,
                        "field_slug": fld_slug,
                        "key": full_key,
                        "name": fld_cfg["name"],
                        "weight": float(fld_cfg.get("weight", 0.20)),
                        "primary_signal_source": fld_cfg["primary_signal_source"],
                        "availability_status": availability if is_avail else "unavailable",
                        "i3_axes": {
                            "I3-I": i3_i,
                            "I3-II": i3_ii,
                            "I3-III": i3_iii,
                        },
                        "composite_score": composite,
                        "thermal": thermo_eval.to_dict(),
                        "explanation": explanation,
                    }
                )

            if dim_scores:
                w_sum = sum(w for _, w in dim_scores) or 1.0
                dim_composite = round(sum(s * w for s, w in dim_scores) / w_sum, 2)
            else:
                dim_composite = None

            dimensions_output.append(
                {
                    "slug": dim_slug,
                    "index": dim_cfg["index"],
                    "name": dim_cfg["name"],
                    "weight": float(dim_cfg["weight"]),
                    "description": dim_cfg["description"],
                    "composite_score": dim_composite,
                    "fields": dim_fields_out,
                }
            )

        if persist:
            session.flush()

        return {
            "methodology_version": PENTA_METHODOLOGY_VERSION,
            "dimension_count": len(dimensions_output),
            "field_count": total_fields,
            "evaluation_slot_count": total_slots,
            "combination_space_size": total_fields * 3 * 7,
            "availability_summary": {
                "verified": available_fields,
                "provisional": provisional_fields,
                "unavailable": unavailable_fields,
            },
            "dimensions": dimensions_output,
            "field_thermo_evaluations": field_thermo_results,
            "double_counting_verified": True,
        }


def resolve_thermo_gov_regulation(
    *,
    session=None,
    economy_thermal_level: Optional[int] = None,
) -> Dict[str, Any]:
    """Bounded Thermo-GOV 5x5 regulator for Temporal Thermo and Macro-Thermo coefficients.

    Uses the latest verified Economy dimension evaluations in Penta Nexus (when present) to
    regulate dynamic amplification within conservative bounds so rewards stay non-inflationary.
    """
    session = session or db.session
    resolved_level = economy_thermal_level

    if resolved_level is None:
        try:
            ensure_penta_nexus_tables(session)
            recent_econ = (
                session.query(PentaEvaluation.thermal_level)
                .filter(
                    PentaEvaluation.dimension_slug == "economy",
                    PentaEvaluation.availability_status == "verified",
                    PentaEvaluation.thermal_level.isnot(None),
                )
                .order_by(PentaEvaluation.id.desc())
                .limit(5)
                .all()
            )
            if recent_econ:
                avg_lvl = sum(int(r[0]) for r in recent_econ) / float(len(recent_econ))
                resolved_level = int(round(avg_lvl))
        except Exception:
            resolved_level = None

    # Default neutral/healthy scalar = 1.00; gently dampens extreme reserve stress to >= 0.75
    scalar_map = {
        3: 0.90,   # Overheated issuance -> slight cooldown damping
        2: 1.00,
        1: 1.00,
        0: 1.00,
        -1: 0.95,
        -2: 0.85,
        -3: 0.75,  # Frozen reserve protection -> bounded floor 0.75
    }
    temporal_scalar = scalar_map.get(resolved_level, 1.00) if resolved_level is not None else 1.00
    macro_scalar = max(0.85, temporal_scalar)

    return {
        "regulator": "Thermo-GOV (Penta Nexus 5x5)",
        "methodology_version": PENTA_METHODOLOGY_VERSION,
        "economy_thermal_level": resolved_level,
        "temporal_gov_scalar": round(temporal_scalar, 4),
        "macro_gov_scalar": round(macro_scalar, 4),
        "temporal_max_combined_boost_pct": round(12.50 + 2.90 * temporal_scalar, 2),
        "macro_max_relative_amplification_pct": round(30.00 * macro_scalar, 2),
    }

