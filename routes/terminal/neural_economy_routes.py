"""Neural Economy Layer API routes."""

from __future__ import annotations

import logging

from flask import Blueprint, jsonify, render_template

from extensions import db
from musicchain.core.neural_economy_layer import (
    NEL_VERSION,
    build_network_snapshot,
    build_track_neural_profile,
    neural_economy_decay_job,
)

logger = logging.getLogger(__name__)

neural_economy_bp = Blueprint('neural_economy', __name__)


@neural_economy_bp.route('/neural-economy', methods=['GET'])
def neural_economy_page():
    snapshot = build_network_snapshot(db.session, limit=20)
    return render_template(
        'neural_economy_terminal.html',
        snapshot=snapshot,
        version=NEL_VERSION,
    )


@neural_economy_bp.route('/api/neural-economy/network', methods=['GET'])
def neural_economy_network_api():
    return jsonify(build_network_snapshot(db.session, limit=25))


@neural_economy_bp.route('/api/neural-economy/track/<int:track_id>', methods=['GET'])
def neural_economy_track_api(track_id: int):
    return jsonify(build_track_neural_profile(db.session, track_id))


def register_neural_economy_routes(app):
    if neural_economy_bp.name in app.blueprints:
        return
    app.register_blueprint(neural_economy_bp)
    logger.info('✅ Neural Economy Layer routes registered')


__all__ = [
    'neural_economy_bp',
    'register_neural_economy_routes',
    'neural_economy_decay_job',
]
