"""
API Routes Module
Handles all API endpoints
"""

import logging
import math
import os

from flask import Blueprint, request, jsonify, make_response, current_app, send_file, abort
from flask_login import login_required, current_user
from datetime import date, datetime, timedelta
from decimal import Decimal

from blockchain_models import Track, Notification
from extensions import db, csrf
from sqlalchemy import func
from routes.tier.tier_functions import resolve_tier

# Create blueprint
api_bp = Blueprint('api', __name__, url_prefix='/api')

logger = logging.getLogger(__name__)


def _json_safe_analytics(value):
    if isinstance(value, Decimal):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_safe_analytics(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe_analytics(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


@api_bp.route('/health')
def health_check():
    """Health check endpoint"""
    try:
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'version': '1.0.0'
        })
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({'status': 'unhealthy'}), 500

@api_bp.route('/user/profile')
@login_required
def user_profile():
    """Get current user profile with balances and listening stats for mobile."""
    try:
        try:
            from routes.user.listening_stats import listening_stats_for_user
            l_stats = listening_stats_for_user(current_user)
            playtime_sec = float(l_stats.get('total_given_playtime', 0) or 0)
            listened_sec = float(l_stats.get('total_received_playtime', 0) or 0)
            given_listenings = int(l_stats.get('total_given_listenings', 0) or 0)
            received_listenings = int(l_stats.get('total_received_listenings', 0) or 0)
        except Exception:
            playtime_sec = float(getattr(current_user, 'user_total_given_playtime', 0) or 0)
            listened_sec = float(getattr(current_user, 'user_total_received_playtime', 0) or 0)
            given_listenings = int(getattr(current_user, 'user_total_given_listenings', 0) or 0)
            received_listenings = int(getattr(current_user, 'user_total_received_listenings', 0) or 0)
        mccc = float(getattr(current_user, 'mccc_balance', 0) or 0)
        fuel = float(getattr(current_user, 'fuel_balance', 0) or 0)
        gas = float(getattr(current_user, 'gas_balance', 0) or 0)
        money = float(getattr(current_user, 'money_balance', 0) or 0)
        money_usd = float(getattr(current_user, 'money_usd_balance', 0) or 0)
        itc = float(getattr(current_user, 'itc_balance', 0) or getattr(current_user, 'itc_coins', 0) or 0)
        avatar_path = getattr(current_user, 'profile_picture_path', None)

        membership_tier = resolve_tier(current_user)

        user_data = {
            'id': current_user.id,
            'username': current_user.username,
            'email': current_user.email,
            'created_at': current_user.created_at.isoformat() if getattr(current_user, 'created_at', None) else None,
            'profile_picture_path': avatar_path,
            'avatar': avatar_path,
            'membership_tier': membership_tier,
            'badge': getattr(current_user, 'badge', None) or membership_tier,
            'playtime': playtime_sec / 60.0,
            'listened': listened_sec / 60.0,
            'total_given_listenings': given_listenings,
            'total_received_listenings': received_listenings,
            'mccc_balance': mccc,
            'fuel_balance': fuel,
            'gas_balance': gas,
            'money_balance': money,
            'money_usd_balance': money_usd,
            'itc_balance': itc,
            'earned': {
                'euro': money,
                'dollar': money_usd,
                'mccc': mccc,
                'fuel': fuel,
                'gas': gas,
                'itc': itc,
            },
            'is_authenticated': current_user.is_authenticated,
        }
        return jsonify(user_data)
    except Exception as e:
        logger.error(f"Error fetching user profile: {e}")
        return jsonify({'error': 'Failed to fetch profile'}), 500

@api_bp.route('/user/stats')
@login_required
def user_stats():
    """Get user statistics"""
    try:
        stats = {
            'tracks_uploaded': 0,
            'total_listeners': 0,
            'total_playtime': 0,
            'followers_count': 0,
            'following_count': 0,
            'mccc_balance': getattr(current_user, 'mccc_balance', 0)
        }
        # This would fetch actual stats from database
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Error fetching user stats: {e}")
        return jsonify({'error': 'Failed to fetch stats'}), 500

