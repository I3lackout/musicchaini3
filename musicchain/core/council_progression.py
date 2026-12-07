"""MusicChain Council — Three-Layer Progression, Thermodynamic Integration & Treasury Security (Phase 4).

Three Logically Separate Progression Layers:
A. MusicChain Nexus (L0..L4+)
   - Overall chain progression based on passive chunks & ITC block mechanics.
   - Preserves L0 Genesis, L1 Passive Sparks (3 chunks), L2 Collab Constellations (10),
     L3 High Society Nexus (22), L4 MusicChainG+ (42).
   - Never resets existing mission progress.

B. Community Maturity (M0..M5)
   - Based on verified membership distribution (Iron..Pearl).
   - Counts each eligible member once; enforces email verification, active status,
     Guardian standing, configurable 30-day activity window, configurable 13-day
     qualification period, and minimum absolute population floors to prevent
     sybil/bot or small-denominator manipulation.
   - Never automatically grants financial authority.

C. Council Governance Level (C0..C5)
   - Multi-condition eligibility (Nexus level + Community Maturity + participation + Guardian integrity).
   - Non-plutocratic: governance rights are never purely proportional to wealth/token holdings.
   - Separates historical achievement (`highest_achieved_level`) from active authority
     (`active_authority_level`) and condition (`Active`, `Cooling`, `Suspended`).
   - Sensitive governance stages (C4 Treasury Council, C5 Nexus Council) remain
     simulation-only / safeguard-locked unless explicitly authorized.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import UniqueConstraint, func

from blockchain_models import TIER_ORDER, MusicChain, User
from extensions import db
from hybrid_bridge_models import GovernanceProposal, GovernanceVote, MusicChainLevelIdea
from musicchain.core.object_x_motor import ObjectXEvaluationResult
from musicchain.security.guardian_idea_integrity import (
    GuardianDecisionAudit,
    _append_guardian_decision_audit,
    count_mission_qualified_ideas,
    ensure_guardian_idea_tables,
)
from musicchain.security.i3_guardian import (
    GuardianSanction,
    check_guardian_enforcement,
    enforce_guardian_or_fail_closed,
)
from musicchain.security.reward_guard import RewardIdempotencyKey


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


COUNCIL_POLICY_VERSION = "council-v0.2"

# Tier ordering index helper
TIER_RANK: Dict[str, int] = {name.lower(): idx for idx, name in enumerate(TIER_ORDER)}


def resolve_user_verified_tier(user: User) -> str:
    """Resolve a user's highest verified membership tier from boolean flags and tier/badge columns."""
    # Check boolean membership flags from highest to lowest
    flag_map = (
        ("membership_pearl", "Pearl"),
        ("membership_saphir", "Saphir"),
        ("membership_diamond", "Diamond"),
        ("membership_emerald", "Emerald"),
        ("membership_platinum", "Platinum"),
        ("membership_gold", "Gold"),
        ("membership_silver", "Silver"),
        ("membership_bronze", "Bronze"),
        ("membership_iron", "Iron"),
    )
    highest_from_flags = "Iron"
    for attr, tier_name in flag_map:
        if getattr(user, attr, False):
            highest_from_flags = tier_name
            break

    raw_tier = str(getattr(user, "tier", None) or getattr(user, "badge", None) or "Iron").strip()
    raw_clean = raw_tier.replace("-User", "").replace("tier_", "").replace("_tier", "").strip().title()
    if raw_clean not in TIER_ORDER:
        raw_clean = "Iron"

    if TIER_RANK.get(raw_clean.lower(), 0) > TIER_RANK.get(highest_from_flags.lower(), 0):
        return raw_clean
    return highest_from_flags


def tier_at_least(tier_name: str, minimum_tier: str) -> bool:
    return TIER_RANK.get((tier_name or "iron").lower(), 0) >= TIER_RANK.get(minimum_tier.lower(), 0)


# ---------------------------------------------------------------------------
# Configurable Provisional Community Maturity & Council Stage Definitions
# ---------------------------------------------------------------------------

DEFAULT_MATURITY_STAGES: Tuple[Dict[str, Any], ...] = (
    {
        "stage": "M0",
        "level": 0,
        "title": "M0 — Genesis",
        "requirements_label": "Genesis",
        "potential_unlock": "Basic missions",
        "min_eligible_members": 0,
        "thresholds": {},
    },
    {
        "stage": "M1",
        "level": 1,
        "title": "M1 — Bronze Awakening",
        "requirements_label": "13% Bronze+",
        "potential_unlock": "Community suggestions",
        "min_eligible_members": 10,
        "thresholds": {"Bronze": 0.13},
    },
    {
        "stage": "M2",
        "level": 2,
        "title": "M2 — Silver Deliberation",
        "requirements_label": "21% Silver+",
        "potential_unlock": "Proposal discussions",
        "min_eligible_members": 15,
        "thresholds": {"Silver": 0.21},
    },
    {
        "stage": "M3",
        "level": 3,
        "title": "M3 — Gold Assembly",
        "requirements_label": "34% Bronze+ and 13% Gold+",
        "potential_unlock": "Council elections",
        "min_eligible_members": 25,
        "thresholds": {"Bronze": 0.34, "Gold": 0.13},
    },
    {
        "stage": "M4",
        "level": 4,
        "title": "M4 — Treasury Stewardship",
        "requirements_label": "45% Bronze+ and 21% Gold+",
        "potential_unlock": "Treasury budgeting (Simulation / Bounded)",
        "min_eligible_members": 40,
        "thresholds": {"Bronze": 0.45, "Gold": 0.21},
    },
    {
        "stage": "M5",
        "level": 5,
        "title": "M5 — Diamond Nexus Maturity",
        "requirements_label": "55% Bronze+ and 13% Diamond+",
        "potential_unlock": "Advanced governance (Simulation / Bounded)",
        "min_eligible_members": 60,
        "thresholds": {"Bronze": 0.55, "Diamond": 0.13},
    },
)

