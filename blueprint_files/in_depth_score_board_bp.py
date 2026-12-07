# routes/in_depth_score_board.py

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import json

in_depth_score_board_bp = Blueprint('in_depth_score_board', __name__)

