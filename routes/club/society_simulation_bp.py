"""
Society Simulation Blueprint - 24h Future Prediction
Monte Carlo simulation of future social dynamics
"""

from flask import Blueprint, jsonify, request
import logging
from typing import Dict, Any, List
import sys
import os
import random
import math
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from cache import get_redis_cache
from blockchain_models import db, User

logger = logging.getLogger(__name__)

# Create blueprint
society_simulation_bp = Blueprint('society_simulation', __name__)

@society_simulation_bp.route('/api/society/simulate', methods=['POST'])
def simulate_society():
    """Run 24h Monte Carlo society simulation."""
    try:
        data = request.get_json() or {}
        simulation_count = data.get('simulations', 20)  # Default 20 futures
        time_horizon = data.get('hours', 24)  # Default 24 hours
        
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get current state snapshot
        current_state = _get_current_state_snapshot(redis_cache)
        
        # Run Monte Carlo simulations
        simulations = []
        for i in range(simulation_count):
            simulation = _run_single_simulation(current_state, time_horizon, i)
            simulations.append(simulation)
        
        # Aggregate results
        aggregated_results = _aggregate_simulations(simulations)
        
        return jsonify({
            'simulation_parameters': {
                'simulations_run': simulation_count,
                'time_horizon_hours': time_horizon,
                'current_timestamp': datetime.utcnow().isoformat()
            },
            'current_state': current_state,
            'simulations': simulations,
            'aggregated_results': aggregated_results,
            'confidence_intervals': _calculate_confidence_intervals(simulations),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error running society simulation: {e}")
        return jsonify({'error': 'Unable to run simulation'}), 500

@society_simulation_bp.route('/api/society/status', methods=['GET'])
def get_society_status():
    """Get current society evolution status."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get latest simulation results
        latest_simulation = redis_cache.redis.hgetall("society:latest_simulation") or {}
        
        # Get current trends
        trends = _get_current_trends(redis_cache)
        
        return jsonify({
            'current_status': {
                'phase': _determine_society_phase(latest_simulation),
                'dominant_trend': trends.get('dominant_trend', 'stable'),
                'volatility': trends.get('volatility', 0.0),
                'entropy': trends.get('entropy', 0.0)
            },
            'latest_simulation': latest_simulation,
            'current_trends': trends,
            'prediction_accuracy': _calculate_prediction_accuracy(latest_simulation),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting society status: {e}")
        return jsonify({'error': 'Unable to fetch society status'}), 500

@society_simulation_bp.route('/api/society/scenarios', methods=['GET'])
def get_simulation_scenarios():
    """Get available simulation scenarios."""
    scenarios = [
        {
            'id': 'baseline',
            'name': 'Baseline Projection',
            'description': 'Current trends continue with normal variance',
            'parameters': {
                'growth_rate': 1.0,
                'volatility': 1.0,
                'entropy': 1.0
            }
        },
        {
            'id': 'growth_acceleration',
            'name': 'Growth Acceleration',
            'description': 'Rapid growth period with increased volatility',
            'parameters': {
                'growth_rate': 1.5,
                'volatility': 1.5,
                'entropy': 1.2
            }
        },
        {
            'id': 'stagnation',
            'name': 'Economic Stagnation',
            'description': 'Growth slows with increased entropy',
            'parameters': {
                'growth_rate': 0.5,
                'volatility': 0.8,
                'entropy': 1.5
            }
        },
        {
            'id': 'elite_consolidation',
            'name': 'Elite Consolidation',
            'description': 'Power concentrates in fewer elite circles',
            'parameters': {
                'growth_rate': 0.8,
                'volatility': 1.2,
                'entropy': 0.7
            }
        },
        {
            'id': 'disruption',
            'name': 'Social Disruption',
            'description': 'Major community restructuring events',
            'parameters': {
                'growth_rate': 0.3,
                'volatility': 2.0,
                'entropy': 2.0
            }
        }
    ]
    
    return jsonify({
        'scenarios': scenarios,
        'total_scenarios': len(scenarios)
    })

# Helper functions
def _get_current_state_snapshot(redis_cache) -> Dict[str, Any]:
    """Get current state snapshot for simulation baseline."""
    try:
        # Get top users
        top_users = []
        leaderboard = redis_cache.redis.zrevrange("leaderboard:club:all", 0, 100, withscores=True)
        
        for member, score in leaderboard:
            user_id = int(member.split(':')[1])
            user_data = redis_cache.redis.hgetall(f"user:{user_id}:scores") or {}
            
            top_users.append({
                'id': user_id,
                'score': float(score),
                'velocity': float(user_data.get(b'velocity', 0)),
                'acceleration': float(user_data.get(b'acceleration', 0)),
                'centrality': float(user_data.get(b'centrality', 0)),
                'trust': float(user_data.get(b'trust', 0.5)),
                'tier': user_data.get(b'tier', 'Iron').decode('utf-8'),
                'community_id': redis_cache.redis.get(f"user:{user_id}:community_id")
            })
        
        # Get elite circles
        elite_circles = []
        for key in redis_cache.redis.scan_iter(match="elite_circle:*"):
            circle_data = redis_cache.redis.hgetall(key) or {}
            elite_circles.append({
                'circle_id': int(key.split(':')[1]),
                'community_id': int(circle_data.get(b'community_id', 0)),
                'strength': float(circle_data.get(b'strength', 0)),
                'member_count': int(circle_data.get(b'member_count', 0)),
                'type': circle_data.get(b'type', 'emerging_circle').decode('utf-8')
            })
        
        # Calculate global metrics
        total_users = len(top_users)
        avg_score = sum(user['score'] for user in top_users) / total_users if total_users > 0 else 0
        avg_velocity = sum(user['velocity'] for user in top_users) / total_users if total_users > 0 else 0
        
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'top_users': top_users,
            'elite_circles': elite_circles,
            'global_metrics': {
                'total_active_users': total_users,
                'average_score': avg_score,
                'average_velocity': avg_velocity,
                'score_variance': _calculate_variance([user['score'] for user in top_users]),
                'velocity_variance': _calculate_variance([user['velocity'] for user in top_users])
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting state snapshot: {e}")
        return {}

def _run_single_simulation(current_state: Dict[str, Any], time_horizon: int, simulation_id: int) -> Dict[str, Any]:
    """Run single Monte Carlo simulation."""
    try:
        # Simulation parameters with randomness
        random.seed(simulation_id)  # Reproducible randomness
        
        # Copy current state
        users = [user.copy() for user in current_state['top_users']]
        elite_circles = [circle.copy() for circle in current_state['elite_circles']]
        
        # Time step (15 minutes = 0.25 hours)
        time_step = 0.25
        steps = int(time_horizon / time_step)
        
        # Simulate forward
        for step in range(steps):
            current_time = step * time_step
            
            # Update each user
            for user in users:
                _simulate_user_step(user, users, elite_circles, current_time, time_step)
            
            # Update elite circles
            for circle in elite_circles:
                _simulate_circle_step(circle, users, current_time, time_step)
        
        # Calculate final state
        final_state = {
            'simulation_id': simulation_id,
            'time_horizon_hours': time_horizon,
            'final_users': users,
            'final_circles': elite_circles,
            'emergent_events': _detect_emergent_events(current_state, users, elite_circles),
            'summary': _calculate_simulation_summary(current_state, users, elite_circles)
        }
        
        return final_state
        
    except Exception as e:
        logger.error(f"Error in simulation {simulation_id}: {e}")
        return {'error': str(e)}

def _simulate_user_step(user: Dict[str, Any], all_users: List[Dict[str, Any]], current_time: float, time_step: float):
    """Simulate single user step."""
    # Score evolution with stochastic shocks
    base_growth = user['velocity'] * 0.1  # 10% of velocity as growth
    stochastic_shock = random.gauss(0, 0.05)  # Random social shock
    
    # Centrality drift
    centrality_decay = 0.99  # 1% decay per step
    new_centrality = user['centrality'] * centrality_decay
    
    # Update user
    user['score'] = max(0.1, user['score'] + base_growth + stochastic_shock)
    user['velocity'] = (user['score'] - user['score']) / time_step if time_step > 0 else user['velocity']
    user['acceleration'] = (user['velocity'] - user['velocity']) / time_step if time_step > 0 else user['acceleration']
    user['centrality'] = new_centrality

def _simulate_circle_step(circle: Dict[str, Any], users: List[Dict[str, Any]], current_time: float, time_step: float):
    """Simulate elite circle evolution."""
    # Get current members
    current_members = set(circle.get('members', []))
    
    # Check for member changes
    new_members = []
    lost_members = []
    
    for user in users:
        user_id = user['id']
        
        # Probability of joining/leaving based on score trajectory
        if user_id in current_members:
            # Check if user should leave
            if user['acceleration'] < -0.5:  # Strong negative acceleration
                if random.random() < 0.3:  # 30% chance
                    lost_members.append(user_id)
        else:
            # Check if user should join
            if user['acceleration'] > 0.5 and user['score'] > circle['strength'] * 0.7:
                if random.random() < 0.2:  # 20% chance
                    new_members.append(user_id)
    
    # Update circle membership
    if new_members:
        circle['members'] = list(current_members.union(new_members))
        circle['strength'] = _recalculate_circle_strength(circle['members'], users)
    
    if lost_members:
        circle['members'] = [m for m in circle['members'] if m not in lost_members]
        circle['strength'] = _recalculate_circle_strength(circle['members'], users)

def _recalculate_circle_strength(members: List[int], users: List[Dict[str, Any]]) -> float:
    """Recalculate circle strength based on current members."""
    if not members:
        return 0.0
    
    total_score = 0
    total_centrality = 0
    
    for member_id in members:
        user = next((u for u in users if u['id'] == member_id), None)
        if user:
            total_score += user['score']
            total_centrality += user['centrality']
    
    avg_score = total_score / len(members)
    avg_centrality = total_centrality / len(members)
    
    return math.log(avg_score + 1) * avg_centrality * len(members)

def _detect_emergent_events(initial_state: Dict[str, Any], final_state: List[Dict[str, Any]], final_circles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect emergent events during simulation."""
    events = []
    
    # Check for elite circle mergers
    initial_circles = {circle['circle_id']: set(circle['members']) for circle in initial_state['elite_circles']}
    final_circles = {circle['circle_id']: set(circle['members']) for circle in final_circles}
    
    for circle_id in initial_circles:
        if circle_id in final_circles:
            initial_members = initial_circles[circle_id]
            final_members = final_circles[circle_id]
            
            # Check for merger
            if len(final_members) > len(initial_members):
                merged_circles = final_members - initial_members
                events.append({
                    'type': 'circle_merger',
                    'circle_id': circle_id,
                    'new_members': list(merged_circles),
                    'strength_gain': _recalculate_circle_strength(list(final_members), final_state) - _get_circle_strength(circle_id, initial_state)
                })
            
            # Check for split
            elif len(final_members) < len(initial_members):
                lost_members = initial_members - final_members
                events.append({
                    'type': 'circle_split',
                    'circle_id': circle_id,
                    'lost_members': list(lost_members),
                    'strength_loss': _get_circle_strength(circle_id, initial_state) - _get_circle_strength(circle_id, final_state)
                })
    
    # Check for new elite circles
    for circle in final_circles:
        if circle['circle_id'] not in initial_circles:
            events.append({
                'type': 'new_elite_circle',
                'circle_id': circle['circle_id'],
                'founding_members': circle['members'],
                'initial_strength': circle['strength']
            })
    
    return events

def _get_circle_strength(circle_id: int, state: Dict[str, Any]) -> float:
    """Get circle strength from state."""
    for circle in state['elite_circles']:
        if circle['circle_id'] == circle_id:
            return circle.get('strength', 0.0)
    return 0.0

def _calculate_simulation_summary(initial_state: Dict[str, Any], final_users: List[Dict[str, Any]], final_circles: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate simulation summary metrics."""
    # User metrics
    initial_scores = [user['score'] for user in initial_state['top_users']]
    final_scores = [user['score'] for user in final_users]
    
    score_change = (sum(final_scores) - sum(initial_scores)) / len(initial_scores) if initial_scores else 0
    
    # Circle metrics
    initial_circle_count = len(initial_state['elite_circles'])
    final_circle_count = len(final_circles)
    
    return {
        'score_change': score_change,
        'user_count_change': len(final_users) - len(initial_state['top_users']),
        'circle_count_change': final_circle_count - initial_circle_count,
        'dominant_tier': _get_dominant_tier(final_users),
        'entropy_change': _calculate_entropy_change(final_users)
    }

def _aggregate_simulations(simulations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate Monte Carlo simulation results."""
    if not simulations:
        return {}
    
    # Filter out failed simulations
    valid_simulations = [s for s in simulations if 'error' not in s]
    
    if not valid_simulations:
        return {'error': 'All simulations failed'}
    
    # Calculate aggregated metrics
    score_changes = [s['summary']['score_change'] for s in valid_simulations]
    user_count_changes = [s['summary']['user_count_change'] for s in valid_simulations]
    circle_count_changes = [s['summary']['circle_count_change'] for s in valid_simulations]
    
    return {
        'total_simulations': len(valid_simulations),
        'score_change_distribution': {
            'mean': sum(score_changes) / len(score_changes),
            'std': _calculate_std(score_changes),
            'min': min(score_changes),
            'max': max(score_changes),
            'percentiles': {
                '25th': sorted(score_changes)[len(score_changes) // 4],
                '50th': sorted(score_changes)[len(score_changes) // 2],
                '75th': sorted(score_changes)[len(score_changes) * 3 // 4],
                '90th': sorted(score_changes)[len(score_changes) * 9 // 10]
            }
        },
        'probability_distributions': {
            'positive_growth': len([s for s in valid_simulations if s['summary']['score_change'] > 0]) / len(valid_simulations),
            'negative_growth': len([s for s in valid_simulations if s['summary']['score_change'] < 0]) / len(valid_simulations),
            'stagnation': len([s for s in valid_simulations if abs(s['summary']['score_change']) < 0.1]) / len(valid_simulations)
        },
        'emergent_events': {
            'circle_mergers': sum(1 for s in valid_simulations if any(e['type'] == 'circle_merger' for e in s.get('emergent_events', []))),
            'circle_splits': sum(1 for s in valid_simulations if any(e['type'] == 'circle_split' for e in s.get('emergent_events', []))),
            'new_elite_circles': sum(1 for s in valid_simulations if any(e['type'] == 'new_elite_circle' for e in s.get('emergent_events', [])))
        }
    }

def _calculate_confidence_intervals(simulations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate confidence intervals for predictions."""
    if not simulations:
        return {}
    
    valid_simulations = [s for s in simulations if 'error' not in s]
    
    # Calculate confidence intervals for key metrics
    score_changes = [s['summary']['score_change'] for s in valid_simulations]
    
    return {
        'score_change_95_ci': {
            'lower': sorted(score_changes)[len(score_changes) // 40],  # 2.5th percentile
            'upper': sorted(score_changes)[len(score_changes) * 39 // 40],  # 97.5th percentile
        },
        'confidence_level': 0.95
    }

def _calculate_current_trends(redis_cache) -> Dict[str, Any]:
    """Get current society trends."""
    try:
        # Get recent velocity changes
        velocity_history = []
        for key in redis_cache.redis.scan_iter(match="user:*:velocity"):
            try:
                velocity = float(redis_cache.redis.get(key) or 0)
                if velocity != 0:
                    velocity_history.append(velocity)
            except Exception:
                continue
        
        if not velocity_history:
            return {}
        
        # Calculate trend metrics
        avg_velocity = sum(velocity_history) / len(velocity_history)
        variance = _calculate_variance(velocity_history)
        volatility = math.sqrt(variance)
        
        # Determine dominant trend
        positive_count = sum(1 for v in velocity_history if v > 0.1)
        negative_count = sum(1 for v in velocity_history if v < -0.1)
        
        if positive_count > negative_count:
            dominant_trend = 'growth'
        elif negative_count > positive_count:
            dominant_trend = 'decline'
        else:
            dominant_trend = 'stable'
        
        return {
            'dominant_trend': dominant_trend,
            'volatility': volatility,
            'entropy': _calculate_entropy(velocity_history),
            'data_points': len(velocity_history)
        }
        
    except Exception as e:
        logger.error(f"Error calculating trends: {e}")
        return {}

def _calculate_prediction_accuracy(latest_simulation: Dict[str, Any]) -> float:
    """Calculate prediction accuracy based on simulation vs reality."""
    try:
        # This would compare simulation predictions with actual outcomes
        # For now, return a placeholder confidence score
        if 'error' in latest_simulation:
            return 0.0
        
        # Simple accuracy metric based on simulation consistency
        return 0.75  # Placeholder: 75% confidence
        
    except Exception:
        return 0.0

def _get_dominant_tier(users: List[Dict[str, Any]]) -> str:
    """Get dominant tier among users."""
    if not users:
        return 'Iron'
    
    tier_counts = {}
    for user in users:
        tier = user.get('tier', 'Iron')
        tier_counts[tier] = tier_counts.get(tier, 0) + 1
    
    return max(tier_counts.keys(), key=lambda k: tier_counts.get(k, 0))

def _calculate_entropy_change(users: List[Dict[str, Any]]) -> float:
    """Calculate change in entropy."""
    if not users:
        return 0.0
    
    # Simple entropy based on score distribution
    scores = [user.get('score', 0) for user in users]
    if len(scores) < 2:
        return 0.0
    
    mean_score = sum(scores) / len(scores)
    variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
    
    return variance  # Higher variance = higher entropy

def _calculate_std(values: List[float]) -> float:
    """Calculate standard deviation."""
    if len(values) < 2:
        return 0.0
    
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(variance)

def _determine_society_phase(latest_simulation: Dict[str, Any]) -> str:
    """Determine current society evolution phase."""
    if 'error' in latest_simulation:
        return 'error'
    
    summary = latest_simulation.get('summary', {})
    
    score_change = summary.get('score_change', 0)
    circle_change = summary.get('circle_count_change', 0)
    
    if score_change > 1.0 and circle_change > 0:
        return 'expansion'
    elif score_change > 0.5 and circle_change == 0:
        return 'consolidation'
    elif score_change < -0.5:
        return 'contraction'
    else:
        return 'stable'
