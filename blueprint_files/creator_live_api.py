"""
Creator Live Telemetry API
Real-time listener tracking and reward projections for creators
"""

from flask import Blueprint, request, jsonify, Response
from datetime import datetime, timedelta
import json
from collections import defaultdict

creator_live_bp = Blueprint('creator_live', __name__)

# In-memory store for active listeners (use Redis in production)
active_listeners = defaultdict(dict)
track_aggregates = defaultdict(lambda: {
    'total_seconds': 0,
    'listener_count': 0,
    'mccc_earned': 0,
    'gas_burned': 0,
    'fuel_earned': 0
})

# Your existing per-second rates (from your current system)
CREATOR_MCCC_RATE = 0.000002  # Positive for creators
CREATOR_GAS_RATE = -0.000005  # Negative (gas burn)
CREATOR_FUEL_RATE = 0.00001    # Positive for creators

@creator_live_bp.route('/api/live/ping', methods=['POST'])
def live_ping():
    """Listener heartbeat - lightweight ping for presence tracking"""
    data = request.get_json() or {}
    
    track_id = data.get('track_id')
    position_sec = data.get('position_sec', 0)
    is_playing = data.get('is_playing', False)
    volume = data.get('volume', 1.0)
    client_ts = data.get('client_ts')
    
    # Update listener state
    session_key = f"{track_id}:{request.remote_addr}"
    active_listeners[session_key] = {
        'last_seen': datetime.utcnow(),
        'position_sec': position_sec,
        'is_playing': is_playing,
        'volume': volume,
        'client_ts': client_ts
    }
    
    # Update track aggregates
    if track_id:
        track_aggregates[track_id]['total_seconds'] += 0.1  # Approximate since last ping
        track_aggregates[track_id]['listener_count'] = len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")])
        
        # Calculate projected rewards
        seconds_streamed = track_aggregates[track_id]['total_seconds']
        track_aggregates[track_id]['mccc_earned'] = seconds_streamed * CREATOR_MCCC_RATE
        track_aggregates[track_id]['gas_burned'] = seconds_streamed * CREATOR_GAS_RATE  # Negative
        track_aggregates[track_id]['fuel_earned'] = seconds_streamed * CREATOR_FUEL_RATE
    
    return jsonify({'status': 'pong'})

@creator_live_bp.route('/api/creator/live/snapshot', methods=['GET'])
def live_snapshot():
    """Get current live telemetry for a specific track or all tracks"""
    track_id = request.args.get('track_id')
    
    if track_id:
        # Single track snapshot
        track_data = dict(track_aggregates[track_id])
        track_data['concurrent_listeners'] = len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")])
        
        # Calculate per-minute rates
        total_seconds = track_data['total_seconds']
        if total_seconds > 0:
            minutes_elapsed = total_seconds / 60
            track_data['mccc_per_minute'] = (track_data['mccc_earned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0
            track_data['gas_per_minute'] = (track_data['gas_burned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0
            track_data['fuel_per_minute'] = (track_data['fuel_earned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0
        else:
            track_data['mccc_per_minute'] = 0
            track_data['gas_per_minute'] = 0
            track_data['fuel_per_minute'] = 0
        
        return jsonify(track_data)
    else:
        # Global snapshot - all tracks
        global_data = {
            'total_concurrent_listeners': sum(len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")]) for track_id in track_aggregates.keys()),
            'tracks': {}
        }
        
        for track_id, data in track_aggregates.items():
            concurrent_listeners = len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")])
            total_seconds = data['total_seconds']
            
            if total_seconds > 0:
                minutes_elapsed = total_seconds / 60
                global_data['tracks'][track_id] = {
                    'concurrent_listeners': concurrent_listeners,
                    'total_seconds': total_seconds,
                    'mccc_earned': data['mccc_earned'],
                    'gas_burned': data['gas_burned'],
                    'fuel_earned': data['fuel_earned'],
                    'mccc_per_minute': (data['mccc_earned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0,
                    'gas_per_minute': (data['gas_burned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0,
                    'fuel_per_minute': (data['fuel_earned'] / minutes_elapsed) * 60 if minutes_elapsed > 0 else 0
                }
        
        return jsonify(global_data)

@creator_live_bp.route('/api/creator/live/stream', methods=['GET'])
def live_stream():
    """SSE stream for real-time updates - simplest option"""
    track_id = request.args.get('track_id')
    
    def generate():
        while True:
            if track_id:
                track_data = dict(track_aggregates[track_id])
                track_data['concurrent_listeners'] = len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")])
                track_data['timestamp'] = datetime.utcnow().isoformat()
                
                yield f"data: {json.dumps(track_data)}\n\n"
            else:
                # Global stream
                global_data = {
                    'total_concurrent_listeners': sum(len([k for k in active_listeners.keys() if k.startswith(f"{track_id}:")]) for track_id in track_aggregates.keys()),
                    'timestamp': datetime.utcnow().isoformat()
                }
                yield f"data: {json.dumps(global_data)}\n\n"
    
    return Response(generate(), mimetype="text/event-stream")
