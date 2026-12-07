from flask import Blueprint, render_template, session, request
from flask_login import current_user, login_required
from urllib.parse import unquote_plus
from sqlalchemy import func
from blockchain_models import Track

charts_bp = Blueprint('charts', __name__)

@charts_bp.route("/charts", methods=["GET"])
@login_required
def charts():
    title = "🔥 MusicChain-Charts 🔥"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')

    # --- Genre filtering ---
    genre_param = request.args.get('genre', '').strip()
    decoded_genre = unquote_plus(genre_param) if genre_param else ''
    base_genre = decoded_genre.split()[0] if decoded_genre else ''

    # --- Query tracks by genre (MariaDB safe) ---
    query = Track.query
    if base_genre:
        query = query.filter(Track.genre.ilike(f'%{base_genre}%'))

    # Order by playtime or attraction, limit results
    tracks = (
        query.order_by(func.ifnull(Track.playtime, 0).desc())
        .limit(50)
        .all()
    )

    # --- Render page ---
    return render_template(
        'charts.html',
        title=title,
        user=user,
        user_status=user_status,
        tracks=tracks,
        tracks_by_genre=decoded_genre
    )
