"""
WebSocket API routes module
Handles WebSocket connections and real-time communications
"""

from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from datetime import datetime
import json

from blockchain_models import db, User, LiveSession

# Create blueprint
websocket_bp = Blueprint('websocket', __name__, url_prefix='/api/websocket')


@websocket_bp.route('/werbespot', methods=['POST'])
@login_required
def api_werbespot():
    """Send message to Werbespot from live session"""
    try:
        # Find active live session for current user (host)
        session = LiveSession.query.filter_by(
            is_active=True,
            host_id=current_user.id
        ).order_by(LiveSession.start_time.desc()).first()

        if not session:
            return jsonify({"error": "No active live session found"}), 404

        data = request.get_json()
        message = data.get("message", "").strip()

        if not message:
            return jsonify({"error": "No message provided"}), 400

        # Cost to send Werbespot: e.g. 10 MCCC tokens
        cost = 10

        if current_user.mccc_balance < cost:
            return jsonify({"error": "Insufficient balance"}), 400

        # Deduct tokens
        current_user.mccc_balance -= cost
        db.session.commit()

        # TODO: Broadcast announcement via websocket or other mechanism here

        return jsonify({
            "success": True, 
            "message": message,
            "session_id": session.id,
            "cost": cost
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/connect/<session_id>', methods=['GET'])
@login_required
def websocket_connect(session_id):
    """WebSocket connection endpoint for live session"""
    try:
        session = LiveSession.query.get(session_id)
        if not session or not session.is_active:
            return jsonify({"error": "Session not found or inactive"}), 404

        # Check if user has access to this session
        if session.host_id != current_user.id:
            # Check if user is in session viewers
            return jsonify({
                "success": True,
                "session_id": session_id,
                "title": session.title,
                "description": session.description,
                "host_id": session.host_id,
                "is_host": False,
                "websocket_url": f"ws://localhost:5000/ws/{session_id}"
            })
        else:
            return jsonify({
                "success": True,
                "session_id": session_id,
                "title": session.title,
                "description": session.description,
                "host_id": session.host_id,
                "is_host": True,
                "websocket_url": f"ws://localhost:5000/ws/{session_id}",
                "host_controls": True
            })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/send-message/<session_id>', methods=['POST'])
@login_required
def websocket_send_message(session_id):
    """Send message via WebSocket to live session"""
    try:
        session = LiveSession.query.get(session_id)
        if not session or not session.is_active:
            return jsonify({"error": "Session not found or inactive"}), 404

        # Check if user can send messages
        if session.host_id != current_user.id:
            # Check if user is in session viewers
            return jsonify({"error": "Not authorized to send messages"}), 403

        data = request.get_json()
        message = data.get("message", "").strip()
        message_type = data.get("type", "text")

        if not message:
            return jsonify({"error": "No message provided"}), 400

        # Broadcast message to all WebSocket connections
        broadcast_message = {
            "type": "message",
            "session_id": session_id,
            "sender_id": current_user.id,
            "sender_username": current_user.username,
            "message": message,
            "message_type": message_type,
            "timestamp": datetime.utcnow().isoformat()
        }

        # TODO: Implement actual WebSocket broadcasting
        # websocket_manager.broadcast(session_id, broadcast_message)

        return jsonify({
            "success": True,
            "message": "Message sent",
            "broadcast_data": broadcast_message
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/viewers/<session_id>', methods=['GET'])
@login_required
def websocket_viewers(session_id):
    """Get current viewers for live session"""
    try:
        session = LiveSession.query.get(session_id)
        if not session or not session.is_active:
            return jsonify({"error": "Session not found or inactive"}), 404

        # Get current viewers (simplified - would come from WebSocket manager)
        viewers = [
            {
                "user_id": current_user.id,
                "username": current_user.username,
                "joined_at": datetime.utcnow().isoformat(),
                "is_host": session.host_id == current_user.id
            }
        ]

        return jsonify({
            "success": True,
            "session_id": session_id,
            "viewers_count": len(viewers),
            "viewers": viewers
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/status/<session_id>', methods=['GET'])
@login_required
def websocket_status(session_id):
    """Get WebSocket status for live session"""
    try:
        session = LiveSession.query.get(session_id)
        if not session:
            return jsonify({"error": "Session not found"}), 404

        return jsonify({
            "success": True,
            "session_id": session_id,
            "is_active": session.is_active,
            "viewers_count": session.viewers_count or 0,
            "host_id": session.host_id,
            "start_time": session.start_time.isoformat() if session.start_time else None,
            "websocket_enabled": True,
            "connection_count": 10  # Mock data - would come from WebSocket manager
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/disconnect/<session_id>', methods=['POST'])
@login_required
def websocket_disconnect(session_id):
    """Handle WebSocket disconnection"""
    try:
        session = LiveSession.query.get(session_id)
        if not session:
            return jsonify({"error": "Session not found"}), 404

        # Update viewer count if not host
        if session.host_id != current_user.id:
            session.viewers_count = max(0, (session.viewers_count or 0) - 1)
            db.session.commit()

        # TODO: Remove WebSocket connection from manager
        # websocket_manager.remove_connection(session_id, current_user.id)

        return jsonify({
            "success": True,
            "message": "Disconnected successfully",
            "session_id": session_id
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@websocket_bp.route('/broadcast/<session_id>', methods=['POST'])
@login_required
def websocket_broadcast(session_id):
    """Broadcast message to all WebSocket connections in session"""
    try:
        session = LiveSession.query.get(session_id)
        if not session or not session.is_active:
            return jsonify({"error": "Session not found or inactive"}), 404

        # Only host can broadcast to all
        if session.host_id != current_user.id:
            return jsonify({"error": "Only host can broadcast"}), 403

        data = request.get_json()
        message = data.get("message", "").strip()
        broadcast_type = data.get("type", "announcement")

        if not message:
            return jsonify({"error": "No message provided"}), 400

        # Create broadcast message
        broadcast_data = {
            "type": "broadcast",
            "session_id": session_id,
            "sender_id": current_user.id,
            "sender_username": current_user.username,
            "message": message,
            "broadcast_type": broadcast_type,
            "timestamp": datetime.utcnow().isoformat()
        }

        # TODO: Implement actual WebSocket broadcasting
        # websocket_manager.broadcast_to_all(session_id, broadcast_data)

        return jsonify({
            "success": True,
            "message": "Broadcast sent",
            "broadcast_data": broadcast_data
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Helper functions
def safe_commit(session):
    """Safe database commit with error handling"""
    try:
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        return False


def get_session_viewers(session_id):
    """Get current viewers for a session"""
    # This would integrate with WebSocket manager
    return []


def broadcast_to_session(session_id, message_data):
    """Broadcast message to all connections in session"""
    # This would integrate with WebSocket manager
    pass


def remove_websocket_connection(session_id, user_id):
    """Remove WebSocket connection from manager"""
    # This would integrate with WebSocket manager
    pass
