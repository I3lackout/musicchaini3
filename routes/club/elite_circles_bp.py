"""
Elite Circles Blueprint - Auto-Community Detection
API endpoints for self-organizing social factions
"""

from flask import Blueprint, jsonify, request
import logging
from typing import Dict, Any, List
import sys
import os

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from cache import get_redis_cache
from blockchain_models import db, User

logger = logging.getLogger(__name__)

# Create blueprint
elite_circles_bp = Blueprint('elite_circles', __name__)

@elite_circles_bp.route('/api/elite-circles', methods=['GET'])
def get_elite_circles():
    """Get elite circles with community clustering data."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        elite_circles = []
        
        # Get elite circles from Redis
        for key in redis_cache.redis.scan_iter(match="elite_circle:*"):
            try:
                circle_data = redis_cache.redis.hgetall(key) or {}
                
                # Get community members
                community_id = circle_data.get(b'community_id', 0)
                if community_id:
                    members = redis_cache.redis.smembers(f"community:{community_id}:members") or []
                    
                    # Get member details
                    member_details = []
                    for member_id in members:
                        member_id_int = int(member_id)
                        member_scores = redis_cache.redis.hgetall(f"user:{member_id_int}:scores") or {}
                        
                        member_details.append({
                            'user_id': member_id_int,
                            'username': member_scores.get(b'username', f'User {member_id_int}'),
                            'score': float(member_scores.get(b'final', 0)),
                            'centrality': float(member_scores.get(b'centrality', 0)),
                            'tier': member_scores.get(b'tier', 'Iron'),
                            'lifecycle_state': _get_lifecycle_state(member_scores)
                        })
                    
                    elite_circles.append({
                        'circle_id': int(key.split(':')[1]),
                        'community_id': community_id,
                        'type': circle_data.get(b'type', 'emerging_circle').decode('utf-8'),
                        'strength': float(circle_data.get(b'strength', 0)),
                        'member_count': len(members),
                        'centroid_score': float(circle_data.get(b'centroid_score', 0)),
                        'influence_mass': float(circle_data.get(b'influence_mass', 0)),
                        'members': member_details,
                        'formation_date': _get_formation_date(community_id),
                        'stability': _calculate_stability(members, circle_data.get(b'strength', 0))
                    })
                    
            except Exception as e:
                logger.error(f"Error processing elite circle {key}: {e}")
                continue
        
        # Sort by strength
        elite_circles.sort(key=lambda x: x['strength'], reverse=True)
        
        return jsonify({
            'elite_circles': elite_circles,
            'total_circles': len(elite_circles),
            'analysis': {
                'total_members': sum(circle['member_count'] for circle in elite_circles),
                'average_strength': sum(circle['strength'] for circle in elite_circles) / len(elite_circles) if elite_circles else 0,
                'circle_types': _analyze_circle_types(elite_circles)
            },
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting elite circles: {e}")
        return jsonify({'error': 'Unable to fetch elite circles'}), 500

@elite_circles_bp.route('/api/elite-circles/<int:circle_id>', methods=['GET'])
def get_elite_circle_details(circle_id: int):
    """Get detailed information about a specific elite circle."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get circle data
        circle_data = redis_cache.redis.hgetall(f"elite_circle:{circle_id}") or {}
        community_id = circle_data.get(b'community_id', 0)
        
        if not community_id:
            return jsonify({'error': 'Elite circle not found'}), 404
        
        # Get community members
        members = redis_cache.redis.smembers(f"community:{community_id}:members") or []
        
        # Get detailed member information
        member_details = []
        interaction_network = []
        
        for member_id in members:
            member_id_int = int(member_id)
            member_scores = redis_cache.redis.hgetall(f"user:{member_id_int}:scores") or {}
            
            # Get member's connections within community
            edges_out = redis_cache.redis.zrevrange(f"user:{member_id_int}:edges_out", 0, 20, withscores=True)
            edges_in = redis_cache.redis.zrevrange(f"user:{member_id_int}:edges_in", 0, 20, withscores=True)
            
            # Filter to community connections only
            community_edges = []
            for edge, weight in edges_out + edges_in:
                target_id = int(edge.split(':')[1])
                if target_id in members:
                    community_edges.append({
                        'target_user_id': target_id,
                        'weight': float(weight),
                        'type': 'internal'
                    })
            
            member_details.append({
                'user_id': member_id_int,
                'username': member_scores.get(b'username', f'User {member_id_int}'),
                'score': float(member_scores.get(b'final', 0)),
                'centrality': float(member_scores.get(b'centrality', 0)),
                'tier': member_scores.get(b'tier', 'Iron'),
                'lifecycle_state': _get_lifecycle_state(member_scores),
                'influence_within_community': sum(edge['weight'] for edge in community_edges),
                'external_connections': len(community_edges),
                'community_cohesion': _calculate_cohesion(member_id_int, members, redis_cache),
                'role_in_circle': _determine_role_in_circle(member_id_int, members, redis_cache)
            })
            
            interaction_network.extend(community_edges)
        
        # Calculate community metrics
        community_metrics = {
            'total_influence': sum(member['influence_within_community'] for member in member_details),
            'average_score': sum(member['score'] for member in member_details) / len(member_details) if member_details else 0,
            'dominant_tier': _get_dominant_tier(member_details),
            'entropy': _calculate_community_entropy(member_details),
            'density': len(interaction_network) / (len(members) * (len(members) - 1)) if len(members) > 1 else 0
        }
        
        return jsonify({
            'circle': {
                'circle_id': circle_id,
                'community_id': community_id,
                'type': circle_data.get(b'type', 'emerging_circle').decode('utf-8'),
                'strength': float(circle_data.get(b'strength', 0)),
                'member_count': len(members),
                'centroid_score': float(circle_data.get(b'centroid_score', 0)),
                'influence_mass': float(circle_data.get(b'influence_mass', 0)),
                'formation_date': _get_formation_date(community_id),
                'stability': _calculate_stability(members, circle_data.get(b'strength', 0))
            },
            'members': member_details,
            'interaction_network': interaction_network,
            'community_metrics': community_metrics,
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting elite circle details: {e}")
        return jsonify({'error': 'Unable to fetch elite circle details'}), 500

@elite_circles_bp.route('/api/elite-circles/<int:circle_id>/predictions', methods=['GET'])
def get_circle_predictions(circle_id: int):
    """Get predictions for elite circle evolution."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get circle data
        circle_data = redis_cache.redis.hgetall(f"elite_circle:{circle_id}") or {}
        community_id = circle_data.get(b'community_id', 0)
        
        if not community_id:
            return jsonify({'error': 'Elite circle not found'}), 404
        
        # Get community members
        members = redis_cache.redis.smembers(f"community:{community_id}:members") or []
        
        # Calculate prediction metrics
        predictions = {
            'growth_probability': _calculate_growth_probability(members, redis_cache),
            'split_probability': _calculate_split_probability(members, redis_cache),
            'merge_probability': _calculate_merge_probability(community_id, redis_cache),
            'dominance_projection': _calculate_dominance_projection(members, redis_cache),
            'lifecycle_prediction': _predict_lifecycle_changes(members, redis_cache)
        }
        
        return jsonify({
            'circle_id': circle_id,
            'predictions': predictions,
            'time_horizon': '7d',
            'confidence': _calculate_prediction_confidence(members, redis_cache),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting circle predictions: {e}")
        return jsonify({'error': 'Unable to fetch predictions'}), 500

# Helper functions
def _get_lifecycle_state(member_scores: Dict[str, Any]) -> str:
    """Determine lifecycle state based on velocity and decay."""
    velocity = float(member_scores.get(b'velocity', 0))
    last_active = int(member_scores.get(b'last_active', 0))
    
    days_inactive = (int(time.time()) - last_active) / (1000 * 60 * 60 * 24)
    
    if days_inactive < 1 and velocity > 2.0:
        return 'rising'
    elif days_inactive < 3 and abs(velocity) < 1.0:
        return 'stable'
    elif days_inactive >= 7:
        return 'fallen'
    else:
        return 'declining'

def _get_formation_date(community_id: int) -> str:
    """Get formation date for a community."""
    # This would be stored in Redis when community forms
    # For now, return current date
    from datetime import datetime
    return datetime.utcnow().isoformat()

def _calculate_stability(members: List, strength: float) -> float:
    """Calculate community stability metric."""
    if len(members) < 2:
        return 0.0
    
    # Stability based on member count and strength
    size_factor = min(1.0, len(members) / 5.0)  # Normalize to ideal size
    return size_factor * (strength / 10.0)  # Normalize strength

def _analyze_circle_types(elite_circles: List[Dict]) -> Dict[str, int]:
    """Analyze distribution of circle types."""
    type_counts = {}
    for circle in elite_circles:
        circle_type = circle.get('type', 'emerging_circle')
        type_counts[circle_type] = type_counts.get(circle_type, 0) + 1
    
    return type_counts

def _get_dominant_tier(member_details: List[Dict]) -> str:
    """Get dominant tier in community."""
    tier_counts = {}
    for member in member_details:
        tier = member.get('tier', 'Iron')
        tier_counts[tier] = tier_counts.get(tier, 0) + 1
    
    return max(tier_counts.keys(), key=tier_counts.get) if tier_counts else 'Iron'

def _calculate_community_entropy(member_details: List[Dict]) -> float:
    """Calculate community entropy (diversity metric)."""
    if len(member_details) < 2:
        return 0.0
    
    # Calculate score variance
    scores = [member.get('score', 0) for member in member_details]
    mean_score = sum(scores) / len(scores)
    
    if mean_score == 0:
        return 0.0
    
    variance = sum((score - mean_score) ** 2 for score in scores) / len(scores)
    return variance

def _calculate_cohesion(user_id: int, members: List, redis_cache) -> float:
    """Calculate how cohesive a user is within their community."""
    user_edges_out = redis_cache.redis.zrange(f"user:{user_id}:edges_out", 0, -1)
    user_edges_in = redis_cache.redis.zrange(f"user:{user_id}:edges_in", 0, -1)
    
    # Count internal connections
    internal_connections = 0
    for edge in user_edges_out + user_edges_in:
        target_id = int(edge.split(':')[1])
        if target_id in members:
            internal_connections += 1
    
    # Cohesion = internal_connections / (len(members) - 1)
    return internal_connections / max(1, len(members) - 1)

def _determine_role_in_circle(user_id: int, members: List, redis_cache) -> str:
    """Determine user's role within elite circle."""
    user_score = float(redis_cache.redis.hget(f"user:{user_id}:scores", {}).get(b'final', 0))
    
    # Sort members by score
    member_scores = []
    for member_id in members:
        member_score = float(redis_cache.redis.hget(f"user:{member_id}:scores", {}).get(b'final', 0))
        member_scores.append((member_id, member_score))
    
    member_scores.sort(key=lambda x: x[1], reverse=True)
    
    # Find user's rank
    user_rank = next(
        (i for i, (mid, score) in enumerate(member_scores) if mid == user_id),
        len(member_scores),
    )
    
    if user_rank == 0:
        return 'leader'
    elif user_rank <= len(member_scores) * 0.1:  # Top 10%
        return 'elite_core'
    elif user_rank <= len(member_scores) * 0.3:  # Top 30%
        return 'influencer'
    else:
        return 'member'

def _calculate_growth_probability(members: List, redis_cache) -> float:
    """Calculate probability of community growth."""
    if len(members) < 2:
        return 0.0
    
    # Check for rising members
    rising_count = 0
    for member_id in members:
        member_scores = redis_cache.redis.hgetall(f"user:{member_id}:scores") or {}
        velocity = float(member_scores.get(b'velocity', 0))
        if velocity > 1.0:
            rising_count += 1
    
    return rising_count / len(members)

def _calculate_split_probability(members: List, redis_cache) -> float:
    """Calculate probability of community split."""
    if len(members) < 3:
        return 0.0
    
    # Calculate entropy (instability predictor)
    entropy = _calculate_community_entropy([
        {'user_id': int(member_id), 
         'score': float(redis_cache.redis.hget(f"user:{member_id}:scores", {}).get(b'final', 0))}
        for member_id in members
    ])
    
    # Higher entropy = higher split probability
    return min(0.8, entropy / 10.0)

def _calculate_merge_probability(community_id: int, redis_cache) -> float:
    """Calculate probability of community merging with another."""
    # Get neighboring communities
    merge_probability = 0.0
    
    for key in redis_cache.redis.scan_iter(match="community:*:centroid_score"):
        try:
            other_community_id = int(key.split(':')[1])
            if other_community_id != community_id:
                # Calculate distance between communities
                other_centroid = float(redis_cache.redis.get(key) or 0)
                our_centroid = float(redis_cache.redis.get(f"community:{community_id}:centroid_score") or 0)
                
                # Similarity increases merge probability
                similarity = 1.0 - abs(other_centroid - our_centroid) / max(other_centroid, our_centroid)
                merge_probability = max(merge_probability, similarity * 0.1)
                
        except Exception:
            continue
    
    return min(0.6, merge_probability)

def _calculate_dominance_projection(members: List, redis_cache) -> float:
    """Calculate future dominance projection."""
    if len(members) < 2:
        return 0.0
    
    # Project based on current growth rates
    total_velocity = 0
    for member_id in members:
        member_scores = redis_cache.redis.hgetall(f"user:{member_id}:scores") or {}
        total_velocity += float(member_scores.get(b'velocity', 0))
    
    avg_velocity = total_velocity / len(members)
    return min(1.0, max(0.0, avg_velocity / 5.0))

def _predict_lifecycle_changes(members: List, redis_cache) -> Dict[str, float]:
    """Predict lifecycle changes for community members."""
    predictions = {}
    
    for member_id in members:
        member_scores = redis_cache.redis.hgetall(f"user:{member_id}:scores") or {}
        current_state = _get_lifecycle_state(member_scores)
        velocity = float(member_scores.get(b'velocity', 0))
        
        # Simple state transition prediction
        if current_state == 'rising' and velocity > 3.0:
            predictions[str(member_id)] = 0.7  # Likely to become elite
        elif current_state == 'stable' and velocity > 2.0:
            predictions[str(member_id)] = 0.4  # Might start rising
        elif current_state == 'declining' and velocity < -1.0:
            predictions[str(member_id)] = 0.8  # High chance of falling
        else:
            predictions[str(member_id)] = 0.2  # Stable
    
    return predictions

def _calculate_prediction_confidence(members: List, redis_cache) -> float:
    """Calculate confidence in predictions based on data quality."""
    if len(members) < 2:
        return 0.1
    
    # Confidence based on data completeness and stability
    data_completeness = 0.0
    for member_id in members:
        member_scores = redis_cache.redis.hgetall(f"user:{member_id}:scores") or {}
        if member_scores.get(b'last_active'):
            data_completeness += 1.0
    
    completeness_score = data_completeness / len(members)
    stability_score = _calculate_stability(members, 1.0)
    
    return min(0.9, (completeness_score + stability_score) / 2.0)
