from flask import Blueprint, request, jsonify, current_app, render_template
from extensions import db, csrf
from blockchain_models import ReservoirEvent
import hmac
import hashlib

reservoir_bp = Blueprint("reservoir_bp", __name__, url_prefix="/reservoir")


def _verify_signature(body: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False
    mac = hmac.new(secret.encode(), body, hashlib.sha256)
    return hmac.compare_digest(mac.hexdigest(), signature)


@reservoir_bp.route("/events", methods=["POST"])
@csrf.exempt
def reservoir_events():
    secret = current_app.config.get("RESERVOIR_WEBHOOK_SECRET", "")
    signature = request.headers.get("X-Reservoir-Signature", "")
    payload = request.get_data()
    if secret and not _verify_signature(payload, signature, secret):
        return jsonify({"error": "Invalid signature"}), 403

    data = request.get_json(silent=True) or {}
    event_type = data.get("event", "unknown")
    db.session.add(ReservoirEvent(event_type=event_type, payload=data))
    db.session.commit()
    current_app.logger.info("Reservoir event recorded: %s", event_type)
    return jsonify({"status": "ok"}), 200


@reservoir_bp.route("/dashboard")
def reservoir_dashboard():
    events = (
        ReservoirEvent.query.order_by(ReservoirEvent.created_at.desc())
        .limit(12)
        .all()
    )
    summary = (
        db.session.query(
            ReservoirEvent.event_type,
            db.func.count(ReservoirEvent.id).label("total"),
        )
        .group_by(ReservoirEvent.event_type)
        .order_by(db.func.count(ReservoirEvent.id).desc())
        .limit(5)
        .all()
    )
    graphql_endpoint = current_app.config.get("GRAPHQL_ENDPOINT", "")
    return render_template(
        "reservoir_overview.html",
        events=events,
        summary=summary,
        graphql_endpoint=graphql_endpoint,
    )