COUNCIL_GOVERNANCE_STAGES: Tuple[Dict[str, Any], ...] = (
    {
        "code": "C0",
        "level": 0,
        "title": "C0 — Genesis",
        "scope": "Ideas and missions",
        "required_nexus_level": 0,
        "required_maturity_level": 0,
        "required_verified_ideas": 0,
        "required_active_participants": 0,
        "simulation_only": False,
    },
    {
        "code": "C1",
        "level": 1,
        "title": "C1 — Assembly",
        "scope": "Discussions and endorsements",
        "required_nexus_level": 1,
        "required_maturity_level": 1,
        "required_verified_ideas": 3,
        "required_active_participants": 5,
        "simulation_only": False,
    },
    {
        "code": "C2",
        "level": 2,
        "title": "C2 — Chamber",
        "scope": "Community voting",
        "required_nexus_level": 1,
        "required_maturity_level": 2,
        "required_verified_ideas": 5,
        "required_active_participants": 10,
        "simulation_only": False,
    },
    {
        "code": "C3",
        "level": 3,
        "title": "C3 — Senate",
        "scope": "Elections and event budget recommendations",
        "required_nexus_level": 2,
        "required_maturity_level": 3,
        "required_verified_ideas": 8,
        "required_active_participants": 20,
        "simulation_only": True,
    },
    {
        "code": "C4",
        "level": 4,
        "title": "C4 — Treasury Council",
        "scope": "Bounded treasury approvals (Safeguard-Locked / Simulation)",
        "required_nexus_level": 3,
        "required_maturity_level": 4,
        "required_verified_ideas": 13,
        "required_active_participants": 35,
        "simulation_only": True,
    },
    {
        "code": "C5",
        "level": 5,
        "title": "C5 — Nexus Council",
        "scope": "Ecosystem-wide governance coordination (Safeguard-Locked / Simulation)",
        "required_nexus_level": 4,
        "required_maturity_level": 5,
        "required_verified_ideas": 21,
        "required_active_participants": 50,
        "simulation_only": True,
    },
)


# ---------------------------------------------------------------------------
# SQLAlchemy Models
# ---------------------------------------------------------------------------

class CommunityMaturitySnapshot(db.Model):
    """Persisted snapshot of verified Community Maturity (M0..M5) calculations."""

    __tablename__ = "community_maturity_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    current_stage = db.Column(db.String(16), nullable=False, default="M0", index=True)
    current_stage_level = db.Column(db.Integer, nullable=False, default=0)
    total_registered_users = db.Column(db.Integer, nullable=False, default=0)
    eligible_active_members = db.Column(db.Integer, nullable=False, default=0)
    excluded_inactive_or_unverified = db.Column(db.Integer, nullable=False, default=0)
    tier_counts_json = db.Column(db.JSON, nullable=False, default=dict)
    tier_ratios_json = db.Column(db.JSON, nullable=False, default=dict)
    activity_window_days = db.Column(db.Integer, nullable=False, default=30)
    qualification_period_days = db.Column(db.Integer, nullable=False, default=13)
    financial_authority_granted = db.Column(db.Boolean, nullable=False, default=False)
    policy_version = db.Column(db.String(32), nullable=False, default=COUNCIL_POLICY_VERSION)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)


class CouncilProgressSnapshot(db.Model):
    """Persisted snapshot separating historical Council achievement from active authority."""

    __tablename__ = "council_progress_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    nexus_level = db.Column(db.Integer, nullable=False, default=0)
    maturity_stage = db.Column(db.String(16), nullable=False, default="M0")
    highest_achieved_level = db.Column(db.Integer, nullable=False, default=0)
    highest_achieved_code = db.Column(db.String(16), nullable=False, default="C0")
    active_authority_level = db.Column(db.Integer, nullable=False, default=0)
    active_authority_code = db.Column(db.String(16), nullable=False, default="C0")
    authority_condition = db.Column(db.String(24), nullable=False, default="Active")  # Active|Cooling|Suspended
    condition_reason = db.Column(db.Text, nullable=False, default="")
    recovery_requirements_json = db.Column(db.JSON, nullable=False, default=dict)
    policy_version = db.Column(db.String(32), nullable=False, default=COUNCIL_POLICY_VERSION)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)


