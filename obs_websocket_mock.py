#!/usr/bin/env python3
"""
Simple OBS WebSocket simulator for testing automation
This creates a mock WebSocket server on port 4444 to test the automation API
"""

import asyncio
import websockets
import json
import threading
import time

async def handle_websocket(websocket, path):
    """Handle WebSocket connections"""
    print(f"🔗 New WebSocket connection from {websocket.remote_address}")
    
    try:
        # Send initial connection message
        await websocket.send(json.dumps({
            "message-type": "hello",
            "obs-websocket-version": "4.9.1",
            "rpc-version": 1
        }))
        
        # Handle messages
        async for message in websocket:
            try:
                data = json.loads(message)
                print(f"📨 Received: {data}")
                
                # Send appropriate response
                if data.get("request-type") == "GetVersion":
                    response = {
                        "message-type": "reply",
                        "request-type": "GetVersion",
                        "obs-websocket-version": "4.9.1",
                        "obs-studio-version": "29.0.2",
                        "rpc-version": 1,
                        "platform": "linux"
                    }
                elif data.get("request-type") == "GetStreamingStatus":
                    response = {
                        "message-type": "reply",
                        "request-type": "GetStreamingStatus",
                        "streaming": False,
                        "recording": False,
                        "recording-paused": False
                    }
                else:
                    response = {
                        "message-type": "reply",
                        "request-type": data.get("request-type", "unknown"),
                        "status": "ok"
                    }
                
                await websocket.send(json.dumps(response))
                print(f"📤 Sent: {response}")
                
            except json.JSONDecodeError:
                print(f"❌ Invalid JSON: {message}")
                await websocket.send(json.dumps({
                    "error": "Invalid JSON"
                }))
                
    except websockets.exceptions.ConnectionClosed:
        print(f"🔌 WebSocket connection closed")
    except Exception as e:
        print(f"❌ WebSocket error: {e}")

def start_obs_websocket_mock():
    """Start the mock OBS WebSocket server"""
    print("🚀 Starting mock OBS WebSocket server on port 4444...")
    
    async def run_server():
        try:
            async with websockets.serve(handle_websocket, "0.0.0.0", 4444):
                print("✅ Mock OBS WebSocket server is running on ws://0.0.0.0:4444")
                await asyncio.Future()  # Run forever
        except Exception as e:
            print(f"❌ Failed to start WebSocket server: {e}")
    
    # Run the server in a new thread
    def run_in_thread():
        asyncio.run(run_server())
    
    thread = threading.Thread(target=run_in_thread, daemon=True)
    thread.start()
    
    # Give it time to start
    time.sleep(2)
    
    return thread

if __name__ == "__main__":
    print("=" * 50)
    print("Mock OBS WebSocket Server")
    print("=" * 50)
    
    try:
        # Start the mock server
        server_thread = start_obs_websocket_mock()
        
        print("\n📡 Mock OBS WebSocket server is running!")
        print("🔗 Connect to: ws://localhost:4444")
        print("📋 This simulates OBS WebSocket for testing automation")
        print("\nPress Ctrl+C to stop...")
        
        # Keep the main thread alive
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Stopping mock server...")
            
    except Exception as e:
        print(f"❌ Error: {e}")
