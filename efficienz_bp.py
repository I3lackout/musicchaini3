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
    payload = UserEffectificienty._history_from_effectificienty(current_user, mode="efficienz")
    return jsonify(payload)


@efficienz_bp.route("/efficienz")
@login_required
def legacy_efficienz_redirect():
    return redirect(url_for("effectificienty.effectificienty", _anchor="efficient-canvas"))
