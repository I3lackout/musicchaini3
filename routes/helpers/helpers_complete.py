"""
MusicChain Complete Helper Functions
All utility functions moved from app.py for clean architecture
"""

import os
import sys
import json
import logging
import secrets
from decimal import Decimal
import hashlib
import uuid
from datetime import datetime, timedelta
from functools import wraps
from typing import Dict, Any, List, Optional, Tuple, Union
import math
import random

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '.'))

logger = logging.getLogger(__name__)

# Define BufferHandler locally to avoid circular import
class BufferHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.buffer = []
    
    def emit(self, record):
        self.buffer.append(self.format(record))

# =============================================================================
# DATABASE HELPERS
# =============================================================================

def get_user_by_id(user_id: int) -> Optional[Any]:
    """Get user by ID with error handling."""
    try:
        from models import User
        return User.query.get(user_id)
    except Exception as e:
        logger.error(f"Error getting user {user_id}: {e}")
        return None

def get_track_by_id(track_id: int) -> Optional[Any]:
    """Get track by ID with error handling."""
    try:
        from models import Track
        return Track.query.get(track_id)
    except Exception as e:
        logger.error(f"Error getting track {track_id}: {e}")
        return None

def get_user_club_scores(user_id: int) -> Dict[str, Any]:
    """Get user's CLUB scores from Redis."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return {}
        
        scores = redis_cache.redis.hgetall(f"user:{user_id}:scores") or {}
        return {
            '7d': float(scores.get(b'7d', 0)),
            '30d': float(scores.get(b'30d', 0)),
            'all': float(scores.get(b'all', 0)),
            'centrality': float(scores.get(b'centrality', 0)),
            'final': float(scores.get(b'final', 0)),
            'velocity': float(scores.get(b'velocity', 0)),
            'acceleration': float(scores.get(b'acceleration', 0)),
            'trust': float(scores.get(b'trust', 0.5)),
            'tier': scores.get(b'tier', 'Iron').decode('utf-8'),
            'last_update': scores.get(b'last_update', '').decode('utf-8')
        }
    except Exception as e:
        logger.error(f"Error getting CLUB scores for user {user_id}: {e}")
        return {}

def get_elite_circles(limit: int = 10) -> List[Dict[str, Any]]:
    """Get elite circles with their members."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return []
        
        elite_circles = []
        
        for key in redis_cache.redis.scan_iter(match="elite_circle:*"):
            try:
                circle_data = redis_cache.redis.hgetall(key) or {}
                community_id = circle_data.get(b'community_id', 0)
                
                if community_id:
                    members = redis_cache.redis.smembers(f"community:{community_id}:members") or []
                    
                    # Get member details
                    member_details = []
                    for member_id in members:
                        member_scores = redis_cache.redis.hgetall(f"user:{member_id}:scores") or {}
                        
                        member_details.append({
                            'user_id': int(member_id),
                            'username': member_scores.get(b'username', f'User {member_id}').decode('utf-8'),
                            'score': float(member_scores.get(b'final', 0)),
                            'centrality': float(member_scores.get(b'centrality', 0)),
                            'tier': member_scores.get(b'tier', 'Iron').decode('utf-8'),
                            'velocity': float(member_scores.get(b'velocity', 0))
                        })
                    
                    elite_circles.append({
                        'circle_id': int(key.split(':')[1]),
                        'community_id': int(community_id),
                        'type': circle_data.get(b'type', 'emerging_circle').decode('utf-8'),
                        'strength': float(circle_data.get(b'strength', 0)),
                        'member_count': len(members),
                        'centroid_score': float(circle_data.get(b'centroid_score', 0)),
                        'influence_mass': float(circle_data.get(b'influence_mass', 0)),
                        'members': member_details
                    })
                    
            except Exception as e:
                logger.error(f"Error processing elite circle {key}: {e}")
                continue
        
        # Sort by strength
        elite_circles.sort(key=lambda x: x['strength'], reverse=True)
        
        return elite_circles[:limit]
        
    except Exception as e:
        logger.error(f"Error getting elite circles: {e}")
        return []

def get_global_stats() -> Dict[str, Any]:
    """Get global statistics for dashboard."""
    try:
        from models import db, User, Track, TInteraction, UserListening, LogEntry
        from cache import get_redis_cache
        
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        global_stats = {
            'user_stats': {
                'total_users': User.query.count(),
                'active_users_today': 0,
                'new_users_today': 0,
                'verified_users': User.query.filter(User.is_verified == True).count(),
                'premium_users': User.query.filter(User.is_premium == True).count()
            },
            'track_stats': {
                'total_tracks': Track.query.count(),
                'published_tracks': Track.query.filter(Track.is_deleted == False).count(),
                'total_listens_today': 0,
                'total_playtime_today': 0,
                'new_tracks_today': 0
            },
            'interaction_stats': {
                'total_interactions_today': 0,
                'total_likes_today': 0,
                'total_boosts_today': 0,
                'total_downloads_today': 0,
                'total_comments_today': 0
            },
            'session_stats': {
                'active_sessions': 0,
                'total_sessions_today': 0,
                'average_session_duration': 0,
                'total_listening_time_today': 0
            },
            'resource_stats': {
                'total_mccc_in_circulation': 0,
                'total_fuel_in_circulation': 0,
                'total_gas_in_circulation': 0,
                'total_itc_in_circulation': 0,
                'mccc_generated_today': 0,
                'fuel_generated_today': 0,
                'gas_generated_today': 0,
                'itc_generated_today': 0
            }
        }
        
        # Get today's activity stats
        today_listenings = db.session.query(UserListening).filter(UserListening.listened_at >= today_start).all()
        today_interactions = db.session.query(TInteraction).filter(TInteraction.timestamp >= today_start).all()
        today_sessions = db.session.query(User).filter(User.created_at >= today_start).all()
        
        # Calculate today's stats
        global_stats['user_stats']['active_users_today'] = len(set(ul.user_id for ul in today_listenings))
        global_stats['user_stats']['new_users_today'] = len(today_sessions)
        
        global_stats['track_stats']['total_listens_today'] = sum(ul.listenings or 0 for ul in today_listenings)
        global_stats['track_stats']['total_playtime_today'] = sum(ul.playtime or 0 for ul in today_listenings)
        global_stats['track_stats']['new_tracks_today'] = db.session.query(Track).filter(Track.uploaded_at >= today_start).count()
        
        global_stats['interaction_stats']['total_interactions_today'] = len(today_interactions)
        global_stats['interaction_stats']['total_likes_today'] = len([i for i in today_interactions if i.interaction_type == 'like'])
        global_stats['interaction_stats']['total_boosts_today'] = len([i for i in today_interactions if i.interaction_type == 'boost'])
        global_stats['interaction_stats']['total_downloads_today'] = len([i for i in today_interactions if i.interaction_type == 'download'])
        global_stats['interaction_stats']['total_comments_today'] = len([i for i in today_interactions if i.interaction_type == 'comment'])
        
        # Calculate resource circulation
        users = db.session.query(User).all()
        global_stats['resource_stats']['total_mccc_in_circulation'] = sum(float(u.mccc_balance or 0) for u in users)
        global_stats['resource_stats']['total_fuel_in_circulation'] = sum(float(u.fuel_balance or 0) for u in users)
        global_stats['resource_stats']['total_gas_in_circulation'] = sum(float(u.gas_balance or 0) for u in users)
        global_stats['resource_stats']['total_itc_in_circulation'] = sum(float(u.itc_balance or 0) for u in users)
        
        # Get today's resource generation from blockchain logs
        today_logs = db.session.query(LogEntry).filter(LogEntry.timestamp >= today_start).all()
        for log in today_logs:
            try:
                if hasattr(log, 'data') and log.data:
                    data = json.loads(log.data) if isinstance(log.data, str) else log.data
                    if 'mccc_delta' in data and float(data['mccc_delta'] or 0) > 0:
                        global_stats['resource_stats']['mccc_generated_today'] += float(data['mccc_delta'] or 0)
                    if 'fuel_delta' in data and float(data['fuel_delta'] or 0) > 0:
                        global_stats['resource_stats']['fuel_generated_today'] += float(data['fuel_delta'] or 0)
                    if 'gas_delta' in data and float(data['gas_delta'] or 0) > 0:
                        global_stats['resource_stats']['gas_generated_today'] += float(data['gas_delta'] or 0)
                    if 'itc_delta' in data and float(data['itc_delta'] or 0) > 0:
                        global_stats['resource_stats']['itc_generated_today'] += float(data['itc_delta'] or 0)
            except:
                pass
        
        return global_stats
        
    except Exception as e:
        logger.error(f"Error fetching global stats: {str(e)}")
        return {
            'user_stats': {'total_users': 0, 'active_users_today': 0, 'new_users_today': 0, 'verified_users': 0, 'premium_users': 0},
            'track_stats': {'total_tracks': 0, 'published_tracks': 0, 'total_listens_today': 0, 'total_playtime_today': 0, 'new_tracks_today': 0},
            'interaction_stats': {'total_interactions_today': 0, 'total_likes_today': 0, 'total_boosts_today': 0, 'total_downloads_today': 0, 'total_comments_today': 0},
            'playlist_stats': {'total_playlists': 0, 'public_playlists': 0, 'total_playlist_likes_today': 0, 'total_playlist_follows_today': 0},
            'session_stats': {'active_sessions': 0, 'total_sessions_today': 0, 'average_session_duration': 0, 'total_listening_time_today': 0},
            'resource_stats': {'total_mccc_in_circulation': 0, 'total_fuel_in_circulation': 0, 'total_gas_in_circulation': 0, 'total_itc_in_circulation': 0, 'mccc_generated_today': 0, 'fuel_generated_today': 0, 'gas_generated_today': 0, 'itc_generated_today': 0}
        }

# =============================================================================
# STATISTICAL HELPERS
# =============================================================================

def calculate_variance(values: List[float]) -> float:
    """Calculate variance of a list of values."""
    if len(values) < 2:
        return 0.0
    
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return variance

def calculate_std(values: List[float]) -> float:
    """Calculate standard deviation of a list of values."""
    if len(values) < 2:
        return 0.0
    
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return math.sqrt(variance)

