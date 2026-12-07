"""
User route helper functions
Optimized database queries and common user operations
"""

from sqlalchemy import func, and_, or_
from datetime import datetime, timedelta
from blockchain_models import db, User, Track, UserLike, UserBoost, TrackFollower, Downloadings, Commentings, UserFavourite, UserListening


def get_user_interaction_sets(user_id):
    """Get all interaction sets for a user in optimized single queries"""
    # Single query for all interaction IDs
    interaction_data = db.session.query(
        func.coalesce(func.array_agg(UserLike.track_id).filter(UserLike.track_id.isnot(None)), []).label('liked_track_ids'),
        func.coalesce(func.array_agg(UserBoost.track_id).filter(UserBoost.track_id.isnot(None)), []).label('boosted_track_ids'),
        func.coalesce(func.array_agg(TrackFollower.track_id).filter(TrackFollower.track_id.isnot(None)), []).label('followed_track_ids'),
        func.coalesce(func.array_agg(Downloadings.track_id).filter(Downloadings.track_id.isnot(None)), []).label('downloaded_track_ids'),
        func.coalesce(func.array_agg(Commentings.track_id).filter(Commentings.track_id.isnot(None)), []).label('commented_track_ids'),
        func.coalesce(func.array_agg(UserFavourite.track_id).filter(UserFavourite.track_id.isnot(None)), []).label('favourited_track_ids'),
        func.coalesce(func.array_agg(UserListening.track_id).filter(UserListening.track_id.isnot(None)), []).label('listened_track_ids'),
        func.coalesce(func.array_agg(UserListening.track_id).filter(UserListening.playtime > 0), []).label('playtimed_track_ids')
    ).filter(
        or_(
            UserLike.user_id == user_id,
            UserBoost.user_id == user_id,
            TrackFollower.follower_id == user_id,
            Downloadings.user_id == user_id,
            Commentings.user_id == user_id,
            UserFavourite.user_id == user_id,
            UserListening.user_id == user_id
        )
    ).first()
    
    return {
        'liked_track_ids': set(interaction_data.liked_track_ids or []),
        'boosted_track_ids': set(interaction_data.boosted_track_ids or []),
        'followed_track_ids': set(interaction_data.followed_track_ids or []),
        'downloaded_track_ids': set(interaction_data.downloaded_track_ids or []),
        'commented_track_ids': set(interaction_data.commented_track_ids or []),
        'favourited_track_ids': set(interaction_data.favourited_track_ids or []),
        'listened_track_ids': set(interaction_data.listened_track_ids or []),
        'playtimed_track_ids': set(interaction_data.playtimed_track_ids or [])
    }


def get_user_interaction_counts(user_id):
    """Get current user interaction counts in optimized single query"""
    # Single query for all interaction counts
    interaction_counts = db.session.query(
        UserLike.track_id,
        UserLike.like_count,
        UserBoost.track_id,
        UserBoost.boost_count,
        Commentings.track_id,
        Commentings.comment_count,
        Downloadings.track_id,
        Downloadings.download_count,
        TrackFollower.track_id,
        TrackFollower.count,
        UserListening.track_id,
        UserListening.listenings,
        UserListening.playtime
    ).filter(
        or_(
            UserLike.user_id == user_id,
            UserBoost.user_id == user_id,
            Commentings.user_id == user_id,
            Downloadings.user_id == user_id,
            TrackFollower.user_id == user_id,
            UserListening.user_id == user_id
        )
    ).all()
    
    likes = {}
    boosts = {}
    comments = {}
    downloads = {}
    track_followers = {}
    listens = {}
    playtime = {}
    
    for row in interaction_counts:
        if row.track_id and row.like_count:
            likes[row.track_id] = row.like_count
        if row.track_id and row.boost_count:
            boosts[row.track_id] = row.boost_count
        if row.track_id and row.comment_count:
            comments[row.track_id] = row.comment_count
        if row.track_id and row.download_count:
            downloads[row.track_id] = row.download_count
        if row.track_id and row.count:
            track_followers[row.track_id] = row.count
        if row.track_id and row.listenings:
            listens[row.track_id] = row.listenings
        if row.track_id and row.playtime:
            playtime[row.track_id] = row.playtime or 0
    
    return {
        'current_user_likes': likes,
        'current_user_boosts': boosts,
        'current_user_comments': comments,
        'current_user_downloads': downloads,
        'current_user_track_followers': track_followers,
        'current_user_listens': listens,
        'current_user_playtime': playtime
    }


