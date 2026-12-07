"""Routes & JSON API for declaring legacy track uploads into Chain Entries."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from extensions import db
from musicchain.core.legacy_upload_chain import (
    declare_legacy_upload_into_chain,
    declare_legacy_uploads_batch,
    list_track_chain_declarations,
)

legacy_chain_bp = Blueprint("legacy_chain", __name__)


@legacy_chain_bp.route("/chain/legacy-uploads", methods=["GET"])
@login_required
def legacy_uploads_studio():
    """Obsidian & Gold Studio view for inspecting and declaring legacy uploads into Chain Entries."""
    is_admin = bool(getattr(current_user, "is_admin", False))
    scope = (request.args.get("scope") or "mine").strip().lower()
    include_all = is_admin and scope == "all"
    snapshot = list_track_chain_declarations(
        db.session,
        user_id=int(current_user.id),
        include_all=include_all,
        limit=150,
    )
    return render_template(
        "legacy_upload_chain.html",
        title="Legacy Upload → Chain Entry Studio | MusicChain i3",
        chain_snapshot=snapshot,
        scope="all" if include_all else "mine",
        is_admin=is_admin,
    )


@legacy_chain_bp.route("/api/chain/legacy-uploads", methods=["GET"])
@login_required
def api_list_legacy_uploads():
    is_admin = bool(getattr(current_user, "is_admin", False))
    scope = (request.args.get("scope") or "mine").strip().lower()
    include_all = is_admin and scope == "all"
    try:
        limit = int(request.args.get("limit") or 100)
    except (TypeError, ValueError):
        limit = 100
    snapshot = list_track_chain_declarations(
        db.session,
        user_id=int(current_user.id),
        include_all=include_all,
        limit=limit,
    )
    return jsonify({"ok": True, "scope": "all" if include_all else "mine", **snapshot}), 200


@legacy_chain_bp.route("/api/chain/legacy-uploads/<int:track_id>/declare", methods=["POST"])
@login_required
def api_declare_legacy_upload(track_id: int):
    payload = request.get_json(silent=True) or {}
    dry_run = bool(payload.get("dry_run", False))
    is_admin = bool(getattr(current_user, "is_admin", False))
    result = declare_legacy_upload_into_chain(
        db.session,
        track_id,
        int(current_user.id),
        dry_run=dry_run,
        allow_admin=is_admin,
        commit=not dry_run,
    )
    return jsonify(result), int(result.get("status_code", 200))


@legacy_chain_bp.route("/api/chain/legacy-uploads/declare-batch", methods=["POST"])
@login_required
def api_declare_legacy_uploads_batch():
    payload = request.get_json(silent=True) or {}
    dry_run = bool(payload.get("dry_run", False))
    is_admin = bool(getattr(current_user, "is_admin", False))
    track_ids = payload.get("track_ids")
    if not isinstance(track_ids, list) or not track_ids:
        return jsonify({"ok": False, "error": "Provide a non-empty track_ids list."}), 400
    result = declare_legacy_uploads_batch(
        db.session,
        track_ids,
        int(current_user.id),
        dry_run=dry_run,
        allow_admin=is_admin,
    )
    return jsonify(result), 200 if result.get("ok") else 207
