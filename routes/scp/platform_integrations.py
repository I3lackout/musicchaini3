"""
SCP Platform Integration routes
Handles specific integrations with streaming platforms like YouTube, SoundCloud, etc.
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
import requests
import re
from urllib.parse import urlparse, parse_qs

from blockchain_models import db, User
from routes.constants.constants import STREAMING_PLATFORMS

# Create blueprint
platform_bp = Blueprint('platform', __name__, url_prefix='/platform')


@platform_bp.route('/youtube/validate', methods=['POST'])
@login_required
def validate_youtube_url():
    """Validate YouTube URL and extract video information"""
    try:
        data = request.get_json()
        url = data.get('url', '').strip()
        
        # Extract video ID
        video_id = extract_youtube_video_id(url)
        if not video_id:
            return jsonify({'error': 'Invalid YouTube URL'}), 400
        
        # Get video metadata
        metadata = get_youtube_metadata(video_id)
        if not metadata:
            return jsonify({'error': 'Failed to fetch video information'}), 400
        
        return jsonify({
            'success': True,
            'platform': 'youtube',
            'video_id': video_id,
            'metadata': metadata
        })
        
    except Exception as e:
        return jsonify({'error': 'Validation failed'}), 500


@platform_bp.route('/soundcloud/validate', methods=['POST'])
@login_required
def validate_soundcloud_url():
    """Validate SoundCloud URL and extract track information"""
    try:
        data = request.get_json()
        url = data.get('url', '').strip()
        
        # Extract track info
        track_info = extract_soundcloud_info(url)
        if not track_info:
            return jsonify({'error': 'Invalid SoundCloud URL'}), 400
        
        return jsonify({
            'success': True,
            'platform': 'soundcloud',
            'metadata': track_info
        })
        
    except Exception as e:
        return jsonify({'error': 'Validation failed'}), 500


@platform_bp.route('/spotify/validate', methods=['POST'])
@login_required
def validate_spotify_url():
    """Validate Spotify URL and extract track information"""
    try:
        data = request.get_json()
        url = data.get('url', '').strip()
        
        # Extract track info
        track_info = extract_spotify_info(url)
        if not track_info:
            return jsonify({'error': 'Invalid Spotify URL'}), 400
        
        return jsonify({
            'success': True,
            'platform': 'spotify',
            'metadata': track_info
        })
        
    except Exception as e:
        return jsonify({'error': 'Validation failed'}), 500


@platform_bp.route('/youtube/download', methods=['POST'])
@login_required
def download_youtube_video():
    """Download YouTube video"""
    try:
        data = request.get_json()
        video_id = data.get('video_id')
        quality = data.get('quality', 'medium')
        
        if not video_id:
            return jsonify({'error': 'Video ID is required'}), 400
        
        # Get download options
        download_info = get_youtube_download_options(video_id, quality)
        
        if not download_info:
            return jsonify({'error': 'Failed to get download options'}), 400
        
        return jsonify({
            'success': True,
            'download_info': download_info
        })
        
    except Exception as e:
        return jsonify({'error': 'Download failed'}), 500


@platform_bp.route('/soundcloud/download', methods=['POST'])
@login_required
def download_soundcloud_track():
    """Download SoundCloud track"""
    try:
        data = request.get_json()
        url = data.get('url')
        quality = data.get('quality', 'medium')
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Get download info
        download_info = get_soundcloud_download_info(url, quality)
        
        if not download_info:
            return jsonify({'error': 'Failed to get download info'}), 400
        
        return jsonify({
            'success': True,
            'download_info': download_info
        })
        
    except Exception as e:
        return jsonify({'error': 'Download failed'}), 500


# Helper functions for platform integrations
def extract_youtube_video_id(url):
    """Extract YouTube video ID from URL"""
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([a-zA-Z0-9_-]{11})',
        r'youtube\.com/watch\?.*v=([a-zA-Z0-9_-]{11})'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None


def get_youtube_metadata(video_id):
    """Get YouTube video metadata using oEmbed API"""
    try:
        url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            return {
                'title': data.get('title'),
                'author_name': data.get('author_name'),
                'author_url': data.get('author_url'),
                'thumbnail_url': data.get('thumbnail_url'),
                'type': 'video',
                'width': data.get('width'),
                'height': data.get('height')
            }
    except Exception as e:
        print(f"Error fetching YouTube metadata: {e}")
    
    return None


def get_youtube_download_options(video_id, quality):
    """Get YouTube video download options"""
    # This would integrate with youtube-dl or yt-dlp
    # For now, return mock data
    quality_options = {
        'low': {'format': 'mp4', 'resolution': '360p', 'file_size': '10MB'},
        'medium': {'format': 'mp4', 'resolution': '720p', 'file_size': '25MB'},
        'high': {'format': 'mp4', 'resolution': '1080p', 'file_size': '50MB'}
    }
    
    return {
        'video_id': video_id,
        'title': 'Sample YouTube Video',
        'duration': '3:45',
        'options': quality_options.get(quality, quality_options['medium']),
        'download_url': f'https://example.com/download/youtube/{video_id}?quality={quality}'
    }


def extract_soundcloud_info(url):
    """Extract SoundCloud track information"""
    try:
        # Use SoundCloud oEmbed API
        api_url = f"https://soundcloud.com/oembed?url={url}&format=json"
        response = requests.get(api_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            return {
                'title': data.get('title'),
                'author_name': data.get('author_name'),
                'author_url': data.get('author_url'),
                'thumbnail_url': data.get('thumbnail_url'),
                'type': 'audio'
            }
    except Exception as e:
        print(f"Error fetching SoundCloud info: {e}")
    
    return None


def get_soundcloud_download_info(url, quality):
    """Get SoundCloud track download info"""
    # This would integrate with SoundCloud API
    return {
        'url': url,
        'title': 'Sample SoundCloud Track',
        'duration': '4:20',
        'format': 'mp3',
        'file_size': '8MB',
        'download_url': f'https://example.com/download/soundcloud/{hash(url)}'
    }


def extract_spotify_info(url):
    """Extract Spotify track information"""
    try:
        # Extract track ID from Spotify URL
        match = re.search(r'spotify\.com/track/([a-zA-Z0-9]{22})', url)
        if not match:
            return None
        
        track_id = match.group(1)
        
        # Use Spotify Web API (would need authentication)
        # For now, return mock data
        return {
            'title': 'Sample Spotify Track',
            'artist': 'Sample Artist',
            'album': 'Sample Album',
            'duration': '3:30',
            'type': 'audio'
        }
    except Exception as e:
        print(f"Error extracting Spotify info: {e}")
    
    return None


@platform_bp.route('/supported')
@login_required
def supported_platforms():
    """Get list of supported platforms with their capabilities"""
    platforms = {}
    
    for platform_id, config in STREAMING_PLATFORMS.items():
        platforms[platform_id] = {
            'name': config['name'],
            'icon': config['icon'],
            'supported_formats': config['supported_formats'],
            'requires_auth': config['requires_auth'],
            'rate_limit': config['rate_limit']
        }
    
    return jsonify({
        'platforms': platforms,
        'total_supported': len(platforms)
    })


@platform_bp.route('/search/<platform>', methods=['GET'])
@login_required
def search_platform_content(platform):
    """Search for content on a specific platform"""
    try:
        query = request.args.get('q', '').strip()
        if not query:
            return jsonify({'error': 'Search query is required'}), 400
        
        if platform not in STREAMING_PLATFORMS:
            return jsonify({'error': 'Unsupported platform'}), 400
        
        # Mock search results
        results = [
            {
                'id': '123',
                'title': f'Search result for "{query}"',
                'artist': 'Sample Artist',
                'thumbnail': 'https://example.com/thumb.jpg',
                'duration': '3:45',
                'url': f'https://example.com/{platform}/123'
            }
        ]
        
        return jsonify({
            'success': True,
            'platform': platform,
            'query': query,
            'results': results,
            'total': len(results)
        })
        
    except Exception as e:
        return jsonify({'error': 'Search failed'}), 500
