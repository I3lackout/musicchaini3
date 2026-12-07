"""
Simple OBS WebSocket Server Simulator
For testing automation suite without actual OBS
"""

import asyncio
import websockets
import json
import logging
from typing import Dict, Set

logger = logging.getLogger(__name__)

class OBSSimulator:
    """Simple OBS WebSocket simulator"""
    
    def __init__(self):
        self.clients: Set[websockets.WebSocketServerProtocol] = set()
        self.current_scene = "Starting Soon"
        self.streaming = False
        self.recording = False
        self.scenes = ["Starting Soon", "Live Performance", "Chat Overlay", "Ending Soon"]
    
    async def register_client(self, websocket):
        """Register a new client"""
        self.clients.add(websocket)
        logger.info(f"OBS client connected: {len(self.clients)} total")
        
        # Send current status
        await self.send_status(websocket)
    
    async def unregister_client(self, websocket):
        """Unregister a client"""
        self.clients.discard(websocket)
        logger.info(f"OBS client disconnected: {len(self.clients)} remaining")
    
    async def send_status(self, websocket=None):
        """Send status to client(s)"""
        status = {
            "type": "StatusUpdate",
            "status": {
                "scene": self.current_scene,
                "streaming": self.streaming,
                "recording": self.recording,
                "scenes": self.scenes
            }
        }
        
        message = json.dumps(status)
        
        if websocket:
            await websocket.send(message)
        else:
            # Send to all clients
            if self.clients:
                await asyncio.gather(
                    *[client.send(message) for client in self.clients],
                    return_exceptions=True
                )
    
    async def handle_message(self, websocket, message):
        """Handle incoming message"""
        try:
            data = json.loads(message)
            command = data.get("command")
            
            if command == "SwitchScene":
                scene = data.get("scene")
                if scene in self.scenes:
                    self.current_scene = scene
                    logger.info(f"Scene switched to: {scene}")
                    await self.send_status()
                    await websocket.send(json.dumps({
                        "type": "SceneSwitched",
                        "scene": scene
                    }))
                else:
                    await websocket.send(json.dumps({
                        "type": "Error",
                        "message": f"Scene '{scene}' not found"
                    }))
            
            elif command == "StartStreaming":
                self.streaming = True
                logger.info("Streaming started")
                await self.send_status()
                await websocket.send(json.dumps({
                    "type": "StreamStarted",
                    "streamKey": f"live_{int(asyncio.get_event_loop().time())}"
                }))
            
            elif command == "StopStreaming":
                self.streaming = False
                logger.info("Streaming stopped")
                await self.send_status()
                await websocket.send(json.dumps({
                    "type": "StreamStopped"
                }))
            
            elif command == "StartRecording":
                self.recording = True
                logger.info("Recording started")
                await self.send_status()
                await websocket.send(json.dumps({
                    "type": "RecordingStarted",
                    "file": f"recording_{int(asyncio.get_event_loop().time())}.mp4"
                }))
            
            elif command == "StopRecording":
                self.recording = False
                logger.info("Recording stopped")
                await self.send_status()
                await websocket.send(json.dumps({
                    "type": "RecordingStopped"
                }))
            
            else:
                await websocket.send(json.dumps({
                    "type": "Error",
                    "message": f"Unknown command: {command}"
                }))
                
        except json.JSONDecodeError:
            await websocket.send(json.dumps({
                "type": "Error",
                "message": "Invalid JSON"
            }))
        except Exception as e:
            logger.error(f"Error handling message: {e}")
            await websocket.send(json.dumps({
                "type": "Error",
                "message": str(e)
            }))

# Global simulator instance
simulator = OBSSimulator()

async def handle_client(websocket, path):
    """Handle a WebSocket client connection"""
    await simulator.register_client(websocket)
    try:
        async for message in websocket:
            await simulator.handle_message(websocket, message)
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        await simulator.unregister_client(websocket)

async def start_obs_simulator():
    """Start the OBS WebSocket simulator"""
    logging.basicConfig(level=logging.INFO)
    
    # Try to start on port 4444 (default OBS WebSocket port)
    try:
        server = await websockets.serve(handle_client, "localhost", 4444)
        logger.info("🎥 OBS WebSocket Simulator started on ws://localhost:4444")
        await server.wait_closed()
    except OSError as e:
        if e.errno == 98:  # Address already in use
            logger.warning("⚠️ Port 4444 already in use, OBS may already be running")
        else:
            logger.error(f"❌ Failed to start OBS simulator: {e}")
    except Exception as e:
        logger.error(f"❌ Failed to start OBS simulator: {e}")

if __name__ == "__main__":
    asyncio.run(start_obs_simulator())
