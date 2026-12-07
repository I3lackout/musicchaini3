from flask import Blueprint, jsonify, redirect, url_for
from flask_login import current_user, login_required
from blockchain_models import UserEffectificienty

efficienz_bp = Blueprint("efficienz", __name__)

@efficienz_bp.route("/efficienz/")
@login_required
def efficienz():
    return redirect(url_for("effectificienty.effectificienty", _anchor="efficient-canvas"))

@efficienz_bp.route("/efficienz/data")
@login_required
def efficienz_data():
    return jsonify(UserEffectificienty.history_payload(current_user, mode="efficienz", days=31))

@efficienz_bp.route("/efficienz/data/full")
@login_required
def efficienz_data_full():
    return jsonify(UserEffectificienty.full_history_payload(current_user, mode="efficienz"))

@efficienz_bp.route("/efficienz")
@login_required
def legacy_efficienz_redirect():
    return redirect(url_for("effectificienty.effectificienty", _anchor="efficient-canvas"))
