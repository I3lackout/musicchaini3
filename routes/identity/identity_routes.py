"""Creator Identity Chain API routes."""

from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from extensions import db
from routes.helpers.helpers_complete import safe_commit

logger = logging.getLogger(__name__)

identity_bp = Blueprint("identity", __name__, url_prefix="/api/identity")


def _models():
    from blockchain_models import Track, TransactionModel, User
    from musicchain.models.identity_chain_store import (
        CreatorAttestationRow,
        CreatorIdentityClaimRow,
        CreatorIdentityProofRow,
        CreatorIdentityRow,
    )

    return {
        "User": User,
        "Track": Track,
        "TransactionModel": TransactionModel,
        "CreatorIdentityRow": CreatorIdentityRow,
        "CreatorIdentityClaimRow": CreatorIdentityClaimRow,
        "CreatorIdentityProofRow": CreatorIdentityProofRow,
        "CreatorAttestationRow": CreatorAttestationRow,
    }


def _identity_json_error(exc: Exception, *, action: str = "identity"):
    """Return JSON (never HTML) for identity API failures."""
    logger.exception("%s failed: %s", action, exc)
    try:
        db.session.rollback()
    except Exception:
        pass
    msg = str(exc) or exc.__class__.__name__
    low = msg.lower()
    if "no such table" in low or ("creator_identity" in low and "does not exist" in low):
        msg = (
            "Identity tables are missing. On the server run: "
            "python3 scripts/ensure_identity_chain_tables.py"
        )
    elif "identity_pressure" in low or "unknown column" in low:
        msg = (
            "Identity schema needs an update. On the server run: "
            "python3 scripts/ensure_identity_chain_tables.py"
        )
    return jsonify({"ok": False, "error": msg}), 500


@identity_bp.route("/me", methods=["GET"])
@login_required
def identity_me():
    from musicchain.identity.creator_identity import build_identity_init_payload, recompute_identity

    try:
        models = _models()
        payload = recompute_identity(db.session, current_user.id, models)
        init_payload = build_identity_init_payload(
            db.session,
            current_user.id,
            models,
            viewer_id=current_user.id,
        )
        safe_commit(db.session)
        return jsonify({"ok": True, "identity": payload, "init": init_payload})
    except Exception as exc:
        return _identity_json_error(exc, action="identity/me")


@identity_bp.route("/init", methods=["GET"])
@login_required
def identity_init():
    """Verification slots from profile website / Instagram / etc."""
    from musicchain.identity.creator_identity import build_identity_init_payload

    try:
        models = _models()
        payload = build_identity_init_payload(
            db.session,
            current_user.id,
            models,
            viewer_id=current_user.id,
            include_missing=True,
        )
        safe_commit(db.session)
        return jsonify({"ok": True, **payload})
    except Exception as exc:
        return _identity_json_error(exc, action="identity/init")


@identity_bp.route("/user/<username>", methods=["GET"])
def identity_user(username: str):
    """Public identity + verified channels for a creator profile."""
    from musicchain.identity.creator_identity import build_identity_init_payload

    models = _models()
    User = models["User"]
    subject = User.query.filter_by(username=username).first()
    if not subject:
        return jsonify({"ok": False, "error": "user not found"}), 404

    viewer_id = current_user.id if current_user.is_authenticated else None
    payload = build_identity_init_payload(
        db.session,
        subject.id,
        models,
        viewer_id=viewer_id,
        include_missing=viewer_id == subject.id,
    )
    return jsonify({"ok": True, **payload})


@identity_bp.route("/claim", methods=["POST"])
@login_required
def identity_claim():
    """Level 1 — self-claimed track ownership."""
    from musicchain.identity.creator_identity import ensure_creator_identity, recompute_identity

    data = request.get_json(silent=True) or {}
    track_ids = data.get("track_ids") or []
    if isinstance(track_ids, int):
        track_ids = [track_ids]
    claim_text = (data.get("claim_text") or data.get("claim") or "").strip()[:2000]

    models = _models()
    Claim = models["CreatorIdentityClaimRow"]
    identity = ensure_creator_identity(db.session, current_user.id, models)
    if claim_text:
        identity.self_claim_text = claim_text

    added = 0
    for raw_tid in track_ids:
        try:
            tid = int(raw_tid)
        except (TypeError, ValueError):
            continue
        exists = (
            db.session.query(Claim)
            .filter_by(user_id=current_user.id, track_id=tid)
            .first()
        )
        if exists:
            continue
        db.session.add(
            Claim(
                user_id=current_user.id,
                track_id=tid,
                claim_text=claim_text or f"I created track #{tid}",
            )
        )
        added += 1

    payload = recompute_identity(db.session, current_user.id, models)
    safe_commit(db.session)
    return jsonify({"ok": True, "added_claims": added, "identity": payload})


@identity_bp.route("/pubkey", methods=["POST"])
@login_required
def identity_pubkey():
    """Level 5 — register creator signing key fingerprint."""
    from musicchain.identity.creator_identity import ensure_creator_identity, recompute_identity

    data = request.get_json(silent=True) or {}
    pubkey = (data.get("creator_pubkey") or data.get("pubkey") or "").strip()[:128]
    if not pubkey:
        return jsonify({"ok": False, "error": "creator_pubkey required"}), 400

    models = _models()
    identity = ensure_creator_identity(db.session, current_user.id, models)
    identity.creator_pubkey = pubkey
    payload = recompute_identity(db.session, current_user.id, models)
    safe_commit(db.session)
    return jsonify({"ok": True, "identity": payload})


