"""Moderation & UGC Safety API: Block Users, Report Content/Users & I3 Guardian Security."""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
import time

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import inspect as sa_inspect

from blockchain_models import User
from extensions import db
from musicchain.security.content_moderation import (
    REPORT_CATEGORIES,
    REPORT_TARGET_TYPES,
    ContentReport,
    UserBlock,
    block_user,
    submit_content_report,
    unblock_user,
)
from musicchain.security.i3_guardian import (
    SEVERITY_LADDER,
    VALID_GUARDIAN_SCOPES,
    GuardianAppeal,
    GuardianAuditLog,
    GuardianSanction,
    check_guardian_enforcement,
    issue_guardian_sanction,
    review_guardian_appeal,
    submit_guardian_appeal,
)
from musicchain.security.security_engine_bridge import (
    record_report_to_security_engine,
    resolve_report_with_security_engine,
    resolve_target_user_id,
)
from routes.helpers.helpers_complete import safe_commit

moderation_bp = Blueprint("moderation", __name__)

_RATE_WINDOW_SEC = 600
_RATE_MAX_ACTIONS = 20
_MODERATION_RATE_BUCKETS: dict[tuple[str, int], deque[float]] = defaultdict(deque)


def _check_moderation_rate_limit(action: str, user_id: int) -> bool:
    now = time.monotonic()
    bucket = _MODERATION_RATE_BUCKETS[(action, int(user_id))]
    while bucket and (now - bucket[0]) > _RATE_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= _RATE_MAX_ACTIONS:
        return False
    bucket.append(now)
    return True


def _serialize_report(row: ContentReport, *, users_by_id: dict[int, str] | None = None) -> dict:
    users_map = users_by_id or {}
    rep_uid = int(row.reporter_user_id)
    tgt_uid = int(row.target_user_id) if row.target_user_id is not None else None
    return {
        "id": int(row.id),
        "reporter_user_id": rep_uid,
        "reporter_username": users_map.get(rep_uid),
        "target_type": row.target_type,
        "target_id": int(row.target_id),
        "target_user_id": tgt_uid,
        "target_username": users_map.get(tgt_uid) if tgt_uid else None,
        "category": row.category,
        "details": row.details or "",
        "status": row.status,
        "reviewed_by_user_id": int(row.reviewed_by_user_id) if row.reviewed_by_user_id else None,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _serialize_sanction(row: GuardianSanction, *, users_by_id: dict[int, str] | None = None) -> dict:
    users_map = users_by_id or {}
    uid = int(row.user_id)
    return {
        "id": int(row.id),
        "user_id": uid,
        "username": users_map.get(uid),
        "scope": row.scope,
        "severity": row.severity,
        "status": row.status,
        "reason": row.reason,
        "source": row.source,
        "issued_by_admin_id": int(row.issued_by_admin_id) if row.issued_by_admin_id else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
    }


@moderation_bp.route("/settings/safety", methods=["GET"])
@login_required
def safety_settings_page():
    """Desktop Safety, Blocked Users, My Reports & I3 Guardian Appeals page."""
    return render_template(
        "settings_safety.html",
        title="MusicChain - Safety, Blocked Users & Reporting",
        user=current_user,
    )


@moderation_bp.route("/api/moderation/block", methods=["POST"])
@login_required
def api_block_user():
    if not _check_moderation_rate_limit("block", int(current_user.id)):
        return jsonify({"ok": False, "error": "Too many block requests. Please wait a few minutes."}), 429
    data = request.get_json(silent=True) or {}
    try:
        target_id = int(data.get("blocked_user_id") or data.get("user_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid blocked_user_id."}), 400
    if target_id <= 0:
        return jsonify({"ok": False, "error": "blocked_user_id is required."}), 400
    target = db.session.get(User, target_id)
    if target is None:
        return jsonify({"ok": False, "error": "User not found."}), 404

    ok, msg = block_user(
        db.session,
        blocker_user_id=int(current_user.id),
        blocked_user_id=target_id,
        reason=str(data.get("reason") or ""),
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": msg}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not save block."}), 500
    return jsonify({"ok": True, "message": msg, "blocked_user_id": target_id})


@moderation_bp.route("/api/moderation/unblock", methods=["POST"])
@login_required
def api_unblock_user():
    data = request.get_json(silent=True) or {}
    try:
        target_id = int(data.get("blocked_user_id") or data.get("user_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid blocked_user_id."}), 400
    if target_id <= 0:
        return jsonify({"ok": False, "error": "blocked_user_id is required."}), 400

    ok, msg = unblock_user(
        db.session,
        blocker_user_id=int(current_user.id),
        blocked_user_id=target_id,
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": msg}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not remove block."}), 500
    return jsonify({"ok": True, "message": msg, "blocked_user_id": target_id})


