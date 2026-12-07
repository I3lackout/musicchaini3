"""Bridge between UGC Content Moderation / Abuse Reports and the I3 Security Engine (I3 Guardian).

Connects desktop & mobile moderation events (user reports, comment/chat/upload
safety blocks, and admin report resolutions) to `musicchain.security.i3_guardian`
and `SecurityEvent` telemetry, while generating zero-PII synthetic signal
envelopes aligned with the I3 Cloud Guardian protocol.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Optional

from sqlalchemy import func, inspect as sa_inspect

from musicchain.security.guardian_cloud_bridge import build_zero_pii_guardian_payload
from musicchain.security.i3_guardian import (
    VALID_GUARDIAN_SCOPES,
    GuardianAuditLog,
    check_guardian_enforcement,
    issue_guardian_sanction,
)

TARGET_TYPE_TO_GUARDIAN_SCOPE: dict[str, str] = {
    "user": "social",
    "comment": "social",
    "track": "upload",
    "live_session": "live",
    "chat_message": "live",
    "governance_idea": "governance",
    "governance_proposal": "governance",
    "council_idea": "governance",
}

CONTEXT_TO_GUARDIAN_SCOPE: dict[str, str] = {
    "comment": "social",
    "profile": "social",
    "live_chat": "live",
    "live": "live",
    "upload": "upload",
    "governance": "governance",
    "governance_idea": "governance",
    "council": "governance",
    "governance_vote": "governance",
    "general": "social",
}

CATEGORY_TO_SECURITY_SEVERITY: dict[str, str] = {
    "nudity_sexual": "high",
    "graphic_violence": "high",
    "drugs_weapons": "high",
    "harassment_hate": "medium",
    "spam_scam": "medium",
    "copyright": "medium",
    "other": "low",
}

AUTO_REPORT_ESCALATION_THRESHOLD = 3
AUTO_SAFETY_BLOCK_ESCALATION_THRESHOLD = 3
AUTO_REPORT_WINDOW_HOURS = 24
AUTO_SAFETY_BLOCK_WINDOW_MINUTES = 60
AUTO_COOLDOWN_SECONDS = 900

_SCENARIO_SAFE_RE = re.compile(r"[^a-z0-9-]+")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _has_table(session, table_name: str) -> bool:
    try:
        return bool(sa_inspect(session.connection()).has_table(table_name))
    except Exception:
        return False


def scope_for_target_type(target_type: str) -> str:
    """Map a moderation target_type to an I3 Guardian enforcement scope."""
    cleaned = (target_type or "").strip().lower()
    scope = TARGET_TYPE_TO_GUARDIAN_SCOPE.get(cleaned, "social")
    return scope if scope in VALID_GUARDIAN_SCOPES else "social"


def scope_for_context(context: str) -> str:
    """Map a text/upload safety check context to an I3 Guardian scope."""
    cleaned = (context or "").strip().lower()
    scope = CONTEXT_TO_GUARDIAN_SCOPE.get(cleaned, "social")
    return scope if scope in VALID_GUARDIAN_SCOPES else "social"


def build_guardian_signal_envelope(*, scope: str, signal: str, scenario_tag: str) -> dict[str, str]:
    """Build a zero-PII I3 Guardian cloud signal envelope (no user_id/email/balances)."""
    return build_zero_pii_guardian_payload(
        scope=scope,
        signal=signal,
        scenario_tag=scenario_tag,
    )


def resolve_target_user_id(
    session,
    *,
    target_type: str,
    target_id: int,
    explicit_target_user_id: Optional[int] = None,
) -> Optional[int]:
    """Resolve the owning user_id for a reported target when omitted by the client."""
    if explicit_target_user_id is not None and int(explicit_target_user_id) > 0:
        return int(explicit_target_user_id)

    norm_type = (target_type or "").strip().lower()
    tid = int(target_id)
    if tid <= 0:
        return None
    if norm_type == "user":
        return tid

    try:
        from blockchain_models import Commentings, LiveSession, LiveSessionChat, StreamInteraction, Track, UserComments

        if norm_type == "track" and _has_table(session, Track.__tablename__):
            row = session.get(Track, tid)
            return int(row.user_id) if row and row.user_id else None
        if norm_type == "comment":
            if _has_table(session, UserComments.__tablename__):
                row = session.get(UserComments, tid)
                if row and row.user_id:
                    return int(row.user_id)
            if _has_table(session, Commentings.__tablename__):
                row = session.get(Commentings, tid)
                if row and row.user_id:
                    return int(row.user_id)
        if norm_type == "live_session" and _has_table(session, LiveSession.__tablename__):
            row = session.get(LiveSession, tid)
            uid = getattr(row, "host_id", None) or getattr(row, "user_id", None) if row else None
            return int(uid) if uid else None
        if norm_type == "chat_message":
            if _has_table(session, StreamInteraction.__tablename__):
                row = session.get(StreamInteraction, tid)
                if row and row.user_id:
                    return int(row.user_id)
            if _has_table(session, LiveSessionChat.__tablename__):
                row = session.get(LiveSessionChat, tid)
                if row and row.user_id:
                    return int(row.user_id)
    except Exception:
        return None
    return None


def _record_security_event(
    session,
    *,
    reason: str,
    severity: str,
    user_id: Optional[int] = None,
    path: str = "/api/moderation/report",
    method: str = "POST",
    status_code: int = 200,
) -> None:
    """Best-effort insert into `security_events` for ME3R Security monitoring."""
    try:
        from flask import has_request_context, request
        from blockchain_models import SecurityEvent

        if not _has_table(session, SecurityEvent.__tablename__):
            return

        ip_addr = "127.0.0.1"
        ua = "i3-security-engine"
        req_path = path
        req_method = method
        if has_request_context():
            ip_addr = (
                request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
                or request.remote_addr
                or ip_addr
            )[:64]
            ua = (request.user_agent.string if request.user_agent else ua)[:512]
            req_path = (request.path or path)[:512]
            req_method = (request.method or method)[:8]

        with session.begin_nested():
            session.add(
                SecurityEvent(
                    ip=ip_addr,
                    path=req_path,
                    method=req_method,
                    status_code=status_code,
                    severity=severity[:16],
                    reason=reason[:255],
                    user_agent=ua,
                    user_id=int(user_id) if user_id else None,
                    is_read=False,
                )
            )
            session.flush()
    except Exception:
        return


def _append_guardian_audit(
    session,
    *,
    user_id: int,
    action: str,
    actor_id: Optional[int],
    details: dict,
    sanction_id: Optional[int] = None,
) -> None:
    if not _has_table(session, GuardianAuditLog.__tablename__):
        return
    with session.begin_nested():
        session.add(
            GuardianAuditLog(
                user_id=int(user_id),
                sanction_id=int(sanction_id) if sanction_id else None,
                action=action[:64],
                actor_id=int(actor_id) if actor_id else None,
                details_json=details,
            )
        )
        session.flush()


def record_report_to_security_engine(
    session,
    *,
    report_id: int,
    reporter_user_id: int,
    target_type: str,
    target_id: int,
    target_user_id: Optional[int],
    category: str,
    details: str = "",
    duplicate: bool = False,
) -> dict:
    """Connect a submitted ContentReport to I3 Guardian audit & automated abuse thresholds."""
    scope = scope_for_target_type(target_type)
    severity = CATEGORY_TO_SECURITY_SEVERITY.get(category, "low")
    envelope = build_guardian_signal_envelope(
        scope=scope,
        signal="anomaly",
        scenario_tag=f"report-{target_type}-{category}",
    )

    subject_user_id = int(target_user_id) if target_user_id else int(reporter_user_id)
    _append_guardian_audit(
        session,
        user_id=subject_user_id,
        action="moderation.report_submitted",
        actor_id=int(reporter_user_id),
        details={
            "report_id": int(report_id),
            "target_type": target_type,
            "target_id": int(target_id),
            "target_user_id": int(target_user_id) if target_user_id else None,
            "category": category,
            "scope": scope,
            "duplicate": bool(duplicate),
            "cloud_signal": envelope,
        },
    )

    if not duplicate:
        _record_security_event(
            session,
            reason=f"UGC report #{int(report_id)} ({target_type}:{category})",
            severity=severity,
            user_id=target_user_id or reporter_user_id,
            status_code=200,
        )

    distinct_reporters = 0
    auto_sanction_issued = False
    sanction_info = None

    if (
        not duplicate
        and target_user_id
        and int(target_user_id) != int(reporter_user_id)
        and _has_table(session, GuardianAuditLog.__tablename__)
    ):
        from musicchain.security.content_moderation import ContentReport

        if _has_table(session, ContentReport.__tablename__):
            cutoff = _utcnow() - timedelta(hours=AUTO_REPORT_WINDOW_HOURS)
            distinct_reporters = int(
                session.query(func.count(func.distinct(ContentReport.reporter_user_id)))
                .filter(
                    ContentReport.target_user_id == int(target_user_id),
                    ContentReport.status.in_(("open", "reviewed_removed")),
                    ContentReport.created_at >= cutoff,
                )
                .scalar()
                or 0
            )

        if distinct_reporters >= AUTO_REPORT_ESCALATION_THRESHOLD:
            decision = check_guardian_enforcement(session, user_id=int(target_user_id), scope=scope)
            if decision.allowed:
                ok_s, res_s = issue_guardian_sanction(
                    session,
                    user_id=int(target_user_id),
                    scope=scope,
                    reason=(
                        f"I3 Guardian auto-cooldown: {distinct_reporters} distinct safety/abuse "
                        f"reports within {AUTO_REPORT_WINDOW_HOURS}h ({category})"
                    ),
                    duration_seconds=AUTO_COOLDOWN_SECONDS,
                    severity="cooldown",
                    source="automated_signal",
                )
                if ok_s:
                    auto_sanction_issued = True
                    sanction_info = res_s

    return {
        "connected": True,
        "scope": scope,
        "signal": envelope["signal"],
        "distinct_reporters": distinct_reporters,
        "auto_sanction_issued": auto_sanction_issued,
        "sanction": sanction_info,
        "cloud_envelope": envelope,
    }


def record_automated_content_block(
    session,
    *,
    user_id: Optional[int],
    context: str,
    categories: list[str],
    source_path: str = "",
) -> dict:
    """Connect automated text/upload policy blocks into I3 Guardian & SecurityEvent."""
    scope = scope_for_context(context)
    cats = [str(c) for c in (categories or []) if c]
    primary_cat = cats[0] if cats else "other"
    envelope = build_guardian_signal_envelope(
        scope=scope,
        signal="anomaly",
        scenario_tag=f"blocked-{context}-{primary_cat}",
    )

    if user_id:
        _append_guardian_audit(
            session,
            user_id=int(user_id),
            action="moderation.prohibited_content_blocked",
            actor_id=int(user_id),
            details={
                "context": context,
                "categories": cats,
                "scope": scope,
                "cloud_signal": envelope,
            },
        )

    _record_security_event(
        session,
        reason=f"Blocked prohibited {context} content ({', '.join(cats) or 'policy'})",
        severity="high",
        user_id=user_id,
        path=source_path or f"/moderation/{context}",
        status_code=400,
    )

    auto_sanction_issued = False
    sanction_info = None
    if user_id and _has_table(session, GuardianAuditLog.__tablename__):
        cutoff = _utcnow() - timedelta(minutes=AUTO_SAFETY_BLOCK_WINDOW_MINUTES)
        recent_blocks = (
            session.query(GuardianAuditLog)
            .filter(
                GuardianAuditLog.user_id == int(user_id),
                GuardianAuditLog.action == "moderation.prohibited_content_blocked",
                GuardianAuditLog.created_at >= cutoff,
            )
            .count()
        )
        if recent_blocks >= AUTO_SAFETY_BLOCK_ESCALATION_THRESHOLD:
            decision = check_guardian_enforcement(session, user_id=int(user_id), scope=scope)
            if decision.allowed:
                ok_s, res_s = issue_guardian_sanction(
                    session,
                    user_id=int(user_id),
                    scope=scope,
                    reason=(
                        f"I3 Guardian auto-cooldown: {recent_blocks} blocked safety violations "
                        f"in {context} within {AUTO_SAFETY_BLOCK_WINDOW_MINUTES}m"
                    ),
                    duration_seconds=AUTO_COOLDOWN_SECONDS,
                    severity="cooldown",
                    source="automated_signal",
                )
                if ok_s:
                    auto_sanction_issued = True
                    sanction_info = res_s

    return {
        "connected": True,
        "scope": scope,
        "auto_sanction_issued": auto_sanction_issued,
        "sanction": sanction_info,
        "cloud_envelope": envelope,
    }


def record_council_idea_guardian_signal(
    session,
    *,
    user_id: int,
    idea_id: int,
    classification: str,
    invariant_conflicts_count: int = 0,
    confidence: float = 1.0,
) -> dict[str, str]:
    """Connect MusicChain Council idea integrity evaluations to I3 Guardian audit + cloud signal."""
    cls_clean = (classification or "ORIGINAL").strip().upper()
    is_anomaly = (
        cls_clean in {"ABUSIVE_OR_INJECTION", "CONFLICTS_WITH", "DUPLICATE_OF"}
        or int(invariant_conflicts_count or 0) > 0
    )
    envelope = build_guardian_signal_envelope(
        scope="governance",
        signal="anomaly" if is_anomaly else "normal",
        scenario_tag=f"council-idea-{cls_clean.lower()}",
    )
    _append_guardian_audit(
        session,
        user_id=int(user_id),
        action=f"council.idea_{cls_clean.lower()}"[:64],
        actor_id=int(user_id),
        details={
            "idea_id": int(idea_id),
            "classification": cls_clean,
            "invariant_conflicts_count": int(invariant_conflicts_count or 0),
            "confidence": round(float(confidence), 4),
            "cloud_signal": envelope,
        },
    )
    return envelope


def _apply_content_removal(session, *, target_type: str, target_id: int, admin_id: int) -> bool:
    """Best-effort removal or redaction of reported UGC when an admin confirms removal."""
    norm_type = (target_type or "").strip().lower()
    tid = int(target_id)
    if tid <= 0:
        return False

    try:
        from blockchain_models import (
            Commentings,
            LiveSession,
            LiveSessionChat,
            StreamInteraction,
            Track,
            UserComments,
        )

        if norm_type == "comment":
            removed = False
            if _has_table(session, UserComments.__tablename__):
                comment = session.get(UserComments, tid)
                if comment is not None:
                    track_id = getattr(comment, "track_id", None)
                    session.delete(comment)
                    if track_id and _has_table(session, Track.__tablename__):
                        track = session.get(Track, int(track_id))
                        if track is not None and (track.comment_count or 0) > 0:
                            track.comment_count = max(0, int(track.comment_count or 0) - 1)
                    removed = True
            if _has_table(session, Commentings.__tablename__):
                legacy = session.get(Commentings, tid)
                if legacy is not None and legacy.comment:
                    legacy.comment = "[Removed by moderation]"
                    removed = True
            session.flush()
            return removed

        if norm_type == "track" and _has_table(session, Track.__tablename__):
            track = session.get(Track, tid)
            if track is not None and not track.is_deleted:
                track.is_deleted = True
                track.deleted_at = _utcnow()
                track.deleted_by_user_id = int(admin_id)
                session.flush()
                return True
            return False

        if norm_type == "live_session" and _has_table(session, LiveSession.__tablename__):
            ls = session.get(LiveSession, tid)
            if ls is not None and ls.is_active:
                ls.is_active = False
                ls.is_live = False
                ls.ended_at = ls.ended_at or _utcnow()
                session.flush()
                return True
            return False

        if norm_type == "chat_message":
            redacted = False
            if _has_table(session, StreamInteraction.__tablename__):
                si = session.get(StreamInteraction, tid)
                if si is not None and si.action == "chat":
                    si.metadata_json = {"message": "[Removed by moderation]", "moderated": True}
                    redacted = True
            if _has_table(session, LiveSessionChat.__tablename__):
                chat = session.get(LiveSessionChat, tid)
                if chat is not None and not chat.is_deleted:
                    chat.is_deleted = True
                    chat.message = "[Removed by moderation]"
                    redacted = True
            session.flush()
            return redacted
    except Exception:
        return False

    return False


def resolve_report_with_security_engine(
    session,
    *,
    report,
    action: str,
    admin_id: int,
    issue_sanction: bool = False,
    sanction_scope: Optional[str] = None,
    sanction_severity: str = "cooldown",
    duration_seconds: Optional[int] = 3600,
    notes: str = "",
) -> dict:
    """Resolve a ContentReport, remove offending UGC if requested, and update I3 Guardian."""
    now = _utcnow()
    report.status = "reviewed_dismissed" if action == "dismiss" else "reviewed_removed"
    report.reviewed_by_user_id = int(admin_id)
    report.reviewed_at = now

    resolved_scope = (
        sanction_scope.strip().lower()
        if sanction_scope and sanction_scope.strip().lower() in VALID_GUARDIAN_SCOPES
        else scope_for_target_type(report.target_type)
    )
    target_user_id = resolve_target_user_id(
        session,
        target_type=report.target_type,
        target_id=int(report.target_id),
        explicit_target_user_id=report.target_user_id,
    )
    if target_user_id and not report.target_user_id:
        report.target_user_id = int(target_user_id)

    content_removed = False
    if action == "remove_content":
        content_removed = _apply_content_removal(
            session,
            target_type=report.target_type,
            target_id=int(report.target_id),
            admin_id=int(admin_id),
        )

    sanction_result = None
    sanction_error = None
    if action == "remove_content" and issue_sanction and target_user_id:
        reason = (notes or f"Admin moderation removal for {report.target_type} ({report.category})")[:255]
        ok_s, res_s = issue_guardian_sanction(
            session,
            user_id=int(target_user_id),
            scope=resolved_scope,
            reason=reason,
            duration_seconds=duration_seconds,
            severity=sanction_severity,
            source="admin_review",
            admin_id=int(admin_id),
        )
        if ok_s:
            sanction_result = res_s
        else:
            sanction_error = res_s.get("error")

    subject_uid = int(target_user_id) if target_user_id else int(report.reporter_user_id)
    _append_guardian_audit(
        session,
        user_id=subject_uid,
        action="moderation.report_dismissed" if action == "dismiss" else "moderation.report_removed",
        actor_id=int(admin_id),
        sanction_id=sanction_result.get("sanction_id") if isinstance(sanction_result, dict) else None,
        details={
            "report_id": int(report.id),
            "target_type": report.target_type,
            "target_id": int(report.target_id),
            "content_removed": content_removed,
            "scope": resolved_scope,
            "notes": (notes or "")[:500],
        },
    )

    session.flush()
    return {
        "connected": True,
        "scope": resolved_scope,
        "content_removed": content_removed,
        "sanction_issued": sanction_result is not None,
        "sanction": sanction_result,
        "sanction_error": sanction_error,
    }
