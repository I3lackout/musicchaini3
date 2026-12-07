"""
Track management routes module
Handles track listing, track interactions, and track-related functionality
"""

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    session,
    redirect,
    url_for,
    flash,
    abort,
    current_app,
    send_file,
    send_from_directory,
)
from flask_login import login_required, current_user
from sqlalchemy import func
from blockchain_models import (
    db,
    User,
    Track,
    UserLike,
    UserBoost,
    UserComments,
    Commentings,
    Downloadings,
    TrackFollower,
    UserFavourite,
    UserListening,
    create_notification,
)
from datetime import datetime, timedelta
from math import ceil
from urllib.parse import quote_plus, unquote, unquote_plus
import logging
import os

from routes.helpers.helpers_complete import safe_commit
from routes.helpers.track_favourite_economics import preview_favourite_creator_message2

logger = logging.getLogger(__name__)


def _comment_username(user_id):
    if not user_id:
        return "Unknown User"
    author = User.query.get(user_id)
    return author.username if author else "Unknown User"


def _track_display_type(track_obj):
    return track_obj.type or track_obj.track_type or "song"


def _track_owner_stub(track_owner):
    gas_balance = float(getattr(track_owner, "gas_balance", 0) or 0)
    return {"gas_balance": gas_balance}


# Create blueprint
track_bp = Blueprint('track', __name__, url_prefix='/tracks')

# Playlist Models
class Playlist(db.Model):
    __tablename__ = 'playlists'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Advanced features
    is_public = db.Column(db.Boolean, default=False)  # Public/private toggle
    invite_key = db.Column(db.String(32), unique=True)  # Invite key for sharing
    hit_count = db.Column(db.Integer, default=0)  # Track playlist views
    like_count = db.Column(db.Integer, default=0)  # Track playlist likes
    follow_count = db.Column(db.Integer, default=0)  # Track playlist follows
    is_favourited = db.Column(db.Boolean, default=False)  # Favourite toggle

class PlaylistTrack(db.Model):
    __tablename__ = 'playlist_tracks'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    playlist_id = db.Column(db.BigInteger, db.ForeignKey('playlists.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

class PlaylistEarningsWindow(db.Model):
    __tablename__ = 'playlist_earnings_windows'
    
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    playlist_id = db.Column(db.BigInteger, db.ForeignKey('playlists.id'), nullable=False)
    window_start = db.Column(db.DateTime, nullable=False)
    window_end = db.Column(db.DateTime, nullable=False)
    
    # LIA (Playlist Interaction Accumulation) earnings
    lia_accrued_mccc = db.Column(db.Numeric(20, 10), default=0.0)
    lia_accrued_fuel = db.Column(db.Numeric(20, 10), default=0.0)  
    lia_accrued_gas = db.Column(db.Numeric(20, 10), default=0.0)
    lia_points = db.Column(db.Numeric(20, 10), default=0.0)  # Interaction points
    
    # Tracking fields
    total_playlist_seconds = db.Column(db.Numeric(20, 4), default=0.0)  # Total playtime in this playlist
    tracks_played = db.Column(db.Integer, default=0)  # Number of unique tracks played
    interaction_count = db.Column(db.Integer, default=0)  # Number of interactions (skips, likes, etc.)
    
    # Claim tracking
    claimed_at = db.Column(db.DateTime, nullable=True)
    claim_tx_block_id = db.Column(db.Integer, nullable=True)  # Reference to blockchain block
    is_claimed = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint to prevent duplicate windows
    __table_args__ = (
        db.UniqueConstraint('user_id', 'playlist_id', 'window_start', name='unique_user_playlist_window'),
        {'extend_existing': True}
    )

# Helper functions
def get_13_day_window(base_date=None):
    """Calculate deterministic 13-day window start and end"""
    if base_date is None:
        base_date = datetime.utcnow()
    
    # Anchor to project start date (2025-01-01)
    anchor_date = datetime(2025, 1, 1)
    days_since_anchor = (base_date - anchor_date).days
    window_number = days_since_anchor // 13
    
    window_start = anchor_date + timedelta(days=window_number * 13)
    window_end = window_start + timedelta(days=13)
    
    return window_start, window_end

def get_playlist_lia_summary(playlist_id, user_id):
    """Get LIA earnings summary for a playlist"""
    try:
        now = datetime.utcnow()
        current_start, current_end = get_13_day_window(now)
        
        # Get current window
        current_window = PlaylistEarningsWindow.query.filter_by(
            user_id=user_id,
            playlist_id=playlist_id,
            window_start=current_start
        ).first()
        
        # Get available to claim (previous unclaimed windows)
        available_windows = PlaylistEarningsWindow.query.filter(
            PlaylistEarningsWindow.user_id == user_id,
            PlaylistEarningsWindow.playlist_id == playlist_id,
            PlaylistEarningsWindow.window_start < current_start,
            PlaylistEarningsWindow.is_claimed == False
        ).all()
        
        # Calculate totals
        current_mccc = float(current_window.lia_accrued_mccc or 0) if current_window else 0
        current_points = float(current_window.lia_points or 0) if current_window else 0
        current_interactions = current_window.interaction_count if current_window else 0
        
        available_mccc = sum(float(w.lia_accrued_mccc or 0) for w in available_windows)
        available_points = sum(float(w.lia_points or 0) for w in available_windows)
        available_count = len([w for w in available_windows if 
                             (float(w.lia_accrued_mccc or 0) > 0 or 
                              float(w.lia_accrued_fuel or 0) > 0 or 
                              float(w.lia_accrued_gas or 0) > 0)])
        
        return {
            'current_window': {
                'mccc': current_mccc,
                'points': current_points,
                'interactions': current_interactions,
                'window_end': current_end.isoformat(),
                'hours_until_claim': (current_end - now).total_seconds() / 3600 if now < current_end else 0
            },
            'available_to_claim': {
                'mccc': available_mccc,
                'points': available_points,
                'windows_count': available_count
            },
            'has_earnings': current_mccc > 0 or available_mccc > 0
        }
        
    except Exception as e:
        logging.error(f"Error getting playlist LIA summary: {e}")
        return {
            'current_window': {'mccc': 0, 'points': 0, 'interactions': 0},
            'available_to_claim': {'mccc': 0, 'points': 0, 'windows_count': 0},
            'has_earnings': False
        }

@track_bp.route("/", methods=["GET"])
@login_required
def tracks():
    """Display user's tracks"""
    title = "Your Tracks"
    trackname = request.args.get('trackname')

    # Retrieve tracks data, track IDs, and user ID, pass the current user's ID
    tracks_data, track_ids, user_id = fetch_tracks_data(current_user.id)

    # Add default values for missing data
    for track in tracks_data:
        if not track.get('genre'):  # Access 'genre' using the dictionary key
            track['genre'] = 'Unknown Genre'  # Set default genre if missing

    # Get user status from the session
    user_status = session.get('user_status')

    # Fetch users with tracks using explicit onclause
    users_with_tracks = db.session.query(User).join(Track, Track.user_id == User.id).distinct().all()

    # Render the template with processed data
    return render_template(
        'tracks.html',
        title=title,
        user=current_user,
        user_status=user_status,
        tracks_data=tracks_data,
        track_ids=track_ids,
        user_id=user_id,
        trackname=trackname,
        users=users_with_tracks
    )


@track_bp.route("/get_tracks", methods=["GET"])
@login_required
def get_tracks():
    """Get tracks data as JSON"""
    # Call get_tracks_data to retrieve tracks data, track IDs, and user ID
    tracks_data, track_ids, user_id = fetch_tracks_data(current_user.id)

    # Return the tracks data as a JSON response
    return jsonify(tracks_data=tracks_data, track_ids=track_ids, user_id=user_id)


def enrich_track_data(tracks_data, followed_users, include_comments=True):
    from routes.helpers.track_enrichment import apply_track_media_urls

    enriched_data = []

    for track in tracks_data:
        # Initialize a dictionary to hold enriched track data
        enriched_track = {}

        if isinstance(track, dict):
            # If track is a dictionary
            original_url = track.get('waveform_image_filename')  # Safely access the key
            genre = track.get('genre')  # Safely access the genre

            if original_url:
                # Decode %20 to space
                decoded_waveform_filename = unquote(original_url)
                track['waveform_image_url'] = url_for('static', filename='uploads/' + decoded_waveform_filename)

            apply_track_media_urls(track)

            # Retrieve comments for this track
            if include_comments:
                track_comments = UserComments.query.filter_by(track_id=track.get('id')).all()
                comments = [{'user': _comment_username(comment.user_id), 'text': comment.text, 'timestamp': comment.timestamp}
                            for comment in track_comments]
            else:
                comments = track.get('comments', [])

            # Enrich track data with additional information
            enriched_track = {
                **track,
                'is_followed': track.get('user_id') in followed_users,  # Check if the track's user is followed
                'comments': comments,  # Add the retrieved comments
                'genre': genre  # Include the genre
            }

        elif hasattr(track, 'waveform_image_filename'):
            # If track is an object with waveform_image_filename attribute
            original_url = track.waveform_image_filename
            genre = track.genre if hasattr(track, 'genre') else None  # Safely access the genre attribute

            if original_url:
                # Decode %20 to space
                decoded_waveform_filename = unquote(original_url)
                track.waveform_image_url = url_for('static', filename='uploads/' + decoded_waveform_filename)

            video_url, pb_mode = apply_track_media_urls(track)

            # Retrieve comments for this track
            if include_comments:
                track_comments = UserComments.query.filter_by(track_id=track.id).all()
                comments = [{'user': _comment_username(comment.user_id), 'text': comment.text, 'timestamp': comment.timestamp}
                            for comment in track_comments]
            else:
                comments = []

            # Enrich track data with additional information
            enriched_track = {
                **track.__dict__,  # Convert object to dict
                'is_followed': track.user_id in followed_users,  # Check if the track's user is followed
                'comments': comments,  # Add the retrieved comments
                'waveform_image_url': track.waveform_image_url if original_url else None,  # Add waveform image URL if present
                'video_url': video_url,
                'effective_playback_mode': pb_mode,
                'playback_mode': pb_mode,
                'genre': genre  # Include the genre
            }

        # Append the enriched track data to the list
        enriched_data.append(enriched_track)

    return enriched_data

@track_bp.route('/check_audio_files')
def check_audio_files():
    files = os.listdir(current_app.config['UPLOAD_FOLDER'])
    return jsonify(files=files)


@track_bp.route('/api/track_audio/<int:track_id>')
def serve_track_audio(track_id):
    from musicchain.growth.service import user_can_play_track

    track = Track.query.get_or_404(track_id)
    if getattr(track, "is_deleted", False):
        abort(404)
    if not user_can_play_track(track, current_user):
        abort(403)
    if not track.audio_filename:
        abort(404)
    audio_path = os.path.join(current_app.config['UPLOAD_FOLDER'], track.audio_filename)
    if not os.path.exists(audio_path):
        abort(404)
    return send_file(audio_path, as_attachment=False, conditional=True)


@track_bp.route('/api/track_video/<int:track_id>')
def serve_track_video(track_id):
    from musicchain.growth.service import user_can_play_track
    from routes.helpers.track_enrichment import resolve_full_track_video_path

    track = Track.query.get_or_404(track_id)
    if getattr(track, "is_deleted", False):
        abort(404)
    if not user_can_play_track(track, current_user):
        abort(403)
    if track.video_filename:
        video_path = os.path.join(current_app.config['UPLOAD_FOLDER'], track.video_filename)
        if os.path.isfile(video_path):
            return send_file(video_path, mimetype='video/mp4', as_attachment=False, conditional=True)
    rendered_path = resolve_full_track_video_path(track.id, instance_path=current_app.instance_path)
    if rendered_path is not None:
        return send_file(str(rendered_path), mimetype='video/mp4', as_attachment=False, conditional=True)
    abort(404)

@track_bp.route('/tracks/<trackname>/audio')
@track_bp.route('/tracks/<trackname>/video')
def serve_audio_by_name(trackname):
    from musicchain.growth.service import user_can_play_track

    track = Track.query.filter_by(trackname=trackname).first_or_404()
    if getattr(track, "is_deleted", False):
        abort(404)
    if not user_can_play_track(track, current_user):
        abort(403)
    audio_filename = track.audio_filename
    video_filename = track.video_filename

    # Ensure the audio file exists before trying to serve it
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], audio_filename, video_filename)
    if not os.path.isfile(file_path):
        abort(404)  # Return a 404 error if the file doesn't exist

    return send_from_directory(current_app.config['UPLOAD_FOLDER'], audio_filename, video_filename)

