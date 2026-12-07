from flask import Blueprint, render_template, session
from flask_login import  current_user

search_bp = Blueprint('search', __name__)

@search_bp.route("/search/")
def search():
    title = "MusicChain-Search"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')  
    init_search_database()
    return render_template('search.html', title=title, user=user, user_status=user_status)