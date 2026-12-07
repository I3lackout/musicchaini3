"""
Database query optimization helpers for stats and analytics
"""

from sqlalchemy import func, case
from blockchain_models import (
    db,
    User,
    Track,
    PInteraction,
    TInteraction,
    UserListening,
    BlockModel,
    TransactionModel,
)
from datetime import datetime, timedelta


def count_listening_commits(start, end, user_id=None):
    """
    Count listen blockchain commits in [start, end).

    Each successful playtime commit creates one ``listenings`` block (or
    ``listen_summary`` transaction). This matches replay/queue listens; counting
    ``UserListening`` rows under-counts because there is one row per user+track.
    """
    block_q = db.session.query(func.count(BlockModel.id)).filter(
        BlockModel.block_type == "listenings",
        BlockModel.timestamp >= start,
        BlockModel.timestamp < end,
    )
    if user_id is not None:
        block_q = block_q.filter(BlockModel.creator_id == user_id)
    block_count = block_q.scalar() or 0
    if block_count:
        return int(block_count)

    tx_q = db.session.query(func.count(TransactionModel.id)).filter(
        TransactionModel.tx_type == "listen_summary",
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end,
    )
    if user_id is not None:
        tx_q = tx_q.filter(TransactionModel.user_id == user_id)
    return int(tx_q.scalar() or 0)


def get_optimized_user_stats():
    """Get user statistics with optimized single query"""
    # Single query to get all badge counts and total users
    badge_stats = db.session.query(
        User.badge,
        func.count(User.id).label('count')
    ).group_by(User.badge).all()
    
    # Convert to dictionary
    badge_counts = {}
    for badge, count in badge_stats:
        key = str(badge or "").strip().casefold()
        badge_counts[key] = badge_counts.get(key, 0) + int(count or 0)
    total_users = sum(badge_counts.values())
    
    return {
        'total_users': total_users,
        'iron_users': badge_counts.get('iron', 0),
        'bronze_users': badge_counts.get('bronze', 0),
        'silver_users': badge_counts.get('silver', 0),
        'gold_users': badge_counts.get('gold', 0),
        'platinum_users': badge_counts.get('platinum', 0),
        'emerald_users': badge_counts.get('emerald', 0),
        'diamond_users': badge_counts.get('diamond', 0),
        'saphir_users': badge_counts.get('saphir', 0),
        'pearl_users': badge_counts.get('pearl', 0),
    }


def get_optimized_balance_stats():
    """Get balance statistics with optimized queries"""
    # Single query for all balance stats
    balance_stats = db.session.query(
        func.sum(User.mccc_balance).label('total_mccc'),
        func.sum(User.activated_mccc).label('total_activated_mccc'),
        func.sum(User.itc_balance).label('total_itc'),
        func.sum(User.pinteraction_balance).label('total_pinteraction'),
        func.sum(User.tinteraction_balance).label('total_tinteraction'),
        func.sum(User.fuel_balance).label('total_fuel'),
        func.sum(User.gas_balance).label('total_gas'),
        func.sum(User.free_fuel).label('total_free_fuel'),
        func.sum(User.generated_fuel).label('total_generated_fuel'),
        func.sum(User.aactions_fuel).label('total_aactions_fuel'),
        func.sum(User.free_gas).label('total_free_gas'),
        func.sum(User.generated_gas).label('total_generated_gas'),
        func.sum(User.pactions_gas).label('total_pactions_gas'),
    ).first()
    
    return {
        'total_mccc_balance': float(balance_stats.total_mccc or 0),
        'activated_mccc_sum': float(balance_stats.total_activated_mccc or 0),
        'total_itc_balance': float(balance_stats.total_itc or 0),
        'total_pinteraction_balance': float(balance_stats.total_pinteraction or 0),
        'total_tinteraction_balance': float(balance_stats.total_tinteraction or 0),
        'total_fuel_balance': float((balance_stats.total_fuel or 0) + (balance_stats.total_free_fuel or 0) + (balance_stats.total_generated_fuel or 0) + (balance_stats.total_aactions_fuel or 0)),
        'total_gas_balance': float((balance_stats.total_gas or 0) + (balance_stats.total_free_gas or 0) + (balance_stats.total_generated_gas or 0) + (balance_stats.total_pactions_gas or 0)),
        'total_activated_fuels': float((balance_stats.total_fuel or 0) + (balance_stats.total_generated_fuel or 0) + (balance_stats.total_aactions_fuel or 0)),
        'total_activated_gas': float((balance_stats.total_gas or 0) + (balance_stats.total_generated_gas or 0) + (balance_stats.total_pactions_gas or 0)),
    }


