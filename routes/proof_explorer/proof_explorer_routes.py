"""
Phase 17.3 — Proof Explorer UI and JSON API pages.

HTML explorer at ``/proof-explorer``; wires and reuses Economic VM API routes
(``/api/v1/*``) when registered on the Flask application.
"""

from __future__ import annotations

import logging
from typing import Any

from flask import Blueprint, render_template

logger = logging.getLogger(__name__)

proof_explorer_bp = Blueprint(
    "proof_explorer",
    __name__,
    url_prefix="/proof-explorer",
)


class _NonClosingSession:
    """Proxy around Flask-SQLAlchemy's scoped db.session so route cleanup does not close it."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def __getattr__(self, item: str) -> Any:
        return getattr(self._session, item)

    def close(self) -> None:
        return None


def _get_flask_db_session() -> _NonClosingSession:
    from extensions import db

    return _NonClosingSession(db.session)


@proof_explorer_bp.record_once
def _register_economic_vm_api(state: Any) -> None:
    app = state.app
    existing_rules = {rule.rule for rule in app.url_map.iter_rules()}
    if "/api/v1/audit/status" in existing_rules:
        return

    try:
        from musicchain.adapters.economic_vm_routes import register_economic_vm_routes

        register_economic_vm_routes(app, _get_flask_db_session, api_type="flask")
        logger.info("Economic VM Proof Explorer API routes registered on Flask app")
    except Exception as exc:
        logger.warning("Failed to register Economic VM API routes: %s", exc)


@proof_explorer_bp.route("/")
def index():
    title = "Economic VM Proof Explorer"
    return render_template(
        "proof_explorer/index.html",
        title=title,
        active_pe_tab="epochs",
    )


@proof_explorer_bp.route("/epoch/<int:epoch_id>")
def epoch_detail(epoch_id: int):
    title = f"Epoch {epoch_id} — Proof Explorer"
    return render_template(
        "proof_explorer/epoch_detail.html",
        title=title,
        epoch_id=epoch_id,
        active_pe_tab="epochs",
    )


@proof_explorer_bp.route("/transition/<int:edge_sequence>")
def transition_detail(edge_sequence: int):
    title = f"Transition #{edge_sequence} — Proof Explorer"
    return render_template(
        "proof_explorer/transition_proof.html",
        title=title,
        edge_sequence=edge_sequence,
        active_pe_tab="epochs",
    )


@proof_explorer_bp.route("/cfcm")
def cfcm_matrix():
    title = "CFCM Matrix — Proof Explorer"
    return render_template(
        "proof_explorer/cfcm.html",
        title=title,
        active_pe_tab="cfcm",
    )
