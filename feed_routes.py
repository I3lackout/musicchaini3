"""
Feed and recommendation routes module
Handles content discovery, recommendations, and user favourites
"""

from flask import Blueprint, render_template, request, session, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, text
from sqlalchemy.orm import aliased
from datetime import datetime, timedelta
from urllib.parse import quote_plus
from blockchain_models import db, User, Track, UserLike, UserBoost, TrackFollower, Downloadings, Commentings, UserListening, UserFavourite, PInteraction, TInteraction, TIER_ICONS

# Create blueprint
feed_bp = Blueprint('feed', __name__)

# Constants for MCCC calculation
MCCC_PER_SEC_LISTENER = 0.0000003521316
MCCC_PER_SEC_CREATOR = 0.00000000361
MCCC_PER_SEC_CHAIN = 0.00000000301


@feed_bp.route('/recommendation')
@login_required
def recommendation():
    """Get personalized track recommendations based on user's listening history"""
    # Get genres listened to by current user
    listened_genres = (
        db.session.query(Track.genre)
        .join(UserListening, UserListening.track_id == Track.id)
        .filter(UserListening.user_id == current_user.id)
        .distinct()
        .all()
    )
    listened_genres = [g[0] for g in listened_genres if g[0]]

    if not listened_genres:
        flash("You haven't listened to enough tracks yet to get recommendations 💡", 'info')
        return render_template('recommendation.html', recommendations=[])

    # Subqueries for counts
    like_subq = db.session.query(UserLike.track_id, func.count(UserLike.id).label('like_count')).group_by(UserLike.track_id).subquery()
    boost_subq = db.session.query(UserBoost.track_id, func.count(UserBoost.id).label('boost_count')).group_by(UserBoost.track_id).subquery()
    follow_subq = db.session.query(TrackFollower.track_id, func.count(TrackFollower.id).label('follow_count')).group_by(TrackFollower.track_id).subquery()
    download_subq = db.session.query(Downloadings.track_id, func.count(Downloadings.id).label('download_count')).group_by(Downloadings.track_id).subquery()
    comment_subq = db.session.query(Commentings.track_id, func.count(Commentings.id).label('comment_count')).group_by(Commentings.track_id).subquery()

    # Fetch recommended tracks
    raw_tracks = db.session.query(
        Track,
        User,
        User.gas_balance,
        func.coalesce(like_subq.c.like_count, 0),
        func.coalesce(boost_subq.c.boost_count, 0),
        func.coalesce(follow_subq.c.follow_count, 0),
        func.coalesce(download_subq.c.download_count, 0),
        func.coalesce(comment_subq.c.comment_count, 0)
    ).select_from(Track)\
     .join(User, Track.user_id == User.id)\
     .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
     .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)\
     .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
     .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
     .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
     .filter(Track.genre.in_(listened_genres), Track.user_id != current_user.id)\
     .all()

    # Process and calculate MCCC
    track_data = []
    for track, owner, gas_balance, like_count, boost_count, follow_count, download_count, comment_count in raw_tracks:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.boost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.025
        downloads_mccc = (track.downloads_count or 0) * 0.231
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        track_data.append({
            'track': track,
            'trackname': track.trackname,
            'encoded_title': track.title.replace(' ', '+'),
            'owner': owner,
            'total_mccc': total_mccc,
            'gas_balance': gas_balance,
            'like_count': like_count,
            'boost_count': boost_count,
            'follow_count': follow_count,
            'download_count': download_count,
            'comment_count': comment_count
        })

    sorted_tracks = sorted(track_data, key=lambda x: x['total_mccc'], reverse=True)[:30]
    return render_template('recommendation.html', recommendations=sorted_tracks)


@feed_bp.route('/favourite-recordings', methods=['GET', 'POST'])
@login_required
def favourite_recordings():
    """Legacy /favourite-recordings path — full library-style track context."""
    from routes.track.track_routes import favourite_recordings as track_favourite_recordings

    return track_favourite_recordings()


