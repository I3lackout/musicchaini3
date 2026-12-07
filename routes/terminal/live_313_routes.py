"""Live-313 resource terminal routes."""

from __future__ import annotations

import logging

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from extensions import db

logger = logging.getLogger(__name__)

from musicchain.core.live_resource_terminal import (
    LIVE_313_LIMIT,
    UI_REFRESH_INTERVAL_SEC,
    build_track_follow_panel,
    build_user_followed_tracks_panel,
    get_live_resource_cache,
    live_313_cache_refresh_job,
)
try:
    from musicchain.core.matrix_chronicle import (
        build_heatmap_data,
        build_monthly_matrix,
        get_chronicle_events,
        get_chronicle_page_detail,
        get_chronicle_pages,
        get_track_chronicle_history,
    )
    _CHRONICLE_AVAILABLE = True
except ImportError as _chronicle_import_exc:
    logger.warning("matrix_chronicle module unavailable: %s", _chronicle_import_exc)
    _CHRONICLE_AVAILABLE = False

    def build_heatmap_data(session, *, days=90):
        return {"error": "Chronicle module not deployed"}

    def build_monthly_matrix(session, year, month):
        return {"error": "Chronicle module not deployed", "tracks": [], "formula": ""}

    def get_chronicle_events(session, *, limit=50, track_id=None, event_type=None):
        return []

    def get_chronicle_page_detail(session, page_number):
        return None

    def get_chronicle_pages(session, *, limit=20, offset=0):
        return []

    def get_track_chronicle_history(session, track_id, *, limit=50):
        return {"passport": None, "history": [], "title": ""}

from musicchain.core.matrix_flow_terminal import (
    MATRIX_UI_REFRESH_SEC,
    build_matrix_payload,
    matrix_flow_cache_refresh_job,
)
from musicchain.core.track_hunter import claim_hunter_reward
from musicchain.core.track_resonance import activate_resonance_charges

live_313_bp = Blueprint('live_313', __name__)


@live_313_bp.route('/live-313', methods=['GET'], endpoint='live_313_terminal')
def live_313_terminal():
    cache = get_live_resource_cache()
    payload = cache.refresh_if_stale(db.session)
    return render_template(
        'live_313_terminal.html',
        refresh_sec=UI_REFRESH_INTERVAL_SEC,
        limit=LIVE_313_LIMIT,
        initial_network=payload.get('network', {}),
    )


@live_313_bp.route('/live-313/matrix', methods=['GET'], endpoint='live_313_matrix')
def live_313_matrix():
    track_id = request.args.get('track_id', type=int)
    return render_template(
        'live_313_matrix.html',
        refresh_sec=MATRIX_UI_REFRESH_SEC,
        track_id=track_id,
    )


@live_313_bp.route('/live-313/chronicle', methods=['GET'], endpoint='live_313_chronicle')
def live_313_chronicle():
    import traceback

    from flask import current_app

    track_id = request.args.get('track_id', type=int)
    try:
        return render_template(
            'live_313_chronicle.html',
            track_id=track_id,
        )
    except Exception:
        logger.exception("live_313_chronicle render failed (track_id=%s)", track_id)
        if current_app.debug:
            return f"<pre>{traceback.format_exc()}</pre>", 500
        try:
            return render_template('500.html'), 500
        except Exception:
            return "Internal Server Error", 500


def _chronicle_api_guard():
    if _CHRONICLE_AVAILABLE:
        return None
    return jsonify({'error': 'Chronicle module not deployed on this server'}), 503


@live_313_bp.route('/api/live-313/chronicle/pages', methods=['GET'])
def live_313_chronicle_pages_api():
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    limit = min(100, request.args.get('limit', 20, type=int) or 20)
    offset = max(0, request.args.get('offset', 0, type=int) or 0)
    try:
        pages = get_chronicle_pages(db.session, limit=limit, offset=offset)
    except Exception:
        logger.exception("live_313_chronicle_pages_api failed")
        return jsonify({'error': 'Chronicle data unavailable', 'pages': [], 'limit': limit, 'offset': offset}), 200
    return jsonify({
        'pages': pages,
        'limit': limit,
        'offset': offset,
    })


@live_313_bp.route('/api/live-313/chronicle/page/<int:page_number>', methods=['GET'])
def live_313_chronicle_page_api(page_number: int):
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    try:
        detail = get_chronicle_page_detail(db.session, page_number)
    except Exception:
        logger.exception("live_313_chronicle_page_api failed page=%s", page_number)
        return jsonify({'error': 'Chronicle data unavailable'}), 200
    if not detail:
        return jsonify({'error': 'Page not found'}), 404
    return jsonify(detail)


@live_313_bp.route('/api/live-313/chronicle/events', methods=['GET'])
def live_313_chronicle_events_api():
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    limit = min(200, request.args.get('limit', 50, type=int) or 50)
    track_id = request.args.get('track_id', type=int)
    event_type = request.args.get('type')
    try:
        events = get_chronicle_events(
            db.session,
            limit=limit,
            track_id=track_id,
            event_type=event_type,
        )
    except Exception:
        logger.exception("live_313_chronicle_events_api failed")
        events = []
    return jsonify({'events': events})


@live_313_bp.route('/api/live-313/chronicle/track/<int:track_id>', methods=['GET'])
def live_313_chronicle_track_api(track_id: int):
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    limit = min(200, request.args.get('limit', 50, type=int) or 50)
    try:
        payload = get_track_chronicle_history(db.session, track_id, limit=limit)
    except Exception:
        logger.exception("live_313_chronicle_track_api failed track_id=%s", track_id)
        payload = {'passport': None, 'history': [], 'title': ''}
    return jsonify(payload)


