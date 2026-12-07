from flask import Blueprint, jsonify, redirect, render_template, session, url_for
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
    payload = UserEffectificienty._history_from_effectificienty(current_user, mode="effectivity")
    return jsonify(payload)


@effectivity_bp.route("/effectivity")
@login_required
def legacy_effectivity_redirect():
    return redirect(url_for("effectificienty.effectificienty", _anchor="effectiv-canvas"))