@feed_bp.route('/playlists', methods=['GET', 'POST'])
@login_required
def playlists():
    """Legacy playlists hub — renders playlists.html at /playlists."""
    from routes.track.track_routes import Playlist, PlaylistTrack, get_playlist_lia_summary

    title = "MusicChain - 🎵📚 Your Playlists 📚🎵"
    user = current_user
    user_status = session.get('user_status', 'guest')

    tier = getattr(user, 'tier', 0) or 0
    tier_names = {0: 'guest', 1: 'outer', 2: 'iron', 3: 'bronze', 4: 'silver', 5: 'gold', 6: 'platinum', 7: 'diamond'}
    user_level = tier_names.get(int(tier), 'guest')

    playlist_limits = {
        'guest': {'playlists': 0, 'tracks_per_playlist': 0},
        'outer': {'playlists': 1, 'tracks_per_playlist': 13},
        'iron': {'playlists': 2, 'tracks_per_playlist': 31},
        'bronze': {'playlists': 3, 'tracks_per_playlist': 52},
        'silver': {'playlists': 5, 'tracks_per_playlist': 103},
        'gold': {'playlists': 10, 'tracks_per_playlist': 213},
        'platinum': {'playlists': 20, 'tracks_per_playlist': 552},
        'diamond': {'playlists': 50, 'tracks_per_playlist': 1131},
    }
    limits = playlist_limits.get(user_level, playlist_limits['guest'])

    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        playlist_name = (data.get('name') or '').strip()
        playlist_description = (data.get('description') or '').strip()
        if not playlist_name:
            return jsonify({'error': 'Playlist name is required'}), 400

        current_playlist_count = Playlist.query.filter_by(user_id=user.id).count()
        if current_playlist_count >= limits['playlists']:
            return jsonify({
                'error': f'Playlist limit reached ({limits["playlists"]}) for {user_level} tier',
            }), 403

        new_playlist = Playlist(
            name=playlist_name,
            description=playlist_description,
            user_id=user.id,
        )
        db.session.add(new_playlist)
        db.session.commit()
        return jsonify({
            'id': new_playlist.id,
            'name': new_playlist.name,
            'description': new_playlist.description,
            'created_at': new_playlist.created_at.isoformat() if new_playlist.created_at else None,
            'tracks_count': 0,
            'total_duration': 0,
        }), 201

    playlists_data = []
    for playlist in Playlist.query.filter_by(user_id=user.id).all():
        playlist_tracks = (
            db.session.query(Track)
            .join(PlaylistTrack, Track.id == PlaylistTrack.track_id)
            .filter(PlaylistTrack.playlist_id == playlist.id)
            .order_by(PlaylistTrack.position)
            .all()
        )
        total_duration = sum(track.playtime or 0 for track in playlist_tracks)
        processed_tracks = []
        for track in playlist_tracks:
            processed_tracks.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'duration': track.playtime or 0,
                'genre': track.genre,
                'encoded_title': quote_plus(track.title) if track.title else '',
            })

        lia_summary = {}
        try:
            lia_summary = get_playlist_lia_summary(playlist.id, user.id)
        except Exception:
            lia_summary = {}

        playlists_data.append({
            'id': playlist.id,
            'name': playlist.name,
            'description': playlist.description,
            'created_at': playlist.created_at,
            'tracks_count': len(playlist_tracks),
            'total_duration': total_duration,
            'tracks': processed_tracks,
            'hit_count': getattr(playlist, 'hit_count', 0) or 0,
            'like_count': getattr(playlist, 'like_count', 0) or 0,
            'follow_count': getattr(playlist, 'follow_count', 0) or 0,
            'is_public': getattr(playlist, 'is_public', False) or False,
            'is_favourited': False,
            'invite_key': getattr(playlist, 'invite_key', None),
            'lia_earnings': lia_summary,
        })

    sample_tracks = (
        Track.query.filter(Track.audio_filename.isnot(None))
        .order_by(Track.uploaded_at.desc())
        .limit(20)
        .all()
    )
    tracks_data = [{
        'id': track.id,
        'title': track.title,
        'trackname': track.trackname,
        'artistname': track.artistname,
        'genre': track.genre,
        'encoded_title': quote_plus(track.title) if track.title else '',
    } for track in sample_tracks]

    return render_template(
        'playlists.html',
        title=title,
        user=user,
        user_status=user_status,
        playlists_data=playlists_data,
        tracks_data=tracks_data,
        user_level=user_level,
        limits=limits,
    )


