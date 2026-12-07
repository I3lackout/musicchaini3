# routes/in_depth_score_board.py

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import json

in_depth_score_board_bp = Blueprint('in_depth_score_board', __name__)

@in_depth_score_board_bp.route('/in-depth-score-board')
@login_required
def in_depth_score_board():
    user = current_user

    # === Example daily data (replace with your real model logic) ===
    today_data = {
        "logins": 13,
        "interactions": 5,
        "playtime": 31,
        "fuel": 0.0003,
        "gas": 0.0002,
        "mccc": 0.0002,
        "chain_gain": 0.0001,
        "listener_gain": 0.00015,
        "creator_gain": 0.00005
    }

    # === Example 13-day progression (reuse blockchain logic) ===
    progression = []
    for i in range(13):
        date = (datetime.utcnow() - timedelta(days=i)).strftime('%Y-%m-%d')
        progression.append({
            "date": date,
            "fuel": 0.0001 + i * 0.00002,
            "gas": 0.00005 + i * 0.00001,
            "mccc": 0.00008 + i * 0.000015,
            "playtime": 20 + i,
            "interactions": 5 + (i % 3)
        })

    progression.reverse()  # oldest → newest for Chart.js

    return render_template(
        "in_depth_score_board.html",
        user=user,
        today_data=today_data,
        progression_json=json.dumps(progression)
    )