def calculate_percentiles(values: List[float]) -> Dict[str, float]:
    """Calculate percentiles for a list of values."""
    if not values:
        return {}
    
    sorted_values = sorted(values)
    n = len(sorted_values)
    
    return {
        '25th': sorted_values[n // 4] if n > 0 else 0,
        '50th': sorted_values[n // 2] if n > 0 else 0,
        '75th': sorted_values[3 * n // 4] if n > 0 else 0,
        '90th': sorted_values[9 * n // 10] if n > 0 else 0
    }

def calculate_entropy(values: List[float]) -> float:
    """Calculate Shannon entropy of a list of values."""
    if len(values) < 2:
        return 0.0
    
    # Normalize values to sum to 1
    total = sum(values)
    if total == 0:
        return 0.0
    
    probabilities = [v / total for v in values if v > 0]
    if not probabilities:
        return 0.0
    
    # Shannon entropy
    entropy = -sum(p * math.log2(p) for p in probabilities)
    return entropy

# =============================================================================
# TIME HELPERS
# =============================================================================

def get_today_start() -> datetime:
    """Get start of today in UTC."""
    now = datetime.utcnow()
    return datetime(now.year, now.month, now.day, tzinfo=now.tzinfo)

def get_days_ago(days: int) -> datetime:
    """Get datetime N days ago."""
    return datetime.utcnow() - timedelta(days=days)

def format_duration(seconds: float) -> str:
    """Format duration in human-readable format."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}h"
    else:
        days = seconds / 86400
        return f"{days:.1f}d"

def get_time_ago(timestamp: datetime) -> str:
    """Get human-readable time ago string."""
    now = datetime.utcnow()
    diff = now - timestamp
    
    if diff.days > 0:
        return f"{diff.days}d ago"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours}h ago"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes}m ago"
    else:
        return f"{diff.seconds}s ago"

# =============================================================================
# VALIDATION HELPERS
# =============================================================================

def validate_json_data(data: Any, required_fields: List[str]) -> Tuple[bool, str]:
    """Validate JSON data has required fields."""
    if not isinstance(data, dict):
        return False, "Invalid JSON data format"
    
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return False, f"Missing required fields: {', '.join(missing_fields)}"
    
    return True, ""

def sanitize_string(value: str, max_length: int = 255) -> str:
    """Sanitize string input."""
    if not isinstance(value, str):
        return ""
    
    # Remove potentially harmful characters
    sanitized = ''.join(char for char in value if char.isprintable() and char not in '<>\"')
    
    # Limit length
    return sanitized[:max_length].strip()

def validate_email(email: str) -> bool:
    """Validate email format."""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_username(username: str) -> Tuple[bool, str]:
    """Validate username format."""
    if not username:
        return False, "Username cannot be empty"
    
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if len(username) > 20:
        return False, "Username must be less than 20 characters"
    
    if not username.replace('_', '').replace('-', '').isalnum():
        return False, "Username can only contain letters, numbers, underscores, and hyphens"
    
    return True, ""

# =============================================================================
# RESPONSE HELPERS
# =============================================================================

def create_success_response(data: Any, message: str = "Success") -> Dict[str, Any]:
    """Create standardized success response."""
    return {
        'status': 'success',
        'message': message,
        'data': data,
        'timestamp': datetime.utcnow().isoformat()
    }

def create_error_response(message: str, error_code: str = "GENERIC_ERROR") -> Dict[str, Any]:
    """Create standardized error response."""
    return {
        'status': 'error',
        'error_code': error_code,
        'message': message,
        'timestamp': datetime.utcnow().isoformat()
    }

def create_paginated_response(items: List[Any], page: int, per_page: int, total: int) -> Dict[str, Any]:
    """Create paginated response."""
    total_pages = (total + per_page - 1) // per_page
    
    return {
        'status': 'success',
        'data': items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1
        },
        'timestamp': datetime.utcnow().isoformat()
    }

def create_redirect_response(url: str, message: str = "Redirecting") -> Dict[str, Any]:
    """Create redirect response."""
    return {
        'status': 'redirect',
        'message': message,
        'redirect_url': url,
        'timestamp': datetime.utcnow().isoformat()
    }

# =============================================================================
# CACHE HELPERS
# =============================================================================

def cache_key(*parts: str) -> str:
    """Generate cache key from parts."""
    return ':'.join(str(part) for part in parts)

def cache_ttl(category: str) -> int:
    """Get cache TTL for category."""
    ttl_map = {
        'user_scores': 300,      # 5 minutes
        'leaderboard': 60,       # 1 minute
        'elite_circles': 600,    # 10 minutes
        'society_stats': 120,     # 2 minutes
        'graph_data': 30,        # 30 seconds
        'user_profile': 900,      # 15 minutes
        'track_data': 1800,      # 30 minutes
        'global_stats': 300       # 5 minutes
    }
    return ttl_map.get(category, 300)

def invalidate_cache_pattern(pattern: str) -> bool:
    """Invalidate cache keys matching pattern."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return False
        
        keys = redis_cache.redis.keys(pattern)
        if keys:
            redis_cache.redis.delete(*keys)
        
        return True
    except Exception as e:
        logger.error(f"Error invalidating cache pattern {pattern}: {e}")
        return False

# =============================================================================
# TIER HELPERS
# =============================================================================

def get_tier_color(tier: str) -> str:
    """Get color for tier."""
    tier_colors = {
        'Iron': '#808080',
        'Bronze': '#CD7F32',
        'Silver': '#C0C0C0',
        'Gold': '#FFD700',
        'Platinum': '#00CED1',
        'Emerald': '#50C878',
        'Diamond': '#B9F2FF',
        'Saphir': '#4169E1',
        'Pearl': '#F8F8FF'
    }
    return tier_colors.get(tier, '#808080')

def get_tier_threshold(tier: str) -> float:
    """Get score threshold for tier."""
    tier_thresholds = {
        'Iron': 0,
        'Bronze': 50,
        'Silver': 150,
        'Gold': 500,
        'Platinum': 1200,
        'Emerald': 2500,
        'Diamond': 5000,
        'Saphir': 10000,
        'Pearl': 25000
    }
    return tier_thresholds.get(tier, 0)

def get_tier_from_score(score: float) -> str:
    """Get tier from score."""
    if score >= 25000:
        return 'Pearl'
    elif score >= 10000:
        return 'Saphir'
    elif score >= 5000:
        return 'Diamond'
    elif score >= 2500:
        return 'Emerald'
    elif score >= 1200:
        return 'Platinum'
    elif score >= 500:
        return 'Gold'
    elif score >= 150:
        return 'Silver'
    elif score >= 50:
        return 'Bronze'
    else:
        return 'Iron'

def get_tier_emoji(tier: str) -> str:
    """Get emoji for tier."""
    tier_emojis = {
        'Iron': '🔩',
        'Bronze': '🥉',
        'Silver': '🥈',
        'Gold': '🥇',
        'Platinum': '💎',
        'Emerald': '💚',
        'Diamond': '💠',
        'Saphir': '🔷',
        'Pearl': '⚪'
    }
    return tier_emojis.get(tier, '🔩')

# =============================================================================
# SIMULATION HELPERS
# =============================================================================

def monte_carlo_simulation(base_value: float, volatility: float, simulations: int = 1000) -> Dict[str, float]:
    """Run Monte Carlo simulation."""
    results = []
    
    for _ in range(simulations):
        # Generate random value with normal distribution
        random_value = base_value + random.gauss(0, volatility)
        results.append(random_value)
    
    # Calculate statistics
    results.sort()
    
    return {
        'mean': sum(results) / len(results),
        'median': results[len(results) // 2],
        'std': calculate_std(results),
        'min': min(results),
        'max': max(results),
        'percentiles': calculate_percentiles(results)
    }

def predict_user_growth(user_scores: Dict[str, float], days: int = 7) -> Dict[str, Any]:
    """Predict user growth based on current scores."""
    velocity = user_scores.get('velocity', 0)
    acceleration = user_scores.get('acceleration', 0)
    current_score = user_scores.get('final', 0)
    
    # Simple physics-based prediction
    predicted_score = current_score + (velocity * days) + (0.5 * acceleration * days * days)
    
    # Add some randomness for realism
    noise = random.gauss(0, abs(velocity * 0.1))
    predicted_score += noise
    
    return {
        'current_score': current_score,
        'predicted_score': max(0, predicted_score),
        'growth_rate': ((predicted_score - current_score) / current_score * 100) if current_score > 0 else 0,
        'confidence': min(1.0, 1.0 - (days / 30)),  # Lower confidence for longer predictions
        'days_predicted': days
    }

# =============================================================================
# BLOCKCHAIN HELPERS
# =============================================================================

def format_blockchain_hash(hash_str: str) -> str:
    """Format blockchain hash for display."""
    if not isinstance(hash_str, str):
        return "N/A"
    
    # Show first 8 and last 4 characters
    if len(hash_str) >= 12:
        return f"{hash_str[:8]}...{hash_str[-4:]}"
    
    return hash_str

def format_transaction_amount(amount: float, symbol: str = "MCCC") -> str:
    """Format transaction amount for display."""
    if amount >= 1000000:
        return f"{amount/1000000:.1f}M {symbol}"
    elif amount >= 1000:
        return f"{amount/1000:.1f}K {symbol}"
    else:
        return f"{amount:.2f} {symbol}"

def calculate_transaction_fee(amount: float, fee_rate: float = 0.001) -> float:
    """Calculate transaction fee."""
    return amount * fee_rate

def validate_blockchain_address(address: str) -> bool:
    """Validate blockchain address format."""
    if not isinstance(address, str):
        return False
    
    # Basic validation - adjust for your blockchain format
    return len(address) >= 32 and len(address) <= 64 and address.startswith('0x')

# =============================================================================
# LOGGING HELPERS
# =============================================================================

def log_user_action(user_id: int, action: str, details: Dict[str, Any] = None):
    """Log user action for analytics."""
    try:
        log_entry = {
            'user_id': user_id,
            'action': action,
            'timestamp': datetime.utcnow().isoformat(),
            'details': details or {}
        }
        logger.info(f"User action: {json.dumps(log_entry)}")
    except Exception as e:
        logger.error(f"Error logging user action: {e}")

def log_system_event(event: str, details: Dict[str, Any] = None):
    """Log system event for monitoring."""
    try:
        log_entry = {
            'event': event,
            'timestamp': datetime.utcnow().isoformat(),
            'details': details or {}
        }
        logger.info(f"System event: {json.dumps(log_entry)}")
    except Exception as e:
        logger.error(f"Error logging system event: {e}")

def log_performance(func_name: str, duration: float, details: Dict[str, Any] = None):
    """Log performance metrics."""
    try:
        import psutil
        process = psutil.Process()
        memory_info = process.memory_info()
        
        log_entry = {
            'function': func_name,
            'duration': duration,
            'details': details or {},
            'memory': {
                'rss': memory_info.rss / 1024 / 1024,  # MB
                'vms': memory_info.vms / 1024 / 1024,  # MB
                'percent': process.memory_percent(),
            },
            'timestamp': datetime.utcnow().isoformat()
        }
        logger.info(f"Performance: {json.dumps(log_entry)}")
    except ImportError:
        logger.warning("psutil not available for performance monitoring")
    except Exception as e:
        logger.error(f"Error logging performance: {e}")

# =============================================================================
# SECURITY HELPERS
# =============================================================================

def generate_csrf_token() -> str:
    """Generate CSRF token."""
    return secrets.token_hex(16)

def verify_csrf_token(token: str) -> bool:
    """Verify CSRF token (simplified)."""
    # In production, use proper CSRF verification
    return len(token) == 32  # Basic length check

def generate_api_key() -> str:
    """Generate API key."""
    return secrets.token_urlsafe(32)

def hash_password(password: str) -> str:
    """Hash password securely."""
    from werkzeug.security import generate_password_hash
    return generate_password_hash(password)

def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash."""
    from werkzeug.security import check_password_hash
    return check_password_hash(password, hashed)

def generate_session_token() -> str:
    """Generate secure session token."""
    return secrets.token_hex(32)

# =============================================================================
# CONFIGURATION HELPERS
# =============================================================================

def get_config_value(key: str, default: Any = None) -> Any:
    """Get configuration value from environment."""
    return os.getenv(key.upper(), default)

def is_production() -> bool:
    """Check if running in production."""
    return get_config_value('FLASK_ENV', 'development').lower() == 'production'

def is_debug_mode() -> bool:
    """Check if debug mode is enabled."""
    return get_config_value('FLASK_DEBUG', 'False').lower() == 'true'

def get_database_url() -> str:
    """Get database URL from configuration."""
    return get_config_value('DATABASE_URL', 'sqlite:///musicchain.db')

def get_redis_url() -> str:
    """Get Redis URL from configuration."""
    return get_config_value('REDIS_URL', 'redis://localhost:6379/0')

# =============================================================================
# FILE HELPERS
# =============================================================================

def ensure_upload_directory():
    """Ensure upload directory exists."""
    upload_dir = get_config_value('UPLOAD_FOLDER', 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    return upload_dir

def allowed_file(filename: str, allowed_extensions: List[str]) -> bool:
    """Check if file extension is allowed."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def secure_filename_custom(filename: str) -> str:
    """Custom secure filename handling."""
    from werkzeug.utils import secure_filename
    return secure_filename(filename)

def get_file_size(size_bytes: int) -> str:
    """Get human-readable file size."""
    if size_bytes == 0:
        return "0B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f}{size_names[i]}"

def delete_file_safely(file_path: str) -> bool:
    """Safely delete file."""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False
    except Exception as e:
        logger.error(f"Error deleting file {file_path}: {e}")
        return False

# =============================================================================
# API HELPERS
# =============================================================================

def get_pagination_params() -> Tuple[int, int]:
    """Get pagination parameters from request."""
    try:
        from flask import request
        page = max(1, int(request.args.get('page', 1)))
        per_page = min(100, max(1, int(request.args.get('per_page', 20))))
        return page, per_page
    except (ValueError, TypeError):
        return 1, 20

def get_sort_params(default_sort: str = 'created_at', default_order: str = 'desc') -> Tuple[str, str]:
    """Get sort parameters from request."""
    try:
        from flask import request
        sort_field = request.args.get('sort', default_sort)
        sort_order = request.args.get('order', default_order)
        
        # Validate sort field
        allowed_fields = ['created_at', 'score', 'centrality', 'velocity', 'tier', 'username']
        if sort_field not in allowed_fields:
            sort_field = default_sort
        
        # Validate sort order
        if sort_order not in ['asc', 'desc']:
            sort_order = default_order
        
        return sort_field, sort_order
    except (ValueError, TypeError):
        return default_sort, default_order

def get_filter_params() -> Dict[str, Any]:
    """Get filter parameters from request."""
    try:
        from flask import request
        filters = {}
        
        # Date filters
        if request.args.get('start_date'):
            filters['start_date'] = datetime.fromisoformat(request.args.get('start_date'))
        
        if request.args.get('end_date'):
            filters['end_date'] = datetime.fromisoformat(request.args.get('end_date'))
        
        # Text filters
        if request.args.get('search'):
            filters['search'] = request.args.get('search').strip()
        
        # Tier filters
        if request.args.get('tier'):
            filters['tier'] = request.args.get('tier')
        
        return filters
    except Exception as e:
        logger.error(f"Error parsing filter params: {e}")
        return {}

# =============================================================================
# PERFORMANCE HELPERS
# =============================================================================

def time_function(func):
    """Decorator to time function execution."""
    def wrapper(*args, **kwargs):
        start_time = datetime.utcnow()
        try:
            result = func(*args, **kwargs)
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            log_performance(func.__name__, duration)
            return result
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            log_performance(func.__name__, duration, {'error': str(e)})
            raise
    return wrapper

def memory_usage() -> Dict[str, Any]:
    """Get current memory usage."""
    try:
        import psutil
        process = psutil.Process()
        memory_info = process.memory_info()
        
        return {
            'rss': memory_info.rss / 1024 / 1024,  # MB
            'vms': memory_info.vms / 1024 / 1024,  # MB
            'percent': process.memory_percent(),
            'timestamp': datetime.utcnow().isoformat()
        }
    except ImportError:
        return {'error': 'psutil not available'}
    except Exception as e:
        return {'error': str(e)}

# =============================================================================
# RATE LIMITING HELPERS
# =============================================================================

def check_rate_limit(user_id: int, action: str, limit: int = 100, window: int = 3600) -> bool:
    """Check if user exceeds rate limit."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return False
        
        key = f"rate_limit:{user_id}:{action}"
        current_count = redis_cache.redis.get(key) or 0
        
        if int(current_count) >= limit:
            return True
        
        # Increment counter
        redis_cache.redis.incr(key)
        redis_cache.redis.expire(key, window)
        
        return False
    except Exception as e:
        logger.error(f"Error checking rate limit: {e}")
        return False

def get_rate_limit_status(user_id: int, action: str) -> Dict[str, Any]:
    """Get rate limit status for user."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return {'available': True}
        
        key = f"rate_limit:{user_id}:{action}"
        current_count = redis_cache.redis.get(key) or 0
        ttl = redis_cache.redis.ttl(key)
        
        return {
            'current_count': int(current_count),
            'remaining': max(0, 100 - int(current_count)),
            'reset_time': ttl,
            'available': int(current_count) < 100
        }
    except Exception as e:
        logger.error(f"Error getting rate limit status: {e}")
        return {'available': True}

# =============================================================================
# HEALTH CHECK HELPERS
# =============================================================================

def check_database_health() -> Dict[str, Any]:
    """Check database connection health."""
    try:
        from models import db
        db.session.execute('SELECT 1')
        return {
            'status': 'healthy',
            'connection': 'ok',
            'timestamp': datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            'status': 'unhealthy',
            'connection': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }

def check_redis_health() -> Dict[str, Any]:
    """Check Redis connection health."""
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if not redis_cache:
            return {
                'status': 'unavailable',
                'connection': 'error',
                'error': 'Redis not configured',
                'timestamp': datetime.utcnow().isoformat()
            }
        
        redis_cache.redis.ping()
        return {
            'status': 'healthy',
            'connection': 'ok',
            'timestamp': datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            'status': 'unhealthy',
            'connection': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }

def check_system_health() -> Dict[str, Any]:
    """Check overall system health."""
    db_health = check_database_health()
    redis_health = check_redis_health()
    
    overall_status = 'healthy'
    if db_health['status'] != 'healthy' or redis_health['status'] != 'healthy':
        overall_status = 'degraded'
    
    return {
        'status': overall_status,
        'database': db_health,
        'redis': redis_health,
        'timestamp': datetime.utcnow().isoformat()
    }

def check_service_dependencies() -> Dict[str, Any]:
    """Check all service dependencies."""
    dependencies = {}
    
    # Check Redis
    try:
        from cache import get_redis_cache
        redis_cache = get_redis_cache()
        if redis_cache:
            dependencies['redis'] = {'status': 'available', 'version': 'unknown'}
        else:
            dependencies['redis'] = {'status': 'unavailable', 'error': 'Not configured'}
    except Exception as e:
        dependencies['redis'] = {'status': 'error', 'error': str(e)}
    
    # Check database
    try:
        from models import db
        db.session.execute('SELECT 1')
        dependencies['database'] = {'status': 'available', 'version': 'unknown'}
    except Exception as e:
        dependencies['database'] = {'status': 'error', 'error': str(e)}
    
    # Check file system
    try:
        upload_dir = ensure_upload_directory()
        if os.access(upload_dir, os.W_OK):
            dependencies['filesystem'] = {'status': 'available', 'upload_dir': upload_dir}
        else:
            dependencies['filesystem'] = {'status': 'error', 'error': 'Upload directory not writable'}
    except Exception as e:
        dependencies['filesystem'] = {'status': 'error', 'error': str(e)}
    
    return {
        'dependencies': dependencies,
        'overall_status': 'healthy' if all(dep['status'] == 'available' for dep in dependencies.values()) else 'degraded',
        'timestamp': datetime.utcnow().isoformat()
    }

# =============================================================================
# BLUEPRINT LOADING HELPERS
# =============================================================================

def load_blueprint_safely(module_path: str, attr_name: str) -> Optional[Any]:
    """Load blueprint safely with error handling."""
    try:
        module = __import__(module_path, fromlist=[attr_name])
        return getattr(module, attr_name, None)
    except ImportError as e:
        logger.error(f"Failed to import {module_path}.{attr_name}: {e}")
        return None
    except AttributeError as e:
        logger.error(f"Attribute {attr_name} not found in {module_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error loading {module_path}.{attr_name}: {e}")
        return None

def register_all_blueprints(app, blueprint_modules: List[Tuple[str, str]]) -> Dict[str, Any]:
    """Register all blueprints from module list."""
    registration_results = {
        'successful': [],
        'failed': [],
        'total': len(blueprint_modules)
    }
    
    for module_path, attr_name in blueprint_modules:
        blueprint = load_blueprint_safely(module_path, attr_name)
        if blueprint:
            try:
                app.register_blueprint(blueprint)
                registration_results['successful'].append({
                    'module': module_path,
                    'attr': attr_name,
                    'name': blueprint.name if hasattr(blueprint, 'name') else attr_name
                })
                logger.info(f"✅ Registered blueprint: {module_path}.{attr_name}")
            except Exception as e:
                registration_results['failed'].append({
                    'module': module_path,
                    'attr': attr_name,
                    'error': str(e)
                })
                logger.error(f"❌ Failed to register blueprint {module_path}.{attr_name}: {e}")
        else:
            registration_results['failed'].append({
                'module': module_path,
                'attr': attr_name,
                'error': 'Blueprint not found'
            })
    
    return registration_results

# =============================================================================
# METRIC COLLECTION HELPER FUNCTIONS
# =============================================================================

def get_active_listeners_count():
    """Get current count of active listeners."""
    try:
        from models import liveSession
        return db.session.query(liveSession).filter(liveSession.is_active == True).count()
    except:
        return 0

def get_active_sessions_count():
    """Get current count of active sessions."""
    try:
        from models import UserSession
        return db.session.query(UserSession).filter(UserSession.is_active == True).count()
    except:
        return 0

def get_active_tracks_count():
    """Get current count of active tracks."""
    try:
        from models import UserListening
        # Count tracks with recent activity (last 5 minutes)
        five_minutes_ago = datetime.utcnow() - timedelta(minutes=5)
        return db.session.query(UserListening).filter(
            UserListening.timestamp >= five_minutes_ago
        ).distinct(UserListening.track_id).count()
    except:
        return 0

def get_global_mccc_flow_rate():
    """Get global McCC flow rate."""
    try:
        from models import MusicChainLog
        # Simple calculation based on recent transactions
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        total_mccc = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_hour_ago
        ).with_entities(func.sum(MusicChainLog.mccc_amount)).scalar() or 0
        return total_mccc / 60  # Per minute rate
    except:
        return 0

def get_user_mccc_flow_rate(user_id):
    """Get user's McCC flow rate."""
    try:
        from models import MusicChainLog
        # Simple calculation based on recent transactions
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        total_mccc = db.session.query(MusicChainLog).filter(
            MusicChainLog.user_id == user_id,
            MusicChainLog.timestamp >= one_hour_ago
        ).with_entities(func.sum(MusicChainLog.mccc_amount)).scalar() or 0
        return total_mccc / 60  # Per minute rate
    except:
        return 0

def get_user_fuel_flow_rate(user_id):
    """Get user's FUEL flow rate."""
    try:
        from models import User
        user = User.query.get(user_id)
        return user.fuel_balance or 0
    except:
        return 0

def get_user_gas_flow_rate(user_id):
    """Get user's GAS flow rate."""
    try:
        from models import User
        user = User.query.get(user_id)
        return user.gas_balance or 0
    except:
        return 0

def calculate_global_mccc_per_minute():
    """Calculate global MCCC generation rate per minute."""
    try:
        from models import liveSession, User
        active_sessions = db.session.query(liveSession).filter(liveSession.is_active == True).all()
        total_mccc_rate = 0
        
        for session in active_sessions:
            user = db.session.query(User).get(session.user_id)
            if user:
                mults = split_mults(user)
                base_rate = 0.0000003521316  # Base MCCC per second
                user_rate = base_rate * mults['mccc_gain'] * 60  # Convert to per minute
                total_mccc_rate += user_rate
        
        return total_mccc_rate
    except:
        return 0

def get_user_mccc_flow_rate(user_id):
    """Get user's current MCCC flow rate."""
    try:
        from models import User
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000003521316  # Base MCCC per second
            return base_rate * mults['mccc_gain']
        return 0
    except:
        return 0

def get_user_fuel_flow_rate(user_id):
    """Get user's current fuel flow rate."""
    try:
        from models import User
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000000045313  # Base fuel per second
            return base_rate * mults['fuel_gain']
        return 0
    except:
        return 0

def get_user_gas_flow_rate(user_id):
    """Get user's current gas flow rate."""
    try:
        from models import User
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000003  # Base gas per second
            return base_rate * mults['gas_gain']
        return 0
    except:
        return 0

def get_user_blockchain_stats(user_id):
    """Get comprehensive blockchain stats for user."""
    try:
        from models import LogEntry
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get today's blockchain transactions
        blockchain_stats = {
            'total_transactions': 0,
            'listen_transactions': 0,
            'interaction_transactions': 0,
            'resource_transactions': 0,
            'mccc_earned': 0,
            'fuel_earned': 0,
            'gas_earned': 0,
            'itc_earned': 0,
            'blocks_mined': 0,
            'last_transaction': None,
            'transaction_rate_per_hour': 0
        }
        
        # Query blockchain logs for today
        logs = db.session.query(LogEntry)\
            .filter(LogEntry.timestamp >= today_start)\
            .filter(LogEntry.user_id == user_id)\
            .all()
        
        # Count different transaction types
        for log in logs:
            blockchain_stats['total_transactions'] += 1
            
            if 'listen' in log.message.lower():
                blockchain_stats['listen_transactions'] += 1
                # Extract resource amounts from log data if available
                try:
                    if hasattr(log, 'data') and log.data:
                        data = json.loads(log.data) if isinstance(log.data, str) else log.data
                        if 'mccc_delta' in data:
                            blockchain_stats['mccc_earned'] += float(data['mccc_delta'] or 0)
                        if 'fuel_delta' in data:
                            blockchain_stats['fuel_earned'] += float(data['fuel_delta'] or 0)
                        if 'gas_delta' in data:
                            blockchain_stats['gas_earned'] += float(data['gas_delta'] or 0)
                except:
                    pass
                    
            elif 'interaction' in log.message.lower():
                blockchain_stats['interaction_transactions'] += 1
                
            elif 'resource' in log.message.lower():
                blockchain_stats['resource_transactions'] += 1
            
            blockchain_stats['last_transaction'] = log.timestamp.isoformat() if logs else None
        
        # Calculate transaction rate per hour
        hours_elapsed = (now - today_start).total_seconds() / 3600
        if hours_elapsed > 0:
            blockchain_stats['transaction_rate_per_hour'] = blockchain_stats['total_transactions'] / hours_elapsed
        
        # Get blocks mined (from existing blockchain system)
        try:
            from blockchain_instance import blockchain
            # Query actual blockchain for blocks mined today
            blockchain_stats['blocks_mined'] = len(blockchain.chain) if hasattr(blockchain, 'chain') else 0
        except Exception as mining_error:
            logger.error(f"Error fetching blockchain mining stats: {mining_error}")
            blockchain_stats['blocks_mined'] = 0
        
        return blockchain_stats
        
    except Exception as e:
        logger.error(f"Error fetching user blockchain stats: {e}")
        return {}

def aggregate_minutes_to_hour(target_hour=None):
    """Aggregate 60 minutes of snapshots into 1 hour snapshot."""
    try:
        from models import MetricSnapshotHour, MetricSnapshotMinute
        
        if target_hour is None:
            target_hour = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        else:
            target_hour = datetime.fromisoformat(target_hour)
        
        start_time = target_hour
        end_time = target_hour + timedelta(hours=1)
        
        snapshots = db.session.query(MetricSnapshotMinute).filter(
            MetricSnapshotMinute.timestamp >= start_time,
            MetricSnapshotMinute.timestamp < end_time
        ).all()
        
        if not snapshots:
            return None
        
        # Aggregate minute snapshots
        aggregated = {
            'active_listeners': 0,
            'active_sessions': 0,
            'active_tracks': 0,
            'mccc_flow_rate': 0,
            'fuel_flow_rate': 0,
            'gas_flow_rate': 0,
            'total_interactions': 0,
            'total_listens': 0
        }
        
        for snapshot in snapshots:
            aggregated['active_listeners'] += snapshot.active_listeners or 0
            aggregated['active_sessions'] += snapshot.active_sessions or 0
            aggregated['active_tracks'] += snapshot.active_tracks or 0
            aggregated['mccc_flow_rate'] += snapshot.mccc_flow_rate or 0
            aggregated['fuel_flow_rate'] += snapshot.fuel_flow_rate or 0
            aggregated['gas_flow_rate'] += snapshot.gas_flow_rate or 0
            aggregated['total_interactions'] += snapshot.total_interactions or 0
            aggregated['total_listens'] += snapshot.total_listens or 0
        
        # Get user_id from first snapshot
        user_id = snapshots[0].user_id if snapshots else None
        
        # Create hour snapshot
        hour_snapshot = MetricSnapshotHour(
            timestamp=target_hour,
            user_id=user_id,
            **aggregated
        )
        
        db.session.add(hour_snapshot)
        db.session.commit()
        
        return hour_snapshot
        
    except Exception as e:
        logger.error(f"Error aggregating minutes to hour: {e}")
        db.session.rollback()
        return None

def aggregate_hours_to_day(target_day=None):
    """Aggregate 24 hours of snapshots into 1 day snapshot."""
    try:
        from models import MetricSnapshotHour, MetricSnapshotDay
        
        if target_day is None:
            target_day = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            target_day = datetime.fromisoformat(target_day)
        
        start_time = target_day
        end_time = target_day + timedelta(days=1)
        
        snapshots = db.session.query(MetricSnapshotHour).filter(
            MetricSnapshotHour.timestamp >= start_time,
            MetricSnapshotHour.timestamp < end_time
        ).all()
        
        if not snapshots:
            return None
        
        # Aggregate hour snapshots
        aggregated = {
            'active_listeners': 0,
            'active_sessions': 0,
            'active_tracks': 0,
            'mccc_flow_rate': 0,
            'fuel_flow_rate': 0,
            'gas_flow_rate': 0,
            'total_interactions': 0,
            'total_listens': 0
        }
        
        for snapshot in snapshots:
            aggregated['active_listeners'] += snapshot.active_listeners or 0
            aggregated['active_sessions'] += snapshot.active_sessions or 0
            aggregated['active_tracks'] += snapshot.active_tracks or 0
            aggregated['mccc_flow_rate'] += snapshot.mccc_flow_rate or 0
            aggregated['fuel_flow_rate'] += snapshot.fuel_flow_rate or 0
            aggregated['gas_flow_rate'] += snapshot.gas_flow_rate or 0
            aggregated['total_interactions'] += snapshot.total_interactions or 0
            aggregated['total_listens'] += snapshot.total_listens or 0
        
        # Create day snapshot
        day_snapshot = MetricSnapshotDay(
            timestamp=target_day,
            **aggregated
        )
        
        db.session.add(day_snapshot)
        db.session.commit()
        
        return day_snapshot
        
    except Exception as e:
        logger.error(f"Error aggregating hours to day: {e}")
        db.session.rollback()
        return None

def split_mults(user):
    """Calculate user multipliers based on tier and status."""
    try:
        # Base multipliers
        base_mults = {
            'mccc_gain': 1.0,
            'fuel_gain': 1.0,
            'gas_gain': 1.0,
            'itc_gain': 1.0
        }
        
        # Apply tier multipliers
        tier_mults = {
            'Iron': {'mccc_gain': 1.0, 'fuel_gain': 1.0, 'gas_gain': 1.0, 'itc_gain': 1.0},
            'Bronze': {'mccc_gain': 1.2, 'fuel_gain': 1.1, 'gas_gain': 1.1, 'itc_gain': 1.1},
            'Silver': {'mccc_gain': 1.5, 'fuel_gain': 1.3, 'gas_gain': 1.3, 'itc_gain': 1.2},
            'Gold': {'mccc_gain': 2.0, 'fuel_gain': 1.8, 'gas_gain': 1.8, 'itc_gain': 1.5},
            'Platinum': {'mccc_gain': 3.0, 'fuel_gain': 2.5, 'gas_gain': 2.5, 'itc_gain': 2.0},
            'Emerald': {'mccc_gain': 4.0, 'fuel_gain': 3.5, 'gas_gain': 3.5, 'itc_gain': 3.0},
            'Diamond': {'mccc_gain': 6.0, 'fuel_gain': 5.0, 'gas_gain': 5.0, 'itc_gain': 5.0},
            'Saphir': {'mccc_gain': 10.0, 'fuel_gain': 8.0, 'gas_gain': 8.0, 'itc_gain': 8.0},
            'Pearl': {'mccc_gain': 15.0, 'fuel_gain': 12.0, 'gas_gain': 12.0, 'itc_gain': 12.0}
        }
        
        # Apply status multipliers
        if user.is_premium:
            premium_mult = 1.5
        else:
            premium_mult = 1.0
        
        if user.is_verified:
            verified_mult = 1.2
        else:
            verified_mult = 1.0
        
        # Combine multipliers
        user_tier = get_tier_from_score(user.total_score or 0)
        tier_mult = tier_mults.get(user_tier, tier_mults['Iron'])
        
        final_mults = {}
        for resource in base_mults:
            final_mults[resource] = base_mults[resource] * tier_mult[resource] * premium_mult * verified_mult
        
        return final_mults
        
    except Exception as e:
        logger.error(f"Error calculating multipliers: {e}")
        return {'mccc_gain': 1.0, 'fuel_gain': 1.0, 'gas_gain': 1.0, 'itc_gain': 1.0}

# =============================================================================
# DATABASE HELPERS
# =============================================================================

def safe_commit(session, retries=3, delay=0.3, validate_models=False):
    """Commit session with retries in case of deadlocks (1213 errors) and optional model validation."""
    import time
    from flask import current_app
    from sqlalchemy.exc import OperationalError, InternalError
    
    for attempt in range(retries):
        try:
            # Optional validation before commit
            if validate_models:
                validate_pending_models(session)
            
            session.commit()
            return True
        except (OperationalError, InternalError) as e:
            # MySQL deadlock error code 1213
            if "1213" in str(e):
                session.rollback()
                time.sleep(delay * (attempt + 1))  # exponential backoff
                continue
            raise
        except Exception as e:
            session.rollback()
            if current_app:
                current_app.logger.error(f"Commit failed: {e}")
            raise
    # if it still fails after retries
    session.rollback()
    raise RuntimeError("Deadlock could not be resolved after retries.")

def validate_pending_models(session):
    """Validate models in the session before commit (placeholder implementation)."""
    # This would contain model validation logic if needed
    pass

# =============================================================================
# FORMATTING HELPERS
# =============================================================================

def format_resource(value) -> str:
    """Return a high-precision string without scientific notation."""
    from decimal import Decimal, InvalidOperation
    try:
        return format(Decimal(str(value)), ".21f")
    except (InvalidOperation, TypeError, ValueError):
        return format(Decimal("0"), ".21f")

def format_signed(value, precision: int = 10, force_positive: bool = False) -> str:
    """Format a numeric value with explicit sign and high precision for UI/notification messages."""
    from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
    try:
        # Handle Decimal values directly without conversion to float
        if isinstance(value, Decimal):
            val = value
        else:
            val = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        val = Decimal("0")

    eff_precision = max(int(precision), 0)
    quant_str = f"1.{'0' * eff_precision}" if eff_precision > 0 else "1"
    quant = Decimal(quant_str)
    rounded_val = val.quantize(quant, rounding=ROUND_HALF_UP)

    if val != 0 and rounded_val == 0 and eff_precision >= 6:
        while eff_precision < 13 and rounded_val == 0:
            eff_precision += 1
            quant = Decimal(f"1.{'0' * eff_precision}")
            rounded_val = val.quantize(quant, rounding=ROUND_HALF_UP)

    # Convert to string with proper sign
    if force_positive:
        sign = "+"
    else:
        sign = "+" if val >= 0 else "-"
    abs_val = abs(rounded_val)

    return f"{sign}{abs_val:.{eff_precision}f}"

# =============================================================================
# USER ROLE AND STATUS HELPERS
# =============================================================================

def _safe_number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0

def _normalize_role_meta(value):
    meta = {}
    if isinstance(value, str):
        raw = value.strip()
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    value = parsed
                elif isinstance(parsed, list):
                    value = parsed
                elif isinstance(parsed, str):
                    value = [part.strip() for part in parsed.split(",") if part.strip()]
            except Exception:
                value = [part.strip() for part in raw.split(",") if part.strip()]
    if isinstance(value, dict):
        meta = dict(value)
    elif isinstance(value, list):
        meta = {"roles": list(value)}
    else:
        meta = {}
    meta.setdefault("roles", [])
    meta.setdefault("selection", meta.get("selection"))
    return meta

def _extract_profile_roles(user):
    from routes.constants.constants import ROLE_ALIAS_MAP
    raw_meta = _normalize_role_meta(getattr(user, "role_in_music_industry", None))
    raw_roles = raw_meta.get("roles") or []
    if isinstance(raw_roles, str):
        raw_roles = [raw_roles]

    normalized = set()
    for entry in raw_roles:
        if not entry:
            continue
        canonical = ROLE_ALIAS_MAP.get(str(entry).strip().lower())
        if canonical:
            normalized.add(canonical)
    return normalized

def _roles_for_selection(selection):
    from routes.constants.constants import ROLE_COMBINATIONS
    if not selection:
        return []
    selection = selection.lower()
    return ROLE_COMBINATIONS.get(selection, [selection])

def _selection_from_meta(meta):
    from routes.constants.constants import ROLE_COMBINATIONS
    selection = meta.get("selection")
    if selection in ROLE_COMBINATIONS:
        return selection
    for key, roles in ROLE_COMBINATIONS.items():
        if set(meta.get("roles") or []) == set(roles):
            return key
    return None

def _count_user_uploads(user):
    uploads = int(getattr(user, "total_uploads", 0) or 0)
    if uploads:
        return uploads
    from blockchain_models import Track
    return Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).count()

def _has_interaction_activity(user):
    interaction_attrs = [
        "total_sent_interactions",
        "track_interactions",
        "profile_interactions",
        "pinteraction_balance",
        "tinteraction_balance",
        "total_available_interaction_balance",
    ]
    listening_attrs = [
        "user_total_given_listenings",
        "user_total_received_listenings",
        "total_playtime_given",
        "total_playtime_combined",
        "user_total_given_playtime",
        "user_total_received_playtime",
    ]
    for attr in interaction_attrs + listening_attrs:
        if _safe_number(getattr(user, attr, 0)) > 0:
            return True
    return False

def _has_crypto_activity(user):
    if getattr(user, "wallet_address", None):
        return True
    thresholds = {
        "money_balance": 5.0,
        "mccc_balance": 1.0,
        "itc_balance": 1.0,
        "purchased_mccc": 0.1,
        "purchased_itc": 0.1,
        "generated_mccc": 1.0,
        "generated_itc": 1.0,
        "fuel_balance": 5.0,
        "gas_balance": 5.0,
    }
    for attr, threshold in thresholds.items():
        if _safe_number(getattr(user, attr, 0)) >= threshold:
            return True
    return False

def build_user_status_payload(user):
    from routes.constants.constants import USER_RELATION_PRIORITY, USER_RELATION_METADATA
    if not user:
        return {}

    uploads = _count_user_uploads(user)
    interactions = _has_interaction_activity(user)
    has_label = bool(getattr(user, "label", None))
    crypto_focus = _has_crypto_activity(user)

    roles = set(_extract_profile_roles(user))
    if has_label:
        roles.add("label")
    if uploads:
        if interactions:
            roles.add("contributor")
        else:
            roles.add("creator")
    elif interactions:
        roles.add("activist")
    if not uploads and crypto_focus:
        roles.add("crypter")
    if not roles:
        roles.add("activist")

    primary = next(
        (role for role in USER_RELATION_PRIORITY if role in roles), "activist"
    )
    primary_meta = USER_RELATION_METADATA.get(primary, {})

    role_details = []
    for role in sorted(
        roles,
        key=lambda item: USER_RELATION_PRIORITY.index(item)
        if item in USER_RELATION_PRIORITY
        else len(USER_RELATION_PRIORITY),
    ):
        meta = USER_RELATION_METADATA.get(role, {})
        role_details.append({
            "id": role,
            "display_name": meta.get("display_name", role.title()),
            "description": meta.get("description", ""),
            "perk": meta.get("perk", ""),
            "promo": meta.get("promo", ""),
        })

    counts = {
        "uploads": uploads,
        "total_listens": int(
            _safe_number(getattr(user, "user_total_given_listenings", 0))
            + _safe_number(getattr(user, "user_total_received_listenings", 0))
        ),
        "total_playtime_seconds": round(
            _safe_number(getattr(user, "total_playtime_given", 0))
            + _safe_number(getattr(user, "total_playtime_combined", 0)),
            1,
        ),
        "interactions": int(_safe_number(getattr(user, "total_sent_interactions", 0))),
        "mccc_balance": round(_safe_number(getattr(user, "mccc_balance", 0)), 3),
        "money_balance": round(_safe_number(getattr(user, "money_balance", 0)), 2),
    }

    return {
        "primary": primary,
        "primary_name": primary_meta.get("display_name", primary.title()),
        "summary": primary_meta.get("description", ""),
        "perk": primary_meta.get("perk", ""),
        "promo": primary_meta.get("promo", ""),
        "roles": [detail["id"] for detail in role_details],
        "role_details": role_details,
        "counts": counts,
        "has_crypto_focus": crypto_focus,
        "updated_at": datetime.utcnow().isoformat(),
    }

def _get_promotion_metadata(user):
    meta = _normalize_role_meta(getattr(user, "role_in_music_industry", None))
    meta.setdefault("roles", [])
    return meta

def find_inviter_by_code(code):
    """Resolve inviter from username, custom invite_link, or MC-XXXXX node code."""
    try:
        from musicchain.network.node_activation import find_user_by_invite_code

        return find_user_by_invite_code(code)
    except Exception:
        return None

def process_referral_on_login(user):
    """Legacy hook — rewards now flow through Friend Activation Protocol."""
    try:
        from routes.network.seed_node_routes import on_user_session_activity

        on_user_session_activity(user)
    except Exception:
        pass

def _calculate_role_tallies(target_caps):
    from blockchain_models import User
    from sqlalchemy.orm import load_only
    counts = {role: 0 for role in target_caps}
    needs = {role: cap for role, cap in target_caps.items() if cap > 0}
    query = User.query.options(load_only(User.role_in_music_industry))
    for record in query.yield_per(200):
        if not needs:
            break
        roles = _extract_profile_roles(record)
        for role in list(needs.keys()):
            if counts[role] >= target_caps[role]:
                needs.pop(role, None)
                continue
            if role in roles:
                counts[role] += 1
                if counts[role] >= target_caps[role]:
                    needs.pop(role, None)
        if not needs:
            break
    return counts

def ensure_user_status(user, force=False):
    from flask import session

    if not user or not getattr(user, "is_authenticated", False):
        session.pop("user_status", None)
        return {}
    if not force and session.get("user_status"):
        return session["user_status"]
    status = build_user_status_payload(user)
    session["user_status"] = status
    return status


def ensure_musicchain_user():
    """Guarantee there is a system user mirroring MusicChain treasury balances."""
    from flask import current_app
    from werkzeug.security import generate_password_hash

    from extensions import db
    from blockchain_models import User

    try:
        from routes.constants.constants import MUSICCHAIN_SYSTEM_USERNAME
    except ImportError:
        from routes.constants.constants import MUSICCHAIN_SYSTEM_USERNAME

    username = current_app.config.get("MUSICCHAIN_USERNAME", MUSICCHAIN_SYSTEM_USERNAME)
    try:
        user = User.query.filter_by(username=username).first()
    except Exception as exc:
        current_app.logger.warning("ensure_musicchain_user query failed: %s", exc)
        return None
    if user:
        return user

    try:
        email = f"{username.lower()}@musicchain.system"
        password = generate_password_hash(secrets.token_urlsafe(24))
        user = User(
            username=username,
            email=email,
            password_hash=password,
            is_admin=True,
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        current_app.logger.info("🧱 Created MusicChain system user '%s' (id=%s)", username, user.id)
        return user
    except Exception as exc:
        current_app.logger.warning("ensure_musicchain_user create failed: %s", exc)
        db.session.rollback()
        return None


# Crypto functions moved to crypto_bp.py


def safe_csrf_token(context=None):
    """
    Returns a valid CSRF token for templates, auto-replacing
    any overwritten string in context.
    """
    try:
        token = (context or {}).get('csrf_token', None)
        if callable(token):
            return token()
        else:
            app.logger.warning(
                "CSRF token was overwritten! Auto-replacing with generate_csrf()"
            )
            return generate_csrf()
    except Exception as e:
        app.logger.error(f"safe_csrf_token failed: {e}")
        return generate_csrf()


def safe_url_for(endpoint, **values):
    """Return url_for(endpoint) but degrade gracefully when optional blueprints are missing."""
    try:
        return url_for(endpoint, **values)
    except BuildError as exc:
        logger = current_app.logger if has_app_context() else logging.getLogger(__name__)
        logger.warning("⚠️  safe_url_for could not build endpoint '%s': %s", endpoint, exc)
        return "#"


from unit_formatter import format_unit, format_balance, get_unit_display_name, get_unit_symbol


def format_unit_template(amount, unit_type, show_symbol=True, precision=4):
    """Format resource units with proper capitalization and symbols"""
    return format_unit(amount, unit_type, show_symbol, precision)


def format_balance_template(user, resource_type, show_symbol=True, precision=4):
    """Format a user's balance for a specific resource"""
    return format_balance(user, resource_type, show_symbol, precision)


def get_unit_display_name_template(unit_type):
    """Get display name for a unit type (e.g., 'FUEL', 'GAS', 'McCC')"""
    return get_unit_display_name(unit_type)


def get_unit_symbol_template(unit_type):
    """Get symbol for a unit type (e.g., '⛽', '🛢️', '💎')"""
    return get_unit_symbol(unit_type)


def create_app():
    """Factory function to create and configure Flask app."""
    app = Flask(__name__)
    register_waf(app)
    # ... configure app, db, etc.

    # --- Register blueprints ---
    if me3r_bp is not None:
        app.register_blueprint(me3r_bp)
    else:
        app.logger.warning(
            "⚠️  Skipping me3r blueprint registration in factory: %s",
            ME3R_IMPORT_ERROR,
        )

    # --- Initialize MotorX solver ---
    app.motorx_solver = MotorXProblemSolver(db, app.logger)

    # --- Scheduler will be initialized separately ---

    return app


def attach_buffer_to_flask_logger(app):
    """Redirect Flask + APScheduler logs to the shared MotorX buffer."""
    formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
    def ensure_handler(logger, level=logging.INFO):
        existing = next((h for h in logger.handlers if isinstance(h, BufferHandler)), None)
        if existing:
            return existing
        handler = BufferHandler()
        handler.setLevel(level)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        return handler
    buffer_handler = ensure_handler(app.logger)
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False
    scheduler_logger = logging.getLogger('apscheduler')
    ensure_handler(scheduler_logger)
    scheduler_logger.setLevel(logging.INFO)

    werkzeug_logger = logging.getLogger('werkzeug')
    ensure_handler(werkzeug_logger)
    werkzeug_logger.setLevel(logging.INFO)

    sqlalchemy_logger = logging.getLogger('sqlalchemy.engine')
    ensure_handler(sqlalchemy_logger, level=logging.WARNING)
    sqlalchemy_logger.setLevel(logging.WARNING)
    app.logger.info("✅ Flask + APScheduler log buffer attached.")


def log_track_event(event: str, **payload):
    """Standardised track/interaction debug logging surfaced in MotorX console."""
    try:
        details = json.dumps(payload, default=str)
    except Exception:
        details = str(payload)
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            current_app.logger.info(f"[TRACK][{event}] {details}")
        else:
            logging.getLogger(__name__).info(f"[TRACK][{event}] {details}")
    except Exception:
        logging.getLogger(__name__).info(f"[TRACK][{event}] {details}")
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            solver = getattr(current_app, "motorx_solver", None)
            if solver:
                msgs = getattr(solver, "messages", None)
                entry = {
                    "level": "green",
                    "anchor": event,
                    "message": details
                }
                if isinstance(msgs, list):
                    msgs.append(entry.copy())
                try:
                    add_solver_message(details, level="INFO", anchor=event)
                except Exception:
                    pass
    except Exception:
        pass


def attach_sqlalchemy_logging(app):
    """Attach SQLAlchemy logging handler for persistent logs."""
    sql_handler = RotatingFileHandler('logs/sqlalchemy.log', maxBytes=10485760, backupCount=5)
    sql_handler.setLevel(logging.INFO)
    app.logger.addHandler(sql_handler)

    scheduler_logger = logging.getLogger('apscheduler')
    scheduler_logger.addHandler(sql_handler)

    app.logger.info("✅ SQLAlchemy logging handler attached for persistent logs.")


def create_genesis_block(index, block_type, **kwargs):
    """Create a genesis block with the given parameters."""
    if _BlockModel.query.filter_by(index=index).first():
        print(f"Genesis block {block_type} already exists at index {index}. Skipping...")
        return

    block = _BlockModel(
        index=index,
        block_type=block_type,
        **kwargs
    )
    db.session.add(block)
    safe_commit(db.session)
    print(f"Created GENESIS block: {block_type} at index {index}")


def init_genesis_blocks():
    """Initialize genesis blocks for the blockchain."""
    # Get actual system user ID from database
    system_user = ensure_musicchain_user()
    system_user_id = system_user.id
    
    # Example: burn user ID (may need to be created if doesn't exist)
    burn_user_id = 2

    genesis_data = [
        {
            "index": 0,
            "block_type": "genesis",
            "hash": "6a5ef1fe9c68907a75737108823c69cf3b57c6d24f287c6b1aaf16b4377e2d2a",
            "previous_hash": "0",
            "nonce": 13,
            "is_pentablock": False,
            "transactions": [
                {"from_user": "Isystem3", "to_user": system_user_id, "track_id": 1, "amount": 31, "tx_type": "genesis_reward", "user_id": system_user_id, "data": {"note": "Genesis ITC reward"}},
                {"from_user": "Isystem3", "to_user": system_user_id, "track_id": None, "amount": 213, "tx_type": "genesis_reward", "user_id": system_user_id, "data": {"note": "Genesis McCC reward"}},
                {"from_user": system_user_id, "to_user": burn_user_id, "track_id": None, "amount": 103, "tx_type": "genesis_cost", "user_id": system_user_id, "data": {"note": "Setup cost: FUEL"}},
                {"from_user": system_user_id, "to_user": burn_user_id, "track_id": None, "amount": 301, "tx_type": "genesis_cost", "user_id": system_user_id, "data": {"note": "Setup cost: GAS"}},
            ],
        },
        {
            "index": 1,
            "block_type": "pentablock-genesis",
            "hash": "5d81a46619437e9262dc86c17ef761e7b1c0b3e7ad84b92834154436cb5f4a76",
            "previous_hash": "6a5ef1fe9c68907a75737108823c69cf3b57c6d24f287c6b1aaf16b4377e2d2a",
            "nonce": 0,
            "is_pentablock": True,
            "transactions": [
                {"from_user": "Isystem3", "to_user": system_user_id, "track_id": None, "amount": 31, "tx_type": "penta_seed_fuel", "user_id": system_user_id, "data": {"note": "Pentablock seed: FUEL"}},
                {"from_user": "Isystem3", "to_user": system_user_id, "track_id": None, "amount": 93, "tx_type": "penta_seed_gas", "user_id": system_user_id, "data": {"note": "Pentablock seed: GAS"}},
                {"from_user": "Isystem3", "to_user": system_user_id, "track_id": None, "amount": 52, "tx_type": "penta_seed_mccc", "user_id": system_user_id, "data": {"note": "Pentablock seed: McCC"}},
            ],
        },
        {
            "index": 2,
            "block_type": "itc-genesis",
            "hash": "b0b8081f47e466be4ccee834b6f6e30b91f14d9e84dd2c1f1fb6a19063c32fec",
            "previous_hash": "5d81a46619437e9262dc86c17ef761e7b1c0b3e7ad84b92834154436cb5f4a76",
            "nonce": 0,
            "is_pentablock": False,
            "transactions": [],
        },
    ]

    for g in genesis_data:
        # Skip existing blocks
        existing_block = _BlockModel.query.filter_by(index=g["index"]).first()
        if existing_block:
            print(f"Genesis block '{g['block_type']}' exists at index {g['index']}. Skipping.")
            continue

        # Create block
        block = _BlockModel(
            index=g["index"],
            block_type=g["block_type"],
            hash=g["hash"],
            previous_hash=g["previous_hash"],
            nonce=g["nonce"],
            is_pentablock=g["is_pentablock"]
        )
        db.session.add(block)
        db.session.commit()  # Use simple commit for genesis blocks

        # Add transactions safely
        for t in g["transactions"]:
            # Prepare transaction data with block reference
            tx_data = {
                'from_user': t["from_user"],
                'to_user': t["to_user"],
                'track_id': t.get("track_id"),
                'amount': t["amount"],
                'tx_type': t["tx_type"],
                'user_id': t["user_id"],
                'data': t["data"]
            }
            
            # Create transaction safely
            success, msg, transaction = create_transaction_safely(tx_data, block.id)
            if not success:
                app.logger.error(f"Failed to create transaction: {msg}")
                continue
            
            app.logger.info(f"Created transaction {transaction.tx_id} for block {block.id}")

        db.session.commit()  # Use simple commit for genesis blocks
        print(f"✅ Genesis block '{g['block_type']}' with {len(g['transactions'])} txs created at index {g['index']}")


def safe_json(obj):
    """Convert object to JSON-safe format."""
    return json.loads(json.dumps(obj, default=str))


def json_safe_data(data: dict):
    """Convert dictionary to JSON-safe format with datetime handling."""
    return json.loads(json.dumps(data, default=lambda o: o.isoformat() if isinstance(o, datetime) else str(o)))


def serialize_datetime(obj):
    """Serialize datetime objects to ISO format."""
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    raise TypeError("Type not serializable")


def keep_session_fresh():
    """Keep the session fresh by marking it as modified on each request."""
    from flask import session
    session.permanent = True
    session.modified = True


def inject_safe_csrf():
    """
    Injects the safe CSRF token function into all templates
    as `safe_csrf_token`.
    """
    return dict(safe_csrf_token=lambda: safe_csrf_token())


def get_i3_scheduler_jobs(app):
    """Return job definitions for I3 scheduler to be added to centralized scheduler"""
    import os
    job_defaults = {
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": 60,
    }

    def job_create_itc_blocks():
        try:
            app.logger.info("[i3-scheduler] Running ITC block creation task...")
            from i3_blockchain_pipeline import _derive_i3_blocks_after_subblocks
            with app.app_context():
                _derive_i3_blocks_after_subblocks()
        except Exception as e:
            app.logger.exception(f"[i3-scheduler] Error during ITC block creation: {e}")

    def job_hidden_subblocks():
        with app.app_context():
            try:
                from i3_blockchain_pipeline import _hidden_i3_subblock_ids, consolidate_min_hidden_subblocks
                hidden_ids = _hidden_i3_subblock_ids()
                if hidden_ids:
                    consolidate_min_hidden_subblocks(hidden_ids)
            except Exception as e:
                app.logger.exception(f"[i3-scheduler] Error during hidden subblock consolidation: {e}")

    def job_sync_reservoir_events():
        with app.app_context():
            _process_reservoir_events(False, lambda msg: app.logger.info("[reservoir-sync] %s", msg))

    def job_cleanup_expired_sessions():
        """Clean up live sessions that have exceeded the 301-minute duration limit"""
        with app.app_context():
            try:
                from live_session_duration_manager import cleanup_expired_sessions
                ended_count = cleanup_expired_sessions()
                if ended_count > 0:
                    app.logger.info(f"[session-cleanup] Ended {ended_count} expired live sessions")
            except Exception as e:
                app.logger.exception(f"[session-cleanup] Error during session cleanup: {e}")

    reward_engine_addr = os.getenv("REWARD_ENGINE_ADDRESS")
    track_nft_addr = os.getenv("TRACKNFT_ADDRESS")
    marketplace_addr = os.getenv("MARKETPLACE_ADDRESS")

    def job_deploy_subgraph():
        with app.app_context():
            if not (reward_engine_addr and track_nft_addr and marketplace_addr):
                app.logger.warning("[graph-deploy] Missing contract addresses, skipping deploy.")
                return

            try:
                # Subgraph deployment logic would go here
                app.logger.info("[graph-deploy] Subgraph deployment completed")
            except Exception as e:
                app.logger.exception(f"[graph-deploy] Error during subgraph deployment: {e}")

    return [
        {
            'func': job_create_itc_blocks,
            'trigger': 'interval',
            'minutes': 5,
            'id': 'itc_block_creation_job',
            'replace_existing': True,
            'max_instances': 1,
            'coalesce': True,
            'misfire_grace_time': 60,
        },
        {
            'func': job_hidden_subblocks,
            'trigger': 'interval',
            'minutes': 10,
            'id': 'hidden_subblocks_job',
            'replace_existing': True,
            'max_instances': 1,
            'coalesce': True,
            'misfire_grace_time': 60,
        },
        {
            'func': job_sync_reservoir_events,
            'trigger': 'interval',
            'minutes': 2,
            'id': 'reservoir_sync_job',
            'replace_existing': True,
            'max_instances': 1,
            'coalesce': True,
            'misfire_grace_time': 60,
        },
        {
            'func': job_cleanup_expired_sessions,
            'trigger': 'interval',
            'minutes': 10,
            'id': 'session_cleanup_job',
            'replace_existing': True,
            'max_instances': 1,
            'coalesce': True,
            'misfire_grace_time': 60,
        },
        {
            'func': job_deploy_subgraph,
            'trigger': 'cron',
            'hour': 2,
            'id': 'graph_deploy_job',
            'replace_existing': True,
            'max_instances': 1,
            'coalesce': True,
            'misfire_grace_time': 600,
        }
    ]


def phantom_monitor():
    """
    Continuously monitor blockchain for phantom blocks and attempt auto-repair.
    Runs at a throttled interval and scans in bounded batches to limit load.
    """
    import os
    import time
    from models import _BlockModel
    from blockchain_helpers import safe_get_hash
    
    poll_interval = max(int(os.getenv("PHANTOM_MONITOR_INTERVAL", 15)), 5)
    batch_size = max(int(os.getenv("PHANTOM_MONITOR_BATCH", 100)), 10)
    mismatch_depth = max(int(os.getenv("PHANTOM_MONITOR_MISMATCH_DEPTH", 50)), 10)
    
    while True:
        with app.app_context():
            session = db.session
            try:
                phantom_blocks = (
                    session.query(_BlockModel)
                    .filter(_BlockModel.is_phantom.is_(True))
                    .order_by(_BlockModel.index.asc())
                    .limit(batch_size)
                    .all()
                )

                for block in phantom_blocks:
                    if block.index in (0, 1, 2):
                        continue

                    success = attempt_auto_repair(block, session)
                    if success:
                        block.is_phantom = False
                        session.commit()
                        app.logger.info("[i3] Block #%s un-phantomed ✅", block.index)
                    else:
                        handle_phantom_block(block, session)

                # Light-weight mismatch scan for the recent tail if no phantoms pending
                if not phantom_blocks:
                    recent_blocks = (
                        session.query(_BlockModel)
                        .order_by(_BlockModel.index.desc())
                        .limit(mismatch_depth)
                        .all()
                    )
                    for block in recent_blocks:
                        if block.index in (0, 1, 2):
                            continue
                        prev_block = next(
                            (b for b in recent_blocks if b.index == block.index - 1),
                            None
                        )
                        if prev_block is None:
                            prev_block = session.query(_BlockModel).filter_by(index=block.index - 1).first()
                        if prev_block and block.previous_hash != safe_get_hash(prev_block):
                            app.logger.warning("👻 Phantom mismatch still at Block #%s", block.index)
                            handle_phantom_block(block, session)

            except Exception as e:
                app.logger.exception("Phantom monitor error: %s", e)
                session.rollback()
            finally:
                db.session.remove()

        time.sleep(poll_interval)


def build_real_genesis_block(session):
    import hashlib, json
    
    print("🌱 Building real GenesisBlock...")
    now = datetime.now(timezone.utc)

    # Count how many tracks exist
    track_count = session.query(func.count(Track.id)).scalar()

    # Build global aggregate over all tracks
    chains = session.query(TrackChain).all()
    global_totals = {
        "mccc": sum(c.mccc or 0 for c in chains),
        "fuel": sum(c.fuel or 0 for c in chains),
        "gas": sum(c.gas or 0 for c in chains),
        "roi": sum(c.roi or 0 for c in chains),
        "attraction_score": sum(c.attraction_score or 0 for c in chains),
    }

    # Create Genesis block
    data_str = json.dumps(global_totals, sort_keys=True)
    block_hash = hashlib.sha256(data_str.encode()).hexdigest()

    genesis_block = TrackBlock(
        id=track_count,                # 👈 id equals number of uploaded tracks
        previous_hash="0" * 64,        # no previous
        block_hash=block_hash,
        nonce=0,                       # reserved for genesis
        is_genesis=True,
        title="GENESIS",
        genre="MusicChain",
        artistname="iThree",
        mccc=global_totals["mccc"],
        fuel=global_totals["fuel"],
        gas=global_totals["gas"],
        roi=global_totals["roi"],
        progression_json=json.dumps(global_totals),
        timestamp=now,
    )
    session.add(genesis_block)
    session.flush()
    
    # Generate confirmation hash for linking to next action/upload block
    genesis_block.generate_confirmation_hash()
    session.flush()

    # Add all tracks as subblocks
    tracks = session.query(Track).order_by(Track.id.asc()).all()
    for idx, track in enumerate(tracks, start=1):
        progression_json = compute_progression_json(session, track.id)

        # Get previous subblock hash for this track
        previous_subblock = db.session.query(TrackSubBlock).filter_by(track_id=track.id).order_by(TrackSubBlock.id.desc()).first()
        previous_hash = previous_subblock.block_hash if previous_subblock else "0" * 64

        subblock = TrackSubBlock(
            block_id=genesis_block.id,
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            artistname=track.artistname or (User.query.get(track.user_id).username if track.user_id else "Unknown"),
            rank=idx,
            nonce=idx,  # 👈 first track gets nonce=1, second=2, etc
            listenings=progression_json.get("listenings", 0),
            playtime=progression_json.get("playtime", 0),
            likes=progression_json.get("likes", 0),
            boosts=progression_json.get("boosts", 0),
            track_follows=progression_json.get("follows", 0),
            downloads=progression_json.get("downloads", 0),
            comments=progression_json.get("comments", 0),
            mccc=progression_json.get("mccc", 0.0),
            fuel=progression_json.get("fuel", 0.0),
            gas=progression_json.get("gas", 0.0),
            roi=progression_json.get("roi", 0.0),
            attraction_score=progression_json.get("attraction_score", 0.0),
            timestamp=now,
            previous_hash=previous_hash
        )
        session.add(subblock)

    session.commit()
    print(f"✔ Real GenesisBlock created with {track_count} tracks and subblocks")


class TrackBlockchainService:
    def __init__(self, session=None):
        self.session = session or db.session

    def append_snapshot(self, reason="auto", top_n=13, commit=True):
        """
        Append a new TrackBlock snapshot and associated TrackChain entries.
        Ensures hashes are chained and each track keeps a pointer to its head entry.
        
        DISABLED: SNAPSHOT block creation disabled to prevent mock data blocks.
        """
        logging.info("TrackBlockchainService: snapshot creation DISABLED")
        return None

    # --- internal helpers ---
    def _build_snapshot(self, track, timestamp):
        metrics = self._collect_metrics(track)
        previous_entry = track.chain_head or (
            self.session.query(TrackChain)
            .filter(TrackChain.track_id == track.id)
            .order_by(TrackChain.timestamp.desc())
            .first()
        )
        previous_hash = previous_entry.block_hash if previous_entry else None
        nonce = f"{track.id}:{int(timestamp.timestamp())}"

        metadata = {
            "track_id": track.id,
            "title": track.title,
            "artistname": track.artistname,
            "genre": track.genre,
            "user_id": track.user_id,
            "uploaded_at": track.uploaded_at.isoformat() if track.uploaded_at else None,
        }

        return {
            "track": track,
            "metrics": metrics,
            "metadata": metadata,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "timestamp": timestamp,
        }

    def _collect_metrics(self, track):
        from routes.constants.constants import (
            MCCC_PER_SEC, FUEL_PER_SEC, GAS_PER_SEC,
            MCCC_PER_LIKE, FUEL_PER_LIKE, GAS_PER_LIKE,
            MCCC_PER_BOOST, FUEL_PER_BOOST, GAS_PER_BOOST,
            MCCC_PER_TRACK_FOLLOW, FUEL_PER_TRACK_FOLLOW, GAS_PER_TRACK_FOLLOW,
            MCCC_PER_DOWNLOAD, FUEL_PER_DOWNLOAD, GAS_PER_DOWNLOAD,
            MCCC_PER_COMMENT, FUEL_PER_COMMENT, GAS_PER_COMMENT
        )
        
        progression = compute_progression_json(self.session, track.id)

        listenings = int(progression.get("listenings") or 0)
        playtime = float(progression.get("playtime") or 0.0)
        likes = int(progression.get("likes") or 0)
        boosts = int(progression.get("boosts") or 0)
        follows = int(progression.get("follows") or 0)
        downloads = int(progression.get("downloads") or 0)
        comments = int(progression.get("comments") or 0)

        def calc(role):
            mccc = (
                playtime * MCCC_PER_SEC[role] +
                likes * MCCC_PER_LIKE[role] +
                boosts * MCCC_PER_BOOST[role] +
                follows * MCCC_PER_TRACK_FOLLOW[role] +
                downloads * MCCC_PER_DOWNLOAD[role] +
                comments * MCCC_PER_COMMENT[role]
            )
            fuel = (
                playtime * FUEL_PER_SEC[role] +
                likes * FUEL_PER_LIKE[role] +
                boosts * FUEL_PER_BOOST[role] +
                follows * FUEL_PER_TRACK_FOLLOW[role] +
                downloads * FUEL_PER_DOWNLOAD[role] +
                comments * FUEL_PER_COMMENT[role]
            )
            gas = (
                playtime * GAS_PER_SEC[role] +
                likes * GAS_PER_LIKE[role] +
                boosts * GAS_PER_BOOST[role] +
                follows * GAS_PER_TRACK_FOLLOW[role] +
                downloads * GAS_PER_DOWNLOAD[role] +
                comments * GAS_PER_COMMENT[role]
            )
            return {"mccc": float(mccc or 0.0), "fuel": float(fuel or 0.0), "gas": float(gas or 0.0)}

        listener = calc("listener")
        creator = calc("creator")
        chain = calc("chain")

        totals = {
            "mccc": listener["mccc"] + creator["mccc"] + chain["mccc"],
            "fuel": listener["fuel"] + creator["fuel"] + chain["fuel"],
            "gas": listener["gas"] + creator["gas"] + chain["gas"],
        }
        roi = totals["mccc"] * 3 - (totals["fuel"] + totals["gas"])
        attraction_score = likes * 2 + boosts * 2 + follows * 3 + downloads * 5 + comments * 2

        return {
            "listenings": listenings,
            "playtime": playtime,
            "likes": likes,
            "boosts": boosts,
            "track_follows": follows,
            "downloads": downloads,
            "comments": comments,
            "roles": {"listener": listener, "creator": creator, "chain": chain},
            "totals": totals,
            "roi": float(roi or 0.0),
            "attraction_score": float(attraction_score or 0.0),
            "progression": progression,
        }

    def _aggregate_block_totals(self, snapshots):
        totals = {
            "listenings": 0,
            "playtime": 0.0,
            "likes": 0,
            "boosts": 0,
            "track_follows": 0,
            "downloads": 0,
            "comments": 0,
            "mccc": 0.0,
            "fuel": 0.0,
            "gas": 0.0,
            "roi": 0.0,
            "attraction_score": 0.0,
        }
        for snap in snapshots:
            metrics = snap["metrics"]
            totals["listenings"] += metrics["listenings"]
            totals["playtime"] += metrics["playtime"]
            totals["likes"] += metrics["likes"]
            totals["boosts"] += metrics["boosts"]
            totals["track_follows"] += metrics["track_follows"]
            totals["downloads"] += metrics["downloads"]
            totals["comments"] += metrics["comments"]
            totals["mccc"] += metrics["totals"]["mccc"]
            totals["fuel"] += metrics["totals"]["fuel"]
            totals["gas"] += metrics["totals"]["gas"]
            totals["roi"] += metrics["roi"]
            totals["attraction_score"] += metrics["attraction_score"]
        return totals

    def _compute_block_hash(self, previous_hash, payload, timestamp):
        import hashlib, json
        payload_str = json.dumps(payload, sort_keys=True, default=float)
        raw = f"{previous_hash}|{payload_str}|{timestamp.isoformat()}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def _create_chain_entry(self, block, snapshot, reason):
        metrics = snapshot["metrics"]
        roles = metrics["roles"]
        totals = metrics["totals"]

        entry = TrackChain(
            block_id=block.id,
            track_id=snapshot["track"].id,
            reason=reason,
            timestamp=snapshot["timestamp"],
            listenings=metrics["listenings"],
            playtime=int(round(metrics["playtime"])),
            likes=metrics["likes"],
            boosts=metrics["boosts"],
            track_follows=metrics["track_follows"],
            downloads=metrics["downloads"],
            comments=metrics["comments"],
            mccc=totals["mccc"],
            fuel=totals["fuel"],
            gas=totals["gas"],
            mccc_burn=0.0,
            fuel_burn=0.0,
            gas_burn=0.0,
            mccc_listener=roles["listener"]["mccc"],
            fuel_listener=roles["listener"]["fuel"],
            gas_listener=roles["listener"]["gas"],
            mccc_creator=roles["creator"]["mccc"],
            fuel_creator=roles["creator"]["fuel"],
            gas_creator=roles["creator"]["gas"],
            total_mccc=totals["mccc"],
            total_fuel=totals["fuel"],
            total_gas=totals["gas"],
            roi=metrics["roi"],
            attraction_score=metrics["attraction_score"],
            track_metadata_snapshot=snapshot["metadata"],
            breakdown_json=roles,
            previous_hash=snapshot["previous_hash"],
            nonce=snapshot["nonce"],
            progression_json=None,
        )
        entry.block_hash = entry.compute_hash()
        return entry

    def _append_subblocks(self, block, snapshots, top_n):
        ranked = sorted(
            snapshots,
            key=lambda snap: snap["metrics"]["attraction_score"],
            reverse=True
        )[:top_n]

        for rank, snap in enumerate(ranked, start=1):
            track = snap["track"]
            metrics = snap["metrics"]

            progression = metrics.get("progression")
            if not progression:
                try:
                    progression = compute_progression_json(self.session, track.id)
                except Exception:
                    progression = {}

            # Get previous subblock hash for this track
            previous_subblock = db.session.query(TrackSubBlock).filter_by(track_id=track.id).order_by(TrackSubBlock.id.desc()).first()
            previous_hash = previous_subblock.block_hash if previous_subblock else "0" * 64

            subblock = TrackSubBlock(
                block_id=block.id,
                track_id=track.id,
                title=track.title,
                genre=track.genre,
                artistname=track.artistname or (User.query.get(track.user_id).username if track.user_id else "Unknown"),
                rank=rank,
                listenings=metrics["listenings"],
                playtime=metrics["playtime"],
                likes=metrics["likes"],
                boosts=metrics["boosts"],
                track_follows=metrics["track_follows"],
                downloads=metrics["downloads"],
                comments=metrics["comments"],
                mccc=metrics["totals"]["mccc"],
                fuel=metrics["totals"]["fuel"],
                gas=metrics["totals"]["gas"],
                roi=metrics["roi"],
                attraction_score=metrics["attraction_score"],
                total_mccc=metrics["totals"]["mccc"],
                total_fuel=metrics["totals"]["fuel"],
                total_gas=metrics["totals"]["gas"],
                previous_hash=previous_hash,
                progression_json=progression,
                timestamp=block.timestamp,
            )
            self.session.add(subblock)


def append_track_blockchain(session):
    print(">> Appending new track blockchain snapshot...")
    try:
        block = ensure_track_blockchain_snapshot(session=session, reason="legacy_cli", top_n=13)
        if block:
            print(f"✔ Snapshot block {block.block_hash[:12]} appended successfully.")
    except Exception as exc:
        print(f"❌ Failed to append track blockchain snapshot: {exc}")


def ensure_track_blockchain_snapshot(session, reason="scheduler", top_n=13):
    """
    Ensure the track blockchain has a fresh snapshot.
    Builds the chain if the genesis block is missing, then appends the snapshot.
    """
    service = TrackBlockchainService(session=session)
    try:
        return service.append_snapshot(reason=reason, top_n=top_n, commit=True)
    except ValueError as exc:
        logging.warning(
            "Track blockchain missing genesis block; rebuilding before appending snapshot. (%s)",
            exc
        )
        build_fresh_track_blockchain(session)
        session.expire_all()
        service = TrackBlockchainService(session=session)
        try:
            return service.append_snapshot(reason=reason, top_n=top_n, commit=True)
        except Exception:
            logging.exception("Failed to append track blockchain snapshot after rebuild.")
            raise
    except Exception:
        logging.exception("Failed to append track blockchain snapshot.")
        raise


def _process_reservoir_events(dry_run: bool, logger_func):
    """Process Reservoir webhook events and sync them to TradeHistory."""
    from sqlalchemy import func

    events = ReservoirEvent.query.filter_by(processed=False).order_by(ReservoirEvent.created_at.asc()).all()
    if not events:
        logger_func("✅ No pending Reservoir events.")
        return 0

    synced = 0
    for event in events:
        payload = event.payload or {}
        seller_wallet = (payload.get("seller_wallet") or payload.get("seller") or "").lower()
        buyer_wallet = (payload.get("buyer_wallet") or payload.get("buyer") or "").lower()
        price = float(payload.get("price") or 0)
        resource = (payload.get("resource") or "mccc").lower()

        if not seller_wallet or not buyer_wallet or price <= 0:
            continue

        seller = User.query.filter(func.lower(User.wallet_address) == seller_wallet).first()
        buyer = User.query.filter(func.lower(User.wallet_address) == buyer_wallet).first()
        if not seller or not buyer:
            continue

        logger_func(f"Reservoir trade queued: {seller.username}->{buyer.username} | {price} {resource.upper()}")
        if not dry_run:
            trade = TradeHistory(
                user_from_id=seller.id,
                user_to_id=buyer.id,
                resource_from=resource,
                amount_from=price,
                resource_to="money",
                amount_to=price,
            )
            db.session.add(trade)
            event.processed = True
            synced += 1

    if not dry_run and synced:
        db.session.commit()
        logger_func(f"✅ Synced {synced} Reservoir events into TradeHistory.")
    elif dry_run:
        logger_func(f"⚠️ Dry run: {len(events)} events inspected, {synced} ready.")
    return synced


def _run_graph_pipeline(reward_engine, track_nft, marketplace, env):
    """Run the Graph pipeline for subgraph deployment."""
    from pathlib import Path
    import subprocess
    import click
    
    script_dir = Path(__file__).resolve().parent / "subgraph"
    click.echo("✅ Updating subgraph addresses")
    subprocess.run(
        ["python", "update_addresses.py", "--reward-engine", reward_engine,
         "--track-nft", track_nft, "--marketplace", marketplace],
        cwd=script_dir,
        check=True,
        env=env,
    )

    graph_token = env.get("GRAPH_TOKEN") or env.get("MUSICCHAINI3_GRAPH_TOKEN")
    if not graph_token:
        raise click.ClickException("GRAPH_TOKEN or MUSICCHAINI3_GRAPH_TOKEN env var is required for Graph deploy.")

    click.echo("🚀 Running Graph pipeline (install → codegen → build → deploy)")
    subprocess.run(["./run_graph.sh"], cwd=script_dir, check=True, env=env)


def update_trackchain(session=None):
    """Recalculate daily TrackChain entries from interactions/listenings."""
    if session is None:
        session = db.session

    today = datetime.utcnow().date()

    tracks = session.query(Track).all()
    for track in tracks:
        # counts & sums using SQL functions
        listenings = session.query(func.coalesce(func.count(UserListening.id), 0))\
            .filter(UserListening.track_id == track.id).scalar() or 0

        playtime = session.query(func.coalesce(func.sum(UserListening.playtime), 0))\
            .filter(UserListening.track_id == track.id).scalar() or 0

        likes = session.query(func.coalesce(func.count(TInteraction.id), 0))\
            .filter(TInteraction.track_id == track.id, TInteraction.interaction_type == "like").scalar() or 0

        boosts = session.query(func.coalesce(func.count(TInteraction.id), 0))\
            .filter(
                TInteraction.track_id == track.id,
                TInteraction.interaction_type == "boost"
            ).scalar() or 0

        follows = session.query(func.coalesce(func.count(TInteraction.id), 0))\
            .filter(TInteraction.track_id == track.id, TInteraction.interaction_type == "follow").scalar() or 0

        downloads = session.query(func.coalesce(func.count(TInteraction.id), 0))\
            .filter(TInteraction.track_id == track.id, TInteraction.interaction_type == "download").scalar() or 0

        comments = session.query(func.coalesce(func.count(TInteraction.id), 0))\
            .filter(TInteraction.track_id == track.id, TInteraction.interaction_type == "comment").scalar() or 0

        # --- compute resources for listener / creator / chain separately ---
        def calc_resources(role: str):
            mccc = (
                playtime * MCCC_PER_SEC[role] +
                likes * MCCC_PER_Like[role] +
                boosts * MCCC_PER_Boost[role] +
                follows * MCCC_PER_TrackFollow[role] +
                downloads * MCCC_PER_Download[role] +
                comments * MCCC_PER_Comment[role]
            )
            fuel = (
                playtime * FUEL_PER_SEC[role] +
                likes * FUEL_PER_Like[role] +
                boosts * FUEL_PER_Boost[role] +
                follows * FUEL_PER_TrackFollow[role] +
                downloads * FUEL_PER_Download[role] +
                comments * FUEL_PER_Comment[role]
            )
            gas = (
                playtime * GAS_PER_SEC[role] +
                likes * GAS_PER_Like[role] +
                boosts * GAS_PER_Boost[role] +
                follows * GAS_PER_TrackFollow[role] +
                downloads * GAS_PER_Download[role] +
                comments * GAS_PER_Comment[role]
            )
            return mccc, fuel, gas

        mccc_listener, fuel_listener, gas_listener = calc_resources("listener")
        mccc_creator, fuel_creator, gas_creator = calc_resources("creator")
        mccc_chain, fuel_chain, gas_chain = calc_resources("chain")

        # You can choose how to combine or store these
        mccc_total = mccc_listener + mccc_creator + mccc_chain
        fuel_total = fuel_listener + fuel_creator + fuel_chain
        gas_total = gas_listener + gas_creator + gas_chain

        attraction_score = likes + boosts * 2 + follows * 3 + downloads * 2 + comments * 2
        roi = mccc_total - (fuel_total + gas_total)

        # --- UPSERT ---
        existing = session.query(TrackChain)\
            .filter(TrackChain.track_id == track.id)\
            .filter(func.date(TrackChain.timestamp) == today)\
            .one_or_none()

        if existing:
            existing.listenings = listenings
            existing.playtime = playtime
            existing.likes = likes
            existing.boosts = boosts
            existing.track_follows = follows
            existing.downloads = downloads
            existing.comments = comments
            existing.mccc = mccc_total
            existing.fuel = fuel_total
            existing.gas = gas_total
            existing.roi = roi
            existing.attraction_score = attraction_score
            existing.timestamp = datetime.utcnow()
        else:
            tc = TrackChain(
                track_id=track.id,
                listenings=listenings,
                playtime=playtime,
                likes=likes,
                boosts=boosts,
                track_follows=follows,
                downloads=downloads,
                comments=comments,
                mccc=mccc_total,
                fuel=fuel_total,
                gas=gas_total,
                roi=roi,
                attraction_score=attraction_score,
                timestamp=datetime.utcnow()
            )
            session.add(tc)

    session.commit()


def backfill_canonical_blocks_command():
    """Backfill the canonical `blocks` chain from ActionBlock + TrackBlock tables."""

    from sqlalchemy import text

    inserted = 0

    def _max_index():
        return db.session.execute(text("SELECT MAX(`index`) AS max_idx FROM blocks")).scalar() or 0

    def _hash_exists(block_hash: str) -> bool:
        if not block_hash:
            return True
        return db.session.execute(
            text("SELECT 1 FROM blocks WHERE hash = :h LIMIT 1"),
            {"h": block_hash},
        ).first() is not None

    # ActionBlocks
    for ab in ActionBlock.query.order_by(ActionBlock.created_at.asc()).all():
        if _hash_exists(ab.block_hash):
            continue
        next_index = _max_index() + 1
        db.session.execute(
            text(
                """
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, hash, nonce, block_type, user_id)
                VALUES (:index, :timestamp, :data, :previous_hash, :hash, :nonce, :block_type, :user_id)
                """
            ),
            {
                "index": next_index,
                "timestamp": ab.created_at,
                "data": json.dumps(
                    {
                        "action_type": ab.action_type,
                        "actor_user_id": ab.actor_user_id,
                        "target_user_id": ab.target_user_id,
                        "payload": ab.payload_json,
                        "chain_effects": ab.chain_effects_json,
                        "actionblock_id": ab.id,
                        "actionblock_hash": ab.block_hash,
                        "confirmation_hash": ab.confirmation_hash,
                        "previous_confirmation_hash": ab.previous_confirmation_hash,
                    },
                    default=str,
                ),
                "previous_hash": ab.prev_hash,
                "hash": ab.block_hash,
                "nonce": ab.block_number,
                "block_type": f"action_{(ab.action_type or 'unknown').lower()}",
                "user_id": ab.actor_user_id,
            },
        )
        inserted += 1

    # TrackBlocks
    for tb in TrackBlock.query.order_by(TrackBlock.timestamp.asc()).all():
        if _hash_exists(tb.block_hash):
            continue
        next_index = _max_index() + 1
        db.session.execute(
            text(
                """
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, hash, nonce, block_type, user_id, track_id)
                VALUES (:index, :timestamp, :data, :previous_hash, :hash, :nonce, :block_type, :user_id, :track_id)
                """
            ),
            {
                "index": next_index,
                "timestamp": tb.timestamp,
                "data": json.dumps(
                    {
                        "track_id": tb.track_id,
                        "title": tb.title,
                        "genre": tb.genre,
                        "artistname": tb.artistname,
                        "listenings": tb.listenings,
                        "playtime": tb.playtime,
                        "mccc": tb.mccc,
                        "fuel": tb.fuel,
                        "gas": tb.gas,
                        "roi": tb.roi,
                        "attraction_score": tb.attraction_score,
                        "trackblock_id": tb.id,
                        "trackblock_hash": tb.block_hash,
                        "confirmation_hash": tb.confirmation_hash,
                        "previous_confirmation_hash": tb.previous_confirmation_hash,
                        "type": tb.type,
                    },
                    default=str,
                ),
                "previous_hash": tb.previous_hash,
                "hash": tb.block_hash,
                "nonce": tb.nonce,
                "block_type": f"track_{tb.type.lower()}" if tb.type else "track_upload",
                "user_id": None,
                "track_id": tb.track_id,
            },
        )
        inserted += 1

    db.session.commit()
    click.echo(f"✅ Backfill complete. Inserted {inserted} missing blocks.")


def initialize_genesis_blocks(db_session):
    try:
        existing_blocks = db_session.query(_BlockModel).filter_by(index=0).all()

        if len(existing_blocks) >= 3:
            print("3 genesis blocks exist.")

            # Check if reward was already given
            from gift_system import Gift, GiftRedemptionOption, gift_bp
            existing_reward = db_session.query(BlockchainTransaction).filter_by(
                tx_type='reward',
                amount=31,
                to_user=0  # or your system user ID
            ).first()

            if not existing_reward:
                print("Granting 31 ITC reward to system.")
                reward_tx = BlockchainTransaction(
                    from_user="Isystem3",
                    to_user=0,  # system or admin user ID
                    amount=31,
                    tx_type='reward',
                    data='One-time ITC reward for chain creation',
                    timestamp=datetime.utcnow()
                )
                db_session.add(reward_tx)

                # Optionally commit to a dummy block or leave unmined
                db_session.commit()
            else:
                print("31 ITC reward already granted.")
    except Exception as e:
        print(f"⚠️ Genesis block initialization failed: {e}")
        print("⚠️ Continuing without genesis blocks - app should still function")


def batch_compute_progression_json(session, tracks_or_ids, since_date=None) -> dict:
    """
    Compute ME3R progression JSON for multiple tracks in a single grouped database query.
    Eliminates N+1 lazy loading queries when building or loading track-blockchain.
    """
    from blockchain_models import Track, TInteraction
    from sqlalchemy import func, case
    from routes.constants.constants import (
        MCCC_PER_SEC,
        FUEL_PER_SEC,
        GAS_PER_SEC,
        MCCC_PER_LIKE,
        FUEL_PER_LIKE,
        GAS_PER_LIKE,
        MCCC_PER_BOOST,
        FUEL_PER_BOOST,
        GAS_PER_BOOST,
        MCCC_PER_TRACK_FOLLOW,
        FUEL_PER_TRACK_FOLLOW,
        GAS_PER_TRACK_FOLLOW,
        MCCC_PER_DOWNLOAD,
        FUEL_PER_DOWNLOAD,
        GAS_PER_DOWNLOAD,
        MCCC_PER_COMMENT,
        FUEL_PER_COMMENT,
        GAS_PER_COMMENT,
    )

    if not tracks_or_ids:
        return {}

    # Check if elements are already Track model instances
    if hasattr(tracks_or_ids[0], 'id'):
        tracks = tracks_or_ids
        track_map = {t.id: t for t in tracks}
        track_ids = list(track_map.keys())
    else:
        track_ids = [int(tid) for tid in tracks_or_ids if tid is not None]
        if not track_ids:
            return {}
        tracks = session.query(Track).filter(Track.id.in_(track_ids)).all()
        track_map = {t.id: t for t in tracks}

    rate_mccc_sec = Decimal(str(sum(MCCC_PER_SEC.values())))
    rate_mccc_like = Decimal(str(sum(MCCC_PER_LIKE.values())))
    rate_mccc_boost = Decimal(str(sum(MCCC_PER_BOOST.values())))
    rate_mccc_follow = Decimal(str(sum(MCCC_PER_TRACK_FOLLOW.values())))
    rate_mccc_download = Decimal(str(sum(MCCC_PER_DOWNLOAD.values())))
    rate_mccc_comment = Decimal(str(sum(MCCC_PER_COMMENT.values())))

    rate_fuel_sec = Decimal(str(sum(FUEL_PER_SEC.values())))
    rate_fuel_like = Decimal(str(sum(FUEL_PER_LIKE.values())))
    rate_fuel_boost = Decimal(str(sum(FUEL_PER_BOOST.values())))
    rate_fuel_follow = Decimal(str(sum(FUEL_PER_TRACK_FOLLOW.values())))
    rate_fuel_download = Decimal(str(sum(FUEL_PER_DOWNLOAD.values())))
    rate_fuel_comment = Decimal(str(sum(FUEL_PER_COMMENT.values())))

    rate_gas_sec = Decimal(str(sum(GAS_PER_SEC.values())))
    rate_gas_like = Decimal(str(sum(GAS_PER_LIKE.values())))
    rate_gas_boost = Decimal(str(sum(GAS_PER_BOOST.values())))
    rate_gas_follow = Decimal(str(sum(GAS_PER_TRACK_FOLLOW.values())))
    rate_gas_download = Decimal(str(sum(GAS_PER_DOWNLOAD.values())))
    rate_gas_comment = Decimal(str(sum(GAS_PER_COMMENT.values())))

    iq = session.query(
        TInteraction.track_id,
        func.sum(case((TInteraction.interaction_type == 'like', 1), else_=0)).label("likes"),
        func.sum(case((TInteraction.interaction_type == 'boost', 1), else_=0)).label("boosts"),
        func.sum(case((TInteraction.interaction_type == 'follow', 1), else_=0)).label("follows"),
        func.sum(case((TInteraction.interaction_type == 'download', 1), else_=0)).label("downloads"),
        func.sum(case((TInteraction.interaction_type == 'comment', 1), else_=0)).label("comments"),
    ).filter(TInteraction.track_id.in_(track_ids))

    if since_date:
        iq = iq.filter(TInteraction.timestamp >= since_date)

    interaction_rows = iq.group_by(TInteraction.track_id).all()
    interactions_by_track = {
        int(r.track_id): (
            int(r.likes or 0),
            int(r.boosts or 0),
            int(r.follows or 0),
            int(r.downloads or 0),
            int(r.comments or 0)
        )
        for r in interaction_rows
    }

    from routes.user.listening_stats import effective_track_listening_totals

    effective_listens_map = effective_track_listening_totals(
        track_ids,
        {tid: int(track_map[tid].listenings or 0) for tid in track_ids if tid in track_map},
    )

    results = {}
    for tid in track_ids:
        track = track_map.get(tid)
        if not track:
            results[tid] = {
                "listenings": 0, "playtime": 0.0, "likes": 0, "boosts": 0,
                "follows": 0, "downloads": 0, "comments": 0, "mccc": 0.0,
                "fuel": 0.0, "gas": 0.0, "roi": 0.0, "attraction_score": 0.0,
            }
            continue

        likes, boosts, follows, downloads, comments = interactions_by_track.get(tid, (0, 0, 0, 0, 0))
        listenings = int(effective_listens_map.get(tid, int(track.listenings or 0)))
        playtime = Decimal(str(track.playtime or 0))

        total_mccc = (
            playtime * rate_mccc_sec
            + Decimal(likes) * rate_mccc_like
            + Decimal(boosts) * rate_mccc_boost
            + Decimal(follows) * rate_mccc_follow
            + Decimal(downloads) * rate_mccc_download
            + Decimal(comments) * rate_mccc_comment
        )
        total_fuel = (
            playtime * rate_fuel_sec
            + Decimal(likes) * rate_fuel_like
            + Decimal(boosts) * rate_fuel_boost
            + Decimal(follows) * rate_fuel_follow
            + Decimal(downloads) * rate_fuel_download
            + Decimal(comments) * rate_fuel_comment
        )
        total_gas = (
            playtime * rate_gas_sec
            + Decimal(likes) * rate_gas_like
            + Decimal(boosts) * rate_gas_boost
            + Decimal(follows) * rate_gas_follow
            + Decimal(downloads) * rate_gas_download
            + Decimal(comments) * rate_gas_comment
        )

        roi = (total_mccc / total_fuel) if total_fuel else Decimal("0")
        attraction_score = (
            Decimal("0.0000003") * likes
            + Decimal("0.0000005") * (follows or track.track_followers_count or 0)
            + Decimal("0.0000003") * boosts
            + Decimal("0.0000002") * comments
            + Decimal("0.0000007") * downloads
            + Decimal("0.0000001") * playtime
            + Decimal("0.0000001") * listenings
        )

        results[tid] = {
            "listenings": listenings,
            "playtime": float(playtime),
            "likes": likes,
            "boosts": boosts,
            "follows": follows,
            "downloads": downloads,
            "comments": comments,
            "mccc": float(total_mccc),
            "fuel": float(total_fuel),
            "gas": float(total_gas),
            "roi": float(roi),
            "attraction_score": float(attraction_score),
        }

    return results


def compute_progression_json(session, track_id, since_date=None):
    res = batch_compute_progression_json(session, [track_id], since_date=since_date)
    return res.get(track_id, {
        "listenings": 0,
        "playtime": 0.0,
        "likes": 0,
        "boosts": 0,
        "follows": 0,
        "downloads": 0,
        "comments": 0,
        "mccc": 0.0,
        "fuel": 0.0,
        "gas": 0.0,
        "roi": 0.0,
        "attraction_score": 0.0,
    })


def create_new_genesis_track_blocks(session):
    # Get last genesis block (highest genesis_index)
    last_genesis = session.query(TrackBlock) \
        .filter_by(is_genesis=True) \
        .order_by(TrackBlock.genesis_index.desc()) \
        .first()

    now = datetime.utcnow()

    # Skip if genesis created less than 13 days ago
    if last_genesis and last_genesis.created_at > now - timedelta(days=13):
        print("Genesis block created less than 13 days ago. Skipping creation.")
        return last_genesis  # or return list of existing blocks if needed

    new_index = (last_genesis.genesis_index + 1) if last_genesis else 1

    # Query latest TrackChain entries, assuming one per track per day or latest snapshot
    latest_chain_entries = session.query(TrackChain) \
        .order_by(TrackChain.timestamp.desc()) \
        .all()

    # Deduplicate: keep best entry by attraction_score per track
    track_map = {}
    for chain in latest_chain_entries:
        tid = chain.track_id
        if tid not in track_map or (chain.attraction_score or 0) > (track_map[tid].attraction_score or 0):
            track_map[tid] = chain
    deduped_entries = list(track_map.values())

    # Sort by attraction_score descending for rank
    deduped_entries.sort(key=lambda e: e.attraction_score or 0, reverse=True)

    created_blocks = []
    for rank, chain in enumerate(deduped_entries, start=1):
        track = session.query(Track).filter_by(id=chain.track_id).first()
        if not track:
            continue  # skip if track missing

        progression_json = compute_progression_json(session, track.id)  # or use chain data if preferred

        # Get previous block hash for this track
        previous_block = session.query(TrackBlock).filter_by(track_id=track.id).order_by(TrackBlock.id.desc()).first()
        previous_hash = previous_block.block_hash if previous_block else "0" * 64

        new_block = TrackBlock(
            is_genesis=True,
            genesis_index=new_index,
            index=0,  # Genesis block index can be 0 or per your convention
            block_id=str(uuid.uuid4()),  # or generate new id, or leave None
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            nonce=track.id,
            timestamp=track.uploaded_at,
            artistname=track.artistname or (User.query.get(track.user_id).username if track.user_id else "Unknown"),
            rank=rank,
            listenings=progression_json['listenings'],
            playtime=progression_json['playtime'],
            likes=progression_json['likes'],
            boosts=progression_json['boosts'],
            track_follows=progression_json['follows'],
            downloads=progression_json['downloads'],
            comments=progression_json['comments'],
            mccc=progression_json['mccc'],
            fuel=progression_json['fuel'],
            gas=progression_json['gas'],
            roi=progression_json['roi'],
            progression_json=progression_json,
            previous_hash=previous_hash,
            type="snapshot",
        )

        session.add(new_block)
        session.flush()
        
        # Generate confirmation hash for linking to next action/upload block
        new_block.generate_confirmation_hash()
        created_blocks.append(new_block)

    session.commit()
    print(f"Created {len(created_blocks)} new genesis blocks with index {new_index}")
    return created_blocks


def create_track_block(session, track, previous_hash, block_time, progression_json):
    data = {
        "track_id": track.id,
        "title": track.title,
        "nonce": track.id,
        "listenings": progression_json.get("listenings", 0),
        "playtime": progression_json.get("playtime", 0.0),
        "likes": progression_json.get("likes", 0),
        "boosts": progression_json.get("boosts", 0),   # ✅ rename to match genesis
        "follows": progression_json.get("follows", 0),
        "downloads": progression_json.get("downloads", 0),
        "comments": progression_json.get("comments", 0),
        "mccc": progression_json.get("mccc", 0.0),
        "fuel": progression_json.get("fuel", 0.0),
        "gas": progression_json.get("gas", 0.0),
        "roi": progression_json.get("roi", 0.0),
        "artistname": track.artistname or (User.query.get(track.user_id).username if track.user_id else "Unknown"),
        "user_id": track.user_id,
    }

    data_str = json.dumps(data, sort_keys=True)
    hash_input = (previous_hash or "") + data_str + block_time.isoformat() + str(track.id)
    block_hash = sha256(hash_input.encode()).hexdigest()

    block = TrackBlock(
        previous_hash=previous_hash,
        block_hash=block_hash,
        nonce=track.id,
        is_genesis=False,
        track_id=track.id,
        title=track.title,
        genre=track.genre,
        artistname=data["artistname"],
        listenings=progression_json.get("listenings", 0),
        playtime=progression_json.get("playtime", 0.0),
        likes=progression_json.get("likes", 0),         # ✅ unified
        boosts=progression_json.get("boosts", 0),      # ✅ unified
        track_follows=progression_json.get("follows", 0),
        downloads=progression_json.get("downloads", 0),
        comments=progression_json.get("comments", 0),
        mccc=progression_json.get("mccc", 0.0),
        fuel=progression_json.get("fuel", 0.0),
        gas=progression_json.get("gas", 0.0),
        roi=progression_json.get("roi", 0.0),
        progression_json=json.dumps(progression_json),
    )

    session.add(block)
    return block


def build_fresh_track_blockchain(session):

    print(">> Rebuilding fresh track blockchain...")

    now = datetime.now(timezone.utc)

    # Step 1: Delete old TrackChain, TrackSubBlocks, and TrackBlocks
    session.query(TrackChain).delete()
    session.query(TrackSubBlock).delete()
    session.query(TrackBlock).delete()
    session.commit()
    session.expire_all()

    # Step 2: Get first-ever track (genesis track)
    first_track = session.query(Track).order_by(Track.id.asc()).first()
    if not first_track:
        raise Exception("No tracks exist to create a genesis block.")

    genesis_data = {
        "listenings": first_track.listenings or 0,
        "playtime": first_track.playtime or 0,
        "likes": first_track.like_count or 0,
        "boosts": first_track.boost_count or 0,
        "comments": first_track.comment_count or 0,
        "downloads": first_track.downloads_count or 0,
        "mccc": first_track.mccc or 0.0,
        "fuel": first_track.fuel or 0.0,
        "gas": first_track.gas or 0.0,
        "roi": first_track.roi or 0.0,
        "attraction_score": first_track.attraction_score or 0.0,
    }

    # Step 3: Generate SHA256 hash for genesis block
    genesis_data_str = json.dumps(genesis_data, sort_keys=True)
    genesis_hash = hashlib.sha256(
        (genesis_data_str + now.isoformat() + "0").encode()
    ).hexdigest()

    # Step 4: Create genesis TrackBlock
    genesis_block = TrackBlock(
        previous_hash=None,
        block_hash=genesis_hash,
        nonce=0,
        is_genesis=True,
        track_id=first_track.id,
        title=first_track.title,
        genre=first_track.genre,
        artistname=first_track.artistname,
        listenings=first_track.listenings,
        playtime=first_track.playtime or 0,
        like_count=first_track.like_count or 0,
        boost_count=first_track.boost_count or 0,
        track_followers_count=first_track.track_followers_count or 0,
        downloads_count=first_track.downloads_count or 0,
        comment_count=first_track.comment_count or 0,
        mccc=first_track.mccc or 0.0,
        fuel=first_track.fuel or 0.0,
        gas=first_track.gas or 0.0,
        roi=first_track.roi or 0.0,
        progression_json=json.dumps(genesis_data),
    )
    session.add(genesis_block)
    session.flush()

    # Step 5: Select top 13 tracks in the last 13 days by attraction_score
    cutoff_date = now - timedelta(days=13)
    subquery = (
        session.query(
            TrackChain.track_id,
            func.max(TrackChain.attraction_score).label("max_score")
        )
        .filter(TrackChain.timestamp >= cutoff_date)
        .filter(TrackChain.attraction_score > 0.0)
        .group_by(TrackChain.track_id)
        .subquery()
    )

    top_chains = (
        session.query(TrackChain)
        .join(
            subquery,
            (TrackChain.track_id == subquery.c.track_id) &
            (TrackChain.attraction_score == subquery.c.max_score)
        )
        .order_by(TrackChain.attraction_score.desc())
        .limit(30)  # pull extras to deduplicate
        .all()
    )

    # Deduplicate + exclude genesis track
    seen_ids = {first_track.id}
    deduped_chains = []
    for chain in top_chains:
        if chain.track_id not in seen_ids:
            seen_ids.add(chain.track_id)
            deduped_chains.append(chain)
    top_chains = deduped_chains[:13]

    # Step 6: Create TrackBlocks + SubBlocks for top 13 (Fast batch without lazy loading)
    if top_chains:
        track_ids = [c.track_id for c in top_chains]
        top_tracks_list = session.query(Track).filter(Track.id.in_(track_ids)).all()
        top_tracks_map = {t.id: t for t in top_tracks_list}
        user_ids = {t.user_id for t in top_tracks_list if t.user_id}
        user_map = {
            u.id: u.username
            for u in session.query(User.id, User.username).filter(User.id.in_(user_ids)).all()
        } if user_ids else {}
        batch_progressions = batch_compute_progression_json(session, top_tracks_list)

        genesis_conf_hash = getattr(genesis_block, "confirmation_hash", None) or "0" * 64
        genesis_prev_hash = genesis_block.block_hash

        for rank, chain in enumerate(top_chains, start=1):
            track = top_tracks_map.get(chain.track_id)
            if not track:
                continue

            progression_json = batch_progressions.get(track.id, {})
            block_time = datetime.now(timezone.utc)
            block_data_str = json.dumps(progression_json, sort_keys=True)
            block_hash = hashlib.sha256(
                (str(genesis_prev_hash) + block_data_str + block_time.isoformat() + str(track.id)).encode()
            ).hexdigest()

            artistname = track.artistname or user_map.get(track.user_id, "Unknown")

            # TrackBlock
            new_block = TrackBlock(
                previous_hash=genesis_prev_hash,
                block_hash=block_hash,
                nonce=track.id,
                timestamp=track.uploaded_at or block_time,
                is_genesis=False,
                track_id=track.id,
                title=track.title,
                genre=track.genre,
                artistname=artistname,
                listenings=progression_json.get("listenings", 0),
                playtime=progression_json.get("playtime", 0),
                like_count=progression_json.get("likes", 0),
                boost_count=progression_json.get("boosts", 0),
                track_followers_count=progression_json.get("follows", 0),
                downloads_count=progression_json.get("downloads", 0),
                comment_count=progression_json.get("comments", 0),
                mccc=progression_json.get("mccc", 0.0),
                fuel=progression_json.get("fuel", 0.0),
                gas=progression_json.get("gas", 0.0),
                roi=progression_json.get("roi", 0.0),
                progression_json=json.dumps(progression_json),
                type="snapshot",
                previous_confirmation_hash=genesis_conf_hash,
            )
            session.add(new_block)
            session.flush()

            # TrackSubBlock (all subblocks were wiped in Step 1, so initial previous_hash is zeros)
            subblock = TrackSubBlock(
                block_id=new_block.id,
                track_id=track.id,
                title=track.title,
                genre=track.genre,
                artistname=artistname,
                rank=rank,
                listenings=progression_json.get("listenings", 0),
                playtime=progression_json.get("playtime", 0),
                likes=progression_json.get("likes", 0),
                boosts=progression_json.get("boosts", 0),
                track_follows=progression_json.get("follows", 0),
                downloads=progression_json.get("downloads", 0),
                comments=progression_json.get("comments", 0),
                mccc=progression_json.get("mccc", 0.0),
                fuel=progression_json.get("fuel", 0.0),
                gas=progression_json.get("gas", 0.0),
                roi=progression_json.get("roi", 0.0),
                attraction_score=progression_json.get("attraction_score", 0.0),
                timestamp=block_time,
                previous_hash="0" * 64,
            )
            session.add(subblock)

    session.commit()
    print("✔ Genesis block (first track) + top 13 subblocks created successfully.")


def get_effective_user():
    """Get the effective user for interactions (acting_as MusicChain or current_user)."""
    from flask import session
    from flask_login import current_user

    acting_as = session.get('acting_as') or {}
    if acting_as.get('acting_as_user_id') == 3:
        from blockchain_models import User
        musicchain_user = User.query.get(3)
        if musicchain_user:
            return musicchain_user
    return current_user


def enforce_min_resources_or_abort(user, min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    from flask import jsonify

    errors = []
    user_fuel = user.fuel_balance or 0
    user_gas = user.gas_balance or 0
    user_mccc = user.mccc_balance or 0

    if user_fuel < min_fuel:
        errors.append("⛽ Not enough FUEL. Try boosting, commenting, or trading.")
    if user_gas < min_gas:
        errors.append("🛢️ Low GAS. Play more tracks, or get some from trades.")
    if user_mccc < min_mccc:
        errors.append("💰 Low MCCC. Mine more by being active.")

    if errors:
        return jsonify({
            'error': '🛑 Resource limit reached',
            'mccc_balance': round(user_mccc, 8),
            'fuel_balance': round(user_fuel, 8),
            'gas_balance': round(user_gas, 8),
            'messages': errors
        }), 403

    return None


def enforce_min_resources_or_abort_playtime(user, min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    """Special resource check for playtime that allows MusicChain balance usage"""
    errors = []
    
    # Check if user appears to be deleted (very low balances) and allow musicchain balance usage
    user_fuel = user.fuel_balance or 0
    user_gas = user.gas_balance or 0
    user_mccc = user.mccc_balance or 0
    
    # Consider user as "deleted/limited" if all personal balances are below threshold
    is_limited_user = (user_fuel < 0.1 and user_gas < 0.1 and user_mccc < 0.1)
    
    if is_limited_user:
        # For limited/deleted users, check musicchain balances instead
        try:
            from blockchain_models import MusicChain
            musicchain = MusicChain.query.first()
            if musicchain:
                mc_fuel = getattr(musicchain, 'musicchain_balance_fuel', 0) or 0
                mc_gas = getattr(musicchain, 'musicchain_balance_gas', 0) or 0
                mc_mccc = getattr(musicchain, 'musicchain_balance_mccc', 0) or 0
                
                # Allow musicchain balance to cover the requirements
                if (mc_fuel + user_fuel) < min_fuel:
                    errors.append("⛽ Not enough FUEL in MusicChain treasury for playtime.")
                if (mc_gas + user_gas) < min_gas:
                    errors.append("🛢️ Low GAS in MusicChain treasury for playtime.")
                if (mc_mccc + user_mccc) < min_mccc:
                    errors.append("💰 Low MCCC in MusicChain treasury for playtime.")
            else:
                # No musicchain record, fall back to normal check
                if user_fuel < min_fuel:
                    errors.append("⛽ Not enough FUEL for playtime. Try boosting, commenting, or trading.")
                if user_gas < min_gas:
                    errors.append("🛢️ Low GAS for playtime. Play more tracks, or get some from trades.")
                if user_mccc < min_mccc:
                    errors.append("💰 Low MCCC for playtime. Mine more by being active.")
        except Exception as e:
            # Error checking musicchain, fall back to normal check
            if user_fuel < min_fuel:
                errors.append("⛽ Not enough FUEL for playtime. Try boosting, commenting, or trading.")
            if user_gas < min_gas:
                errors.append("🛢️ Low GAS for playtime. Play more tracks, or get some from trades.")
            if user_mccc < min_mccc:
                errors.append("💰 Low MCCC for playtime. Mine more by being active.")
    else:
        # Normal users - check personal balances only
        if user_fuel < min_fuel:
            errors.append("⛽ Not enough FUEL for playtime. Try boosting, commenting, or trading.")
        if user_gas < min_gas:
            errors.append("🛢️ Low GAS for playtime. Play more tracks, or get some from trades.")
        if user_mccc < min_mccc:
            errors.append("💰 Low MCCC for playtime. Mine more by being active.")

    if errors:
        from flask import jsonify
        return jsonify({
            'error': '🛑 Resource limit reached for playtime',
            'mccc_balance': round(user_mccc, 8),
            'fuel_balance': round(user_fuel, 8),
            'gas_balance': round(user_gas, 8),
            'messages': errors
        }), 403

    return None  # All good


def requires_min_resources(min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            effective_user = get_effective_user()
            response = enforce_min_resources_or_abort(
                effective_user,
                min_mccc=min_mccc,
                min_fuel=min_fuel,
                min_gas=min_gas
            )
            if response:
                return response
            return f(*args, **kwargs)
        return wrapper
    return decorator


def get_resource_messages(user, min_mccc, min_fuel, min_gas):
    messages = []
    if (user.fuel_balance or 0) < min_fuel:
        messages.append("⛽ Not enough FUEL. Try boosting, commenting, or trading.")
    if (user.gas_balance or 0) < min_gas:
        messages.append("🛢️ Low GAS. Play more tracks, or get some from trades.")
    if (user.mccc_balance or 0) < min_mccc:
        messages.append("💰 Low MCCC. Mine more by being active.")
    return messages


# =============================================================================
# STREAM INTERACTION FUNCTIONS
# # Moved from app.py during refactoring - lines ~3990-4100
# =============================================================================
from routes.constants.constants import (
    STREAM_INTERACTION_ACTIONS,
    STREAM_INTERACTION_DEFAULT_ACTION,
    STREAM_INTERACTION_PRECISION,
    STREAM_INTERACTION_TOKENS,
)
from routes.helpers.helpers import safe_decimal


def get_stream_interaction_spec(action_key: Optional[str]):
    if not action_key:
        return STREAM_INTERACTION_ACTIONS[STREAM_INTERACTION_DEFAULT_ACTION]
    return STREAM_INTERACTION_ACTIONS.get(action_key.lower())


def quantize_stream_decimal(value: Decimal) -> Decimal:
    return value.quantize(STREAM_INTERACTION_PRECISION)


def adjust_stream_amount(amount: Decimal, resource: str, mults: dict) -> Decimal:
    if resource == "mccc":
        multiplier = Decimal(str(mults["mccc_gain"]))
    elif resource == "fuel":
        multiplier = Decimal(str(mults["fuel_gain"])) if amount >= 0 else Decimal(str(mults["fuel_cost"]))
    elif resource == "gas":
        multiplier = Decimal(str(mults["gas_gain"])) if amount >= 0 else Decimal(str(mults["gas_cost"]))
    else:
        multiplier = Decimal("1")
    return quantize_stream_decimal(amount * multiplier)


def calculate_stream_interaction_rewards(action_key: str, viewer, host):
    spec = get_stream_interaction_spec(action_key)
    if not spec:
        raise ValueError(f"Unsupported stream interaction action '{action_key}'")

    viewer_mults = split_mults(viewer)
    host_mults = split_mults(host)

    viewer_rewards = {}
    host_rewards = {}

    for token in STREAM_INTERACTION_TOKENS:
        viewer_base = spec["viewer"].get(token, Decimal("0"))
        host_base = spec["host"].get(token, Decimal("0"))

        viewer_rewards[token] = adjust_stream_amount(viewer_base, token, viewer_mults)
        host_rewards[token] = adjust_stream_amount(host_base, token, host_mults)

    chain_rewards = {
        token: quantize_stream_decimal(spec["chain"].get(token, Decimal("0")))
        for token in STREAM_INTERACTION_TOKENS
    }

    return {
        "action": action_key,
        "label": spec["label"],
        "icon": spec.get("icon"),
        "viewer": viewer_rewards,
        "host": host_rewards,
        "chain": chain_rewards,
        "points": spec.get("points", 0.0),
        "cooldown": spec.get("cooldown", 12),  # STREAM_INTERACTION_DEFAULT_COOLDOWN
        "description": spec.get("description", ""),
    }


def ensure_user_has_stream_capacity(user, deltas: dict) -> Tuple[bool, Optional[str]]:
    for token in STREAM_INTERACTION_TOKENS:
        delta = deltas.get(token, Decimal("0"))
        if delta < 0:  # Only check when user spends resources (negative delta)
            balance = Decimal(str(getattr(user, f"{token}_balance", 0) or 0))
            if balance + delta < Decimal("0"):
                return False, token
    return True, None


def add_stream_rewards_to_entity(entity, deltas: dict):
    for token in STREAM_INTERACTION_TOKENS:
        field = f"{token}_balance"
        current = Decimal(str(getattr(entity, field, 0) or 0))
        new_value = quantize_stream_decimal(current + deltas.get(token, Decimal("0")))
        setattr(entity, field, float(new_value))


def encode_stream_reward_map(reward_map: dict) -> dict:
    return {
        token: float(value)
        for token, value in reward_map.items()
    }


def build_stream_action_catalog():
    catalog = []
    for key, spec in STREAM_INTERACTION_ACTIONS.items():
        entry = {
            "key": key,
            "label": spec["label"],
            "icon": spec.get("icon"),
            "description": spec.get("description", ""),
            "cooldown": spec.get("cooldown", 12),  # STREAM_INTERACTION_DEFAULT_COOLDOWN
            "points": spec.get("points", 0.0),
            "viewer": {},
            "host": {},
            "chain": {},
        }
        for role in ("viewer", "host", "chain"):
            role_map = spec.get(role, {})
            entry[role] = {
                token: format_signed(safe_decimal(role_map.get(token, Decimal("0"))), precision=6)
                for token in STREAM_INTERACTION_TOKENS
            }
        catalog.append(entry)
    return catalog


# Streaming Platform Configuration Functions (moved from app.py)

def get_streaming_platform_config(platform_name: str) -> Optional[dict]:
    """Get streaming platform configuration by name"""
    from routes.constants.constants import STREAMING_PLATFORMS
    return STREAMING_PLATFORMS.get(platform_name.lower())


def validate_streaming_url(url: str) -> Tuple[bool, Optional[str], Optional[dict]]:
    """
    Validate a streaming URL and return platform info
    Returns: (is_valid, platform_name, platform_config)
    """
    if not url or not isinstance(url, str):
        return False, None, None
    
    url_lower = url.lower()
    from routes.constants.constants import STREAMING_PLATFORMS
    
    for platform_key, config in STREAMING_PLATFORMS.items():
        base_url = config["base_url"].lower()
        if base_url in url_lower:
            return True, platform_key, config
    
    return False, None, None


def get_scp_download_limit(user) -> int:
    """Get SCP download limit based on user tier"""
    from routes.constants.constants import SCP_STREAMING_CONFIG
    
    if hasattr(user, 'badge') and user.badge in ['gold', 'platinum', 'emerald', 'diamond', 'saphir']:
        return SCP_STREAMING_CONFIG["user_rate_limit"]["premium_tier"]
    return SCP_STREAMING_CONFIG["user_rate_limit"]["free_tier"]


def process_live_session_interaction(session_obj, viewer, action_key: str):
    from routes.constants.constants import (
        STREAM_INTERACTION_WINDOW_SECONDS, STREAM_INTERACTION_RATE_LIMIT,
        STREAM_INTERACTION_DEFAULT_COOLDOWN, STREAM_INTERACTION_TOKENS
    )
    from models import StreamInteraction, User, MusicChain
    from datetime import datetime, timedelta
    from decimal import Decimal
    from flask import current_app as app
    
    if not session_obj or not session_obj.is_active:
        return False, {"error": "This live session is not active anymore."}, 400

    if session_obj.host_id == viewer.id:
        return False, {"error": "Hosts cannot trigger SIA actions on their own live session."}, 403

    host_user = User.query.get(session_obj.host_id)
    from . import calculate_stream_interaction_rewards, ensure_user_has_stream_capacity
    from . import add_stream_rewards_to_entity, encode_stream_reward_map
    from . import add_musicchain_balance_safely, safe_decimal, safe_commit
    from . import log_track_event, store_pentablock, ensure_live_session_pentapool
    
    rewards = calculate_stream_interaction_rewards(action_key, viewer, host_user)
    ok, lacking_token = ensure_user_has_stream_capacity(viewer, rewards["viewer"])
    if not ok:
        token_name = (lacking_token or "").upper()
        return False, {"error": f"Not enough {token_name} available to interact."}, 400

    now = datetime.utcnow()
    window_start = now - timedelta(seconds=STREAM_INTERACTION_WINDOW_SECONDS)
    recent_count = StreamInteraction.query.filter(
        StreamInteraction.session_id == session_obj.id,
        StreamInteraction.user_id == viewer.id,
        StreamInteraction.timestamp >= window_start
    ).count()
    if recent_count >= STREAM_INTERACTION_RATE_LIMIT:
        return False, {"error": "Slow down a little – live session interactions are limited to keep things balanced."}, 429

    cooldown = rewards.get("cooldown", STREAM_INTERACTION_DEFAULT_COOLDOWN)
    last_action = (
        StreamInteraction.query.filter(
            StreamInteraction.session_id == session_obj.id,
            StreamInteraction.user_id == viewer.id,
            StreamInteraction.action == action_key
        )
        .order_by(StreamInteraction.timestamp.desc())
        .first()
    )
    if last_action:
        delta_seconds = (now - last_action.timestamp).total_seconds()
        if delta_seconds < cooldown:
            wait_for = int(max(1, cooldown - delta_seconds))
            return False, {"error": f"Cooldown active. Try again in {wait_for} seconds."}, 429

    prior_participation = StreamInteraction.query.filter(
        StreamInteraction.session_id == session_obj.id,
        StreamInteraction.user_id == viewer.id
    ).count()

    musicchain = MusicChain.query.first()
    if not musicchain:
        musicchain = MusicChain()
        db.session.add(musicchain)

    add_stream_rewards_to_entity(viewer, rewards["viewer"])
    add_stream_rewards_to_entity(host_user, rewards["host"])

    # Use safe balance addition for MusicChain tokens
    for token in STREAM_INTERACTION_TOKENS:
        amount = rewards["chain"].get(token, Decimal("0"))
        if amount > 0:
            success, msg, old_bal, new_bal = add_musicchain_balance_safely(token, float(amount))
            if not success:
                app.logger.error(f"Failed to add {token} to MusicChain: {msg}")
                continue
            app.logger.info(f"Stream reward: Added {amount} {token.upper()} to MusicChain: {old_bal} → {new_bal}")

    current_interaction = safe_decimal(musicchain.musicchain_interaction or 0.0)
    fuel_reward = safe_decimal(rewards["chain"].get("fuel", Decimal("0")))
    musicchain.musicchain_interaction = current_interaction + fuel_reward

    entry = StreamInteraction(
        session_id=session_obj.id,
        user_id=viewer.id,
        action=action_key,
        mccc_delta=float(rewards["host"]["mccc"]),
        fuel_delta=float(rewards["host"]["fuel"]),
        gas_delta=float(rewards["host"]["gas"]),
        points=float(rewards["points"]),
        metadata_json={
            "viewer": encode_stream_reward_map(rewards["viewer"]),
            "host": encode_stream_reward_map(rewards["host"]),
            "chain": encode_stream_reward_map(rewards["chain"]),
            "label": rewards["label"],
            "icon": rewards.get("icon"),
        },
        timestamp=now,
    )
    db.session.add(entry)

    if prior_participation == 0 and viewer.id != session_obj.host_id:
        session_obj.viewers_count = (session_obj.viewers_count or 0) + 1

    db.session.flush()

    encoded_rewards = {
        "viewer": encode_stream_reward_map(rewards["viewer"]),
        "host": encode_stream_reward_map(rewards["host"]),
        "chain": encode_stream_reward_map(rewards["chain"]),
    }
    total_reward_bundle = {
        token: float(
            rewards["viewer"].get(token, Decimal("0")) +
            rewards["host"].get(token, Decimal("0")) +
            rewards["chain"].get(token, Decimal("0"))
        )
        for token in ("mccc", "fuel", "gas")
    }
    sia_points = float(rewards.get("points", 0.0))

    pentapool_channel = ensure_live_session_pentapool()
    if isinstance(pentapool_channel, list):
        pentapool_channel.append({
            "type": "live_session_interaction",
            "interaction_id": entry.id,
            "session_id": session_obj.id,
            "user_id": viewer.id,
            "host_id": session_obj.host_id,
            "action": action_key,
            "sia_points": float(rewards.get("points", 0.0)),
            "points": float(rewards.get("points", 0.0)),
            "rewards": encoded_rewards,
            "metadata": {
                "label": rewards.get("label"),
                "icon": rewards.get("icon"),
            },
            "timestamp": entry.timestamp.isoformat(),
        })

    safe_commit(db.session)

    # FIX: Create blockchain block for SIA interaction
    try:
        from live_session_blockchain import create_sia_interaction_block
        # Prepare resource deltas for blockchain block
        viewer_resource_deltas = {
            'mccc': rewards['viewer'].get('mccc', Decimal('0')),
            'fuel': rewards['viewer'].get('fuel', Decimal('0')),
            'gas': rewards['viewer'].get('gas', Decimal('0'))
        }
        host_resource_deltas = {
            'mccc': rewards['host'].get('mccc', Decimal('0')),
            'fuel': rewards['host'].get('fuel', Decimal('0')),
            'gas': rewards['host'].get('gas', Decimal('0'))
        }
        
        # Create blockchain block for this SIA interaction
        sia_block = create_sia_interaction_block(
            session_id=session_obj.id,
            user_id=viewer.id,
            interaction_type=action_key,
            resource_deltas=viewer_resource_deltas,
            host_deltas=host_resource_deltas,
            points=float(rewards.get('points', 0.0)),
            emoji=rewards.get('icon', '🎛️')
        )
        
        if sia_block:
            app.logger.info(f"✅ Created blockchain block for SIA interaction {entry.id}")
        else:
            app.logger.warning(f"⚠️ Failed to create blockchain block for SIA interaction {entry.id}")
    except Exception as e:
        app.logger.error(f"❌ Error creating blockchain block for SIA interaction: {e}")

    try:
        store_pentablock({
            "pentablock_type": "LIVE_SESSION_INTERACTION",
            "source_user": viewer.id,
            "session_id": session_obj.id,
            "host_id": session_obj.host_id,
            "interaction_id": entry.id,
            "action": action_key,
            "points": sia_points,
            "sia_points": sia_points,
            "mccc": total_reward_bundle["mccc"],
            "fuel": total_reward_bundle["fuel"],
            "gas": total_reward_bundle["gas"],
            "totals": total_reward_bundle,
            "rewards": encoded_rewards,
            "emoji": rewards.get("icon") or "🎛️",
            "chain_user_id": getattr(musicchain, "id", None),
        })
    except Exception as pentablock_exc:
        app.logger.exception("⚠️ Failed to store live session interaction pentablock: %s", pentablock_exc)

    log_track_event(
        "live_session.interaction",
        session_id=session_obj.id,
        user_id=viewer.id,
        action=action_key,
        points=float(rewards["points"])
    )

    payload = {
        "interaction_id": entry.id,
        "session_id": session_obj.id,
        "action": action_key,
        "label": rewards["label"],
        "icon": rewards.get("icon"),
        "points": float(rewards["points"]),
        "cooldown": cooldown,
        "viewer_balances": {
            token: float(getattr(viewer, f"{token}_balance") or 0)
            for token in STREAM_INTERACTION_TOKENS
        },
        "host_balances": {
            token: float(getattr(host_user, f"{token}_balance") or 0)
            for token in STREAM_INTERACTION_TOKENS
        },
        "rewards": {
            "viewer": encode_stream_reward_map(rewards["viewer"]),
            "host": encode_stream_reward_map(rewards["host"]),
            "chain": encode_stream_reward_map(rewards["chain"]),
        },
        "viewers_count": session_obj.viewers_count or 0,
        "timestamp": entry.timestamp.isoformat(),
    }
    
    # Broadcast SIA to all clients in the session
    try:
        from flask_socketio import emit
        emit('sia-received', {
            'session_id': session_obj.id,
            'user': viewer.username,
            'action': action_key,
            'label': rewards["label"],
            'icon': rewards.get("icon"),
            'points': float(rewards["points"]),
            'amount': total_reward_bundle.get("mccc", 0),
            'timestamp': entry.timestamp.isoformat()
        }, room=f'session_{session_obj.id}', namespace='/live-session')
        
        print(f"📡 Broadcasted SIA: {viewer.username} sent {action_key} to session {session_obj.id}")
    except Exception as e:
        app.logger.error(f"Failed to broadcast SIA: {e}")
    
    return True, payload, 200

# ==============================================================
# 📊 Metric Collection Helper Functions
# ==============================================================

def get_active_listeners_count():
    """Get current count of active listeners"""
    try:
        return db.session.query(LiveSession).filter(LiveSession.is_active == True).count()
    except:
        return 0

def get_active_sessions_count():
    """Get current count of active sessions"""
    try:
        return db.session.query(UserSession).filter(UserSession.is_active == True).count()
    except:
        return 0

def get_active_tracks_count():
    """Get current count of active tracks"""
    try:
        # Count tracks with recent activity (last 5 minutes)
        five_minutes_ago = datetime.utcnow() - timedelta(minutes=5)
        return db.session.query(UserListening).filter(
            UserListening.timestamp >= five_minutes_ago
        ).distinct(UserListening.track_id).count()
    except:
        return 0

def get_global_mccc_flow_rate():
    """Get global McCC flow rate"""
    try:
        # Simple calculation based on recent transactions
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        total_mccc = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_hour_ago
        ).with_entities(func.sum(MusicChainLog.mccc_amount)).scalar() or 0
        return total_mccc / 60  # Per minute rate
    except:
        return 0

def get_user_mccc_flow_rate(user_id):
    """Get user's McCC flow rate"""
    try:
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        total_mccc = db.session.query(MusicChainLog).filter(
            MusicChainLog.user_id == user_id,
            MusicChainLog.timestamp >= one_hour_ago
        ).with_entities(func.sum(MusicChainLog.mccc_amount)).scalar() or 0
        return total_mccc / 60  # Per minute rate
    except:
        return 0

def get_user_fuel_flow_rate(user_id):
    """Get user's FUEL flow rate"""
    try:
        user = User.query.get(user_id)
        return user.fuel_balance or 0
    except:
        return 0

def get_user_gas_flow_rate(user_id):
    """Get user's GAS flow rate"""
    try:
        user = User.query.get(user_id)
        return user.gas_balance or 0
    except:
        return 0

def calculate_global_mccc_per_minute():
    """Calculate global MCCC generation rate per minute"""
    try:
        active_sessions = db.session.query(LiveSession).filter(LiveSession.is_active == True).all()
        total_mccc_rate = 0
        
        for session in active_sessions:
            user = db.session.query(User).get(session.user_id)
            if user:
                mults = split_mults(user)
                base_rate = 0.0000003521316  # Base MCCC per second
                user_rate = base_rate * mults['mccc_gain'] * 60  # Convert to per minute
                total_mccc_rate += user_rate
        
        return total_mccc_rate
    except:
        return 0

def get_user_mccc_flow_rate(user_id):
    """Get user's current MCCC flow rate"""
    try:
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000003521316  # Base MCCC per second
            return base_rate * mults['mccc_gain']
        return 0
    except:
        return 0

def get_user_fuel_flow_rate(user_id):
    """Get user's current fuel flow rate"""
    try:
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000000045313  # Base fuel per second
            return base_rate * mults['fuel_gain']
        return 0
    except:
        return 0

def get_user_gas_flow_rate(user_id):
    """Get user's current gas flow rate"""
    try:
        user = db.session.query(User).get(user_id)
        if user:
            mults = split_mults(user)
            base_rate = 0.0000003  # Base gas per second
            return base_rate * mults['gas_gain']
        return 0
    except:
        return 0


def get_user_blockchain_stats(user_id):
    """Get comprehensive blockchain stats for user"""
    try:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get today's blockchain transactions
        blockchain_stats = {
            'total_transactions': 0,
            'listen_transactions': 0,
            'interaction_transactions': 0,
            'resource_transactions': 0,
            'mccc_earned': 0,
            'fuel_earned': 0,
            'gas_earned': 0,
            'itc_earned': 0,
            'blocks_mined': 0,
            'last_transaction': None,
            'transaction_rate_per_hour': 0
        }
        
        # Query blockchain logs for today
        logs = db.session.query(LogEntry)\
            .filter(LogEntry.timestamp >= today_start)\
            .filter(LogEntry.user_id == user_id)\
            .all()
        
        # Count different transaction types
        for log in logs:
            blockchain_stats['total_transactions'] += 1
            
            if 'listen' in log.message.lower():
                blockchain_stats['listen_transactions'] += 1
                # Extract resource amounts from log data if available
                try:
                    if hasattr(log, 'data') and log.data:
                        data = json.loads(log.data) if isinstance(log.data, str) else log.data
                        if 'mccc_delta' in data:
                            blockchain_stats['mccc_earned'] += float(data['mccc_delta'] or 0)
                        if 'fuel_delta' in data:
                            blockchain_stats['fuel_earned'] += float(data['fuel_delta'] or 0)
                        if 'gas_delta' in data:
                            blockchain_stats['gas_earned'] += float(data['gas_delta'] or 0)
                except:
                    pass
                    
            elif 'interaction' in log.message.lower():
                blockchain_stats['interaction_transactions'] += 1
                
            elif 'resource' in log.message.lower():
                blockchain_stats['resource_transactions'] += 1
            
            blockchain_stats['last_transaction'] = log.timestamp.isoformat() if logs else None
        
        # Calculate transaction rate per hour
        hours_elapsed = (now - today_start).total_seconds() / 3600
        if hours_elapsed > 0:
            blockchain_stats['transaction_rate_per_hour'] = blockchain_stats['total_transactions'] / hours_elapsed
        
        # Get blocks mined (from existing blockchain system)
        try:
            from blockchain_instance import blockchain
            # Query actual blockchain for blocks mined today
            blockchain_stats['blocks_mined'] = len(blockchain.chain) if hasattr(blockchain, 'chain') else 0
        except Exception as mining_error:
            app.logger.warning(f"Error fetching blockchain mining stats: {mining_error}")
            blockchain_stats['blocks_mined'] = 0
        
        return blockchain_stats
        
    except Exception as e:
        app.logger.error(f"Error fetching user blockchain stats: {str(e)}")
        return {
            'total_transactions': 0,
            'listen_transactions': 0,
            'interaction_transactions': 0,
            'resource_transactions': 0,
            'mccc_earned': 0,
            'fuel_earned': 0,
            'gas_earned': 0,
            'itc_earned': 0,
            'blocks_mined': 0,
            'last_transaction': None,
            'transaction_rate_per_hour': 0
        }


def get_user_stats_from_models(user_id):
    """Get comprehensive user stats from database models"""
    try:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get user's track stats
        user_tracks = db.session.query(Track).filter(Track.user_id == user_id).all()
        
        # Get user's listening stats
        user_listenings = db.session.query(UserListening).filter(UserListening.user_id == user_id).all()
        
        # Get user's interaction stats
        user_interactions = db.session.query(TInteraction).join(Track, TInteraction.track_id == Track.id)\
            .filter(Track.user_id == user_id).all()
        
        # Get user's playlist stats
        user_playlists = db.session.query(Playlist).filter(Playlist.user_id == user_id).all()
        
        # Get user's balance stats
        user = db.session.query(User).get(user_id)
        
        # Calculate comprehensive stats
        stats = {
            'track_stats': {
                'total_tracks': len(user_tracks),
                'published_tracks': len([t for t in user_tracks if not t.is_deleted]),
                'total_listens': sum(ul.listenings or 0 for ul in user_listenings),
                'total_playtime': sum(ul.playtime or 0 for ul in user_listenings),
                'average_playtime_per_track': sum(ul.playtime or 0 for ul in user_listenings) / len(user_tracks) if user_tracks else 0,
            },
            'interaction_stats': {
                'total_interactions': len(user_interactions),
                'likes': len([i for i in user_interactions if i.interaction_type == 'like']),
                'boosts': len([i for i in user_interactions if i.interaction_type == 'boost']),
                'downloads': len([i for i in user_interactions if i.interaction_type == 'download']),
                'comments': len([i for i in user_interactions if i.interaction_type == 'comment']),
                'interaction_rate_per_hour': len(user_interactions) / 24 if user_interactions else 0,  # Daily rate
            },
            'playlist_stats': {
                'total_playlists': len(user_playlists),
                'total_playlist_likes': sum(p.likes or 0 for p in user_playlists),
                'total_playlist_follows': sum(p.follows or 0 for p in user_playlists),
                'total_playlist_favourites': sum(p.favourites or 0 for p in user_playlists),
                'total_playlist_boosts': sum(p.boosts or 0 for p in user_playlists),
            },
            'balance_stats': {
                'current_mccc': float(user.mccc_balance or 0) if user else 0,
                'current_fuel': float(user.fuel_balance or 0) if user else 0,
                'current_gas': float(user.gas_balance or 0) if user else 0,
                'current_itc': float(user.itc_balance or 0) if user else 0,
                'total_mccc_earned': 0,  # Would calculate from transaction history
                'total_fuel_earned': 0,
                'total_gas_earned': 0,
                'total_itc_earned': 0,
            },
            'engagement_stats': {
                'followers': len(db.session.query(UserFollower).filter(UserFollower.followed_id == user_id).all()),
                'following': len(db.session.query(UserFollower).filter(UserFollower.follower_id == user_id).all()),
                'track_followers': len(db.session.query(TrackFollower).filter(TrackFollower.track_id.in_([t.id for t in user_tracks])).all()),
                'profile_views': 0,  # Would need to implement profile view tracking
            },
            'tier_stats': {
                'current_tier': resolve_tier(user) if user else 'None',
                'tier_multiplier': split_mults(user)['mccc_gain'] if user else 1.0,
                'next_tier_progress': 0,  # Would calculate based on tier requirements
            }
        }
        
        return stats
        
    except Exception as e:
        app.logger.error(f"Error fetching user stats from models: {str(e)}")
        return {
            'track_stats': {'total_tracks': 0, 'published_tracks': 0, 'total_listens': 0, 'total_playtime': 0, 'average_playtime_per_track': 0},
            'interaction_stats': {'total_interactions': 0, 'likes': 0, 'boosts': 0, 'downloads': 0, 'comments': 0, 'interaction_rate_per_hour': 0},
            'playlist_stats': {'total_playlists': 0, 'total_playlist_likes': 0, 'total_playlist_follows': 0, 'total_playlist_favourites': 0, 'total_playlist_boosts': 0},
            'balance_stats': {'current_mccc': 0, 'current_fuel': 0, 'current_gas': 0, 'current_itc': 0, 'total_mccc_earned': 0, 'total_fuel_earned': 0, 'total_gas_earned': 0, 'total_itc_earned': 0},
            'engagement_stats': {'followers': 0, 'following': 0, 'track_followers': 0, 'profile_views': 0},
            'tier_stats': {'current_tier': 'None', 'tier_multiplier': 1.0, 'next_tier_progress': 0}
        }


def get_global_blockchain_stats():
    """Get comprehensive global blockchain stats"""
    try:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get today's blockchain transactions
        global_blockchain_stats = {
            'total_transactions': 0,
            'listen_transactions': 0,
            'interaction_transactions': 0,
            'resource_transactions': 0,
            'mccc_generated': 0,
            'fuel_generated': 0,
            'gas_generated': 0,
            'itc_generated': 0,
            'blocks_mined': 0,
            'last_transaction': None,
            'transaction_rate_per_hour': 0,
            'total_users': 0,
            'active_users_today': 0,
            'total_tracks': 0,
            'total_playlists': 0,
        }
        
        # Query blockchain logs for today
        logs = db.session.query(LogEntry)\
            .filter(LogEntry.timestamp >= today_start)\
            .all()
        
        # Count different transaction types
        for log in logs:
            global_blockchain_stats['total_transactions'] += 1
            
            if 'listen' in log.message.lower():
                global_blockchain_stats['listen_transactions'] += 1
                # Extract resource amounts from log data if available
                try:
                    if hasattr(log, 'data') and log.data:
                        data = json.loads(log.data) if isinstance(log.data, str) else log.data
                        if 'mccc_delta' in data:
                            global_blockchain_stats['mccc_generated'] += float(data['mccc_delta'] or 0)
                        if 'fuel_delta' in data:
                            global_blockchain_stats['fuel_generated'] += float(data['fuel_delta'] or 0)
                        if 'gas_delta' in data:
                            global_blockchain_stats['gas_generated'] += float(data['gas_delta'] or 0)
                except:
                    pass
                    
            elif 'interaction' in log.message.lower():
                global_blockchain_stats['interaction_transactions'] += 1
                
            elif 'resource' in log.message.lower():
                global_blockchain_stats['resource_transactions'] += 1
            
            global_blockchain_stats['last_transaction'] = log.timestamp.isoformat() if logs else None
        
        # Calculate transaction rate per hour
        hours_elapsed = (now - today_start).total_seconds() / 3600
        if hours_elapsed > 0:
            global_blockchain_stats['transaction_rate_per_hour'] = global_blockchain_stats['total_transactions'] / hours_elapsed
        
        # Get global model stats
        global_blockchain_stats['total_users'] = db.session.query(User).count()
        global_blockchain_stats['active_users_today'] = len(set(log.user_id for log in logs if log.user_id))
        global_blockchain_stats['total_tracks'] = db.session.query(Track).count()
        global_blockchain_stats['total_playlists'] = db.session.query(Playlist).count()
        
        # Get blocks mined (from existing blockchain system)
        try:
            from blockchain_instance import blockchain
            # Query actual blockchain for total blocks mined
            global_blockchain_stats['blocks_mined'] = len(blockchain.chain) if hasattr(blockchain, 'chain') else 0
        except Exception as mining_error:
            app.logger.warning(f"Error fetching global blockchain mining stats: {mining_error}")
            global_blockchain_stats['blocks_mined'] = 0
        
        return global_blockchain_stats
        
    except Exception as e:
        app.logger.error(f"Error fetching global blockchain stats: {str(e)}")
        return {
            'total_transactions': 0,
            'listen_transactions': 0,
            'interaction_transactions': 0,
            'resource_transactions': 0,
            'mccc_generated': 0,
            'fuel_generated': 0,
            'gas_generated': 0,
            'itc_generated': 0,
            'blocks_mined': 0,
            'last_transaction': None,
            'transaction_rate_per_hour': 0,
            'total_users': 0,
            'active_users_today': 0,
            'total_tracks': 0,
            'total_playlists': 0,
        }


def get_global_model_stats():
    """Get comprehensive global model stats"""
    try:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get global stats from database models
        global_stats = {
            'user_stats': {
                'total_users': db.session.query(User).count(),
                'active_users_today': 0,
                'new_users_today': 0,
                'verified_users': db.session.query(User).filter(User.is_verified == True).count(),
                'premium_users': 0,  # Would need to implement premium tier system
            },
            'track_stats': {
                'total_tracks': db.session.query(Track).count(),
                'published_tracks': db.session.query(Track).filter(Track.is_deleted == False).count(),
                'total_listens_today': 0,
                'total_playtime_today': 0,
                'new_tracks_today': 0,
            },
            'interaction_stats': {
                'total_interactions_today': 0,
                'total_likes_today': 0,
                'total_boosts_today': 0,
                'total_downloads_today': 0,
                'total_comments_today': 0,
            },
            'playlist_stats': {
                'total_playlists': db.session.query(Playlist).count(),
                'public_playlists': db.session.query(Playlist).filter(Playlist.is_public == True).count(),
                'total_playlist_likes_today': 0,
                'total_playlist_follows_today': 0,
            },
            'session_stats': {
                'active_sessions': 0,
                'total_sessions_today': 0,
                'average_session_duration': 0,
                'total_listening_time_today': 0,
            },
            'resource_stats': {
                'total_mccc_in_circulation': 0,
                'total_fuel_in_circulation': 0,
                'total_gas_in_circulation': 0,
                'total_itc_in_circulation': 0,
                'mccc_generated_today': 0,
                'fuel_generated_today': 0,
                'gas_generated_today': 0,
                'itc_generated_today': 0,
            }
        }
        
        # Get today's activity stats
        today_listenings = db.session.query(UserListening).filter(UserListening.listened_at >= today_start).all()
        today_interactions = db.session.query(TInteraction).filter(TInteraction.timestamp >= today_start).all()
        today_sessions = db.session.query(LiveSession).filter(LiveSession.start_time >= today_start).all()
        today_users = db.session.query(User).filter(User.created_at >= today_start).all()
        
        # Calculate today's stats
        global_stats['user_stats']['active_users_today'] = len(set(ul.user_id for ul in today_listenings))
        global_stats['user_stats']['new_users_today'] = len(today_users)
        
        global_stats['track_stats']['total_listens_today'] = sum(ul.listenings or 0 for ul in today_listenings)
        global_stats['track_stats']['total_playtime_today'] = sum(ul.playtime or 0 for ul in today_listenings)
        global_stats['track_stats']['new_tracks_today'] = db.session.query(Track).filter(Track.uploaded_at >= today_start).count()
        
        global_stats['interaction_stats']['total_interactions_today'] = len(today_interactions)
        global_stats['interaction_stats']['total_likes_today'] = len([i for i in today_interactions if i.interaction_type == 'like'])
        global_stats['interaction_stats']['total_boosts_today'] = len([i for i in today_interactions if i.interaction_type == 'boost'])
        global_stats['interaction_stats']['total_downloads_today'] = len([i for i in today_interactions if i.interaction_type == 'download'])
        global_stats['interaction_stats']['total_comments_today'] = len([i for i in today_interactions if i.interaction_type == 'comment'])
        
        global_stats['session_stats']['active_sessions'] = db.session.query(LiveSession).filter(LiveSession.is_active == True).count()
        global_stats['session_stats']['total_sessions_today'] = len(today_sessions)
        global_stats['session_stats']['average_session_duration'] = sum((s.updated_at - s.created_at).total_seconds() for s in today_sessions) / len(today_sessions) if today_sessions else 0
        global_stats['session_stats']['total_listening_time_today'] = sum(ul.playtime or 0 for ul in today_listenings)
        
        # Calculate resource circulation (sum of all user balances)
        users = db.session.query(User).all()
        global_stats['resource_stats']['total_mccc_in_circulation'] = sum(float(u.mccc_balance or 0) for u in users)
        global_stats['resource_stats']['total_fuel_in_circulation'] = sum(float(u.fuel_balance or 0) for u in users)
        global_stats['resource_stats']['total_gas_in_circulation'] = sum(float(u.gas_balance or 0) for u in users)
        global_stats['resource_stats']['total_itc_in_circulation'] = sum(float(u.itc_balance or 0) for u in users)
        
        # Get today's resource generation from blockchain logs
        today_logs = db.session.query(LogEntry).filter(LogEntry.timestamp >= today_start).all()
        for log in today_logs:
            try:
                if hasattr(log, 'data') and log.data:
                    data = json.loads(log.data) if isinstance(log.data, str) else log.data
                    if 'mccc_delta' in data and float(data['mccc_delta'] or 0) > 0:
                        global_stats['resource_stats']['mccc_generated_today'] += float(data['mccc_delta'] or 0)
                    if 'fuel_delta' in data and float(data['fuel_delta'] or 0) > 0:
                        global_stats['resource_stats']['fuel_generated_today'] += float(data['fuel_delta'] or 0)
                    if 'gas_delta' in data and float(data['gas_delta'] or 0) > 0:
                        global_stats['resource_stats']['gas_generated_today'] += float(data['gas_delta'] or 0)
                    if 'itc_delta' in data and float(data['itc_delta'] or 0) > 0:
                        global_stats['resource_stats']['itc_generated_today'] += float(data['itc_delta'] or 0)
            except:
                pass
        
        return global_stats
        
    except Exception as e:
        app.logger.error(f"Error fetching global model stats: {str(e)}")
        return {
            'user_stats': {'total_users': 0, 'active_users_today': 0, 'new_users_today': 0, 'verified_users': 0, 'premium_users': 0},
            'track_stats': {'total_tracks': 0, 'published_tracks': 0, 'total_listens_today': 0, 'total_playtime_today': 0, 'new_tracks_today': 0},
            'interaction_stats': {'total_interactions_today': 0, 'total_likes_today': 0, 'total_boosts_today': 0, 'total_downloads_today': 0, 'total_comments_today': 0},
            'playlist_stats': {'total_playlists': 0, 'public_playlists': 0, 'total_playlist_likes_today': 0, 'total_playlist_follows_today': 0},
            'session_stats': {'active_sessions': 0, 'total_sessions_today': 0, 'average_session_duration': 0, 'total_listening_time_today': 0},
            'resource_stats': {'total_mccc_in_circulation': 0, 'total_fuel_in_circulation': 0, 'total_gas_in_circulation': 0, 'total_itc_in_circulation': 0, 'mccc_generated_today': 0, 'fuel_generated_today': 0, 'gas_generated_today': 0, 'itc_generated_today': 0}
        }

# ==============================================================
# 📊 Live Metrics - Real-time Tracking with Blockchain Validation
# ==============================================================

# Scheduler tasks will be defined in the main initialization section

def get_blockchain_metrics_for_validation(user_id=None):
    """Get blockchain metrics for validation - ME3R hybrid approach"""
    try:
        from blockchain_instance import blockchain
        from mining import get_pentapool_activity_status
        
        metrics = {}
        
        # Get global blockchain metrics
        if hasattr(blockchain, 'chain') and blockchain.chain:
            # Calculate from recent blocks (last hour)
            one_hour_ago = datetime.utcnow() - timedelta(hours=1)
            recent_blocks = [b for b in blockchain.chain[-10:] 
                          if hasattr(b, 'timestamp') and b.timestamp 
                          and b.timestamp >= one_hour_ago]
            
            if recent_blocks:
                total_mccc = sum(
                    sum(tx.get('mccc_amount', 0) for tx in getattr(block, 'transactions', []))
                    for block in recent_blocks
                )
                metrics['global_mccc_per_min'] = total_mccc / 60  # Per minute rate
            else:
                metrics['global_mccc_per_min'] = 0
        
        # Get user-specific metrics from pentapool
        if user_id:
            pentapool_status = get_pentapool_activity_status()
            
            # Calculate user's contribution to each pool
            metrics['user_mccc_flow'] = calculate_user_mccc_from_pentapool(user_id, pentapool_status)
            metrics['user_fuel_flow'] = calculate_user_fuel_from_pentapool(user_id, pentapool_status)
            metrics['user_gas_flow'] = calculate_user_gas_from_pentapool(user_id, pentapool_status)
        
        return metrics
        
    except Exception as e:
        app.logger.error(f"Error getting blockchain metrics for validation: {e}")
        return {}


def calculate_user_mccc_from_pentapool(user_id, pentapool_status):
    """Calculate user's McCC flow from pentapool contributions"""
    try:
        # This would analyze user's transactions in pentapool
        # For now, return estimated value based on activity
        user_listenings = UserListening.query.filter_by(user_id=user_id).count()
        user_interactions = PInteraction.query.filter_by(user_id=user_id).count()
        
        # Simple calculation - can be enhanced with actual pentapool analysis
        return (user_listenings * Decimal("0.1")) + (user_interactions * 0.2)
    except:
        return 0


def calculate_user_fuel_from_pentapool(user_id, pentapool_status):
    """Calculate user's FUEL flow from pentapool contributions"""
    try:
        user_interactions = PInteraction.query.filter_by(user_id=user_id).count()
        return user_interactions * 0.05
    except:
        return 0


def calculate_user_gas_from_pentapool(user_id, pentapool_status):
    """Calculate user's GAS flow from pentapool contributions"""
    try:
        user_generations = Generation.query.filter_by(user_id=user_id).count()
        return user_generations * 0.03
    except:
        return 0


def capture_metric_snapshot(user_id=None):
    """Capture current metrics as a per-second snapshot with blockchain validation"""
    try:
        # Get current timestamp
        now = datetime.now(timezone.utc)
        
        # Get real-time metrics from database
        active_listeners = get_active_listeners_count()
        current_sessions = get_active_sessions_count() 
        active_tracks = get_active_tracks_count()
        
        # Get blockchain metrics for validation
        blockchain_metrics = get_blockchain_metrics_for_validation(user_id)
        
        # Calculate resource flows from blockchain
        global_mccc_per_min = blockchain_metrics.get('global_mccc_per_min', 0)
        user_mccc_flow = blockchain_metrics.get('user_mccc_flow', 0)
        user_fuel_flow = blockchain_metrics.get('user_fuel_flow', 0)
        user_gas_flow = blockchain_metrics.get('user_gas_flow', 0)
        
        # If no user_id provided, calculate real aggregated metrics for dashboard
        if user_id is None:
            # Calculate real aggregated user metrics from recent activity
            from datetime import timedelta
            recent_time = datetime.now(timezone.utc) - timedelta(hours=1)
            
            # Get recent MusicChainLog entries for real user activity
            recent_logs = db.session.query(MusicChainLog).filter(
                MusicChainLog.timestamp >= recent_time
            ).all()
            
            # Calculate real aggregated user resource flows
            total_user_mccc = sum(log.mccc_delta or 0 for log in recent_logs if log.mccc_delta and log.mccc_delta > 0)
            total_user_fuel = sum(log.fuel_delta or 0 for log in recent_logs if log.fuel_delta)
            total_user_gas = sum(log.gas_delta or 0 for log in recent_logs if log.gas_delta)
            
            # Convert to per-minute rates
            user_mccc_flow = total_user_mccc / 60.0 if total_user_mccc > 0 else 0.0
            user_fuel_flow = total_user_fuel / 60.0 if total_user_fuel != 0 else 0.0
            user_gas_flow = total_user_gas / 60.0 if total_user_gas != 0 else 0.0
        
        user_net_resources = user_mccc_flow + user_fuel_flow + user_gas_flow
        
        # Calculate live interaction metrics (PIAs/TIAs)
        one_minute_ago = now - timedelta(minutes=1)
        
        # PIAs (PInteractions)
        live_interactions_per_min = db.session.query(PInteraction).filter(
            PInteraction.timestamp >= one_minute_ago
        ).count()
        
        # TIAs (TInteractions) 
        live_likes_per_min = db.session.query(TInteraction).filter(
            TInteraction.timestamp >= one_minute_ago,
            TInteraction.interaction_type == 'like'
        ).count()
        
        live_boosts_per_min = db.session.query(TInteraction).filter(
            TInteraction.timestamp >= one_minute_ago,
            TInteraction.interaction_type == 'boost'
        ).count()
        
        live_follows_per_min = db.session.query(TInteraction).filter(
            TInteraction.timestamp >= one_minute_ago,
            TInteraction.interaction_type == 'follow'
        ).count()
        
        # Track interactions from other tables
        live_downloads_per_min = db.session.query(TrackLikenings).filter(
            TrackLikenings.timestamp >= one_minute_ago,
            TrackLikenings.action == 'download'
        ).count()
        
        live_comments_per_min = db.session.query(UserComments).filter(
            UserComments.timestamp >= one_minute_ago
        ).count()
        
        # Playlist interactions - set to 0 for now since models aren't imported
        playlist_likes_per_min = 0  # TODO: Implement when PlaylistLikes model is available
        playlist_follows_per_min = 0  # TODO: Implement when playlist follows are tracked
        playlist_favourites_per_min = 0  # TODO: Implement when playlist favourites are tracked
        playlist_boosts_per_min = 0  # TODO: Implement when PlaylistBoosts model is available
        
        # System metrics - calculate real values
        # API calls - estimate from recent request logs
        api_calls_per_min = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_minute_ago,
            MusicChainLog.reason == 'api_call'
        ).count() or 0
        
        # DB queries - estimate from MusicChainLog activity
        db_queries_per_min = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_minute_ago
        ).count() or 0
        
        # Blockchain writes - count actual blockchain writes
        blockchain_writes_per_min = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_minute_ago,
            MusicChainLog.reason.in_([
                'burned_TInteraction_passive_resource',
                'burned_PInteraction_passive_resource', 
                'burned_listening_playtime_resource',
                'claim_reward_generation',
                'exchange'
            ])
        ).count() or 0
        
        # Resource updates - count resource balance changes
        resource_updates_per_min = db.session.query(MusicChainLog).filter(
            MusicChainLog.timestamp >= one_minute_ago,
            MusicChainLog.reason.in_([
                'claim_reward_generation',
                'exchange',
                'burned_exchange_fee'
            ])
        ).count() or 0
        
        # Ad metrics - calculate real values from database
        # Ad impressions - count recent ad views
        try:
            ad_impressions_per_min = db.session.query(func.count(AdvertisingView.id)).filter(
                AdvertisingView.timestamp >= one_minute_ago
            ).scalar() or 0
        except Exception:
            ad_impressions_per_min = 0
        
        # Ad clicks - count recent AIA exchanges (ad interactions)
        try:
            ad_clicks_per_min = db.session.query(AIAExchange).filter(
                AIAExchange.timestamp >= one_minute_ago
            ).count() or 0
        except Exception:
            ad_clicks_per_min = 0
        
        # Ad revenue - calculate from AIA exchanges mccc_gain
        try:
            ad_revenue_per_min = db.session.query(func.sum(AIAExchange.mccc_gain)).filter(
                AIAExchange.timestamp >= one_minute_ago
            ).scalar() or 0.0
        except Exception:
            ad_revenue_per_min = 0.0
        
        # Cross-validate and adjust if needed
        if user_id:
            # Compare real-time vs blockchain and use more accurate values
            real_time_mccc = get_user_mccc_flow_rate(user_id)
            blockchain_mccc = user_mccc_flow
            
            # Use blockchain value if it's more reliable, otherwise use real-time
            if abs(real_time_mccc - blockchain_mccc) > 0.1:  # Significant difference
                user_mccc_flow = blockchain_mccc  # Trust blockchain more
        
        # Create and save snapshot
        snapshot = MetricSnapshotSecond(
            timestamp=now,
            user_id=user_id,
            active_listeners=active_listeners,
            current_sessions=current_sessions,
            active_tracks=active_tracks,
            global_mccc_per_min=global_mccc_per_min,
            user_mccc_flow=user_mccc_flow,
            user_fuel_flow=user_fuel_flow,
            user_gas_flow=user_gas_flow,
            user_net_resources=user_net_resources,
            your_current_listeners=0,  # TODO: Calculate actual user-specific listeners
            your_mccc_per_min=user_mccc_flow if user_id else 0,
            your_gas_per_min=user_gas_flow if user_id else 0,
            your_fuel_per_min=user_fuel_flow if user_id else 0,
            live_interactions_per_min=live_interactions_per_min,
            live_likes_per_min=live_likes_per_min,
            live_boosts_per_min=live_boosts_per_min,
            live_follows_per_min=live_follows_per_min,
            live_downloads_per_min=live_downloads_per_min,
            live_comments_per_min=live_comments_per_min,
            playlist_likes_per_min=playlist_likes_per_min,
            playlist_follows_per_min=playlist_follows_per_min,
            playlist_favourites_per_min=playlist_favourites_per_min,
            playlist_boosts_per_min=playlist_boosts_per_min,
            system_interactions_per_min=live_interactions_per_min,  # Use same as interactions for now
            blockchain_writes_per_min=blockchain_writes_per_min,
            resource_updates_per_min=resource_updates_per_min,
            api_calls_per_min=api_calls_per_min,
            db_queries_per_min=db_queries_per_min,
            blockchain_writes_sys_per_min=blockchain_writes_per_min,  # Use same as writes for now
            resource_updates_sys_per_min=resource_updates_per_min,  # Use same as updates for now
            ad_clicks_per_min=ad_clicks_per_min,
            ad_impressions_per_min=ad_impressions_per_min,
            ad_revenue_per_min=ad_revenue_per_min,
            blockchain_fuel_per_min=user_fuel_flow,  # Use user fuel flow as blockchain fuel
            blockchain_gas_per_min=user_gas_flow,   # Use user gas flow as blockchain gas
            blockchain_interactions_per_min=blockchain_writes_per_min,  # Use blockchain writes as interactions
            blockchain_mccc_per_min=global_mccc_per_min,  # Use global mccc as blockchain mccc
            blockchain_validated=True,  # Mark as blockchain-validated
            validation_timestamp=now
        )
        
        db.session.add(snapshot)
        db.session.commit()
        
        return snapshot
        
    except Exception as e:
        app.logger.error(f"Error capturing metric snapshot: {str(e)}")
        db.session.rollback()
        return None

def get_blockchain_metrics_direct():
    """Fetch metrics directly from BlockModel and TransactionModel for maximum accuracy"""
    try:
        from datetime import timedelta
        recent_time = datetime.now(timezone.utc) - timedelta(minutes=1)
        
        # Get recent blocks from main blockchain
        recent_blocks = db.session.query(_BlockModel).filter(
            _BlockModel.timestamp >= recent_time
        ).all()
        
        # Get recent transactions from main blockchain
        recent_txs = db.session.query(TransactionModel).filter(
            TransactionModel.timestamp >= recent_time
        ).all()
        
        # Calculate blockchain-level metrics
        blockchain_interactions = 0
        blockchain_mccc_flow = 0.0
        blockchain_fuel_flow = 0.0
        blockchain_gas_flow = 0.0
        
        # Count interactions and resource flows from recent transactions
        for tx in recent_txs:
            # Count TIA interactions from transaction data
            if hasattr(tx, 'data') and tx.data:
                try:
                    tx_data = tx.data if isinstance(tx.data, dict) else {}
                    if isinstance(tx_data, str):
                        tx_data = json.loads(tx_data) if tx_data else {}
                    
                    # Count different interaction types
                    if tx_data.get('interaction_type') in ['like', 'boost', 'download', 'comment']:
                        blockchain_interactions += 1
                    
                    # Sum resource flows
                    blockchain_mccc_flow += float(tx_data.get('mccc_amount', 0) or 0)
                    blockchain_fuel_flow += float(tx_data.get('fuel_amount', 0) or 0) 
                    blockchain_gas_flow += float(tx_data.get('gas_amount', 0) or 0)
                    
                except (json.JSONDecodeError, TypeError):
                    # Skip malformed transaction data
                    continue
            else:
                # Fallback: use transaction amount fields if available
                if hasattr(tx, 'amount') and tx.amount:
                    blockchain_mccc_flow += float(tx.amount or 0)
                if hasattr(tx, 'fuel_amount') and tx.fuel_amount:
                    blockchain_fuel_flow += float(tx.fuel_amount or 0)
                if hasattr(tx, 'gas_amount') and tx.gas_amount:
                    blockchain_gas_flow += float(tx.gas_amount or 0)
        
        return {
            'blockchain_interactions_per_min': blockchain_interactions,
            'blockchain_mccc_per_min': blockchain_mccc_flow,
            'blockchain_fuel_per_min': blockchain_fuel_flow,
            'blockchain_gas_per_min': blockchain_gas_flow,
            'blockchain_tx_count': len(recent_txs),
            'blockchain_block_count': len(recent_blocks),
            'blockchain_validated': True
        }
        
    except Exception as e:
        app.logger.error(f"Error fetching blockchain metrics directly: {e}")
        return {
            'blockchain_interactions_per_min': 0,
            'blockchain_mccc_per_min': 0.0,
            'blockchain_fuel_per_min': 0.0,
            'blockchain_gas_per_min': 0.0,
            'blockchain_tx_count': 0,
            'blockchain_block_count': 0,
            'blockchain_validated': False
        }


def aggregate_seconds_to_minute(target_minute=None):
    """Aggregate 60 seconds of snapshots into 1 minute snapshot"""
    try:
        if target_minute is None:
            target_minute = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        
        # Get all snapshots within target minute
        start_time = target_minute
        end_time = target_minute + timedelta(minutes=1)
        
        snapshots = db.session.query(MetricSnapshotSecond).filter(
            MetricSnapshotSecond.timestamp >= start_time,
            MetricSnapshotSecond.timestamp < end_time
        ).all()
        
        if not snapshots:
            return None
        
        # Aggregate metrics (sum for counts, average for rates)
        aggregated = {
            'active_listeners': max(s.active_listeners for s in snapshots),
            'current_sessions': max(s.current_sessions for s in snapshots),
            'active_tracks': max(s.active_tracks for s in snapshots),
            'global_mccc_per_min': sum(s.global_mccc_per_min or 0 for s in snapshots),
            'user_mccc_flow': sum(s.user_mccc_flow or 0 for s in snapshots) / len(snapshots),
            'user_fuel_flow': sum(s.user_fuel_flow or 0 for s in snapshots) / len(snapshots),
            'user_gas_flow': sum(s.user_gas_flow or 0 for s in snapshots) / len(snapshots),
            'user_net_resources': sum(s.user_net_resources or 0 for s in snapshots) / len(snapshots),
        }
        
        # Get user_id from first snapshot (assuming same user for all)
        user_id = snapshots[0].user_id if snapshots else None
        
        # Create minute snapshot
        minute_snapshot = MetricSnapshotMinute(
            timestamp=target_minute,
            user_id=user_id,
            **aggregated
        )
        
        db.session.add(minute_snapshot)
        db.session.commit()
        
        return minute_snapshot
        
    except Exception as e:
        app.logger.error(f"Error aggregating seconds to minute: {str(e)}")
        db.session.rollback()
        return None


def aggregate_minutes_to_hour(target_hour=None):
    """Aggregate 60 minutes of snapshots into 1 hour snapshot"""
    try:
        if target_hour is None:
            target_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        
        # Get all snapshots within target hour
        start_time = target_hour
        end_time = target_hour + timedelta(hours=1)
        
        snapshots = db.session.query(MetricSnapshotMinute).filter(
            MetricSnapshotMinute.timestamp >= start_time,
            MetricSnapshotMinute.timestamp < end_time
        ).all()
        
        if not snapshots:
            return None
        
        # Aggregate metrics
        aggregated = {
            'active_listeners': max(s.active_listeners for s in snapshots),
            'current_sessions': max(s.current_sessions for s in snapshots),
            'active_tracks': max(s.active_tracks for s in snapshots),
            'global_mccc_per_hour': sum(s.global_mccc_per_min or 0 for s in snapshots),
            'user_mccc_flow': sum(s.user_mccc_flow or 0 for s in snapshots) / len(snapshots),
            'user_fuel_flow': sum(s.user_fuel_flow or 0 for s in snapshots) / len(snapshots),
            'user_gas_flow': sum(s.user_gas_flow or 0 for s in snapshots) / len(snapshots),
            'user_net_resources': sum(s.user_net_resources or 0 for s in snapshots) / len(snapshots),
        }
        
        # Get user_id from first snapshot
        user_id = snapshots[0].user_id if snapshots else None
        
        # Create hour snapshot
        hour_snapshot = MetricSnapshotHour(
            timestamp=target_hour,
            user_id=user_id,
            **aggregated
        )
        
        db.session.add(hour_snapshot)
        db.session.commit()
        
        return hour_snapshot
        
    except Exception as e:
        app.logger.error(f"Error aggregating minutes to hour: {str(e)}")
        db.session.rollback()
        return None


def aggregate_hours_to_day(target_day=None):
    """Aggregate 24 hours of snapshots into 1 day snapshot"""
    try:
        if target_day is None:
            target_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get all snapshots within target day
        start_time = target_day
        end_time = target_day + timedelta(days=1)
        
        snapshots = db.session.query(MetricSnapshotHour).filter(
            MetricSnapshotHour.timestamp >= start_time,
            MetricSnapshotHour.timestamp < end_time
        ).all()
        
        if not snapshots:
            return None
        
        # Aggregate metrics
        aggregated = {
            'active_listeners': max(s.active_listeners for s in snapshots),
            'current_sessions': max(s.current_sessions for s in snapshots),
            'active_tracks': max(s.active_tracks for s in snapshots),
            'global_mccc_per_day': sum(s.global_mccc_per_hour or 0 for s in snapshots),
            'user_mccc_flow': sum(s.user_mccc_flow or 0 for s in snapshots) / len(snapshots),
            'user_fuel_flow': sum(s.user_fuel_flow or 0 for s in snapshots) / len(snapshots),
            'user_gas_flow': sum(s.user_gas_flow or 0 for s in snapshots) / len(snapshots),
            'user_net_resources': sum(s.user_net_resources or 0 for s in snapshots) / len(snapshots),
        }
        
        # Get user_id from first snapshot
        user_id = snapshots[0].user_id if snapshots else None
        
        # Create day snapshot
        day_snapshot = MetricSnapshotDay(
            timestamp=target_day,
            user_id=user_id,
            **aggregated
        )
        
        db.session.add(day_snapshot)
        db.session.commit()
        
        return day_snapshot
        
    except Exception as e:
        app.logger.error(f"Error aggregating hours to day: {str(e)}")
        db.session.rollback()
        return None



#OTHER
def update_last_seen_db(user_id):
    with app.app_context():  # <-- ensures Flask context is active
        try:
            db.session.query(User).filter_by(id=user_id).update({
                'last_seen': datetime.utcnow(),
                'updated_at': datetime.utcnow()
            })
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            app.logger.warning(f"[DEBUG] Failed last_seen update for user {user_id}: {e}")

# Define the custom filter to convert newlines to <br>
def nl2br(value):
    return Markup(escape(value).replace('\n', '<br>\n'))

# Note: Jinja2 filter registration moved to app context
# app.jinja_env.filters['nl2br'] = nl2br


def make_json_safe(obj):
    """Recursively convert Decimals to floats for JSON."""
    if isinstance(obj, list):
        return [make_json_safe(x) for x in obj]
    elif isinstance(obj, dict):
        return {k: make_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return float(obj)
    return obj

def block_wp_scans():
    wp_keywords = [
        "/wp-admin", "/wp-content", "/wp-includes",
        "wp-", "WSO.php", ".php", "init.php"
    ]
    path = request.path.lower()

    if any(item in path for item in wp_keywords):
        return abort(404)

def register_helpers_with_app(app):
    """Register helper functions and filters with Flask app."""
    # Register Jinja2 filters
    app.jinja_env.filters['nl2br'] = nl2br
    
    # Register before_request handlers
    app.before_request(block_wp_scans)

