from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import logout_user, current_user, login_required
from blockchain_models import User

user_bp = Blueprint('user', __name__)