# Helper function (would normally be imported from utils)
def fetch_tracks_data(user_id):
    """Fetch tracks data for a user"""
    from routes.user.listening_stats import track_listening_stats_map

    tracks = Track.query.filter_by(user_id=user_id).all()
    track_ids = [t.id for t in tracks]
    listen_stats = track_listening_stats_map(
        track_ids,
        {t.id: (t.listenings or 0) for t in tracks},
    )
    tracks_data = []

    for track in tracks:
        stats = listen_stats.get(
            track.id,
            {"total_listenings": track.listenings or 0, "unique_listeners": 0},
        )
        tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'encoded_title': quote_plus(track.title or ""),
            'genre': track.genre,
            'classification': track.classification,
            'uploaded_at': track.uploaded_at,
            'like_count': track.like_count or 0,
            'boost_count': track.boost_count or 0,
            'listenings': stats["total_listenings"],
            'unique_listeners': stats["unique_listeners"],
        })
    
    return tracks_data, track_ids, user_id

@track_bp.route('/library', methods=['GET', 'POST'], strict_slashes=False)
@login_required
def library():
    from sqlalchemy.orm import aliased  # Fix alias issue
    title = "MusicChain - Library"
    user = current_user
    user_status = session.get('user_status', 'guest')
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param

    # Fetch new backend resource data
    try:
        # Get current balances from correct user fields
        current_balances = {
            'fuel_balance': float(user.fuel_balance or 0),
            'gas_balance': float(user.gas_balance or 0),
            'mccc_balance': float(user.mccc_balance or 0)
        }
        
        from routes.scoreboard.daily_aggregation import get_today_bounds

        today_start, today_end = get_today_bounds()
        
        today_listenings = (
            db.session.query(UserListening)
            .filter(UserListening.user_id == user.id)
            .filter(UserListening.listened_at >= today_start)
            .filter(UserListening.listened_at < today_end)
            .all()
        )

        from routes.helpers.stats_helpers import count_listening_commits

        songs_listened_today = count_listening_commits(
            today_start, today_end, user_id=user.id
        )
        blockchain_commits_today = songs_listened_today
        
        # Get user's tier
        current_tier = getattr(user, 'tier', 0)
        
        user_data = {
            **current_balances,
            'songs_listened_today': songs_listened_today,
            'blockchain_commits_today': blockchain_commits_today,
            'current_tier': current_tier
        }
        
    except Exception as e:
        logger.error(f"Error fetching user resource data: {str(e)}")
        user_data = {
            'fuel_balance': 0,
            'gas_balance': 0,
            'mccc_balance': 0,
            'songs_listened_today': 0,
            'blockchain_commits_today': 0,
            'current_tier': 0
        }

    # Filters from query parameters
    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    subgenre_filter = (request.args.get('subgenre') or '').strip()
    from routes.helpers.library_discovery import (
        DISCOVERY_LANES,
        THERMAL_FILTER_OPTIONS,
        filter_and_rank_library_tracks,
        normalize_discovery_mode,
        normalize_thermal_filter,
    )
    discovery_filter = normalize_discovery_mode(request.args.get('discovery'))
    thermal_filter = normalize_thermal_filter(
        request.args.get('thermal_state') or request.args.get('thermal')
    )

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 13

    # Initial query - simple approach to avoid SQL aliasing issues
    query = db.session.query(Track).filter(Track.is_deleted == False)

    # Track type filter
    if track_type == 'song':
        query = query.filter(Track.type == 'song')
    elif track_type == 'mix':
        query = query.filter(Track.type == 'mix')

    # Video filter
    if has_video == 'video':
        query = query.filter(Track.video_filename.isnot(None))
    elif has_video == 'novideo':
        query = query.filter(Track.video_filename.is_(None))

    # Search filter
    if search_query:
        try:
            if filter_by == 'username':
                # Get user IDs that match the username
                matching_user_ids = [u.id for u in User.query.filter(User.username.ilike(f"%{search_query}%")).all()]
                if matching_user_ids:
                    query = query.filter(Track.user_id.in_(matching_user_ids))
                else:
                    # No matching users, return empty result
                    query = query.filter(Track.user_id == -1)
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Filtering error: {e}")

    # Subgenre filter (classification.subgenre / third_subgenre / version_badges)
    if subgenre_filter:
        try:
            query = query.filter(Track.classification_matches(f"%{subgenre_filter}%"))
        except Exception as e:
            logger.error(f"Subgenre filter error: {e}")

    # Distinct subgenres for the picker
    try:
        subgenre_rows = (
            db.session.query(
                Track.progression_json['classification']['subgenre'].as_string()
            )
            .filter(Track.is_deleted == False)
            .distinct()
            .all()
        )
        subgenre_options = sorted({(row[0] or '').strip() for row in subgenre_rows if row[0]})
    except Exception as e:
        logger.error(f"Subgenre options error: {e}")
        subgenre_options = []

    # Pagination and sorting
    # ---------------------- QUERY + PAGING ----------------
    discovery_meta_by_track = {}
    if discovery_filter or thermal_filter:
        candidate_tracks = query.order_by(Track.uploaded_at.desc()).all()
        ordered_tracks, discovery_meta_by_track = filter_and_rank_library_tracks(
            db.session,
            candidate_tracks,
            discovery=discovery_filter,
            thermal_filter=thermal_filter,
        )
        total_tracks = len(ordered_tracks)
        total_pages = ceil(total_tracks / per_page) if total_tracks else 0
        start_idx = max(0, (page - 1) * per_page)
        tracks_data = ordered_tracks[start_idx : start_idx + per_page]
    else:
        total_tracks = query.count()
        total_pages = ceil(total_tracks / per_page)
        tracks_data = (
            query.order_by(Track.uploaded_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=user.id).all()
    }

    boosted_track_ids = {
        tid for (tid,) in db.session.query(UserBoost.track_id)
        .filter_by(user_id=user.id).all()
    }

    followed_track_ids = {
        tid for (tid,) in db.session.query(TrackFollower.track_id)
        .filter_by(follower_id=user.id).all()
    }

    downloaded_track_ids = {
        tid for (tid,) in db.session.query(Downloadings.track_id)
        .filter_by(user_id=user.id).all()
    }

    commented_track_ids = {
        tid for (tid,) in db.session.query(Commentings.track_id)
        .filter_by(user_id=user.id).all()
    }

    favourited_track_ids = {
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    }

    listened_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    playtimed_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    # --- Get current user's likes ---
    user_likes = db.session.query(UserLike).filter_by(user_id=current_user.id).all()
    current_user_likes = {ul.track_id: ul.like_count for ul in user_likes}

    # --- Get current user's boosts (similar) ---
    user_boosts = db.session.query(UserBoost).filter_by(user_id=current_user.id).all()
    current_user_boosts = {ur.track_id: ur.boost_count for ur in user_boosts}

    # --- Get current user's comments ---
    user_comments = db.session.query(Commentings).filter_by(user_id=current_user.id).all()
    current_user_comments = {uc.track_id: uc.comment_count for uc in user_comments}

    # --- Get current user's downloads ---
    user_downloads = db.session.query(Downloadings).filter_by(user_id=current_user.id).all()
    current_user_downloads = {ud.track_id: ud.download_count for ud in user_downloads}

    user_track_followers = db.session.query(TrackFollower).filter_by(user_id=current_user.id).all()
    current_user_track_followers = {ud.track_id: ud.count for ud in user_track_followers}

    current_user_listens = {
        ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=current_user.id).all()
    }

    user_playtime = db.session.query(UserListening).filter_by(user_id=current_user.id).all()
    current_user_playtime = {ud.track_id: (ud.playtime or 0) for ud in user_playtime}

    processed_tracks_data = []
    total_mccc_listener = total_mccc_creator = total_mccc_chain = total_mccc_combined = 0.0

    from routes.tier.tier_functions import compute_track_reward_totals
    from routes.helpers.playback_thermodynamics import resolve_track_playback_mode
    from routes.user.listening_stats import track_listening_stats_map

    page_track_ids = [t.id for t in tracks_data]
    listen_stats = track_listening_stats_map(
        page_track_ids,
        {t.id: (t.listenings or 0) for t in tracks_data},
    )

    for track in tracks_data:
        # Get the track owner separately
        owner = User.query.get(track.user_id) if track.user_id else None
        
        reward_summary = compute_track_reward_totals(track)
        totals = reward_summary["totals"]
        overall = reward_summary["overall"]
        overall_positive = reward_summary["overall_positive"]
        listener_mccc = round(totals["listener"]["mccc"], 10)
        creator_mccc = round(totals["creator"]["mccc"], 10)
        chain_mccc = round(totals["chain"]["mccc"], 10)
        total_mccc = round(overall_positive["mccc"], 10)

        playtime = track.playtime or 0

        # Determine user actions for this track
        actions = []
        action_sets = {
            'liked': liked_track_ids,
            'boosted': boosted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'is_favourited': favourited_track_ids,
            'listened': listened_track_ids,
            'playtimed': playtimed_track_ids,
        }

        actions = [action for action, id_set in action_sets.items() if track.id in id_set]

        stats = listen_stats.get(
            track.id,
            {"total_listenings": track.listenings or 0, "unique_listeners": 0},
        )
        track_listenings_count = stats["total_listenings"]

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'user_id': owner.id if owner else track.user_id,
            'username': owner.username if owner else "Unknown",
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'classification': track.classification,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'playback_mode': resolve_track_playback_mode(track),
            'video_resolution': getattr(track, 'video_resolution', None),
            'listenings': track_listenings_count,
            'unique_listeners': stats["unique_listeners"],
            'playtime': playtime,
            'like_count': track.like_count,
            'boost_count': track.boost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'reward_totals': totals,
            'reward_overall': overall,
            'reward_overall_positive': overall_positive,
            'reward_breakdown': reward_summary["breakdown"],
            'available_owner_gas': owner.gas_balance or 0,
            'actions': actions,
            'is_favourited': track.id in favourited_track_ids,
        })

        total_mccc_listener += listener_mccc
        total_mccc_creator += creator_mccc
        total_mccc_chain += chain_mccc
        total_mccc_combined += total_mccc

    library_tracks = tracks_data

    # Comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count()).group_by(UserComments.track_id).all()
        )
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_counts = {}

    # Followed track IDs
    try:
        followed_users = {
            follow.followed_id for follow in TrackFollower.query.filter_by(follower_id=user.id).all()
        }
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    from routes.helpers.library_tfps import tfps_for_library_tracks

    tfps_by_track = tfps_for_library_tracks(db.session, enriched_tracks_data)
    if discovery_meta_by_track:
        for track_item in enriched_tracks_data:
            meta = discovery_meta_by_track.get(track_item.get("id"))
            if meta:
                if meta.get("discovery_badge"):
                    track_item["discovery_badge"] = meta["discovery_badge"]
                track_item["creator_track_count"] = meta.get("creator_track_count", 1)
                if not tfps_by_track.get(track_item.get("id")):
                    for k in (
                        "thermal_state",
                        "thermal_badge",
                        "thermal_pressure_name",
                        "thermal_velocity_name",
                        "thermal_direction",
                    ):
                        if meta.get(k):
                            track_item[k] = meta[k]

    # ---------------------- AJAX RETURN -------------------
    # if it’s an XMLHttpRequest (from JS fetch), send only the track list partial
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render_template(
            "partials/library_table.html",
            tracks_data=enriched_tracks_data,
            page=page,
            total_pages=total_pages,
        )

    for track in enriched_tracks_data:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # Fallback first track
    track = enriched_tracks_data[0] if enriched_tracks_data else None
    focus_track = request.args.get('focus_track')
    # Get top tracks by total_mccc
    top_tracks = sorted(enriched_tracks_data, key=lambda x: x['total_mccc'], reverse=True)[:10]

    # Create a mock track object with user attribute for template compatibility
    mock_track = None
    if track:
        mock_track = type('MockTrack', (), {
            'user': type('MockUser', (), {
                'gas_balance': track.get('available_owner_gas', 0)
            })(),
            'id': track.get('id'),
            'title': track.get('title'),
            'artistname': track.get('artistname'),
            'user_id': track.get('user_id')
        })()

    per_track_totals = {}
    soul_by_track = {}
    soul_present_by_track = {}
    energy_proof_by_track = {}
    field_weight = 1
    if enriched_tracks_data:
        from routes.trackblockchain.blockchain_ui_helpers import (
            build_per_track_totals_for_track_ids,
            build_soul_projections_for_trackblocks,
        )

        page_track_ids = [int(t["id"]) for t in enriched_tracks_data if t.get("id") is not None]
        per_track_totals = build_per_track_totals_for_track_ids(page_track_ids)
        projection_blocks = [{"track_id": tid} for tid in page_track_ids]
        if projection_blocks:
            soul_by_track, soul_present_by_track, energy_proof_by_track = (
                build_soul_projections_for_trackblocks(
                    projection_blocks,
                    per_track_totals,
                )
            )


    return render_template(
        'library.html',
        tfps_by_track=tfps_by_track,
        title=title,
        user=user,
        user_data=user_data,
        user_status=user_status,
        track=mock_track,
        tracks_data=enriched_tracks_data,
        search_query=search_query,
        filter_by=filter_by,
        track_type=track_type,
        has_video=has_video,
        subgenre_options=subgenre_options,
        selected_subgenre=subgenre_filter,
        selected_discovery=discovery_filter,
        selected_thermal_state=thermal_filter,
        discovery_lanes=DISCOVERY_LANES,
        thermal_filter_options=THERMAL_FILTER_OPTIONS,
        page=page,
        total_pages=total_pages,
        library_tracks=library_tracks,
        total_mccc_listener=round(total_mccc_listener, 10),
        total_mccc_creator=round(total_mccc_creator, 10),
        total_mccc_chain=round(total_mccc_chain, 10),
        total_mccc_combined=round(total_mccc_combined, 10),
        focus_track=focus_track,
        top_tracks=top_tracks,
        current_user_likes=current_user_likes,
        current_user_boosts=current_user_boosts,
        current_user_comments=current_user_comments,
        current_user_downloads=current_user_downloads,
        current_user_track_followers=current_user_track_followers,
        current_user_listens=current_user_listens,
        current_user_playtime=current_user_playtime,
        per_track_totals=per_track_totals,
        soul_by_track=soul_by_track,
        soul_present_by_track=soul_present_by_track,
        energy_proof_by_track=energy_proof_by_track,
        field_weight=field_weight,
    )


