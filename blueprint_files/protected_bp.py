from flask import Blueprint, render_template
from flask_login import login_required, current_user

protected_bp = Blueprint('protected', __name__)

@protected_bp.route('/protected')
@login_required
def protected():
    return render_template('protected.html', user=current_user)