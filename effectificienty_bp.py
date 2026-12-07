from flask import Blueprint, render_template, jsonify, redirect, url_for
from flask_login import login_required, current_user
from blockchain_models import db, User, UserEffectificienty

effectificienty_bp = Blueprint('effectificienty', __name__)

@effectificienty_bp.route("/effectificienty/")
@login_required
def effectificienty():
    return render_template("metrics.html", title="MusicChain-Your Effectificienty Progression")

@effectificienty_bp.route("/effectificienty/data")
@login_required
def effectificienty_data():
    user = current_user
    history = (
        UserEffectificienty.query
        .filter_by(user_id=user.id)
        .order_by(UserEffectificienty.timestamp.asc())
        .all()
    )
    data = [
        {
            "timestamp": e.timestamp.strftime("%Y-%m-%d"),
            "score": e.score
        } for e in history
    ]
    return jsonify(data)

@effectificienty_bp.route("/effectificienty")
@login_required
def effectificienty_redirect():
    return redirect(url_for('effectificienty.effectificienty'))