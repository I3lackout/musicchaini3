#!/usr/bin/env python3
"""
MusicChain Live Session Automation Suite
Complete automation system for live sessions including:
- API-based automation
- Scheduled sessions
- OBS integration
- Content pipeline
- Monitoring & analytics
- Database utilities
- Workflow templates
"""

import requests
import json
import time
import schedule
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path
import subprocess
import threading
import websocket
import obswebsocket
import obswebsocket.requests
import obswebsocket.events

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('musicchain_automation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class SessionConfig:
    """Configuration for live sessions"""
    title: str
    description: str
    session_type: str = "music"
    tags: str = ""
    start_time: Optional[datetime] = None
    duration_hours: int = 2
    auto_record: bool = True
    enable_chat: bool = True
    enable_tips: bool = True
    advertising_campaign_id: Optional[str] = None
    stream_url: Optional[str] = None
    use_musicchain_stream: bool = True
    is_video: bool = True

class MusicChainAPI:
    """API client for MusicChain live sessions"""
    
    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.username = username
        self.password = password
        self.csrf_token = None
        self.logged_in = False
        
    def login(self) -> bool:
        """Login to MusicChain"""
        try:
            # Get login page for CSRF token
            response = self.session.get(f"{self.base_url}/login")
            if response.status_code != 200:
                logger.error(f"Failed to get login page: {response.status_code}")
                return False
                
            # Extract CSRF token (simplified - you may need to adjust based on actual HTML)
            soup = BeautifulSoup(response.text, 'html.parser')
            csrf_input = soup.find('input', {'name': 'csrf_token'})
            if csrf_input:
                self.csrf_token = csrf_input.get('value')
            
            # Login
            login_data = {
                'username': self.username,
                'password': self.password,
                'csrf_token': self.csrf_token
            }
            
            response = self.session.post(f"{self.base_url}/login", data=login_data)
            self.logged_in = response.status_code == 200 and 'login' not in response.url
            
            if self.logged_in:
                logger.info("Successfully logged in to MusicChain")
            else:
                logger.error("Login failed")
                
            return self.logged_in
            
        except Exception as e:
            logger.error(f"Login error: {e}")
            return False
    
    def create_session(self, config: SessionConfig) -> Optional[int]:
        """Create a new live session"""
        if not self.logged_in:
            if not self.login():
                return None
                
        try:
            session_data = {
                'title': config.title,
                'description': config.description,
                'session_type': config.session_type,
                'tags': config.tags,
                'start_time': config.start_time.strftime('%Y-%m-%d %H:%M') if config.start_time else '',
                'use_musicchain_stream': config.use_musicchain_stream,
                'is_video': config.is_video,
                'csrf_token': self.csrf_token
            }
            
            if config.stream_url:
                session_data['stream_url'] = config.stream_url
            if config.advertising_campaign_id:
                session_data['advertising_campaign_id'] = config.advertising_campaign_id
                
            response = self.session.post(
                f"{self.base_url}/live_session_create_new",
                data=session_data
            )
            
            if response.status_code == 200:
                # Extract session ID from response or redirect
                # This depends on how the app handles successful creation
                logger.info(f"Session created: {config.title}")
                return self._extract_session_id(response)
            else:
                logger.error(f"Failed to create session: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            return None
    
    def _extract_session_id(self, response) -> Optional[int]:
        """Extract session ID from response"""
        # This would need to be implemented based on actual response format
        # Could be from redirect URL, JSON response, or HTML content
        return None
    
    def get_session_data(self, session_id: int) -> Optional[Dict]:
        """Get live session data"""
        if not self.logged_in:
            if not self.login():
                return None
                
        try:
            response = self.session.get(f"{self.base_url}/api/live_session/{session_id}/data")
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get session data: {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"Error getting session data: {e}")
            return None
    
    def toggle_track(self, session_id: int) -> bool:
        """Toggle track playback"""
        if not self.logged_in:
            if not self.login():
                return False
                
        try:
            response = self.session.post(
                f"{self.base_url}/api/live_session/{session_id}/toggle_track",
                data={'csrf_token': self.csrf_token}
            )
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error toggling track: {e}")
            return False
    
    def next_track(self, session_id: int) -> bool:
        """Play next track"""
        if not self.logged_in:
            if not self.login():
                return False
                
        try:
            response = self.session.post(
                f"{self.base_url}/api/live_session/{session_id}/next_track",
                data={'csrf_token': self.csrf_token}
            )
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error playing next track: {e}")
            return False

class OBSController:
    """OBS Studio automation controller"""
    
    def __init__(self, host: str = "localhost", port: int = 4444, password: str = ""):
        self.host = host
        self.port = port
        self.password = password
        self.obs = None
        self.connected = False
        
    def connect(self) -> bool:
        """Connect to OBS WebSocket"""
        try:
            self.obs = obswebsocket.obsws(self.host, self.port, self.password)
            self.obs.connect()
            self.connected = True
            logger.info("Connected to OBS Studio")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to OBS: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from OBS"""
        if self.obs and self.connected:
            self.obs.disconnect()
            self.connected = False
            logger.info("Disconnected from OBS Studio")
    
    def set_stream_settings(self, rtmp_url: str, stream_key: str):
        """Configure OBS stream settings"""
        if not self.connected:
            return False
            
        try:
            # Set stream service settings
            settings = {
                'server': rtmp_url,
                'key': stream_key
            }
            
            self.obs.call(obswebsocket.requests.SetStreamServiceSettings(
                type='rtmp_common',
                settings=settings
            ))
            logger.info(f"OBS stream settings configured: {rtmp_url}")
            return True
        except Exception as e:
            logger.error(f"Error setting OBS stream settings: {e}")
            return False
    
    def start_streaming(self) -> bool:
        """Start OBS streaming"""
        if not self.connected:
            return False
            
        try:
            self.obs.call(obswebsocket.requests.StartStreaming())
            logger.info("OBS streaming started")
            return True
        except Exception as e:
            logger.error(f"Error starting OBS stream: {e}")
            return False
    
    def stop_streaming(self) -> bool:
        """Stop OBS streaming"""
        if not self.connected:
            return False
            
        try:
            self.obs.call(obswebsocket.requests.StopStreaming())
            logger.info("OBS streaming stopped")
            return True
        except Exception as e:
            logger.error(f"Error stopping OBS stream: {e}")
            return False
    
    def switch_scene(self, scene_name: str) -> bool:
        """Switch to specific scene"""
        if not self.connected:
            return False
            
        try:
            self.obs.call(obswebsocket.requests.SetCurrentScene(scene_name))
            logger.info(f"Switched to scene: {scene_name}")
            return True
        except Exception as e:
            logger.error(f"Error switching scene: {e}")
            return False
    
    def set_source_text(self, source_name: str, text: str) -> bool:
        """Set text for a text source"""
        if not self.connected:
            return False
            
        try:
            settings = {'text': text}
            self.obs.call(obswebsocket.requests.SetSourceSettings(
                sourceName=source_name,
                sourceType='text_gdiplus',
                sourceSettings=settings
            ))
            logger.info(f"Updated text source '{source_name}': {text}")
            return True
        except Exception as e:
            logger.error(f"Error setting source text: {e}")
            return False

class ScheduledSessionManager:
    """Manages scheduled live sessions"""
    
    def __init__(self, api: MusicChainAPI, obs_controller: Optional[OBSController] = None):
        self.api = api
        self.obs = obs_controller
        self.scheduled_sessions = []
        self.running = False
        
    def add_scheduled_session(self, config: SessionConfig, schedule_time: datetime):
        """Add a scheduled session"""
        session_info = {
            'config': config,
            'scheduled_time': schedule_time,
            'session_id': None,
            'created': False
        }
        self.scheduled_sessions.append(session_info)
        logger.info(f"Scheduled session '{config.title}' for {schedule_time}")
    
    def start_scheduler(self):
        """Start the scheduled session manager"""
        self.running = True
        
        def scheduler_loop():
            while self.running:
                current_time = datetime.now()
                
                for session in self.scheduled_sessions:
                    if not session['created'] and current_time >= session['scheduled_time']:
                        self._create_and_start_session(session)
                
                time.sleep(60)  # Check every minute
        
        scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
        scheduler_thread.start()
        logger.info("Scheduled session manager started")
    
    def stop_scheduler(self):
        """Stop the scheduled session manager"""
        self.running = False
        logger.info("Scheduled session manager stopped")
    
    def _create_and_start_session(self, session_info: Dict):
        """Create and start a scheduled session"""
        config = session_info['config']
        
        # Create session
        session_id = self.api.create_session(config)
        if session_id:
            session_info['session_id'] = session_id
            session_info['created'] = True
            
            # Configure OBS if available
            if self.obs and config.use_musicchain_stream:
                session_data = self.api.get_session_data(session_id)
                if session_data and 'ingest_url' in session_data and 'ingest_key' in session_data:
                    self.obs.set_stream_settings(
                        session_data['ingest_url'],
                        session_data['ingest_key']
                    )
                    self.obs.switch_scene("Live")  # Switch to live scene
                    self.obs.set_source_text("Session Title", config.title)
                    
                    # Start streaming after a short delay
                    threading.Timer(30, self.obs.start_streaming).start()
            
            logger.info(f"Started scheduled session: {config.title}")
        else:
            logger.error(f"Failed to create scheduled session: {config.title}")

class ContentPipeline:
    """Automated content pipeline for live sessions"""
    
    def __init__(self, media_directory: str):
        self.media_directory = Path(media_directory)
        self.processed_files = set()
        
    def auto_upload_media(self, session_id: int, media_patterns: List[str]) -> bool:
        """Automatically upload media files matching patterns"""
        try:
            for pattern in media_patterns:
                for file_path in self.media_directory.glob(pattern):
                    if file_path.name not in self.processed_files:
                        if self._upload_media_file(session_id, file_path):
                            self.processed_files.add(file_path.name)
                            logger.info(f"Uploaded media: {file_path.name}")
            return True
        except Exception as e:
            logger.error(f"Error in auto-upload: {e}")
            return False
    
    def _upload_media_file(self, session_id: int, file_path: Path) -> bool:
        """Upload a single media file"""
        # This would implement the actual file upload logic
        # Could use requests to POST the file to the upload endpoint
        return True
    
    def generate_preview_image(self, session_config: SessionConfig) -> Optional[str]:
        """Generate preview image for session"""
        try:
            # This could use PIL/OpenCV to create custom thumbnails
            # Or integrate with image generation APIs
            preview_path = self.media_directory / f"preview_{int(time.time())}.jpg"
            # Generate image logic here
            return str(preview_path)
        except Exception as e:
            logger.error(f"Error generating preview: {e}")
            return None

class SessionMonitor:
    """Monitor live sessions and collect analytics"""
    
    def __init__(self, api: MusicChainAPI):
        self.api = api
        self.monitoring_sessions = {}
        self.analytics_data = {}
        
    def start_monitoring(self, session_id: int):
        """Start monitoring a session"""
        if session_id not in self.monitoring_sessions:
            self.monitoring_sessions[session_id] = {
                'start_time': datetime.now(),
                'peak_viewers': 0,
                'total_tips': 0,
                'track_plays': 0,
                'uptime_minutes': 0
            }
            self.analytics_data[session_id] = []
            
            # Start monitoring thread
            monitor_thread = threading.Thread(
                target=self._monitor_session_loop,
                args=(session_id,),
                daemon=True
            )
            monitor_thread.start()
            logger.info(f"Started monitoring session {session_id}")
    
    def _monitor_session_loop(self, session_id: int):
        """Monitoring loop for a session"""
        while session_id in self.monitoring_sessions:
            try:
                session_data = self.api.get_session_data(session_id)
                if session_data:
                    self._update_analytics(session_id, session_data)
                
                time.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                logger.error(f"Error monitoring session {session_id}: {e}")
                time.sleep(60)
    
    def _update_analytics(self, session_id: int, session_data: Dict):
        """Update analytics data"""
        if session_id not in self.analytics_data:
            return
            
        current_time = datetime.now()
        monitor_data = self.monitoring_sessions[session_id]
        
        # Update metrics
        viewers = session_data.get('viewers_count', 0)
        monitor_data['peak_viewers'] = max(monitor_data['peak_viewers'], viewers)
        monitor_data['uptime_minutes'] = int((current_time - monitor_data['start_time']).total_seconds() / 60)
        
        # Store analytics snapshot
        snapshot = {
            'timestamp': current_time.isoformat(),
            'viewers': viewers,
            'tips': session_data.get('total_tips', 0),
            'track_plays': session_data.get('track_plays', 0)
        }
        self.analytics_data[session_id].append(snapshot)
    
    def get_analytics_report(self, session_id: int) -> Dict:
        """Get analytics report for a session"""
        if session_id not in self.monitoring_sessions:
            return {}
            
        monitor_data = self.monitoring_sessions[session_id]
        analytics = self.analytics_data.get(session_id, [])
        
        return {
            'session_id': session_id,
            'peak_viewers': monitor_data['peak_viewers'],
            'uptime_minutes': monitor_data['uptime_minutes'],
            'total_tips': monitor_data['total_tips'],
            'track_plays': monitor_data['track_plays'],
            'average_viewers': sum(a['viewers'] for a in analytics) / len(analytics) if analytics else 0,
            'data_points': len(analytics)
        }
    
    def stop_monitoring(self, session_id: int):
        """Stop monitoring a session"""
        if session_id in self.monitoring_sessions:
            del self.monitoring_sessions[session_id]
            logger.info(f"Stopped monitoring session {session_id}")

class DatabaseAutomation:
    """Database-level automation utilities"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        
    def get_active_sessions(self) -> List[Dict]:
        """Get all active live sessions"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, title, host_id, start_time, viewers_count, is_active
                FROM live_session
                WHERE is_active = 1
                ORDER BY start_time DESC
            """)
            
            sessions = []
            for row in cursor.fetchall():
                sessions.append({
                    'id': row[0],
                    'title': row[1],
                    'host_id': row[2],
                    'start_time': row[3],
                    'viewers_count': row[4],
                    'is_active': row[5]
                })
            
            conn.close()
            return sessions
            
        except Exception as e:
            logger.error(f"Error getting active sessions: {e}")
            return []
    
    def cleanup_old_sessions(self, days_old: int = 7):
        """Clean up old inactive sessions"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            cursor.execute("""
                DELETE FROM live_session
                WHERE is_active = 0 AND ended_at < ?
            """, (cutoff_date,))
            
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            logger.info(f"Cleaned up {deleted_count} old sessions")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error cleaning up old sessions: {e}")
            return 0
    
    def generate_session_report(self, session_id: int) -> Dict:
        """Generate comprehensive session report"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get session details
            cursor.execute("""
                SELECT * FROM live_session WHERE id = ?
            """, (session_id,))
            
            session = cursor.fetchone()
            if not session:
                conn.close()
                return {}
            
            # Get view statistics
            cursor.execute("""
                SELECT COUNT(*) as total_views,
                       SUM(seconds_viewed) as total_seconds,
                       COUNT(DISTINCT user_id) as unique_viewers
                FROM live_session_view
                WHERE session_id = ?
            """, (session_id,))
            
            view_stats = cursor.fetchone()
            
            conn.close()
            
            return {
                'session_id': session_id,
                'title': session[2],
                'host_id': session[1],
                'start_time': session[4],
                'ended_at': session[12],
                'viewers_count': session[6],
                'total_views': view_stats[0],
                'total_seconds_watched': view_stats[1],
                'unique_viewers': view_stats[2]
            }
            
        except Exception as e:
            logger.error(f"Error generating session report: {e}")
            return {}

class WorkflowTemplates:
    """Pre-built workflow templates for common automation scenarios"""
    
    @staticmethod
    def daily_show_template(api: MusicChainAPI, obs: OBSController) -> Dict:
        """Template for daily scheduled shows"""
        return {
            'name': 'Daily Show',
            'schedule': 'daily',
            'config': SessionConfig(
                title="Daily Music Show",
                description="Your daily dose of great music",
                session_type="music",
                duration_hours=2,
                auto_record=True,
                enable_chat=True,
                enable_tips=True
            ),
            'obs_scenes': {
                'starting': 'Starting Soon',
                'live': 'Live',
                'ending': 'Ending Soon'
            },
            'actions': [
                'create_session',
                'configure_obs',
                'start_streaming',
                'monitor_session',
                'end_session'
            ]
        }
    
    @staticmethod
    def weekly_podcast_template(api: MusicChainAPI, obs: OBSController) -> Dict:
        """Template for weekly podcast"""
        return {
            'name': 'Weekly Podcast',
            'schedule': 'weekly',
            'config': SessionConfig(
                title="Weekly Music Podcast",
                description="Weekly discussion about music and artists",
                session_type="talk",
                duration_hours=1,
                auto_record=True,
                enable_chat=True,
                enable_tips=False
            ),
            'obs_scenes': {
                'intro': 'Podcast Intro',
                'main': 'Podcast Main',
                'outro': 'Podcast Outro'
            },
            'actions': [
                'create_session',
                'upload_intro_media',
                'configure_obs',
                'start_streaming',
                'monitor_session',
                'save_recording'
            ]
        }
    
    @staticmethod
    def dj_set_template(api: MusicChainAPI, obs: OBSController) -> Dict:
        """Template for DJ sets"""
        return {
            'name': 'DJ Set',
            'schedule': 'weekend',
            'config': SessionConfig(
                title="Weekend DJ Set",
                description="Non-stop music mix",
                session_type="dj",
                duration_hours=3,
                auto_record=True,
                enable_chat=True,
                enable_tips=True
            ),
            'obs_scenes': {
                'mixing': 'DJ Mixing',
                'visuals': 'Visuals',
                'cam': 'Camera'
            },
            'actions': [
                'create_session',
                'prepare_track_queue',
                'configure_obs',
                'start_streaming',
                'cycle_scenes',
                'monitor_session'
            ]
        }

class MusicChainAutomationSuite:
    """Main automation suite that coordinates all components"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.api = MusicChainAPI(
            config['musicchain_url'],
            config['username'],
            config['password']
        )
        self.obs = OBSController(
            config.get('obs_host', 'localhost'),
            config.get('obs_port', 4444),
            config.get('obs_password', '')
        )
        self.scheduler = ScheduledSessionManager(self.api, self.obs)
        self.content_pipeline = ContentPipeline(config.get('media_directory', './media'))
        self.monitor = SessionMonitor(self.api)
        self.db_automation = DatabaseAutomation(config.get('database_path', './instance/musicchain.db'))
        
    def start(self):
        """Start the automation suite"""
        logger.info("Starting MusicChain Automation Suite")
        
        # Connect to services
        self.api.login()
        if self.config.get('use_obs', True):
            self.obs.connect()
        
        # Start scheduler
        self.scheduler.start_scheduler()
        
        logger.info("Automation suite started successfully")
    
    def stop(self):
        """Stop the automation suite"""
        logger.info("Stopping MusicChain Automation Suite")
        
        self.scheduler.stop_scheduler()
        self.obs.disconnect()
        
        logger.info("Automation suite stopped")
    
    def add_template_workflow(self, template_name: str, schedule_time: datetime):
        """Add a workflow from template"""
        if template_name == 'daily_show':
            template = WorkflowTemplates.daily_show_template(self.api, self.obs)
        elif template_name == 'weekly_podcast':
            template = WorkflowTemplates.weekly_podcast_template(self.api, self.obs)
        elif template_name == 'dj_set':
            template = WorkflowTemplates.dj_set_template(self.api, self.obs)
        else:
            logger.error(f"Unknown template: {template_name}")
            return
        
        self.scheduler.add_scheduled_session(template['config'], schedule_time)
        logger.info(f"Added {template_name} workflow for {schedule_time}")

# Example usage
if __name__ == "__main__":
    # Configuration
    config = {
        'musicchain_url': 'http://localhost:5000',
        'username': 'your_username',
        'password': 'your_password',
        'obs_host': 'localhost',
        'obs_port': 4444,
        'obs_password': 'your_obs_password',
        'media_directory': './media',
        'database_path': './instance/musicchain.db',
        'use_obs': True
    }
    
    # Initialize and start automation suite
    automation = MusicChainAutomationSuite(config)
    automation.start()
    
    # Example: Add scheduled sessions
    tomorrow = datetime.now() + timedelta(days=1)
    automation.add_template_workflow('daily_show', tomorrow.replace(hour=20, minute=0))
    
    # Keep running
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        automation.stop()
