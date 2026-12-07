#!/usr/bin/env python3
"""
Socket.IO Connection Test Script
Run this to verify Socket.IO server is working properly
"""

import eventlet
eventlet.monkey_patch()

from flask import Flask
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config['SECRET_KEY'] = 'test-secret'

# Initialize SocketIO with eventlet
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

@app.route('/')
def index():
    return '<h1>Socket.IO Test Server Running</h1><p>Check console for connection logs</p>'

@socketio.on('connect', namespace='/live-session')
def handle_connect():
    print(f"✅ Client connected to live session: {request.sid}")
    emit('connected', {'message': 'Connected to live session server'}, namespace='/live-session')

@socketio.on('disconnect', namespace='/live-session')
def handle_disconnect():
    print(f"❌ Client disconnected from live session: {request.sid}")

@socketio.on('test_message', namespace='/live-session')
def handle_test_message(data):
    print(f"📨 Received test message: {data}")
    emit('test_response', {'echo': data, 'server_time': eventlet.time.time()}, namespace='/live-session')

if __name__ == '__main__':
    print("🚀 Starting Socket.IO test server on http://localhost:5000")
    print("📡 Using eventlet async_mode for WebSocket support")
    print("🔌 Namespace: /live-session")
    print("\n📝 Test with this HTML:")
    print("""
    <script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>
    <script>
        const socket = io('http://localhost:5000/live-session');
        socket.on('connected', (data) => console.log('Connected:', data));
        socket.on('test_response', (data) => console.log('Response:', data));
        socket.on('connect', () => {
            console.log('Socket connected with ID:', socket.id);
            socket.emit('test_message', {hello: 'world'});
        });
        socket.on('connect_error', (err) => console.error('Connection error:', err));
    </script>
    """)
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
