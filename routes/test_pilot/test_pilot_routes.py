"""Test Pilot Program — web + JSON API."""

from __future__ import annotations

import logging

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from extensions import db
from musicchain.test_pilot import service as pilot_service
from musicchain.test_pilot.bootstrap import ensure_test_pilot_schema

logger = logging.getLogger(__name__)

test_pilot_bp = Blueprint("test_pilot", __name__)


def _safe_commit() -> bool:
    try:
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        return False


def _derive_subblocks_after_commit() -> None:
    try:
        from musicchain.network.community_reward_pipeline import try_derive_community_subblocks

        try_derive_community_subblocks()
    except Exception:
        pass


def _json_body() -> dict:
    return request.get_json(silent=True) or {}


def _load_pilot_dashboard():
    if not ensure_test_pilot_schema():
        raise RuntimeError("Test Pilot database tables are not ready")
    pilot_service.seed_default_campaign(db.session)
    _safe_commit()
    return pilot_service.pilot_dashboard(db.session, current_user)


@test_pilot_bp.route("/test-pilot", methods=["GET"])
@test_pilot_bp.route("/test-pilot/", methods=["GET"])
@login_required
def test_pilot_page():
    try:
        data = _load_pilot_dashboard()
        return render_template(
            "test_pilot/index.html",
            title="MusicChain - Test Pilot",
            dashboard=data,
        )
    except Exception as exc:
        logger.exception("test_pilot_page failed for user %s", getattr(current_user, "id", None))
        current_app.logger.exception("test_pilot_page failed: %s", exc)
        return (
            render_template(
                "test_pilot/index.html",
                title="MusicChain - Test Pilot",
                dashboard=pilot_service.empty_dashboard(),
                pilot_error="Test Pilot is warming up — try again in a moment.",
            ),
            503,
        )


@test_pilot_bp.route("/api/test-pilot/dashboard", methods=["GET"])
@login_required
def api_dashboard():
    try:
        return jsonify(_load_pilot_dashboard())
    except Exception:
        logger.exception("test_pilot api_dashboard failed")
        return jsonify({"error": "Test Pilot dashboard unavailable"}), 503


@test_pilot_bp.route("/api/test-pilot/enroll", methods=["POST"])
@login_required
def api_enroll():
    payload = pilot_service.enroll_pilot(db.session, current_user)
    if not _safe_commit():
        return jsonify({"error": "Could not enroll"}), 500
    return jsonify({"success": True, "profile": payload})


@test_pilot_bp.route("/api/test-pilot/contributions", methods=["POST"])
@login_required
def api_submit_contribution():
    data = _json_body() or request.form.to_dict()
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        return jsonify({"error": "Title and description are required."}), 400

    row = pilot_service.submit_contribution(
        db.session,
        current_user,
        kind=(data.get("kind") or "improvement"),
        title=title,
        description=description,
        feature_area=(data.get("feature_area") or ""),
        campaign_id=data.get("campaign_id"),
    )
    if not _safe_commit():
        return jsonify({"error": "Could not save contribution"}), 500
    _derive_subblocks_after_commit()
    return jsonify({"success": True, "contribution": row})


@test_pilot_bp.route("/api/test-pilot/campaigns/<int:campaign_id>/join", methods=["POST"])
@login_required
def api_join_campaign(campaign_id: int):
    result = pilot_service.join_campaign(db.session, current_user, campaign_id)
    if result.get("error"):
        return jsonify(result), 404
    if not _safe_commit():
        return jsonify({"error": "Could not join campaign"}), 500
    _derive_subblocks_after_commit()
    return jsonify(result)


@test_pilot_bp.route("/api/test-pilot/survey", methods=["POST"])
@login_required
def api_submit_survey():
    data = _json_body() or request.form.to_dict()
    result = pilot_service.submit_survey(db.session, current_user, data)
    if not _safe_commit():
        return jsonify({"error": "Could not save survey"}), 500
    _derive_subblocks_after_commit()
    return jsonify({"success": True, **result})


@test_pilot_bp.route("/api/test-pilot/feature-ideas", methods=["GET", "POST"])
@login_required
def api_feature_ideas():
    if request.method == "GET":
        from musicchain.models.test_pilot_store import CommunityFeatureIdea, CommunityFeatureVote

        uid = int(current_user.id)
        voted_ids = {
            int(v.idea_id)
            for v in CommunityFeatureVote.query.filter_by(user_id=uid).all()
        }
        rows = (
            CommunityFeatureIdea.query.order_by(
                CommunityFeatureIdea.vote_count.desc(),
                CommunityFeatureIdea.created_at.desc(),
            )
            .limit(50)
            .all()
        )
        return jsonify(
            {
                "ideas": [r.to_dict(voted=int(r.id) in voted_ids) for r in rows],
            }
        )

    data = _json_body() or request.form.to_dict()
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        return jsonify({"error": "Title and description required."}), 400

    row = pilot_service.create_feature_idea(
        db.session,
        current_user,
        title=title,
        description=description,
        feature_area=(data.get("feature_area") or ""),
    )
    if not _safe_commit():
        return jsonify({"error": "Could not create idea"}), 500
    return jsonify({"success": True, "idea": row}), 201


@test_pilot_bp.route("/api/test-pilot/feature-ideas/<int:idea_id>/vote", methods=["POST"])
@login_required
def api_vote_feature_idea(idea_id: int):
    result = pilot_service.vote_feature_idea(db.session, current_user, idea_id)
    if result.get("error"):
        return jsonify(result), 404
    if not _safe_commit():
        return jsonify({"error": "Could not register vote"}), 500
    return jsonify({"success": True, "idea": result})


def register_test_pilot_routes(app):
    if test_pilot_bp.name not in app.blueprints:
        app.register_blueprint(test_pilot_bp)