@moderation_bp.route("/api/moderation/blocked", methods=["GET"])
@login_required
def api_list_blocked_users():
    rows = (
        db.session.query(UserBlock, User.username)
        .outerjoin(User, User.id == UserBlock.blocked_user_id)
        .filter(UserBlock.blocker_user_id == int(current_user.id))
        .order_by(UserBlock.created_at.desc())
        .all()
    )
    items = [
        {
            "blocked_user_id": int(b.blocked_user_id),
            "username": uname or f"User #{b.blocked_user_id}",
            "reason": b.reason or "",
            "created_at": b.created_at.isoformat() if b.created_at else None,
        }
        for b, uname in rows
    ]
    return jsonify({"ok": True, "blocked_users": items})


@moderation_bp.route("/api/moderation/report", methods=["POST"])
@login_required
def api_submit_report():
    if not _check_moderation_rate_limit("report", int(current_user.id)):
        return jsonify({"ok": False, "error": "Too many reports submitted. Please wait a few minutes."}), 429
    data = request.get_json(silent=True) or {}
    target_type = str(data.get("target_type") or "").strip().lower()
    category = str(data.get("category") or "other").strip().lower()
    details = str(data.get("details") or "").strip()
    try:
        target_id = int(data.get("target_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid target_id."}), 400
    if target_id <= 0:
        return jsonify({"ok": False, "error": "target_id is required."}), 400

    raw_target_user_id = data.get("target_user_id")
    parsed_target_user_id = None
    if raw_target_user_id is not None and str(raw_target_user_id).strip() != "":
        try:
            parsed_target_user_id = int(raw_target_user_id)
        except (TypeError, ValueError):
            parsed_target_user_id = None

    resolved_target_user_id = resolve_target_user_id(
        db.session,
        target_type=target_type,
        target_id=target_id,
        explicit_target_user_id=parsed_target_user_id,
    )

    ok, res = submit_content_report(
        db.session,
        reporter_user_id=int(current_user.id),
        target_type=target_type,
        target_id=target_id,
        target_user_id=resolved_target_user_id,
        category=category,
        details=details,
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, **res}), 400

    security_res = record_report_to_security_engine(
        db.session,
        report_id=int(res["report_id"]),
        reporter_user_id=int(current_user.id),
        target_type=target_type,
        target_id=target_id,
        target_user_id=resolved_target_user_id,
        category=category,
        details=details,
        duplicate=bool(res.get("duplicate")),
    )

    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not save report."}), 500
    return jsonify({"ok": True, **res, "security_engine": security_res})


@moderation_bp.route("/api/moderation/my-reports", methods=["GET"])
@login_required
def api_my_reports():
    rows = (
        ContentReport.query.filter_by(reporter_user_id=int(current_user.id))
        .order_by(ContentReport.created_at.desc())
        .limit(50)
        .all()
    )
    return jsonify(
        {
            "ok": True,
            "categories": list(REPORT_CATEGORIES),
            "target_types": list(REPORT_TARGET_TYPES),
            "reports": [_serialize_report(r) for r in rows],
        }
    )


@moderation_bp.route("/api/moderation/my-sanctions", methods=["GET"])
@login_required
def api_my_sanctions():
    uid = int(current_user.id)
    if not sa_inspect(db.session.connection()).has_table(GuardianSanction.__tablename__):
        return jsonify({"ok": True, "sanctions": [], "appeals": []})

    # Trigger automatic server-time expiry release across scopes for this user.
    for scope in VALID_GUARDIAN_SCOPES:
        check_guardian_enforcement(db.session, user_id=uid, scope=scope)
    safe_commit(db.session)

    sanctions = (
        GuardianSanction.query.filter_by(user_id=uid)
        .order_by(GuardianSanction.created_at.desc())
        .limit(50)
        .all()
    )
    appeals = []
    if sa_inspect(db.session.connection()).has_table(GuardianAppeal.__tablename__):
        appeals = (
            GuardianAppeal.query.filter_by(user_id=uid)
            .order_by(GuardianAppeal.created_at.desc())
            .limit(50)
            .all()
        )
    return jsonify(
        {
            "ok": True,
            "sanctions": [_serialize_sanction(s) for s in sanctions],
            "appeals": [
                {
                    "id": int(a.id),
                    "sanction_id": int(a.sanction_id),
                    "message": a.message,
                    "status": a.status,
                    "review_notes": a.review_notes or "",
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
                }
                for a in appeals
            ],
        }
    )