@feed_bp.route('/playlists-library')
@login_required
def playlists_library():
    """Playlists page using library.js and styling"""
    try:
        # Get user's playlists with tracks
        user_playlists = Playlist.query.filter_by(user_id=current_user.id).all()
        playlists_data = []

        for playlist in user_playlists:
            # Get tracks in this playlist
            playlist_tracks = []
            if playlist.track_ids:
                track_ids = [int(tid.strip()) for tid in playlist.track_ids.split(',') if tid.strip().isdigit()]
                tracks = Track.query.filter(Track.id.in_(track_ids)).all()
                
                for track in tracks:
                    playlist_tracks.append({
                        'id': track.id,
                        'title': track.title,
                        'artistname': track.artistname,
                        'genre': track.genre,
                        'duration': track.playtime or 0,
                        'audio_filename': track.audio_filename,
                        'track_image_filename': track.track_image_filename,
                    })

            playlists_data.append({
                'id': playlist.id,
                'name': playlist.name,
                'description': playlist.description,
                'created_at': playlist.created_at,
                'track_count': len(playlist_tracks),
                'tracks': playlist_tracks
            })

        return render_template('playlists_library.html', playlists=playlists_data)

    except Exception as e:
        # Handle case where Playlist model doesn't exist
        return render_template('playlists_library.html', playlists=[])


@feed_bp.route('/feed')
@login_required
def feed():
    """Main feed with trending tracks and discoveries"""
    # Subqueries for counts
    like_subq = db.session.query(
        UserLike.track_id,
        func.count(UserLike.id).label('like_count')
    ).group_by(UserLike.track_id).subquery()

    boost_subq = db.session.query(
        UserBoost.track_id,
        func.count(UserBoost.id).label('boost_count')
    ).group_by(UserBoost.track_id).subquery()

    follow_subq = db.session.query(
        TrackFollower.track_id,
        func.count(TrackFollower.id).label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    download_subq = db.session.query(
        Downloadings.track_id,
        func.count(Downloadings.id).label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comment_subq = db.session.query(
        Commentings.track_id,
        func.count(Commentings.id).label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    def get_trending_tracks(metric_label, time_filter=None):
        query = db.session.query(
            Track,
            User.username,
            func.coalesce(like_subq.c.like_count, 0).label('like_count'),
            func.coalesce(boost_subq.c.boost_count, 0).label('boost_count'),
            func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
            func.coalesce(download_subq.c.download_count, 0).label('download_count'),
            func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
        ).select_from(Track)\
         .join(User, Track.user_id == User.id)\
         .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
         .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)\
         .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
         .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)

        # Apply time filter if specified
        if time_filter:
            if time_filter == 'recent':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=7))
            elif time_filter == 'hot':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=3))
            elif time_filter == 'fresh':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=1))

        results = query.order_by(db.desc(text(metric_label))).limit(50).all()

        processed = []
        for track, username, like_count, boost_count, follow_count, download_count, comment_count in results:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.boost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.000466
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

            listenings_count = db.session.query(func.count(UserListening.id)).filter(UserListening.track_id == track.id).scalar() or 0

            processed.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'username': username,
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'track_image_filename': track.track_image_filename,
                'listenings': listenings_count,
                'playtime': playtime,
                'download_count': download_count,
                'follow_count': follow_count,
                'like_count': like_count,
                'boost_count': boost_count,
                'comment_count': comment_count,
                'total_mccc': total_mccc,
            })

        return processed

    feed_data = {
        "🔥 Hot This Week 🔥": get_trending_tracks('like_count', 'recent'),
        "⚡ Rising Fast ⚡": get_trending_tracks('boost_count', 'recent'),
        "🌟 New Discoveries 🌟": get_trending_tracks('follow_count', 'fresh'),
        "📈 Trending Up 📈": get_trending_tracks('download_count', 'recent'),
        "💭 Active Discussions 💭": get_trending_tracks('comment_count', 'hot'),
        "💎 Highest McCC Value 💎": get_trending_tracks('playtime', 'recent'),
    }

    return render_template('feed.html', title="MusicChain - Feed (Top Tracks)", feed_data=feed_data)


