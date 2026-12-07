"""Legacy profile list routes — user track interaction history pages."""

import logging
from urllib.parse import quote_plus

from flask import Blueprint, render_template, request, abort, current_app
from flask_login import login_required
from sqlalchemy import text, func, or_
from sqlalchemy.orm import aliased

from blockchain_models import (
    db,
    User,
    Track,
    TrackFollowing,
    TrackFollower,
    UserLike,
    UserBoost,
    Downloadings,
    UserComments,
)
from musicchain.adapters.tia_rewards import calculate_resource_gain
from routes.helpers.tia_i18n import tia_title

logger = logging.getLogger(__name__)
legacy_profile_bp = Blueprint("legacy_profile", __name__)

_INTERACTION_REWARD_KEYS = ("mccc", "fuel", "gas")


def _to_reward_float(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _interaction_rewards(calculated):
    """Normalize tier calculator output to float dicts for templates/totals."""
    chain_rewards = calculated.get("chain") or calculated.get("musicchain") or {}

    def _role(role_dict):
        role_dict = role_dict or {}
        return {key: _to_reward_float(role_dict.get(key, 0)) for key in _INTERACTION_REWARD_KEYS}

    return {
        "listener": _role(calculated.get("listener")),
        "creator": _role(calculated.get("creator")),
        "musicchain": _role(chain_rewards),
    }


def _accumulate_reward_totals(reward_totals, rewards, roles, tokens):
    for role in roles:
        role_rewards = rewards.get(role, {})
        for token in tokens:
            reward_totals[role][token] += _to_reward_float(role_rewards.get(token, 0))


@legacy_profile_bp.route('/user/<username>/trackfollowings')
@login_required
def trackfollowings(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("track_followings_for", username=user.username)

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    # Use raw SQL to avoid ORM join complications
    sql = f"""
    SELECT 
        tf.id, tf.track_id, tf.follower_id, tf.timestamp, tf.count,
        t.trackname, t.genre, t.artistname, t.title,
        (SELECT COUNT(*) FROM track_follower WHERE track_id = tf.track_id) as track_follow_count,
        u.username as follower_username, u.id as follower_id,
        o.username as owner_username, o.id as owner_id
    FROM track_follower tf
    INNER JOIN track t ON t.id = tf.track_id
    INNER JOIN user u ON u.id = tf.follower_id
    INNER JOIN user o ON o.id = t.user_id
    WHERE t.user_id = {user.id}
    """
    
    # Apply search filters
    if search_query:
        try:
            if filter_by == 'username':
                sql += f" AND u.username LIKE '%{search_query}%'"
            elif filter_by == 'genre':
                sql += f" AND t.genre LIKE '%{search_query}%'"
            elif filter_by == 'trackname':
                sql += f" AND (t.trackname LIKE '%{search_query}%' OR t.title LIKE '%{search_query}%')"
            elif filter_by == 'user_id' and search_query.isdigit():
                sql += f" AND t.user_id = {int(search_query)}"
        except ValueError as e:
            current_app.logger.error(f"Filtering error in trackfollowings: {e}")

    sql += " ORDER BY tf.timestamp DESC"
    follow_rows = db.session.execute(text(sql)).fetchall()

    reward_totals = zero_totals()
    formatted_followings = []

    for row in follow_rows:
        # Unpack the row from raw SQL
        (tf_id, tf_track_id, tf_follower_id, tf_timestamp, tf_count,
         trackname, genre, artistname, track_title, track_follow_count,
         follower_username, follower_id,
         owner_username, owner_id) = row
        
        # Create objects for compatibility
        class TrackFollowerRow:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)
        
        class TrackRow:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)
        
        class UserRow:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)
        
        follower_record = TrackFollowerRow(
            id=tf_id, track_id=tf_track_id, follower_id=tf_follower_id,
            timestamp=tf_timestamp, count=tf_count
        )
        track_obj = TrackRow(
            id=tf_track_id, trackname=trackname, genre=genre,
            artistname=artistname, title=track_title, track_followers_count=track_follow_count
        )
        follower_user = UserRow(username=follower_username, id=follower_id)
        track_owner = UserRow(username=owner_username, id=owner_id)
        
        follow_multiplier = follower_record.count or 1
        calculated = calculate_resource_gain("TrackFollow", follow_multiplier, follower_user, track_owner)
        reward = _interaction_rewards(calculated)
        _accumulate_reward_totals(reward_totals, reward, roles, tokens)

        formatted_followings.append({
            'track_id': track_obj.id,
            'track_title': track_obj.trackname or track_obj.title,
            'track_genre': track_obj.genre,
            'artist_username': track_owner.username,
            'follower_username': follower_user.username,
            'follow_time': follower_record.timestamp.strftime('%Y-%m-%d %H:%M:%S') if follower_record.timestamp else 'N/A',
            'follow_multiplier': follow_multiplier,
            'track_follow_count': track_obj.track_followers_count or 0,
            'rewards': reward,
        })

    return render_template(
        'trackfollowings.html',
        user=user,
        title=title,
        followings=formatted_followings,
        rewards=reward_totals,
        search_query=search_query,
        filter_by=filter_by
    )

