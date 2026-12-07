from flask import Blueprint, render_template, session, flash
from flask_login import current_user, login_required

attention_bp = Blueprint('attention', __name__)

@attention_bp.route("/attention/")
def attention():
    title = "❗❗ MusicChain-Attention ❗❗"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')

    return render_template('attention.html', 
                           title=title, 
                           user=user, 
                           user_status=user_status
                            )