def get_user_tracks_with_interactions(user_id, page=1, per_page=5):
    """Get user tracks with interaction data in optimized query"""
    # Get interaction sets first
    interaction_sets = get_user_interaction_sets(user_id)
    interaction_counts = get_user_interaction_counts(user_id)
    
    # Main track query with pagination
    query = Track.query.filter_by(user_id=user_id).filter(Track.is_deleted == False)
    total_tracks = query.count()
    total_pages = (total_tracks + per_page - 1) // per_page
    
    tracks = query.order_by(Track.timestamp.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return {
        'tracks': tracks,
        'total_tracks': total_tracks,
        'total_pages': total_pages,
        'interaction_sets': interaction_sets,
        'interaction_counts': interaction_counts
    }


def get_track_interaction_details(track_id, interaction_type):
    """Get detailed interaction data for a specific track"""
    if interaction_type == 'listenings':
        return (
            db.session.query(User, UserListening)
            .join(UserListening, User.id == UserListening.user_id)
            .filter(UserListening.track_id == track_id)
            .order_by(UserListening.last_listened_at.desc())
            .all()
        )
    elif interaction_type == 'likes':
        return (
            db.session.query(User, UserLike)
            .join(UserLike, User.id == UserLike.user_id)
            .filter(UserLike.track_id == track_id)
            .order_by(UserLike.created_at.desc())
            .all()
        )
    elif interaction_type == 'boosts':
        return (
            db.session.query(User, UserBoost)
            .join(UserBoost, User.id == UserBoost.user_id)
            .filter(UserBoost.track_id == track_id)
            .order_by(UserBoost.created_at.desc())
            .all()
        )
    elif interaction_type == 'downloads':
        return (
            db.session.query(User, Downloadings)
            .join(Downloadings, User.id == Downloadings.user_id)
            .filter(Downloadings.track_id == track_id)
            .order_by(Downloadings.downloaded_at.desc())
            .all()
        )
    elif interaction_type == 'comments':
        return (
            db.session.query(User, Commentings)
            .join(Commentings, User.id == Commentings.user_id)
            .filter(Commentings.track_id == track_id)
            .order_by(Commentings.created_at.desc())
            .all()
        )
    elif interaction_type == 'followers':
        return (
            db.session.query(User, TrackFollower)
            .join(TrackFollower, User.id == TrackFollower.follower_id)
            .filter(TrackFollower.track_id == track_id)
            .order_by(TrackFollower.created_at.desc())
            .all()
        )
    
    return []


def get_user_listening_data(username, search_query=None, track_id=None):
    """Get user listening data with optimized queries"""
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        return None, None
    
    # Get user's tracks
    tracks_query = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False)
    
    if search_query:
        tracks_query = tracks_query.filter(Track.title.ilike(f"%{search_query}%"))
    
    if track_id:
        tracks_query = tracks_query.filter(Track.id == track_id)
    
    tracks = tracks_query.all()
    track_ids = [track.id for track in tracks]
    
    if not track_ids:
        return user, []
    
    # Optimized query for listening data
    track_listenings_subq = (
        db.session.query(
            UserListening.track_id,
            func.count(UserListening.id).label('track_listenings_count'),
            func.sum(UserListening.playtime).label('track_playtime_sum')
        )
        .group_by(UserListening.track_id)
        .subquery()
    )
    
    listenings_data = (
        db.session.query(
            Track,
            User,
            track_listenings_subq.c.track_listenings_count,
            track_listenings_subq.c.track_playtime_sum
        )
        .join(User, Track.user_id == User.id)
        .outerjoin(track_listenings_subq, Track.id == track_listenings_subq.c.track_id)
        .filter(Track.id.in_(track_ids))
        .all()
    )
    
    listenings_tracks = []
    for track_obj, user_obj, listenings_count, playtime_sum in listenings_data:
        listenings_tracks.append({
            'track': track_obj,
            'user': user_obj,
            'listenings_count': listenings_count or 0,
            'playtime_sum': playtime_sum or 0.0,
        })
    
    return user, listenings_tracks


