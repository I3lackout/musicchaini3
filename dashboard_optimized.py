"""
Optimized Dashboard Implementation
Caches expensive calculations and reduces database queries
"""
import time
from datetime import datetime, timedelta
from flask import current_app
from extensions import db
from blockchain_models import User, Track, PInteraction, TInteraction, UserListening
from functools import wraps
import json

# Cache for dashboard stats (simple in-memory cache)
_dashboard_cache = {
    'data': None,
    'timestamp': None,
    'ttl': 300  # 5 minutes cache
}

def cache_dashboard_stats(ttl=300):
    """Decorator to cache dashboard stats"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            now = time.time()
            
            # Check if cache is valid
            if (_dashboard_cache['data'] and 
                _dashboard_cache['timestamp'] and 
                now - _dashboard_cache['timestamp'] < ttl):
                return _dashboard_cache['data']
            
            # Generate new data
            data = f(*args, **kwargs)
            
            # Update cache
            _dashboard_cache['data'] = data
            _dashboard_cache['timestamp'] = now
            
            return data
        return decorated_function
    return decorator

@cache_dashboard_stats(ttl=300)  # Cache for 5 minutes
def get_dashboard_stats():
    """Optimized dashboard stats calculation with minimal queries"""
    
    # Single query for all user counts with GROUP BY
    user_stats = db.session.query(
        User.badge,
        db.func.count(User.id).label('count')
    ).group_by(User.badge).all()
    
    # Convert to dict for easy access
    badge_counts = {stat.badge: stat.count for stat in user_stats}
    
    # Get basic user counts
    total_users = sum(badge_counts.values())
    
    # Active users (last 5 minutes) - single query
    threshold = datetime.utcnow() - timedelta(minutes=5)
    currently_logged_in_users = db.session.query(User.id).filter(
        User.last_seen >= threshold
    ).count()
    
    # Single query for all user balance aggregates
    user_balances = db.session.query(
        db.func.sum(User.mccc_balance).label('total_mccc'),
        db.func.sum(User.activated_mccc).label('activated_mccc'),
        db.func.sum(User.itc_balance).label('total_itc'),
        db.func.sum(User.pinteraction_balance).label('total_pinteraction'),
        db.func.sum(User.tinteraction_balance).label('total_tinteraction'),
        db.func.sum(User.fuel_balance + User.free_fuel + User.generated_fuel + User.aactions_fuel).label('total_fuel'),
        db.func.sum(User.gas_balance + User.free_gas + User.generated_gas + User.pactions_gas).label('total_gas')
    ).first()
    
    # Calculate derived values
    total_mccc_balance = float(user_balances.total_mccc or 0)
    activated_mccc_sum = float(user_balances.activated_mccc or 0)
    total_mccc_done = total_mccc_balance + activated_mccc_sum
    total_claimed_free_mccc = total_users * 1.03
    
    total_itc_balance = float(user_balances.total_itc or 0)
    total_pinteraction_balance = float(user_balances.total_pinteraction or 0)
    total_tinteraction_balance = float(user_balances.total_tinteraction or 0)
    total_available_interaction_balance = total_pinteraction_balance + total_tinteraction_balance
    
    total_fuel_balance = float(user_balances.total_fuel or 0)
    total_gas_balance = float(user_balances.total_gas or 0)
    
    # Single query for all track aggregates
    track_stats = db.session.query(
        db.func.count(Track.id).label('total_tracks'),
        db.func.sum(Track.playtime).label('total_playtime'),
        db.func.sum(Track.listenings).label('total_listenings'),
        db.func.sum(Track.like_count).label('total_likes'),
        db.func.sum(Track.boost_count).label('total_boosts'),
        db.func.sum(Track.track_followers_count).label('total_follows'),
        db.func.sum(Track.downloads_count).label('total_downloads'),
        db.func.sum(Track.comment_count).label('total_comments'),
        db.func.sum(
            Track.like_count * 0.00850 + Track.boost_count * 0.00350 + 
            Track.track_followers_count * 0.00350 + Track.downloads_count * 0.00350 + 
            Track.comment_count * 0.00600 + Track.playtime * 0.0000007
        ).label('track_fuels'),
        db.func.sum(
            Track.like_count * 0.00400 + Track.boost_count * 0.00160 + 
            Track.track_followers_count * 0.00160 + Track.downloads_count * 0.00160 + 
            Track.comment_count * 0.00160 + Track.playtime * 0.0000000131
        ).label('track_gasses'),
        db.func.sum(Track.track_followers_count * 0.025).label('follow_mccc'),
        db.func.sum(Track.downloads_count * 0.333).label('download_mccc')
    ).filter(Track.is_deleted == False).first()
    
    # Get interaction counts
    total_pinteractions_done = db.session.query(PInteraction.id).count() or 0
    total_tinteractions_done = db.session.query(TInteraction.id).count() or 0
    total_interactions_done = total_pinteractions_done + total_tinteractions_done
    
    # Get listening stats
    listening_stats = db.session.query(
        db.func.sum(UserListening.playtime).label('total_playtime')
    ).first()
    
    total_listening_playtime = float(listening_stats.total_playtime or 0)
    
    # Calculate MCCC generation constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301
    
    total_playtime = float(track_stats.total_playtime or 0)
    total_follows = int(track_stats.total_follows or 0)
    total_downloads = int(track_stats.total_downloads or 0)
    
    # Calculate MCCC generation (no Python loop!)
    listener_mccc_total = round(total_playtime * MCCC_PER_SEC_LISTENER, 10)
    creator_mccc_total = round(total_playtime * MCCC_PER_SEC_CREATOR, 10)
    chain_mccc_total = round(total_playtime * MCCC_PER_SEC_CHAIN, 10)
    followers_mccc_total = round(total_follows * 0.025, 10)
    downloads_mccc_total = round(total_downloads * 0.333, 10)
    
    total_mccc_generated = round(
        listener_mccc_total + creator_mccc_total + chain_mccc_total + 
        followers_mccc_total + downloads_mccc_total, 10
    )
    
    # Calculate fuel/gas from listening
    listened_fuel = round(total_listening_playtime * -0.0000007, 10)
    listening_gas = round(total_listening_playtime * -0.0000000131, 10)
    
    # Get PInteraction fuel/gas
    pinteraction_stats = db.session.query(
        db.func.sum(PInteraction.pinteraction_count * 0.00350).label('fuels'),
        db.func.sum(PInteraction.pinteraction_count * 0.00160).label('gasses')
    ).first()
    
    pinteraction_fuels = float(pinteraction_stats.fuels or 0)
    pinteraction_gasses = float(pinteraction_stats.gasses or 0)
    
    total_activated_fuels = float(track_stats.track_fuels or 0) + pinteraction_fuels + listened_fuel
    total_activated_gasses = float(track_stats.track_gasses or 0) + pinteraction_gasses + listening_gas
    
    # Return all stats in a single dict
    return {
        # User stats
        'total_users': total_users,
        'iron_users': badge_counts.get('Iron', 0),
        'bronze_users': badge_counts.get('Bronze', 0),
        'silver_users': badge_counts.get('Silver', 0),
        'gold_users': badge_counts.get('Gold', 0),
        'platinum_users': badge_counts.get('Platinum', 0),
        'emerald_users': badge_counts.get('Emerald', 0),
        'diamond_users': badge_counts.get('Diamond', 0),
        'saphir_users': badge_counts.get('Saphir', 0),
        'logged_in_users': currently_logged_in_users,
        
        # Balance stats
        'total_mccc_balance': total_mccc_balance,
        'total_mccc_done': total_mccc_done,
        'total_claimed_free_mccc': total_claimed_free_mccc,
        'activated_mccc_sum': activated_mccc_sum,
        'total_itc_balance': total_itc_balance,
        
        # Interaction stats
        'total_pinteraction_balance': total_pinteraction_balance,
        'total_tinteraction_balance': total_tinteraction_balance,
        'total_available_interaction_balance': total_available_interaction_balance,
        'total_pinteractions_done': total_pinteractions_done,
        'total_tinteractions_done': total_tinteractions_done,
        'total_interactions_done': total_interactions_done,
        'total_pias': total_pinteraction_balance + total_pinteractions_done,
        'total_tias': total_tinteraction_balance + total_tinteractions_done,
        'total_interactions_sum': (total_pinteraction_balance + total_tinteraction_balance + 
                                  total_pinteractions_done + total_tinteractions_done),
        
        # Fuel/Gas stats
        'total_fuel_balance': total_fuel_balance,
        'total_gas_balance': total_gas_balance,
        'total_activated_fuels': total_activated_fuels,
        'total_activated_gasses': total_activated_gasses,
        
        # Track stats
        'total_tracks': int(track_stats.total_tracks or 0),
        'total_tracks_playtime': float(track_stats.total_playtime or 0),
        'total_tracks_listenings': int(track_stats.total_listenings or 0),
        'total_tracks_likes': int(track_stats.total_likes or 0),
        'total_tracks_boosts': int(track_stats.total_boosts or 0),
        'total_tracks_track_follows': total_follows,
        'total_tracks_downloads': total_downloads,
        'total_tracks_comments': int(track_stats.total_comments or 0),
        
        # MCCC generation
        'listener_mccc_total': listener_mccc_total,
        'creator_mccc_total': creator_mccc_total,
        'chain_mccc_total': chain_mccc_total,
        'total_mccc_generated': total_mccc_generated,
        'total_tracks_follow_mccc': float(track_stats.follow_mccc or 0),
        'total_tracks_download_mccc': float(track_stats.download_mccc or 0),
        'total_tracks_mccc': round(
            listener_mccc_total + creator_mccc_total + chain_mccc_total +
            float(track_stats.follow_mccc or 0) + float(track_stats.download_mccc or 0), 10
        )
    }

def clear_dashboard_cache():
    """Clear the dashboard cache manually"""
    global _dashboard_cache
    _dashboard_cache = {
        'data': None,
        'timestamp': None,
        'ttl': 300
    }
