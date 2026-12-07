"""
Error handling routes module
Handles error pages and error-related endpoints
"""

from flask import Blueprint, render_template

# Create blueprint
error_bp = Blueprint('error', __name__, url_prefix='/errors')

@error_bp.route('/invalid-json')
def invalid_json_route():
    """Render the standard 404 page for malformed JSON/browser visits to JSON endpoints."""
    return render_template("404.html"), 404

@error_bp.route('/not-found')
def not_found():
    """Custom 404 error page"""
    return render_template("404.html"), 404

@error_bp.route('/server-error')
def server_error():
    """Custom 500 error page"""
    return render_template("500.html"), 500

@error_bp.route('/forbidden')
def forbidden():
    """Custom 403 forbidden page"""
    return render_template("403.html"), 403

@error_bp.route('/gone')
def gone():
    """Deleted track/content page."""
    return render_template("track_deleted.html"), 410

@error_bp.route('/user-deleted')
def user_deleted_page():
    """Deleted user profile page."""
    return render_template("user_deleted.html", username=""), 404
