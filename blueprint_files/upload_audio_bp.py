from flask import Blueprint, render_template, session, redirect, url_for
from flask_login import current_user

upload_audio_bp = Blueprint('upload_audio', __name__)

@upload_audio_bp.route("/upload_audio/") 
def upload_audio():
    title = "MusicChain-upload_audio"
    user_status = session.get('user_status')
    if current_user.is_authenticated:
        user = current_user
        return render_template('upload_audio.html', title=title, user=user, user_status=user_status)
    return render_template('manuel1.html', title=title, user=None, user_status=user_status)