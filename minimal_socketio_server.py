#!/usr/bin/env python3
"""
Minimal Socket.IO server for testing live session functionality
"""
from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO, emit
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'test-secret-key'

# Initialize SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Socket.IO Event Handlers for Live Sessions
@socketio.on('connect', namespace='/live-session')
def handle_connect():
    """Handle client connection to live session namespace"""
    print(f"Client connected to live session: {request.sid}")
    emit('connected', {'message': 'Connected to live session server'}, namespace='/live-session')

@socketio.on('disconnect', namespace='/live-session')
def handle_disconnect():
    """Handle client disconnection from live session namespace"""
    print(f"Client disconnected from live session: {request.sid}")

@socketio.on('ping_ack', namespace='/live-session')
def handle_ping_ack(data):
    """Handle ping_ack test for ACK plumbing verification"""
    print(f"📩 ping_ack on /live-session: {data} sid={request.sid}")
    return {"ok": True, "sid": request.sid, "ns": "/live-session"}

@socketio.on('join-session', namespace='/live-session')
def handle_join_session(data):
    """Handle joining a live session"""
    print(f"Join session request: {data}")
    
    session_id = data.get('session_id') or data.get('sessionId')
    user_id = data.get('user_id') or data.get('userId')
    role = data.get('role', 'viewer')
    
    if not session_id or not user_id:
        emit('join-session-response', {
            'success': False,
            'error': 'missing_session_id' if not session_id else 'missing_user_id',
            'details': 'Required parameters missing'
        }, namespace='/live-session')
        return
    
    # For testing, accept any session
    emit('join-session-response', {
        'success': True,
        'session_id': session_id,
        'user_id': user_id,
        'role': role,
        'viewer_count': 1,
        'message': 'Successfully joined session'
    }, namespace='/live-session')

@socketio.on('join_live_session', namespace='/live-session')
def handle_join_live_session(data):
    """Handle joining a live session (newer format)"""
    print(f"🚪 join_live_session request: {data}")
    
    session_id = data.get('session_id') or data.get('sessionId')
    user_id = data.get('user_id') or data.get('userId') or request.sid
    role = data.get('role', 'viewer')
    display_name = data.get('display_name', 'Viewer')
    
    if not session_id:
        print("❌ Missing session_id in join_live_session")
        return {"ok": False, "error": "missing session_id"}
    
    # Join the room for this session
    from flask_socketio import join_room
    join_room(f'live:{session_id}')
    
    print(f"✅ {role} {display_name} ({user_id}) joined session {session_id}")
    
    # Return success acknowledgment
    response = {
        "ok": True,
        "session_id": session_id,
        "role": role,
        "viewer_count": 1,
        "message": f"Successfully joined as {role}",
        "room": f'live:{session_id}'
    }
    
    emit('join_live_session_response', response, namespace='/live-session')
    return response

# WebRTC Event Handlers
@socketio.on('viewer_request_offer', namespace='/live-session')
def handle_viewer_request_offer(data):
    """Handle viewer requesting WebRTC offer from host"""
    session_id = data.get('session_id') or data.get('sessionId')
    viewer_sid = request.sid
    
    print(f"📡 viewer_request_offer: sid={viewer_sid} session_id={session_id}")
    
    if not session_id:
        print("❌ Missing session_id in viewer_request_offer")
        return {"ok": False, "error": "missing session_id"}
    
    # For testing, simulate host response
    print(f"🎯 Simulating host response for viewer {viewer_sid}")
    emit('viewer_request_offer', {
        'viewer_sid': viewer_sid,
        'session_id': session_id
    }, namespace='/live-session')
    
    return {"ok": True, "message": "Host request simulated"}

@socketio.on('host_offer', namespace='/live-session')
def handle_host_offer(data):
    """Handle host sending WebRTC offer directly to viewer"""
    viewer_sid = data.get('viewer_sid')
    offer = data.get('offer')
    session_id = data.get('session_id')
    
    print(f"🎯 host_offer: from host to {viewer_sid} for session {session_id}")
    
    if not viewer_sid or not offer:
        print("❌ Missing viewer_sid or offer in host_offer")
        return {"ok": False, "error": "missing_required_data"}
    
    # Forward offer to specific viewer
    emit("host_offer", {
        'offer': offer,
        'session_id': session_id,
        'from_host': True
    }, room=viewer_sid, namespace="/live-session")
    
    return {"ok": True}

@socketio.on('viewer_answer', namespace='/live-session')
def handle_viewer_answer(data):
    """Handle viewer sending WebRTC answer back to host"""
    session_id = data.get('session_id')
    answer = data.get('answer')
    viewer_sid = request.sid
    
    print(f"📡 viewer_answer: from {viewer_sid} for session {session_id}")
    
    if not session_id or not answer:
        print("❌ Missing session_id or answer in viewer_answer")
        return {"ok": False, "error": "missing_required_data"}
    
    # For testing, simulate host receiving answer
    print(f"🎯 Simulating host receiving answer from {viewer_sid}")
    
    return {"ok": True}

@socketio.on('ice_candidate', namespace='/live-session')
def handle_ice_candidate(data):
    """Handle ICE candidates between host and viewer"""
    session_id = data.get('session_id')
    candidate = data.get('candidate')
    sender_sid = request.sid
    
    print(f"🧊 ice_candidate: from {sender_sid} for session {session_id}")
    
    if not session_id or not candidate:
        print("❌ Missing session_id or candidate in ice_candidate")
        return {"ok": False, "error": "missing_required_data"}
    
    # For testing, broadcast to other participants
    print(f"🎯 Broadcasting ICE candidate to session {session_id}")
    emit("ice_candidate", {
        'candidate': candidate,
        'session_id': session_id,
        'sender_sid': sender_sid
    }, room=f'live:{session_id}', namespace="/live-session", include_self=False)
    
    return {"ok": True}

@socketio.on('viewer_ready', namespace='/live-session')
def handle_viewer_ready(data):
    """Handle viewer ready notification"""
    session_id = data.get('session_id') or data.get('sessionId')
    viewer_sid = request.sid
    
    print(f"👀 viewer_ready: sid={viewer_sid} session_id={session_id}")
    
    if not session_id:
        print("❌ Missing session_id in viewer_ready")
        return {"ok": False, "error": "missing session_id"}
    
    # For testing, simulate host notification
    print(f"🎯 Simulating host notification for viewer {viewer_sid}")
    emit("viewer_joined", {"viewer_sid": viewer_sid}, room=f'live:{session_id}', namespace="/live-session")
    
    return {"ok": True}

@app.route('/test_viewer_connection')
def test_viewer_connection():
    """Serve the viewer connection test page"""
    return app.send_static_file('test_viewer_connection.html')

@app.route('/live_session_view/<session_id>')
def live_session_view(session_id):
    """Serve the live session view page"""
    return render_template('live_session_view.html', session_id=session_id)

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'socketio': True})

if __name__ == '__main__':
    print("🚀 Starting minimal Socket.IO server for testing")
    print("📡 Socket.IO available on: http://localhost:5000")
    print("🔌 Live session namespace: /live-session")
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
