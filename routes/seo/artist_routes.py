"""
SEO-optimized artist routes module
Handles artist pages with Schema.org structured data and SEO optimization
"""

from flask import Blueprint, render_template, request, abort
from flask_login import login_required, current_user
from sqlalchemy import func
from math import ceil
from datetime import datetime

from blockchain_models import (
    db, User, Track, UserLike, UserBoost, TrackFollower, Downloadings, 
    Commentings, UserFavourite, UserListening, PInteraction, TInteraction
)

# Create blueprint
artist_bp = Blueprint('artist', __name__, url_prefix='/artist')


@artist_bp.route('/<username>', methods=['GET'])
def artist_profile(username):
    """
    SEO-optimized artist profile page with Schema.org structured data
    This route creates artist-specific pages that Google can index effectively
    """
    # Check if user exists
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="Artist not found")
    
    # Get artist statistics for SEO
    total_tracks = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).count()
    total_listenings = db.session.query(func.sum(Track.listenings)).filter_by(user_id=user.id).scalar() or 0
    total_playtime = db.session.query(func.sum(Track.playtime)).filter_by(user_id=user.id).scalar() or 0
    total_likes = db.session.query(func.sum(Track.like_count)).filter_by(user_id=user.id).scalar() or 0
    
    # Get recent tracks
    recent_tracks = Track.query.filter_by(user_id=user.id)\
        .filter(Track.is_deleted == False)\
        .order_by(Track.timestamp.desc())\
        .limit(10)\
        .all()
    
    # Calculate SEO score
    seo_score = calculate_seo_score(user, total_tracks, total_listenings, total_likes)
    
    # Generate dynamic SEO metadata
    page_title = generate_seo_title(user, total_tracks, total_listenings)
    meta_description = generate_seo_description(user, total_tracks, total_listenings, total_likes)
    
    # Schema.org structured data
    schema_data = generate_artist_schema(user, recent_tracks, total_tracks, total_listenings)
    
    # Get current user interactions if logged in
    liked_track_ids = set()
    boosted_track_ids = set()
    followed_track_ids = set()
    downloaded_track_ids = set()
    commented_track_ids = set()
    
    if current_user.is_authenticated:
        liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=current_user.id).all()}
        boosted_track_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=current_user.id).all()}
        followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=current_user.id).all()}
        downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=current_user.id).all()}
        commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=current_user.id).all()}
    
    return render_template(
        'artist_profile.html',
        user=user,
        profile_user=user,
        tracks=recent_tracks,
        total_tracks=total_tracks,
        total_listenings=total_listenings,
        total_playtime=total_playtime,
        total_likes=total_likes,
        seo_score=seo_score,
        page_title=page_title,
        meta_description=meta_description,
        schema_data=schema_data,
        liked_track_ids=liked_track_ids,
        boosted_track_ids=boosted_track_ids,
        followed_track_ids=followed_track_ids,
        downloaded_track_ids=downloaded_track_ids,
        commented_track_ids=commented_track_ids,
        current_user=current_user if current_user.is_authenticated else None
    )


def calculate_seo_score(user, total_tracks, total_listenings, total_likes):
    """
    Calculate SEO score based on artist activity and engagement
    Higher scores indicate more discoverable artists
    """
    followers = user.followers_count if hasattr(user, 'followers_count') else 0
    
    # SEO score formula (weighted combination of factors)
    score = (
        followers * 2 +
        total_listenings * 0.1 +
        total_tracks * 5 +
        total_likes * 0.5 +
        (user.mccc_balance or 0) * 0.0001
    )
    
    return round(score, 2)


def generate_seo_title(user, total_tracks, total_listenings):
    """
    Generate dynamic SEO-optimized title
    Format: "Artist Name - #X MusicChain Artist | Y Plays | Z Tracks"
    """
    artist_name = user.artistname or user.username
    rank = get_artist_rank(user)
    
    if rank:
        return f"{artist_name} - #{rank} MusicChain Artist | {format_number(total_listenings)} Plays | {total_tracks} Tracks"
    else:
        return f"{artist_name} - MusicChain Artist | {format_number(total_listenings)} Plays | {total_tracks} Tracks"


def generate_seo_description(user, total_tracks, total_listenings, total_likes):
    """
    Generate dynamic SEO-optimized meta description
    """
    artist_name = user.artistname or user.username
    genre = user.genre or "Various"
    
    description = f"{artist_name} is a {genre} artist on MusicChain with {total_tracks} tracks, "
    description += f"{format_number(total_listenings)} plays, and {format_number(total_likes)} likes. "
    
    if user.biography:
        description += f"{user.biography[:100]}... "
    
    description += "Listen to their music on the decentralized MusicChain platform."
    
    return description


def generate_artist_schema(user, tracks, total_tracks, total_listenings):
    """
    Generate Schema.org structured data for MusicGroup/MusicPerson
    This helps Google understand the artist entity
    """
    artist_name = user.artistname or user.username
    base_url = request.host_url.rstrip('/')
    
    schema = {
        "@context": "https://schema.org",
        "@type": "MusicGroup" if user.label else "Person",
        "name": artist_name,
        "url": f"{base_url}/artist/{user.username}",
        "description": user.biography or f"{artist_name} is an artist on MusicChain",
        "genre": user.genre or "Various",
        "sameAs": []
    }
    
    # Add social links if available
    if user.website:
        schema["sameAs"].append(user.website)
    if user.soundcloud:
        schema["sameAs"].append(user.soundcloud)
    if user.spotify:
        schema["sameAs"].append(user.spotify)
    if user.youtube:
        schema["sameAs"].append(user.youtube)
    
    # Add track information
    if tracks:
        schema["track"] = []
        for track in tracks[:5]:  # Limit to top 5 tracks
            track_info = {
                "@type": "MusicRecording",
                "name": track.title or track.trackname,
                "url": f"{base_url}/track/{track.id}",
                "interactionStatistic": {
                    "@type": "InteractionCounter",
                    "interactionType": "https://schema.org/ListenAction",
                    "userInteractionCount": track.listenings or 0
                }
            }
            schema["track"].append(track_info)
    
    # Add aggregate statistics
    schema["aggregateRating"] = {
        "@type": "AggregateRating",
        "ratingValue": calculate_artist_rating(user, total_listenings, total_tracks),
        "ratingCount": total_listenings,
        "bestRating": "5",
        "worstRating": "1"
    }
    
    return schema


def calculate_artist_rating(user, total_listenings, total_tracks):
    """
    Calculate artist rating based on engagement
    Returns a value between 1 and 5
    """
    if total_tracks == 0:
        return 1.0
    
    # Simple rating formula based on listens per track
    avg_listens = total_listenings / total_tracks
    
    # Normalize to 1-5 scale
    if avg_listens < 10:
        return 1.0
    elif avg_listens < 50:
        return 2.0
    elif avg_listens < 200:
        return 3.0
    elif avg_listens < 1000:
        return 4.0
    else:
        return 5.0


def get_artist_rank(user):
    """
    Get artist's ranking position (simplified version)
    In production, this would query a pre-calculated ranking table
    """
    # For now, return None - this would be implemented with a ranking system
    return None


def format_number(num):
    """
    Format large numbers for display (e.g., 1.2M, 345K)
    """
    if num >= 1000000:
        return f"{num / 1000000:.1f}M"
    elif num >= 1000:
        return f"{num / 1000:.0f}K"
    else:
        return str(int(num))