@moderation_bp.route("/api/moderation/appeal", methods=["POST"])
@login_required
def api_submit_appeal():
    data = request.get_json(silent=True) or {}
    try:
        sanction_id = int(data.get("sanction_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid sanction_id."}), 400
    message = str(data.get("message") or "").strip()
    if sanction_id <= 0 or not message:
        return jsonify({"ok": False, "error": "sanction_id and message are required."}), 400
    ok, res = submit_guardian_appeal(
        db.session,
        user_id=int(current_user.id),
        sanction_id=sanction_id,
        message=message,
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, **res}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not save appeal."}), 500
    return jsonify({"ok": True, **res})


@moderation_bp.route("/api/admin/moderation/reports", methods=["GET"])
@login_required
def api_admin_reports():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    status_filter = (request.args.get("status") or "open").strip().lower()
    q = ContentReport.query
    if status_filter and status_filter != "all":
        q = q.filter_by(status=status_filter)
    rows = q.order_by(ContentReport.created_at.desc()).limit(100).all()

    user_ids = {int(r.reporter_user_id) for r in rows}
    user_ids.update(int(r.target_user_id) for r in rows if r.target_user_id)
    users_by_id = {}
    if user_ids:
        users_by_id = {
            int(u.id): u.username
            for u in db.session.query(User.id, User.username).filter(User.id.in_(user_ids)).all()
        }
    return jsonify({"ok": True, "reports": [_serialize_report(r, users_by_id=users_by_id) for r in rows]})


@moderation_bp.route("/api/admin/moderation/resolve", methods=["POST"])
@login_required
def api_admin_resolve_report():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    data = request.get_json(silent=True) or {}
    try:
        report_id = int(data.get("report_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid report_id."}), 400
    action = str(data.get("action") or "").strip().lower()
    if action not in ("dismiss", "remove_content"):
        return jsonify({"ok": False, "error": "Action must be 'dismiss' or 'remove_content'."}), 400
    report = db.session.get(ContentReport, report_id)
    if report is None:
        return jsonify({"ok": False, "error": "Report not found."}), 404

    issue_sanction = bool(data.get("issue_sanction"))
    sanction_scope = data.get("sanction_scope")
    sanction_severity = str(data.get("sanction_severity") or "cooldown").strip().lower()
    if sanction_severity not in SEVERITY_LADDER:
        sanction_severity = "cooldown"
    raw_duration = data.get("duration_seconds", 3600)
    duration_seconds = None
    if raw_duration is not None and str(raw_duration).strip() != "":
        try:
            duration_seconds = max(60, int(raw_duration))
        except (TypeError, ValueError):
            duration_seconds = 3600

    guardian_res = resolve_report_with_security_engine(
        db.session,
        report=report,
        action=action,
        admin_id=int(current_user.id),
        issue_sanction=issue_sanction,
        sanction_scope=str(sanction_scope) if sanction_scope else None,
        sanction_severity=sanction_severity,
        duration_seconds=duration_seconds,
        notes=str(data.get("notes") or ""),
    )

    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not update report."}), 500
    return jsonify({"ok": True, "report": _serialize_report(report), "guardian": guardian_res})


