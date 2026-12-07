"""
CLUB Routes for MusicChain High-Society System
Endpoints for CLUB scoring, rankings, and elite social features.
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
import logging
from typing import Any, Dict, List

from cache import get_redis_cache
from musicchain.core.club_scoring_engine import club_scoring_engine


logger = logging.getLogger(__name__)

# Create blueprint
club_bp = Blueprint('club', __name__)


@club_bp.route('/user/<int:user_id>', methods=['GET'])
@login_required
def get_user_club_profile(user_id):
    """
    Get comprehensive CLUB profile for a user.
    Returns CLUB score, components, and ranking information.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get CLUB data from Redis
        club_score_data = redis_cache.get_club_data(f"user:{user_id}", "club_score")
        listener_stats = redis_cache.get_club_data(f"user:{user_id}", "listener_stats")
        creator_stats = redis_cache.get_club_data(f"user:{user_id}", "creator_stats")
        track_stats = redis_cache.get_club_data(f"user:{user_id}", "track_stats")
        
        # Get influence attribution data
        influence_sources = redis_cache.get_club_data(f"user:{user_id}", "influence_sources")
        top_influencers = []
        
        if influence_sources:
            # Parse influence sources and get top contributors
            for source_id, contribution in influence_sources.items():
                if isinstance(contribution, dict):
                    score = contribution.get("score", 0.0)
                else:
                    score = float(contribution)
                
                top_influencers.append({
                    "user_id": int(source_id.split(":")[1]),
                    "contribution": score
                })
            
            # Sort by contribution and take top 5
            top_influencers.sort(key=lambda x: x["contribution"], reverse=True)
            top_influencers = top_influencers[:5]
        
        # Get user's rank from leaderboard
        leaderboard = redis_cache.get_leaderboard("leaderboard")
        user_rank = None
        for i, (member, score) in enumerate(leaderboard):
            if member == f"user:{user_id}":
                user_rank = i + 1
                break
        
        return jsonify({
            "user_id": user_id,
            "club_profile": {
                "current_score": club_score_data.get("club_score", 0.0) if club_score_data else 0.0,
                "components": club_score_data.get("components", {}) if club_score_data else {},
                "rank": user_rank,
                "tier": club_score_data.get("tier", "Iron") if club_score_data else "Iron",
                "prestige_breakdown": {
                    "total_score": club_score_data.get("club_score", 0.0) if club_score_data else 0.0,
                    "score_drivers": [
                        f"Economic value: {club_score_data.get('components', {}).get('econ_value', 0.0):.2f}" if club_score_data and club_score_data.get('components') else "N/A",
                        f"Graph centrality: {club_score_data.get('components', {}).get('graph_centrality', 0.0):.2f}" if club_score_data and club_score_data.get('components') else "N/A",
                        f"Social signals: {club_score_data.get('components', {}).get('social_signal', 0.0):.2f}" if club_score_data and club_score_data.get('components') else "N/A",
                        f"Scarcity multiplier: {club_score_data.get('components', {}).get('scarcity_multiplier', 0.0):.2f}" if club_score_data and club_score_data.get('components') else "N/A",
                        f"Trust weighting: {club_score_data.get('components', {}).get('trust_weight', 1.0):.2f}" if club_score_data and club_score_data.get('components') else "N/A"
                    ],
                    "influence_attribution": {
                        "top_influencers": top_influencers,
                        "total_influencers": len(top_influencers),
                        "message": "These users contributed most to your elite status"
                    },
                    "tier_benefits": _get_tier_benefits(club_score_data.get("tier", "Iron")),
                    "next_milestone": _get_next_tier_milestone(club_score_data.get("club_score", 0.0) if club_score_data else 0.0),
                    "achievement_highlights": _get_achievement_highlights(club_score_data)
                }
            },
            "statistics": {
                "listener_stats": listener_stats or {},
                "creator_stats": creator_stats or {},
                "track_stats": track_stats or {}
            },
            "scoring_config": club_scoring_engine.get_scoring_config()
        })
        
    except Exception as e:
        logger.error(f"Error getting CLUB profile: {e}")
        return jsonify({'error': 'Unable to get CLUB profile'}), 500


