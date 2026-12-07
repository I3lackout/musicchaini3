"""Track Soul / Listen Triad API — identity → state → view."""

from typing import Optional

from flask import Blueprint, jsonify, request

from blockchain_models import Track
from extensions import db
from musicchain.identity.track_registry import get_track_identity
from musicchain.analytics.progression_history import (
    fetch_track_progression_history,
    merge_history_with_frame,
)
from musicchain.analytics.track_analytics_frame import (
    build_analytics_frame_from_state,
    build_chart_series,
)
from musicchain.analytics.field_weighting import enrich_frame_with_field_physics, parse_field_weight
from musicchain.presentation.soul_style import list_soul_themes, present_soul
from musicchain.presentation.view_registry import (
    ViewContext,
    registry,
    resolve_view_response,
)
from routes.helpers.triad_helpers import (
    build_track_soul_payload,
    build_track_state,
    fetch_listen_triad_events,
    _recent_triad_messages,
)

triad_bp = Blueprint("triad_api", __name__)


def _replay_flag() -> bool:
    return request.args.get("replay", "").lower() in ("1", "true", "yes")


def _load_identity_and_state(track_id: int):
    identity = get_track_identity(db.session, int(track_id))
    state = build_track_state(int(track_id), replay=_replay_flag())
    events = fetch_listen_triad_events(int(track_id))
    recent = _recent_triad_messages(events, identity=identity)
    return identity, state, recent


@triad_bp.route("/api/soul/themes")
def soul_themes():
    return jsonify({"themes": list_soul_themes()})


@triad_bp.route("/api/track/<int:track_id>/identity")
def track_identity_api(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    identity = get_track_identity(db.session, track_id)
    return jsonify({"schema": "track_identity_v1", **identity.to_dict()})


@triad_bp.route("/api/track/<int:track_id>/state")
def track_state_api(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    _, state, recent = _load_identity_and_state(track_id)
    payload = state.to_dict()
    payload["recent_triads"] = recent
    return jsonify(payload)


@triad_bp.route("/api/view/projections")
def list_view_projections():
    return jsonify({"schema": "view_projections_v1", "projections": registry.describe()})


@triad_bp.route("/api/track/<int:track_id>/view")
@triad_bp.route("/api/track/<int:track_id>/projection/<string:projection>")
def track_view_api(track_id: int, projection: Optional[str] = None):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    identity, state, recent = _load_identity_and_state(track_id)
    theme = request.args.get("theme", "emoji")
    ctx = ViewContext.from_parts(identity, state, recent_triads=recent, theme=theme)
    payload = resolve_view_response(
        ctx,
        projections_raw=request.args.get("projections"),
        single=projection,
    )
    return jsonify(payload)


@triad_bp.route("/api/track/<int:track_id>/soul")
def track_soul(track_id: int):
    """Legacy-compatible view payload — names from TrackIdentity only."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    return jsonify(build_track_soul_payload(track_id, replay=_replay_flag()))


@triad_bp.route("/api/track/<int:track_id>/soul/view")
def track_soul_view(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    identity, state, recent = _load_identity_and_state(track_id)
    ctx = ViewContext.from_parts(identity, state, recent_triads=recent)
    return jsonify(registry.render("soul", ctx))


@triad_bp.route("/api/track/<int:track_id>/soul/present")
def track_soul_present(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    theme = request.args.get("theme", "emoji")
    identity, state, recent = _load_identity_and_state(track_id)
    ctx = ViewContext.from_parts(identity, state, recent_triads=recent, theme=theme)
    return jsonify(registry.render("soul_present", ctx))


@triad_bp.route("/api/track/<int:track_id>/energy/proof")
@triad_bp.route("/api/track/<int:track_id>/energy/view")
def track_energy_proof(track_id: int):
    """Visual proof layer — EnergyBundle + UI physics (derived, never stored)."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    identity, state, _ = _load_identity_and_state(track_id)
    ctx = ViewContext.from_parts(identity, state)
    return jsonify(registry.render("energy", ctx))


@triad_bp.route("/api/track/<int:track_id>/analytics")
def track_analytics_api(track_id: int):
    """Track Analytics Frame — normalized chart primitives (not raw soul/view JSON)."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    _, state, _ = _load_identity_and_state(track_id)
    frame = enrich_frame_with_field_physics(build_analytics_frame_from_state(state))
    return jsonify(frame)


@triad_bp.route("/api/track/<int:track_id>/charts")
def track_charts_api(track_id: int):
    """Chart series — TAF + optional time-series history (?history=0 to disable)."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    _, state, _ = _load_identity_and_state(track_id)
    frame = build_analytics_frame_from_state(state)
    history = None
    if request.args.get("history", "1").lower() not in ("0", "false", "no"):
        try:
            days = request.args.get("days", type=int) or 39
            history = fetch_track_progression_history(
                db.session,
                track_id,
                num_days=max(7, min(days, 120)),
            )
            history = merge_history_with_frame(history, frame)
        except Exception as exc:
            history = {"error": str(exc), "labels": [frame.get("as_of") or "now"]}
    field_weight = parse_field_weight(request.args.get("field_weight", 1))
    triad_events = fetch_listen_triad_events(int(track_id))
    return jsonify(
        build_chart_series(
            frame,
            history=history,
            field_weight=field_weight,
            triad_events=triad_events,
        )
    )


@triad_bp.route("/api/track/<int:track_id>/history")
@triad_bp.route("/api/track/<int:track_id>/analytics/history")
def track_analytics_history(track_id: int):
    """Raw progression history arrays (for custom chart clients)."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    days = request.args.get("days", type=int) or 39
    hist = fetch_track_progression_history(
        db.session,
        track_id,
        num_days=max(7, min(days, 120)),
    )
    return jsonify(hist)


@triad_bp.route("/api/track/<int:track_id>/soul/bundle")
def track_soul_bundle(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    theme = request.args.get("theme", "emoji")
    identity, state, recent = _load_identity_and_state(track_id)
    ctx = ViewContext.from_parts(identity, state, recent_triads=recent, theme=theme)
    return jsonify(registry.render("bundle", ctx))


@triad_bp.route("/api/track/<int:track_id>/triad")
def track_triad_feed(track_id: int):
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"error": "track not found"}), 404
    identity, state, recent = _load_identity_and_state(track_id)
    return jsonify({
        "track_id": track_id,
        "track_code": identity.code,
        "track_title": identity.code,
        "display_title": identity.title,
        "creator": identity.creator,
        "recent_triads": recent,
        "triad_metrics": dict(state.triad),
    })