@api_bp.route('/user/analytics/overview')
@login_required
def user_analytics_overview():
    """Return the desktop analytics overview as JSON for native Android screens."""
    try:
        from economics.analytics import get_user_economics_summary
        from routes.user.analytics_context import build_user_analytics_context

        context = build_user_analytics_context(current_user, apply_continuity_overlay=True)
        keys = (
            'username',
            'uploaded_tracks_count',
            'upload_passes',
            'base_upload_quota',
            'active_upload_passes_count',
            'consumed_upload_passes_count',
            'num_followers',
            'num_followings',
            'total_received_listenings',
            'total_received_playtime',
            'total_given_listenings',
            'total_given_playtime',
            'own_plays_count',
            'own_plays_playtime',
            'own_plays_effective_playtime',
            'track_following_count',
            'track_follow_count',
            'likening_count',
            'like_count',
            'boosting_count',
            'boost_count',
            'downloading_count',
            'download_count',
            'commenting_count',
            'comment_count',
            'received_data_pia',
            'given_data_pia',
            'listening_rewards',
            'listening_mccc',
            'listening_fuel',
            'listening_gas',
            'like_count_mccc',
            'like_count_fuel',
            'like_count_gas',
            'boost_count_mccc',
            'boost_count_fuel',
            'boost_count_gas',
            'follow_count_mccc',
            'follow_count_fuel',
            'follow_count_gas',
            'download_count_mccc',
            'download_count_fuel',
            'download_count_gas',
            'comment_count_mccc',
            'comment_count_fuel',
            'comment_count_gas',
            'listened_mccc',
            'listened_fuel',
            'listened_gas',
            'liked_count_mccc',
            'liked_count_fuel',
            'liked_count_gas',
            'boosted_count_mccc',
            'boosted_count_fuel',
            'boosted_count_gas',
            'followed_count_mccc',
            'followed_count_fuel',
            'followed_count_gas',
            'downloaded_count_mccc',
            'downloaded_count_fuel',
            'downloaded_count_gas',
            'commented_count_mccc',
            'commented_count_fuel',
            'commented_count_gas',
            'total_mccc',
            'total_fuel',
            'total_gas',
            'total_like_mccc',
            'total_like_fuel',
            'total_like_gas',
            'total_boost_mccc',
            'total_boost_fuel',
            'total_boost_gas',
            'total_follow_mccc',
            'total_follow_fuel',
            'total_follow_gas',
            'total_download_mccc',
            'total_download_fuel',
            'total_download_gas',
            'total_comment_mccc',
            'total_comment_fuel',
            'total_comment_gas',
            'total_total_mccc',
            'total_total_fuel',
            'total_total_gas',
            'interaction_stats',
            'total_received',
            'total_given',
            'total_overall',
            'just_listened_points',
            'sia_stats',
            'sia_total_viewer',
            'sia_total_host',
            'sia_total_overall',
            'aia_chart_stats',
            'aia_creator_campaigns',
            'aia_viewer_campaigns',
            'aia_total_creator',
            'aia_total_viewer',
            'aia_total_overall',
        )
        payload = {key: _json_safe_analytics(context.get(key)) for key in keys}
        payload['username'] = getattr(current_user, 'username', None)
        payload['economics'] = _json_safe_analytics(
            get_user_economics_summary(current_user, timeframe='95d')
        )
        return jsonify(payload)
    except Exception as e:
        logger.error(f"Error fetching analytics overview: {e}")
        return jsonify({'error': 'Failed to fetch analytics overview'}), 500

