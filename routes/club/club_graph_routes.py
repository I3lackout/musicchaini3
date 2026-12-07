"""
CLUB Graph Visualization Routes
API endpoints for High-Society network visualization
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
from musicchain.core.club_scoring_engine import club_scoring_engine

logger = logging.getLogger(__name__)

# Create blueprint
club_graph_bp = Blueprint('club_graph', __name__)

@club_graph_bp.route('/graph/nodes', methods=['GET'])
def get_graph_nodes():
    """Get all nodes for graph visualization with CLUB scores and tiers."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get top users from leaderboard
        leaderboard = redis_cache.redis.zrevrange("leaderboard:club:all", 0, 100, withscores=True)
        
        nodes = []
        for i, (member, score) in enumerate(leaderboard):
            try:
                user_id = int(member.split(':')[1])
                
                # Get user data
                user = db.session.query(User).filter(User.id == user_id).first()
                
                # Get CLUB scores
                club_data = redis_cache.redis.hgetall(f"user:{user_id}:scores") or {}
                influence_sources = redis_cache.redis.zrevrange(f"user:{user_id}:influence_sources", 0, 5, withscores=True)
                
                # Parse influence sources
                influence_list = []
                for source_member, contribution in influence_sources:
                    influence_list.append({
                        'user_id': int(source_member.split(':')[1]),
                        'contribution': float(contribution)
                    })
                
                node_data = {
                    'id': user_id,
                    'username': user.username if user else f'User {user_id}',
                    'club_score': float(club_data.get(b'final', 0)),
                    'tier': club_data.get(b'tier', 'Iron'),
                    'rank': i + 1,
                    'components': {
                        'econ': float(club_data.get(b'econ_value', 0)),
                        'centrality': float(club_data.get(b'centrality', 0)),
                        'social': float(club_data.get(b'social_signal', 0)),
                        'trust': float(club_data.get(b'trust_weight', 1.0))
                    },
                    'influence_sources': influence_list,
                    'cluster': club_data.get(b'cluster', None)
                }
                
                nodes.append(node_data)
                
            except Exception as e:
                logger.error(f"Error processing node {member}: {e}")
                continue
        
        return jsonify({
            'nodes': nodes,
            'total_nodes': len(nodes),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting graph nodes: {e}")
        return jsonify({'error': 'Unable to fetch graph nodes'}), 500

@club_graph_bp.route('/graph/edges', methods=['GET'])
def get_graph_edges():
    """Get all edges for graph visualization with interaction types and weights."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get edge data from Redis
        edges = []
        
        # Get all user edge data
        for key in redis_cache.redis.scan_iter(match="user:*:edges"):
            try:
                user_id = key.split(':')[1]
                edge_data = redis_cache.redis.hgetall(key) or {}
                
                for target_id, weight in edge_data.items():
                    edges.append({
                        'source': int(user_id),
                        'target': int(target_id),
                        'weight': float(weight),
                        'type': 'interaction'  # Default type
                    })
                    
            except Exception as e:
                logger.error(f"Error processing edges for {key}: {e}")
                continue
        
        return jsonify({
            'edges': edges,
            'total_edges': len(edges),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting graph edges: {e}")
        return jsonify({'error': 'Unable to fetch graph edges'}), 500

@club_graph_bp.route('/graph/clusters', methods=['GET'])
def get_graph_clusters():
    """Get cluster information for graph visualization."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get cluster data from Redis
        clusters = {}
        
        for key in redis_cache.redis.scan_iter(match="cluster:*"):
            try:
                cluster_id = key.split(':')[1]
                cluster_nodes = redis_cache.redis.smembers(cluster_id) or []
                
                clusters[cluster_id] = {
                    'id': cluster_id,
                    'nodes': [int(node_id) for node_id in cluster_nodes],
                    'node_count': len(cluster_nodes)
                }
                
            except Exception as e:
                logger.error(f"Error processing cluster {key}: {e}")
                continue
        
        return jsonify({
            'clusters': clusters,
            'total_clusters': len(clusters),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting graph clusters: {e}")
        return jsonify({'error': 'Unable to fetch graph clusters'}), 500

@club_graph_bp.route('/user/<int:user_id>/network', methods=['GET'])
def get_user_network(user_id: int):
    """Get expanded ego network for a specific user."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get user data
        user = db.session.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get direct connections
        direct_edges = redis_cache.redis.hgetall(f"user:{user_id}:edges") or {}
        
        # Get 2-hop connections
        ego_network = {
            'center_user': {
                'id': user_id,
                'username': user.username,
                'club_score': float(redis_cache.redis.hget(f"user:{user_id}:scores", {}).get(b'final', 0)),
                'tier': redis_cache.redis.hget(f"user:{user_id}:scores", {}).get(b'tier', 'Iron')
            },
            'direct_connections': [],
            'second_hop_connections': []
        }
        
        # Process direct connections
        for target_id, weight in direct_edges.items():
            target_user = db.session.query(User).filter(User.id == int(target_id)).first()
            if target_user:
                target_score = float(redis_cache.redis.hget(f"user:{target_id}:scores", {}).get(b'final', 0))
                
                ego_network['direct_connections'].append({
                    'user_id': int(target_id),
                    'username': target_user.username,
                    'club_score': target_score,
                    'weight': float(weight),
                    'relationship_strength': float(weight) * 100  # Normalized strength
                })
        
        # Get influence sources
        influence_sources = redis_cache.redis.zrevrange(f"user:{user_id}:influence_sources", 0, 10, withscores=True)
        
        ego_network['influence_sources'] = []
        for source_member, contribution in influence_sources:
            source_id = int(source_member.split(':')[1])
            source_user = db.session.query(User).filter(User.id == source_id).first()
            if source_user:
                ego_network['influence_sources'].append({
                    'user_id': source_id,
                    'username': source_user.username,
                    'contribution': float(contribution),
                    'relationship_type': 'influence_source'
                })
        
        return jsonify({
            'ego_network': ego_network,
            'network_depth': 2,
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting user network: {e}")
        return jsonify({'error': 'Unable to fetch user network'}), 500

@club_graph_bp.route('/analytics/overview', methods=['GET'])
def get_graph_analytics():
    """Get graph analytics for visualization dashboard."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get global statistics
        total_users = redis_cache.redis.zcard("leaderboard:club:all")
        total_edges = len(list(redis_cache.redis.scan_iter(match="user:*:edges")))
        
        # Get tier distribution
        tier_counts = {}
        for tier in ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir', 'Pearl']:
            count = redis_cache.redis.scard(f"tier:{tier}")
            tier_counts[tier] = count
        
        # Get score distribution
        score_ranges = {
            '0-50': 0, '50-150': 0, '150-500': 0, '500-1200': 0,
            '1200-2500': 0, '2500-5000': 0, '5000-10000': 0, '10000+': 0
        }
        
        # Sample users for score distribution
        leaderboard = redis_cache.redis.zrevrange("leaderboard:club:all", 0, 1000, withscores=True)
        for member, score in leaderboard:
            score_float = float(score)
            if score_float < 50:
                score_ranges['0-50'] += 1
            elif score_float < 150:
                score_ranges['50-150'] += 1
            elif score_float < 500:
                score_ranges['150-500'] += 1
            elif score_float < 1200:
                score_ranges['500-1200'] += 1
            elif score_float < 2500:
                score_ranges['1200-2500'] += 1
            elif score_float < 5000:
                score_ranges['2500-5000'] += 1
            else:
                score_ranges['5000-10000'] += 1
            if score_float >= 10000:
                score_ranges['10000+'] += 1
        
        return jsonify({
            'graph_statistics': {
                'total_users': total_users,
                'total_edges': total_edges,
                'average_edges_per_user': total_edges / max(total_users, 1),
                'network_density': total_edges / (total_users * (total_users - 1)) if total_users > 1 else 0
            },
            'tier_distribution': tier_counts,
            'score_distribution': score_ranges,
            'top_scores': {
                'rank_1': float(leaderboard[0][1]) if len(leaderboard) > 0 else 0,
                'rank_10': float(leaderboard[9][1]) if len(leaderboard) > 9 else 0,
                'rank_100': float(leaderboard[99][1]) if len(leaderboard) > 99 else 0
            },
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting graph analytics: {e}")
        return jsonify({'error': 'Unable to fetch graph analytics'}), 500

@club_graph_bp.route('/realtime/events', methods=['GET'])
def get_realtime_events():
    """Get recent events for real-time visualization."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get recent events from Redis streams
        events = []
        
        # Get last 50 events from stream
        stream_events = redis_cache.redis.xrange("stream:tia_events", max=50, count=50)
        
        for event_data in stream_events:
            try:
                event_id = event_data[0].decode('utf-8')
                event_fields = event_data[1].decode('utf-8')
                
                # Parse event data (simplified)
                events.append({
                    'id': event_id,
                    'timestamp': event_fields.get('timestamp', ''),
                    'type': event_fields.get('type', 'unknown'),
                    'user_id': event_fields.get('user_id', 0),
                    'target_id': event_fields.get('target_id', 0),
                    'value': float(event_fields.get('value', 0))
                })
                
            except Exception as e:
                logger.error(f"Error processing event {event_data}: {e}")
                continue
        
        return jsonify({
            'events': events,
            'total_events': len(events),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting realtime events: {e}")
        return jsonify({'error': 'Unable to fetch realtime events'}), 500

@club_graph_bp.route('/graph/optimized', methods=['GET'])
def get_optimized_graph():
    """Get graph-optimized data for high-performance visualization."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        # Get top nodes with pre-assembled UI metadata
        top_nodes = []
        leaderboard = redis_cache.redis.zrevrange("leaderboard:club:all", 0, 200, withscores=True)
        
        for member, score in leaderboard:
            try:
                user_id = int(member.split(':')[1])
                
                # Get pre-assembled UI node data
                ui_node = redis_cache.redis.hgetall(f"user:{user_id}:ui_node") or {}
                
                if not ui_node:
                    # Fallback to individual Redis calls
                    scores = redis_cache.redis.hgetall(f"user:{user_id}:scores") or {}
                    edges_out = redis_cache.redis.zrevrange(f"user:{user_id}:edges_out", 0, 20, withscores=True)
                    edges_in = redis_cache.redis.zrevrange(f"user:{user_id}:edges_in", 0, 20, withscores=True)
                    
                    # Calculate velocity
                    velocity_7d = float(scores.get(b'7d', 0)) - float(scores.get(b'30d', 0))
                    
                    ui_node = {
                        'id': user_id,
                        'username': scores.get(b'username', f'User {user_id}'),
                        'score': float(scores.get(b'final', 0)),
                        'centrality': float(scores.get(b'centrality', 0)),
                        'tier': scores.get(b'tier', 'Iron'),
                        'velocity': velocity_7d,
                        'trend': 'up' if velocity_7d > 1.0 else 'down' if velocity_7d < -1.0 else 'stable',
                        'x': float(ui_node.get(b'x', 400)),
                        'y': float(ui_node.get(b'y', 300)),
                        'edges_out': [{'target': int(edge.split(':')[1]), 'weight': float(weight)} for edge, weight in edges_out],
                        'edges_in': [{'source': int(edge.split(':')[1]), 'weight': float(weight)} for edge, weight in edges_in],
                        'last_active': int(scores.get(b'last_update', time.time()))
                    }
                
                top_nodes.append(ui_node)
                
            except Exception as e:
                logger.error(f"Error processing node {member}: {e}")
                continue
        
        # Get edges for top nodes only (graph-native optimization)
        top_node_ids = [str(node['id']) for node in top_nodes]
        optimized_edges = []
        
        for key in redis_cache.redis.scan_iter(match="user:*:edges"):
            try:
                user_id = key.split(':')[1]
                if user_id in top_node_ids:
                    edge_data = redis_cache.redis.hgetall(key) or {}
                    for target_id, weight in edge_data.items():
                        if target_id in top_node_ids:
                            optimized_edges.append({
                                'source': int(user_id),
                                'target': int(target_id),
                                'weight': float(weight)
                            })
            except Exception as e:
                logger.error(f"Error processing edges for {key}: {e}")
                continue
        
        return jsonify({
            'nodes': top_nodes,
            'edges': optimized_edges,
            'graph_metadata': {
                'total_nodes': len(top_nodes),
                'total_edges': len(optimized_edges),
                'render_mode': 'optimized',
                'performance_tier': 'top_200'
            },
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting optimized graph: {e}")
        return jsonify({'error': 'Unable to fetch optimized graph'}), 500

@club_graph_bp.route('/flow/today', methods=['GET'])
def get_today_flow():
    """Get today's influence flow for visualization."""
    try:
        redis_cache = get_redis_cache()
        if not redis_cache:
            return jsonify({'error': 'Service temporarily unavailable'}), 503
        
        today = datetime.utcnow().strftime("%Y%m%d")
        flows = []
        
        # Get flow data for today
        for key in redis_cache.redis.scan_iter(match=f"flow:*:{today}"):
            try:
                parts = key.split(':')
                if len(parts) >= 3:
                    source_id = parts[1]
                    target_id = parts[2]
                    
                    # Get flow events
                    flow_events = redis_cache.redis.zrevrange(key, 0, 50, withscores=True)
                    total_flow = sum(float(score) for _, score in flow_events)
                    
                    flows.append({
                        'source_id': int(source_id),
                        'target_id': int(target_id),
                        'total_flow': total_flow,
                        'event_count': len(flow_events),
                        'top_contributors': [
                            {'user_id': int(event.split(':')[1]), 'contribution': float(score)}
                            for event, score in flow_events[:5]
                        ]
                    })
            except Exception as e:
                logger.error(f"Error processing flow {key}: {e}")
                continue
        
        return jsonify({
            'flows': flows,
            'date': today,
            'total_flows': len(flows),
            'timestamp': redis_cache.redis.time() if redis_cache.redis else None
        })
        
    except Exception as e:
        logger.error(f"Error getting today's flow: {e}")
        return jsonify({'error': 'Unable to fetch flow data'}), 500
