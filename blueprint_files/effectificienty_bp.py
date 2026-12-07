from flask import Blueprint, jsonify, redirect, render_template, session, url_for
from flask_login import current_user, login_required
from blockchain_models import UserEffectificienty

effectificienty_bp = Blueprint("effectificienty", __name__)

@effectificienty_bp.route("/effectificienty/")
@login_required
def effectificienty():
    title = "MusicChain-Effectificienty"
    session.modified = True
    try:
        bootstrap_data = {
            "progressChart": {
                "days31": UserEffectificienty.history_payload(current_user, mode="composite", days=31),
                "full": UserEffectificienty.full_history_payload(current_user, mode="composite"),
            },
            "effectivCanvas": {
                "days31": UserEffectificienty.history_payload(current_user, mode="effectivity", days=31),
                "full": UserEffectificienty.full_history_payload(current_user, mode="effectivity"),
            },
            "efficientCanvas": {
                "days31": UserEffectificienty.history_payload(current_user, mode="efficienz", days=31),
                "full": UserEffectificienty.full_history_payload(current_user, mode="efficienz"),
            },
        }
    except Exception:
        bootstrap_data = {}
    return render_template(
        "effectificienty.html",
        title=title,
        user=current_user,
        user_status=session.get("user_status"),
        bootstrap_data=bootstrap_data,
    )

@effectificienty_bp.route("/effectificienty/data")
@login_required
def effectificienty_data():
    return jsonify(UserEffectificienty.history_payload(current_user, mode="composite", days=31))

@effectificienty_bp.route("/effectificienty/data/full")
@login_required
def effectificienty_data_full():
    return jsonify(UserEffectificienty.full_history_payload(current_user, mode="composite"))

@effectificienty_bp.route("/effectificienty")
@login_required
def legacy_effectificienty_redirect():
    return redirect(url_for("effectificienty.effectificienty"))