@moderation_bp.route("/api/admin/guardian/sanctions", methods=["GET"])
@login_required
def api_admin_guardian_sanctions():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    if not sa_inspect(db.session.connection()).has_table(GuardianSanction.__tablename__):
        return jsonify({"ok": True, "sanctions": [], "appeals": [], "audit": []})

    status_filter = (request.args.get("status") or "active").strip().lower()
    q = GuardianSanction.query
    if status_filter and status_filter != "all":
        q = q.filter_by(status=status_filter)
    sanctions = q.order_by(GuardianSanction.created_at.desc()).limit(100).all()

    appeals = []
    if sa_inspect(db.session.connection()).has_table(GuardianAppeal.__tablename__):
        appeals = (
            GuardianAppeal.query.filter_by(status="pending")
            .order_by(GuardianAppeal.created_at.asc())
            .limit(50)
            .all()
        )

    audit_rows = []
    if sa_inspect(db.session.connection()).has_table(GuardianAuditLog.__tablename__):
        audit_rows = (
            GuardianAuditLog.query.order_by(GuardianAuditLog.created_at.desc())
            .limit(50)
            .all()
        )

    user_ids = {int(s.user_id) for s in sanctions}
    user_ids.update(int(a.user_id) for a in appeals)
    user_ids.update(int(au.user_id) for au in audit_rows)
    users_by_id = {}
    if user_ids:
        users_by_id = {
            int(u.id): u.username
            for u in db.session.query(User.id, User.username).filter(User.id.in_(user_ids)).all()
        }

    return jsonify(
        {
            "ok": True,
            "scopes": list(VALID_GUARDIAN_SCOPES),
            "severities": list(SEVERITY_LADDER),
            "sanctions": [_serialize_sanction(s, users_by_id=users_by_id) for s in sanctions],
            "appeals": [
                {
                    "id": int(a.id),
                    "sanction_id": int(a.sanction_id),
                    "user_id": int(a.user_id),
                    "username": users_by_id.get(int(a.user_id)),
                    "message": a.message,
                    "status": a.status,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in appeals
            ],
            "audit": [
                {
                    "id": int(au.id),
                    "user_id": int(au.user_id),
                    "username": users_by_id.get(int(au.user_id)),
                    "sanction_id": int(au.sanction_id) if au.sanction_id else None,
                    "action": au.action,
                    "actor_id": int(au.actor_id) if au.actor_id else None,
                    "details": au.details_json or {},
                    "created_at": au.created_at.isoformat() if au.created_at else None,
                }
                for au in audit_rows
            ],
        }
    )


@moderation_bp.route("/api/admin/guardian/sanction", methods=["POST"])
@login_required
def api_admin_issue_guardian_sanction():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    data = request.get_json(silent=True) or {}
    try:
        target_uid = int(data.get("user_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid user_id."}), 400
    if target_uid <= 0:
        return jsonify({"ok": False, "error": "user_id is required."}), 400
    scope = str(data.get("scope") or "social").strip().lower()
    severity = str(data.get("severity") or "cooldown").strip().lower()
    reason = str(data.get("reason") or "Admin moderation enforcement").strip()
    raw_duration = data.get("duration_seconds", 3600)
    duration_seconds = None
    if raw_duration is not None and str(raw_duration).strip() != "":
        try:
            duration_seconds = max(60, int(raw_duration))
        except (TypeError, ValueError):
            duration_seconds = 3600

    ok, res = issue_guardian_sanction(
        db.session,
        user_id=target_uid,
        scope=scope,
        reason=reason,
        duration_seconds=duration_seconds,
        severity=severity,
        source="admin_review",
        admin_id=int(current_user.id),
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, **res}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not issue sanction."}), 500
    return jsonify({"ok": True, **res})


@moderation_bp.route("/api/admin/guardian/lift", methods=["POST"])
@login_required
def api_admin_lift_guardian_sanction():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    data = request.get_json(silent=True) or {}
    try:
        sanction_id = int(data.get("sanction_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid sanction_id."}), 400
    sanction = db.session.get(GuardianSanction, sanction_id)
    if sanction is None:
        return jsonify({"ok": False, "error": "Sanction not found."}), 404
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    sanction.status = "lifted"
    sanction.resolved_at = now
    db.session.add(
        GuardianAuditLog(
            user_id=int(sanction.user_id),
            sanction_id=int(sanction.id),
            action="sanction.lifted",
            actor_id=int(current_user.id),
            details_json={"scope": sanction.scope, "reason": str(data.get("reason") or "Admin lifted")[:255]},
        )
    )
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not lift sanction."}), 500
    return jsonify({"ok": True, "sanction": _serialize_sanction(sanction)})


@moderation_bp.route("/api/admin/guardian/appeal/review", methods=["POST"])
@login_required
def api_admin_review_appeal():
    if not getattr(current_user, "is_admin", False):
        return jsonify({"ok": False, "error": "Admin access required."}), 403
    data = request.get_json(silent=True) or {}
    try:
        appeal_id = int(data.get("appeal_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid appeal_id."}), 400
    decision = str(data.get("decision") or "").strip().lower()
    notes = str(data.get("notes") or "").strip()
    ok, res = review_guardian_appeal(
        db.session,
        appeal_id=appeal_id,
        admin_id=int(current_user.id),
        decision=decision,
        notes=notes,
    )
    if not ok:
        db.session.rollback()
        return jsonify({"ok": False, **res}), 400
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Could not review appeal."}), 500
    return jsonify({"ok": True, **res})
