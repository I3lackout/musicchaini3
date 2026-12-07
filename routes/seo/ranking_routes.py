"""
SEO ranking routes module
Handles ranking pages (Top Artists, Top Earners, Top Tracks) for SEO
"""

from flask import Blueprint, render_template
from sqlalchemy import func, desc
from datetime import datetime, timedelta

from blockchain_models import db, User, Track

# Create blueprint
ranking_bp = Blueprint('ranking', __name__, url_prefix='/ranking')


@ranking_bp.route('/top-artists')
def top_artists():
    """
    Top Artists ranking page - SEO optimized
    Google loves ranking/aggregation pages
    """
    # Calculate artist scores and get top 100
    artists = get_top_artists(limit=100)
    
    page_title = "Top 100 MusicChain Artists - Best Independent Musicians"
    meta_description = "Discover the top 100 artists on MusicChain. Ranked by plays, likes, and engagement. Find the best independent musicians on the decentralized music platform."
    
    return render_template(
        'ranking_top_artists.html',
        artists=artists,
        page_title=page_title,
        meta_description=meta_description,
        ranking_type='artists'
    )


@ranking_bp.route('/top-tracks')
def top_tracks():
    """
    Top Tracks ranking page - SEO optimized
    """
    tracks = get_top_tracks(limit=100)
    
    page_title = "Top 100 MusicChain Tracks - Most Popular Songs"
    meta_description = "Listen to the top 100 tracks on MusicChain. Ranked by plays, likes, and engagement. Discover the most popular songs on the decentralized music platform."
    
    return render_template(
        'ranking_top_tracks.html',
        tracks=tracks,
        page_title=page_title,
        meta_description=meta_description,
        ranking_type='tracks'
    )


@ranking_bp.route('/top-earners')
def top_earners():
    """
    Top Earners ranking page - SEO optimized
    """
    earners = get_top_earners(limit=100)
    
    page_title = "Top 100 MusicChain Earners - Highest MCCC Balance"
    meta_description = "See the top 100 earners on MusicChain. Ranked by MCCC (MusicChainCoin) balance. Discover the most successful artists on the decentralized music platform."
    
    return render_template(
        'ranking_top_earners.html',
        earners=earners,
        page_title=page_title,
        meta_description=meta_description,
        ranking_type='earners'
    )


@ranking_bp.route('/rising-artists')
def rising_artists():
    """
    Rising Artists ranking page - SEO optimized
    Features artists with recent growth
    """
    artists = get_rising_artists(limit=100)
    
    page_title = "Rising Artists on MusicChain - Fastest Growing Musicians"
    meta_description = "Discover rising artists on MusicChain. These musicians are growing fast with recent engagement. Find the next big independent artists on the decentralized music platform."
    
    return render_template(
        'ranking_rising_artists.html',
        artists=artists,
        page_title=page_title,
        meta_description=meta_description,
        ranking_type='rising'
    )


def get_top_artists(limit=100):
    """
    Get top artists based on SEO score
    SEO score = followers * 2 + listenings * 0.1 + tracks * 5 + likes * 0.5 + mccc * 0.0001
    """
    # Get artist statistics
    artist_stats = db.session.query(
        User.id,
        User.username,
        User.artistname,
        User.genre,
        User.mccc_balance,
        User.followers_count,
        func.count(Track.id).label('track_count'),
        func.sum(Track.listenings).label('total_listenings'),
        func.sum(Track.like_count).label('total_likes'),
        func.sum(Track.playtime).label('total_playtime')
    ).outerjoin(Track, User.id == Track.user_id)\
     .filter(User.is_deleted == False)\
     .filter(Track.is_deleted == True if Track.is_deleted is not None else True)\
     .group_by(User.id)\
     .all()
    
    # Calculate SEO scores and sort
    ranked_artists = []
    for stat in artist_stats:
        followers = stat.followers_count or 0
        listenings = stat.total_listenings or 0
        tracks = stat.track_count or 0
        likes = stat.total_likes or 0
        mccc = stat.mccc_balance or 0
        
        seo_score = (
            followers * 2 +
            listenings * 0.1 +
            tracks * 5 +
            likes * 0.5 +
            mccc * 0.0001
        )
        
        ranked_artists.append({
            'user_id': stat.id,
            'username': stat.username,
            'artistname': stat.artistname or stat.username,
            'genre': stat.genre or 'Various',
            'mccc_balance': mccc,
            'followers_count': followers,
            'track_count': tracks,
            'total_listenings': listenings,
            'total_likes': likes,
            'total_playtime': stat.total_playtime or 0,
            'seo_score': seo_score
        })
    
    # Sort by SEO score descending
    ranked_artists.sort(key=lambda x: x['seo_score'], reverse=True)
    
    # Add rank
    for i, artist in enumerate(ranked_artists[:limit], 1):
        artist['rank'] = i
    
    return ranked_artists[:limit]