@legacy_profile_bp.route('/user/<username>/trackfollowed')
@login_required
def trackfollowed(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("tracks_followed_by", username=user.username)

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    # Use raw SQL to avoid ORM alias complications
    sql = """
    SELECT 
        tf.id, tf.track_id, tf.track_follower_count, tf.last_track_follower,
        tf.user_id, tf.follower_id, tf.followed_id, tf.timestamp, tf.action, tf.count,
        t.id, t.user_id, t.artist_id, t.artistname, t.trackname, t.title,
        t.audio_filename, t.track_image_filename, t.waveform_image_filename,
        t.background_image_filename, t.video_filename, t.uploaded_at, t.file_hash,
        t.upload_count, t.genre, t.listenings, t.total_given_playtime,
        t.total_received_playtime, t.total_given_listenings, t.total_received_listenings,
        t.playtime, t.length, t.description, t.downloads_count, t.like_count,
        t.boost_count, t.track_followers_count, t.comment_count, t.start_time,
        t.current_playtime, t.last_saved_playtime, t.pending_playtimes,
        t.general_playtime, t.end_time, t.is_playing, t.time_difference,
        t.status, t.listened_by, t.user_given_total_listenings, t.timestamp,
        t.type, t.stored_mccc, t.track_coin_cap, t.last_coin_gen, t.last_generated,
        t.days_since_last_claim, t.mccc, t.fuel, t.gas, t.progression_json,
        t.attraction_score, t.roi, t.fuel_cost, t.gas_cost, t.track_type,
        t.is_deleted, t.deleted_at, t.deleted_by_user_id, t.original_artist,
        t.chain_head_id,
        u.id as owner_id, u.username as owner_username
    FROM track_follower tf
    INNER JOIN track t ON tf.track_id = t.id
    INNER JOIN user u ON t.user_id = u.id
    WHERE tf.follower_id = :follower_id
    ORDER BY tf.timestamp DESC
    """
    
    follow_rows = db.session.execute(text(sql), {'follower_id': user.id}).fetchall()

    # Add search conditions to SQL if needed
    if search_query:
        try:
            if filter_by == 'username':
                sql += " AND u.username LIKE :search_pattern"
                follow_rows = db.session.execute(text(sql), {
                    'follower_id': user.id,
                    'search_pattern': f"%{search_query}%"
                }).fetchall()
            elif filter_by == 'genre':
                sql += " AND t.genre LIKE :search_pattern"
                follow_rows = db.session.execute(text(sql), {
                    'follower_id': user.id,
                    'search_pattern': f"%{search_query}%"
                }).fetchall()
            elif filter_by == 'trackname':
                sql += " AND (t.trackname LIKE :search_pattern OR t.title LIKE :search_pattern)"
                follow_rows = db.session.execute(text(sql), {
                    'follower_id': user.id,
                    'search_pattern': f"%{search_query}%"
                }).fetchall()
            elif filter_by == 'user_id' and search_query.isdigit():
                sql += " AND u.id = :user_id"
                follow_rows = db.session.execute(text(sql), {
                    'follower_id': user.id,
                    'user_id': int(search_query)
                }).fetchall()
            else:
                follow_rows = db.session.execute(text(sql), {'follower_id': user.id}).fetchall()
        except ValueError as e:
            current_app.logger.error(f"Filtering error in trackfollowed: {e}")
            follow_rows = db.session.execute(text(sql), {'follower_id': user.id}).fetchall()
    else:
        follow_rows = db.session.execute(text(sql), {'follower_id': user.id}).fetchall()

    reward_totals = zero_totals()
    formatted_followings = []

    for row in follow_rows:
        # Unpack raw SQL result - use dict-style access to avoid column count issues
        # TrackFollower fields (10): id, track_id, track_follower_count, last_track_follower, user_id, follower_id, followed_id, timestamp, action, count
        # Track fields (65+): various track fields
        # User fields (2): owner_id, owner_username
        
        # Unpack the first 10 TrackFollower fields
        tf_id, tf_track_id, tf_track_follower_count, tf_last_track_follower, tf_user_id, tf_follower_id, tf_followed_id, tf_timestamp, tf_action, tf_count = row[:10]
        
        # Get remaining fields dynamically
        remaining_fields = row[10:]
        
        # Extract key track fields by position (based on SQL SELECT order)
        # t.id (0), t.user_id (1), t.artist_id (2), t.artistname (3), t.trackname (4), t.title (5)
        t_id = remaining_fields[0]
        t_user_id = remaining_fields[1]
        t_artist_id = remaining_fields[2]
        t_artistname = remaining_fields[3]
        t_trackname = remaining_fields[4]
        t_title = remaining_fields[5]
        # t.audio_filename (6), t.track_image_filename (7), t.waveform_image_filename (8)
        # t.background_image_filename (9), t.video_filename (10), t.uploaded_at (11), t.file_hash (12)
        # t.upload_count (13), t.genre (14), t.listenings (15), t.total_given_playtime (16)
        t_genre = remaining_fields[14]
        t_listenings = remaining_fields[15]
        # t.total_received_playtime (17), t.total_given_listenings (18), t.total_received_listenings (19)
        # t.playtime (20), t.length (21), t.description (22), t.downloads_count (23)
        t_downloads_count = remaining_fields[23]
        # t.like_count (24), t.boost_count (25), t.track_followers_count (26), t.comment_count (27)
        t_like_count = remaining_fields[24]
        t_boost_count = remaining_fields[25]
        t_track_followers_count = remaining_fields[26]
        t_comment_count = remaining_fields[27]
        t_playtime = remaining_fields[20]
        
        # Get owner fields (last 2 columns)
        owner_id = remaining_fields[-2]
        owner_username = remaining_fields[-1]
        
        # Create mock objects for compatibility
        class MockFollowerRecord:
            def __init__(self):
                self.id = tf_id
                self.track_id = tf_track_id
                self.count = tf_count
                self.timestamp = tf_timestamp
        
        class MockTrack:
            def __init__(self):
                self.id = t_id
                self.trackname = t_trackname
                self.title = t_title
                self.genre = t_genre
                self.track_followers_count = t_track_followers_count
        
        class MockTrackOwner:
            def __init__(self):
                self.id = owner_id
                self.username = owner_username
        
        follower_record = MockFollowerRecord()
        track_obj = MockTrack()
        track_owner = MockTrackOwner()
        
        follow_multiplier = follower_record.count or 1
        calculated = calculate_resource_gain("TrackFollow", follow_multiplier, user, track_owner)
        reward = _interaction_rewards(calculated)
        _accumulate_reward_totals(reward_totals, reward, roles, tokens)

        formatted_followings.append({
            'track_id': track_obj.id,
            'track_title': track_obj.trackname or track_obj.title,
            'track_genre': track_obj.genre,
            'artist_username': track_owner.username,
            'follow_time': follower_record.timestamp.strftime('%Y-%m-%d %H:%M:%S') if follower_record.timestamp else 'N/A',
            'follow_multiplier': follow_multiplier,
            'track_follow_count': track_obj.track_followers_count or 0,
            'rewards': reward,
        })

    return render_template(
        'track_followed.html',
        user=user,
        title=title,
        followings=formatted_followings,
        rewards=reward_totals,
        search_query=search_query,
        filter_by=filter_by
    )

@legacy_profile_bp.route('/user/<username>/following_tracks/<int:track_id>')
@login_required
def following_tracks(username, track_id):
    from sqlalchemy.orm import aliased  # Fix alias issue
    # Fetch the user by username
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    TrackOwner = aliased(User, name='track_owner')
    query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(Track.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error: {e}")

    # Fetch followed tracks & their original uploader
    following_tracks_query = (
        db.session.query(TrackFollowing, Track, TrackOwner)
        .join(Track, TrackFollowing.track_id == Track.id)
        .join(TrackOwner, Track.user_id == TrackOwner.id)  # Track's original uploader
        .filter(TrackFollowing.follower_id == user.id)
        .all()
    )

    following_tracks = []

    # Ensure track_info is assigned before passing it to the template
    track_info = None  # Default assignment (or fetch the actual track info if needed)
    if track_id:
        track_info = Track.query.filter_by(id=track_id).first()  # Example query for specific track

    track_seen = set()

    for track_following, track, original_poster in following_tracks_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            following_tracks.append({
                'track': track,
                'original_poster': original_poster,
                'track_image_filename': track.track_image_filename,
                'follow_count': 0,  # Will be updated later
                'artistname': track.artistname,
                'genre': track.genre,
                'listenings': 0,  # Will be updated from actual count
                'playtime': track.playtime,
                'description': track.description,
                'downloads_count': track.downloads_count,
                'like_count': track.like_count,
                'boost_count': track.boost_count,
                'track_followers_count': track.track_followers_count,  # Ensure this exists
                'comment_count': track.comment_count,
            })

    # Extract track IDs for counting
    track_ids = [track_info['track'].id for track_info in following_tracks]

    if track_ids:
        # Fetch follow counts for each track
        follow_counts = dict(
            db.session.query(
                TrackFollowing.track_id,
                func.count(TrackFollowing.follower_id).label('follow_count')
            )
            .filter(TrackFollowing.track_id.in_(track_ids))
            .group_by(TrackFollowing.track_id)
            .all()
        )

        # Update follow counts in the dictionary
        for track_info in following_tracks:
            track_id = track_info['track'].id
            track_info['follow_count'] = follow_counts.get(track_id, 0)

    title = tia_title("track_followings_for", username=user.username)

    return render_template(
        'following_tracks.html',
        title=title,
        user=user,
        following_tracks=following_tracks,
        track_info=track_info,
        track_id=track_id
        )

@legacy_profile_bp.route('/user/<username>/followed_tracks/<int:track_id>')
@login_required
def followed_tracks(username, track_id):
    from sqlalchemy.orm import aliased
    
    # Fetch the user by username
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query with aliased User
    TrackOwner = aliased(User, name='track_owner')
    query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error: {e}")

    # Fetch tracks that the user follows along with the original posters
    followings_query = (
        db.session.query(TrackFollowing, Track, User)
        .join(Track, TrackFollowing.track_id == Track.id)
        .join(User, Track.user_id == User.id)  # Track's uploader
        .filter(TrackFollowing.follower_id == user.id)
        .all()
    )

    followed_tracks = []
    track_seen = set()

    for track_following, track, original_poster in followings_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            followed_tracks.append({
                'track': track,
                'original_poster': original_poster,
                'track_image_filename': track.track_image_filename,  # Ensuring image is included
                'follow_count': 0   # Will be updated later
            })

    # Extract track IDs
    track_ids = [track_info['track'].id for track_info in followed_tracks]

    if track_ids:
        # Fetch follow counts for each track
        follow_counts = dict(
            db.session.query(
                TrackFollowing.track_id,
                func.count(TrackFollowing.follower_id).label('follow_count')
            )
            .filter(TrackFollowing.track_id.in_(track_ids))
            .group_by(TrackFollowing.track_id)
            .all()
        )

        # Update follow counts
        for track_info in followed_tracks:
            track_id = track_info['track'].id
            track_info['follow_count'] = follow_counts.get(track_id, 0)

    title = tia_title("tracks_followed_by", username=user.username)

    return render_template(
        'followed_tracks.html',
        user=user,
        title=title,
        followed_tracks=followed_tracks,
        track_id=track_id,
        track=track
    )

def get_followed_tracks(user_id):
    """Retrieve tracks followed by the given user."""
    followed_tracks = (
        db.session.query(Track)
        .join(TrackFollower, TrackFollower.track_id == Track.id)
        .filter(TrackFollower.user_id == user_id)
        .all()
    )
    return followed_tracks  # Returns a list of Track objects

@legacy_profile_bp.route('/user/<username>/boostings')
@login_required
def boostings(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    base_query = (
        db.session.query(UserBoost, Track, User)
        .join(Track, UserBoost.track_id == Track.id)
        .join(User, UserBoost.user_id == User.id)
        .filter(Track.user_id == user.id)
        .filter(UserBoost.user_id != user.id)
    )

    if search_query:
        try:
            if filter_by == 'username':
                base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                base_query = base_query.filter(Track.title.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                base_query = base_query.filter(User.id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error in boostings: {e}")

    boost_rows = base_query.order_by(UserBoost.timestamp.desc()).all()

    title = tia_title("tracks_boostings_for", username=username)

    if not boost_rows:
        return render_template(
            'boostings.html',
            title=title,
            user=user,
            boosted_tracks=[],
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=zero_totals(),
        )

    reward_totals = zero_totals()
    boosted_tracks = []

    for boost, track_obj, booster in boost_rows:
        boost_count = boost.boost_count or 1
        calculated = calculate_resource_gain("Boost", boost_count, booster, user)
        formatted_rewards = _interaction_rewards(calculated)

        _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

        boosted_tracks.append({
            'track_id': track_obj.id,
            'boost_id': boost.id,
            'booster_username': booster.username if booster else "Unknown",
            'boost_count': track_obj.boost_count or 0,
            'listener_boost_count': boost_count,
            'boost_timestamp': boost.timestamp,
            'artist_username': user.username,
            'track_title': track_obj.title,
            'track_genre': track_obj.genre,
            'rewards': formatted_rewards,
        })

    title = tia_title("tracks_boostings_for", username=username)

    return render_template(
        'boostings.html',
        title=title,
        user=user,
        boosted_tracks=boosted_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id,
        rewards=reward_totals,
    )

@legacy_profile_bp.route('/user/<username>/boosted')
@login_required
def boosted(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    base_query = (
        db.session.query(UserBoost, Track, User)
        .join(Track, UserBoost.track_id == Track.id)
        .join(User, Track.user_id == User.id)
        .filter(UserBoost.user_id == user.id)
    )

    if search_query:
        try:
            if filter_by == 'username':
                base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                base_query = base_query.filter(Track.title.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                base_query = base_query.filter(User.id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error in boosted: {e}")

    boost_rows = base_query.order_by(UserBoost.timestamp.desc()).all()

    if not boost_rows:
        return render_template(
            'boosted.html',
            title=f"📼 Tracks Boosted By {username} 📼",
            user=user,
            boosted_tracks=[],
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=zero_totals(),
        )

    reward_totals = zero_totals()
    boosted_tracks = []

    for boost, track_obj, creator in boost_rows:
        boost_count = boost.boost_count or 1
        calculated = calculate_resource_gain("Boost", boost_count, user, creator)
        formatted_rewards = _interaction_rewards(calculated)

        _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

        boosted_tracks.append({
            'track_id': track_obj.id,
            'boost_id': boost.id,
            'boosted_by': user.username,
            'boost_count': track_obj.boost_count or 0,
            'listener_boost_count': boost_count,
            'boost_timestamp': boost.timestamp,
            'artist_username': creator.username if creator else "Unknown",
            'track_title': track_obj.title,
            'track_genre': track_obj.genre,
            'rewards': formatted_rewards,
        })

    title = tia_title("tracks_boosted_by", username=username)

    return render_template(
        'boosted.html',
        title=title,
        user=user,
        boosted_tracks=boosted_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id,
        rewards=reward_totals,
    )

@legacy_profile_bp.route('/user/<username>/downloadings')
@login_required
def downloadings(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    try:
        # Use raw SQL to avoid ORM join complications
        sql = f"""
        SELECT 
            d.id, d.user_id, d.track_id, d.timestamp, d.action,
            t.trackname, t.genre, t.artistname,
            u.username as downloader_username, u.id as downloader_id,
            o.username as owner_username, o.id as owner_id
        FROM downloadings d
        INNER JOIN track t ON t.id = d.track_id
        INNER JOIN user u ON u.id = d.user_id
        INNER JOIN user o ON o.id = t.user_id
        WHERE t.user_id = {user.id}
        ORDER BY d.timestamp DESC
        """
        
        # Apply search filters
        if search_query:
            if filter_by == 'username':
                sql += f" AND u.username LIKE '%{search_query}%'"
            elif filter_by == 'genre':
                sql += f" AND t.genre LIKE '%{search_query}%'"
            elif filter_by == 'trackname':
                sql += f" AND t.trackname LIKE '%{search_query}%'"
            elif filter_by == 'user_id' and search_query.isdigit():
                sql += f" AND t.user_id = {int(search_query)}"
        
        results = db.session.execute(text(sql)).fetchall()

        if not results:
            return render_template(
                'downloadings.html',
                user=user,
                title=f"📼 Tracks Downloadings For {username} 📼",
                downloadings_tracks=[],
                search_query=search_query,
                track=track,
                track_id=track_id,
                rewards=zero_totals(),
            )

        downloadings_tracks = []
        reward_totals = zero_totals()

        for row in results:
            # Unpack the row from raw SQL
            (d_id, d_user_id, d_track_id, d_timestamp, d_action,
             trackname, genre, artistname,
             downloader_username, downloader_id,
             owner_username, owner_id) = row
            
            # Create objects for compatibility
            class DownloadingRow:
                def __init__(self, **kwargs):
                    for k, v in kwargs.items():
                        setattr(self, k, v)
            
            class TrackRow:
                def __init__(self, **kwargs):
                    for k, v in kwargs.items():
                        setattr(self, k, v)
            
            class UserRow:
                def __init__(self, **kwargs):
                    for k, v in kwargs.items():
                        setattr(self, k, v)
            
            downloading = DownloadingRow(
                id=d_id, user_id=d_user_id, track_id=d_track_id, 
                timestamp=d_timestamp, action=d_action, download_count=1
            )
            track_obj = TrackRow(
                id=d_track_id, trackname=trackname, genre=genre, 
                artistname=artistname, title=trackname, downloads_count=0
            )
            downloading_user = UserRow(username=downloader_username, id=downloader_id)
            track_owner = UserRow(username=owner_username, id=owner_id)
            
            download_count = downloading.download_count or 1
            calculated = calculate_resource_gain("Download", download_count, downloading_user, track_owner)
            formatted_rewards = _interaction_rewards(calculated)

            _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

            track_title = track_obj.title or track_obj.trackname or ""
            artist_display = track_obj.artistname or track_owner.username

            downloadings_tracks.append({
                'track_id': track_obj.id,
                'track_title': track_title,
                'encoded_title': quote_plus(track_title) if track_title else '',
                'track_genre': track_obj.genre,
                'artist_username': track_owner.username,
                'artist_display': artist_display,
                'downloader_username': downloading_user.username,
                'download_count': download_count,
                'track_total_downloads': track_obj.downloads_count or 0,
                'download_time': downloading.timestamp.strftime('%Y-%m-%d %H:%M:%S') if downloading.timestamp else 'N/A',
                'rewards': formatted_rewards,
            })

        title = tia_title("tracks_downloadings_for", username=username)

        return render_template(
            'downloadings.html',
            user=user,
            title=title,
            downloadings_tracks=downloadings_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=reward_totals,
        )

    except Exception as e:
        db.session.rollback()
        logger.exception("Error retrieving downloadings")
        current_app.logger.exception("Error retrieving downloadings")
        return render_template(
            'downloadings.html',
            user=user,
            title="Error",
            downloadings_tracks=[],
            rewards=zero_totals(),
            error=str(e)
        ), 500

@legacy_profile_bp.route('/user/<username>/downloaded')
@login_required
def downloaded(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    try:
        # Join Downloadings, Track, and User (track owner)
        query = (
            db.session.query(Downloadings, Track, User)
            .join(Track, Downloadings.track_id == Track.id)
            .join(User, Track.user_id == User.id)
            .filter(Downloadings.user_id == user.id)
            .order_by(Downloadings.timestamp.desc())
        )

        # Search filter
        if search_query:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))

        results = query.all()

        if not results:
            return render_template(
                'downloaded.html',
                user=user,
                title=f"📼 Tracks Downloaded by {username} 📼",
                downloaded_tracks=[],
                search_query=search_query,
                track=track,
                track_id=track_id,
                rewards=zero_totals(),
            )

        downloaded_tracks = []
        reward_totals = zero_totals()

        for downloading, track_obj, track_owner in results:
            download_count = downloading.download_count or 1
            calculated = calculate_resource_gain("Download", download_count, user, track_owner)
            formatted_rewards = _interaction_rewards(calculated)

            _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

            track_title = track_obj.title or track_obj.trackname or ""
            artist_display = track_obj.artistname or track_owner.username

            downloaded_tracks.append({
                'track_id': track_obj.id,
                'track_title': track_title,
                'encoded_title': quote_plus(track_title) if track_title else '',
                'track_genre': track_obj.genre,
                'artist_username': track_owner.username,
                'artist_display': artist_display,
                'download_count': download_count,
                'track_total_downloads': track_obj.downloads_count or 0,
                'download_time': downloading.timestamp.strftime('%Y-%m-%d %H:%M:%S') if downloading.timestamp else 'N/A',
                'rewards': formatted_rewards,
            })

        return render_template(
            'downloaded.html',
            user=user,
            title=f"📼 Tracks Downloaded by {username} 📼",
            downloaded_tracks=downloaded_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=reward_totals,
        )

    except Exception as e:
        logger.exception("Error retrieving downloaded tracks")
        current_app.logger.exception("Error retrieving downloaded tracks")
        return render_template(
            'downloaded.html',
            user=user,
            title="Error",
            downloaded_tracks=[],
            rewards=zero_totals(),
            error=str(e)
        ), 500

@legacy_profile_bp.route('/user/<username>/commentings')
@login_required
def commentings(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("tracks_commentings_for", username=username)

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    try:
        comment_query = (
            db.session.query(UserComments, Track, User)
            .join(Track, UserComments.track_id == Track.id)
            .join(User, UserComments.user_id == User.id)
            .filter(Track.user_id == user.id)
            .filter(UserComments.user_id != user.id)
        )

        if search_query:
            try:
                if filter_by == 'username':
                    comment_query = comment_query.filter(User.username.ilike(f"%{search_query}%"))
                elif filter_by == 'genre':
                    comment_query = comment_query.filter(Track.genre.ilike(f"%{search_query}%"))
                elif filter_by == 'trackname':
                    comment_query = comment_query.filter(or_(Track.trackname.ilike(f"%{search_query}%"), Track.title.ilike(f"%{search_query}%")))
                elif filter_by == 'user_id' and search_query.isdigit():
                    comment_query = comment_query.filter(User.id == int(search_query))
            except ValueError as e:
                current_app.logger.error(f"Filtering error: {e}")

        comment_rows = comment_query.order_by(UserComments.timestamp.desc()).all()

        if not comment_rows:
            return render_template(
                'commentings.html',
                user=user,
                title=title,
                commenting_tracks=[],
                search_query=search_query,
                track=track,
                track_id=track_id,
                rewards=zero_totals(),
            )

        reward_totals = zero_totals()
        commenting_tracks = []

        for comment_record, track_obj, commenter in comment_rows:
            calculated = calculate_resource_gain("Comment", 1, commenter, user)
            formatted_rewards = _interaction_rewards(calculated)

            _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

            track_title = track_obj.title or track_obj.trackname or ""

            commenting_tracks.append({
                'track_id': track_obj.id,
                'track_title': track_title,
                'encoded_title': quote_plus(track_title) if track_title else '',
                'track_genre': track_obj.genre,
                'artist_username': user.username,
                'artist_display': track_obj.artistname or user.username,
                'commenter_username': commenter.username,
                'comment_text': comment_record.text,
                'comment_time': comment_record.timestamp.strftime('%Y-%m-%d %H:%M:%S') if comment_record.timestamp else 'N/A',
                'track_comment_count': track_obj.comment_count or 0,
                'rewards': formatted_rewards,
            })

        return render_template(
            'commentings.html',
            user=user,
            title=title,
            commenting_tracks=commenting_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=reward_totals,
        )

    except Exception as e:
        logger.exception("Error retrieving comments made to %s", username)
        current_app.logger.exception("Error retrieving comments made to %s", username)
        return render_template(
            'commentings.html',
            user=user,
            title=title,
            commenting_tracks=[],
            rewards=zero_totals(),
            error=str(e)
        ), 500

@legacy_profile_bp.route('/user/<username>/commented')
@login_required
def commented(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("tracks_commented_by", username=username)

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    try:
        commented_query = (
            db.session.query(UserComments, Track, User)
            .join(Track, UserComments.track_id == Track.id)
            .join(User, Track.user_id == User.id)
            .filter(UserComments.user_id == user.id)
        )

        if search_query:
            try:
                if filter_by == 'username':
                    commented_query = commented_query.filter(User.username.ilike(f"%{search_query}%"))
                elif filter_by == 'genre':
                    commented_query = commented_query.filter(Track.genre.ilike(f"%{search_query}%"))
                elif filter_by == 'trackname':
                    commented_query = commented_query.filter(or_(Track.trackname.ilike(f"%{search_query}%"), Track.title.ilike(f"%{search_query}%")))
                elif filter_by == 'user_id' and search_query.isdigit():
                    commented_query = commented_query.filter(User.id == int(search_query))
            except ValueError as e:
                current_app.logger.error(f"Filtering error: {e}")

        commented_rows = commented_query.order_by(UserComments.timestamp.desc()).all()

        if not commented_rows:
            return render_template(
                'commented.html',
                user=user,
                title=title,
                commented_tracks=[],
                search_query=search_query,
                track=track,
                track_id=track_id,
                rewards=zero_totals(),
            )

        reward_totals = zero_totals()
        commented_tracks = []

        for comment_record, track_obj, track_owner in commented_rows:
            calculated = calculate_resource_gain("Comment", 1, user, track_owner)
            formatted_rewards = _interaction_rewards(calculated)

            _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

            track_title = track_obj.title or track_obj.trackname or ""

            commented_tracks.append({
                'track_id': track_obj.id,
                'track_title': track_title,
                'encoded_title': quote_plus(track_title) if track_title else '',
                'track_genre': track_obj.genre,
                'artist_username': track_owner.username,
                'artist_display': track_obj.artistname or track_owner.username,
                'comment_text': comment_record.text,
                'comment_time': comment_record.timestamp.strftime('%Y-%m-%d %H:%M:%S') if comment_record.timestamp else 'N/A',
                'track_comment_count': track_obj.comment_count or 0,
                'rewards': formatted_rewards,
            })

        return render_template(
            'commented.html',
            user=user,
            title=title,
            commented_tracks=commented_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=reward_totals,
        )

    except Exception as e:
        logger.exception("Error retrieving commented tracks")
        current_app.logger.exception("Error retrieving commented tracks")
        return render_template(
            'commented.html',
            user=user,
            title=title,
            commented_tracks=[],
            rewards=zero_totals(),
            error=str(e)
        ), 500

@legacy_profile_bp.route('/user/<username>/tracklikenings')
@login_required
def tracklikenings(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("tracks_likenings_for", username=username)
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    base_query = (
        db.session.query(UserLike, Track, User)
        .join(Track, UserLike.track_id == Track.id)
        .join(User, UserLike.user_id == User.id)
        .filter(Track.user_id == user.id)
        .filter(UserLike.user_id != user.id)
    )

    if search_query:
        try:
            if filter_by == 'username':
                base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                base_query = base_query.filter(Track.title.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                base_query = base_query.filter(UserLike.user_id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error in tracklikenings: {e}")

    like_rows = base_query.order_by(UserLike.timestamp.desc()).all()

    if not like_rows:
        return render_template(
            'tracklikenings.html',
            user=user,
            title=title,
            likenings_tracks=[],
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=zero_totals(),
        )

    reward_totals = zero_totals()
    likenings_tracks = []

    for like, track_obj, liker in like_rows:
        user_like_count = like.like_count or 1
        calculated = calculate_resource_gain("Like", user_like_count, liker, user)
        formatted_rewards = _interaction_rewards(calculated)

        _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

        likenings_tracks.append({
            'track_id': track_obj.id,
            'like_id': like.id,
            'likening_by': liker.username if liker else "Unknown",
            'like_count': track_obj.like_count or 0,
            'listener_like_count': user_like_count,
            'like_timestamp': like.timestamp,
            'artist': track_obj.artistname,
            'artist_username': user.username,
            'track_title': track_obj.title,
            'track_genre': track_obj.genre,
            'encoded_title': quote_plus(track_obj.title) if track_obj.title else '',
            'rewards': formatted_rewards,
        })

    return render_template(
        'tracklikenings.html',
        user=user,
        title=title,
        likenings_tracks=likenings_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id,
        rewards=reward_totals,
    )

@legacy_profile_bp.route('/user/<username>/specifictracks', methods=['GET'])
@login_required
def specifictracks(username):
    """User's uploaded tracks list (legacy footer / profile links)."""
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    tracks_data = (
        Track.query.filter_by(user_id=user.id)
        .filter(Track.is_deleted == False)
        .all()
    )
    title = f"{user.username}'s Specific Tracks"
    return render_template(
        "specifictracks.html",
        title=title,
        tracks_data=tracks_data,
        user=user,
    )


@legacy_profile_bp.route('/user/<username>/likedtracks')
@login_required
def likedtracks(username):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    title = tia_title("tracks_liked_by", username=username)
    liked_tracks = []

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error: {e}")

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    base_query = (
        db.session.query(UserLike, Track, User)
        .join(Track, UserLike.track_id == Track.id)
        .join(User, Track.user_id == User.id)
        .filter(UserLike.user_id == user.id)
    )

    if search_query:
        try:
            if filter_by == 'username':
                base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                base_query = base_query.filter(Track.title.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                base_query = base_query.filter(User.id == int(search_query))
        except ValueError as e:
            current_app.logger.error(f"Filtering error in likedtracks: {e}")

    liked_rows = base_query.order_by(UserLike.timestamp.desc()).all()

    if not liked_rows:
        return render_template(
            'likedtracks.html',
            user=user,
            track=track,
            title=title,
            liked_tracks=[],
            search_query=search_query,
            track_id=track_id,
            rewards=zero_totals(),
        )

    reward_totals = zero_totals()
    liked_tracks = []

    for like, track_obj, creator in liked_rows:
        user_like_count = like.like_count or 1
        calculated = calculate_resource_gain("Like", user_like_count, user, creator)
        formatted_rewards = _interaction_rewards(calculated)

        _accumulate_reward_totals(reward_totals, formatted_rewards, roles, tokens)

        liked_tracks.append({
            'track_id': track_obj.id,
            'like_id': like.id,
            'liked_by': user.username,
            'like_count': track_obj.like_count or 0,
            'listener_like_count': user_like_count,
            'like_timestamp': like.timestamp,
            'artist': track_obj.artistname,
            'artist_username': creator.username,
            'track_title': track_obj.title,
            'track_genre': track_obj.genre,
            'rewards': formatted_rewards,
        })

    return render_template(
        'likedtracks.html',
        user=user,
        track=track,
        title=title,
        liked_tracks=liked_tracks,
        search_query=search_query,
        track_id=track_id,
        rewards=reward_totals,
    )