@track_bp.route('/favourite-recordings', methods=['GET', 'POST'])
@login_required
def favourite_recordings():
    try:
        from sqlalchemy.orm import aliased  # Fix alias issue
        title = "MusicChain - Your 🌟 Favourite-Recordings 🌟"
        user = current_user
        user_status = session.get('user_status', 'guest')

        # Query parameters
        track_type = request.args.get('track_type')
        has_video = request.args.get('has_video')
        search_query = request.args.get('search_query', '').strip()
        filter_by = request.args.get('filter_by', 'created_at')
        page = request.args.get('page', 1, type=int)
        per_page = 13

        # Base query: user's favourites
        favourite_track_ids = [
            tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=user.id).all()
        ]
        
        TrackOwner = aliased(User, name='track_owner')
        query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)
        if favourite_track_ids:
            query = query.filter(Track.id.in_(favourite_track_ids))
        else:
            query = query.filter(False)  # Empty fallback

        # Exclude deleted tracks
        query = query.filter(Track.is_deleted == False)

        # Apply filters
        if track_type == 'song':
            query = query.filter(Track.type == 'song')
        elif track_type == 'mix':
            query = query.filter(Track.type == 'mix')

        if has_video == 'video':
            query = query.filter(Track.video_filename.isnot(None))
        elif has_video == 'novideo':
            query = query.filter(Track.video_filename.is_(None))

        if search_query:
            try:
                if filter_by == 'username':
                    query = query.filter(Track.username.ilike(f"%{search_query}%"))
                elif filter_by == 'genre':
                    query = query.filter(Track.genre.ilike(f"%{search_query}%"))
                elif filter_by == 'trackname':
                    query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
                elif filter_by == 'created_at':
                    search_date = datetime.strptime(search_query, '%Y-%m-%d')
                    query = query.filter(Track.uploaded_at >= search_date)
                elif filter_by == 'user_id' and search_query.isdigit():
                    query = query.filter(Track.id == int(search_query))
            except ValueError as e:
                logger.error(f"Filtering error: {e}")

        total_tracks = query.count()
        total_pages = ceil(total_tracks / per_page)
        tracks_data = query.order_by(Track.uploaded_at.desc()) \
            .offset((page - 1) * per_page).limit(per_page).all()

        user_id = user.id
        # --- Current user actions ---
        liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=user_id)}
        boosted_track_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=user_id)}
        followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=user_id)}
        downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=user_id)}
        commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=user_id)}
        favourited_track_ids = {tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=user_id)}
        listened_track_ids = {
            tid for (tid,) in db.session.query(UserListening.track_id)
            .filter_by(user_id=user.id).all()
        }

        playtimed_track_ids = {
            tid for (tid,) in db.session.query(UserListening.track_id)
            .filter_by(user_id=user.id).all()
        }


        # --- Current user dictionaries (like /library) ---
        user_likes = db.session.query(UserLike).filter_by(user_id=user_id).all()
        current_user_likes = {ul.track_id: ul.like_count for ul in user_likes}

        user_boosts = db.session.query(UserBoost).filter_by(user_id=user_id).all()
        current_user_boosts = {ub.track_id: ub.boost_count for ub in user_boosts}

        user_comments = db.session.query(Commentings).filter_by(user_id=user_id).all()
        current_user_comments = {uc.track_id: uc.comment_count for uc in user_comments}

        user_downloads = db.session.query(Downloadings).filter_by(user_id=user_id).all()
        current_user_downloads = {ud.track_id: ud.download_count for ud in user_downloads}

        user_track_followers = db.session.query(TrackFollower).filter_by(follower_id=user_id).all()
        current_user_track_followers = {f.track_id: 1 for f in user_track_followers}

        current_user_listens = {ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=user.id).all()}
        user_playtime = db.session.query(UserListening).filter_by(user_id=user_id).all()
        current_user_playtime = {p.track_id: (p.playtime or 0) for p in user_playtime}

        # --- MCCC constants ---
        MCCC_PER_SEC_LISTENER = 0.0000003521316
        MCCC_PER_SEC_CREATOR = 0.00000000361
        MCCC_PER_SEC_CHAIN = 0.00000000301

        processed_tracks_data = []
        total_mccc_listener = total_mccc_creator = total_mccc_chain = total_mccc_combined = 0.0

        from routes.user.listening_stats import track_listening_stats_map

        fav_track_ids = [t.id for t, _ in tracks_data]
        listen_stats = track_listening_stats_map(
            fav_track_ids,
            {t.id: (t.listenings or 0) for t, _ in tracks_data},
        )

        for track, track_owner in tracks_data:
            playtime = track.playtime or 0

            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.00039
            boosts_mccc = (track.boost_count or 0) * 0.00039
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.00039
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc +
                               likes_mccc + boosts_mccc + followers_mccc +
                               downloads_mccc + comments_mccc, 10)

            actions = [a for a, ids in {
                'liked': liked_track_ids,
                'boosted': boosted_track_ids,
                'followed': followed_track_ids,
                'downloaded': downloaded_track_ids,
                'commented': commented_track_ids,
                'listened': listened_track_ids,
                'playtimed': playtimed_track_ids,
                'is_favourited': favourited_track_ids,
            }.items() if track.id in ids]

            stats = listen_stats.get(
                track.id,
                {"total_listenings": track.listenings or 0, "unique_listeners": 0},
            )
            listenings_count = stats["total_listenings"]

            processed_tracks_data.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'user_id': track.user_id,
                'username': track_owner.username if track_owner else 'unknown',
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'classification': track.classification,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'audio_url': (
                    url_for('static', filename='uploads/' + track.audio_filename)
                    if track.audio_filename else None
                ),
                'track_image_filename': track.track_image_filename,
                'background_image_filename': track.background_image_filename,
                'video_filename': track.video_filename,
                'listenings': listenings_count,
                'unique_listeners': stats["unique_listeners"],
                'playtime': playtime,
                'like_count': track.like_count,
                'boost_count': track.boost_count,
                'track_followers_count': track.track_followers_count,
                'downloads_count': track.downloads_count,
                'description': track.description,
                'type': _track_display_type(track),
                'listener_mccc': listener_mccc,
                'creator_mccc': creator_mccc,
                'chain_mccc': chain_mccc,
                'total_mccc': total_mccc,
                'available_owner_gas': track_owner.gas_balance if track_owner else 0,
                'user': _track_owner_stub(track_owner),
                'actions': actions,
                'is_favourited': track.id in favourited_track_ids,
            })

            total_mccc_listener += listener_mccc
            total_mccc_creator += creator_mccc
            total_mccc_chain += chain_mccc
            total_mccc_combined += total_mccc

        # Comment counts
        comment_counts = dict(db.session.query(UserComments.track_id, func.count())
                              .group_by(UserComments.track_id).all())

        # Followed users
        followed_users = {f.followed_id for f in TrackFollower.query.filter_by(follower_id=user.id).all()}
        enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

        for track in enriched_tracks_data:
            track['comment_count'] = comment_counts.get(track['id'], 0)

        from routes.helpers.library_tfps import tfps_for_library_tracks

        tfps_by_track = tfps_for_library_tracks(db.session, enriched_tracks_data)

        # ---------------------- AJAX RETURN -------------------
        # if it’s an XMLHttpRequest (from JS fetch), send only the track list partial
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return render_template(
                "partials/library_table.html",
                tracks_data=enriched_tracks_data,
                page=page,
                total_pages=total_pages,
            )

        focus_track = request.args.get('focus_track')
        track_data = enriched_tracks_data[0] if enriched_tracks_data else None
        
        # Create a mock track object with user attribute for template compatibility
        mock_track = None
        if track_data:
            mock_track = type('MockTrack', (), {
                'user': type('MockUser', (), {
                    'gas_balance': track_data.get('available_owner_gas', 0)
                })(),
                'id': track_data.get('id'),
                'title': track_data.get('title'),
                'artistname': track_data.get('artistname'),
                'user_id': track_data.get('user_id')
            })()


        return render_template(
            'favourite_recordings.html',
            tfps_by_track=tfps_by_track,
            title=title,
            user=user,
            user_status=user_status,
            track=mock_track,
            tracks_data=enriched_tracks_data,
            search_query=search_query,
            filter_by=filter_by,
            track_type=track_type,
            has_video=has_video,
            page=page,
            total_pages=total_pages,
            library_tracks=tracks_data,
            total_mccc_listener=round(total_mccc_listener, 10),
            total_mccc_creator=round(total_mccc_creator, 10),
            total_mccc_chain=round(total_mccc_chain, 10),
            total_mccc_combined=round(total_mccc_combined, 10),
            focus_track=focus_track,
            current_user_likes=current_user_likes,
            current_user_boosts=current_user_boosts,
            current_user_comments=current_user_comments,
            current_user_downloads=current_user_downloads,
            current_user_track_followers=current_user_track_followers,
            current_user_listens=current_user_listens,
            current_user_playtime=current_user_playtime,
        )
    except Exception:
        logger.exception("Error in favourite_recordings route")
        abort(500)

