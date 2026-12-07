"""I3 Guardian — Trust & Enforcement V1.

Time-limited, scope-specific enforcement with proportional escalation,
automatic server-time release, moderation audit log, admin review & appeals,
no automatic balance confiscation, and anti-evasion across Account Fusion.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from extensions import db

VALID_GUARDIAN_SCOPES = (
    "trading",
    "referral",
    "rewards",
    "social",
    "upload",
    "live",
    "account",
    "governance",
)

SEVERITY_LADDER = ("warning", "cooldown", "scope_restriction", "account_hold")
SEVERE_SEVERITIES = {"account_hold"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class GuardianSanction(db.Model):
    """Time-limited, scope-specific enforcement sanction."""

    __tablename__ = "i3_guardian_sanctions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    scope = db.Column(db.String(32), nullable=False, index=True)
    severity = db.Column(db.String(32), nullable=False, default="cooldown")
    status = db.Column(db.String(24), nullable=False, default="active", index=True)  # active|expired|lifted
    reason = db.Column(db.String(255), nullable=False)
    source = db.Column(db.String(32), nullable=False, default="admin_review")  # automated_signal|admin_review
    issued_by_admin_id = db.Column(db.Integer, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)


class GuardianAppeal(db.Model):
    """User appeal against an active GuardianSanction."""

    __tablename__ = "i3_guardian_appeals"

    id = db.Column(db.Integer, primary_key=True)
    sanction_id = db.Column(db.Integer, nullable=False, index=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="pending")  # pending|approved|rejected
    reviewed_by_admin_id = db.Column(db.Integer, nullable=True)
    review_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)


class GuardianAuditLog(db.Model):
    """Immutable moderation & enforcement audit log (no balance confiscation)."""

    __tablename__ = "i3_guardian_audit_log"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    sanction_id = db.Column(db.Integer, nullable=True, index=True)
    action = db.Column(db.String(64), nullable=False)
    actor_id = db.Column(db.Integer, nullable=True)
    details_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)


@dataclass
class EnforcementDecision:
    allowed: bool
    scope: str
    reason: str = ""
    sanction_id: Optional[int] = None
    severity: Optional[str] = None
    expires_at: Optional[datetime] = None


def _next_escalated_severity(prior_count: int, requested: str) -> str:
    req_idx = SEVERITY_LADDER.index(requested) if requested in SEVERITY_LADDER else 0
    prior_idx = min(len(SEVERITY_LADDER) - 1, max(0, prior_count))
    return SEVERITY_LADDER[max(req_idx, prior_idx)]


def enforce_guardian_or_fail_closed(session, *, user_id: int, scope: str) -> EnforcementDecision:
    """Enforce Guardian sanctions fail-closed: any DB/verification error blocks the action."""
    try:
        return check_guardian_enforcement(session, user_id=int(user_id), scope=scope)
    except Exception:
        return EnforcementDecision(
            allowed=False,
            scope=scope,
            reason="I3 Guardian verification unavailable (fail-closed).",
        )


def issue_guardian_sanction(
    session,
    *,
    user_id: int,
    scope: str,
    reason: str,
    duration_seconds: Optional[int] = 3600,
    severity: str = "cooldown",
    source: str = "admin_review",
    admin_id: Optional[int] = None,
) -> tuple[bool, dict]:
    """Issue a proportional, time-limited sanction.

    Severe sanctions (`account_hold`) cannot be triggered solely by automated
    suspicion signals — they require explicit `admin_review` with `admin_id`.
    Never confiscates or modifies user balances.
    """
    cleaned_scope = (scope or "").strip().lower()
    if cleaned_scope not in VALID_GUARDIAN_SCOPES:
        return False, {"error": f"Invalid Guardian scope: {scope}"}

    if severity not in SEVERITY_LADDER:
        return False, {"error": f"Invalid severity: {severity}"}

    if severity in SEVERE_SEVERITIES and (source != "admin_review" or not admin_id):
        return False, {
            "error": "Severe sanctions cannot be triggered solely by automated indicators; admin review required."
        }

    prior_count = (
        session.query(GuardianSanction)
        .filter(GuardianSanction.user_id == int(user_id), GuardianSanction.scope == cleaned_scope)
        .count()
    )
    resolved_severity = _next_escalated_severity(prior_count, severity)
    if resolved_severity in SEVERE_SEVERITIES and (source != "admin_review" or not admin_id):
        resolved_severity = "scope_restriction"

    if duration_seconds is None and (source != "admin_review" or not admin_id):
        return False, {"error": "Permanent sanctions require admin review."}

    now = _utcnow()
    expires_at = (
        now + timedelta(seconds=max(1, int(duration_seconds)))
        if duration_seconds is not None
        else None
    )

    sanction = GuardianSanction(
        user_id=int(user_id),
        scope=cleaned_scope,
        severity=resolved_severity,
        status="active",
        reason=(reason or "Policy enforcement")[:255],
        source=source[:32],
        issued_by_admin_id=int(admin_id) if admin_id else None,
        expires_at=expires_at,
    )
    session.add(sanction)
    session.flush()

    session.add(
        GuardianAuditLog(
            user_id=int(user_id),
            sanction_id=int(sanction.id),
            action="sanction.issued",
            actor_id=int(admin_id) if admin_id else None,
            details_json={
                "scope": cleaned_scope,
                "severity": resolved_severity,
                "source": source,
                "expires_at": expires_at.isoformat() if expires_at else None,
                "balance_confiscated": False,
            },
        )
    )
    session.flush()
    return True, {
        "sanction_id": int(sanction.id),
        "scope": cleaned_scope,
        "severity": resolved_severity,
        "expires_at": expires_at.isoformat() if expires_at else None,
    }


def check_guardian_enforcement(session, *, user_id: int, scope: str) -> EnforcementDecision:
    """Server-side enforcement check with automatic server-time expiry release."""
    from sqlalchemy import inspect as sa_inspect

    cleaned_scope = (scope or "").strip().lower()
    if not sa_inspect(session.connection()).has_table(GuardianSanction.__tablename__):
        return EnforcementDecision(allowed=True, scope=cleaned_scope)
    now = _utcnow()

    active_rows = (
        session.query(GuardianSanction)
        .filter(
            GuardianSanction.user_id == int(user_id),
            GuardianSanction.status == "active",
            GuardianSanction.scope.in_((cleaned_scope, "account")),
        )
        .order_by(GuardianSanction.created_at.asc())
        .all()
    )

    blocking: Optional[GuardianSanction] = None
    for row in active_rows:
        if row.expires_at is not None and row.expires_at <= now:
            row.status = "expired"
            row.resolved_at = now
            session.add(
                GuardianAuditLog(
                    user_id=int(user_id),
                    sanction_id=int(row.id),
                    action="sanction.auto_expired",
                    actor_id=None,
                    details_json={"scope": row.scope},
                )
            )
            continue
        if row.severity != "warning":
            blocking = row

    session.flush()
    if blocking is not None:
        return EnforcementDecision(
            allowed=False,
            scope=blocking.scope,
            reason=blocking.reason,
            sanction_id=int(blocking.id),
            severity=blocking.severity,
            expires_at=blocking.expires_at,
        )
    return EnforcementDecision(allowed=True, scope=cleaned_scope)


def submit_guardian_appeal(session, *, user_id: int, sanction_id: int, message: str) -> tuple[bool, dict]:
    sanction = session.get(GuardianSanction, int(sanction_id))
    if not sanction or int(sanction.user_id) != int(user_id):
        return False, {"error": "Sanction not found."}
    if sanction.status != "active":
        return False, {"error": "Only active sanctions can be appealed."}

    appeal = GuardianAppeal(
        sanction_id=int(sanction.id),
        user_id=int(user_id),
        message=(message or "").strip()[:2000],
        status="pending",
    )
    session.add(appeal)
    session.flush()
    session.add(
        GuardianAuditLog(
            user_id=int(user_id),
            sanction_id=int(sanction.id),
            action="appeal.submitted",
            actor_id=int(user_id),
            details_json={"appeal_id": int(appeal.id)},
        )
    )
    session.flush()
    return True, {"appeal_id": int(appeal.id), "status": "pending"}


def review_guardian_appeal(
    session,
    *,
    appeal_id: int,
    admin_id: int,
    decision: str,
    notes: str = "",
) -> tuple[bool, dict]:
    if decision not in ("approved", "rejected"):
        return False, {"error": "Decision must be 'approved' or 'rejected'."}
    appeal = session.get(GuardianAppeal, int(appeal_id))
    if not appeal:
        return False, {"error": "Appeal not found."}
    if appeal.status != "pending":
        return False, {"error": "Appeal has already been reviewed."}

    now = _utcnow()
    appeal.status = decision
    appeal.reviewed_by_admin_id = int(admin_id)
    appeal.review_notes = notes[:2000]
    appeal.reviewed_at = now

    sanction = session.get(GuardianSanction, int(appeal.sanction_id))
    if decision == "approved" and sanction and sanction.status == "active":
        sanction.status = "lifted"
        sanction.resolved_at = now

    session.add(
        GuardianAuditLog(
            user_id=int(appeal.user_id),
            sanction_id=int(appeal.sanction_id),
            action=f"appeal.{decision}",
            actor_id=int(admin_id),
            details_json={"appeal_id": int(appeal.id), "notes": notes[:500]},
        )
    )
    session.flush()
    return True, {"appeal_id": int(appeal.id), "status": decision}


def carry_over_sanctions_on_fusion(
    session,
    *,
    primary_user_id: int,
    secondary_user_id: int,
) -> int:
    """Prevent sanction evasion via Account Fusion by carrying active sanctions to primary."""
    from sqlalchemy import inspect as sa_inspect

    if not sa_inspect(session.connection()).has_table(GuardianSanction.__tablename__):
        return 0
    now = _utcnow()
    active_sec = (
        session.query(GuardianSanction)
        .filter(
            GuardianSanction.user_id == int(secondary_user_id),
            GuardianSanction.status == "active",
        )
        .all()
    )
    carried = 0
    for row in active_sec:
        if row.expires_at is not None and row.expires_at <= now:
            row.status = "expired"
            row.resolved_at = now
            continue
        cloned = GuardianSanction(
            user_id=int(primary_user_id),
            scope=row.scope,
            severity=row.severity,
            status="active",
            reason=f"[Carried from merged #{int(secondary_user_id)}] {row.reason}"[:255],
            source=row.source,
            issued_by_admin_id=row.issued_by_admin_id,
            expires_at=row.expires_at,
        )
        session.add(cloned)
        row.status = "lifted"
        row.resolved_at = now
        session.flush()
        session.add(
            GuardianAuditLog(
                user_id=int(primary_user_id),
                sanction_id=int(cloned.id),
                action="sanction.carried_over_fusion",
                actor_id=None,
                details_json={"from_user_id": int(secondary_user_id), "original_sanction_id": int(row.id)},
            )
        )
        carried += 1
    session.flush()
    return carried


def record_guardian_audit(
    session,
    *,
    action: str,
    actor_user_id: Optional[int] = None,
    target_user_id: Optional[int] = None,
    sanction_id: Optional[int] = None,
    details: Optional[dict] = None,
) -> Optional[GuardianAuditLog]:
    """Append an immutable GuardianAuditLog row when the audit table exists."""
    from sqlalchemy import inspect as sa_inspect

    if not sa_inspect(session.connection()).has_table(GuardianAuditLog.__tablename__):
        return None
    resolved_user_id = target_user_id if target_user_id is not None else actor_user_id
    if resolved_user_id is None:
        return None
    entry = GuardianAuditLog(
        user_id=int(resolved_user_id),
        sanction_id=int(sanction_id) if sanction_id is not None else None,
        action=str(action)[:64],
        actor_id=int(actor_user_id) if actor_user_id is not None else None,
        details_json=dict(details or {}),
    )
    session.add(entry)
    session.flush()
    return entry
