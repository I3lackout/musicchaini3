from flask import Blueprint, render_template, session
from flask_login import  current_user

effectificienty_bp = Blueprint('effectificienty', __name__)

@effectificienty_bp.route("/effectificienty/") 
def effectificienty():
    title = "MusicChain-Effectificienty"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')  
    return render_template('effectificienty.html', title=title, user=user, user_status=user_status)