@track_bp.route('/favourite', methods=['POST'])
@login_required
def favourite_track():
    data = request.get_json()
    track_id = data.get('track_id')

    if not track_id:
        return jsonify(success=False, message="Missing track ID.")

    track = db.session.get(Track, track_id)
    if not track:
        return jsonify(success=False, message="Track not found.")

    favourite = UserFavourite.query.filter_by(user_id=current_user.id, track_id=track_id).first()

    if favourite:
        db.session.delete(favourite)
        safe_commit(db.session)
        return jsonify(success=True, message="Removed from favourites.")

    new_fav = UserFavourite(user_id=current_user.id, track_id=track_id)
    db.session.add(new_fav)
    try:
        from musicchain.core.discovery_events import consider_followup_discovery

        creator_id = int(track.user_id or 0)
        if creator_id:
            consider_followup_discovery(
                db.session,
                listener_id=int(current_user.id),
                creator_id=creator_id,
                track_id=int(track_id),
                trigger="save",
            )
    except Exception:
        logger.debug("successful_discovery favourite emit skipped", exc_info=True)

    message2 = None
    if track.user_id and int(track.user_id) != int(current_user.id):
        target_user = db.session.get(User, track.user_id)
        if target_user:
            message2 = preview_favourite_creator_message2(current_user, target_user)

    if not safe_commit(db.session):
        return jsonify(success=False, message="Could not save favourite."), 500

    if track.user_id and int(track.user_id) != int(current_user.id):
        create_notification(
            user_id=track.user_id,
            track_id=track_id,
            notif_type="track.favourited",
            message=f"❤️ {current_user.username} loved your track \"{track.title}\".",
            message2=message2,
        )

    return jsonify(success=True, message="Added to favourites.")


