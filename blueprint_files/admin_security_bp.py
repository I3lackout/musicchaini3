from flask import Blueprint, render_template, jsonify, abort
from flask_login import login_required, current_user
from functools import wraps

from blockchain_models import SecurityEvent

admin_security_bp = Blueprint("admin_security_bp", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, "is_admin", False):
            abort(403)
        return f(*args, **kwargs)
    return wrapper


@admin_security_bp.route("/security")
@admin_required
@login_required
def security_events():
    events = SecurityEvent.query.order_by(SecurityEvent.created_at.desc()).limit(200).all()
    return render_template("admin/security_events.html", events=events)


@admin_security_bp.route("/api/security/unread-count")
@admin_required
@login_required
def security_unread_count():
    count = SecurityEvent.query.filter_by(is_read=False).count()
    return jsonify({"unread": count})