class CouncilVotingEligibilitySnapshot(db.Model):
    """Immutable per-proposal voter eligibility & bounded non-plutocratic weight snapshot."""

    __tablename__ = "council_voting_eligibility_snapshots"
    __table_args__ = (
        UniqueConstraint("proposal_id", "user_id", name="uq_council_vote_elig_prop_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(db.BigInteger, nullable=False, index=True)
    user_id = db.Column(db.BigInteger, nullable=False, index=True)
    verified_tier = db.Column(db.String(32), nullable=False, default="Iron")
    is_eligible = db.Column(db.Boolean, nullable=False, default=False)
    ineligible_reason = db.Column(db.String(255), nullable=False, default="")
    bounded_voting_weight = db.Column(db.Float, nullable=False, default=0.0)
    wealth_cap_applied = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)


def ensure_council_progression_tables(session=None) -> None:
    target = session or db.session
    bind = target.get_bind()
    for model in (
        CommunityMaturitySnapshot,
        CouncilProgressSnapshot,
        CouncilVotingEligibilitySnapshot,
        RewardIdempotencyKey,
    ):
        model.__table__.create(bind=bind, checkfirst=True)
    ensure_guardian_idea_tables(target)


# ---------------------------------------------------------------------------
# Layer A: MusicChain Nexus Progression (Preserving L0, Passive Chunks & ITC)
# ---------------------------------------------------------------------------

NEXUS_LEVEL_INCREMENTS: Tuple[int, ...] = (3, 7, 12, 20)


def compute_nexus_progression(
    total_passive_chunks: int,
    *,
    itc_queue_available: int = 0,
    itc_queue_required: int = 13,
    community_ideas_count: int = 0,
    community_ideas_target: int = 5,
    existing_mission_progress: Optional[Mapping[str, int]] = None,
) -> Dict[str, Any]:
    """Compute Layer A (MusicChain Nexus) progression while preserving all existing mission progress."""
    chunks = max(0, int(total_passive_chunks or 0))
    prior = dict(existing_mission_progress or {})
    chunks = max(chunks, int(prior.get("passive_chunks", 0) or 0))
    itc_avail = max(max(0, int(itc_queue_available or 0)), int(prior.get("itc_blocks", 0) or 0))
    ideas_prog = max(max(0, int(community_ideas_count or 0)), int(prior.get("community_ideas", 0) or 0))

    thresholds: List[int] = []
    running = 0
    for inc in NEXUS_LEVEL_INCREMENTS:
        running += inc
        thresholds.append(running)

    level_defs: List[Dict[str, Any]] = [
        {
            "level": 1,
            "title": "Level 1 • Passive Sparks",
            "description": "MusicChain awakens and can spend treasury on basic governance missions.",
            "unlocks": [
                "Access to MusicChain Council voting",
                "Ability to seed single bridge expansions",
                "Advertiser onboarding missions",
            ],
        },
        {
            "level": 2,
            "title": "Level 2 • Collab Constellations",
            "description": "Opens collaborative drops, multi-node deployments, and curated advertising lanes.",
            "unlocks": [
                "Launch collaborative sample packs",
                "Deploy paired IX3 nodes",
                "Vote on treasury exchange routes",
            ],
        },
        {
            "level": 3,
            "title": "Level 3 • High Society Nexus",
            "description": "Enables trans-bridge tunnels, large treasury spends, and public missions.",
            "unlocks": [
                "Fund cross-chain bridge missions",
                "Activate High Society perks",
                "Community-designed level goals",
            ],
        },
        {
            "level": 4,
            "title": "Level 4 • MusicChainG+",
            "description": "Future tier reserved for user-designed missions and high-value governance plays.",
            "unlocks": [
                "Community-authored level paths",
                "Automated treasury strategies",
                "Partner vault activations",
            ],
        },
    ]

    for idx, lvl in enumerate(level_defs):
        lvl["threshold_total"] = thresholds[idx]

    current_level = 0
    for lvl in level_defs:
        achieved = chunks >= lvl["threshold_total"]
        if achieved:
            current_level = lvl["level"]
        lvl["achieved"] = achieved
        prev_threshold = 0 if lvl["level"] == 1 else level_defs[lvl["level"] - 2]["threshold_total"]
        pct = 0
        if not achieved:
            span = max(lvl["threshold_total"] - prev_threshold, 1)
            pct = max(0, min(100, int(((chunks - prev_threshold) / span) * 100)))
        lvl["progress_percent"] = 100 if achieved else pct
        lvl["remaining"] = max(0, lvl["threshold_total"] - chunks)

    next_level = next((lvl for lvl in level_defs if not lvl["achieved"]), None)

    missions: List[Dict[str, Any]] = []
    if next_level:
        missions.append(
            {
                "key": "charge_musicchain_level",
                "title": f"Charge MusicChain Level {next_level['level']}",
                "description": f"Complete {next_level['remaining']} more passive chunks to unlock {next_level['title']}.",
                "progress": chunks,
                "target": next_level["threshold_total"],
            }
        )
    missions.append(
        {
            "key": "queue_itc_blocks",
            "title": "Queue ITC Blocks",
            "description": "Fill the ITC queue to mint the next I3 main block.",
            "progress": itc_avail,
            "target": max(1, int(itc_queue_required or 13)),
        }
    )
    missions.append(
        {
            "key": "collect_community_ideas",
            "title": "Collect Community Ideas",
            "description": "Gather thoughts for the MusicChainG+ roadmap.",
            "progress": ideas_prog,
            "target": max(1, int(community_ideas_target or 5)),
        }
    )

    return {
        "current_level": current_level,
        "current_level_label": f"L{current_level}",
        "current_level_title": "L0 — Genesis" if current_level == 0 else level_defs[current_level - 1]["title"],
        "total_chunks": chunks,
        "next_level": next_level,
        "levels": level_defs,
        "missions": missions,
    }


# ---------------------------------------------------------------------------
# Layer B: Community Maturity (M0..M5) with Anti-Sybil & Activity Window
# ---------------------------------------------------------------------------

def is_member_eligible_for_maturity(
    user: User,
    *,
    now: datetime,
    activity_window_days: int = 30,
    qualification_period_days: int = 13,
    active_hold_user_ids: Set[int] = frozenset(),
) -> Tuple[bool, str]:
    """Verify if a user account counts toward Community Maturity ratios.

    Requirements enforced:
    1. Not deleted (`is_deleted != True`) and active (`is_active != False`).
    2. Verified email (`email_verified == True`).
    3. Not under an active I3 Guardian `account_hold` sanction.
    4. Account qualification age >= `qualification_period_days` (default 13 days).
    5. Activity within `activity_window_days` (default 30 days) AND non-ghost activity
       (either last_seen within window with verified engagement/listen/interaction/upload
       or non-ghost economic_node_state).
    """
    if getattr(user, "is_deleted", False):
        return False, "deleted_account"
    if getattr(user, "is_active", True) is False:
        return False, "inactive_flag"
    if not getattr(user, "email_verified", False):
        return False, "unverified_email"
    if int(user.id) in active_hold_user_ids:
        return False, "guardian_account_hold"

    signed_up = getattr(user, "signed_up_at", None)
    if isinstance(signed_up, datetime):
        signed_naive = signed_up.replace(tzinfo=None)
        if (now - signed_naive) < timedelta(days=max(0, int(qualification_period_days))):
            return False, "qualification_period_not_met"
    else:
        return False, "missing_signup_timestamp"

    activity_cutoff = now - timedelta(days=max(1, int(activity_window_days)))
    last_seen = getattr(user, "last_seen", None) or getattr(user, "last_login", None)
    if not isinstance(last_seen, datetime) or last_seen.replace(tzinfo=None) < activity_cutoff:
        return False, "outside_activity_window"

    # Bot / sybil / empty-shell protection: require at least some verified platform participation
    has_participation = (
        float(getattr(user, "user_total_given_playtime", 0) or 0) > 0
        or float(getattr(user, "user_total_received_playtime", 0) or 0) > 0
        or int(getattr(user, "user_total_given_listenings", 0) or 0) > 0
        or int(getattr(user, "total_sent_interactions", 0) or 0) > 0
        or int(getattr(user, "total_uploads", 0) or 0) > 0
        or TIER_RANK.get(resolve_user_verified_tier(user).lower(), 0) > 0
    )
    if not has_participation:
        return False, "no_verified_participation"

    return True, "eligible"


def compute_community_maturity(
    session,
    *,
    now: Optional[datetime] = None,
    activity_window_days: int = 30,
    qualification_period_days: int = 13,
    stages_config: Sequence[Mapping[str, Any]] = DEFAULT_MATURITY_STAGES,
    persist: bool = False,
) -> Dict[str, Any]:
    """Compute Layer B (Community Maturity M0..M5) from verified, active, non-bot members."""
    ensure_council_progression_tables(session)
    ref_now = now or _utcnow()

    # Load active account holds from I3 Guardian
    active_hold_ids: Set[int] = set()
    try:
        holds = (
            session.query(GuardianSanction.user_id)
            .filter(
                GuardianSanction.status == "active",
                GuardianSanction.severity == "account_hold",
            )
            .all()
        )
        active_hold_ids = {int(r[0]) for r in holds if r and r[0] is not None}
    except Exception:
        active_hold_ids = set()

    all_users = session.query(User).all()
    seen_user_ids: Set[int] = set()
    tier_counts: Dict[str, int] = {t: 0 for t in TIER_ORDER}
    eligible_count = 0
    excluded_count = 0
    exclusion_reasons: Dict[str, int] = {}

    for u in all_users:
        if u.id is None or int(u.id) in seen_user_ids:
            continue
        seen_user_ids.add(int(u.id))

        ok, reason = is_member_eligible_for_maturity(
            u,
            now=ref_now,
            activity_window_days=activity_window_days,
            qualification_period_days=qualification_period_days,
            active_hold_user_ids=active_hold_ids,
        )
        if not ok:
            excluded_count += 1
            exclusion_reasons[reason] = exclusion_reasons.get(reason, 0) + 1
            continue

        eligible_count += 1
        v_tier = resolve_user_verified_tier(u)
        tier_counts[v_tier] = tier_counts.get(v_tier, 0) + 1

    # Cumulative ratios (e.g. Bronze+, Silver+, Gold+, Diamond+)
    cumulative_counts: Dict[str, int] = {}
    cumulative_ratios: Dict[str, float] = {}
    for target_tier in ("Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"):
        cnt = sum(
            c for t_name, c in tier_counts.items()
            if tier_at_least(t_name, target_tier)
        )
        cumulative_counts[f"{target_tier}+"] = cnt
        cumulative_ratios[f"{target_tier}+"] = round((cnt / eligible_count) if eligible_count > 0 else 0.0, 4)

    current_stage = stages_config[0]
    stage_evaluations: List[Dict[str, Any]] = []
    for st in stages_config:
        min_pop = int(st.get("min_eligible_members", 0) or 0)
        pop_met = eligible_count >= min_pop
        thresholds: Mapping[str, float] = st.get("thresholds") or {}
        ratios_met = True
        threshold_details: List[Dict[str, Any]] = []
        for req_tier, req_ratio in thresholds.items():
            actual_ratio = cumulative_ratios.get(f"{req_tier}+", 0.0)
            met = actual_ratio >= float(req_ratio)
            if not met:
                ratios_met = False
            threshold_details.append(
                {
                    "tier": f"{req_tier}+",
                    "required_ratio": float(req_ratio),
                    "actual_ratio": actual_ratio,
                    "met": met,
                }
            )

        stage_unlocked = bool(pop_met and ratios_met)
        if stage_unlocked:
            current_stage = st

        stage_evaluations.append(
            {
                "stage": st["stage"],
                "level": int(st["level"]),
                "title": st["title"],
                "requirements_label": st["requirements_label"],
                "potential_unlock": st["potential_unlock"],
                "min_eligible_members": min_pop,
                "population_met": pop_met,
                "ratios_met": ratios_met,
                "unlocked": stage_unlocked,
                "threshold_details": threshold_details,
            }
        )

    next_stage = next((s for s in stage_evaluations if not s["unlocked"]), None)

    if persist:
        snap = CommunityMaturitySnapshot(
            current_stage=current_stage["stage"],
            current_stage_level=int(current_stage["level"]),
            total_registered_users=len(seen_user_ids),
            eligible_active_members=eligible_count,
            excluded_inactive_or_unverified=excluded_count,
            tier_counts_json=tier_counts,
            tier_ratios_json=cumulative_ratios,
            activity_window_days=int(activity_window_days),
            qualification_period_days=int(qualification_period_days),
            financial_authority_granted=False,
            policy_version=COUNCIL_POLICY_VERSION,
        )
        session.add(snap)
        session.flush()

    return {
        "current_stage": current_stage["stage"],
        "current_stage_level": int(current_stage["level"]),
        "current_stage_title": current_stage["title"],
        "potential_unlock": current_stage["potential_unlock"],
        "next_stage": next_stage,
        "total_registered_users": len(seen_user_ids),
        "eligible_active_members": eligible_count,
        "excluded_members": excluded_count,
        "exclusion_reasons": exclusion_reasons,
        "tier_counts": tier_counts,
        "cumulative_counts": cumulative_counts,
        "cumulative_ratios": cumulative_ratios,
        "activity_window_days": int(activity_window_days),
        "qualification_period_days": int(qualification_period_days),
        "financial_authority_granted": False,
        "stages": stage_evaluations,
    }


# ---------------------------------------------------------------------------
# Layer C: Council Governance Level (C0..C5) & Historical vs. Active Authority
# ---------------------------------------------------------------------------

def compute_council_governance_level(
    session,
    *,
    nexus_progression: Mapping[str, Any],
    community_maturity: Mapping[str, Any],
    governance_thermal_level: Optional[int] = None,
    prior_highest_level: Optional[int] = None,
    guardian_health_ok: bool = True,
    persist: bool = False,
) -> Dict[str, Any]:
    """Compute Layer C (Council Governance Level C0..C5).

    Enforces Section 2.1.C & Section 8:
    - Eligibility depends on multiple independently verified conditions (Nexus level,
      Community Maturity stage, verified community ideas, active eligible participants,
      and Guardian health).
    - Separates historical achievement (`highest_achieved_level`) from currently active
      authority (`active_authority_level`) and `authority_condition` (`Active`, `Cooling`, `Suspended`).
    - A previously achieved level never disappears when participation temporarily declines.
    """
    ensure_council_progression_tables(session)
    nexus_lvl = int(nexus_progression.get("current_level", 0) or 0)
    maturity_lvl = int(community_maturity.get("current_stage_level", 0) or 0)
    eligible_members = int(community_maturity.get("eligible_active_members", 0) or 0)
    verified_ideas = count_mission_qualified_ideas(session)

    # Check historical highest achieved level from DB snapshots if not explicitly passed
    db_prior_highest = 0
    try:
        max_row = session.query(func.max(CouncilProgressSnapshot.highest_achieved_level)).scalar()
        if max_row is not None:
            db_prior_highest = int(max_row)
    except Exception:
        db_prior_highest = 0

    historical_floor = max(
        int(prior_highest_level or 0),
        db_prior_highest,
    )

    currently_qualified_level = 0
    stage_rows: List[Dict[str, Any]] = []
    for st in COUNCIL_GOVERNANCE_STAGES:
        lvl = int(st["level"])
        c_nexus = nexus_lvl >= int(st["required_nexus_level"])
        c_mat = maturity_lvl >= int(st["required_maturity_level"])
        c_ideas = verified_ideas >= int(st["required_verified_ideas"])
        c_part = eligible_members >= int(st["required_active_participants"])
        c_guard = bool(guardian_health_ok)

        all_met = bool(c_nexus and c_mat and c_ideas and c_part and c_guard)
        if all_met:
            currently_qualified_level = lvl

        stage_rows.append(
            {
                "code": st["code"],
                "level": lvl,
                "title": st["title"],
                "scope": st["scope"],
                "simulation_only": bool(st["simulation_only"]),
                "currently_qualified": all_met,
                "historically_achieved": lvl <= max(currently_qualified_level, historical_floor),
                "conditions": {
                    "nexus_met": c_nexus,
                    "maturity_met": c_mat,
                    "ideas_met": c_ideas,
                    "participation_met": c_part,
                    "guardian_met": c_guard,
                },
            }
        )

    highest_achieved_level = max(currently_qualified_level, historical_floor)
    highest_stage = COUNCIL_GOVERNANCE_STAGES[min(highest_achieved_level, len(COUNCIL_GOVERNANCE_STAGES) - 1)]

    # Determine authority condition (Active, Cooling, Suspended)
    authority_condition = "Active"
    condition_reason = "All active participation and thermodynamic health conditions satisfied."
    active_authority_level = highest_achieved_level

    if not guardian_health_ok:
        authority_condition = "Suspended"
        active_authority_level = min(highest_achieved_level, 1)
        condition_reason = (
            "Guardian security safeguard triggered: active governance authority suspended to C1 "
            "pending security review. Historical achievement level preserved."
        )
    elif governance_thermal_level is not None and int(governance_thermal_level) <= -3:
        authority_condition = "Suspended"
        active_authority_level = min(highest_achieved_level, 1)
        condition_reason = (
            "Governance thermodynamic state is Frozen (-3): active authority temporarily suspended "
            "until community reactivation quorum is met. Historical achievement preserved."
        )
    elif currently_qualified_level < highest_achieved_level:
        gap = highest_achieved_level - currently_qualified_level
        if gap >= 2 or (governance_thermal_level is not None and int(governance_thermal_level) <= -2):
            authority_condition = "Suspended"
            active_authority_level = max(1 if highest_achieved_level >= 1 else 0, currently_qualified_level)
            condition_reason = (
                f"Active participation temporarily below {highest_stage['code']} quorum requirements "
                f"(currently qualifying at C{currently_qualified_level}); authority suspended while "
                f"historical achievement {highest_stage['code']} remains intact."
            )
        else:
            authority_condition = "Cooling"
            active_authority_level = highest_achieved_level
            condition_reason = (
                f"Council participation is Cooling below peak {highest_stage['code']} thresholds; "
                "historical achievement and current stage remain active under cooling observation."
            )
    elif governance_thermal_level is not None and int(governance_thermal_level) in (-1, -2):
        authority_condition = "Cooling"
        condition_reason = (
            f"Governance thermodynamic indicator is {governance_thermal_level:+d} (Cooling); "
            "recommend reactivation missions."
        )

    active_stage = COUNCIL_GOVERNANCE_STAGES[min(active_authority_level, len(COUNCIL_GOVERNANCE_STAGES) - 1)]
    recovery_rules = {
        "suspension_threshold": "Governance thermal level == -3 (Frozen) or active qualification drops >= 2 levels below historical achievement.",
        "cooling_threshold": "Governance thermal level in {-1, -2} or active qualification drops 1 level below historical achievement.",
        "observation_duration_days": 7,
        "review_mechanism": "Deterministic Council progression check + I3 Guardian audit verification.",
        "recovery_condition": (
            f"Restore eligible active participation to >= {highest_stage['required_active_participants']} members "
            f"and governance thermal level >= 0 (Neutral) over a 7-day rolling window."
        ),
    }

    if persist:
        snap = CouncilProgressSnapshot(
            nexus_level=nexus_lvl,
            maturity_stage=str(community_maturity.get("current_stage", "M0")),
            highest_achieved_level=highest_achieved_level,
            highest_achieved_code=highest_stage["code"],
            active_authority_level=active_authority_level,
            active_authority_code=active_stage["code"],
            authority_condition=authority_condition,
            condition_reason=condition_reason,
            recovery_requirements_json=recovery_rules,
            policy_version=COUNCIL_POLICY_VERSION,
        )
        session.add(snap)
        session.flush()

    return {
        "highest_achieved_level": highest_achieved_level,
        "highest_achieved_code": highest_stage["code"],
        "highest_achieved_title": highest_stage["title"],
        "currently_qualified_level": currently_qualified_level,
        "active_authority_level": active_authority_level,
        "active_authority_code": active_stage["code"],
        "active_authority_title": active_stage["title"],
        "authority_condition": authority_condition,
        "condition_reason": condition_reason,
        "simulation_only_active": bool(active_stage["simulation_only"]),
        "treasury_execution_enabled": False,  # Phase 4 rule: keep sensitive financial execution disabled/simulation-only
        "recovery_rules": recovery_rules,
        "stages": stage_rows,
    }


# ---------------------------------------------------------------------------
# Section 8: Thermodynamic Council Integration (Informational Only)
# ---------------------------------------------------------------------------

def evaluate_council_thermodynamic_indicators(
    field_evaluations: Sequence[ObjectXEvaluationResult],
) -> Dict[str, Any]:
    """Generate informational dashboard warnings, mission recommendations, and review priorities.

    Enforces Section 8 invariant:
    These indicators are strictly informational and never delete ideas, revoke XP,
    burn user resources, modify trust scores, execute treasury transfers, or rewrite policy.
    """
    by_key = {ev.object_key: ev for ev in field_evaluations if ev.is_available}
    warnings: List[str] = []
    mission_recommendations: List[str] = []
    review_priorities: List[str] = []
    reactivation_suggestions: List[str] = []
    indicators: List[Dict[str, Any]] = []

    watched_fields = (
        ("field:governance.ideas", "Idea activity"),
        ("field:participation.listening", "Participation"),
        ("field:economy.sustainability", "Treasury sustainability"),
        ("field:governance.voting", "Governance engagement"),
        ("field:trust.integrity", "Governance integrity"),
    )

    for f_key, label in watched_fields:
        ev = by_key.get(f_key)
        if ev is None:
            continue
        lvl = int(ev.thermal_level or 0)
        state = ev.thermal_state
        indicators.append(
            {
                "field_key": f_key,
                "label": label,
                "thermal_level": lvl,
                "thermal_state": state,
                "icon": ev.badge[0],
                "summary": f"{label} is {state} ({lvl:+d}).",
            }
        )
        if lvl >= 2:
            review_priorities.append(f"High activity in {label} ({state}): prioritize moderator review queue.")
        elif lvl == 1:
            mission_recommendations.append(f"{label} is Rising: expand community mission participation.")
        elif lvl == -1:
            warnings.append(f"{label} is Cooling: monitor 13-day trend for sustained participation.")
        elif lvl <= -2:
            warnings.append(f"{label} is {state} ({lvl:+d}): below equilibrium activity.")
            reactivation_suggestions.append(
                f"Launch a community reactivation mission for {label} (requires >= 3 participants & >= 2 responders)."
            )

    return {
        "indicators": indicators,
        "dashboard_warnings": warnings,
        "mission_recommendations": mission_recommendations,
        "review_priorities": review_priorities,
        "reactivation_suggestions": reactivation_suggestions,
        "non_destructive_guarantee": {
            "deletes_ideas": False,
            "revokes_xp": False,
            "burns_user_resources": False,
            "modifies_trust_scores": False,
            "executes_treasury_transfers": False,
            "rewrites_economic_policy": False,
        },
    }


# ---------------------------------------------------------------------------
# Section 7: Non-Plutocratic Voting Power & Bounded Treasury Security Guard
# ---------------------------------------------------------------------------

def compute_non_plutocratic_voting_weight(
    user: User,
    *,
    passive_chunks_contributed: int = 0,
    verified_ideas_count: int = 0,
) -> Tuple[float, bool]:
    """Compute bounded, non-plutocratic voting weight.

    Unlike raw wealth-proportional voting, resource holdings are square-root damped
    and hard-capped at <= 25% of the maximum possible weight, while verified membership
    progression, participation, and chunk contributions provide the primary weight.
    """
    v_tier = resolve_user_verified_tier(user)
    tier_idx = TIER_RANK.get(v_tier.lower(), 0)
    tier_component = 1.0 + 0.35 * float(tier_idx)  # 1.0 (Iron) .. 3.8 (Pearl)

    playtime_sec = float(getattr(user, "user_total_given_playtime", 0) or 0) + float(
        getattr(user, "user_total_received_playtime", 0) or 0
    )
    participation_component = min(2.5, (playtime_sec / 3600.0) ** 0.5 * 0.25)

    chunk_component = min(2.0, float(max(0, int(passive_chunks_contributed))) * 0.20)
    idea_component = min(1.0, float(max(0, int(verified_ideas_count))) * 0.25)

    # Wealth/ITC component is strictly capped at 1.0 (cannot dominate governance!)
    raw_itc = max(0.0, float(getattr(user, "itc_balance", 0) or 0))
    uncapped_wealth = (raw_itc ** 0.5) * 0.15
    wealth_cap = 1.0
    wealth_cap_applied = uncapped_wealth > wealth_cap
    wealth_component = min(wealth_cap, uncapped_wealth)

    total_weight = round(
        tier_component + participation_component + chunk_component + idea_component + wealth_component,
        4,
    )
    return total_weight, wealth_cap_applied


@dataclass
class TreasurySafeguardDecision:
    allowed: bool
    stage: str
    reason: str
    quorum_met: bool = False
    approval_threshold_met: bool = False
    reserve_sufficient: bool = False
    within_spending_cap: bool = False
    idempotent_check_passed: bool = False
    guardian_check_passed: bool = False
    simulation_only: bool = True
    audit_id: Optional[int] = None


def validate_treasury_proposal_safeguards(
    session,
    *,
    proposal: GovernanceProposal,
    actor_user: User,
    action_stage: str,
    council_level_info: Mapping[str, Any],
    eligible_member_count: int,
    distinct_voter_count: int,
    idempotency_key: Optional[str] = None,
    max_reserve_spend_ratio: Decimal = Decimal("0.05"),
    quorum_ratio: Decimal = Decimal("0.20"),
    approval_ratio: Decimal = Decimal("0.60"),
    explicit_admin_execution_authorized: bool = False,
    triggered_by_ai: bool = False,
) -> TreasurySafeguardDecision:
    """Enforce Section 7 Treasury Security & Separation of Concerns.

    Lifecycle stages separated:
    1. proposal_creation
    2. discussion
    3. voting
    4. approval
    5. execution_authorization
    6. economic_settlement
    7. audit_reconciliation

    AI (`triggered_by_ai=True`) is unconditionally blocked from authorizing or
    executing any treasury transfer or policy mutation.
    """
    ensure_council_progression_tables(session)
    valid_stages = (
        "proposal_creation",
        "discussion",
        "voting",
        "approval",
        "execution_authorization",
        "economic_settlement",
        "audit_reconciliation",
    )
    if action_stage not in valid_stages:
        return TreasurySafeguardDecision(
            allowed=False,
            stage=action_stage,
            reason=f"Invalid governance lifecycle stage: {action_stage}",
        )

    # 1. AI must NEVER autonomously execute transfers or policy changes
    if triggered_by_ai and action_stage in ("approval", "execution_authorization", "economic_settlement"):
        audit = _append_guardian_decision_audit(
            session,
            domain="council_treasury",
            target_id=int(proposal.id or 0),
            action=f"treasury.{action_stage}.blocked_ai",
            actor_user_id=getattr(actor_user, "id", None),
            actor_role="ai_agent",
            previous_state={"status": getattr(proposal, "status", "active")},
            new_state={"blocked": True},
            reason="Non-negotiable rule: AI is forbidden from authorizing or executing treasury transfers.",
        )
        return TreasurySafeguardDecision(
            allowed=False,
            stage=action_stage,
            reason="AI is strictly prohibited from authorizing or executing treasury actions.",
            audit_id=int(audit.id),
        )

    # 2. Guardian enforcement check (fail-closed)
    g_dec = enforce_guardian_or_fail_closed(
        session,
        user_id=int(actor_user.id),
        scope="governance",
    )
    if not g_dec.allowed:
        return TreasurySafeguardDecision(
            allowed=False,
            stage=action_stage,
            reason=f"Blocked by I3 Guardian: {g_dec.reason}",
            guardian_check_passed=False,
        )

    # 3. Treasury balance & spending cap validation (cannot create/mint resources!)
    mc = session.query(MusicChain).order_by(MusicChain.id.asc()).first()
    reserves = {
        "mccc": Decimal(str(getattr(mc, "musicchain_balance_mccc", 0) or 0)) if mc else Decimal("0"),
        "fuel": Decimal(str(getattr(mc, "musicchain_balance_fuel", 0) or 0)) if mc else Decimal("0"),
        "gas": Decimal(str(getattr(mc, "musicchain_balance_gas", 0) or 0)) if mc else Decimal("0"),
        "itc": Decimal(str(getattr(mc, "musicchain_balance_itc", 0) or 0)) if mc else Decimal("0"),
    }
    requested = {
        "mccc": Decimal(str(getattr(proposal, "budget_mccc", 0) or 0)),
        "fuel": Decimal(str(getattr(proposal, "budget_fuel", 0) or 0)),
        "gas": Decimal(str(getattr(proposal, "budget_gas", 0) or 0)),
        "itc": Decimal(str(getattr(proposal, "budget_itc", 0) or 0)),
    }

    for res_name, req_amt in requested.items():
        if req_amt < Decimal("0"):
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason=f"Negative treasury budget ({res_name}={req_amt}) is invalid.",
                guardian_check_passed=True,
            )

    reserve_sufficient = all(requested[k] <= reserves[k] for k in requested)
    within_cap = all(
        requested[k] == Decimal("0") or requested[k] <= (reserves[k] * max_reserve_spend_ratio)
        for k in requested
    )
    if not reserve_sufficient:
        return TreasurySafeguardDecision(
            allowed=False,
            stage=action_stage,
            reason="Requested proposal budget exceeds available MusicChain treasury reserves (no unauthorized minting).",
            reserve_sufficient=False,
            guardian_check_passed=True,
        )
    if not within_cap:
        return TreasurySafeguardDecision(
            allowed=False,
            stage=action_stage,
            reason=f"Requested proposal budget exceeds bounded per-proposal spending cap ({float(max_reserve_spend_ratio) * 100:.1f}% of reserve).",
            reserve_sufficient=True,
            within_spending_cap=False,
            guardian_check_passed=True,
        )

    # 4. Quorum & approval threshold validation
    for_v = Decimal(str(getattr(proposal, "for_votes", 0) or 0))
    against_v = Decimal(str(getattr(proposal, "against_votes", 0) or 0))
    total_decisive = for_v + against_v
    voter_ratio = (
        Decimal(str(distinct_voter_count)) / Decimal(str(max(1, eligible_member_count)))
        if eligible_member_count > 0
        else Decimal("0")
    )
    quorum_met = bool(eligible_member_count >= 10 and voter_ratio >= quorum_ratio)
    approval_met = bool(total_decisive > 0 and (for_v / total_decisive) >= approval_ratio)

    if action_stage in ("approval", "execution_authorization", "economic_settlement"):
        if not quorum_met:
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Proposal quorum requirement not met.",
                quorum_met=False,
                reserve_sufficient=True,
                within_spending_cap=True,
                guardian_check_passed=True,
            )
        if not approval_met:
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Proposal approval threshold not met.",
                quorum_met=True,
                approval_threshold_met=False,
                reserve_sufficient=True,
                within_spending_cap=True,
                guardian_check_passed=True,
            )

    # 5. Council authority condition & simulation-only lock check
    active_lvl = int(council_level_info.get("active_authority_level", 0) or 0)
    condition = str(council_level_info.get("authority_condition", "Active"))
    if action_stage in ("execution_authorization", "economic_settlement"):
        if condition == "Suspended":
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Council governance authority is currently Suspended.",
                quorum_met=quorum_met,
                approval_threshold_met=approval_met,
                reserve_sufficient=True,
                within_spending_cap=True,
                guardian_check_passed=True,
            )
        if active_lvl < 4:
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Council has not reached active C4 Treasury Council authority.",
                quorum_met=quorum_met,
                approval_threshold_met=approval_met,
                reserve_sufficient=True,
                within_spending_cap=True,
                guardian_check_passed=True,
            )
        if not getattr(actor_user, "is_admin", False) or not explicit_admin_execution_authorized:
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Treasury execution is safeguard-locked (simulation-only) without explicit admin execution authorization.",
                quorum_met=quorum_met,
                approval_threshold_met=approval_met,
                reserve_sufficient=True,
                within_spending_cap=True,
                guardian_check_passed=True,
                simulation_only=True,
            )

    # 6. Transaction idempotency check
    idem_ok = True
    if idempotency_key:
        existing_key = (
            session.query(RewardIdempotencyKey)
            .filter_by(scope="council_treasury", idempotency_key=str(idempotency_key))
            .first()
        )
        if existing_key is not None:
            return TreasurySafeguardDecision(
                allowed=False,
                stage=action_stage,
                reason="Duplicate treasury transaction blocked by idempotency guard.",
                quorum_met=quorum_met,
                approval_threshold_met=approval_met,
                reserve_sufficient=True,
                within_spending_cap=True,
                idempotent_check_passed=False,
                guardian_check_passed=True,
            )
        session.add(
            RewardIdempotencyKey(
                scope="council_treasury",
                idempotency_key=str(idempotency_key),
                user_id=int(actor_user.id),
                event_type=f"treasury.{action_stage}",
                status="claimed",
                payload_json={"proposal_id": int(proposal.id or 0)},
            )
        )
        session.flush()

    audit = _append_guardian_decision_audit(
        session,
        domain="council_treasury",
        target_id=int(proposal.id or 0),
        action=f"treasury.{action_stage}.validated",
        actor_user_id=int(actor_user.id),
        actor_role="admin" if getattr(actor_user, "is_admin", False) else "member",
        previous_state={"status": getattr(proposal, "status", "active")},
        new_state={
            "stage": action_stage,
            "quorum_met": quorum_met,
            "approval_met": approval_met,
            "simulation_only": not explicit_admin_execution_authorized,
        },
        reason=f"Treasury safeguard check passed for stage '{action_stage}'.",
    )

    return TreasurySafeguardDecision(
        allowed=True,
        stage=action_stage,
        reason=f"Safeguard validation passed for stage '{action_stage}'.",
        quorum_met=quorum_met,
        approval_threshold_met=approval_met,
        reserve_sufficient=True,
        within_spending_cap=True,
        idempotent_check_passed=idem_ok,
        guardian_check_passed=True,
        simulation_only=not explicit_admin_execution_authorized,
        audit_id=int(audit.id),
    )