@track_bp.route('/track/<int:track_id>/<path:track_title>')
@login_required
def track(track_id, track_title):
    user = current_user
    user_status = session.get('user_status', 'guest')

    # Reward constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    track = Track.query.get(track_id) if track_id and track_id > 0 else None
    if not track:
        flash("Track not found.", "warning")
        return redirect(url_for('start', username=user.username))
    
    # Get track owner for template compatibility
    track_owner = User.query.get(track.user_id) if track.user_id else None
    track.user = track_owner  # Add user attribute for template
    
    # Check if track is deleted (from deleted user)
    if track.is_deleted:
        abort(410, description="This track is no longer available")
    
    title = track.title or ""
    if track_title != title:
        # Older links encode the title before passing it to url_for.
        return redirect(url_for('track', track_id=track.id, track_title=title))

    track.encoded_title = quote_plus(track.title or "")
    track_display_type = _track_display_type(track)
    owner_gas = float(getattr(track_owner, 'gas_balance', 0) or 0)

    # --- Collect all user-related actions ---
    liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=user.id).all()}
    boosted_track_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=user.id).all()}
    followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=user.id).all()}
    downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=user.id).all()}
    commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=user.id).all()}
    favourited_track_ids = {tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=user.id).all()}

    listened_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    playtimed_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    # --- User-specific data mirrors /library ---
    user_likes = db.session.query(UserLike).filter_by(user_id=user.id).all()
    current_user_likes = {ul.track_id: ul.like_count for ul in user_likes}

    user_boosts = db.session.query(UserBoost).filter_by(user_id=user.id).all()
    current_user_boosts = {ur.track_id: ur.boost_count for ur in user_boosts}

    user_comments = db.session.query(Commentings).filter_by(user_id=user.id).all()
    current_user_comments = {uc.track_id: uc.comment_count for uc in user_comments}

    user_downloads = db.session.query(Downloadings).filter_by(user_id=user.id).all()
    current_user_downloads = {ud.track_id: ud.download_count for ud in user_downloads}

    user_track_followers = db.session.query(TrackFollower).filter_by(follower_id=user.id).all()
    current_user_track_followers = {f.track_id: 1 for f in user_track_followers}

    current_user_listens = {ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=user.id).all()}
    user_playtime = db.session.query(UserListening).filter_by(user_id=user.id).all()
    current_user_playtime = {p.track_id: (p.playtime or 0) for p in user_playtime}

    # --- MCCC + enrichment ---
    from routes.user.listening_stats import track_listening_stats_map
    from routes.helpers.playback_thermodynamics import resolve_track_playback_mode

    artist_catalog = (
        Track.query
        .filter_by(user_id=track.user_id, artistname=track.artistname)
        .order_by(Track.id)
        .all()
    )
    catalog = [
        catalog_track for catalog_track in artist_catalog
        if not getattr(catalog_track, "is_deleted", False)
        and _track_display_type(catalog_track) in ("song", "mix")
    ]
    if track.id not in [catalog_track.id for catalog_track in catalog]:
        catalog.append(track)
        catalog.sort(key=lambda catalog_track: catalog_track.id)

    catalog_ids = [catalog_track.id for catalog_track in catalog]
    listen_stats = track_listening_stats_map(
        catalog_ids,
        {catalog_track.id: (catalog_track.listenings or 0) for catalog_track in catalog},
    )
    comment_counts = dict(
        db.session.query(UserComments.track_id, func.count())
        .filter(UserComments.track_id.in_(catalog_ids))
        .group_by(UserComments.track_id)
        .all()
    )

    def build_track_entry(entry_track):
        entry_playtime = entry_track.playtime or 0
        entry_listener_mccc = round(entry_playtime * MCCC_PER_SEC_LISTENER, 10)
        entry_creator_mccc = round(entry_playtime * MCCC_PER_SEC_CREATOR, 10)
        entry_chain_mccc = round(entry_playtime * MCCC_PER_SEC_CHAIN, 10)
        entry_total_mccc = round(
            entry_listener_mccc
            + entry_creator_mccc
            + entry_chain_mccc
            + (entry_track.like_count or 0) * 0.00023
            + (entry_track.boost_count or 0) * 0.00023
            + (entry_track.track_followers_count or 0) * 0.025
            + (entry_track.downloads_count or 0) * 0.231
            + (entry_track.comment_count or 0) * 0.00023,
            10,
        )
        entry_stats = listen_stats.get(
            entry_track.id,
            {"total_listenings": entry_track.listenings or 0, "unique_listeners": 0},
        )
        entry_actions = [action for action, track_ids in {
            "liked": liked_track_ids,
            "boosted": boosted_track_ids,
            "followed": followed_track_ids,
            "downloaded": downloaded_track_ids,
            "commented": commented_track_ids,
            "playtimed": playtimed_track_ids,
            "is_favourited": favourited_track_ids,
        }.items() if entry_track.id in track_ids]
        return {
            "id": entry_track.id,
            "title": entry_track.title,
            "artistname": entry_track.artistname,
            "username": track_owner.username if track_owner else "Unknown",
            "user_id": entry_track.user_id,
            "encoded_title": quote_plus(entry_track.title or ""),
            "genre": entry_track.genre,
            "classification": entry_track.classification,
            "uploaded_at": entry_track.uploaded_at,
            "audio_filename": entry_track.audio_filename,
            "track_image_filename": entry_track.track_image_filename,
            "background_image_filename": entry_track.background_image_filename,
            "video_filename": entry_track.video_filename,
            "playback_mode": resolve_track_playback_mode(entry_track),
            "bpm": getattr(entry_track, "bpm", None),
            "energy": getattr(entry_track, "energy", None),
            "mood_tag": getattr(entry_track, "mood_tag", None),
            "listenings": entry_stats["total_listenings"],
            "unique_listeners": entry_stats["unique_listeners"],
            "playtime": entry_playtime,
            "like_count": entry_track.like_count,
            "boost_count": entry_track.boost_count,
            "track_followers_count": entry_track.track_followers_count,
            "downloads_count": entry_track.downloads_count,
            "description": entry_track.description,
            "type": _track_display_type(entry_track),
            "listener_mccc": entry_listener_mccc,
            "creator_mccc": entry_creator_mccc,
            "chain_mccc": entry_chain_mccc,
            "total_mccc": entry_total_mccc,
            "available_owner_gas": owner_gas,
            "user": _track_owner_stub(track_owner),
            "actions": entry_actions,
            "is_favourited": entry_track.id in favourited_track_ids,
            "comment_count": comment_counts.get(entry_track.id, 0),
        }

    processed_data = [build_track_entry(catalog_track) for catalog_track in catalog]

    followed_users = {f.followed_id for f in TrackFollower.query.filter_by(follower_id=user.id).all()}
    enriched = enrich_track_data(processed_data, followed_users, include_comments=False)

    from routes.helpers.track_thermal_status import track_thermal_status
    from routes.helpers.library_tfps import tfps_for_library_tracks

    tfps_by_track = tfps_for_library_tracks(db.session, enriched)

    current_entry = next((entry for entry in enriched if entry["id"] == track.id), enriched[0])
    thermal_snapshot = track_thermal_status(track)
    thermal_by_track = {track.id: thermal_snapshot}

    # Previous/next track within the same artist's catalog (ordered by id)
    catalog_index = next((index for index, catalog_track in enumerate(catalog) if catalog_track.id == track.id), 0)
    prev_track = catalog[catalog_index - 1] if catalog_index > 0 else None
    next_track = catalog[catalog_index + 1] if catalog_index < len(catalog) - 1 else None
    prev_playback_mode = resolve_track_playback_mode(prev_track) if prev_track else "audio"
    next_playback_mode = resolve_track_playback_mode(next_track) if next_track else "audio"

    return render_template(
        'track.html',
        tfps_by_track=tfps_by_track,
        thermal_status=thermal_snapshot,
        thermal_by_track=thermal_by_track,
        current_track_id=track.id,
        track=current_entry,
        prev_track=prev_track,
        next_track=next_track,
        prev_playback_mode=prev_playback_mode,
        next_playback_mode=next_playback_mode,
        title=track.title,
        user=user,
        user_status=user_status,
        tracks_data=enriched,
        current_user_likes=current_user_likes,
        current_user_boosts=current_user_boosts,
        current_user_comments=current_user_comments,
        current_user_downloads=current_user_downloads,
        current_user_track_followers=current_user_track_followers,
        current_user_listens=current_user_listens,
        current_user_playtime=current_user_playtime,
    )