@api_bp.route('/tracks')
def tracks():
    """Get tracks with pagination and filtering"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        genre = request.args.get('genre', '')
        search = request.args.get('search', '')
        
        # This would fetch actual tracks with filtering
        tracks = []
        total = 0
        
        return jsonify({
            'tracks': tracks,
            'total': total,
            'page': page,
            'per_page': per_page,
            'filters': {
                'genre': genre,
                'search': search
            }
        })
    except Exception as e:
        logger.error(f"Error fetching tracks: {e}")
        return jsonify({'error': 'Failed to fetch tracks'}), 500

@api_bp.route('/tracks/<int:track_id>')
def track_detail(track_id):
    """Get track details"""
    try:
        # This would fetch actual track data
        track = None
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        return jsonify(track)
    except Exception as e:
        logger.error(f"Error fetching track {track_id}: {e}")
        return jsonify({'error': 'Failed to fetch track'}), 500

@api_bp.route('/users')
def users():
    """Get users with pagination and filtering"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        
        # This would fetch actual users with filtering
        users = []
        total = 0
        
        return jsonify({
            'users': users,
            'total': total,
            'page': page,
            'per_page': per_page,
            'search': search
        })
    except Exception as e:
        logger.error(f"Error fetching users: {e}")
        return jsonify({'error': 'Failed to fetch users'}), 500

@api_bp.route('/users/<username>')
def user_detail(username):
    """Get user details"""
    try:
        # This would fetch actual user data
        user = None
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify(user)
    except Exception as e:
        logger.error(f"Error fetching user {username}: {e}")
        return jsonify({'error': 'Failed to fetch user'}), 500

@api_bp.route('/search')
def search():
    """Global search endpoint"""
    try:
        query = request.args.get('q', '').strip()
        type_filter = request.args.get('type', 'all')  # all, tracks, users, artists
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        if not query:
            return jsonify({'error': 'Search query is required'}), 400
        
        results = {
            'tracks': [],
            'users': [],
            'artists': []
        }
        
        # This would perform actual search
        total = 0
        
        return jsonify({
            'query': query,
            'type': type_filter,
            'results': results,
            'total': total,
            'page': page,
            'per_page': per_page
        })
    except Exception as e:
        logger.error(f"Error in search: {e}")
        return jsonify({'error': 'Search failed'}), 500

@api_bp.route('/analytics/dashboard')
@login_required
def analytics_dashboard():
    """Get dashboard analytics data"""
    try:
        # This would fetch actual analytics data
        analytics = {
            'total_users': 0,
            'total_tracks': 0,
            'total_plays': 0,
            'total_revenue': 0,
            'daily_stats': [],
            'genre_distribution': {},
            'top_tracks': [],
            'top_artists': []
        }
        return jsonify(analytics)
    except Exception as e:
        logger.error(f"Error fetching analytics: {e}")
        return jsonify({'error': 'Failed to fetch analytics'}), 500

def _serve_playable_track_media(track_id: int, filename_attr: str, media_label: str):
    """Serve track audio or video only when the viewer may play the track."""
    from musicchain.growth.service import user_can_play_track

    track = db.session.get(Track, track_id)
    if track is None or getattr(track, 'is_deleted', False):
        return jsonify({'error': 'Track not found'}), 404
    if not user_can_play_track(track, current_user):
        return jsonify({'error': 'Track is not available for playback'}), 403
    filename = getattr(track, filename_attr, None)
    if filename:
        media_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        if os.path.isfile(media_path):
            return send_file(media_path, as_attachment=False, conditional=True)
    if media_label == 'video':
        from routes.helpers.track_enrichment import resolve_full_track_video_path

        rendered_path = resolve_full_track_video_path(track.id, instance_path=current_app.instance_path)
        if rendered_path is not None:
            return send_file(str(rendered_path), mimetype='video/mp4', as_attachment=False, conditional=True)
    if not filename:
        return jsonify({'error': f'No {media_label} for this track'}), 404
    return jsonify({'error': f'{media_label.capitalize()} file not found'}), 404


@api_bp.route('/track_audio/<int:track_id>')
def track_audio(track_id):
    """Serve track audio for mobile player (matches legacy /api/track_audio path)."""
    try:
        return _serve_playable_track_media(track_id, 'audio_filename', 'audio')
    except Exception as e:
        logger.error(f"Error serving track audio {track_id}: {e}")
        return jsonify({'error': 'Failed to serve audio'}), 500


