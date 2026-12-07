#!/usr/bin/env python3
"""
MusicChain Content Pipeline Automation
Automated content processing, upload, and management for live sessions
"""

import os
import json
import time
import threading
from pathlib import Path
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
import subprocess
import requests
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np
from mutagen import File as MutagenFile
from mutagen.id3 import ID3NoHeaderError

@dataclass
class MediaFile:
    path: Path
    filename: str
    file_type: str
    duration: Optional[float] = None
    size: int = 0
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.path.exists():
            self.size = self.path.stat().st_size

class ContentProcessor:
    """Process and prepare media content for live sessions"""
    
    def __init__(self, media_directory: str, output_directory: str = "./processed_media"):
        self.media_directory = Path(media_directory)
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(exist_ok=True)
        self.processed_files = set()
        self.processing_queue = []
        self.processing_thread = None
        
    def scan_media_directory(self, patterns: List[str] = None) -> List[MediaFile]:
        """Scan media directory for files matching patterns"""
        if patterns is None:
            patterns = ["*.mp3", "*.mp4", "*.wav", "*.flac", "*.mov", "*.avi", "*.jpg", "*.png"]
        
        media_files = []
        
        for pattern in patterns:
            for file_path in self.media_directory.glob(pattern):
                if file_path.name not in self.processed_files:
                    media_file = self._create_media_file(file_path)
                    media_files.append(media_file)
        
        return media_files
    
    def _create_media_file(self, file_path: Path) -> MediaFile:
        """Create MediaFile object from path"""
        file_type = self._get_file_type(file_path)
        media_file = MediaFile(
            path=file_path,
            filename=file_path.name,
            file_type=file_type
        )
        
        # Extract metadata
        if file_type in ['audio', 'video']:
            self._extract_media_metadata(media_file)
        
        return media_file
    
    def _get_file_type(self, file_path: Path) -> str:
        """Determine file type from extension"""
        ext = file_path.suffix.lower()
        
        if ext in ['.mp3', '.wav', '.flac', '.aac', '.ogg']:
            return 'audio'
        elif ext in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
            return 'video'
        elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
            return 'image'
        else:
            return 'other'
    
    def _extract_media_metadata(self, media_file: MediaFile):
        """Extract metadata from audio/video files"""
        try:
            # For audio files
            if media_file.file_type == 'audio':
                audio_file = MutagenFile(str(media_file.path))
                if audio_file is not None:
                    media_file.metadata.update({
                        'title': str(audio_file.get('TIT2', [''])[0]) if audio_file.get('TIT2') else '',
                        'artist': str(audio_file.get('TPE1', [''])[0]) if audio_file.get('TPE1') else '',
                        'album': str(audio_file.get('TALB', [''])[0]) if audio_file.get('TALB') else '',
                        'duration': getattr(audio_file.info, 'length', 0),
                        'bitrate': getattr(audio_file.info, 'bitrate', 0)
                    })
            
            # For video files
            elif media_file.file_type == 'video':
                cap = cv2.VideoCapture(str(media_file.path))
                if cap.isOpened():
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                    media_file.metadata.update({
                        'duration': frame_count / fps if fps > 0 else 0,
                        'fps': fps,
                        'frame_count': frame_count,
                        'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                        'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    })
                    cap.close()
        
        except Exception as e:
            logger.error(f"Error extracting metadata from {media_file.filename}: {e}")
    
    def process_audio_file(self, media_file: MediaFile, output_format: str = 'mp3') -> Optional[Path]:
        """Process audio file (convert, normalize, etc.)"""
        try:
            output_path = self.output_directory / f"{media_file.path.stem}_processed.{output_format}"
            
            # Convert audio using ffmpeg
            cmd = [
                'ffmpeg', '-i', str(media_file.path),
                '-acodec', 'libmp3lame',
                '-ab', '192k',
                '-ar', '44100',
                '-ac', '2',
                '-y',
                str(output_path)
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Add to processed files
            self.processed_files.add(media_file.filename)
            
            logger.info(f"Processed audio file: {media_file.filename}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error processing audio file {media_file.filename}: {e}")
            return None
    
    def process_video_file(self, media_file: MediaFile, output_format: str = 'mp4') -> Optional[Path]:
        """Process video file (convert, compress, add watermark)"""
        try:
            output_path = self.output_directory / f"{media_file.path.stem}_processed.{output_format}"
            
            # Convert video using ffmpeg with compression
            cmd = [
                'ffmpeg', '-i', str(media_file.path),
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',
                '-y',
                str(output_path)
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Add to processed files
            self.processed_files.add(media_file.filename)
            
            logger.info(f"Processed video file: {media_file.filename}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error processing video file {media_file.filename}: {e}")
            return None
    
    def generate_thumbnail(self, media_file: MediaFile, timestamp: float = 10) -> Optional[Path]:
        """Generate thumbnail from video file"""
        try:
            if media_file.file_type != 'video':
                return None
            
            thumbnail_path = self.output_directory / f"{media_file.path.stem}_thumb.jpg"
            
            # Extract thumbnail using ffmpeg
            cmd = [
                'ffmpeg', '-i', str(media_file.path),
                '-ss', str(timestamp),
                '-vframes', '1',
                '-q:v', '2',
                '-y',
                str(thumbnail_path)
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Resize thumbnail
            with Image.open(thumbnail_path) as img:
                img = img.resize((320, 240), Image.Resampling.LANCZOS)
                img.save(thumbnail_path, 'JPEG', quality=85)
            
            logger.info(f"Generated thumbnail for: {media_file.filename}")
            return thumbnail_path
            
        except Exception as e:
            logger.error(f"Error generating thumbnail for {media_file.filename}: {e}")
            return None
    
    def create_session_preview(self, session_config: Dict) -> Optional[Path]:
        """Create preview image for live session"""
        try:
            preview_path = self.output_directory / f"session_preview_{int(time.time())}.jpg"
            
            # Create base image
            img = Image.new('RGB', (1920, 1080), color='#1a1a1a')
            draw = ImageDraw.Draw(img)
            
            # Try to load fonts
            try:
                title_font = ImageFont.truetype("arial.ttf", 72)
                subtitle_font = ImageFont.truetype("arial.ttf", 36)
            except:
                title_font = ImageFont.load_default()
                subtitle_font = ImageFont.load_default()
            
            # Draw title
            title = session_config.get('title', 'Live Session')
            title_bbox = draw.textbbox((0, 0), title, font=title_font)
            title_width = title_bbox[2] - title_bbox[0]
            title_x = (1920 - title_width) // 2
            draw.text((title_x, 400), title, fill='white', font=title_font)
            
            # Draw subtitle
            subtitle = session_config.get('description', '')
            if subtitle:
                subtitle_bbox = draw.textbbox((0, 0), subtitle, font=subtitle_font)
                subtitle_width = subtitle_bbox[2] - subtitle_bbox[0]
                subtitle_x = (1920 - subtitle_width) // 2
                draw.text((subtitle_x, 500), subtitle, fill='#cccccc', font=subtitle_font)
            
            # Add timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            draw.text((50, 1000), timestamp, fill='#888888', font=subtitle_font)
            
            # Save image
            img.save(preview_path, 'JPEG', quality=90)
            
            logger.info(f"Created session preview: {preview_path}")
            return preview_path
            
        except Exception as e:
            logger.error(f"Error creating session preview: {e}")
            return None

class ContentUploader:
    """Upload processed content to MusicChain"""
    
    def __init__(self, api_client, upload_endpoint: str = "/upload"):
        self.api = api_client
        self.upload_endpoint = upload_endpoint
        self.upload_queue = []
        self.uploading = False
        
    def queue_upload(self, file_path: Path, session_id: int, metadata: Dict = None) -> bool:
        """Queue file for upload"""
        try:
            upload_info = {
                'file_path': file_path,
                'session_id': session_id,
                'metadata': metadata or {},
                'queued_at': datetime.now(),
                'status': 'queued'
            }
            
            self.upload_queue.append(upload_info)
            logger.info(f"Queued upload: {file_path.name}")
            return True
            
        except Exception as e:
            logger.error(f"Error queuing upload: {e}")
            return False
    
    def process_upload_queue(self) -> bool:
        """Process all queued uploads"""
        if self.uploading:
            return False
        
        self.uploading = True
        
        try:
            for upload_info in self.upload_queue:
                if upload_info['status'] == 'queued':
                    self._upload_file(upload_info)
            
            # Clear processed uploads
            self.upload_queue = [u for u in self.upload_queue if u['status'] != 'completed']
            return True
            
        except Exception as e:
            logger.error(f"Error processing upload queue: {e}")
            return False
        finally:
            self.uploading = False
    
    def _upload_file(self, upload_info: Dict) -> bool:
        """Upload single file to MusicChain"""
        try:
            file_path = upload_info['file_path']
            session_id = upload_info['session_id']
            metadata = upload_info['metadata']
            
            # Prepare file for upload
            with open(file_path, 'rb') as f:
                files = {
                    'file': (file_path.name, f, 'application/octet-stream')
                }
                
                data = {
                    'session_id': session_id,
                    'csrf_token': self.api.csrf_token
                }
                
                # Add metadata
                for key, value in metadata.items():
                    data[f'metadata_{key}'] = value
                
                # Upload file
                response = self.api.session.post(
                    f"{self.api.base_url}{self.upload_endpoint}",
                    files=files,
                    data=data
                )
            
            if response.status_code == 200:
                upload_info['status'] = 'completed'
                upload_info['completed_at'] = datetime.now()
                logger.info(f"Successfully uploaded: {file_path.name}")
                return True
            else:
                upload_info['status'] = 'failed'
                upload_info['error'] = response.text
                logger.error(f"Upload failed for {file_path.name}: {response.status_code}")
                return False
                
        except Exception as e:
            upload_info['status'] = 'failed'
            upload_info['error'] = str(e)
            logger.error(f"Error uploading {upload_info['file_path'].name}: {e}")
            return False

class PlaylistManager:
    """Manage playlists for live sessions"""
    
    def __init__(self, playlist_directory: str = "./playlists"):
        self.playlist_directory = Path(playlist_directory)
        self.playlist_directory.mkdir(exist_ok=True)
        self.playlists = {}
        
    def create_playlist(self, name: str, tracks: List[Dict]) -> bool:
        """Create playlist from track list"""
        try:
            playlist = {
                'name': name,
                'created_at': datetime.now().isoformat(),
                'tracks': tracks,
                'total_duration': sum(track.get('duration', 0) for track in tracks)
            }
            
            playlist_path = self.playlist_directory / f"{name}.json"
            with open(playlist_path, 'w') as f:
                json.dump(playlist, f, indent=2)
            
            self.playlists[name] = playlist
            logger.info(f"Created playlist: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating playlist: {e}")
            return False
    
    def load_playlist(self, name: str) -> Optional[Dict]:
        """Load playlist from file"""
        try:
            playlist_path = self.playlist_directory / f"{name}.json"
            if playlist_path.exists():
                with open(playlist_path, 'r') as f:
                    playlist = json.load(f)
                self.playlists[name] = playlist
                return playlist
            return None
            
        except Exception as e:
            logger.error(f"Error loading playlist {name}: {e}")
            return None
    
    def get_next_track(self, playlist_name: str, current_index: int = -1) -> Optional[Dict]:
        """Get next track from playlist"""
        playlist = self.playlists.get(playlist_name)
        if not playlist:
            return None
        
        next_index = current_index + 1
        if next_index < len(playlist['tracks']):
            return playlist['tracks'][next_index]
        
        return None
    
    def shuffle_playlist(self, name: str) -> bool:
        """Shuffle playlist tracks"""
        import random
        
        playlist = self.playlists.get(name)
        if not playlist:
            return False
        
        random.shuffle(playlist['tracks'])
        
        # Save shuffled playlist
        playlist_path = self.playlist_directory / f"{name}.json"
        with open(playlist_path, 'w') as f:
            json.dump(playlist, f, indent=2)
        
        logger.info(f"Shuffled playlist: {name}")
        return True

class ContentPipeline:
    """Main content pipeline coordinator"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.processor = ContentProcessor(
            config.get('media_directory', './media'),
            config.get('output_directory', './processed_media')
        )
        self.uploader = ContentUploader(config.get('api_client'))
        self.playlist_manager = PlaylistManager(config.get('playlist_directory', './playlists'))
        self.running = False
        self.pipeline_thread = None
        
    def start_pipeline(self):
        """Start content pipeline"""
        self.running = True
        
        def pipeline_loop():
            while self.running:
                try:
                    # Scan for new media
                    media_files = self.processor.scan_media_directory()
                    
                    # Process new files
                    for media_file in media_files:
                        self._process_media_file(media_file)
                    
                    # Process upload queue
                    self.uploader.process_upload_queue()
                    
                    # Wait before next scan
                    time.sleep(60)
                    
                except Exception as e:
                    logger.error(f"Error in pipeline loop: {e}")
                    time.sleep(30)
        
        self.pipeline_thread = threading.Thread(target=pipeline_loop, daemon=True)
        self.pipeline_thread.start()
        logger.info("Content pipeline started")
    
    def stop_pipeline(self):
        """Stop content pipeline"""
        self.running = False
        if self.pipeline_thread:
            self.pipeline_thread.join()
        logger.info("Content pipeline stopped")
    
    def _process_media_file(self, media_file: MediaFile):
        """Process individual media file"""
        try:
            processed_path = None
            
            if media_file.file_type == 'audio':
                processed_path = self.processor.process_audio_file(media_file)
            elif media_file.file_type == 'video':
                processed_path = self.processor.process_video_file(media_file)
                # Generate thumbnail
                self.processor.generate_thumbnail(media_file)
            
            if processed_path:
                # Queue for upload if session is active
                if self.config.get('current_session_id'):
                    self.uploader.queue_upload(
                        processed_path,
                        self.config['current_session_id'],
                        media_file.metadata
                    )
        
        except Exception as e:
            logger.error(f"Error processing media file {media_file.filename}: {e}")
    
    def prepare_session_content(self, session_config: Dict) -> bool:
        """Prepare content for upcoming session"""
        try:
            # Create session preview
            self.processor.create_session_preview(session_config)
            
            # Load or create playlist
            playlist_name = session_config.get('playlist', 'default')
            playlist = self.playlist_manager.load_playlist(playlist_name)
            
            if not playlist:
                # Create default playlist from available media
                media_files = self.processor.scan_media_directory(['*.mp3', '*.wav'])
                tracks = []
                
                for media_file in media_files[:20]:  # Limit to 20 tracks
                    tracks.append({
                        'filename': media_file.filename,
                        'title': media_file.metadata.get('title', media_file.filename),
                        'artist': media_file.metadata.get('artist', 'Unknown'),
                        'duration': media_file.metadata.get('duration', 0)
                    })
                
                self.playlist_manager.create_playlist(playlist_name, tracks)
            
            logger.info(f"Prepared content for session: {session_config.get('title')}")
            return True
            
        except Exception as e:
            logger.error(f"Error preparing session content: {e}")
            return False

# Example usage
if __name__ == "__main__":
    # Configuration
    config = {
        'media_directory': './media',
        'output_directory': './processed_media',
        'playlist_directory': './playlists',
        'api_client': None  # Would be actual API client
    }
    
    # Initialize content pipeline
    pipeline = ContentPipeline(config)
    
    # Start pipeline
    pipeline.start_pipeline()
    
    # Prepare session content
    session_config = {
        'title': 'Test Live Session',
        'description': 'Automated test session',
        'playlist': 'test_playlist'
    }
    pipeline.prepare_session_content(session_config)
    
    # Keep running
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        pipeline.stop_pipeline()