def _trending_feed_data(limit=9):
    """Shared trending-track query used by feed and feed-temps."""
    like_subq = db.session.query(
        UserLike.track_id,
        func.count(UserLike.id).label('like_count')
    ).group_by(UserLike.track_id).subquery()

    boost_subq = db.session.query(
        UserBoost.track_id,
        func.count(UserBoost.id).label('boost_count')
    ).group_by(UserBoost.track_id).subquery()

    follow_subq = db.session.query(
        TrackFollower.track_id,
        func.count(TrackFollower.id).label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    download_subq = db.session.query(
        Downloadings.track_id,
        func.count(Downloadings.id).label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comment_subq = db.session.query(
        Commentings.track_id,
        func.count(Commentings.id).label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    def get_trending_tracks(metric_label, time_filter=None):
        query = db.session.query(
            Track,
            User.username,
            func.coalesce(like_subq.c.like_count, 0).label('like_count'),
            func.coalesce(boost_subq.c.boost_count, 0).label('boost_count'),
            func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
            func.coalesce(download_subq.c.download_count, 0).label('download_count'),
            func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
        ).select_from(Track)\
         .join(User, Track.user_id == User.id)\
         .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
         .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)\
         .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
         .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)

        if time_filter:
            if time_filter == 'recent':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=7))
            elif time_filter == 'hot':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=3))
            elif time_filter == 'fresh':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=1))

        results = query.order_by(db.desc(text(metric_label))).limit(limit).all()

        processed = []
        for track, username, like_count, boost_count, follow_count, download_count, comment_count in results:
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

            listenings_count = (
                db.session.query(func.count(UserListening.id))
                .filter(UserListening.track_id == track.id)
                .scalar()
                or 0
            )

            processed.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'username': username,
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'track_image_filename': track.track_image_filename,
                'listenings': listenings_count,
                'playtime': playtime,
                'download_count': download_count,
                'follow_count': follow_count,
                'like_count': like_count,
                'boost_count': boost_count,
                'comment_count': comment_count,
                'total_mccc': total_mccc,
            })

        return processed

    return {
        "🔥 Hot This Week 🔥": get_trending_tracks('like_count', 'recent'),
        "⚡ Rising Fast ⚡": get_trending_tracks('boost_count', 'recent'),
        "🌟 New Discoveries 🌟": get_trending_tracks('follow_count', 'fresh'),
        "📈 Trending Up 📈": get_trending_tracks('download_count', 'recent'),
        "💭 Active Discussions 💭": get_trending_tracks('comment_count', 'hot'),
        "💎 Highest McCC Value 💎": get_trending_tracks('playtime', 'recent'),
    }


@feed_bp.route('/feed-temps')
@login_required
def feed_temps():
    """Trending tracks (temperature feed)."""
    return render_template('feed_temps.html', feed_data=_trending_feed_data(limit=9))


@feed_bp.route('/highest_valuable')
@login_required
def highest_valuable_tracks():
    tracks_data = db.session.query(Track, User).join(User, Track.user_id == User.id).all()
    processed = []

    for track, owner in tracks_data:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        total_mccc = round(
            listener_mccc + creator_mccc + chain_mccc
            + (track.like_count or 0) * 0.000466
            + (track.boost_count or 0) * 0.000466
            + (track.track_followers_count or 0) * 0.025
            + (track.downloads_count or 0) * 0.231
            + (track.comment_count or 0) * 0.000466,
            10,
        )
        listenings_count = (
            db.session.query(func.count(UserListening.id))
            .filter(UserListening.track_id == track.id)
            .scalar()
            or 0
        )
        processed.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': listenings_count,
            'playtime': playtime,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0,
        })

    top_valuable_tracks = sorted(processed, key=lambda x: x['total_mccc'], reverse=True)
    return render_template(
        'highest_valuable.html',
        title='Most Valuable Tracks',
        top_tracks=top_valuable_tracks[:103],
    )


