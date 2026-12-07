"""Analytics / start page — legacy ``/user/<username>/start`` and ``/analytics`` routes."""

from flask import Blueprint, render_template, session
from flask_login import current_user

from blockchain_models import User
from routes.user.analytics_context import build_user_analytics_context

start_bp = Blueprint("start", __name__)


def _render_user_analytics_page(username, title="MusicChain-Start"):
    """Shared handler for /user/<username>/start and /user/<username>/analytics."""
    if username == "guest" or not current_user.is_authenticated:
        return render_template(
            "guest_start.html",
            guest="Guest User",
            title=title,
        )

    user = User.query.filter_by(username=username).first_or_404()

    if current_user.username == username:
        ctx = build_user_analytics_context(user, session.get("user_status"))
        return render_template("analytics.html", **ctx)

    return render_template(
        "guest_start.html",
        guest="Guest User",
        title=title,
    )


@start_bp.route("/user/<username>/start", endpoint="start")
def start(username):
    return _render_user_analytics_page(username)


@start_bp.route("/user/<username>/analytics", endpoint="user_analytics")
def user_analytics(username):
    return _render_user_analytics_page(username, title="MusicChain - Analytics")
