# routes.py
from flask import Blueprint, render_template
from blockchain_models import User

user_bp = Blueprint('user', __name__)

@user_bp.route('/users')
def list_users():
    users = User.query.all()
    return render_template('users.html', users=users)