@club_bp.route('/track/<int:track_id>', methods=['GET'])
@login_required
def get_track_club_profile(track_id):
    """
    Get comprehensive CLUB profile for a track.
    Returns track CLUB score, interaction history, and contributor rankings.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get track CLUB data from Redis
        track_club_data = redis_cache.get_club_data(f"track:{track_id}", "club_stats")
        track_stats = redis_cache.get_track_stats(track_id)
        
        # Get track rank from leaderboard
        leaderboard = redis_cache.get_leaderboard("track_leaderboard")
        track_rank = None
        for i, (member, score) in enumerate(leaderboard):
            if member == f"track:{track_id}":
                track_rank = i + 1
                break
        
        return jsonify({
            "track_id": track_id,
            "club_profile": {
                "total_score": track_club_data.get("total_score", 0.0) if track_club_data else 0.0,
                "last_interaction": track_club_data.get("last_interaction"),
                "interaction_count": track_club_data.get("interaction_count", 0),
                "rank": track_rank,
                "components": track_club_data.get("components", {}) if track_club_data else {}
            },
            "track_statistics": track_stats or {},
            "scoring_config": club_scoring_engine.get_scoring_config()
        })
        
    except Exception as e:
        logger.error(f"Error getting track CLUB profile: {e}")
        return jsonify({'error': 'Unable to get track CLUB profile'}), 500


@club_bp.route('/leaderboard', methods=['GET'])
@login_required
def get_global_leaderboard():
    """
    Get global CLUB leaderboard with detailed breakdowns.
    Supports filtering by type (users, tracks) and time ranges.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get query parameters
        leaderboard_type = request.args.get('type', 'all')  # all, users, tracks
        limit = min(int(request.args.get('limit', 50)), 100)
        offset = int(request.args.get('offset', 0))
        
        # Get leaderboard from Redis
        leaderboard = redis_cache.get_leaderboard("leaderboard", start=offset, end=offset + limit - 1, with_scores=True)
        
        # Format leaderboard entries
        formatted_leaderboard = []
        for member, score in leaderboard:
            if member.startswith("user:"):
                user_id = int(member.split(":")[1])
                user_club_data = redis_cache.get_club_data(member, "club_score")
                
                formatted_leaderboard.append({
                    "type": "user",
                    "id": user_id,
                    "score": float(score),
                    "rank": offset + len(formatted_leaderboard) + 1,
                    "tier": user_club_data.get("tier", "Iron") if user_club_data else "Iron",
                    "components": user_club_data.get("components", {}) if user_club_data else {}
                })
                
            elif member.startswith("track:"):
                track_id = int(member.split(":")[1])
                track_club_data = redis_cache.get_club_data(member, "club_stats")
                
                formatted_leaderboard.append({
                    "type": "track",
                    "id": track_id,
                    "score": float(score),
                    "rank": offset + len(formatted_leaderboard) + 1,
                    "components": track_club_data.get("components", {}) if track_club_data else {}
                })
        
        # Filter by type if requested
        if leaderboard_type == 'users':
            formatted_leaderboard = [entry for entry in formatted_leaderboard if entry["type"] == "user"]
        elif leaderboard_type == 'tracks':
            formatted_leaderboard = [entry for entry in formatted_leaderboard if entry["type"] == "track"]
        # 'all' returns everything
        
        return jsonify({
            "leaderboard": formatted_leaderboard,
            "type": leaderboard_type,
            "limit": limit,
            "offset": offset,
            "total_entries": len(formatted_leaderboard),
            "scoring_config": club_scoring_engine.get_scoring_config()
        })
        
    except Exception as e:
        logger.error(f"Error getting global leaderboard: {e}")
        return jsonify({'error': 'Unable to get leaderboard'}), 500