@feed_bp.route('/most_wanted')
@login_required
def most_wanted():
    from blockchain_models import Commentings, PInteraction, TInteraction

    likes_subq = db.session.query(UserLike.track_id, func.count().label('like_count')).group_by(UserLike.track_id).subquery()
    boosts_subq = db.session.query(UserBoost.track_id, func.count().label('boost_count')).group_by(UserBoost.track_id).subquery()
    follows_subq = db.session.query(TrackFollower.track_id, func.count().label('follow_count')).group_by(TrackFollower.track_id).subquery()
    downloads_subq = db.session.query(Downloadings.track_id, func.count().label('download_count')).group_by(Downloadings.track_id).subquery()
    comments_subq = db.session.query(Commentings.track_id, func.count().label('comment_count')).group_by(Commentings.track_id).subquery()
    listenings_subq = db.session.query(UserListening.track_id, func.count().label('listenings_count')).group_by(UserListening.track_id).subquery()

    query = db.session.query(
        Track,
        User,
        func.coalesce(likes_subq.c.like_count, 0).label("likes"),
        func.coalesce(boosts_subq.c.boost_count, 0).label("boosts"),
        func.coalesce(follows_subq.c.follow_count, 0).label("follows"),
        func.coalesce(downloads_subq.c.download_count, 0).label("downloads"),
        func.coalesce(comments_subq.c.comment_count, 0).label("comments"),
        func.coalesce(listenings_subq.c.listenings_count, 0).label("listenings"),
    ).select_from(Track)\
     .join(User, Track.user_id == User.id)\
     .outerjoin(likes_subq, likes_subq.c.track_id == Track.id)\
     .outerjoin(boosts_subq, boosts_subq.c.track_id == Track.id)\
     .outerjoin(follows_subq, follows_subq.c.track_id == Track.id)\
     .outerjoin(downloads_subq, downloads_subq.c.track_id == Track.id)\
     .outerjoin(comments_subq, comments_subq.c.track_id == Track.id)\
     .outerjoin(listenings_subq, listenings_subq.c.track_id == Track.id)\
     .order_by(Track.playtime.desc())\
     .limit(103)

    processed_tracks_data = []
    for track, owner, likes, boosts, follows, downloads, comments, listenings in query.all():
        playtime = track.playtime or 0
        total_mccc = round(
            playtime * MCCC_PER_SEC_LISTENER
            + playtime * MCCC_PER_SEC_CREATOR
            + playtime * MCCC_PER_SEC_CHAIN
            + (track.like_count or 0) * 0.000466
            + (track.boost_count or 0) * 0.000466
            + (track.track_followers_count or 0) * 0.025
            + (track.downloads_count or 0) * 0.231
            + (track.comment_count or 0) * 0.000466,
            10,
        )
        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': listenings,
            'playtime': playtime,
            'like_count': likes,
            'boost_count': boosts,
            'track_followers_count': follows,
            'downloads_count': downloads,
            'comment_count': comments,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0,
        })

    TIER_ORDER = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"]
    TIER_ICONS = {tier: tier for tier in TIER_ORDER}
    TIER_REQUIREMENTS = {}
    return render_template(
        'most_wanted.html',
        tracks=processed_tracks_data,
        TIER_ORDER=TIER_ORDER,
        TIER_REQUIREMENTS=TIER_REQUIREMENTS,
        TIER_ICONS=TIER_ICONS,
    )


