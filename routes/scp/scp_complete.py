"""
Streaming Content Platform (SCP) routes module
Handles streaming platform integrations, file downloads, and content processing
"""

from flask import Blueprint, render_template, request, jsonify, send_file
from flask_login import login_required, current_user
import os
import requests
import tempfile
import shutil
from datetime import datetime, timedelta
from urllib.parse import urlparse
import re
from werkzeug.utils import secure_filename

from blockchain_models import db, User
from routes.constants.constants import STREAMING_PLATFORMS, SCP_STREAMING_CONFIG

# Create blueprint
scp_bp = Blueprint('scp', __name__, url_prefix='/scp')


@scp_bp.route('/streaming/platforms', methods=['GET'])
@login_required
def scp_streaming_platforms():
    """Get list of supported streaming platforms"""
    return jsonify({
        'platforms': STREAMING_PLATFORMS,
        'config': {
            'max_file_size': SCP_STREAMING_CONFIG["max_file_size"],
            'allowed_extensions': list(SCP_STREAMING_CONFIG["allowed_extensions"]),
            'user_limit': get_scp_download_limit(current_user)
        }
    })


@scp_bp.route('/file/<filename>', methods=['GET'])
@login_required
def serve_scp_file(filename):
    """Serve downloaded SCP files with authentication"""
    try:
        file_path = os.path.join(SCP_STREAMING_CONFIG["temp_directory"], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Check file extension
        file_ext = os.path.splitext(filename)[1].lower()
        if file_ext not in SCP_STREAMING_CONFIG["allowed_extensions"]:
            return jsonify({'error': 'File type not allowed'}), 403
        
        # Determine MIME type
        mime_types = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.mov': 'video/quicktime',
            '.mkv': 'video/x-matroska',
            '.avi': 'video/x-msvideo',
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/mp4',
            '.aac': 'audio/aac',
            '.flac': 'audio/flac',
            '.opus': 'audio/opus'
        }
        mimetype = mime_types.get(file_ext, 'application/octet-stream')
        
        return send_file(file_path, mimetype=mimetype, as_attachment=True)
        
    except Exception as e:
        current_app.logger.error(f"Error serving SCP file {filename}: {str(e)}")
        return jsonify({'error': 'Failed to serve file'}), 500


@scp_bp.route('/streaming/validate', methods=['POST'])
@login_required
def validate_streaming_url():
    """Validate and extract metadata from streaming platform URL"""
    try:
        data = request.get_json()
        url = data.get('url', '').strip()
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Parse URL and identify platform
        parsed_url = urlparse(url)
        platform = identify_platform(parsed_url.netloc)
        
        if not platform:
            return jsonify({'error': 'Unsupported platform'}), 400
        
        # Extract video/audio ID from URL
        content_id = extract_content_id(url, platform)
        
        if not content_id:
            return jsonify({'error': 'Invalid URL format'}), 400
        
        # Get metadata from platform API
        metadata = get_platform_metadata(platform, content_id)
        
        if not metadata:
            return jsonify({'error': 'Failed to fetch metadata'}), 400

        from musicchain.security.upload_ownership_guard import (
            check_external_url_preflight,
            record_ownership_waf_event,
            verify_extracted_media_ownership,
        )

        preflight = check_external_url_preflight(url, current_user, session=db.session)
        if not preflight.allowed:
            record_ownership_waf_event(preflight, url=url)
            return jsonify({'error': preflight.message, 'waf_blocked': True}), preflight.status_code

        meta_verdict = verify_extracted_media_ownership(
            url,
            {"uploader": metadata.get("author_name"), "webpage_url": url},
            current_user,
            session=db.session,
        )
        if not meta_verdict.allowed:
            record_ownership_waf_event(meta_verdict, url=url)
            return jsonify({'error': meta_verdict.message, 'waf_blocked': True}), meta_verdict.status_code
        
        # Check user download limit
        user_limit = get_scp_download_limit(current_user)
        if user_limit <= 0:
            return jsonify({'error': 'Download limit reached'}), 429
        
        return jsonify({
            'success': True,
            'platform': platform,
            'content_id': content_id,
            'metadata': metadata,
            'remaining_downloads': user_limit
        })
        
    except Exception as e:
        current_app.logger.error(f"Error validating streaming URL: {str(e)}")
        return jsonify({'error': 'Validation failed'}), 500