@identity_bp.route("/proof/website", methods=["POST"])
@login_required
def identity_proof_website():
    from musicchain.identity.creator_identity import recompute_identity, verify_website_proof

    data = request.get_json(silent=True) or {}
    url = (data.get("url") or data.get("proof_url") or current_user.website or "").strip()
    if not url:
        return jsonify({"ok": False, "error": "url required"}), 400

    models = _models()
    try:
        result = verify_website_proof(db.session, current_user.id, url, models)
    except Exception as exc:
        logger.warning("website proof failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 400

    payload = recompute_identity(db.session, current_user.id, models)
    safe_commit(db.session)
    return jsonify({"ok": True, "verification": result, "identity": payload})


@identity_bp.route("/proof/hosted", methods=["POST"])
@login_required
def identity_proof_hosted():
    """Option A — verify using MusicChain profile page (auto meta tag)."""
    from musicchain.identity.creator_identity import (
        musicchain_profile_url,
        recompute_identity,
        verify_website_proof,
    )

    data = request.get_json(silent=True) or {}
    save_website = data.get("save_website", True)
    hosted = musicchain_profile_url(
        current_user.username,
        base_url=request.url_root.rstrip("/"),
    )

    models = _models()
    if save_website:
        current_user.website = hosted
        db.session.flush()

    try:
        result = verify_website_proof(db.session, current_user.id, hosted, models)
    except Exception as exc:
        logger.warning("hosted proof failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 400

    payload = recompute_identity(db.session, current_user.id, models)
    safe_commit(db.session)
    return jsonify(
        {
            "ok": True,
            "verification": result,
            "identity": payload,
            "hosted_url": hosted,
        }
    )


@identity_bp.route("/proof/social", methods=["POST"])
@login_required
def identity_proof_social():
    from musicchain.identity.creator_identity import (
        _is_facebook_post_url,
        recompute_identity,
        verify_social_proof,
    )

    data = request.get_json(silent=True) or {}
    url = (data.get("url") or data.get("proof_url") or "").strip()
    platform = (data.get("platform") or "other").strip()[:64]
    post_url = (data.get("post_url") or data.get("post") or "").strip()
    if platform.lower() == "facebook":
        if post_url and _is_facebook_post_url(post_url) and not url:
            url = post_url
        elif post_url and _is_facebook_post_url(post_url) and url and not _is_facebook_post_url(url):
            pass
        elif url and _is_facebook_post_url(url) and not post_url:
            post_url = url
    if not url:
        return jsonify({"ok": False, "error": "url required"}), 400

    models = _models()
    try:
        result = verify_social_proof(
            db.session,
            current_user.id,
            url,
            platform,
            models,
            post_url=post_url,
        )
    except Exception as exc:
        logger.warning("social proof failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 400

    payload = recompute_identity(db.session, current_user.id, models)
    safe_commit(db.session)
    return jsonify({"ok": True, "verification": result, "identity": payload})


@identity_bp.route("/attest/<username>", methods=["POST"])
@login_required
def identity_attest(username: str):
    """Level 3 — creator attests another creator."""
    from musicchain.identity.creator_identity import _attester_weight, recompute_identity

    models = _models()
    User = models["User"]
    Track = models["Track"]
    Attestation = models["CreatorAttestationRow"]

    subject = User.query.filter_by(username=username).first()
    if not subject:
        return jsonify({"ok": False, "error": "user not found"}), 404
    if int(subject.id) == int(current_user.id):
        return jsonify({"ok": False, "error": "cannot attest yourself"}), 400

    attester_uploads = (
        db.session.query(Track.id)
        .filter(
            Track.user_id == current_user.id,
        )
        .limit(1)
        .first()
    )
    if not attester_uploads:
        return jsonify({"ok": False, "error": "only creators with uploads can attest"}), 403

    existing = (
        db.session.query(Attestation)
        .filter_by(attester_id=current_user.id, subject_id=subject.id)
        .first()
    )
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "I know this artist.").strip()[:280]
    weight = _attester_weight(db.session, current_user.id, Track, User)

    if existing:
        existing.weight = weight
        existing.message = message
    else:
        db.session.add(
            Attestation(
                attester_id=current_user.id,
                subject_id=subject.id,
                weight=weight,
                message=message,
            )
        )

    payload = recompute_identity(db.session, subject.id, models)
    safe_commit(db.session)
    return jsonify({"ok": True, "subject": subject.username, "weight": weight, "identity": payload})


@identity_bp.route("/network", methods=["GET"])
def identity_network():
    from musicchain.core.network_terminal import _creator_ids_for_identity
    from musicchain.identity.creator_identity import build_network_identity_payload

    try:
        from blockchain_models import Track

        creators = _creator_ids_for_identity(db.session, Track)
        payload = build_network_identity_payload(db.session, creator_ids=creators)
    except Exception as exc:
        logger.debug("identity network payload failed: %s", exc)
        from musicchain.identity.creator_identity import empty_network_identity_payload

        payload = empty_network_identity_payload()
    return jsonify({"ok": True, "identity_chain": payload})


def register_identity_routes(app):
    if identity_bp.name not in app.blueprints:
        app.register_blueprint(identity_bp)