@track_bp.route('/<track_genre>/<int:track_id>')
@login_required
def tracks_by_genre(track_genre, track_id):
    from sqlalchemy.orm import aliased
    title = "MusicChain - Genre Tracks"
    user = current_user
    user_status = session.get('user_status', 'guest')

    # Reward constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    decoded_genre = unquote(track_genre).replace('+', ' ')
    base_genre = decoded_genre.split()[0]

    page = request.args.get('page', 1, type=int)
    per_page = 5
    sort_order = request.args.get('sort_order', 'newest')

    TrackOwner = aliased(User, name='track_owner')
    query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)\
        .filter(Track.genre.ilike(f"%{base_genre}%"))

    if sort_order == 'oldest':
        query = query.order_by(Track.uploaded_at.asc())
    else:
        query = query.order_by(Track.uploaded_at.desc())

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    tracks_data = pagination.items

    # --- Collect all user-related actions ---
    liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=user.id).all()}
    boosted_track_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=user.id).all()}
    followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=user.id).all()}
    downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=user.id).all()}
    commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=user.id).all()}
    favourited_track_ids = {tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=user.id).all()}
    listened_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    playtimed_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }



    # --- Current user metadata (like /library) ---
    user_likes = db.session.query(UserLike).filter_by(user_id=user.id).all()
    current_user_likes = {ul.track_id: ul.like_count for ul in user_likes}

    user_boosts = db.session.query(UserBoost).filter_by(user_id=user.id).all()
    current_user_boosts = {ur.track_id: ur.boost_count for ur in user_boosts}

    user_comments = db.session.query(Commentings).filter_by(user_id=user.id).all()
    current_user_comments = {uc.track_id: uc.comment_count for uc in user_comments}

    user_downloads = db.session.query(Downloadings).filter_by(user_id=user.id).all()
    current_user_downloads = {ud.track_id: ud.download_count for ud in user_downloads}

    user_track_followers = db.session.query(TrackFollower).filter_by(follower_id=user.id).all()
    current_user_track_followers = {f.track_id: 1 for f in user_track_followers}

    current_user_listens = {ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=user.id).all()}
    user_playtime = db.session.query(UserListening).filter_by(user_id=user.id).all()
    current_user_playtime = {p.track_id: (p.playtime or 0) for p in user_playtime}


    # --- Process tracks ---
    from routes.user.listening_stats import track_listening_stats_map

    genre_track_ids = [t.id for t, _ in tracks_data]
    listen_stats = track_listening_stats_map(
        genre_track_ids,
        {t.id: (t.listenings or 0) for t, _ in tracks_data},
    )
    processed_tracks_data = []
    for t, owner in tracks_data:
        playtime = t.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (t.like_count or 0) * 0.00023
        boosts_mccc = (t.boost_count or 0) * 0.00023
        followers_mccc = (t.track_followers_count or 0) * 0.025
        downloads_mccc = (t.downloads_count or 0) * 0.231
        comments_mccc = (t.comment_count or 0) * 0.00023
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc +
                           followers_mccc + downloads_mccc + comments_mccc, 10)

        # User actions
        actions = [a for a, ids in {
            'liked': liked_track_ids,
            'boosted': boosted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'listened': listened_track_ids,
            'playtimed': commented_track_ids,
            'is_favourited': playtimed_track_ids,
        }.items() if t.id in ids]

        stats = listen_stats.get(
            t.id,
            {"total_listenings": t.listenings or 0, "unique_listeners": 0},
        )

        processed_tracks_data.append({
            'id': t.id,
            'title': t.title,
            'artistname': t.artistname,
            'user_id': owner.id if owner else t.user_id,
            'username': owner.username,
            'encoded_title': quote_plus(t.title),
            'genre': t.genre,
            'classification': t.classification,
            'uploaded_at': t.uploaded_at,
            'audio_filename': t.audio_filename,
            'track_image_filename': t.track_image_filename,
            'background_image_filename': t.background_image_filename,
            'video_filename': t.video_filename,
            'listenings': stats["total_listenings"],
            'unique_listeners': stats["unique_listeners"],
            'playtime': playtime,
            'like_count': t.like_count,
            'boost_count': t.boost_count,
            'track_followers_count': t.track_followers_count,
            'downloads_count': t.downloads_count,
            'description': t.description,
            'type': t.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': getattr(owner, 'gas_balance', 0) or 0,
            'actions': actions,
            'is_favourited': t.id in favourited_track_ids,
        })

    # Comment counts
    comment_counts = dict(db.session.query(UserComments.track_id, func.count())
                          .group_by(UserComments.track_id).all())

    followed_users = {f.followed_id for f in TrackFollower.query.filter_by(follower_id=user.id).all()}
    enriched = enrich_track_data(processed_tracks_data, followed_users)

    from routes.helpers.library_tfps import tfps_for_library_tracks

    tfps_by_track = tfps_for_library_tracks(db.session, enriched)

    # ---------------------- AJAX RETURN -------------------
    # if it’s an XMLHttpRequest (from JS fetch), send only the track list partial
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render_template(
            "partials/library_table.html",
            tracks_data=enriched,
            page=page,
            total_pages=pagination.pages,
        )


    for track in enriched:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # Calculate available_owner_gas for the first track
    available_owner_gas = 0
    if enriched:
        first_track_id = enriched[0]['id']
        first_track = Track.query.get(first_track_id)
        if first_track and first_track.user_id:
            track_owner = User.query.get(first_track.user_id)
            available_owner_gas = track_owner.gas_balance or 0 if track_owner else 0


    return render_template(
        'tracks.html',
        tfps_by_track=tfps_by_track,
        title=f"{decoded_genre.title()} Tracks",
        track_id=track_id,
        user=user,
        user_status=user_status,
        tracks_data=enriched,
        pagination=pagination,
        page=page,
        total_pages=pagination.pages,
        current_user_likes=current_user_likes,
        current_user_boosts=current_user_boosts,
        current_user_comments=current_user_comments,
        current_user_downloads=current_user_downloads,
        current_user_track_followers=current_user_track_followers,
        current_user_listens=current_user_listens,
        current_user_playtime=current_user_playtime,
        available_owner_gas=available_owner_gas,
    )


