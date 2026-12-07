#!/usr/bin/env python3
"""
MusicChain Live Session Configuration Generator
Generates configuration files and setup scripts for automation
"""

import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List

class ConfigGenerator:
    """Generate configuration files for MusicChain automation"""
    
    def __init__(self, output_dir: str = "./automation_configs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_requirements(self) -> str:
        """Generate requirements.txt file"""
        requirements = [
            "requests>=2.28.0",
            "schedule>=1.2.0",
            "obs-websocket-py>=0.5.3",
            "websocket-client>=1.4.0",
            "beautifulsoup4>=4.11.0",
            "pillow>=9.0.0",
            "opencv-python>=4.6.0",
            "pyyaml>=6.0",
            "python-dotenv>=0.19.0"
        ]
        
        content = "\n".join(requirements)
        file_path = self.output_dir / "requirements.txt"
        
        with open(file_path, 'w') as f:
            f.write(content)
        
        return str(file_path)
    
    def generate_docker_compose(self) -> str:
        """Generate docker-compose.yml for automation services"""
        docker_compose = {
            'version': '3.8',
            'services': {
                'musicchain-automation': {
                    'build': '.',
                    'volumes': [
                        './automation_configs:/app/configs',
                        './media:/app/media',
                        './logs:/app/logs'
                    ],
                    'environment': [
                        'MUSICCHAIN_URL=http://musicchain:5000',
                        'OBS_HOST=obs-studio',
                        'DATABASE_URL=sqlite:///data/musicchain.db'
                    ],
                    'depends_on': [
                        'musicchain',
                        'obs-studio'
                    ]
                },
                'obs-studio': {
                    'image': 'obsproject/obs-studio:latest',
                    'ports': ['4444:4444'],
                    'environment': [
                        'OBS_WEBSOCKET_PASSWORD=your_obs_password'
                    ],
                    'volumes': [
                        './obs-scenes:/config/obs-scenes'
                    ]
                },
                'redis': {
                    'image': 'redis:7-alpine',
                    'ports': ['6379:6379']
                }
            }
        }
        
        file_path = self.output_dir / "docker-compose.yml"
        with open(file_path, 'w') as f:
            yaml.dump(docker_compose, f, default_flow_style=False)
        
        return str(file_path)
    
    def generate_env_template(self) -> str:
        """Generate .env template file"""
        env_content = """# MusicChain Configuration
MUSICCHAIN_URL=http://localhost:5000
MUSICCHAIN_USERNAME=your_username
MUSICCHAIN_PASSWORD=your_password

# OBS Studio Configuration
OBS_HOST=localhost
OBS_PORT=4444
OBS_PASSWORD=your_obs_password

# Database Configuration
DATABASE_PATH=./instance/musicchain.db

# Media Configuration
MEDIA_DIRECTORY=./media
PREVIEW_DIRECTORY=./previews

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=./logs/musicchain_automation.log

# Automation Settings
AUTO_START_OBS=true
AUTO_RECORD_SESSIONS=true
ENABLE_MONITORING=true
CLEANUP_OLD_SESSIONS_DAYS=7

# Notification Settings
DISCORD_WEBHOOK_URL=
TELEGRAM_BOT_TOKEN=
SLACK_WEBHOOK_URL=
"""
        
        file_path = self.output_dir / ".env.template"
        with open(file_path, 'w') as f:
            f.write(env_content)
        
        return str(file_path)
    
    def generate_session_configs(self) -> List[str]:
        """Generate predefined session configurations"""
        configs = []
        
        # Daily Music Show
        daily_show = {
            "name": "Daily Music Show",
            "schedule": {
                "type": "daily",
                "time": "20:00",
                "timezone": "UTC"
            },
            "session": {
                "title": "Daily Music Show",
                "description": "Your daily dose of amazing music and artist spotlights",
                "session_type": "music",
                "duration_hours": 2,
                "auto_record": True,
                "enable_chat": True,
                "enable_tips": True,
                "use_musicchain_stream": True,
                "is_video": True,
                "tags": "music, daily, live, artist"
            },
            "obs": {
                "scenes": {
                    "starting": "Starting Soon",
                    "live": "Live Show",
                    "ending": "Ending Soon"
                },
                "auto_switch": True,
                "scene_duration": {
                    "starting": 300,
                    "live": 7200,
                    "ending": 300
                }
            },
            "content": {
                "auto_upload_patterns": [
                    "intro_*.mp4",
                    "outro_*.mp4",
                    "background_*.jpg"
                ],
                "track_queue": "daily_show_playlist.json",
                "generate_preview": True
            }
        }
        
        # Weekly Podcast
        weekly_podcast = {
            "name": "Weekly Music Podcast",
            "schedule": {
                "type": "weekly",
                "day": "sunday",
                "time": "18:00",
                "timezone": "UTC"
            },
            "session": {
                "title": "Weekly Music Podcast",
                "description": "In-depth discussions about music industry, artists, and trends",
                "session_type": "talk",
                "duration_hours": 1,
                "auto_record": True,
                "enable_chat": True,
                "enable_tips": False,
                "use_musicchain_stream": True,
                "is_video": True,
                "tags": "podcast, weekly, discussion, music"
            },
            "obs": {
                "scenes": {
                    "intro": "Podcast Intro",
                    "main": "Podcast Main",
                    "outro": "Podcast Outro"
                },
                "auto_switch": True,
                "scene_duration": {
                    "intro": 60,
                    "main": 3600,
                    "outro": 120
                }
            },
            "content": {
                "auto_upload_patterns": [
                    "podcast_intro_*.mp3",
                    "podcast_outro_*.mp3",
                    "guest_graphics_*.png"
                ],
                "record_audio_only": False,
                "generate_preview": True
            }
        }
        
        # DJ Set
        dj_set = {
            "name": "Weekend DJ Set",
            "schedule": {
                "type": "weekend",
                "days": ["friday", "saturday"],
                "time": "22:00",
                "timezone": "UTC"
            },
            "session": {
                "title": "Weekend DJ Set",
                "description": "Non-stop music mix featuring the latest tracks",
                "session_type": "dj",
                "duration_hours": 3,
                "auto_record": True,
                "enable_chat": True,
                "enable_tips": True,
                "use_musicchain_stream": True,
                "is_video": True,
                "tags": "dj, mix, weekend, electronic"
            },
            "obs": {
                "scenes": {
                    "mixing": "DJ Mixing",
                    "visuals": "Visual Effects",
                    "camera": "DJ Camera"
                },
                "auto_switch": True,
                "scene_cycle": [
                    {"scene": "mixing", "duration": 1800},
                    {"scene": "visuals", "duration": 900},
                    {"scene": "camera", "duration": 300}
                ]
            },
            "content": {
                "auto_upload_patterns": [
                    "visuals_*.mp4",
                    "dj_overlay_*.png"
                ],
                "track_queue": "dj_set_playlist.json",
                "beat_detection": True
            }
        }
        
        # Save configurations
        for config in [daily_show, weekly_podcast, dj_set]:
            file_path = self.output_dir / f"session_{config['name'].lower().replace(' ', '_')}.json"
            with open(file_path, 'w') as f:
                json.dump(config, f, indent=2)
            configs.append(str(file_path))
        
        return configs
    
    def generate_obs_scene_templates(self) -> List[str]:
        """Generate OBS scene configuration templates"""
        scenes = []
        
        # Live Music Scene
        live_music_scene = {
            "name": "Live Music",
            "sources": [
                {
                    "name": "Camera",
                    "type": "dshow_input",
                    "settings": {
                        "video_device_id": "Your Camera",
                        "resolution": "1920x1080",
                        "fps_type": 0,
                        "fps_common": 30
                    },
                    "position": {"x": 0, "y": 0},
                    "scale": {"x": 1.0, "y": 1.0}
                },
                {
                    "name": "Audio Input",
                    "type": "wasapi_input_capture",
                    "settings": {
                        "device_id": "Your Audio Device"
                    }
                },
                {
                    "name": "Session Title",
                    "type": "text_gdiplus",
                    "settings": {
                        "text": "Live Session Title",
                        "font": {"face": "Arial", "size": 48, "flags": 0},
                        "color": 0xFFFFFFFF,
                        "background_color": 0x00000000
                    },
                    "position": {"x": 50, "y": 50}
                },
                {
                    "name": "Viewer Count",
                    "type": "text_gdiplus",
                    "settings": {
                        "text": "Viewers: 0",
                        "font": {"face": "Arial", "size": 24, "flags": 0},
                        "color": 0xFFFFFFFF
                    },
                    "position": {"x": 50, "y": 120}
                }
            ]
        }
        
        # Starting Soon Scene
        starting_soon_scene = {
            "name": "Starting Soon",
            "sources": [
                {
                    "name": "Starting Soon Graphic",
                    "type": "image_source",
                    "settings": {
                        "file": "./media/starting_soon.png"
                    },
                    "position": {"x": 0, "y": 0},
                    "scale": {"x": 1.0, "y": 1.0}
                },
                {
                    "name": "Countdown Timer",
                    "type": "text_gdiplus",
                    "settings": {
                        "text": "Starting in: 05:00",
                        "font": {"face": "Arial", "size": 72, "flags": 0},
                        "color": 0xFFFFFFFF
                    },
                    "position": {"x": 960, "y": 540}
                },
                {
                    "name": "Background Music",
                    "type": "wasapi_input_capture",
                    "settings": {
                        "device_id": "Virtual Audio Cable"
                    }
                }
            ]
        }
        
        # Save scene configurations
        for scene in [live_music_scene, starting_soon_scene]:
            file_path = self.output_dir / f"obs_scene_{scene['name'].lower().replace(' ', '_')}.json"
            with open(file_path, 'w') as f:
                json.dump(scene, f, indent=2)
            scenes.append(str(file_path))
        
        return scenes
    
    def generate_monitoring_dashboard(self) -> str:
        """Generate monitoring dashboard configuration"""
        dashboard = {
            "name": "MusicChain Automation Dashboard",
            "panels": [
                {
                    "title": "Active Sessions",
                    "type": "table",
                    "metrics": ["session_id", "title", "viewers", "uptime", "status"],
                    "refresh_interval": 30
                },
                {
                    "title": "Stream Health",
                    "type": "gauge",
                    "metrics": ["bitrate", "fps", "dropped_frames"],
                    "refresh_interval": 10
                },
                {
                    "title": "Revenue Tracking",
                    "type": "chart",
                    "metrics": ["tips", "gifts", "total_revenue"],
                    "time_range": "24h",
                    "refresh_interval": 60
                },
                {
                    "title": "System Status",
                    "type": "status",
                    "services": ["musicchain_api", "obs_studio", "database", "redis"],
                    "refresh_interval": 15
                }
            ],
            "alerts": [
                {
                    "name": "Stream Offline",
                    "condition": "stream_status == 'offline'",
                    "notification": ["discord", "email"]
                },
                {
                    "name": "High Viewer Count",
                    "condition": "viewers > 1000",
                    "notification": ["discord"]
                }
            ]
        }
        
        file_path = self.output_dir / "monitoring_dashboard.json"
        with open(file_path, 'w') as f:
            json.dump(dashboard, f, indent=2)
        
        return str(file_path)
    
    def generate_all_configs(self) -> Dict[str, List[str]]:
        """Generate all configuration files"""
        generated_files = {}
        
        generated_files['requirements'] = [self.generate_requirements()]
        generated_files['docker'] = [self.generate_docker_compose()]
        generated_files['environment'] = [self.generate_env_template()]
        generated_files['sessions'] = self.generate_session_configs()
        generated_files['obs_scenes'] = self.generate_obs_scene_templates()
        generated_files['monitoring'] = [self.generate_monitoring_dashboard()]
        
        return generated_files

if __name__ == "__main__":
    # Generate all configuration files
    generator = ConfigGenerator("./automation_configs")
    generated_files = generator.generate_all_configs()
    
    print("Generated configuration files:")
    for category, files in generated_files.items():
        print(f"\n{category.upper()}:")
        for file_path in files:
            print(f"  - {file_path}")
    
    print(f"\nAll configurations generated in: {generator.output_dir}")
    print("\nNext steps:")
    print("1. Copy .env.template to .env and configure your settings")
    print("2. Install dependencies: pip install -r automation_configs/requirements.txt")
    print("3. Configure OBS Studio with WebSocket plugin")
    print("4. Run the automation suite: python musicchain_automation_suite.py")