@live_313_bp.route('/api/live-313/chronicle/monthly', methods=['GET'])
def live_313_chronicle_monthly_api():
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    if not year or not month:
        from datetime import datetime
        now = datetime.utcnow()
        year = year or now.year
        month = month or now.month
    try:
        payload = build_monthly_matrix(db.session, year, month)
    except Exception:
        logger.exception("live_313_chronicle_monthly_api failed")
        payload = {'tracks': [], 'formula': '', 'error': 'Chronicle data unavailable'}
    return jsonify(payload)


@live_313_bp.route('/api/live-313/chronicle/heatmap', methods=['GET'])
def live_313_chronicle_heatmap_api():
    blocked = _chronicle_api_guard()
    if blocked:
        return blocked
    days = min(365, request.args.get('days', 90, type=int) or 90)
    try:
        payload = build_heatmap_data(db.session, days=days)
    except Exception:
        logger.exception("live_313_chronicle_heatmap_api failed")
        payload = {'error': 'Chronicle data unavailable', 'days': []}
    return jsonify(payload)


@live_313_bp.route('/api/live-313/matrix', methods=['GET'])
def live_313_matrix_api():
    track_id = request.args.get('track_id', type=int)
    cache = get_live_resource_cache()
    live_payload = cache.refresh_if_stale(db.session)
    payload = build_matrix_payload(db.session, track_id=track_id, live313_payload=live_payload)
    return jsonify(payload)


@live_313_bp.route('/api/track/<int:track_id>/pressure', methods=['GET'])
@live_313_bp.route('/track/<int:track_id>/pressure', methods=['GET'])
def track_boom_pressure(track_id: int):
    from blockchain_models import TrackPressureState

    state = db.session.query(TrackPressureState).filter_by(track_id=track_id).first()
    if not state:
        return jsonify({
            'track_id': track_id,
            'pressure': 0.0,
            'momentum': 0.0,
            'heat': 'dormant',
            'heat_state': 'dormant',
            'glow': 0.0,
            'glow_intensity': 0.0,
        })
    return jsonify(state.to_api_dict())


@live_313_bp.route('/api/live-313/cache', methods=['GET'])
def live_313_cache_api():
    cache = get_live_resource_cache()
    payload = cache.refresh_if_stale(db.session)
    enriched = {**payload, 'tracks_by_id': cache.tracks_by_id}
    follow_ids = request.args.get('follow', '')
    follow_track_ids = []
    if follow_ids:
        for part in follow_ids.split(','):
            part = part.strip()
            if part.isdigit():
                follow_track_ids.append(int(part))

    follow_panels = []
    user_id = current_user.id if current_user.is_authenticated else None
    for tid in follow_track_ids[:6]:
        follow_panels.append(build_track_follow_panel(db.session, tid, enriched, user_id=user_id))

    my_followed_tracks = None
    my_followed_count = 0
    if current_user.is_authenticated:
        my_followed_tracks = build_user_followed_tracks_panel(
            db.session,
            current_user.id,
            enriched,
        )
        my_followed_count = len(my_followed_tracks)

    return jsonify({
        **payload,
        'follow_panels': follow_panels,
        'my_followed_tracks': my_followed_tracks,
        'my_followed_count': my_followed_count,
    })


@live_313_bp.route('/api/live-313/track/<int:track_id>', methods=['GET'])
def live_313_track_detail(track_id: int):
    cache = get_live_resource_cache()
    payload = cache.get_payload() or cache.refresh_if_stale(db.session)
    panel = build_track_follow_panel(
        db.session,
        track_id,
        payload,
        user_id=current_user.id if current_user.is_authenticated else None,
    )
    if panel.get('error'):
        return jsonify(panel), 404
    return jsonify(panel)


@live_313_bp.route('/api/live-313/resonance/activate', methods=['POST'])
@login_required
def live_313_activate_resonance():
    data = request.get_json(silent=True) or {}
    track_id = data.get('track_id') or request.form.get('track_id')
    count = int(data.get('count') or request.form.get('count') or 1)

    if not track_id:
        return jsonify({'ok': False, 'error': 'track_id required'}), 400

    from blockchain_models import Track

    track = db.session.get(Track, int(track_id))
    if not track:
        return jsonify({'ok': False, 'error': 'Track not found'}), 404
    if track.user_id != current_user.id:
        return jsonify({'ok': False, 'error': 'Only the track creator can activate crystals'}), 403

    result = activate_resonance_charges(db.session, track.id, current_user.id, count=count)
    if not result.get('ok'):
        return jsonify(result), 400

    db.session.commit()
    return jsonify(result)


@live_313_bp.route('/api/live-313/hunter/claim', methods=['POST'])
@login_required
def live_313_claim_hunter():
    data = request.get_json(silent=True) or {}
    track_id = data.get('track_id') or request.form.get('track_id')
    if not track_id:
        return jsonify({'ok': False, 'error': 'track_id required'}), 400

    result = claim_hunter_reward(db.session, current_user.id, int(track_id))
    if not result.get('ok'):
        return jsonify(result), 400
    db.session.commit()
    return jsonify(result)


def register_live_313_routes(app):
    if live_313_bp.name in app.blueprints:
        return
    app.register_blueprint(live_313_bp)
    logger.info('✅ Live-313 terminal routes registered at /live-313')


__all__ = [
    'live_313_bp',
    'register_live_313_routes',
    'live_313_cache_refresh_job',
    'matrix_flow_cache_refresh_job',
]
