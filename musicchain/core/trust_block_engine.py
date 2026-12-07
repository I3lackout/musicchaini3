"""
TrustBlock protocol — append-only trust events → derived score → eligibility.

Phase 1+2: schema, append API, category-capped score, EligibilityEngine levels 0–2.
Admins never mutate the score directly — they append TrustBlocks.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

# Category soft-caps (display score sums to max 100)
CATEGORY_CAPS: Dict[str, float] = {
    "identity": 20.0,
    "activity": 20.0,
    "creator": 15.0,
    "economy": 15.0,
    "community": 15.0,
    "security": 15.0,
}

CATEGORY_ALIASES = {
    "identity": "identity",
    "activity": "activity",
    "creator": "creator",
    "economy": "economy",
    "community": "community",
    "security": "security",
    # Friendly aliases from the product brief
    "reputation": "community",
}

# Genesis / bootstrap event types (idempotent via group_key)
BOOTSTRAP_GROUP = "trust_bootstrap_v1"

ELIGIBILITY_LEVELS = (
    {
        "level": 0,
        "key": "observer",
        "label": "Observer",
        "min_score": 0.0,
        "max_score": 24.999,
    },
    {
        "level": 1,
        "key": "contributor",
        "label": "Contributor",
        "min_score": 25.0,
        "max_score": 49.999,
    },
    {
        "level": 2,
        "key": "verified_creator",
        "label": "Verified Creator",
        "min_score": 50.0,
        "max_score": 69.999,
    },
    {
        "level": 3,
        "key": "trusted_artist",
        "label": "Trusted Artist",
        "min_score": 70.0,
        "max_score": 89.999,
    },
    {
        "level": 4,
        "key": "core_creator",
        "label": "Core Creator",
        "min_score": 90.0,
        "max_score": 100.0,
    },
)


@dataclass(frozen=True)
class EligibilityResult:
    trust_score: float
    level: int
    level_key: str
    level_label: str
    can_upload: bool
    public_release: bool
    draft_only: bool
    daily_upload_limit: Optional[int]
    livestream: bool
    monetization: bool
    verified_badge: bool
    risk_level: str
    category_scores: Dict[str, float]
    block_count: int
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _normalize_category(category: str) -> str:
    key = (category or "activity").strip().lower()
    return CATEGORY_ALIASES.get(key, "activity")


def _level_for_score(score: float) -> Dict[str, Any]:
    s = max(0.0, min(100.0, float(score)))
    for idx, tier in enumerate(ELIGIBILITY_LEVELS):
        next_min = (
            ELIGIBILITY_LEVELS[idx + 1]["min_score"]
            if idx + 1 < len(ELIGIBILITY_LEVELS)
            else None
        )
        if next_min is None or s < next_min:
            return tier
    return ELIGIBILITY_LEVELS[-1]


def _risk_for_score(score: float) -> str:
    if score >= 70:
        return "LOW"
    if score >= 50:
        return "MODERATE"
    if score >= 25:
        return "ELEVATED"
    return "HIGH"


def compute_category_scores(blocks: Sequence[Any]) -> Dict[str, float]:
    deltas: Dict[str, List[float]] = {k: [] for k in CATEGORY_CAPS}
    for block in blocks:
        cat = _normalize_category(getattr(block, "category", None) or "activity")
        deltas[cat].append(float(getattr(block, "score_delta", 0.0) or 0.0))
    capped = {
        cat: max(0.0, min(CATEGORY_CAPS[cat], math.fsum(values)))
        for cat, values in deltas.items()
    }
    return capped


def derive_trust_score(blocks: Sequence[Any]) -> float:
    capped = compute_category_scores(blocks)
    return round(sum(capped.values()), 4)


def _hash_trust_block(
    *,
    user_id: int,
    block_index: int,
    event_type: str,
    category: str,
    score_delta: float,
    reason: str,
    group_key: Optional[str],
    created_at: datetime,
    previous_hash: Optional[str],
    metadata: Optional[Dict[str, Any]],
) -> str:
    payload = {
        "user_id": int(user_id),
        "block_index": int(block_index),
        "event_type": event_type,
        "category": category,
        "score_delta": round(float(score_delta), 6),
        "reason": reason or "",
        "group_key": group_key or "",
        "created_at": created_at.isoformat(),
        "previous_hash": previous_hash or "",
        "metadata": metadata or {},
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def append_trust_block(
    session,
    user_id: int,
    *,
    event_type: str,
    score_delta: float,
    reason: str,
    category: str = "activity",
    group_key: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    commit: bool = False,
) -> Any:
    """
    Append an immutable TrustBlock. If group_key already exists for this user,
    return the existing row (idempotent bootstrap / dedup).
    """
    from blockchain_models import UserTrustBlock

    uid = int(user_id)
    cat = _normalize_category(category)
    etype = (event_type or "GENERIC").strip().upper()[:64]
    gk = (group_key or "").strip()[:128] or None

    if gk:
        existing = (
            UserTrustBlock.query.filter_by(user_id=uid, group_key=gk)
            .order_by(UserTrustBlock.block_index.desc())
            .first()
        )
        if existing is not None:
            return existing

    prev = (
        session.query(UserTrustBlock)
        .filter_by(user_id=uid)
        .order_by(UserTrustBlock.block_index.desc())
        .with_for_update()
        .first()
    )
    next_index = int(prev.block_index) + 1 if prev else 0
    previous_hash = prev.block_hash if prev else None
    now = _utcnow()
    delta = float(score_delta)
    meta = dict(metadata or {})

    block = UserTrustBlock(
        user_id=uid,
        block_index=next_index,
        event_type=etype,
        category=cat,
        score_delta=delta,
        reason=(reason or "")[:512],
        group_key=gk,
        event_metadata=meta,
        previous_hash=previous_hash,
        created_at=now,
    )
    block.block_hash = _hash_trust_block(
        user_id=uid,
        block_index=next_index,
        event_type=etype,
        category=cat,
        score_delta=delta,
        reason=block.reason,
        group_key=gk,
        created_at=now,
        previous_hash=previous_hash,
        metadata=meta,
    )
    session.add(block)
    try:
        session.flush()
    except Exception:
        logger.warning("trust block flush failed user=%s type=%s", uid, etype, exc_info=True)
        raise

    if commit:
        session.commit()
    return block


def list_trust_blocks(user_id: int, *, limit: Optional[int] = 500) -> List[Any]:
    from blockchain_models import UserTrustBlock

    q = UserTrustBlock.query.filter_by(user_id=int(user_id)).order_by(
        UserTrustBlock.block_index.asc()
    )
    if limit:
        q = q.limit(int(limit))
    return list(q.all())


def verify_trust_chain(user_id: int, *, limit: Optional[int] = None) -> Dict[str, Any]:
    """
    Recompute every TrustBlock hash and check previous_hash linkage.

    Returns an honest audit result — never silently reports ok on empty failures.
    """
    uid = int(user_id)
    # Full chain by default (cap at 10k for safety)
    blocks = list_trust_blocks(uid, limit=int(limit) if limit else 10000)
    issues: List[Dict[str, Any]] = []
    checked = 0

    for i, block in enumerate(blocks):
        checked += 1
        expected_index = i
        actual_index = int(getattr(block, "block_index", -1))
        if actual_index != expected_index:
            # Allow non-dense indices if chain is still ordered — flag gaps
            if i > 0:
                prev_idx = int(getattr(blocks[i - 1], "block_index", -1))
                if actual_index != prev_idx + 1:
                    issues.append(
                        {
                            "block_index": actual_index,
                            "kind": "index_gap",
                            "detail": f"Expected index {prev_idx + 1}, found {actual_index}",
                        }
                    )

        expected_prev = getattr(blocks[i - 1], "block_hash", None) if i > 0 else None
        stored_prev = getattr(block, "previous_hash", None) or None
        if (expected_prev or None) != (stored_prev or None):
            issues.append(
                {
                    "block_index": actual_index,
                    "kind": "link_break",
                    "detail": "previous_hash does not match prior block_hash",
                    "expected_previous": (expected_prev or "")[:16] or None,
                    "stored_previous": (stored_prev or "")[:16] or None,
                }
            )

        created = getattr(block, "created_at", None)
        if created is None:
            issues.append(
                {
                    "block_index": actual_index,
                    "kind": "missing_timestamp",
                    "detail": "created_at is required for hash recomputation",
                }
            )
            continue

        recomputed = _hash_trust_block(
            user_id=uid,
            block_index=actual_index,
            event_type=str(getattr(block, "event_type", "") or ""),
            category=_normalize_category(str(getattr(block, "category", "activity") or "activity")),
            score_delta=float(getattr(block, "score_delta", 0) or 0),
            reason=str(getattr(block, "reason", "") or ""),
            group_key=getattr(block, "group_key", None),
            created_at=created,
            previous_hash=stored_prev,
            metadata=dict(getattr(block, "event_metadata", None) or {}),
        )
        stored_hash = getattr(block, "block_hash", None) or ""
        if recomputed != stored_hash:
            issues.append(
                {
                    "block_index": actual_index,
                    "kind": "content_hash_mismatch",
                    "detail": "Stored block_hash does not match recomputed SHA-256",
                    "stored": stored_hash[:16] if stored_hash else None,
                    "recomputed": recomputed[:16],
                    "event_type": getattr(block, "event_type", None),
                }
            )

    ok = len(issues) == 0
    return {
        "ok": ok,
        "user_id": uid,
        "block_count": len(blocks),
        "checked": checked,
        "issue_count": len(issues),
        "issues": issues[:50],  # cap payload
        "issues_truncated": max(0, len(issues) - 50),
        "message": (
            "Trust chain intact"
            if ok
            else f"Trust chain has {len(issues)} integrity issue(s)"
        ),
    }


def bootstrap_trust_blocks_if_needed(session, user) -> int:
    """
    Seed baseline TrustBlocks for users with an empty ledger so existing
    members are not stuck at Level 0 on day one. Idempotent via group_key.
    """
    from blockchain_models import Track, UserTrustBlock, _tier_name_for_membership

    uid = int(user.id)
    if UserTrustBlock.query.filter_by(user_id=uid).limit(1).first() is not None:
        return 0

    queued = 0

    def _add(event_type: str, delta: float, reason: str, category: str, suffix: str) -> None:
        nonlocal queued
        append_trust_block(
            session,
            uid,
            event_type=event_type,
            score_delta=delta,
            reason=reason,
            category=category,
            group_key=f"{BOOTSTRAP_GROUP}:{suffix}",
            metadata={"source": "bootstrap"},
            commit=False,
        )
        queued += 1

    _add(
        "ACCOUNT_CREATED",
        4.0,
        "Account registered on MusicChain i3",
        "identity",
        "account",
    )

    email_ok = bool(getattr(user, "email_verified", False) or getattr(user, "is_verified", False))
    if email_ok:
        _add(
            "EMAIL_VERIFIED",
            8.0,
            "Verified email on file",
            "identity",
            "email",
        )

    created = getattr(user, "created_at", None)
    if created:
        try:
            age_days = max(0, (_utcnow() - created.replace(tzinfo=None)).days)
        except Exception:
            age_days = 0
        # Up to +8 for longevity (≈ 180 days)
        longevity = min(8.0, round(age_days / 22.5, 2))
        if longevity > 0:
            _add(
                "ACCOUNT_AGE",
                longevity,
                f"Account age {age_days} days",
                "identity",
                "age",
            )

    uploads = int(getattr(user, "total_uploads", 0) or 0)
    if uploads <= 0:
        try:
            uploads = (
                Track.query.filter_by(user_id=uid)
                .filter(Track.is_deleted == False)  # noqa: E712
                .count()
            )
        except Exception:
            uploads = 0
    if uploads > 0:
        creator_pts = min(12.0, 3.0 + uploads * 0.5)
        _add(
            "UPLOAD_HISTORY",
            creator_pts,
            f"Prior uploads on record ({uploads})",
            "creator",
            "uploads",
        )

    listens = int(
        getattr(user, "user_total_given_listenings", 0)
        or getattr(user, "total_playtime_combined", 0)
        or 0
    )
    playtime = float(getattr(user, "user_total_given_playtime", 0) or 0)
    activity_pts = 0.0
    if listens > 0 or playtime > 0:
        activity_pts = min(15.0, 2.0 + min(listens, 200) * 0.04 + min(playtime / 3600.0, 20) * 0.3)
        _add(
            "LISTENING_HISTORY",
            round(activity_pts, 2),
            "Verified listening / playtime history",
            "activity",
            "listening",
        )

    # Mild positive security baseline for non-banned accounts
    state = None
    try:
        profile = getattr(user, "i3_profile", None)
        state = getattr(profile, "state", None) if profile else None
    except Exception:
        state = None
    if state != "blackout":
        _add(
            "SECURITY_BASELINE",
            5.0,
            "No active blackout / clean security baseline",
            "security",
            "baseline",
        )

    badge = _tier_name_for_membership(getattr(user, "badge", None))
    economy_pts = {
        "Iron": 2.0,
        "Bronze": 4.0,
        "Silver": 6.0,
        "Gold": 8.0,
        "Platinum": 10.0,
        "Emerald": 12.0,
        "Diamond": 13.0,
        "Saphir": 13.5,
        "Pearl": 14.0,
    }.get(badge, 2.0)
    _add(
        "MEMBERSHIP_TIER",
        economy_pts,
        f"Membership tier {badge}",
        "economy",
        "tier",
    )

    return queued


def evaluate_eligibility(user, *, session=None, bootstrap: bool = True) -> EligibilityResult:
    """Derive trust score + upload eligibility for a user."""
    from extensions import db

    sess = session or db.session
    uid = int(user.id)

    # Admins / staff bypass protocol gate for operations
    if getattr(user, "is_admin", False) or getattr(user, "is_superadmin", False):
        return EligibilityResult(
            trust_score=100.0,
            level=4,
            level_key="core_creator",
            level_label="Core Creator",
            can_upload=True,
            public_release=True,
            draft_only=False,
            daily_upload_limit=None,
            livestream=True,
            monetization=True,
            verified_badge=True,
            risk_level="LOW",
            category_scores={k: CATEGORY_CAPS[k] for k in CATEGORY_CAPS},
            block_count=0,
            reason="Admin bypass",
        )

    if bootstrap:
        try:
            n = bootstrap_trust_blocks_if_needed(sess, user)
            if n:
                sess.commit()
        except Exception:
            sess.rollback()
            logger.warning("trust bootstrap failed user=%s", uid, exc_info=True)

    blocks = list_trust_blocks(uid, limit=None)
    score = derive_trust_score(blocks)
    cats = compute_category_scores(blocks)
    tier = _level_for_score(score)
    level = int(tier["level"])

    can_upload = level >= 1
    public_release = level >= 2
    draft_only = level == 1
    # Level 1: 1/day draft; Level 2+: membership quota only (no trust daily cap)
    daily_limit = 1 if level == 1 else (0 if level == 0 else None)

    if level == 0:
        reason = "Trust score below Contributor threshold — explore MusicChain to earn Upload Eligibility."
    elif level == 1:
        reason = "Contributor: draft upload allowed (1 track, not publicly listed)."
    elif level == 2:
        reason = "Verified Creator: public releases allowed."
    else:
        reason = f"{tier['label']}: elevated creator permissions unlocked."

    return EligibilityResult(
        trust_score=score,
        level=level,
        level_key=str(tier["key"]),
        level_label=str(tier["label"]),
        can_upload=can_upload,
        public_release=public_release,
        draft_only=draft_only,
        daily_upload_limit=daily_limit,
        livestream=level >= 3,
        monetization=level >= 3,
        verified_badge=level >= 4,
        risk_level=_risk_for_score(score),
        category_scores={k: round(v, 4) for k, v in cats.items()},
        block_count=len(blocks),
        reason=reason,
    )


def trust_ledger_summary(user) -> Dict[str, Any]:
    """Public-facing Trust Ledger snapshot for profile / UI."""
    result = evaluate_eligibility(user, bootstrap=True)
    blocks = list_trust_blocks(int(user.id), limit=None)
    positive = sum(1 for b in blocks if float(getattr(b, "score_delta", 0) or 0) > 0)
    negative = sum(1 for b in blocks if float(getattr(b, "score_delta", 0) or 0) < 0)
    last = blocks[-1] if blocks else None
    recent = []
    for b in blocks[-12:]:
        recent.append(
            {
                "block_index": getattr(b, "block_index", None),
                "event_type": getattr(b, "event_type", None),
                "category": getattr(b, "category", None),
                "score_delta": round(float(getattr(b, "score_delta", 0) or 0), 4),
                "reason": getattr(b, "reason", None),
                "created_at": b.created_at.isoformat() if getattr(b, "created_at", None) else None,
                "block_hash": (getattr(b, "block_hash", None) or "")[:16] or None,
            }
        )
    return {
        "trust_score": result.trust_score,
        "trust_score_max": 100.0,
        "risk_level": result.risk_level,
        "upload_eligibility": (
            "Approved"
            if result.public_release
            else ("Draft only" if result.can_upload else "Denied")
        ),
        "level": result.level,
        "level_label": result.level_label,
        "level_key": result.level_key,
        "trust_blocks": len(blocks),
        "positive_events": positive,
        "negative_events": negative,
        "last_trust_update": last.created_at.isoformat() if last and last.created_at else None,
        "category_scores": result.category_scores,
        "eligibility": result.to_dict(),
        "recent_blocks": recent,
        "verified_badge": result.verified_badge,
        "livestream": result.livestream,
        "monetization": result.monetization,
    }