@api_bp.route('/track_video/<int:track_id>')
def track_video(track_id):
    """Serve uploaded or full-length rendered track video for web and mobile players."""
    try:
        return _serve_playable_track_media(track_id, 'video_filename', 'video')
    except Exception as e:
        logger.error(f"Error serving track video {track_id}: {e}")
        return jsonify({'error': 'Failed to serve video'}), 500


@api_bp.route('/notifications')
@login_required
def notifications():
    """Get user notifications (optional ?channel=system|messages)."""
    try:
        try:
            from routes.helpers.system_alerts import sync_claim_eligible_alert_for_user
            sync_claim_eligible_alert_for_user(current_user)
        except Exception as sync_err:
            logger.debug(f"sync_claim_eligible_alert_for_user error: {sync_err}")

        from routes.helpers.notification_channels import notification_channel, serialize_notification

        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 50)
        channel_filter = (request.args.get('channel') or '').strip().lower()
        direction_filter = (request.args.get('direction') or '').strip().lower()
        offset = max(page - 1, 0) * per_page

        base_query = Notification.query.filter_by(user_id=current_user.id)
        rows = (
            base_query.order_by(Notification.timestamp.desc())
            .all()
        )
        from blockchain_models import prefetch_resolved_pentablock_hashes
        prefetch_resolved_pentablock_hashes(rows)

        all_serialized = [serialize_notification(row) for row in rows]
        system_unread = sum(
            1 for n in all_serialized if not n.get('read') and n.get('channel') == 'system'
        )
        messages_unread = sum(
            1 for n in all_serialized if not n.get('read') and n.get('channel') == 'messages'
        )
        messages_input_unread = sum(
            1
            for n in all_serialized
            if not n.get('read') and n.get('channel') == 'messages' and n.get('direction') == 'input'
        )
        messages_output_unread = sum(
            1
            for n in all_serialized
            if not n.get('read') and n.get('channel') == 'messages' and n.get('direction') == 'output'
        )

        serialized = all_serialized
        if channel_filter in ('system', 'messages'):
            serialized = [n for n in serialized if n.get('channel') == channel_filter]
        if direction_filter in ('input', 'output'):
            serialized = [
                n for n in serialized
                if n.get('channel') == 'messages' and n.get('direction') == direction_filter
            ]

        total = len(serialized)
        unread_count = sum(1 for n in serialized if not n.get('read'))
        page_rows = serialized[offset : offset + per_page]

        return jsonify({
            'notifications': page_rows,
            'total': total,
            'unread_count': unread_count,
            'system_unread_count': system_unread,
            'messages_unread_count': messages_unread,
            'messages_input_unread_count': messages_input_unread,
            'messages_output_unread_count': messages_output_unread,
            'page': page,
            'per_page': per_page,
            'channel': channel_filter or 'all',
            'direction': direction_filter or 'all',
        })
    except Exception as e:
        logger.error(f"Error fetching notifications: {e}")
        return jsonify({'error': 'Failed to fetch notifications'}), 500