@track_bp.route("/creators/")
@login_required
def creators():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))  # Prevents errors if user somehow isn't authenticated

    user = current_user
    user_id = current_user.id
    title = "MusicChain - Creators"
    search_query = (
        request.args.get('search_query')
        or request.args.get('query')
        or request.args.get('search')
        or ''
    )

    from routes.helpers.track_publish_schema import filter_published_only

    # Query users who have uploaded tracks with their tracks
    users_with_tracks = (
        db.session.query(User, Track)
        .join(Track, Track.user_id == User.id)
        .filter(Track.id.isnot(None))  # Ensures only users with tracks are included
        .filter(Track.is_deleted == False)
        .filter(User.is_deleted == False)  # Exclude deleted users
    )
    users_with_tracks = filter_published_only(users_with_tracks)

    # Apply search filter (e.g., username or genre)
    if search_query:
        users_with_tracks = users_with_tracks.filter(
            (User.username.ilike(f"%{search_query}%")) |
            (Track.artistname.ilike(f"%{search_query}%")) |
            (Track.genre.ilike(f"%{search_query}%"))
        )

    # Execute the query and organize data by user
    user_track_data = {}
    for creator_user, track in users_with_tracks.all():
        if creator_user.id not in user_track_data:
            user_track_data[creator_user.id] = {
                'user': creator_user,
                'tracks': []
            }
        user_track_data[creator_user.id]['tracks'].append(track)

    from routes.helpers.helpers_complete import batch_compute_progression_json

    creator_tracks = [track for group in user_track_data.values() for track in group['tracks']]
    track_resources = batch_compute_progression_json(db.session, creator_tracks)

    # Fetch additional track data, track IDs for hub nav links
    tracks_data, track_ids, _current_user_id = fetch_tracks_data(user_id)

    # Fetch user status from the session (default to "guest" if missing)
    user_status = session.get('user_status', 'guest')

    # Safely get the track name if the current user has uploads
    trackname = tracks_data[0].get('trackname') if tracks_data else None

    # Render the template with all necessary data
    return render_template(
        'creators.html',
        track_resources=track_resources,
        title=title,
        user=user,
        users=user_track_data,
        user_status=user_status,
        trackname=trackname,
        tracks_data=tracks_data,
        track_ids=track_ids,
        user_id=user_id,
        search_query=search_query,
    )