@club_bp.route('/user/<int:user_id>/network', methods=['GET'])
@login_required
def get_user_interaction_network(user_id):
    """
    Get user's interaction network graph for centrality analysis.
    Shows who the user interacts with and interaction patterns.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # This would integrate with the worker's network building
        # For now, return a simplified view
        user_club_data = redis_cache.get_club_data(f"user:{user_id}", "club_score")
        
        return jsonify({
            "user_id": user_id,
            "network_analysis": {
                "centrality_score": user_club_data.get("components", {}).get("graph_centrality", 0.0) if user_club_data else 0.0,
                "social_signal": user_club_data.get("components", {}).get("social_signal", 0.0) if user_club_data else 0.0,
                "interaction_diversity": "high" if user_club_data and user_club_data.get("components", {}).get("social_signal", 0) > 5.0 else "medium"
            },
            "note": "Full network analysis requires worker integration",
            "scoring_config": club_scoring_engine.get_scoring_config()
        })
        
    except Exception as e:
        logger.error(f"Error getting user network: {e}")
        return jsonify({'error': 'Unable to get user network'}), 500


@club_bp.route('/scoring/config', methods=['GET'])
@login_required
def get_scoring_configuration():
    """
    Get current CLUB scoring configuration.
    Provides transparency into how scores are calculated.
    """
    try:
        return jsonify({
            "scoring_engine": "CLUB v1.0",
            "config": club_scoring_engine.get_scoring_config(),
            "last_updated": "2026-05-05T19:57:00Z"
        })
        
    except Exception as e:
        logger.error(f"Error getting scoring config: {e}")
        return jsonify({'error': 'Unable to get scoring configuration'}), 500


@club_bp.route('/user/<int:user_id>/history', methods=['GET'])
@login_required
def get_user_club_history(user_id):
    """
    Get user's CLUB scoring history over time.
    Shows score progression and major interactions.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get time range parameters
        days = int(request.args.get('days', 30))
        
        # This would integrate with historical data storage
        # For now, return current score with placeholder history
        user_club_data = redis_cache.get_club_data(f"user:{user_id}", "club_score")
        
        return jsonify({
            "user_id": user_id,
            "current_score": user_club_data.get("club_score", 0.0) if user_club_data else 0.0,
            "history": [
                {
                    "date": "2026-05-05",
                    "score": user_club_data.get("club_score", 0.0) if user_club_data else 0.0,
                    "change": 0.0,
                    "reason": "Current score"
                }
            ],
            "timeframe_days": days,
            "note": "Historical tracking requires data persistence layer"
        })
        
    except Exception as e:
        logger.error(f"Error getting user CLUB history: {e}")
        return jsonify({'error': 'Unable to get CLUB history'}), 500


