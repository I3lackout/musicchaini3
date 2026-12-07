from flask import Blueprint, jsonify, redirect, url_for
from flask_login import current_user, login_required
from blockchain_models import UserEffectificienty

effectivity_bp = Blueprint("effectivity", __name__)

@effectivity_bp.route("/effectivity/")
@login_required
def effectivity():
    return redirect(url_for("effectificienty.effectificienty", _anchor="effectiv-canvas"))

@effectivity_bp.route("/effectivity/data")
@login_required
def effectivity_data():
    return jsonify(UserEffectificienty.history_payload(current_user, mode="effectivity", days=31))

@effectivity_bp.route("/effectivity/data/full")
@login_required
def effectivity_data_full():
    return jsonify(UserEffectificienty.full_history_payload(current_user, mode="effectivity"))

@effectivity_bp.route("/effectivity")
@login_required
def legacy_effectivity_redirect():
    return redirect(url_for("effectificienty.effectificienty", _anchor="effectiv-canvas"))
