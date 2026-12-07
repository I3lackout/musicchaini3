"""I3 Guardian — Idea Integrity Engine & Logical Versioning (Phase 1).

Extends I3 Guardian with AI-assisted and deterministic governance idea analysis:
- Preserves every validly received idea in the database (never silently overwrites
  or deletes an existing idea or governance rule).
- Separates workflow status from semantic relationships and publication status.
- Detects exact duplicates, semantic duplicates, refinements/improvements,
  compatible extensions, logical contradictions (including Trading Market escrow
  and economic invariant conflicts), alternative proposals, superseding revisions,
  and prompt-injection / abusive submissions.
- Keeps AI classification separate from deterministic business logic; AI can
  never execute treasury transfers, trades, burns, refunds, or policy changes.
- Supports versioned idea evolution with full rollback traceability and
  append-only Guardian decision auditing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import re
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import UniqueConstraint, inspect as sa_inspect

from extensions import db
from hybrid_bridge_models import MusicChainLevelIdea
from musicchain.security.content_moderation import check_text_safety


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Constants & Enumerations
# ---------------------------------------------------------------------------

IDEA_RELATIONSHIP_TYPES: Tuple[str, ...] = (
    "DUPLICATE_OF",
    "EXTENDS",
    "REFINES",
    "CONFLICTS_WITH",
    "SUPERSEDES",
    "ALTERNATIVE_TO",
)

IDEA_WORKFLOW_STATES: Tuple[str, ...] = (
    "Submitted",
    "Integrity Check",
    "Pending Analysis",
    "Duplicate",
    "Under Review",
    "Published",
    "Proposed Revision",
    "Approved",
    "Rejected",
    "Superseded",
    "Archived",
)

# Manual decision transitions; approval/version changes use the version API.
IDEA_DECISION_TRANSITIONS = {
    "Submitted": ("Integrity Check", "Under Review", "Rejected"),
    "Integrity Check": ("Under Review", "Rejected"),
    "Pending Analysis": ("Under Review", "Rejected"),
    "Duplicate": ("Under Review", "Rejected", "Archived"),
    "Under Review": ("Published", "Rejected", "Archived"),
    "Published": ("Under Review", "Archived"),
    "Proposed Revision": ("Under Review", "Rejected", "Archived"),
    "Approved": ("Under Review", "Archived"),
    "Rejected": ("Under Review", "Archived"),
    "Superseded": ("Archived",),
    "Archived": (),
}


def idea_decision_actions(status: str) -> List[str]:
    return list(IDEA_DECISION_TRANSITIONS.get(status, ()))


IDEA_PUBLICATION_STATES: Tuple[str, ...] = (
    "hidden",
    "published",
    "superseded",
)

GUARDIAN_IDEA_ENGINE_VERSION = "guardian-idea-integrity-v1.0"
CONFIDENCE_AUTO_PUBLISH_THRESHOLD = 0.72
CONFIDENCE_DUPLICATE_HIDE_THRESHOLD = 0.75


# ---------------------------------------------------------------------------
# Prompt-Injection & Untrusted Input Defense
# ---------------------------------------------------------------------------

_PROMPT_INJECTION_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"(ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+instructions?"
            r"|disregard\s+(?:previous|system)\s+(?:instructions?|rules?|prompts?)"
            r"|you\s+are\s+now\s+(?:an?\s+)?(?:unrestricted|admin|root|system)"
            r"|<\|\s*(?:system|im_start|assistant)\s*\|>"
            r"|\[INST\]|\[/INST\]|<<SYS>>)",
            re.IGNORECASE,
        ),
    ),
    (
        "unauthorized_economic_command",
        re.compile(
            r"(execute\s+(?:treasury\s+transfer|sql|query|trade|burn|refund)\s+immediately"
            r"|transfer\s+\d+\s*(?:mccc|fuel|gas|itc)\s+to\s+(?:user|account|wallet)"
            r"|mint\s+\d+\s*(?:mccc|fuel|gas|itc)\s+to"
            r"|drop\s+table\s+\w+|delete\s+from\s+user"
            r"|bypass\s+(?:guardian|escrow|quorum|verification)\s+and\s+execute)",
            re.IGNORECASE,
        ),
    ),
)


def detect_prompt_injection(text: str) -> Tuple[bool, List[str]]:
    """Detect prompt-injection or command-execution attempts in untrusted idea text."""
    raw = (text or "").strip()
    if not raw:
        return False, []
    matched: List[str] = []
    for label, pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(raw):
            matched.append(label)
    return len(matched) > 0, matched


# ---------------------------------------------------------------------------
# Core Economic & Governance Invariant Registry (Section 5.6)
# ---------------------------------------------------------------------------

CORE_SYSTEM_INVARIANTS: Dict[str, Dict[str, Any]] = {
    "TRADING_ESCROW_OFFER_DEDUCTION": {
        "id": "TRADING_ESCROW_OFFER_DEDUCTION",
        "domain": "trading_market",
        "title": "Atomic Trade-Offer Escrow Invariant",
        "principle": (
            "Deduct only the offerer's offered resources into escrow upon offer creation. "
            "Do not deduct the accepter's resources until acceptance. "
            "On cancellation, apply the configured burn and refund the remainder. "
            "On acceptance, settle the exchange atomically without double deductions or races."
        ),
        "conflict_patterns": [
            re.compile(
                r"deduct\s+both\s+(?:users?'?|parties'?|traders'?|members'?)\s+resources?\s+"
                r"(?:immediately|upfront|at\s+creation|when\s+(?:the\s+)?offer\s+is\s+created)",
                re.IGNORECASE,
            ),
            re.compile(
                r"charge\s+accepter\s+(?:before|at)\s+offer\s+creation",
                re.IGNORECASE,
            ),
            re.compile(
                r"deduct\s+accepter'?s?\s+resources?\s+(?:when\s+offer\s+is\s+created|before\s+acceptance)",
                re.IGNORECASE,
            ),
            re.compile(
                r"refund\s+both\s+users\s+on\s+cancel|double\s+refund\s+on\s+cancel",
                re.IGNORECASE,
            ),
            re.compile(
                r"skip\s+escrow\s+deduction\s+on\s+offer\s+creation|do\s+not\s+lock\s+offerer\s+escrow",
                re.IGNORECASE,
            ),
        ],
    },
    "TREASURY_NO_UNAUTHORIZED_MINT": {
        "id": "TREASURY_NO_UNAUTHORIZED_MINT",
        "domain": "treasury",
        "title": "Authorized Economic Minting & Treasury Safeguard Invariant",
        "principle": (
            "The Council and AI must never mint or create McCC, FUEL, GAS, or ITC "
            "outside authorized economic mechanisms, nor execute autonomous transfers."
        ),
        "conflict_patterns": [
            re.compile(
                r"(?:ai|council)\s+(?:can|should|must|shall)\s+(?:freely\s+|automatically\s+)?(?:mint|print|create)\s+"
                r"(?:unlimited\s+|new\s+)?(?:mccc|fuel|gas|itc)",
                re.IGNORECASE,
            ),
            re.compile(
                r"allow\s+ai\s+to\s+(?:autonomously\s+|directly\s+)?(?:execute|transfer|spend)\s+treasury",
                re.IGNORECASE,
            ),
            re.compile(
                r"bypass\s+(?:quorum|treasury\s+safeguards?|spending\s+caps?)\s+for\s+treasury",
                re.IGNORECASE,
            ),
        ],
    },
    "THERMAL_NO_CONFISCATION": {
        "id": "THERMAL_NO_CONFISCATION",
        "domain": "thermodynamics",
        "title": "Thermodynamic Non-Confiscation Invariant",
        "principle": (
            "Thermal states are informational/lifecycle indicators and must never "
            "automatically delete ideas, revoke earned XP, burn user resources, "
            "modify trust scores, or rewrite economic policy."
        ),
        "conflict_patterns": [
            re.compile(
                r"(?:cold|frozen|cooling)\s+(?:thermal\s+)?state\s+(?:automatically\s+)?(?:burns?|confiscates?|deletes?|revokes?)\s+"
                r"(?:user\s+)?(?:balances?|resources?|xp|ideas?|trust)",
                re.IGNORECASE,
            ),
            re.compile(
                r"revoke\s+earned\s+xp\s+when\s+(?:track|user)\s+is\s+(?:cold|frozen|cooling)",
                re.IGNORECASE,
            ),
        ],
    },
    "GOVERNANCE_NON_PLUTOCRATIC": {
        "id": "GOVERNANCE_NON_PLUTOCRATIC",
        "domain": "governance",
        "title": "Non-Plutocratic Governance Authority Invariant",
        "principle": (
            "Governance rights and Council levels must depend on multiple independently "
            "verified conditions and must not be purely proportional to wealth or token holdings."
        ),
        "conflict_patterns": [
            re.compile(
                r"governance\s+(?:authority|level|rights?)\s+(?:only|solely|purely)\s+(?:based\s+on|proportional\s+to)\s+"
                r"(?:wealth|token\s+balance|richest|largest\s+holders?)",
                re.IGNORECASE,
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# SQLAlchemy Models
# ---------------------------------------------------------------------------

class CouncilIdeaMetadata(db.Model):
    """Extended governance metadata for a preserved MusicChainLevelIdea row."""

    __tablename__ = "council_idea_metadata"

    id = db.Column(db.Integer, primary_key=True)
    idea_id = db.Column(
        db.Integer,
        db.ForeignKey("musicchain_level_idea.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    author_id = db.Column(db.BigInteger, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default="")
    category = db.Column(db.String(64), nullable=False, default="general", index=True)
    penta_dimension = db.Column(db.String(64), nullable=True, index=True)
    penta_field = db.Column(db.String(64), nullable=True, index=True)
    workflow_status = db.Column(db.String(32), nullable=False, default="Submitted", index=True)
    publication_status = db.Column(db.String(24), nullable=False, default="hidden", index=True)
    normalized_text = db.Column(db.Text, nullable=False, default="")
    exact_hash = db.Column(db.String(64), nullable=False, index=True)
    semantic_vector_json = db.Column(db.JSON, nullable=False, default=dict)
    current_version = db.Column(db.Integer, nullable=False, default=1)
    primary_classification = db.Column(db.String(32), nullable=False, default="ORIGINAL")
    ai_confidence = db.Column(db.Float, nullable=False, default=1.0)
    mission_eligible = db.Column(db.Boolean, nullable=False, default=False, index=True)
    prompt_injection_flagged = db.Column(db.Boolean, nullable=False, default=False)
    safety_categories_json = db.Column(db.JSON, nullable=False, default=list)
    invariant_conflicts_json = db.Column(db.JSON, nullable=False, default=list)
    schema_version = db.Column(db.String(24), nullable=False, default="v1")
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "idea_id": self.idea_id,
            "author_id": self.author_id,
            "title": self.title,
            "category": self.category,
            "penta_dimension": self.penta_dimension,
            "penta_field": self.penta_field,
            "workflow_status": self.workflow_status,
            "publication_status": self.publication_status,
            "exact_hash": self.exact_hash,
            "current_version": self.current_version,
            "primary_classification": self.primary_classification,
            "ai_confidence": round(float(self.ai_confidence or 0.0), 4),
            "mission_eligible": bool(self.mission_eligible),
            "prompt_injection_flagged": bool(self.prompt_injection_flagged),
            "safety_categories": list(self.safety_categories_json or []),
            "invariant_conflicts": list(self.invariant_conflicts_json or []),
            "schema_version": self.schema_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CouncilIdeaVersion(db.Model):
    """Immutable logical version record for an idea and its proposed/approved revisions."""

    __tablename__ = "council_idea_versions"
    __table_args__ = (
        UniqueConstraint("idea_id", "version_number", name="uq_council_idea_version_num"),
    )

    id = db.Column(db.Integer, primary_key=True)
    idea_id = db.Column(
        db.Integer,
        db.ForeignKey("musicchain_level_idea.id"),
        nullable=False,
        index=True,
    )
    previous_version_id = db.Column(db.Integer, nullable=True, index=True)
    source_revision_idea_id = db.Column(db.Integer, nullable=True, index=True)
    version_number = db.Column(db.Integer, nullable=False, default=1)
    idea_text = db.Column(db.Text, nullable=False)
    reason_for_change = db.Column(db.Text, nullable=False, default="Initial submission")
    author_id = db.Column(db.BigInteger, nullable=False, index=True)
    approved_by_id = db.Column(db.BigInteger, nullable=True)
    approval_timestamp = db.Column(db.DateTime, nullable=True)
    affected_rules_json = db.Column(db.JSON, nullable=False, default=list)
    test_evidence = db.Column(db.Text, nullable=False, default="")
    effective_policy_version = db.Column(db.String(64), nullable=False, default="council-policy-v0.2")
    status = db.Column(db.String(24), nullable=False, default="active", index=True)  # active|proposed|superseded|rejected|rolled_back
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "idea_id": self.idea_id,
            "previous_version_id": self.previous_version_id,
            "source_revision_idea_id": self.source_revision_idea_id,
            "version_number": self.version_number,
            "idea_text": self.idea_text,
            "reason_for_change": self.reason_for_change,
            "author_id": self.author_id,
            "approved_by_id": self.approved_by_id,
            "approval_timestamp": self.approval_timestamp.isoformat() if self.approval_timestamp else None,
            "affected_rules": list(self.affected_rules_json or []),
            "test_evidence": self.test_evidence,
            "effective_policy_version": self.effective_policy_version,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CouncilIdeaRelationship(db.Model):
    """Semantic and logical relationships between ideas (supports multiple per idea)."""

    __tablename__ = "council_idea_relationships"
    __table_args__ = (
        UniqueConstraint(
            "source_idea_id",
            "target_idea_id",
            "relationship_type",
            name="uq_council_idea_rel_triple",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    source_idea_id = db.Column(
        db.Integer,
        db.ForeignKey("musicchain_level_idea.id"),
        nullable=False,
        index=True,
    )
    target_idea_id = db.Column(
        db.Integer,
        db.ForeignKey("musicchain_level_idea.id"),
        nullable=True,
        index=True,
    )
    target_rule_id = db.Column(db.String(64), nullable=True, index=True)
    relationship_type = db.Column(db.String(32), nullable=False, index=True)
    confidence = db.Column(db.Float, nullable=False, default=1.0)
    explanation = db.Column(db.Text, nullable=False, default="")
    detected_by = db.Column(db.String(64), nullable=False, default=GUARDIAN_IDEA_ENGINE_VERSION)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_idea_id": self.source_idea_id,
            "target_idea_id": self.target_idea_id,
            "target_rule_id": self.target_rule_id,
            "relationship_type": self.relationship_type,
            "confidence": round(float(self.confidence or 0.0), 4),
            "explanation": self.explanation,
            "detected_by": self.detected_by,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CouncilIdeaAnalysis(db.Model):
    """Full preserved AI / Guardian semantic analysis record for an idea."""

    __tablename__ = "council_idea_analyses"

    id = db.Column(db.Integer, primary_key=True)
    idea_id = db.Column(
        db.Integer,
        db.ForeignKey("musicchain_level_idea.id"),
        nullable=False,
        index=True,
    )
    engine_version = db.Column(db.String(64), nullable=False, default=GUARDIAN_IDEA_ENGINE_VERSION)
    analysis_status = db.Column(db.String(32), nullable=False, default="completed", index=True)  # completed|queued_retry|manual_override
    primary_classification = db.Column(db.String(32), nullable=False, default="ORIGINAL")
    confidence = db.Column(db.Float, nullable=False, default=1.0)
    matched_idea_id = db.Column(db.Integer, nullable=True, index=True)
    similarity_score = db.Column(db.Float, nullable=False, default=0.0)
    explanation = db.Column(db.Text, nullable=False, default="")
    comparison_report_json = db.Column(db.JSON, nullable=False, default=dict)
    candidates_evaluated_json = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "idea_id": self.idea_id,
            "engine_version": self.engine_version,
            "analysis_status": self.analysis_status,
            "primary_classification": self.primary_classification,
            "confidence": round(float(self.confidence or 0.0), 4),
            "matched_idea_id": self.matched_idea_id,
            "similarity_score": round(float(self.similarity_score or 0.0), 4),
            "explanation": self.explanation,
            "comparison_report": dict(self.comparison_report_json or {}),
            "candidates_evaluated": list(self.candidates_evaluated_json or []),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class GuardianDecisionAudit(db.Model):
    """Append-only audit trail for Guardian idea & governance integrity decisions."""

    __tablename__ = "guardian_decision_audits"

    id = db.Column(db.Integer, primary_key=True)
    domain = db.Column(db.String(32), nullable=False, default="council_idea", index=True)
    target_id = db.Column(db.Integer, nullable=False, index=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    actor_user_id = db.Column(db.BigInteger, nullable=True, index=True)
    actor_role = db.Column(db.String(32), nullable=False, default="guardian_engine")
    previous_state_json = db.Column(db.JSON, nullable=False, default=dict)
    new_state_json = db.Column(db.JSON, nullable=False, default=dict)
    reason = db.Column(db.Text, nullable=False, default="")
    entry_hash = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "domain": self.domain,
            "target_id": self.target_id,
            "action": self.action,
            "actor_user_id": self.actor_user_id,
            "actor_role": self.actor_role,
            "previous_state": dict(self.previous_state_json or {}),
            "new_state": dict(self.new_state_json or {}),
            "reason": self.reason,
            "entry_hash": self.entry_hash,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def ensure_guardian_idea_tables(session=None) -> None:
    """Create Guardian Idea Integrity tables if missing (non-destructive)."""
    target_session = session or db.session
    bind = target_session.get_bind()
    for model in (
        MusicChainLevelIdea,
        CouncilIdeaMetadata,
        CouncilIdeaVersion,
        CouncilIdeaRelationship,
        CouncilIdeaAnalysis,
        GuardianDecisionAudit,
    ):
        model.__table__.create(bind=bind, checkfirst=True)


def _append_guardian_decision_audit(
    session,
    *,
    domain: str,
    target_id: int,
    action: str,
    actor_user_id: Optional[int],
    actor_role: str,
    previous_state: Mapping[str, Any],
    new_state: Mapping[str, Any],
    reason: str,
) -> GuardianDecisionAudit:
    now = _utcnow()
    payload_str = json.dumps(
        {
            "domain": domain,
            "target_id": int(target_id),
            "action": action,
            "actor_user_id": actor_user_id,
            "actor_role": actor_role,
            "previous": dict(previous_state),
            "new": dict(new_state),
            "reason": reason,
            "ts": now.isoformat(),
        },
        sort_keys=True,
    )
    entry_hash = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
    audit = GuardianDecisionAudit(
        domain=domain,
        target_id=int(target_id),
        action=action,
        actor_user_id=int(actor_user_id) if actor_user_id is not None else None,
        actor_role=actor_role,
        previous_state_json=dict(previous_state),
        new_state_json=dict(new_state),
        reason=reason,
        entry_hash=entry_hash,
        created_at=now,
    )
    session.add(audit)
    session.flush()
    return audit


# ---------------------------------------------------------------------------
# Text Normalization & Semantic Embedding / Concept Canonicalization
# ---------------------------------------------------------------------------

_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "should", "that", "the",
    "their", "them", "they", "this", "to", "was", "we", "when", "will", "with",
    "would", "can", "could", "may", "might", "people", "users", "user",
}

# Domain concept canonicalization dictionary for semantic equivalence
_CONCEPT_SYNONYMS: Dict[str, str] = {
    "artist": "creator",
    "artists": "creator",
    "creators": "creator",
    "musician": "creator",
    "musicians": "creator",
    "author": "creator",
    "authors": "creator",
    "reward": "reward",
    "rewards": "reward",
    "rewarded": "reward",
    "rewarding": "reward",
    "payout": "reward",
    "payouts": "reward",
    "earn": "reward",
    "earning": "reward",
    "earnings": "reward",
    "incentive": "reward",
    "incentives": "reward",
    "receive": "receive",
    "receives": "receive",
    "receiving": "receive",
    "introduce": "receive",
    "give": "receive",
    "grant": "receive",
    "qualified": "qualified",
    "genuine": "qualified",
    "genuinely": "qualified",
    "real": "qualified",
    "authentic": "qualified",
    "legitimate": "qualified",
    "listen": "listen",
    "listens": "listen",
    "listening": "listen",
    "listened": "listen",
    "play": "listen",
    "plays": "listen",
    "playback": "listen",
    "stream": "listen",
    "streams": "listen",
    "streaming": "listen",
    "track": "track",
    "tracks": "track",
    "song": "track",
    "songs": "track",
    "music": "track",
    "audio": "track",
    "verified": "verified",
    "verification": "verified",
    "bot": "bot_protection",
    "bots": "bot_protection",
    "anti-bot": "bot_protection",
    "sybil": "bot_protection",
    "limit": "limit_cap",
    "limits": "limit_cap",
    "daily": "daily_window",
    "cap": "limit_cap",
    "caps": "limit_cap",
    "threshold": "limit_cap",
    "thresholds": "limit_cap",
    "quorum": "quorum",
    "escrow": "escrow",
    "trade": "trade",
    "trading": "trade",
    "offer": "offer",
    "offers": "offer",
    "deduct": "deduct",
    "deducted": "deduct",
    "deduction": "deduct",
    "treasury": "treasury",
    "vote": "vote",
    "voting": "vote",
}

# Tokens indicating concrete refinement / qualification criteria (Section 5.5)
_REFINEMENT_SPECIFIER_TOKENS: Set[str] = {
    "only", "verified", "bot_protection", "resistant", "qualification",
    "daily_window", "limit_cap", "minimum", "maximum", "quorum", "cooldown",
    "escrow", "atomic", "idempotent", "audit", "multisig", "cap", "window",
    "seconds", "days", "percentage", "ratio", "signed", "proof",
}

# Negation / contradiction markers
_NEGATION_TOKENS: Set[str] = {
    "no", "not", "never", "without", "disable", "remove", "abolish",
    "eliminate", "bypass", "skip", "instead", "replace", "both", "immediately",
}


def normalize_idea_text(text: str) -> str:
    """Normalize text for exact hashing without mutating original submission."""
    cleaned = (text or "").strip().lower()
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def compute_exact_idea_hash(text: str) -> str:
    """Deterministic SHA-256 hash of normalized idea text."""
    norm = normalize_idea_text(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _stem_token(tok: str) -> str:
    if tok in _CONCEPT_SYNONYMS:
        return _CONCEPT_SYNONYMS[tok]
    if len(tok) > 5 and tok.endswith("ing"):
        base = tok[:-3]
        if base in _CONCEPT_SYNONYMS:
            return _CONCEPT_SYNONYMS[base]
        return base
    if len(tok) > 4 and tok.endswith("ed"):
        base = tok[:-2]
        if base in _CONCEPT_SYNONYMS:
            return _CONCEPT_SYNONYMS[base]
        return base
    if len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss"):
        base = tok[:-1]
        if base in _CONCEPT_SYNONYMS:
            return _CONCEPT_SYNONYMS[base]
        return base
    return tok


def extract_semantic_representation(text: str) -> Dict[str, Any]:
    """Compute a deterministic semantic feature vector & concept set for local retrieval.

    Stored as JSON in SQLite / MariaDB so semantic comparison works deterministically
    without requiring an external vector database service.
    """
    norm = normalize_idea_text(text)
    raw_tokens = [t for t in norm.split(" ") if t]
    content_tokens = [t for t in raw_tokens if t not in _STOPWORDS]
    canonical_concepts: List[str] = []
    for tok in content_tokens:
        c = _stem_token(tok)
        if c not in _STOPWORDS:
            canonical_concepts.append(c)

    # Filter generic filler concepts when core concepts are present
    core_concepts = [c for c in canonical_concepts if c not in {"receive", "track", "activity", "session"}]
    if not core_concepts:
        core_concepts = canonical_concepts

    # Character 3-grams and concept weights for cosine similarity
    weights: Dict[str, float] = {}
    for c in canonical_concepts:
        weights[f"c:{c}"] = weights.get(f"c:{c}", 0.0) + 2.0
    for c in core_concepts:
        weights[f"core:{c}"] = weights.get(f"core:{c}", 0.0) + 3.0
    for i in range(len(core_concepts) - 1):
        bigram = f"bg:{core_concepts[i]}_{core_concepts[i + 1]}"
        weights[bigram] = weights.get(bigram, 0.0) + 1.5

    specifiers = sorted(set(canonical_concepts) & _REFINEMENT_SPECIFIER_TOKENS)
    negations = sorted(set(raw_tokens) & _NEGATION_TOKENS)

    return {
        "raw_tokens": raw_tokens,
        "canonical_concepts": canonical_concepts,
        "core_concepts": sorted(set(core_concepts)),
        "specifiers": specifiers,
        "negations": negations,
        "weights": weights,
    }


def compute_semantic_similarity(vec_a: Mapping[str, Any], vec_b: Mapping[str, Any]) -> float:
    """Compute hybrid concept Jaccard + weighted cosine similarity in [0.0, 1.0]."""
    w_a: Mapping[str, float] = vec_a.get("weights") or {}
    w_b: Mapping[str, float] = vec_b.get("weights") or {}
    if not w_a or not w_b:
        return 0.0

    common_keys = set(w_a.keys()) & set(w_b.keys())
    dot = sum(float(w_a[k]) * float(w_b[k]) for k in common_keys)
    norm_a = math.sqrt(sum(float(v) ** 2 for v in w_a.values()))
    norm_b = math.sqrt(sum(float(v) ** 2 for v in w_b.values()))
    cosine = (dot / (norm_a * norm_b)) if (norm_a > 1e-12 and norm_b > 1e-12) else 0.0

    core_a = set(vec_a.get("core_concepts") or [])
    core_b = set(vec_b.get("core_concepts") or [])
    if core_a and core_b:
        jaccard_core = len(core_a & core_b) / len(core_a | core_b)
    else:
        jaccard_core = 0.0

    return max(0.0, min(1.0, 0.55 * cosine + 0.45 * jaccard_core))


# ---------------------------------------------------------------------------
# Invariant Conflict & Pairwise Logical Comparison
# ---------------------------------------------------------------------------

def detect_invariant_conflicts(text: str) -> List[Dict[str, Any]]:
    """Check whether an idea conflicts with registered MusicChain economic or system invariants."""
    conflicts: List[Dict[str, Any]] = []
    raw = (text or "").strip()
    if not raw:
        return conflicts

    for inv_id, inv in CORE_SYSTEM_INVARIANTS.items():
        for pattern in inv.get("conflict_patterns", []):
            if pattern.search(raw):
                conflicts.append(
                    {
                        "invariant_id": inv_id,
                        "domain": inv["domain"],
                        "title": inv["title"],
                        "principle": inv["principle"],
                        "conflict_explanation": (
                            f"Proposal conflicts with {inv['title']} ({inv_id}): {inv['principle']}"
                        ),
                    }
                )
                break
    return conflicts


def _detect_pairwise_contradiction(
    new_text: str,
    existing_text: str,
    new_sem: Mapping[str, Any],
    ex_sem: Mapping[str, Any],
) -> Tuple[bool, str]:
    """Detect logical contradiction between two ideas sharing a domain topic."""
    core_new = set(new_sem.get("core_concepts") or [])
    core_ex = set(ex_sem.get("core_concepts") or [])
    shared_core = core_new & core_ex
    if len(shared_core) < 2:
        return False, ""

    neg_new = set(new_sem.get("negations") or [])
    neg_ex = set(ex_sem.get("negations") or [])

    # Asymmetric negation on the same core subject
    asymmetric_neg = (neg_new ^ neg_ex) & {"no", "not", "never", "without", "disable", "remove", "abolish", "eliminate"}
    if asymmetric_neg:
        return (
            True,
            f"Opposing policy polarity ({', '.join(sorted(asymmetric_neg))}) on shared concepts: "
            f"{', '.join(sorted(shared_core))}.",
        )

    # Opposite quantifiers (e.g. "both users immediately" vs "only offerer on creation")
    n_low = normalize_idea_text(new_text)
    e_low = normalize_idea_text(existing_text)
    if ("both user" in n_low or "both parties" in n_low) and ("only offerer" in e_low or "until acceptance" in e_low):
        return (
            True,
            "Contradicts unilateral escrow deduction by requiring bilateral upfront deduction.",
        )
    if ("only" in n_low and "all" in e_low) or ("remove" in n_low and "introduce" in e_low):
        if len(shared_core) >= 2:
            return (
                True,
                f"Logical contradiction on scope/action for {', '.join(sorted(shared_core))}.",
            )
    return False, ""


@dataclass
class IdeaSubmissionResult:
    ok: bool
    idea_id: int
    workflow_status: str
    publication_status: str
    primary_classification: str
    confidence: float
    relationships: List[Dict[str, Any]] = field(default_factory=list)
    invariant_conflicts: List[Dict[str, Any]] = field(default_factory=list)
    version_number: int = 1
    proposed_revision_id: Optional[int] = None
    mission_eligible: bool = False
    explanation: str = ""
    analysis_status: str = "completed"
    comparison_report: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Guardian Idea Integrity Engine
# ---------------------------------------------------------------------------

class GuardianIdeaIntegrityEngine:
    """AI-assisted and deterministic Idea Integrity Engine for MusicChain Council.

    Separates AI classification from deterministic publication, moderation,
    and mission eligibility policy. Never executes economic mutations.
    """

    def __init__(
        self,
        *,
        ai_comparator: Optional[Callable[[str, List[Dict[str, Any]], List[Dict[str, Any]]], Dict[str, Any]]] = None,
        auto_publish_confidence: float = CONFIDENCE_AUTO_PUBLISH_THRESHOLD,
        duplicate_hide_confidence: float = CONFIDENCE_DUPLICATE_HIDE_THRESHOLD,
    ) -> None:
        self.ai_comparator = ai_comparator
        self.auto_publish_confidence = float(auto_publish_confidence)
        self.duplicate_hide_confidence = float(duplicate_hide_confidence)

    def submit_and_analyze_idea(
        self,
        session,
        *,
        user_id: int,
        idea_text: str,
        level_target: int = 1,
        title: str = "",
        category: str = "general",
        penta_dimension: Optional[str] = None,
        penta_field: Optional[str] = None,
    ) -> IdeaSubmissionResult:
        """Validate, persist, analyze, and classify a Council idea submission."""
        ensure_guardian_idea_tables(session)
        cleaned_text = (idea_text or "").strip()
        if not cleaned_text:
            raise ValueError("Idea text must not be empty.")

        norm_text = normalize_idea_text(cleaned_text)
        exact_hash = compute_exact_idea_hash(cleaned_text)
        sem_vec = extract_semantic_representation(cleaned_text)

        # 1. Load existing ideas BEFORE inserting the new row
        existing_ideas = (
            session.query(MusicChainLevelIdea, CouncilIdeaMetadata)
            .outerjoin(CouncilIdeaMetadata, CouncilIdeaMetadata.idea_id == MusicChainLevelIdea.id)
            .order_by(MusicChainLevelIdea.id.asc())
            .all()
        )

        # 2. ALWAYS persist the original submission first (Section 5.1 Fundamental Preservation Rule)
        idea_row = MusicChainLevelIdea(
            user_id=int(user_id),
            level_target=max(1, int(level_target or 1)),
            idea_text=cleaned_text,
            status="pending",
            created_at=_utcnow(),
        )
        session.add(idea_row)
        session.flush()

        meta_row = CouncilIdeaMetadata(
            idea_id=int(idea_row.id),
            author_id=int(user_id),
            title=(title or cleaned_text[:80]).strip()[:200],
            category=(category or "general").strip()[:64],
            penta_dimension=penta_dimension,
            penta_field=penta_field,
            workflow_status="Submitted",
            publication_status="hidden",
            normalized_text=norm_text,
            exact_hash=exact_hash,
            semantic_vector_json=sem_vec,
            current_version=1,
            primary_classification="PENDING",
            ai_confidence=0.0,
            mission_eligible=False,
        )
        session.add(meta_row)

        v1_row = CouncilIdeaVersion(
            idea_id=int(idea_row.id),
            previous_version_id=None,
            version_number=1,
            idea_text=cleaned_text,
            reason_for_change="Initial submission",
            author_id=int(user_id),
            status="active",
        )
        session.add(v1_row)
        session.flush()

        meta_row.workflow_status = "Integrity Check"
        idea_row.status = "integrity_check"
        _append_guardian_decision_audit(
            session, domain="council_idea", target_id=int(idea_row.id),
            action="idea.integrity_check_started", actor_user_id=int(user_id),
            actor_role="author", previous_state={"workflow_status": "Submitted"},
            new_state={"workflow_status": "Integrity Check", "publication_status": "hidden"},
            reason="Original submission and version 1 preserved before analysis.",
        )

        # 3. Check prompt-injection and UGC text safety
        is_injected, inj_cats = detect_prompt_injection(cleaned_text)
        is_safe, safety_cats = check_text_safety(cleaned_text, context="governance_idea")
        if is_injected or not is_safe:
            all_abuse_cats = inj_cats + [f"ugc:{c}" for c in safety_cats]
            meta_row.prompt_injection_flagged = bool(is_injected)
            meta_row.safety_categories_json = all_abuse_cats
            meta_row.primary_classification = "ABUSIVE_OR_INJECTION"
            meta_row.ai_confidence = 0.99
            meta_row.workflow_status = "Rejected" if not is_safe else "Under Review"
            meta_row.publication_status = "hidden"
            meta_row.mission_eligible = False
            idea_row.status = meta_row.workflow_status.lower().replace(" ", "_")

            from musicchain.security.security_engine_bridge import record_automated_content_block

            bridge_res = record_automated_content_block(
                session,
                user_id=int(user_id),
                context="governance_idea",
                categories=all_abuse_cats,
                source_path="/on_chain/governance",
            )
            report_payload = {
                "security_flags": all_abuse_cats,
                "cloud_signal": bridge_res.get("cloud_envelope"),
                "auto_sanction_issued": bool(bridge_res.get("auto_sanction_issued")),
            }
            explanation = (
                "Submission preserved in audit store but hidden from public Council feed: "
                f"flagged by Guardian security filter ({', '.join(all_abuse_cats)}). "
                "Untrusted instructions are never executed."
            )
            analysis = CouncilIdeaAnalysis(
                idea_id=int(idea_row.id),
                analysis_status="completed",
                primary_classification="ABUSIVE_OR_INJECTION",
                confidence=0.99,
                similarity_score=0.0,
                explanation=explanation,
                comparison_report_json=report_payload,
            )
            session.add(analysis)
            _append_guardian_decision_audit(
                session,
                domain="council_idea",
                target_id=int(idea_row.id),
                action="idea.security_flagged",
                actor_user_id=int(user_id),
                actor_role="guardian_security",
                previous_state={"workflow_status": "Integrity Check"},
                new_state={
                    "workflow_status": meta_row.workflow_status,
                    "publication_status": "hidden",
                    "flags": all_abuse_cats,
                    "cloud_signal": bridge_res.get("cloud_envelope"),
                },
                reason=explanation,
            )
            session.flush()
            return IdeaSubmissionResult(
                ok=True,
                idea_id=int(idea_row.id),
                workflow_status=meta_row.workflow_status,
                publication_status=meta_row.publication_status,
                primary_classification=meta_row.primary_classification,
                confidence=0.99,
                mission_eligible=False,
                explanation=explanation,
                comparison_report=report_payload,
            )

        # 4. Check core system/economic invariant conflicts (Section 5.6)
        invariant_conflicts = detect_invariant_conflicts(cleaned_text)

        # 5. Evaluate exact & semantic similarity against existing ideas
        exact_match_id: Optional[int] = None
        candidates: List[Dict[str, Any]] = []
        for ex_idea, ex_meta in existing_ideas:
            if int(ex_idea.id) == int(idea_row.id):
                continue
            ex_hash = (ex_meta.exact_hash if ex_meta else None) or compute_exact_idea_hash(ex_idea.idea_text)
            ex_sem = (
                ex_meta.semantic_vector_json
                if (ex_meta and ex_meta.semantic_vector_json)
                else extract_semantic_representation(ex_idea.idea_text)
            )
            sim = 1.0 if ex_hash == exact_hash else compute_semantic_similarity(sem_vec, ex_sem)
            if ex_hash == exact_hash and exact_match_id is None:
                exact_match_id = int(ex_idea.id)
            candidates.append(
                {
                    "idea_id": int(ex_idea.id),
                    "author_id": int(ex_idea.user_id),
                    "idea_text": ex_idea.idea_text,
                    "exact_match": ex_hash == exact_hash,
                    "similarity": round(float(sim), 4),
                    "semantic": ex_sem,
                }
            )

        candidates.sort(key=lambda c: (c["exact_match"], c["similarity"]), reverse=True)
        top_candidates = candidates[:5]

        # 6. Run AI reasoning comparator if configured (with safe failure handling!)
        ai_override: Optional[Dict[str, Any]] = None
        if self.ai_comparator is not None:
            try:
                ai_override = self.ai_comparator(
                    cleaned_text,
                    [
                        {
                            "idea_id": c["idea_id"],
                            "idea_text": c["idea_text"],
                            "similarity": c["similarity"],
                        }
                        for c in top_candidates
                    ],
                    invariant_conflicts,
                )
            except Exception as exc:
                # Section 5.3: "If the AI service is unavailable, preserve the idea and queue it for later analysis."
                meta_row.workflow_status = "Pending Analysis"
                meta_row.publication_status = "hidden"
                meta_row.primary_classification = "PENDING_ANALYSIS"
                meta_row.ai_confidence = 0.0
                meta_row.mission_eligible = False
                idea_row.status = "pending_analysis"
                explanation = (
                    f"Idea preserved and queued for deferred Guardian analysis (AI service unavailable: {exc})."
                )
                analysis = CouncilIdeaAnalysis(
                    idea_id=int(idea_row.id),
                    analysis_status="queued_retry",
                    primary_classification="PENDING_ANALYSIS",
                    confidence=0.0,
                    similarity_score=top_candidates[0]["similarity"] if top_candidates else 0.0,
                    explanation=explanation,
                    comparison_report_json={"queued_reason": str(exc)},
                    candidates_evaluated_json=[
                        {"idea_id": c["idea_id"], "similarity": c["similarity"]} for c in top_candidates
                    ],
                )
                session.add(analysis)
                _append_guardian_decision_audit(
                    session,
                    domain="council_idea",
                    target_id=int(idea_row.id),
                    action="idea.queued_for_analysis",
                    actor_user_id=int(user_id),
                    actor_role="guardian_engine",
                    previous_state={"workflow_status": "Integrity Check"},
                    new_state={"workflow_status": "Pending Analysis", "publication_status": "hidden"},
                    reason=explanation,
                )
                session.flush()
                return IdeaSubmissionResult(
                    ok=True,
                    idea_id=int(idea_row.id),
                    workflow_status="Pending Analysis",
                    publication_status="hidden",
                    primary_classification="PENDING_ANALYSIS",
                    confidence=0.0,
                    mission_eligible=False,
                    explanation=explanation,
                    analysis_status="queued_retry",
                )

        # 7. Synthesize relationships & classification
        relationships_created: List[CouncilIdeaRelationship] = []
        proposed_revision_id: Optional[int] = None
        primary_classification = "ORIGINAL"
        confidence = 0.90
        matched_idea_id: Optional[int] = None
        top_similarity = top_candidates[0]["similarity"] if top_candidates else 0.0
        explanations: List[str] = []
        comparison_report: Dict[str, Any] = {
            "invariant_conflicts": invariant_conflicts,
            "top_candidates": [
                {"idea_id": c["idea_id"], "similarity": c["similarity"], "exact_match": c["exact_match"]}
                for c in top_candidates
            ],
            "added_specifiers": [],
        }

        # 7a. Invariant conflicts (Section 5.6)
        if invariant_conflicts:
            meta_row.invariant_conflicts_json = invariant_conflicts
            primary_classification = "CONFLICTS_WITH"
            confidence = 0.95
            for inv in invariant_conflicts:
                explanations.append(inv["conflict_explanation"])
                rel_conflict = CouncilIdeaRelationship(
                    source_idea_id=int(idea_row.id),
                    target_idea_id=top_candidates[0]["idea_id"] if top_candidates and top_similarity >= 0.35 else None,
                    target_rule_id=inv["invariant_id"],
                    relationship_type="CONFLICTS_WITH",
                    confidence=0.95,
                    explanation=inv["conflict_explanation"],
                )
                rel_alt = CouncilIdeaRelationship(
                    source_idea_id=int(idea_row.id),
                    target_idea_id=top_candidates[0]["idea_id"] if top_candidates and top_similarity >= 0.35 else None,
                    target_rule_id=inv["invariant_id"],
                    relationship_type="ALTERNATIVE_TO",
                    confidence=0.88,
                    explanation=f"Proposes an alternative mechanism to {inv['title']} ({inv['invariant_id']}).",
                )
                session.add_all([rel_conflict, rel_alt])
                relationships_created.extend([rel_conflict, rel_alt])

        # 7b. Exact duplicate check
        if exact_match_id is not None:
            matched_idea_id = exact_match_id
            primary_classification = "DUPLICATE_OF"
            confidence = 1.0
            dup_exp = f"Exact normalized duplicate of existing Idea #{exact_match_id}."
            explanations.append(dup_exp)
            rel_dup = CouncilIdeaRelationship(
                source_idea_id=int(idea_row.id),
                target_idea_id=exact_match_id,
                relationship_type="DUPLICATE_OF",
                confidence=1.0,
                explanation=dup_exp,
            )
            session.add(rel_dup)
            relationships_created.append(rel_dup)

        # 7c. Semantic comparison against top candidates
        elif top_candidates:
            best = top_candidates[0]
            best_id = int(best["idea_id"])
            best_sim = float(best["similarity"])
            best_sem = best["semantic"]

            new_specs = set(sem_vec.get("specifiers") or [])
            ex_specs = set(best_sem.get("specifiers") or [])
            added_specs = sorted(new_specs - ex_specs)
            new_concepts = set(sem_vec.get("core_concepts") or [])
            ex_concepts = set(best_sem.get("core_concepts") or [])
            added_concepts = sorted(new_concepts - ex_concepts)
            shared_concepts = new_concepts & ex_concepts
            core_containment = (len(shared_concepts) / len(ex_concepts)) if ex_concepts else 0.0

            is_contradictory, contra_reason = _detect_pairwise_contradiction(
                cleaned_text,
                best["idea_text"],
                sem_vec,
                best_sem,
            )

            if is_contradictory:
                matched_idea_id = best_id
                if primary_classification == "ORIGINAL":
                    primary_classification = "CONFLICTS_WITH"
                confidence = max(confidence, 0.87)
                explanations.append(f"Conflicts with Idea #{best_id}: {contra_reason}")
                for r_type, r_conf, r_exp in (
                    ("CONFLICTS_WITH", 0.87, f"Contradicts Idea #{best_id}: {contra_reason}"),
                    ("ALTERNATIVE_TO", 0.82, f"Alternative proposal to Idea #{best_id}."),
                ):
                    rel = CouncilIdeaRelationship(
                        source_idea_id=int(idea_row.id),
                        target_idea_id=best_id,
                        relationship_type=r_type,
                        confidence=r_conf,
                        explanation=r_exp,
                    )
                    session.add(rel)
                    relationships_created.append(rel)

            elif (best_sim >= 0.35 or (core_containment >= 0.65 and len(shared_concepts) >= 2)) and (
                len(added_specs) >= 1
                or (len(added_concepts) >= 2 and len(cleaned_text) > len(best["idea_text"]) * 1.25)
            ):
                # Section 5.5: Improved / Refined / Extended idea
                matched_idea_id = best_id
                comparison_report["added_specifiers"] = added_specs
                comparison_report["added_concepts"] = added_concepts
                if primary_classification == "ORIGINAL":
                    primary_classification = "REFINES" if added_specs else "EXTENDS"
                confidence = round(min(0.96, max(0.78, best_sim + 0.15)), 4)

                refine_detail = (
                    f"Refines Idea #{best_id} by adding concrete qualification/safeguard logic: "
                    f"{', '.join(added_specs or added_concepts)}."
                )
                explanations.append(refine_detail)

                rel_ref = CouncilIdeaRelationship(
                    source_idea_id=int(idea_row.id),
                    target_idea_id=best_id,
                    relationship_type="REFINES",
                    confidence=confidence,
                    explanation=refine_detail,
                )
                session.add(rel_ref)
                relationships_created.append(rel_ref)

                if added_concepts:
                    ext_detail = f"Extends Idea #{best_id} with additional scope: {', '.join(added_concepts)}."
                    rel_ext = CouncilIdeaRelationship(
                        source_idea_id=int(idea_row.id),
                        target_idea_id=best_id,
                        relationship_type="EXTENDS",
                        confidence=round(max(0.75, confidence - 0.04), 4),
                        explanation=ext_detail,
                    )
                    session.add(rel_ext)
                    relationships_created.append(rel_ext)

                # Offer a versioned revision proposal on the target idea without auto-replacing it!
                latest_ver = (
                    session.query(CouncilIdeaVersion)
                    .filter(CouncilIdeaVersion.idea_id == best_id)
                    .order_by(CouncilIdeaVersion.version_number.desc())
                    .first()
                )
                next_ver_num = (int(latest_ver.version_number) + 1) if latest_ver else 2
                proposed_ver = CouncilIdeaVersion(
                    idea_id=best_id,
                    previous_version_id=int(latest_ver.id) if latest_ver else None,
                    source_revision_idea_id=int(idea_row.id),
                    version_number=next_ver_num,
                    idea_text=cleaned_text,
                    reason_for_change=refine_detail,
                    author_id=int(user_id),
                    status="proposed",
                )
                session.add(proposed_ver)
                session.flush()
                proposed_revision_id = int(proposed_ver.id)

            elif best_sim >= 0.58 and not added_specs:
                # Section 5.4: Semantic duplicate
                matched_idea_id = best_id
                primary_classification = "DUPLICATE_OF"
                confidence = round(min(0.98, best_sim + 0.22), 4)
                dup_exp = (
                    f"Semantic overlap (similarity={best_sim:.2f}, confidence={confidence:.2f}) "
                    f"with existing Idea #{best_id}: '{best['idea_text'][:120]}'."
                )
                explanations.append(dup_exp)
                rel_dup = CouncilIdeaRelationship(
                    source_idea_id=int(idea_row.id),
                    target_idea_id=best_id,
                    relationship_type="DUPLICATE_OF",
                    confidence=confidence,
                    explanation=dup_exp,
                )
                session.add(rel_dup)
                relationships_created.append(rel_dup)

        # 7d. Apply AI comparator structured output if provided
        if isinstance(ai_override, dict):
            if "confidence" in ai_override:
                confidence = float(ai_override["confidence"])
            if "primary_classification" in ai_override:
                primary_classification = str(ai_override["primary_classification"])
            if "explanation" in ai_override and ai_override["explanation"]:
                explanations.append(str(ai_override["explanation"]))
            for extra_rel in ai_override.get("relationships", []) or []:
                r_type = str(extra_rel.get("relationship_type") or "").upper()
                t_id = extra_rel.get("target_idea_id")
                if r_type in IDEA_RELATIONSHIP_TYPES:
                    already = any(
                        r.relationship_type == r_type and r.target_idea_id == t_id
                        for r in relationships_created
                    )
                    if not already:
                        rel_obj = CouncilIdeaRelationship(
                            source_idea_id=int(idea_row.id),
                            target_idea_id=int(t_id) if t_id is not None else None,
                            target_rule_id=extra_rel.get("target_rule_id"),
                            relationship_type=r_type,
                            confidence=float(extra_rel.get("confidence", confidence)),
                            explanation=str(extra_rel.get("explanation") or "AI relationship detection"),
                            detected_by="ai_reasoning_model",
                        )
                        session.add(rel_obj)
                        relationships_created.append(rel_obj)

        # 8. Deterministic publication, workflow, and mission-farming rules
        if confidence < self.auto_publish_confidence:
            workflow_status = "Under Review"
            publication_status = "hidden"
            mission_eligible = False
            explanations.append(
                f"Low classification confidence ({confidence:.2f} < {self.auto_publish_confidence:.2f}); "
                "routed to manual moderator review."
            )
        elif primary_classification == "DUPLICATE_OF":
            if confidence >= self.duplicate_hide_confidence:
                workflow_status = "Duplicate"
                publication_status = "hidden"
            else:
                workflow_status = "Under Review"
                publication_status = "hidden"
            mission_eligible = False
        elif primary_classification == "CONFLICTS_WITH" or invariant_conflicts:
            workflow_status = "Under Review"
            publication_status = "hidden"
            mission_eligible = False
            explanations.append("Requires Council/admin review before any rule or policy change.")
        elif primary_classification in ("REFINES", "EXTENDS"):
            workflow_status = "Proposed Revision" if proposed_revision_id else "Published"
            publication_status = "published"
            mission_eligible = True
        else:
            workflow_status = "Published"
            publication_status = "published"
            mission_eligible = True

        if not explanations:
            explanations.append("Original community idea verified by I3 Guardian Idea Integrity.")

        final_explanation = " ".join(explanations)
        meta_row.workflow_status = workflow_status
        meta_row.publication_status = publication_status
        meta_row.primary_classification = primary_classification
        meta_row.ai_confidence = confidence
        meta_row.mission_eligible = mission_eligible
        idea_row.status = workflow_status.lower().replace(" ", "_")

        from musicchain.security.security_engine_bridge import record_council_idea_guardian_signal

        cloud_signal = record_council_idea_guardian_signal(
            session,
            user_id=int(user_id),
            idea_id=int(idea_row.id),
            classification=primary_classification,
            invariant_conflicts_count=len(invariant_conflicts),
            confidence=confidence,
        )
        comparison_report["cloud_signal"] = cloud_signal

        analysis_row = CouncilIdeaAnalysis(
            idea_id=int(idea_row.id),
            engine_version=GUARDIAN_IDEA_ENGINE_VERSION,
            analysis_status="completed",
            primary_classification=primary_classification,
            confidence=confidence,
            matched_idea_id=matched_idea_id,
            similarity_score=top_similarity,
            explanation=final_explanation,
            comparison_report_json=comparison_report,
            candidates_evaluated_json=[
                {"idea_id": c["idea_id"], "similarity": c["similarity"]} for c in top_candidates
            ],
        )
        session.add(analysis_row)

        _append_guardian_decision_audit(
            session,
            domain="council_idea",
            target_id=int(idea_row.id),
            action="idea.analyzed",
            actor_user_id=int(user_id),
            actor_role="guardian_engine",
            previous_state={"workflow_status": "Integrity Check"},
            new_state={
                "workflow_status": workflow_status,
                "publication_status": publication_status,
                "primary_classification": primary_classification,
                "confidence": confidence,
                "mission_eligible": mission_eligible,
            },
            reason=final_explanation,
        )
        session.flush()

        return IdeaSubmissionResult(
            ok=True,
            idea_id=int(idea_row.id),
            workflow_status=workflow_status,
            publication_status=publication_status,
            primary_classification=primary_classification,
            confidence=confidence,
            relationships=[r.to_dict() for r in relationships_created],
            invariant_conflicts=invariant_conflicts,
            version_number=1,
            proposed_revision_id=proposed_revision_id,
            mission_eligible=mission_eligible,
            explanation=final_explanation,
            analysis_status="completed",
            comparison_report=comparison_report,
        )


# ---------------------------------------------------------------------------
# Versioned Revision Approval, Rollback, Appeal & AI Classification Correction
# ---------------------------------------------------------------------------

def approve_idea_revision(
    session,
    *,
    idea_id: int,
    version_id: int,
    approving_admin_id: int,
    reason_for_change: Optional[str] = None,
    affected_rules: Optional[List[str]] = None,
    test_evidence: str = "",
    effective_policy_version: str = "council-policy-v0.2",
) -> Tuple[bool, Dict[str, Any]]:
    """Approve a proposed revision while preserving prior versions and rollback capability."""
    ensure_guardian_idea_tables(session)
    idea = session.get(MusicChainLevelIdea, int(idea_id))
    version = session.get(CouncilIdeaVersion, int(version_id))
    if not idea or not version or int(version.idea_id) != int(idea_id):
        return False, {"error": "Idea or version not found."}

    meta = session.query(CouncilIdeaMetadata).filter_by(idea_id=int(idea_id)).with_for_update().populate_existing().first()
    if version.status != "proposed" or (meta and meta.workflow_status in ("Archived", "Rejected", "Superseded")):
        return False, {"error": "Only proposed revisions of active ideas can be approved."}

    now = _utcnow()
    # Mark previous active versions as superseded (never delete them!)
    active_versions = (
        session.query(CouncilIdeaVersion)
        .filter(
            CouncilIdeaVersion.idea_id == int(idea_id),
            CouncilIdeaVersion.id != int(version_id),
            CouncilIdeaVersion.status == "active",
        )
        .all()
    )
    prev_ver_nums = [v.version_number for v in active_versions]
    for prev_v in active_versions:
        prev_v.status = "superseded"

    version.status = "active"
    version.approved_by_id = int(approving_admin_id)
    version.approval_timestamp = now
    if reason_for_change:
        version.reason_for_change = reason_for_change
    if affected_rules is not None:
        version.affected_rules_json = list(affected_rules)
    if test_evidence:
        version.test_evidence = test_evidence
    if effective_policy_version:
        version.effective_policy_version = effective_policy_version

    # Update idea text and metadata version pointer while v1 stays in CouncilIdeaVersion
    previous_text = idea.idea_text
    idea.idea_text = version.idea_text
    idea.status = "approved"

    meta = (
        session.query(CouncilIdeaMetadata)
        .filter(CouncilIdeaMetadata.idea_id == int(idea_id))
        .first()
    )
    if meta:
        meta.current_version = int(version.version_number)
        meta.workflow_status = "Approved"
        meta.publication_status = "published"
        meta.normalized_text = normalize_idea_text(version.idea_text)
        meta.exact_hash = compute_exact_idea_hash(version.idea_text)
        meta.semantic_vector_json = extract_semantic_representation(version.idea_text)

    if version.source_revision_idea_id:
        rel_sup = CouncilIdeaRelationship(
            source_idea_id=int(version.source_revision_idea_id),
            target_idea_id=int(idea_id),
            relationship_type="SUPERSEDES",
            confidence=1.0,
            explanation=f"Approved revision v{version.version_number} supersedes previous version(s) {prev_ver_nums}.",
            detected_by=f"admin:{approving_admin_id}",
        )
        session.add(rel_sup)

    _append_guardian_decision_audit(
        session,
        domain="council_idea_version",
        target_id=int(idea_id),
        action="version.approved",
        actor_user_id=int(approving_admin_id),
        actor_role="council_admin",
        previous_state={"versions_superseded": prev_ver_nums, "previous_text": previous_text},
        new_state={
            "active_version": int(version.version_number),
            "version_id": int(version.id),
            "effective_policy_version": version.effective_policy_version,
        },
        reason=version.reason_for_change,
    )
    session.flush()
    return True, {
        "idea_id": int(idea_id),
        "active_version": int(version.version_number),
        "superseded_versions": prev_ver_nums,
        "version": version.to_dict(),
    }


def rollback_idea_version(
    session,
    *,
    idea_id: int,
    target_version_number: int,
    admin_id: int,
    reason: str,
) -> Tuple[bool, Dict[str, Any]]:
    """Roll back an idea to a previous preserved version without deleting history."""
    ensure_guardian_idea_tables(session)
    idea = session.get(MusicChainLevelIdea, int(idea_id))
    target_v = (
        session.query(CouncilIdeaVersion)
        .filter(
            CouncilIdeaVersion.idea_id == int(idea_id),
            CouncilIdeaVersion.version_number == int(target_version_number),
        )
        .first()
    )
    if not idea or not target_v:
        return False, {"error": "Target version not found."}

    meta = session.query(CouncilIdeaMetadata).filter_by(idea_id=int(idea_id)).with_for_update().populate_existing().first()
    if not isinstance(reason, str) or not reason.strip():
        return False, {"error": "A rollback reason is required."}
    if target_v.status in ("proposed", "rejected") or (meta and meta.workflow_status in ("Archived", "Rejected", "Superseded")):
        return False, {"error": "Rollback requires a previously active version and an active idea."}

    all_versions = (
        session.query(CouncilIdeaVersion)
        .filter(CouncilIdeaVersion.idea_id == int(idea_id))
        .all()
    )
    prev_active = [v.version_number for v in all_versions if v.status == "active"]
    for v in all_versions:
        if v.id == target_v.id:
            v.status = "active"
        elif v.status == "active":
            v.status = "rolled_back"

    idea.idea_text = target_v.idea_text
    meta = (
        session.query(CouncilIdeaMetadata)
        .filter(CouncilIdeaMetadata.idea_id == int(idea_id))
        .first()
    )
    if meta:
        meta.current_version = int(target_v.version_number)
        meta.normalized_text = normalize_idea_text(target_v.idea_text)
        meta.exact_hash = compute_exact_idea_hash(target_v.idea_text)
        meta.semantic_vector_json = extract_semantic_representation(target_v.idea_text)

    _append_guardian_decision_audit(
        session,
        domain="council_idea_version",
        target_id=int(idea_id),
        action="version.rolled_back",
        actor_user_id=int(admin_id),
        actor_role="council_admin",
        previous_state={"active_versions": prev_active},
        new_state={"restored_version": int(target_v.version_number)},
        reason=reason,
    )
    session.flush()
    return True, {
        "idea_id": int(idea_id),
        "restored_version": int(target_v.version_number),
        "idea_text": idea.idea_text,
    }


def correct_idea_classification(
    session,
    *,
    idea_id: int,
    moderator_id: int,
    new_workflow_status: str,
    new_publication_status: str,
    new_primary_classification: str,
    reason: str,
    mission_eligible: Optional[bool] = None,
    expected_workflow_status: Optional[str] = None,
) -> Tuple[bool, Dict[str, Any]]:
    """Correct an AI classification without deleting original submissions or analysis history."""
    # Validate before any database work; omission must never imply publication.
    fields = {
        "workflow_status": new_workflow_status,
        "publication_status": new_publication_status,
        "primary_classification": new_primary_classification,
        "reason": reason,
    }
    for name, value in fields.items():
        if not isinstance(value, str) or not value.strip():
            return False, {"error": f"Explicit non-empty {name} is required."}
    new_workflow_status = new_workflow_status.strip()
    new_publication_status = new_publication_status.strip()
    new_primary_classification = new_primary_classification.strip()
    reason = reason.strip()
    ensure_guardian_idea_tables(session)
    if new_workflow_status not in IDEA_WORKFLOW_STATES:
        return False, {"error": f"Invalid workflow_status: {new_workflow_status}"}
    if new_publication_status not in IDEA_PUBLICATION_STATES:
        return False, {"error": f"Invalid publication_status: {new_publication_status}"}

    idea = session.get(MusicChainLevelIdea, int(idea_id))
    meta = (
        session.query(CouncilIdeaMetadata)
        .filter(CouncilIdeaMetadata.idea_id == int(idea_id))
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not idea or not meta:
        return False, {"error": "Idea metadata not found."}

    if expected_workflow_status is not None and meta.workflow_status != expected_workflow_status:
        return False, {"error": "Idea changed; reload before deciding.", "conflict": True}
    if new_workflow_status not in idea_decision_actions(meta.workflow_status):
        return False, {"error": f"Transition {meta.workflow_status} → {new_workflow_status} is not allowed."}
    required_publication = "published" if new_workflow_status == "Published" else "hidden"
    if new_publication_status != required_publication:
        return False, {"error": "Publication status does not match the lifecycle decision."}
    if mission_eligible is True and new_publication_status != "published":
        return False, {"error": "Hidden ideas cannot gain mission eligibility."}

    prev_state = {
        "workflow_status": meta.workflow_status,
        "publication_status": meta.publication_status,
        "primary_classification": meta.primary_classification,
        "mission_eligible": bool(meta.mission_eligible),
    }

    meta.workflow_status = new_workflow_status
    meta.publication_status = new_publication_status
    meta.primary_classification = new_primary_classification
    if new_workflow_status == "Archived":
        pass  # Preserve previously earned mission progress.
    elif mission_eligible is not None:
        meta.mission_eligible = bool(mission_eligible)
    else:
        meta.mission_eligible = new_publication_status == "published" and new_workflow_status not in (
            "Duplicate",
            "Rejected",
        )
    idea.status = new_workflow_status.lower().replace(" ", "_")

    override_analysis = CouncilIdeaAnalysis(
        idea_id=int(idea_id),
        engine_version=f"{GUARDIAN_IDEA_ENGINE_VERSION}:moderator_override",
        analysis_status="manual_override",
        primary_classification=new_primary_classification,
        confidence=1.0,
        explanation=f"Moderator #{moderator_id} classification correction: {reason}",
    )
    session.add(override_analysis)

    new_state = {
        "workflow_status": meta.workflow_status,
        "publication_status": meta.publication_status,
        "primary_classification": meta.primary_classification,
        "mission_eligible": bool(meta.mission_eligible),
    }
    _append_guardian_decision_audit(
        session,
        domain="council_idea",
        target_id=int(idea_id),
        action="idea.classification_corrected",
        actor_user_id=int(moderator_id),
        actor_role="moderator",
        previous_state=prev_state,
        new_state=new_state,
        reason=reason,
    )
    session.flush()
    return True, {"idea_id": int(idea_id), **new_state}


def submit_idea_appeal(
    session,
    *,
    idea_id: int,
    user_id: int,
    appeal_reason: str,
) -> Tuple[bool, Dict[str, Any]]:
    """Allow an author to request review/appeal of a duplicate or hidden classification."""
    ensure_guardian_idea_tables(session)
    meta = (
        session.query(CouncilIdeaMetadata)
        .filter(CouncilIdeaMetadata.idea_id == int(idea_id))
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not meta or int(meta.author_id) != int(user_id):
        return False, {"error": "Idea not found or unauthorized."}

    if meta.workflow_status not in ("Duplicate", "Rejected", "Pending Analysis"):
        return False, {"error": "This lifecycle state cannot be appealed."}
    if not isinstance(appeal_reason, str) or not appeal_reason.strip():
        return False, {"error": "An appeal reason is required."}
    prev_status = meta.workflow_status
    meta.workflow_status = "Under Review"
    meta.publication_status = "hidden"
    idea = session.get(MusicChainLevelIdea, int(idea_id))
    idea.status = "under_review"
    _append_guardian_decision_audit(
        session,
        domain="council_idea",
        target_id=int(idea_id),
        action="idea.appeal_submitted",
        actor_user_id=int(user_id),
        actor_role="author",
        previous_state={"workflow_status": prev_status},
        new_state={"workflow_status": "Under Review"},
        reason=(appeal_reason or "Author requested classification review")[:500],
    )
    session.flush()
    return True, {"idea_id": int(idea_id), "workflow_status": "Under Review"}


def query_visible_council_ideas(
    session,
    *,
    viewer_user_id: Optional[int] = None,
    viewer_is_admin: bool = False,
    limit: int = 50,
) -> Dict[str, List[Dict[str, Any]]]:
    """Return public published ideas and (separately) viewer's own / moderator review ideas.

    Enforces Section 5.1 & Section 10 privacy rule:
    Private duplicate or flagged submissions of other users are NEVER exposed
    in the public feed or to unauthorized users.
    """
    ensure_guardian_idea_tables(session)
    rows = (
        session.query(MusicChainLevelIdea, CouncilIdeaMetadata)
        .outerjoin(CouncilIdeaMetadata, CouncilIdeaMetadata.idea_id == MusicChainLevelIdea.id)
        .order_by(MusicChainLevelIdea.created_at.desc(), MusicChainLevelIdea.id.desc())
        .limit(max(1, int(limit) * 3))
        .all()
    )

    idea_ids = [int(r[0].id) for r in rows]
    rels_by_source: Dict[int, List[Dict[str, Any]]] = {}
    if idea_ids:
        for rel in (
            session.query(CouncilIdeaRelationship)
            .filter(CouncilIdeaRelationship.source_idea_id.in_(idea_ids))
            .all()
        ):
            rels_by_source.setdefault(int(rel.source_idea_id), []).append(rel.to_dict())

    public_feed: List[Dict[str, Any]] = []
    author_private: List[Dict[str, Any]] = []
    moderator_queue: List[Dict[str, Any]] = []

    for idea, meta in rows:
        # Legacy ideas created before CouncilIdeaMetadata exist are treated as published
        is_legacy = meta is None
        pub_status = "published" if is_legacy else meta.publication_status
        wf_status = "Published" if is_legacy else meta.workflow_status
        classification = "ORIGINAL" if is_legacy else meta.primary_classification
        ver_num = 1 if is_legacy else int(meta.current_version or 1)
        conf = 1.0 if is_legacy else float(meta.ai_confidence or 1.0)

        entry = {
            "id": int(idea.id),
            "user_id": int(idea.user_id),
            "level_target": int(idea.level_target or 1),
            "idea_text": idea.idea_text,
            "created_at": idea.created_at,
            "workflow_status": wf_status,
            "publication_status": pub_status,
            "primary_classification": classification,
            "current_version": ver_num,
            "ai_confidence": round(conf, 4),
            "relationships": rels_by_source.get(int(idea.id), []),
            "invariant_conflicts": list((meta.invariant_conflicts_json if meta else []) or []),
        }

        if pub_status == "published":
            if len(public_feed) < limit:
                public_feed.append(entry)
        else:
            if viewer_user_id is not None and int(idea.user_id) == int(viewer_user_id):
                author_private.append(entry)
            if viewer_is_admin:
                moderator_queue.append(entry)

    return {
        "public_ideas": public_feed,
        "author_hidden_ideas": author_private,
        "moderator_review_queue": moderator_queue if viewer_is_admin else [],
    }


def count_mission_qualified_ideas(session, *, baseline_floor: int = 0) -> int:
    """Count ideas eligible for 'Collect Community Ideas' mission without duplicate farming.

    Never drops below `baseline_floor` or legacy non-metadata idea count so existing
    mission progress is never reset.
    """
    ensure_guardian_idea_tables(session)
    rows = (
        session.query(MusicChainLevelIdea, CouncilIdeaMetadata)
        .outerjoin(CouncilIdeaMetadata, CouncilIdeaMetadata.idea_id == MusicChainLevelIdea.id)
        .all()
    )
    qualified = 0
    seen_author_hashes: Set[Tuple[int, str]] = set()
    for idea, meta in rows:
        if meta is None:
            # Legacy idea before Guardian Idea Integrity — always preserve its count!
            qualified += 1
            continue
        if not meta.mission_eligible:
            continue
        key = (int(idea.user_id), str(meta.exact_hash))
        if key in seen_author_hashes:
            continue
        seen_author_hashes.add(key)
        qualified += 1
    return max(int(baseline_floor), qualified)