@track_bp.route("/artists/", strict_slashes=False)
def artists():
    return redirect(url_for("track.creators", **request.args.to_dict(flat=False)), code=301)

@track_bp.route('/playlists-library', methods=['GET'])
@track_bp.route('/playlists', methods=['GET', 'POST'])
@track_bp.route('/library/playlists', methods=['GET', 'POST'])
@login_required
def playlists_library():
    """Playlists page in the library using PMC cards and real library.js styling"""
    from app import render_playlist_library_page, playlists as app_playlists
    if request.method == 'POST':
        return app_playlists()
    return render_playlist_library_page()


@track_bp.route('/library/playlist/<int:playlist_id>', methods=['GET'])
@track_bp.route('/playlist/<int:playlist_id>', methods=['GET'])
@login_required
def library_playlist(playlist_id):
    """View specific single playlist page"""
    from app import render_single_playlist_page
    return render_single_playlist_page(playlist_id)


@track_bp.route('/track/<int:track_id>/descriptions', methods=['GET'])
@login_required
def descriptions(track_id):
    """Track descriptions viewpoint — legacy /track/<id>/descriptions (also via route alias)."""

    title = "MusicChain - Descriptions"
    user_status = session.get('user_status')
    user = current_user

    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    track = Track.query.get_or_404(track_id)
    track_owner = User.query.get(track.user_id) if track.user_id else None

    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as exc:
            logging.error("Filtering error: %s", exc)

    try:
        description_rows = (
            db.session.query(Track.id, Track.description)
            .filter(Track.description.isnot(None))
            .order_by(Track.id.asc())
            .all()
        )
        descriptions_dict = {row_id: description for row_id, description in description_rows}
    except Exception as exc:
        logging.error("Error retrieving descriptions: %s", exc)
        descriptions_dict = {}

    playtime = track.playtime or 0
    listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
    creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
    chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
    likes_mccc = (track.like_count or 0) * 0.000466
    boosts_mccc = (track.boost_count or 0) * 0.000466
    followers_mccc = (track.track_followers_count or 0) * 0.025
    downloads_mccc = (track.downloads_count or 0) * 0.231
    comments_mccc = (track.comment_count or 0) * 0.000466
    total_mccc = round(
        listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc
        + followers_mccc + downloads_mccc + comments_mccc,
        10,
    )

    tracks_data = query.order_by(Track.id.asc()).all()
    processed_tracks_data = []
    for track_item, owner_item in tracks_data:
        pt = track_item.playtime or 0
        listener_val = round(pt * MCCC_PER_SEC_LISTENER, 10)
        creator_val = round(pt * MCCC_PER_SEC_CREATOR, 10)
        chain_val = round(pt * MCCC_PER_SEC_CHAIN, 10)
        downloads_val = (track_item.downloads_count or 0) * 0.333
        followers_val = (track_item.track_followers_count or 0) * 0.025
        total_val = round(listener_val + creator_val + chain_val + downloads_val + followers_val, 10)

        processed_tracks_data.append({
            'id': track_item.id,
            'title': track_item.title,
            'trackname': track_item.trackname,
            'artistname': track_item.artistname,
            'username': owner_item.username,
            'encoded_title': quote_plus(track_item.title),
            'genre': track_item.genre,
            'uploaded_at': track_item.uploaded_at,
            'audio_filename': track_item.audio_filename,
            'track_image_filename': track_item.track_image_filename,
            'background_image_filename': track_item.background_image_filename,
            'video_filename': track_item.video_filename,
            'listenings': track_item.listenings,
            'playtime': pt,
            'like_count': track_item.like_count,
            'boost_count': track_item.boost_count,
            'track_followers_count': track_item.track_followers_count,
            'downloads_count': track_item.downloads_count,
            'description': descriptions_dict.get(track_item.id, 'No description available'),
            'type': track_item.type,
            'listener_mccc': listener_val,
            'creator_mccc': creator_val,
            'chain_mccc': chain_val,
            'total_mccc': total_val,
            'available_owner_gas': owner_item.gas_balance or 0,
        })

    return render_template(
        'descriptions.html',
        title=title,
        track=track,
        user=user,
        user_status=user_status,
        listener_mccc=listener_mccc,
        creator_mccc=creator_mccc,
        chain_mccc=chain_mccc,
        total_mccc=total_mccc,
        available_owner_gas=track_owner.gas_balance or 0 if track_owner else 0,
        tracks_data=processed_tracks_data,
    )