@scp_bp.route('/streaming/download', methods=['POST'])
@login_required
def download_streaming_content():
    """Download content from streaming platform"""
    try:
        data = request.get_json()
        platform = data.get('platform')
        content_id = data.get('content_id')
        quality = data.get('quality', 'medium')  # low, medium, high
        
        if not platform or not content_id:
            return jsonify({'error': 'Platform and content ID are required'}), 400
        
        # Check user download limit
        user_limit = get_scp_download_limit(current_user)
        if user_limit <= 0:
            return jsonify({'error': 'Download limit reached'}), 429
        
        # Get download URL from platform
        download_info = get_download_url(platform, content_id, quality)
        
        if not download_info:
            return jsonify({'error': 'Failed to get download URL'}), 400
        
        # Download the file
        filename = download_content_file(
            download_info['url'], 
            download_info['filename'],
            current_user.id
        )
        
        if not filename:
            return jsonify({'error': 'Download failed'}), 500
        
        # Update user download count
        update_scp_download_count(current_user.id)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'download_url': f'/scp/file/{filename}',
            'file_size': download_info.get('file_size'),
            'duration': download_info.get('duration')
        })
        
    except Exception as e:
        current_app.logger.error(f"Error downloading streaming content: {str(e)}")
        return jsonify({'error': 'Download failed'}), 500


