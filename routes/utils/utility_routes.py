"""
Utility routes module
Handles favicon, error pages, feedback forms, and utility endpoints
"""

from flask import Blueprint, render_template, send_from_directory, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
import os

from extensions import db
from blockchain_models import FeatureRequest, BugReport

# Create blueprint
utils_bp = Blueprint('utils', __name__)


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

def _favicon_dir():
    from flask import current_app
    return os.path.join(current_app.root_path, "static", "img")


@utils_bp.route("/favicon.ico")
def favicon():
    """Main favicon (browser default /favicon.ico request)."""
    return send_from_directory(
        _favicon_dir(),
        "favicon.ico",
        mimetype="image/vnd.microsoft.icon",
    )


@utils_bp.route("/favicon2.ico")
def favicon2():
    """Secondary favicon."""
    return send_from_directory(
        _favicon_dir(),
        "favicon2.ico",
        mimetype="image/vnd.microsoft.icon",
    )


@utils_bp.route("/favicon3.ico")
def favicon3():
    """Third favicon."""
    return send_from_directory(
        _favicon_dir(),
        "favicon3.ico",
        mimetype="image/vnd.microsoft.icon",
    )

@utils_bp.route('/errors/invalid-json')
def invalid_json_route():
    """Render the standard 404 page for malformed JSON/browser visits to JSON endpoints."""
    return render_template("404.html"), 404

@utils_bp.route('/errors/not-found')
def not_found_page():
    """Alias for the custom 404 page."""
    return render_template("404.html"), 404

@utils_bp.route('/errors/404')
def error_404():
    """Custom 404 error page"""
    return render_template("404.html"), 404

@utils_bp.route('/errors/500')
def error_500():
    """Custom 500 error page"""
    return render_template("500.html"), 500

@utils_bp.route('/robots.txt')
def robots_txt():
    """Robots.txt file"""
    return '''User-agent: *
Allow: /
Disallow: /admin/
Disallow: /api/
Disallow: /static/
'''

@utils_bp.route('/sitemap.xml')
def sitemap_xml():
    """Basic sitemap"""
    return '''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>https://musicchain.example.com/</loc>
        <lastmod>2024-01-01</lastmod>
        <priority>1.0</priority>
    </url>
</urlset>''', 200, {'Content-Type': 'application/xml'}


@utils_bp.route('/feature_request', methods=['GET', 'POST'])
@login_required
def feature_request():
  if request.method == 'GET':
      return render_template('feature_request.html', title='MusicChain - Feature Request')

  if request.is_json:
      data = request.get_json() or {}
      title = data.get('title')
      description = data.get('description')
  else:
      title = request.form.get('title')
      description = request.form.get('description')

  if not title or not description:
      msg = 'Title and description are required.'
      if request.is_json:
          return jsonify({'message': msg}), 400
      flash(msg, 'error')
      return redirect(url_for('utils.feature_request'))

  db.session.add(FeatureRequest(
      title=title,
      description=description,
      submitted_by=str(current_user.id),
  ))
  if not safe_commit():
      msg = 'Failed to submit the feature request.'
      if request.is_json:
          return jsonify({'message': msg}), 500
      flash(msg, 'error')
      return redirect(url_for('utils.feature_request'))

  msg = 'Feature request submitted successfully.'
  if request.is_json:
      return jsonify({'message': msg}), 201
  flash(msg, 'success')
  return redirect(url_for('utils.feature_request'))


@utils_bp.route('/report-bug', methods=['GET', 'POST'])
@login_required
def report_bug():
  if request.method == 'POST':
      title = request.form.get('title', '').strip()
      description = request.form.get('description', '').strip()
      if title and description:
          db.session.add(BugReport(user_id=current_user.id, title=title, description=description))
          safe_commit()
          flash('Bug report submitted.', 'success')
      return redirect(url_for('utils.report_bug'))

  reports = BugReport.query.order_by(BugReport.created_at.desc()).all()
  return render_template('report_bug.html', reports=reports, title='MusicChain - Bug Report')