@feed_bp.route('/top_chainers')
@login_required
def top_chainers():
    listening_subq = db.session.query(
        UserListening.user_id,
        func.coalesce(func.sum(UserListening.playtime), 0).label('total_listening_time'),
    ).group_by(UserListening.user_id).subquery()

    received_subq = db.session.query(
        Track.user_id.label('user_id'),
        func.coalesce(func.sum(Track.playtime), 0).label('total_received_playtime'),
    ).group_by(Track.user_id).subquery()

    tracks_count_subq = db.session.query(
        Track.user_id,
        func.count(Track.id).label('tracks_uploaded'),
    ).group_by(Track.user_id).subquery()

    personal_interactions_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('personal_interactions'),
    ).group_by(PInteraction.user_id).subquery()

    track_interactions_subq = (
        db.session.query(
            Track.user_id.label('user_id'),
            func.coalesce(func.count(TInteraction.id), 0).label('track_interactions'),
        )
        .select_from(Track)
        .outerjoin(TInteraction, TInteraction.track_id == Track.id)
        .group_by(Track.user_id)
        .subquery()
    )

    pinter_sent_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('pinter'),
    ).group_by(PInteraction.user_id).subquery()

    tinter_sent_subq = db.session.query(
        TInteraction.user_id.label('user_id'),
        func.count(TInteraction.id).label('tinter_sent'),
    ).group_by(TInteraction.user_id).subquery()

    users = (
        db.session.query(
            User.id,
            User.username,
            User.badge,
            User.mccc_balance,
            User.fuel_balance,
            User.gas_balance,
            User.itc_balance,
            User.is_deleted,
            func.coalesce(listening_subq.c.total_listening_time, 0).label('total_listening_time'),
            func.coalesce(received_subq.c.total_received_playtime, 0).label('total_received_playtime'),
            func.coalesce(tracks_count_subq.c.tracks_uploaded, 0).label('tracks_uploaded'),
            func.coalesce(personal_interactions_subq.c.personal_interactions, 0).label('personal_interactions'),
            func.coalesce(track_interactions_subq.c.track_interactions, 0).label('track_interactions'),
            func.coalesce(pinter_sent_subq.c.pinter, 0).label('pinter'),
            func.coalesce(tinter_sent_subq.c.tinter_sent, 0).label('tinter_sent'),
        )
        .select_from(User)
        .filter(User.is_deleted == False)
        .filter(User.economic_node_state.notin_(["ghost", "soft_disabled", "banned"]))
        .outerjoin(listening_subq, listening_subq.c.user_id == User.id)
        .outerjoin(received_subq, received_subq.c.user_id == User.id)
        .outerjoin(tracks_count_subq, tracks_count_subq.c.user_id == User.id)
        .outerjoin(personal_interactions_subq, personal_interactions_subq.c.user_id == User.id)
        .outerjoin(track_interactions_subq, track_interactions_subq.c.user_id == User.id)
        .outerjoin(pinter_sent_subq, pinter_sent_subq.c.user_id == User.id)
        .outerjoin(tinter_sent_subq, tinter_sent_subq.c.user_id == User.id)
        .distinct()
        .all()
    )

    max_values = {
        'mccc': max([u.mccc_balance or 0 for u in users] or [1]),
        'playtime': max([u.total_listening_time or 0 for u in users] or [1]),
        'playtime2': max([u.total_received_playtime or 0 for u in users] or [1]),
        'fuel': max([u.fuel_balance or 0 for u in users] or [1]),
        'gas': max([u.gas_balance or 0 for u in users] or [1]),
        'itc': max([u.itc_balance or 0 for u in users] or [1]),
        'pinter': max([u.pinter or 0 for u in users] or [1]),
        'tinter': max([u.track_interactions or 0 for u in users] or [1]),
    }
    for key in ('mccc', 'playtime', 'playtime2', 'fuel', 'gas', 'itc', 'pinter', 'tinter'):
        if max_values[key] == 0:
            max_values[key] = 1

    weighted_users = []
    for u in users:
        total_sent = (u.pinter or 0) + (u.tinter_sent or 0)
        if (
            total_sent <= 0
            and (u.total_listening_time or 0) <= 0
            and (u.mccc_balance or 0) <= 1.03
            and (u.itc_balance or 0) <= 0
        ):
            continue
        score = (
            (u.mccc_balance or 0) / max_values['mccc'] * 0.18
            + (u.total_listening_time or 0) / max_values['playtime'] * 0.18
            + (u.total_received_playtime or 0) / max_values['playtime2'] * 0.135
            + (u.fuel_balance or 0) / max_values['fuel'] * 0.0675
            + (u.gas_balance or 0) / max_values['gas'] * 0.0675
            + (u.itc_balance or 0) / max_values['itc'] * 0.10
            + (u.pinter or 0) / max_values['pinter'] * 0.135
            + (u.track_interactions or 0) / max_values['tinter'] * 0.135
        )
        weighted_users.append({
            'id': u.id,
            'username': u.username,
            'badge': u.badge,
            'mccc_balance': round(u.mccc_balance or 0, 6),
            'fuel_balance': round(u.fuel_balance or 0, 6),
            'gas_balance': round(u.gas_balance or 0, 6),
            'itc_balance': round(u.itc_balance or 0, 6),
            'total_listening_time': u.total_listening_time or 0,
            'total_received_playtime': u.total_received_playtime or 0,
            'tracks_uploaded': u.tracks_uploaded or 0,
            'personal_interactions': u.personal_interactions or 0,
            'track_interactions': u.track_interactions or 0,
            'total_sent_interactions': total_sent,
            'score': round(score, 6),
        })

    weighted_users.sort(key=lambda x: x['score'], reverse=True)
    return render_template('top_chainers.html', users=weighted_users, TIER_ICONS=TIER_ICONS)