@api_bp.route('/playlists', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def user_playlists():
    """User playlists for mobile library tab (GET list, POST create)."""
    try:
        from routes.track.track_routes import Playlist, PlaylistTrack
        from datetime import datetime

        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            playlist_name = (data.get('name') or '').strip()
            playlist_description = (data.get('description') or '').strip()
            is_public = bool(data.get('is_public', False))
            if not playlist_name:
                return jsonify({'success': False, 'error': 'Playlist name is required'}), 400

            invite_key = None
            if is_public:
                import secrets
                invite_key = secrets.token_urlsafe(24)

            new_playlist = Playlist(
                name=playlist_name,
                description=playlist_description,
                user_id=current_user.id,
                is_public=is_public,
                invite_key=invite_key,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.session.add(new_playlist)
            db.session.commit()
            return jsonify({
                'success': True,
                'id': new_playlist.id,
                'name': new_playlist.name,
                'description': new_playlist.description or '',
                'playlist': {
                    'id': str(new_playlist.id),
                    'user_id': new_playlist.user_id,
                    'is_owner': True,
                    'name': new_playlist.name,
                    'description': new_playlist.description or '',
                    'trackCount': 0,
                    'duration': '—',
                    'isPublic': bool(new_playlist.is_public),
                    'cover_image_filename': None,
                    'background_image_filename': None,
                },
            }), 201

        playlists = (
            Playlist.query.filter_by(user_id=current_user.id)
            .order_by(Playlist.updated_at.desc())
            .all()
        )
        payload = []
        for playlist in playlists:
            pt_tracks = (
                db.session.query(Track)
                .join(PlaylistTrack, Track.id == PlaylistTrack.track_id)
                .filter(PlaylistTrack.playlist_id == playlist.id, Track.is_deleted == False)
                .order_by(PlaylistTrack.position)
                .all()
            )
            track_count = len(pt_tracks)
            from musicchain.core.live_resource_terminal import resolve_track_audio_duration
            total_playtime = sum((resolve_track_audio_duration(t) or 0.0) for t in pt_tracks)
            minutes = int(float(total_playtime) // 60)
            cover_track = pt_tracks[0] if pt_tracks else None
            payload.append({
                'id': str(playlist.id),
                'user_id': playlist.user_id,
                'is_owner': (playlist.user_id == current_user.id),
                'name': playlist.name,
                'description': playlist.description or '',
                'trackCount': track_count,
                'duration': f'{minutes} min' if minutes else ('<1 min' if track_count > 0 else '—'),
                'isPublic': bool(playlist.is_public),
                'cover_image_filename': getattr(cover_track, 'track_image_filename', None) if cover_track else None,
                'background_image_filename': getattr(cover_track, 'background_image_filename', None) if cover_track else None,
            })
        return jsonify({'success': True, 'playlists': payload})
    except Exception as e:
        logger.error(f"Error fetching playlists: {e}")
        return jsonify({'success': False, 'error': 'Failed to fetch playlists'}), 500


def _format_playtime(seconds) -> str:
    if not seconds:
        return '--:--'
    total = int(float(seconds))
    minutes, secs = divmod(total, 60)
    return f'{minutes}:{secs:02d}'


def _mobile_playlist_track(track):
    from musicchain.core.live_resource_terminal import resolve_track_audio_duration

    playback_mode = getattr(track, 'playback_mode', None) or (
        'video' if track.video_filename and not track.audio_filename else 'audio'
    )
    dur_sec = resolve_track_audio_duration(track)
    return {
        'id': str(track.id),
        'title': track.title or track.trackname,
        'artist': track.artistname,
        'duration': _format_playtime(dur_sec),
        'duration_seconds': dur_sec,
        'playback_mode': playback_mode,
        'video_resolution': getattr(track, 'video_resolution', None),
        'audio_filename': track.audio_filename,
        'video_filename': track.video_filename,
        'track_image_filename': track.track_image_filename,
        'background_image_filename': getattr(track, 'background_image_filename', None),
        'waveform_image_filename': track.waveform_image_filename,
    }


@api_bp.route('/favourites')
@login_required
def user_favourites():
    """Favourited tracks for the mobile Playlists tab (built-in Favourites playlist)."""
    try:
        from blockchain_models import UserFavourite

        rows = (
            db.session.query(Track)
            .join(UserFavourite, UserFavourite.track_id == Track.id)
            .filter(
                UserFavourite.user_id == current_user.id,
                Track.is_deleted == False,
            )
            .order_by(UserFavourite.timestamp.desc())
            .all()
        )
        return jsonify({
            'success': True,
            'tracks': [_mobile_playlist_track(track) for track in rows],
        })
    except Exception as e:
        logger.error(f"Error fetching favourites: {e}")
        return jsonify({'success': False, 'error': 'Failed to fetch favourites'}), 500


@api_bp.route('/playlists/<int:playlist_id>/tracks')
@login_required
def playlist_tracks(playlist_id):
    """Tracks in a user playlist for mobile playback."""
    try:
        from routes.track.track_routes import Playlist, PlaylistTrack

        playlist = Playlist.query.get(playlist_id)
        if not playlist:
            return jsonify({'success': False, 'error': 'Playlist not found'}), 404
        if playlist.user_id != current_user.id and not bool(playlist.is_public):
            return jsonify({'success': False, 'error': 'Forbidden'}), 403

        playlist_tracks = (
            db.session.query(Track)
            .join(PlaylistTrack, Track.id == PlaylistTrack.track_id)
            .filter(
                PlaylistTrack.playlist_id == playlist_id,
                Track.is_deleted == False,
            )
            .order_by(PlaylistTrack.position)
            .all()
        )
        return jsonify({
            'success': True,
            'user_id': playlist.user_id,
            'is_owner': (playlist.user_id == current_user.id),
            'tracks': [_mobile_playlist_track(track) for track in playlist_tracks],
        })
    except Exception as e:
        logger.error(f"Error fetching playlist tracks {playlist_id}: {e}")
        return jsonify({'success': False, 'error': 'Failed to fetch playlist tracks'}), 500


@api_bp.route('/waveform/cyan/<path:filename>')
def api_bp_waveform_cyan(filename):
    """Convert opaque red/black waveform images to transparent bright-cyan (#00F8FF) PNGs."""
    import hashlib
    import os
    from flask import current_app, send_file
    from PIL import Image, ImageChops, ImageOps

    try:
        clean_name = os.path.basename(filename or '').strip()
        if not clean_name:
            return jsonify({'error': 'Missing waveform filename'}), 404
        upload_dir = current_app.config.get('UPLOAD_FOLDER') or os.path.join(current_app.root_path, 'static', 'uploads')
        if not os.path.isabs(upload_dir):
            upload_dir = os.path.join(current_app.root_path, upload_dir)
        src_path = os.path.join(upload_dir, clean_name)
        if not os.path.isfile(src_path):
            return jsonify({'error': 'Waveform image not found'}), 404
        cache_dir = os.path.join(upload_dir, 'cyan_waveforms')
        os.makedirs(cache_dir, exist_ok=True)
        cache_hash = hashlib.md5(f"{clean_name}:{int(os.path.getmtime(src_path))}:v2".encode('utf-8')).hexdigest()[:16]
        cache_path = os.path.join(cache_dir, f"{cache_hash}_cyan.png")
        if not os.path.isfile(cache_path):
            with Image.open(src_path) as raw_im:
                im = raw_im.convert('RGBA')
                r, g, b, a = im.split()
                corner = im.getpixel((0, 0))
                corner_lum = (corner[0] + corner[1] + corner[2]) / 3.0 if len(corner) >= 3 else 0.0
                if corner_lum > 220 and (len(corner) < 4 or corner[3] > 200):
                    lum = ImageOps.invert(im.convert('L'))
                else:
                    lum = ImageChops.lighter(ImageChops.lighter(r, g), b)
                lum = ImageChops.multiply(lum, a)
                lum = lum.point(lambda v: 0 if v < 6 else min(255, int(v * 1.28)))
                bbox = lum.getbbox()
                if bbox and (bbox[2] - bbox[0]) > int(im.width * 0.5):
                    x0, _, x1, _ = bbox
                    lum = lum.crop((x0, 0, x1, im.height))
                w_out, h_out = lum.size
                out_im = Image.merge(
                    'RGBA',
                    (
                        Image.new('L', (w_out, h_out), 0),
                        Image.new('L', (w_out, h_out), 248),
                        Image.new('L', (w_out, h_out), 255),
                        lum,
                    ),
                )
                tmp_path = f"{cache_path}.tmp.{os.getpid()}"
                out_im.save(tmp_path, format='PNG', optimize=True)
                os.replace(tmp_path, cache_path)
        resp = send_file(cache_path, mimetype='image/png', conditional=True)
        resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        return resp
    except Exception as e:
        logger.error(f"Error generating cyan waveform for {filename}: {e}")
        return jsonify({'error': 'Waveform render failed'}), 500


@api_bp.route('/user/<int:user_id>/followings', methods=['GET'])
@login_required
def api_user_followings(user_id):
    """Return native JSON list of following and follower users for mobile."""
    from blockchain_models import User, UserFollower

    target = db.session.get(User, user_id)
    if not target or getattr(target, 'is_deleted', False):
        return jsonify({'ok': False, 'error': 'User not found'}), 404

    following_rows = UserFollower.query.filter_by(profile_follower_id=target.id).all()
    follower_rows = UserFollower.query.filter_by(profile_followed_id=target.id).all()

    user_ids = {
        int(r.profile_followed_id) for r in following_rows if r.profile_followed_id and int(r.profile_followed_id) != int(target.id)
    } | {
        int(r.profile_follower_id) for r in follower_rows if r.profile_follower_id and int(r.profile_follower_id) != int(target.id)
    }
    users_by_id = {
        int(u.id): u
        for u in (User.query.filter(User.id.in_(list(user_ids))).all() if user_ids else [])
        if not getattr(u, 'is_deleted', False)
    }

    def _serialize_user(u):
        return {
            'id': int(u.id),
            'username': u.username,
            'badge': getattr(u, 'badge', 'Iron') or 'Iron',
            'avatar_url': getattr(u, 'profile_picture', None) or getattr(u, 'avatar', None),
        }

    following = [
        _serialize_user(users_by_id[int(r.profile_followed_id)])
        for r in following_rows
        if r.profile_followed_id and int(r.profile_followed_id) in users_by_id
    ]
    followers = [
        _serialize_user(users_by_id[int(r.profile_follower_id)])
        for r in follower_rows
        if r.profile_follower_id and int(r.profile_follower_id) in users_by_id
    ]
    return jsonify({
        'ok': True,
        'user': {'id': int(target.id), 'username': target.username},
        'following': following,
        'followers': followers,
    }), 200


@api_bp.route('/user/<int:user_id>/pinteractions', methods=['GET'])
@login_required
def api_user_pinteractions(user_id):
    """Return native JSON list of profile interactions (PIA) for mobile."""
    from blockchain_models import PInteraction, User

    target = db.session.get(User, user_id)
    if not target or getattr(target, 'is_deleted', False):
        return jsonify({'ok': False, 'error': 'User not found'}), 404

    pias = (
        db.session.query(PInteraction)
        .filter((PInteraction.user_id == target.id) | (PInteraction.target_user_id == target.id))
        .order_by(PInteraction.timestamp.desc())
        .limit(100)
        .all()
    )
    uid_set = {
        int(uid)
        for p in pias
        for uid in (p.user_id, p.target_user_id)
        if uid is not None
    }
    users_by_id = {
        int(u.id): u.username
        for u in (User.query.filter(User.id.in_(list(uid_set))).all() if uid_set else [])
    }

    items = []
    for p in pias:
        sender_id = int(p.user_id) if p.user_id is not None else 0
        receiver_id = int(p.target_user_id) if p.target_user_id is not None else 0
        direction = 'sent' if sender_id == int(target.id) else 'received'
        items.append({
            'id': int(p.id),
            'interaction_type': p.interaction_type,
            'direction': direction,
            'sender_id': sender_id,
            'sender_username': users_by_id.get(sender_id, f'user_{sender_id}'),
            'receiver_id': receiver_id,
            'receiver_username': users_by_id.get(receiver_id, f'user_{receiver_id}'),
            'timestamp': p.timestamp.isoformat() if p.timestamp else None,
        })

    return jsonify({
        'ok': True,
        'user': {'id': int(target.id), 'username': target.username},
        'items': items,
    }), 200


@api_bp.errorhandler(404)
def api_not_found(error):
    """Handle 404 errors for API"""
    return jsonify({'error': 'API endpoint not found'}), 404

@api_bp.errorhandler(500)
def api_internal_error(error):
    """Handle 500 errors for API"""
    return jsonify({'error': 'Internal server error'}), 500
