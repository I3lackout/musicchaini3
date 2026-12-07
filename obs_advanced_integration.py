#!/usr/bin/env python3
"""
OBS Studio Advanced Integration for MusicChain
Advanced OBS automation with scene management, effects, and real-time updates
"""

import obswebsocket
import obswebsocket.requests
import obswebsocket.events
import threading
import time
import json
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime

@dataclass
class OBSScene:
    name: str
    sources: List[Dict]
    duration: Optional[int] = None
    transitions: Optional[Dict] = None

class AdvancedOBSController:
    """Advanced OBS Studio controller with enhanced features"""
    
    def __init__(self, host: str = "localhost", port: int = 4444, password: str = ""):
        self.host = host
        self.port = port
        self.password = password
        self.obs = None
        self.connected = False
        self.current_scene = ""
        self.recording = False
        self.streaming = False
        self.event_handlers = {}
        self.scene_queue = []
        self.auto_switch_thread = None
        
    def connect(self) -> bool:
        try:
            self.obs = obswebsocket.obsws(self.host, self.port, self.password)
            self.obs.connect()
            self.connected = True
            
            # Register event handlers
            self.obs.register(self.on_scene_changed, obswebsocket.events.SceneChanged)
            self.obs.register(self.on_stream_started, obswebsocket.events.StreamStarted)
            self.obs.register(self.on_stream_stopped, obswebsocket.events.StreamStopped)
            
            logger.info(f"Connected to OBS at {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"OBS connection failed: {e}")
            return False
    
    def disconnect(self):
        if self.obs and self.connected:
            self.obs.disconnect()
            self.connected = False
            logger.info("Disconnected from OBS")
    
    def on_scene_changed(self, data):
        """Handle scene change events"""
        self.current_scene = data.getSceneName()
        logger.info(f"Scene changed to: {self.current_scene}")
    
    def on_stream_started(self, data):
        """Handle stream start events"""
        self.streaming = True
        logger.info("Stream started")
    
    def on_stream_stopped(self, data):
        """Handle stream stop events"""
        self.streaming = False
        logger.info("Stream stopped")
    
    def create_scene_from_template(self, template: Dict) -> bool:
        """Create scene from template"""
        try:
            scene_name = template['name']
            
            # Create scene
            self.obs.call(obswebsocket.requests.CreateScene(scene_name))
            
            # Add sources
            for source in template['sources']:
                self.add_source(scene_name, source)
            
            logger.info(f"Created scene: {scene_name}")
            return True
        except Exception as e:
            logger.error(f"Error creating scene: {e}")
            return False
    
    def add_source(self, scene_name: str, source_config: Dict) -> bool:
        """Add source to scene"""
        try:
            source_name = source_config['name']
            source_type = source_config['type']
            settings = source_config.get('settings', {})
            
            # Create source
            self.obs.call(obswebsocket.requests.CreateSource(
                sourceName=source_name,
                sourceType=source_type,
                sceneName=scene_name,
                settings=settings
            ))
            
            # Set position and scale if provided
            if 'position' in source_config:
                self.obs.call(obswebsocket.requests.SetSceneItemPosition(
                    sceneName=scene_name,
                    sourceName=source_name,
                    x=source_config['position']['x'],
                    y=source_config['position']['y']
                ))
            
            if 'scale' in source_config:
                self.obs.call(obswebsocket.requests.SetSceneItemScale(
                    sceneName=scene_name,
                    sourceName=source_name,
                    x=source_config['scale']['x'],
                    y=source_config['scale']['y']
                ))
            
            return True
        except Exception as e:
            logger.error(f"Error adding source: {e}")
            return False
    
    def setup_musicchain_scenes(self) -> bool:
        """Setup MusicChain-specific scenes"""
        scenes = [
            {
                'name': 'Starting Soon',
                'sources': [
                    {
                        'name': 'Starting Graphic',
                        'type': 'image_source',
                        'settings': {'file': './media/starting_soon.png'}
                    },
                    {
                        'name': 'Countdown',
                        'type': 'text_gdiplus',
                        'settings': {'text': 'Starting Soon', 'font': {'size': 48}}
                    }
                ]
            },
            {
                'name': 'Live Performance',
                'sources': [
                    {
                        'name': 'Camera',
                        'type': 'dshow_input',
                        'settings': {'video_device_id': 'Camera'}
                    },
                    {
                        'name': 'Session Info',
                        'type': 'text_gdiplus',
                        'settings': {'text': 'Live Session', 'font': {'size': 36}}
                    }
                ]
            },
            {
                'name': 'Chat Overlay',
                'sources': [
                    {
                        'name': 'Browser Source',
                        'type': 'browser_source',
                        'settings': {'url': 'http://localhost:5000/live_chat_overlay'}
                    }
                ]
            }
        ]
        
        for scene in scenes:
            if not self.create_scene_from_template(scene):
                return False
        
        return True
    
    def start_automated_streaming(self, session_config: Dict) -> bool:
        """Start automated streaming workflow"""
        try:
            # Switch to starting scene
            self.switch_scene('Starting Soon')
            
            # Start countdown
            self.start_countdown(300)  # 5 minutes
            
            # Wait for countdown
            time.sleep(300)
            
            # Switch to live scene
            self.switch_scene('Live Performance')
            
            # Start streaming
            self.start_streaming()
            
            # Start recording
            self.start_recording()
            
            logger.info("Automated streaming started")
            return True
        except Exception as e:
            logger.error(f"Error starting automated streaming: {e}")
            return False
    
    def start_countdown(self, seconds: int):
        """Start countdown timer"""
        def countdown_loop():
            for i in range(seconds, 0, -1):
                minutes, secs = divmod(i, 60)
                countdown_text = f"Starting in: {minutes:02d}:{secs:02d}"
                self.update_text_source('Countdown', countdown_text)
                time.sleep(1)
            
            self.update_text_source('Countdown', "Starting NOW!")
        
        countdown_thread = threading.Thread(target=countdown_loop, daemon=True)
        countdown_thread.start()
    
    def update_text_source(self, source_name: str, text: str) -> bool:
        """Update text source content"""
        try:
            self.obs.call(obswebsocket.requests.SetSourceSettings(
                sourceName=source_name,
                sourceType='text_gdiplus',
                sourceSettings={'text': text}
            ))
            return True
        except Exception as e:
            logger.error(f"Error updating text source: {e}")
            return False
    
    def add_dynamic_overlay(self, overlay_type: str, data: Dict) -> bool:
        """Add dynamic overlay based on type"""
        try:
            if overlay_type == 'viewer_count':
                self.update_text_source('Viewer Count', f"Viewers: {data.get('count', 0)}")
            elif overlay_type == 'tip_notification':
                self.show_tip_notification(data)
            elif overlay_type == 'song_info':
                self.update_song_info(data)
            
            return True
        except Exception as e:
            logger.error(f"Error adding overlay: {e}")
            return False
    
    def show_tip_notification(self, tip_data: Dict):
        """Show tip notification overlay"""
        # Create temporary tip notification source
        tip_text = f"Tip from {tip_data.get('username')}: {tip_data.get('amount')} MCCC!"
        self.update_text_source('Tip Notification', tip_text)
        
        # Show notification for 5 seconds
        time.sleep(5)
        self.update_text_source('Tip Notification', "")
    
    def update_song_info(self, song_data: Dict):
        """Update currently playing song information"""
        song_text = f"🎵 {song_data.get('title')} - {song_data.get('artist')}"
        self.update_text_source('Now Playing', song_text)
    
    def create_scene_queue(self, scenes_with_duration: List[Dict]):
        """Create automated scene switching queue"""
        self.scene_queue = scenes_with_duration
        
        def scene_switcher():
            while self.scene_queue:
                scene_info = self.scene_queue.pop(0)
                self.switch_scene(scene_info['scene'])
                
                # Wait for duration
                if 'duration' in scene_info:
                    time.sleep(scene_info['duration'])
        
        if self.auto_switch_thread and self.auto_switch_thread.is_alive():
            self.auto_switch_thread.join()
        
        self.auto_switch_thread = threading.Thread(target=scene_switcher, daemon=True)
        self.auto_switch_thread.start()
    
    def switch_scene(self, scene_name: str) -> bool:
        """Switch to specific scene"""
        try:
            self.obs.call(obswebsocket.requests.SetCurrentScene(scene_name))
            self.current_scene = scene_name
            logger.info(f"Switched to scene: {scene_name}")
            return True
        except Exception as e:
            logger.error(f"Error switching scene: {e}")
            return False
    
    def start_streaming(self) -> bool:
        """Start streaming"""
        try:
            self.obs.call(obswebsocket.requests.StartStreaming())
            self.streaming = True
            logger.info("Streaming started")
            return True
        except Exception as e:
            logger.error(f"Error starting stream: {e}")
            return False
    
    def stop_streaming(self) -> bool:
        """Stop streaming"""
        try:
            self.obs.call(obswebsocket.requests.StopStreaming())
            self.streaming = False
            logger.info("Streaming stopped")
            return True
        except Exception as e:
            logger.error(f"Error stopping stream: {e}")
            return False
    
    def start_recording(self) -> bool:
        """Start recording"""
        try:
            self.obs.call(obswebsocket.requests.StartRecording())
            self.recording = True
            logger.info("Recording started")
            return True
        except Exception as e:
            logger.error(f"Error starting recording: {e}")
            return False
    
    def stop_recording(self) -> bool:
        """Stop recording"""
        try:
            self.obs.call(obswebsocket.requests.StopRecording())
            self.recording = False
            logger.info("Recording stopped")
            return True
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            return False
    
    def get_stream_status(self) -> Dict:
        """Get current stream status"""
        try:
            response = self.obs.call(obswebsocket.requests.GetStreamingStatus())
            return {
                'streaming': response.getStreaming(),
                'recording': response.getRecording(),
                'preview-only': response.getPreviewOnly()
            }
        except Exception as e:
            logger.error(f"Error getting stream status: {e}")
            return {}
    
    def set_stream_settings(self, service: str, server: str, stream_key: str) -> bool:
        """Configure stream settings"""
        try:
            settings = {
                'server': server,
                'key': stream_key,
                'service': service
            }
            
            self.obs.call(obswebsocket.requests.SetStreamServiceSettings(
                type='rtmp_common',
                settings=settings
            ))
            
            logger.info(f"Stream settings configured for {service}")
            return True
        except Exception as e:
            logger.error(f"Error setting stream settings: {e}")
            return False

# Example usage
if __name__ == "__main__":
    # Initialize OBS controller
    obs = AdvancedOBSController("localhost", 4444, "your_password")
    
    if obs.connect():
        # Setup MusicChain scenes
        obs.setup_musicchain_scenes()
        
        # Configure stream settings
        obs.set_stream_settings(
            service="MusicChain",
            server="rtmp://musicchain.com/live",
            stream_key="your_stream_key"
        )
        
        # Start automated streaming
        session_config = {
            'title': 'Test Session',
            'duration': 7200
        }
        obs.start_automated_streaming(session_config)
        
        # Keep running
        try:
            while True:
                time.sleep(10)
        except KeyboardInterrupt:
            obs.stop_streaming()
            obs.stop_recording()
            obs.disconnect()
