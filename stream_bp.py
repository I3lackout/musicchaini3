from flask import Blueprint, render_template, jsonify
from flask_login import current_user, login_required
from app import db, Track, User, TrackLikenings, UserRepost, TrackFollower, Downloadings, Commentings

stream_bp = Blueprint('stream', __name__)

# Helper function to avoid repetition
def build_interaction_data(query_result, interaction_type):
    return [
        {
            "track_id": r.id,
            "trackname": r.trackname,
            "genre": r.genre,
            "artist_username": r.artist_username,
            "artist_user_id": r.artist_user_id,
            "interaction_timestamp": r.interaction_timestamp,
            "listener_username": r.listener_username,
            "action": r.action,
            "type": interaction_type
        }
        for r in query_result
    ]

@stream_bp.route("/stream", methods=["GET"])
@stream_bp.route("/stream/<int:track_id>", methods=["GET"])
@login_required
def stream(track_id=None):
    title = "MusicChain - Stream"
    user = current_user
    track_data = None  # Default to None if no track data is found

    if track_id:
        track = Track.query.get(track_id)
        if track:
            track_data = {
                'id': track.id,
                'genre': track.genre,
                'name': track.trackname,
            }
        else:
            track_data = None  # In case track_id doesn't match any track
    else:
        track_data = None  # In case track_id isn't provided

    interactions_data = []

    # Fetch Likes
    recent_likes = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackLikenings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        TrackLikenings.action
    ).join(TrackLikenings, TrackLikenings.track_id == Track.id) \
     .join(User, User.id == TrackLikenings.user_id) \
     .order_by(TrackLikenings.timestamp.desc()).limit(1300).all()
    interactions_data.extend(build_interaction_data(recent_likes, "like"))

    # Fetch Reposts
    recent_reposts = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        UserRepost.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        UserRepost.action
    ).join(UserRepost, UserRepost.track_id == Track.id) \
     .join(User, User.id == UserRepost.user_id) \
     .order_by(UserRepost.timestamp.desc()).limit(1300).all()
    interactions_data.extend(build_interaction_data(recent_reposts, "repost"))

    # Fetch Follows
    recent_follows = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackFollower.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        TrackFollower.action
    ).join(TrackFollower, TrackFollower.track_id == Track.id) \
    .join(User, User.id == TrackFollower.follower_id) \
    .order_by(TrackFollower.timestamp.desc()).limit(1300).all()
    interactions_data.extend(build_interaction_data(recent_follows, "follow"))

    # Fetch Downloads
    recent_downloads = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Downloadings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        Downloadings.action
    ).join(Downloadings, Downloadings.track_id == Track.id) \
     .join(User, User.id == Downloadings.user_id) \
     .order_by(Downloadings.timestamp.desc()).limit(1300).all()
    interactions_data.extend(build_interaction_data(recent_downloads, "download"))

    # Fetch Comments
    recent_comments = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Commentings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        Commentings.action
    ).join(Commentings, Commentings.track_id == Track.id) \
     .join(User, User.id == Commentings.user_id) \
     .order_by(Commentings.timestamp.desc()).limit(1300).all()
    interactions_data.extend(build_interaction_data(recent_comments, "comment"))

    # Sort all interactions by timestamp (interaction_timestamp)
    interactions_data.sort(key=lambda x: x["interaction_timestamp"], reverse=True)

    return render_template("stream.html", interactions=interactions_data, track=track_data, user=user, title=title)