def get_optimized_interaction_stats():
    """Get interaction statistics with optimized queries"""
    total_pinteractions = db.session.query(func.count(PInteraction.id)).scalar() or 0
    total_tinteractions = db.session.query(func.count(TInteraction.id)).scalar() or 0

    return {
        'total_pinteractions_done': total_pinteractions,
        'total_tinteractions_done': total_tinteractions,
    }


def get_optimized_track_stats():
    """Get track statistics with optimized queries"""
    # Single query for all track stats
    track_stats = db.session.query(
        func.count(Track.id).label('total_tracks'),
        func.sum(Track.playtime).label('total_playtime'),
        func.sum(Track.like_count).label('total_likes'),
        func.sum(Track.boost_count).label('total_boosts'),
        func.sum(Track.downloads_count).label('total_downloads'),
        func.sum(Track.comment_count).label('total_comments'),
        func.sum(Track.track_followers_count).label('total_followers')
    ).filter(Track.is_deleted == False).first()
    
    # Separate query for listenings count (more efficient)
    total_listenings = db.session.query(func.count(UserListening.id)).scalar() or 0
    
    return {
        'total_tracks': track_stats.total_tracks or 0,
        'total_tracks_playtime': float(track_stats.total_playtime or 0),
        'total_tracks_likes': int(track_stats.total_likes or 0),
        'total_tracks_boosts': int(track_stats.total_boosts or 0),
        'total_tracks_downloads': int(track_stats.total_downloads or 0),
        'total_tracks_comments': int(track_stats.total_comments or 0),
        'total_tracks_followers': int(track_stats.total_followers or 0),
        'total_tracks_listenings': total_listenings,
    }


def get_active_users_count(minutes=15):
    """Get count of users currently active on the platform."""
    from routes.helpers.presence_helpers import get_online_users_count

    return get_online_users_count(minutes=minutes)


def calculate_mccc_generation_optimized():
    """Calculate McCC generation with optimized single query"""
    # Use the consolidated rates from constants
    from routes.constants.constants import RESOURCE_RATES
    
    # Single query to get all track data needed for calculation
    track_data = db.session.query(
        Track.playtime,
        Track.like_count,
        Track.boost_count,
        Track.track_followers_count,
        Track.downloads_count,
        Track.comment_count
    ).filter(Track.is_deleted == False).all()
    
    # Calculate totals in Python (more efficient than multiple DB queries)
    listener_mccc_total = 0
    creator_mccc_total = 0
    chain_mccc_total = 0
    followers_mccc_total = 0
    downloads_mccc_total = 0
    
    for track in track_data:
        playtime = track.playtime or 0
        likes = track.like_count or 0
        boosts = track.boost_count or 0
        follows = track.track_followers_count or 0
        downloads = track.downloads_count or 0
        comments = track.comment_count or 0
        
        # Use consolidated rates
        mccc_rates = RESOURCE_RATES['mccc']
        
        listener_mccc_total += round(
            playtime * mccc_rates['listener']['per_sec'] +
            likes * mccc_rates['listener']['like_count'] +
            boosts * mccc_rates['listener']['boost_count'] +
            follows * mccc_rates['listener']['track_followers_count'] +
            downloads * mccc_rates['listener']['downloads_count'] +
            comments * mccc_rates['listener']['comment_count'],
            10
        )
        
        creator_mccc_total += round(
            playtime * mccc_rates['creator']['per_sec'] +
            likes * mccc_rates['creator']['like_count'] +
            boosts * mccc_rates['creator']['boost_count'] +
            follows * mccc_rates['creator']['track_followers_count'] +
            downloads * mccc_rates['creator']['downloads_count'] +
            comments * mccc_rates['creator']['comment_count'],
            10
        )
        
        chain_mccc_total += round(
            playtime * mccc_rates['chain']['per_sec'] +
            likes * mccc_rates['chain']['like_count'] +
            boosts * mccc_rates['chain']['boost_count'] +
            follows * mccc_rates['chain']['track_followers_count'] +
            downloads * mccc_rates['chain']['downloads_count'] +
            comments * mccc_rates['chain']['comment_count'],
            10
        )
        
        followers_mccc_total += round(follows * 0.025, 10)
        downloads_mccc_total += round(downloads * 0.333, 10)
    
    return round(
        listener_mccc_total + creator_mccc_total + chain_mccc_total + followers_mccc_total + downloads_mccc_total,
        10
    )
