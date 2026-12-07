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
from routes.tier.tier_functions import resolve_tier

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
    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items
        attach_track_intelligence_to_items(db.session, sorted_tracks)
    except Exception:
        pass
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
    """Playlists page in the library using PMC cards and real library.js styling."""
    from app import render_playlist_library_page, playlists as app_playlists
    if request.method == 'POST':
        return app_playlists()
    return render_playlist_library_page()


@feed_bp.route('/playlists-library')
@login_required
def playlists_library():
    """Playlists page in the library using PMC cards and real library.js styling"""
    from app import render_playlist_library_page
    return render_playlist_library_page()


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
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
         .filter(Track.is_deleted == False)

        try:
            from routes.helpers.track_publish_schema import filter_published_only

            query = filter_published_only(query)
        except Exception:
            pass

        # Apply time filter if specified
        if time_filter:
            if time_filter == 'recent':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=7))
            elif time_filter == 'hot':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=3))
            elif time_filter == 'fresh':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=1))

        results = query.order_by(db.desc(text(metric_label))).limit(50).all()
        if not results and time_filter:
            results = (
                db.session.query(
                    Track,
                    User.username,
                    func.coalesce(like_subq.c.like_count, 0).label('like_count'),
                    func.coalesce(boost_subq.c.boost_count, 0).label('boost_count'),
                    func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
                    func.coalesce(download_subq.c.download_count, 0).label('download_count'),
                    func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
                ).select_from(Track)
                .join(User, Track.user_id == User.id)
                .outerjoin(like_subq, like_subq.c.track_id == Track.id)
                .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)
                .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)
                .outerjoin(download_subq, download_subq.c.track_id == Track.id)
                .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)
                .filter(Track.is_deleted == False)
                .order_by(db.desc(text(metric_label)))
                .limit(50)
                .all()
            )

        from routes.user.listening_stats import track_listening_stats_map

        track_ids = [int(t.id) for t, *_ in results]
        listen_stats = track_listening_stats_map(
            track_ids,
            {int(t.id): int(t.listenings or 0) for t, *_ in results},
        )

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

            t_stat = listen_stats.get(int(track.id), {})
            listenings_count = int(t_stat.get("total_listenings", track.listenings or 0) or 0)
            unique_listeners = int(t_stat.get("unique_listeners", 0) or 0)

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
                'unique_listeners': unique_listeners,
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

    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items
        attach_track_intelligence_to_items(db.session, feed_data)
    except Exception:
        pass

    try:
        from economics.spotlight import list_public_spotlights, next_queued_spotlight
        spotlights = list_public_spotlights(limit=2)
        spotlight_up_next = next_queued_spotlight()
    except Exception:
        spotlights = []
        spotlight_up_next = None

    playlists_feed = []
    try:
        from blockchain_models import Playlist, PlaylistTrack, PlaylistFavourite, PlaylistLike
        public_playlists_query = db.session.query(
            Playlist,
            User.username.label('creator_name'),
            func.count(PlaylistTrack.id).label('track_count')
        ).select_from(Playlist)\
         .join(User, Playlist.user_id == User.id)\
         .outerjoin(PlaylistTrack, Playlist.id == PlaylistTrack.playlist_id)\
         .filter(Playlist.is_public == True)\
         .group_by(Playlist.id, User.username)\
         .order_by(Playlist.like_count.desc(), Playlist.hit_count.desc(), Playlist.created_at.desc())\
         .limit(8).all()

        fav_counts_map = dict(
            db.session.query(PlaylistFavourite.playlist_id, func.count(PlaylistFavourite.id))
            .group_by(PlaylistFavourite.playlist_id)
            .all()
        )
        like_counts_map = dict(
            db.session.query(PlaylistLike.playlist_id, func.count(PlaylistLike.id))
            .group_by(PlaylistLike.playlist_id)
            .all()
        )

        for pl, creator_name, t_count in public_playlists_query:
            fav_c = fav_counts_map.get(pl.id, 0)
            like_c = max(pl.like_count or 0, like_counts_map.get(pl.id, 0))
            playlists_feed.append({
                'id': pl.id,
                'name': pl.name,
                'description': pl.description or 'Curated playlist on MusicChain',
                'creator_id': pl.user_id,
                'creator_name': creator_name or 'Creator',
                'track_count': t_count or 0,
                'hit_count': pl.hit_count or 0,
                'like_count': like_c,
                'favourite_count': fav_c,
                'invite_key': pl.invite_key or '',
                'share_url': f"/playlists/{pl.id}"
            })
    except Exception:
        playlists_feed = []

    return render_template(
        'feed.html',
        title="Feed",
        feed_data=feed_data,
        playlists_feed=playlists_feed,
        spotlights=spotlights,
        spotlight_up_next=spotlight_up_next,
    )