def get_top_tracks(limit=100):
    """
    Get top tracks based on listenings and engagement
    """
    tracks = db.session.query(
        Track.id,
        Track.title,
        Track.trackname,
        Track.artistname,
        Track.genre,
        Track.listenings,
        Track.like_count,
        Track.boost_count,
        Track.track_followers_count,
        Track.playtime,
        Track.user_id,
        User.username,
        User.artistname.label('user_artistname')
    ).join(User, Track.user_id == User.id)\
     .filter(Track.is_deleted == False)\
     .filter(User.is_deleted == False)\
     .order_by(desc(Track.listenings))\
     .limit(limit)\
     .all()
    
    ranked_tracks = []
    for i, track in enumerate(tracks, 1):
        # Calculate track score
        track_score = (
            (track.listenings or 0) * 1 +
            (track.like_count or 0) * 5 +
            (track.boost_count or 0) * 3 +
            (track.track_followers_count or 0) * 2
        )
        
        ranked_tracks.append({
            'rank': i,
            'track_id': track.id,
            'title': track.title or track.trackname,
            'artistname': track.artistname or track.user_artistname or track.username,
            'genre': track.genre or 'Various',
            'listenings': track.listenings or 0,
            'like_count': track.like_count or 0,
            'boost_count': track.boost_count or 0,
            'track_followers_count': track.track_followers_count or 0,
            'playtime': track.playtime or 0,
            'user_id': track.user_id,
            'username': track.username,
            'track_score': track_score
        })
    
    return ranked_tracks


def get_top_earners(limit=100):
    """
    Get top earners based on MCCC balance
    """
    users = db.session.query(
        User.id,
        User.username,
        User.artistname,
        User.genre,
        User.mccc_balance,
        User.followers_count,
        func.count(Track.id).label('track_count')
    ).outerjoin(Track, User.id == Track.user_id)\
     .filter(User.is_deleted == False)\
     .filter(Track.is_deleted == True if Track.is_deleted is not None else True)\
     .group_by(User.id)\
     .order_by(desc(User.mccc_balance))\
     .limit(limit)\
     .all()
    
    ranked_earners = []
    for i, user in enumerate(users, 1):
        ranked_earners.append({
            'rank': i,
            'user_id': user.id,
            'username': user.username,
            'artistname': user.artistname or user.username,
            'genre': user.genre or 'Various',
            'mccc_balance': user.mccc_balance or 0,
            'followers_count': user.followers_count or 0,
            'track_count': user.track_count or 0
        })
    
    return ranked_earners


def get_rising_artists(limit=100):
    """
    Get rising artists based on recent growth (last 30 days)
    This is a simplified version - in production, you'd track growth metrics
    """
    # For now, use artists with good engagement but lower overall rank
    # This simulates "rising" artists
    artists = get_top_artists(limit=500)  # Get more artists
    
    # Filter for artists with rank > 50 but good recent engagement
    rising = [a for a in artists if 50 < a['rank'] < 200 and a['track_count'] >= 3]
    
    # Sort by track count (as a proxy for recent activity)
    rising.sort(key=lambda x: x['track_count'], reverse=True)
    
    # Re-rank
    for i, artist in enumerate(rising[:limit], 1):
        artist['rank'] = i
    
    return rising[:limit]