def calculate_track_rewards(track_id):
    """Calculate rewards for a track using optimized constants"""
    from routes.constants.constants import RESOURCE_RATES
    
    track = Track.query.get(track_id)
    if not track:
        return None
    
    playtime = track.playtime or 0
    likes = track.like_count or 0
    boosts = track.boost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0
    
    # Use consolidated rates
    mccc_rates = RESOURCE_RATES['mccc']
    
    # Calculate rewards for each role
    rewards = {}
    for role in ['listener', 'creator', 'chain']:
        role_rates = mccc_rates[role]
        
        mccc = (
            playtime * role_rates['per_sec'] +
            likes * role_rates['like_count'] +
            boosts * role_rates['boost_count'] +
            follows * role_rates['track_followers_count'] +
            downloads * role_rates['downloads_count'] +
            comments * role_rates['comment_count']
        )
        
        rewards[role] = {
            'mccc': round(mccc, 10),
            'fuel': 0.0,  # Would calculate if needed
            'gas': 0.0     # Would calculate if needed
        }
    
    return rewards


def get_user_stats(user_id):
    """Get comprehensive user statistics"""
    # Single query for all user stats
    stats = db.session.query(
        func.count(Track.id).label('total_tracks'),
        func.sum(Track.playtime).label('total_playtime'),
        func.sum(Track.like_count).label('total_likes'),
        func.sum(Track.boost_count).label('total_boosts'),
        func.sum(Track.downloads_count).label('total_downloads'),
        func.sum(Track.comment_count).label('total_comments'),
        func.sum(Track.track_followers_count).label('total_followers')
    ).filter(Track.user_id == user_id).filter(Track.is_deleted == False).first()
    
    # Get listening stats
    listening_stats = db.session.query(
        func.count(UserListening.id).label('total_listens'),
        func.sum(UserListening.playtime).label('total_playtime_listened')
    ).filter(UserListening.user_id == user_id).first()
    
    return {
        'total_tracks': stats.total_tracks or 0,
        'total_playtime': float(stats.total_playtime or 0),
        'total_likes': stats.total_likes or 0,
        'total_boosts': stats.total_boosts or 0,
        'total_downloads': stats.total_downloads or 0,
        'total_comments': stats.total_comments or 0,
        'total_followers': stats.total_followers or 0,
        'total_listens': listening_stats.total_listens or 0,
        'total_playtime_listened': float(listening_stats.total_playtime_listened or 0)
    }


def search_user_tracks(user_id, search_query, filter_by='created_at'):
    """Search user tracks with filters"""
    query = Track.query.filter_by(user_id=user_id).filter(Track.is_deleted == False)
    
    if search_query:
        if filter_by == 'title':
            query = query.filter(Track.title.ilike(f"%{search_query}%"))
        elif filter_by == 'genre':
            query = query.filter(Track.genre.ilike(f"%{search_query}%"))
        elif filter_by == 'artistname':
            query = query.filter(Track.artistname.ilike(f"%{search_query}%"))
        elif filter_by == 'created_at':
            try:
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.created_at >= search_date)
            except ValueError:
                pass
    
    return query.order_by(Track.created_at.desc()).all()


def validate_user_interaction(from_user, to_user, interaction_type):
    """Validate if user can send interaction to another user"""
    # Don't allow self-interactions
    if from_user.id == to_user.id:
        return False, "Cannot interact with yourself"
    
    # Check if users are deleted
    if from_user.is_deleted or to_user.is_deleted:
        return False, "User not found"
    
    # Check interaction cooldowns
    from blockchain_models import PInteraction
    recent_interaction = PInteraction.query.filter_by(
        user_from_id=from_user.id,
        user_to_id=to_user.id,
        interaction_type=interaction_type
    ).filter(PInteraction.created_at >= datetime.utcnow() - timedelta(hours=1)).first()
    
    if recent_interaction:
        return False, f"Please wait before sending another {interaction_type}"
    
    return True, "Interaction allowed"