@club_bp.route('/elite/tiers', methods=['GET'])
@login_required
def get_elite_tiers():
    """
    Get information about CLUB elite tiers and requirements.
    Shows progression paths and tier benefits.
    """
    try:
        scoring_config = club_scoring_engine.get_scoring_config()
        
        # Define tier thresholds and benefits
        elite_tiers = {
            "Iron": {
                "name": "Iron",
                "threshold": 0.0,
                "color": "#808080",
                "benefits": ["Basic interactions", "Standard rewards"]
            },
            "Bronze": {
                "name": "Bronze",
                "threshold": 50.0,
                "color": "#CD7F32",
                "benefits": ["Enhanced rewards", "Profile visibility"]
            },
            "Silver": {
                "name": "Silver",
                "threshold": 150.0,
                "color": "#C0C0C0",
                "benefits": ["Premium rewards", "Advanced features"]
            },
            "Gold": {
                "name": "Gold",
                "threshold": 500.0,
                "color": "#FFD700",
                "benefits": ["Elite rewards", "Club access"]
            },
            "Platinum": {
                "name": "Platinum",
                "threshold": 1200.0,
                "color": "#E5E4E1",
                "benefits": ["Premium elite rewards", "Priority features"]
            },
            "Emerald": {
                "name": "Emerald",
                "threshold": 2500.0,
                "color": "#50C878",
                "benefits": ["Super elite rewards", "Exclusive access"]
            },
            "Diamond": {
                "name": "Diamond",
                "threshold": 5000.0,
                "color": "#B9F2FF",
                "benefits": ["Ultra elite rewards", "VIP status"]
            },
            "Saphir": {
                "name": "Saphir",
                "threshold": 10000.0,
                "color": "#082567",
                "benefits": ["Legendary rewards", "Elite privileges"]
            },
            "Pearl": {
                "name": "Pearl",
                "threshold": 25000.0,
                "color": "#F8F8FF",
                "benefits": ["Mythic rewards", "Transcendent status"]
            }
        }
        
        return jsonify({
            "elite_tiers": elite_tiers,
            "scoring_config": scoring_config,
            "current_users_tier": current_user.badge if current_user.is_authenticated else "Guest"
        })
        
    except Exception as e:
        logger.error(f"Error getting elite tiers: {e}")
        return jsonify({'error': 'Unable to get elite tiers'}), 500


@club_bp.route('/analytics/overview', methods=['GET'])
@login_required
def get_club_analytics():
    """
    Get CLUB system analytics and overview statistics.
    Provides insights into the health and activity of the CLUB ecosystem.
    """
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get global leaderboard for analytics
        leaderboard = redis_cache.get_leaderboard("leaderboard", limit=100, with_scores=True)
        
        # Analyze leaderboard composition
        users = [entry for entry in leaderboard if entry[0].startswith("user:")]
        tracks = [entry for entry in leaderboard if entry[0].startswith("track:")]
        
        total_users = len(users)
        total_tracks = len(tracks)
        
        if total_users > 0:
            user_scores = [float(entry[1]) for entry in users]
            avg_user_score = sum(user_scores) / len(user_scores)
            max_user_score = max(user_scores)
            min_user_score = min(user_scores)
        
        if total_tracks > 0:
            track_scores = [float(entry[1]) for entry in tracks]
            avg_track_score = sum(track_scores) / len(track_scores)
            max_track_score = max(track_scores)
            min_track_score = min(track_scores)
        
        return jsonify({
            "overview": {
                "total_participants": total_users + total_tracks,
                "total_users": total_users,
                "total_tracks": total_tracks,
                "average_user_score": avg_user_score if total_users > 0 else 0.0,
                "max_user_score": max_user_score if total_users > 0 else 0.0,
                "min_user_score": min_user_score if total_users > 0 else 0.0,
                "average_track_score": avg_track_score if total_tracks > 0 else 0.0,
                "max_track_score": max_track_score if total_tracks > 0 else 0.0,
                "min_track_score": min_track_score if total_tracks > 0 else 0.0
            },
            "distribution": {
                "user_score_distribution": {
                    "iron": len([u for u in users if float(u[1]) < 50]),
                    "bronze": len([u for u in users if 50 <= float(u[1]) < 150]),
                    "silver": len([u for u in users if 150 <= float(u[1]) < 500]),
                    "gold": len([u for u in users if 500 <= float(u[1]) < 1200]),
                    "platinum": len([u for u in users if 1200 <= float(u[1]) < 2500]),
                    "emerald": len([u for u in users if 2500 <= float(u[1]) < 5000]),
                    "diamond": len([u for u in users if 5000 <= float(u[1]) < 10000]),
                    "saphir": len([u for u in users if 10000 <= float(u[1]) < 25000]),
                    "pearl": len([u for u in users if float(u[1]) >= 25000])
                } if total_users > 0 else {}
            },
            "scoring_config": club_scoring_engine.get_scoring_config()
        })
        
    except Exception as e:
        logger.error(f"Error getting CLUB analytics: {e}")
        return jsonify({'error': 'Unable to get CLUB analytics'}), 500