@scp_bp.route('/streaming/process', methods=['POST'])
@login_required
def process_streaming_content():
    """Process downloaded content for MusicChain integration"""
    try:
        data = request.get_json()
        filename = data.get('filename')
        track_title = data.get('track_title', '')
        artist_name = data.get('artist_name', '')
        genre = data.get('genre', '')
        
        if not filename:
            return jsonify({'error': 'Filename is required'}), 400
        
        file_path = os.path.join(SCP_STREAMING_CONFIG["temp_directory"], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Process the file (extract metadata, convert if needed)
        processed_info = process_media_file(file_path, track_title, artist_name, genre)
        
        return jsonify({
            'success': True,
            'processed_info': processed_info,
            'ready_for_upload': True
        })
        
    except Exception as e:
        current_app.logger.error(f"Error processing streaming content: {str(e)}")
        return jsonify({'error': 'Processing failed'}), 500


@scp_bp.route('/streaming/upload-to-musicchain', methods=['POST'])
@login_required
def upload_to_musicchain():
    """Upload processed content to MusicChain"""
    try:
        from musicchain.growth.eligibility_v12 import (
            decision_error_payload,
            enforce_upload_publish_gate,
            is_draft_requested,
        )

        data = request.get_json() or {}
        want_draft = is_draft_requested(data)
        v12_allowed, v12_save_draft, v12_status, v12_decision = enforce_upload_publish_gate(
            db.session, current_user, want_draft=want_draft, endpoint='scp:upload_to_musicchain'
        )
        if not v12_allowed:
            return jsonify(decision_error_payload(v12_decision)), v12_status

        filename = data.get('filename')
        track_info = dict(data.get('track_info', {}) or {})
        if v12_save_draft:
            track_info['is_private'] = True
            track_info['is_published'] = False
        
        if not filename:
            return jsonify({'error': 'Filename is required'}), 400
        
        file_path = os.path.join(SCP_STREAMING_CONFIG["temp_directory"], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Create track record
        track = create_track_from_scp(current_user, file_path, track_info)
        
        if not track:
            return jsonify({'error': 'Failed to create track'}), 500
        
        # Clean up temp file
        try:
            os.remove(file_path)
        except:
            pass
        
        return jsonify({
            'success': True,
            'track_id': track.id,
            'track_url': f'/tracks/{track.id}',
            'message': 'Content successfully uploaded to MusicChain'
        })
        
    except Exception as e:
        current_app.logger.error(f"Error uploading to MusicChain: {str(e)}")
        return jsonify({'error': 'Upload failed'}), 500


@scp_bp.route('/dashboard')
@login_required
def scp_dashboard():
    """SCP dashboard for user"""
    # Get user's SCP statistics
    user_stats = get_scp_user_stats(current_user.id)
    
    # Get recent downloads
    recent_downloads = get_recent_scp_downloads(current_user.id, limit=10)
    
    return render_template(
        'scp_dashboard.html',
        title='Streaming Content Platform',
        user_stats=user_stats,
        recent_downloads=recent_downloads,
        platforms=STREAMING_PLATFORMS
    )


@scp_bp.route('/cleanup', methods=['POST'])
@login_required
def cleanup_temp_files():
    """Clean up temporary files (admin only)"""
    if not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    try:
        # Clean up files older than 1 hour
        cutoff_time = datetime.utcnow() - timedelta(hours=1)
        cleaned_count = 0
        
        temp_dir = SCP_STREAMING_CONFIG["temp_directory"]
        if os.path.exists(temp_dir):
            for filename in os.listdir(temp_dir):
                file_path = os.path.join(temp_dir, filename)
                if os.path.isfile(file_path):
                    file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    if file_time < cutoff_time:
                        os.remove(file_path)
                        cleaned_count += 1
        
        return jsonify({
            'success': True,
            'cleaned_files': cleaned_count
        })
        
    except Exception as e:
        current_app.logger.error(f"Error cleaning up temp files: {str(e)}")
        return jsonify({'error': 'Cleanup failed'}), 500


# Helper functions
def identify_platform(domain):
    """Identify streaming platform from domain"""
    platform_mapping = {
        'youtube.com': 'youtube',
        'youtu.be': 'youtube',
        'twitch.tv': 'twitch',
        'soundcloud.com': 'soundcloud',
        'open.spotify.com': 'spotify',
        'music.apple.com': 'apple_music',
        'bandcamp.com': 'bandcamp',
        'vimeo.com': 'vimeo',
        'mixcloud.com': 'mixcloud'
    }
    
    return platform_mapping.get(domain.lower())


def extract_content_id(url, platform):
    """Extract content ID from URL based on platform"""
    patterns = {
        'youtube': r'(?:youtube\.com/watch\?v=|youtu\.be/)([a-zA-Z0-9_-]{11})',
        'twitch': r'twitch\.tv/videos/(\d+)',
        'soundcloud': r'soundcloud\.com/[\w-]+/[\w-]+',
        'spotify': r'open\.spotify\.com/(track|album|playlist)/([a-zA-Z0-9]{22})',
        'apple_music': r'music\.apple\.com/[\w-]+/[\w-]+/([\w-]+)',
        'bandcamp': r'bandcamp\.com/[\w-]+/track/([\w-]+)',
        'vimeo': r'vimeo\.com/(\d+)',
        'mixcloud': r'mixcloud\.com/[\w-]+/[\w-]+'
    }
    
    pattern = patterns.get(platform)
    if pattern:
        match = re.search(pattern, url)
        return match.group(1) if match else None
    
    return None


def get_platform_metadata(platform, content_id):
    """Get metadata from platform API"""
    try:
        if platform == 'youtube':
            # Use YouTube oEmbed API
            url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={content_id}&format=json"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return {
                    'title': data.get('title'),
                    'author_name': data.get('author_name'),
                    'thumbnail_url': data.get('thumbnail_url'),
                    'type': 'video'
                }
        
        elif platform == 'soundcloud':
            # Use SoundCloud oEmbed API
            url = f"https://soundcloud.com/oembed?url=https://soundcloud.com/{content_id}&format=json"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return {
                    'title': data.get('title'),
                    'author_name': data.get('author_name'),
                    'thumbnail_url': data.get('thumbnail_url'),
                    'type': 'audio'
                }
        
        # Add other platforms as needed
        
    except Exception as e:
        current_app.logger.error(f"Error fetching metadata from {platform}: {str(e)}")
    
    return None


def get_download_url(platform, content_id, quality):
    """Get download URL for content (placeholder implementation)"""
    # This would integrate with actual download services
    # For now, return mock data
    return {
        'url': f'https://example.com/download/{platform}/{content_id}',
        'filename': f'{platform}_{content_id}.mp4',
        'file_size': 50000000,  # 50MB
        'duration': 180  # 3 minutes
    }


def download_content_file(url, filename, user_id):
    """Download content file to temporary directory"""
    try:
        # Create temp directory if it doesn't exist
        temp_dir = SCP_STREAMING_CONFIG["temp_directory"]
        os.makedirs(temp_dir, exist_ok=True)
        
        # Generate unique filename
        safe_filename = secure_filename(filename)
        unique_filename = f"{user_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{safe_filename}"
        file_path = os.path.join(temp_dir, unique_filename)
        
        # Download file
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        return unique_filename
        
    except Exception as e:
        current_app.logger.error(f"Error downloading file: {str(e)}")
        return None


def process_media_file(file_path, title, artist, genre):
    """Process media file and extract metadata"""
    # This would use libraries like moviepy, mutagen, etc.
    # For now, return basic info
    return {
        'title': title,
        'artist': artist,
        'genre': genre,
        'duration': 180,  # seconds
        'file_size': os.path.getsize(file_path),
        'format': 'mp4'
    }


def create_track_from_scp(user, file_path, track_info):
    """Create MusicChain track from SCP content"""
    try:
        from blockchain_models import Track
        from musicchain.growth.eligibility_v12 import enforce_upload_publish_gate
        from musicchain.growth.service import set_track_visibility
        from musicchain.security.upload_ownership_guard import (
            record_ownership_waf_event,
            verify_artistname_matches_user,
        )

        want_draft = bool(track_info.get('is_private') or track_info.get('is_published') is False)
        v12_allowed, v12_save_draft, _v12_status, _v12_decision = enforce_upload_publish_gate(
            db.session, user, want_draft=want_draft, endpoint='scp:create_track_from_scp'
        )
        if not v12_allowed:
            return None

        artist_verdict = verify_artistname_matches_user(track_info.get('artist'), user)
        if not artist_verdict.allowed:
            record_ownership_waf_event(artist_verdict)
            return None
        
        # Extract filename without extension
        filename = os.path.basename(file_path)
        name_without_ext = os.path.splitext(filename)[0]
        
        track = Track(
            user_id=user.id,
            title=track_info.get('title', name_without_ext),
            artistname=user.username,
            genre=track_info.get('genre', 'Unknown'),
            audio_filename=filename,
            track_image_filename='default.jpg',
            playtime=track_info.get('duration', 180),
            is_deleted=False,
            uploaded_at=datetime.utcnow()
        )
        if v12_save_draft:
            set_track_visibility(track, is_published=False, is_private=True)
        else:
            set_track_visibility(track, is_published=True, is_private=False)
        
        db.session.add(track)
        db.session.commit()
        
        return track
        
    except Exception as e:
        current_app.logger.error(f"Error creating track from SCP: {str(e)}")
        return None


def get_scp_download_limit(user):
    """Get user's SCP download limit"""
    # Check user tier
    if user.badge in ['Diamond', 'Saphir', 'Pearl']:
        return SCP_STREAMING_CONFIG["user_rate_limit"]["premium_tier"]
    else:
        return SCP_STREAMING_CONFIG["user_rate_limit"]["free_tier"]


def update_scp_download_count(user_id):
    """Update user's SCP download count"""
    # This would track downloads in a separate table
    pass


def get_scp_user_stats(user_id):
    """Get user's SCP statistics"""
    # Mock statistics
    return {
        'total_downloads': 5,
        'remaining_downloads': 5,
        'last_download': datetime.utcnow() - timedelta(days=1),
        'favorite_platform': 'youtube'
    }


def get_recent_scp_downloads(user_id, limit=10):
    """Get user's recent SCP downloads"""
    # Mock data
    return [
        {
            'title': 'Sample Track',
            'platform': 'youtube',
            'downloaded_at': datetime.utcnow() - timedelta(hours=2),
            'file_size': 50000000
        }
    ]