@feed_bp.route('/feed/all')
def feed_all():
    """All-Track Feed View: 1x3 hero track on top + 3x3 grids (103 tracks/page)."""
    from routes.helpers.track_intelligence import (
        ALL_TRACKS_FEED_PER_PAGE,
        build_all_tracks_feed_page,
    )

    page = request.args.get('page', 1, type=int) or 1
    discovery = request.args.get('discovery', '')
    thermal = request.args.get('thermal', '')
    sort = request.args.get('sort', 'newest')
    genre = request.args.get('genre', '')
    q = request.args.get('q', '')

    feed_all_ctx = build_all_tracks_feed_page(
        db.session,
        page=page,
        per_page=ALL_TRACKS_FEED_PER_PAGE,
        discovery=discovery,
        thermal=thermal,
        sort=sort,
        genre=genre,
        q=q,
    )
    return render_template('feed_all.html', **feed_all_ctx)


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
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
         .filter(Track.is_deleted == False)

        try:
            from routes.helpers.track_publish_schema import filter_published_only

            query = filter_published_only(query)
        except Exception:
            pass

        if time_filter:
            if time_filter == 'recent':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=7))
            elif time_filter == 'hot':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=3))
            elif time_filter == 'fresh':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=1))

        results = query.order_by(db.desc(text(metric_label))).limit(limit).all()
        if not results and time_filter:
            results = (
                db.session.query(
                    Track,
                    User.username,
                    func.coalesce(like_subq.c.like_count, 0).label('like_count'),
                    func.coalesce(boost_subq.c.boost_count, 0).label('boost_count'),
                    func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
                    func.coalesce(download_subq.c.download_count, 0).label('download_count'),
                    func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
                ).select_from(Track)
                .join(User, Track.user_id == User.id)
                .outerjoin(like_subq, like_subq.c.track_id == Track.id)
                .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)
                .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)
                .outerjoin(download_subq, download_subq.c.track_id == Track.id)
                .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)
                .filter(Track.is_deleted == False)
                .order_by(db.desc(text(metric_label)))
                .limit(limit)
                .all()
            )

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

    feed_data = {
        "🔥 Hot This Week 🔥": get_trending_tracks('like_count', 'recent'),
        "⚡ Rising Fast ⚡": get_trending_tracks('boost_count', 'recent'),
        "🌟 New Discoveries 🌟": get_trending_tracks('follow_count', 'fresh'),
        "📈 Trending Up 📈": get_trending_tracks('download_count', 'recent'),
        "💭 Active Discussions 💭": get_trending_tracks('comment_count', 'hot'),
        "💎 Highest McCC Value 💎": get_trending_tracks('playtime', 'recent'),
    }
    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items
        attach_track_intelligence_to_items(db.session, feed_data)
    except Exception:
        pass
    return feed_data


@feed_bp.route('/feed-temps')
@login_required
def feed_temps():
    """Trending tracks (temperature feed)."""
    return render_template('feed_temps.html', feed_data=_trending_feed_data(limit=9))


@feed_bp.route('/highest_valuable')
@feed_bp.route('/highest_valuable_tracks')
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
            'like_count': track.like_count or 0,
            'boost_count': track.boost_count or 0,
            'comment_count': track.comment_count or 0,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0,
        })

    top_valuable_tracks = sorted(processed, key=lambda x: x['total_mccc'], reverse=True)[:103]
    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items
        attach_track_intelligence_to_items(db.session, top_valuable_tracks)
    except Exception:
        pass
    return render_template(
        'highest_valuable.html',
        title='Most Valuable',
        top_tracks=top_valuable_tracks,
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
    try:
        from routes.helpers.track_intelligence import attach_track_intelligence_to_items
        attach_track_intelligence_to_items(db.session, processed_tracks_data)
    except Exception:
        pass
    return render_template(
        'most_wanted.html',
        tracks=processed_tracks_data,
        TIER_ORDER=TIER_ORDER,
        TIER_REQUIREMENTS=TIER_REQUIREMENTS,
        TIER_ICONS=TIER_ICONS,
    )


@feed_bp.route('/top_chainers')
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

    user_ids = [u.id for u in users]
    users_by_id = {
        account.id: account
        for account in (User.query.filter(User.id.in_(user_ids)).all() if user_ids else [])
    }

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
        account = users_by_id.get(u.id)
        tier = resolve_tier(account or u)
        total_sent = (u.pinter or 0) + (u.tinter_sent or 0)
        if (
            total_sent <= 0
            and (u.total_listening_time or 0) <= 0
            and (u.mccc_balance or 0) <= 3.1333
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
            'badge': tier,
            'membership_tier': tier,
            'user_obj': account,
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