def _get_tier_benefits(tier: str) -> Dict[str, Any]:
    """Get tier benefits for prestige breakdown."""
    tier_benefits = {
        "Iron": ["Basic interactions", "Standard rewards"],
        "Bronze": ["Enhanced rewards", "Profile visibility"],
        "Silver": ["Premium rewards", "Advanced features"],
        "Gold": ["Elite rewards", "Club access"],
        "Platinum": ["Premium elite rewards", "Priority features"],
        "Emerald": ["Super elite rewards", "Exclusive access"],
        "Diamond": ["Ultra elite rewards", "VIP status"],
        "Saphir": ["Legendary rewards", "Elite privileges"],
        "Pearl": ["Mythic rewards", "Transcendent status"]
    }
    return tier_benefits.get(tier, ["Basic access"])


def _get_next_tier_milestone(current_score: float) -> Dict[str, Any]:
    """Calculate next tier milestone and progress."""
    tier_thresholds = {
        "Bronze": 50.0,
        "Silver": 150.0,
        "Gold": 500.0,
        "Platinum": 1200.0,
        "Emerald": 2500.0,
        "Diamond": 5000.0,
        "Saphir": 10000.0,
        "Pearl": 25000.0
    }
    
    # Find next tier
    next_tier = "Iron"
    progress_percentage = 0.0
    
    for tier, threshold in tier_thresholds.items():
        if current_score >= threshold:
            next_tier = tier
            break
        elif current_score > threshold * 0.8:  # Within 80% of threshold
            progress_percentage = (current_score / threshold) * 100
            next_tier = tier
            break
    
    return {
        "next_tier": next_tier,
        "progress_percentage": progress_percentage,
        "current_score": current_score,
        "threshold": tier_thresholds.get(next_tier, 0.0)
    }


def _get_achievement_highlights(club_score_data: Dict[str, Any]) -> List[str]:
    """Generate achievement highlights based on CLUB performance."""
    highlights = []
    
    if not club_score_data:
        return highlights
    
    components = club_score_data.get("components", {})
    
    # Economic achievements
    econ_value = components.get("econ_value", 0.0)
    if econ_value > 1000:
        highlights.append("💰 Economic Powerhouse - Generated significant value")
    elif econ_value > 500:
        highlights.append("💵 Value Creator - Consistent economic generation")
    
    # Social achievements
    social_signal = components.get("social_signal", 0.0)
    if social_signal > 10:
        highlights.append("🌟 Social Butterfly - Diverse interaction patterns")
    elif social_signal > 5:
        highlights.append("🦋 Social Connector - Active community builder")
    
    # Influence achievements
    graph_centrality = components.get("graph_centrality", 0.0)
    if graph_centrality > 8:
        highlights.append("👑 Network Hub - Central influence figure")
    elif graph_centrality > 5:
        highlights.append("🌐 Community Bridge - Connects diverse groups")
    
    # Trust achievements
    trust_weight = components.get("trust_weight", 1.0)
    if trust_weight > 2.5:
        highlights.append("🛡️ Trusted Elite - High community trust score")
    
    # Scarcity achievements
    scarcity_multiplier = components.get("scarcity_multiplier", 1.0)
    if scarcity_multiplier > 3:
        highlights.append("⭐ Rare Gem - High-tier scarcity multiplier")
    
    # Tier achievements
    tier = components.get("tier", "Iron")
    if tier in ["Diamond", "Saphir", "Pearl"]:
        highlights.append("👑 Transcendent - Reached legendary status")
    elif tier in ["Emerald", "Platinum"]:
        highlights.append("🏆 Elite Status - Premium tier achieved")
    
    if not highlights:
        highlights.append("🌱 Rising Star - Building momentum")
    
    return highlights
