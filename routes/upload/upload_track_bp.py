"""
Upload Track Blueprint
Comprehensive track upload with waveform processing, metadata, and validation
"""

import os
import sys
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import uuid
import wave
import struct
import numpy as np
from werkzeug.utils import secure_filename

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from flask import Blueprint, request, jsonify, send_file, abort, render_template, session, redirect, url_for, flash
from flask_login import current_user
from flask_login import login_required
from sqlalchemy import desc, asc
from werkzeug.datastructures import FileStorage

# Import models and helpers
from extensions import db
from blockchain_models import User, Track, TInteraction, UserListening
from helpers_complete import *

logger = logging.getLogger(__name__)

# Create blueprint
upload_track_bp = Blueprint('upload_track', __name__)

# Configuration
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(_ROOT, "static", "uploads"))
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_AUDIO_EXTENSIONS = {'mp3', 'wav', 'flac', 'ogg', 'm4a', 'aac', 'webm'}
ALLOWED_IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
MAX_AUDIO_SIZE = 100 * 1024 * 1024  # 100MB
MAX_IMAGE_SIZE = 10 * 1024 * 1024   # 10MB

# =============================================================================
# WAVEFORM PROCESSING
# =============================================================================

def process_waveform(audio_file_path: str, sample_count: int = 1000) -> List[float]:
    """Process audio file and extract waveform data."""
    try:
        import librosa
        
        # Load audio file
        y, sr = librosa.load(audio_file_path, sr=None)
        
        # Calculate duration
        duration = librosa.get_duration(y=y, sr=sr)
        
        # Downsample for visualization
        if len(y) > sample_count:
            step = len(y) // sample_count
            y = y[::step]
        
        # Calculate RMS energy for waveform
        hop_length = 512
        frame_length = 2048
        rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)
        
        # Normalize to 0-1 range
        if rms.max() > 0:
            normalized_rms = rms / rms.max()
        else:
            normalized_rms = rms
        
        # Convert to list of floats
        waveform = normalized_rms.tolist()
        
        return {
            'waveform': waveform,
            'duration': duration,
            'sample_rate': sr,
            'frames': len(waveform),
            'peak_amplitude': float(np.max(np.abs(y))),
            'average_amplitude': float(np.mean(np.abs(y))),
            'zero_crossings': int(np.sum(np.diff(np.sign(y)) != 0)),
            'spectral_centroid': float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
        }
        
    except Exception as e:
        logger.error(f"Error processing waveform: {e}")
        return {
            'waveform': [],
            'duration': 0,
            'sample_rate': 44100,
            'frames': 0,
            'peak_amplitude': 0.0,
            'average_amplitude': 0.0,
            'zero_crossings': 0,
            'spectral_centroid': 0.0
        }

def analyze_audio_features(audio_file_path: str) -> Dict[str, Any]:
    """Analyze audio file for technical features."""
    try:
        import librosa
        
        # Load audio
        y, sr = librosa.load(audio_file_path, sr=None)
        
        # Basic features
        duration = librosa.get_duration(y=y, sr=sr)
        
        # Tempo and beat tracking
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        
        # Spectral features
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)
        spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)
        spectral_bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr)
        
        # Zero crossing rate
        zcr = librosa.feature.zero_crossing_rate(y)
        
        # RMS energy
        rms = librosa.feature.rms(y=y)
        
        # MFCC features
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        
        return {
            'duration': duration,
            'tempo': float(tempo),
            'beat_frames': len(beats),
            'spectral_centroid': float(np.mean(spectral_centroids)),
            'spectral_rolloff': float(np.mean(spectral_rolloff)),
            'spectral_bandwidth': float(np.mean(spectral_bandwidth)),
            'zero_crossing_rate': float(np.mean(zcr)),
            'rms_energy': float(np.mean(rms)),
            'mfccs': {
                'mean': [float(np.mean(mfcc)) for mfcc in mfccs.T],
                'std': [float(np.std(mfcc)) for mfcc in mfccs.T]
            }
        }
        
    except Exception as e:
        logger.error(f"Error analyzing audio features: {e}")
        return {}

def generate_spectrogram(audio_file_path: str, output_path: str) -> bool:
    """Generate spectrogram image from audio file."""
    try:
        import librosa
        import matplotlib.pyplot as plt
        
        # Load audio
        y, sr = librosa.load(audio_file_path, sr=None)
        
        # Create spectrogram
        D = librosa.stft(y, n_fft=2048, hop_length=512)
        S_db = librosa.amplitude_to_db(np.abs(D), ref=np.max)
        
        # Create plot
        plt.figure(figsize=(12, 8))
        librosa.display.specshow(S_db, sr=sr, hop_length=512, x_axis='time', y_axis='log')
        plt.colorbar(format='%+2.0f dB')
        plt.title('Spectrogram')
        plt.tight_layout()
        
        # Save spectrogram
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        return True
        
    except Exception as e:
        logger.error(f"Error generating spectrogram: {e}")
        return False

# =============================================================================
# UPLOAD ENDPOINTS
# =============================================================================

@upload_track_bp.route('/upload', methods=['GET'])
@login_required
def upload_page():
    """Redirect legacy /upload/upload to the styled user upload page."""
    return redirect(url_for('upload_track', username=current_user.username))


def register_upload_track_user_routes(app):
    """Register app-level /user/<username>/upload_track with endpoint 'upload_track'."""
    if 'upload_track' in app.view_functions:
        return

    from routes.upload.upload_track_handler import handle_upload_track

    @login_required
    def upload_track_user(username):
        return handle_upload_track(username)

    app.add_url_rule(
        '/user/<username>/upload_track',
        endpoint='upload_track',
        view_func=upload_track_user,
        methods=['GET', 'POST'],
    )

@upload_track_bp.route('/upload/process', methods=['POST'])
@login_required
def process_upload():
    """Process track upload with waveform generation."""
    try:
        # Validate user
        if not current_user.is_authenticated:
            return jsonify(create_error_response("Authentication required")), 401

        from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed
        guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(current_user.id), scope="upload")
        if not guardian_dec.allowed:
            return jsonify(create_error_response(f"Upload restricted by I3 Guardian: {guardian_dec.reason}")), 403
        
        # Get form data
        title = sanitize_string(request.form.get('title', ''))
        artist = sanitize_string(request.form.get('artist', ''))
        from musicchain.security.upload_ownership_guard import (
            record_ownership_waf_event,
            verify_artistname_matches_user,
        )

        artist_verdict = verify_artistname_matches_user(artist, current_user)
        if not artist_verdict.allowed:
            record_ownership_waf_event(artist_verdict)
            return jsonify(create_error_response(artist_verdict.message)), artist_verdict.status_code
        artist = current_user.username
        genre = sanitize_string(request.form.get('genre', ''))
        description = sanitize_string(request.form.get('description', ''), max_length=1000)
        tags = sanitize_string(request.form.get('tags', ''), max_length=500)

        from musicchain.security.content_moderation import validate_upload_policy

        policy_ok, policy_err = validate_upload_policy(
            title=title,
            description=description,
            tags=tags,
            filename=(
                (request.files.get('audio_file').filename if request.files.get('audio_file') else '')
                + ' '
                + (request.files.get('cover_image').filename if request.files.get('cover_image') else '')
            ),
        )
        if not policy_ok:
            from musicchain.security.security_engine_bridge import record_automated_content_block

            record_automated_content_block(
                db.session,
                user_id=int(current_user.id),
                context="upload",
                categories=["upload_policy"],
                source_path=request.path,
            )
            safe_commit(db.session)
            return jsonify(create_error_response(policy_err)), 400
        make_private = request.form.get('make_private') == 'on'
        enable_waveform = request.form.get('enable_waveform') == 'on'

        from musicchain.growth.eligibility_v12 import decision_error_payload, enforce_upload_publish_gate
        from musicchain.growth.service import set_track_visibility

        v12_allowed, save_as_draft, v12_status, v12_decision = enforce_upload_publish_gate(
            db.session,
            current_user,
            want_draft=bool(make_private),
            endpoint="upload_track_bp:process",
        )
        if not v12_allowed:
            return jsonify(decision_error_payload(v12_decision)), v12_status
        make_private = bool(make_private or save_as_draft)
        
        # Validate required fields
        is_valid, error_msg = validate_json_data({
            'title': title,
            'artist': artist
        }, ['title', 'artist'])
        
        if not is_valid:
            return jsonify(create_error_response(error_msg)), 400
        
        # Get files
        audio_file = request.files.get('audio_file')
        cover_image = request.files.get('cover_image')
        
        # Validate audio file
        if not audio_file or audio_file.filename == '':
            return jsonify(create_error_response("Audio file is required")), 400
        
        if not allowed_file(audio_file.filename, ALLOWED_AUDIO_EXTENSIONS):
            return jsonify(create_error_response("Invalid audio file format")), 400
        
        if audio_file.content_length > MAX_AUDIO_SIZE:
            return jsonify(create_error_response("Audio file too large (max 100MB)")), 400
        
        # Validate cover image
        if cover_image and cover_image.filename != '':
            if not allowed_file(cover_image.filename, ALLOWED_IMAGE_EXTENSIONS):
                return jsonify(create_error_response("Invalid image format")), 400
            
            if cover_image.content_length > MAX_IMAGE_SIZE:
                return jsonify(create_error_response("Image too large (max 10MB)")), 400
        
        # Generate unique upload ID
        upload_id = str(uuid.uuid4())
        
        # Create upload directory
        upload_dir = os.path.join(UPLOAD_FOLDER, 'tracks', upload_id)
        os.makedirs(upload_dir, exist_ok=True)
        
        # Save files
        audio_filename = secure_filename_custom(audio_file.filename)
        audio_path = os.path.join(upload_dir, audio_filename)
        audio_file.save(audio_path)
        
        cover_filename = None
        cover_path = None
        if cover_image and cover_image.filename != '':
            cover_filename = secure_filename_custom(cover_image.filename)
            cover_path = os.path.join(upload_dir, cover_filename)
            cover_image.save(cover_path)
        
        # Create track record
        track = Track(
            user_id=current_user.id,
            title=title,
            artist=artist,
            genre=genre,
            description=description,
            tags=tags,
            audio_filename=audio_filename,
            audio_path=audio_path,
            cover_filename=cover_filename,
            cover_path=cover_path,
            is_private=make_private,
            upload_id=upload_id,
            upload_status='processing',
            uploaded_at=datetime.utcnow()
        )
        
        db.session.add(track)
        set_track_visibility(track, is_published=not make_private, is_private=make_private)
        db.session.commit()
        
        # Log upload
        log_user_action(current_user.id, 'track_upload', {
            'upload_id': upload_id,
            'title': title,
            'file_size': audio_file.content_length
        })
        
        # Start background processing if waveform generation enabled
        if enable_waveform:
            from tasks import process_track_waveform_task
            process_track_waveform_task.delay(track.id, upload_id)
        
        return jsonify(create_success_response({
            'upload_id': upload_id,
            'status': 'processing',
            'message': 'Upload started, processing...',
            'title': title,
            'artist': artist
        }))
        
    except Exception as e:
        logger.error(f"Error processing upload: {e}")
        db.session.rollback()
        return jsonify(create_error_response("Upload processing failed")), 500

@upload_track_bp.route('/upload/status/<upload_id>', methods=['GET'])
@login_required
def get_upload_status(upload_id: str):
    """Get upload processing status."""
    try:
        track = Track.query.filter_by(upload_id=upload_id).first()
        
        if not track:
            return jsonify(create_error_response("Upload not found")), 404
        
        return jsonify(create_success_response({
            'upload_id': upload_id,
            'status': track.upload_status,
            'progress': track.processing_progress or 0,
            'title': track.title,
            'artist': track.artist,
            'duration': track.duration,
            'tempo': track.tempo,
            'spectrogram_url': track.spectrogram_url,
            'waveform_data': track.waveform_data,
            'message': f"Processing {track.processing_progress or 0}% complete"
        }))
        
    except Exception as e:
        logger.error(f"Error getting upload status: {e}")
        return jsonify(create_error_response("Failed to get status")), 500

@upload_track_bp.route('/upload/complete/<upload_id>', methods=['POST'])
@login_required
def complete_upload(upload_id: str):
    """Complete upload processing."""
    try:
        track = Track.query.filter_by(upload_id=upload_id).first()
        
        if not track:
            return jsonify(create_error_response("Upload not found")), 404
        
        if track.upload_status != 'processing':
            return jsonify(create_error_response("Upload already completed")), 400
        
        # Get processing results
        audio_path = track.audio_path
        
        # Process audio if not already done
        if not track.duration or not track.waveform_data:
            waveform_data = process_waveform(audio_path)
            audio_features = analyze_audio_features(audio_path)
            
            # Update track with processing results
            track.duration = waveform_data.get('duration', 0)
            track.tempo = audio_features.get('tempo', 0)
            track.spectral_centroid = audio_features.get('spectral_centroid', 0)
            track.zero_crossing_rate = audio_features.get('zero_crossing_rate', 0)
            track.rms_energy = audio_features.get('rms_energy', 0)
            track.mfcc_features = json.dumps(audio_features.get('mfccs', {}))
            track.waveform_data = json.dumps(waveform_data)
            
            # Generate spectrogram
            spectrogram_path = os.path.join(os.path.dirname(audio_path), 'spectrogram.png')
            if generate_spectrogram(audio_path, spectrogram_path):
                track.spectrogram_url = f"/uploads/tracks/{upload_id}/spectrogram.png"
        
        # Mark as completed
        track.upload_status = 'completed'
        track.processing_progress = 100
        track.completed_at = datetime.utcnow()
        # TrustBlock + V1.2 transactional check before releasing publicly
        from musicchain.growth.eligibility_v12 import decision_error_payload, enforce_upload_publish_gate
        from musicchain.growth.service import set_track_visibility

        was_private = bool(getattr(track, 'is_private', False))
        v12_allowed, save_as_draft, v12_status, v12_decision = enforce_upload_publish_gate(
            db.session,
            current_user,
            want_draft=was_private,
            endpoint="upload_track_bp:complete",
        )
        if not v12_allowed:
            db.session.rollback()
            return jsonify(decision_error_payload(v12_decision)), v12_status
        is_priv = bool(was_private or save_as_draft)
        set_track_visibility(track, is_published=not is_priv, is_private=is_priv)
        db.session.commit()
        
        try:
            from blockchain_models import notify_creator_watchers

            notify_creator_watchers(track.user_id, track)
        except Exception as exc:
            logger.warning("Creator upload alerts skipped: %s", exc)

        # Log completion
        log_user_action(current_user.id, 'track_upload_complete', {
            'upload_id': upload_id,
            'title': track.title,
            'duration': track.duration
        })
        
        return jsonify(create_success_response({
            'upload_id': upload_id,
            'status': 'completed',
            'title': track.title,
            'artist': track.artist,
            'duration': track.duration,
            'tempo': track.tempo,
            'spectrogram_url': track.spectrogram_url,
            'waveform_data': json.loads(track.waveform_data) if track.waveform_data else [],
            'track_id': track.id,
            'message': 'Upload completed successfully!'
        }))
        
    except Exception as e:
        logger.error(f"Error completing upload: {e}")
        db.session.rollback()
        return jsonify(create_error_response("Failed to complete upload")), 500

@upload_track_bp.route('/upload/list', methods=['GET'])
@login_required
def list_uploads():
    """List user's uploaded tracks."""
    try:
        page, per_page = get_pagination_params()
        sort_field, sort_order = get_sort_params('uploaded_at', 'desc')
        
        # Query tracks
        query = Track.query.filter_by(user_id=current_user.id)
        
        # Apply sorting
        if sort_order == 'desc':
            query = query.order_by(desc(getattr(Track, sort_field)))
        else:
            query = query.order_by(asc(getattr(Track, sort_field)))
        
        # Paginate
        tracks = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        # Format response
        track_list = []
        for track in tracks.items:
            track_data = {
                'id': track.id,
                'title': track.title,
                'artist': track.artist,
                'genre': track.genre,
                'duration': track.duration,
                'upload_status': track.upload_status,
                'is_private': track.is_private,
                'is_published': track.is_published,
                'uploaded_at': track.uploaded_at.isoformat() if track.uploaded_at else None,
                'completed_at': track.completed_at.isoformat() if track.completed_at else None,
                'play_count': track.play_count or 0,
                'like_count': track.like_count or 0,
                'download_count': track.download_count or 0,
                'cover_url': f"/uploads/tracks/{track.upload_id}/{track.cover_filename}" if track.cover_filename else None,
                'spectrogram_url': track.spectrogram_url,
                'waveform_available': bool(track.waveform_data)
            }
            track_list.append(track_data)
        
        return jsonify(create_paginated_response(
            items=track_list,
            page=page,
            per_page=per_page,
            total=tracks.total
        ))
        
    except Exception as e:
        logger.error(f"Error listing uploads: {e}")
        return jsonify(create_error_response("Failed to list uploads")), 500

@upload_track_bp.route('/upload/<int:track_id>', methods=['GET'])
@login_required
def get_track_details(track_id: int):
    """Get detailed track information."""
    try:
        track = Track.query.filter_by(id=track_id, user_id=current_user.id).first()
        
        if not track:
            return jsonify(create_error_response("Track not found")), 404
        
        # Get additional stats
        listenings = UserListening.query.filter_by(track_id=track_id).count()
        likes = TInteraction.query.filter_by(
            track_id=track_id,
            interaction_type='like'
        ).count()
        
        downloads = TInteraction.query.filter_by(
            track_id=track_id,
            interaction_type='download'
        ).count()
        
        track_data = {
            'id': track.id,
            'title': track.title,
            'artist': track.artist,
            'genre': track.genre,
            'description': track.description,
            'tags': track.tags,
            'duration': track.duration,
            'tempo': track.tempo,
            'spectral_centroid': track.spectral_centroid,
            'zero_crossing_rate': track.zero_crossing_rate,
            'rms_energy': track.rms_energy,
            'mfcc_features': json.loads(track.mfcc_features) if track.mfcc_features else {},
            'waveform_data': json.loads(track.waveform_data) if track.waveform_data else [],
            'upload_status': track.upload_status,
            'is_private': track.is_private,
            'is_published': track.is_published,
            'uploaded_at': track.uploaded_at.isoformat() if track.uploaded_at else None,
            'completed_at': track.completed_at.isoformat() if track.completed_at else None,
            'play_count': listenings,
            'like_count': likes,
            'download_count': downloads,
            'cover_url': f"/uploads/tracks/{track.upload_id}/{track.cover_filename}" if track.cover_filename else None,
            'spectrogram_url': track.spectrogram_url,
            'audio_url': f"/uploads/tracks/{track.upload_id}/{track.audio_filename}",
            'waveform_available': bool(track.waveform_data)
        }
        
        return jsonify(create_success_response(track_data))
        
    except Exception as e:
        logger.error(f"Error getting track details: {e}")
        return jsonify(create_error_response("Failed to get track details")), 500

@upload_track_bp.route('/upload/<int:track_id>/edit', methods=['POST'])
@login_required
def edit_track(track_id: int):
    """Edit track metadata."""
    try:
        track = Track.query.filter_by(id=track_id, user_id=current_user.id).first()
        
        if not track:
            return jsonify(create_error_response("Track not found")), 404
        
        # Get editable fields
        title = sanitize_string(request.form.get('title', ''))
        artist = sanitize_string(request.form.get('artist', ''))
        from musicchain.security.upload_ownership_guard import (
            record_ownership_waf_event,
            verify_artistname_matches_user,
        )

        artist_verdict = verify_artistname_matches_user(artist, current_user)
        if not artist_verdict.allowed:
            record_ownership_waf_event(artist_verdict)
            return jsonify(create_error_response(artist_verdict.message)), artist_verdict.status_code
        genre = sanitize_string(request.form.get('genre', ''))
        description = sanitize_string(request.form.get('description', ''), max_length=1000)
        tags = sanitize_string(request.form.get('tags', ''), max_length=500)

        from musicchain.security.content_moderation import validate_upload_policy

        policy_ok, policy_err = validate_upload_policy(
            title=title,
            description=description,
            tags=tags,
            filename=(
                (request.files.get('audio_file').filename if request.files.get('audio_file') else '')
                + ' '
                + (request.files.get('cover_image').filename if request.files.get('cover_image') else '')
            ),
        )
        if not policy_ok:
            from musicchain.security.security_engine_bridge import record_automated_content_block

            record_automated_content_block(
                db.session,
                user_id=int(current_user.id),
                context="upload",
                categories=["upload_policy"],
                source_path=request.path,
            )
            safe_commit(db.session)
            return jsonify(create_error_response(policy_err)), 400
        make_private = request.form.get('make_private') == 'on'
        
        # Update track
        if title:
            track.title = title
        if artist:
            track.artist = artist
        if genre:
            track.genre = genre
        if description is not None:
            track.description = description
        if tags is not None:
            track.tags = tags
        if make_private is not None:
            from musicchain.growth.eligibility_v12 import decision_error_payload, enforce_upload_publish_gate
            from musicchain.growth.service import set_track_visibility, track_is_publicly_discoverable

            currently_public = track_is_publicly_discoverable(track)
            requesting_public = not bool(make_private)
            if requesting_public and not currently_public:
                v12_allowed, save_as_draft, v12_status, v12_decision = enforce_upload_publish_gate(
                    db.session,
                    current_user,
                    want_draft=False,
                    endpoint="upload_track_bp:draft_to_public",
                )
                if not v12_allowed:
                    db.session.rollback()
                    return jsonify(decision_error_payload(v12_decision)), v12_status
                is_priv = bool(save_as_draft)
            else:
                is_priv = bool(make_private)
            set_track_visibility(track, is_published=not is_priv, is_private=is_priv)
        
        track.updated_at = datetime.utcnow()
        db.session.commit()

        try:
            from routes.helpers.creator_alerts import notify_track_followers_updated

            notify_track_followers_updated(track, editor_user_id=current_user.id)
        except Exception as exc:
            logger.warning("Track-follower update alerts skipped: %s", exc)

        # Log edit
        log_user_action(current_user.id, 'track_edit', {
            'track_id': track_id,
            'title': track.title
        })
        
        is_pub = track_is_publicly_discoverable(track)
        return jsonify(create_success_response({
            'id': track.id,
            'title': track.title,
            'artist': getattr(track, 'artist', None) or getattr(track, 'artistname', ''),
            'genre': track.genre,
            'description': track.description,
            'tags': getattr(track, 'tags', ''),
            'is_private': not is_pub,
            'is_published': is_pub,
            'updated_at': track.updated_at.isoformat() if getattr(track, 'updated_at', None) else None,
        }))
        
    except Exception as e:
        logger.error(f"Error editing track: {e}")
        db.session.rollback()
        return jsonify(create_error_response("Failed to edit track")), 500

@upload_track_bp.route('/upload/<int:track_id>/delete', methods=['POST'])
@login_required
def delete_track(track_id: int):
    """Tombstone track (soft-delete) — preserve history; do not hard-delete rows."""
    try:
        track = Track.query.filter_by(id=track_id, user_id=current_user.id).first()
        
        if not track:
            return jsonify(create_error_response("Track not found")), 404

        if getattr(track, "is_deleted", False):
            return jsonify(create_success_response({"message": "Track already archived"}))

        track.is_deleted = True
        track.deleted_at = datetime.utcnow()
        track.deleted_by_user_id = current_user.id
        if hasattr(track, "is_published"):
            track.is_published = False
        if hasattr(track, "is_private"):
            track.is_private = True
        original_artist = getattr(track, "artistname", None) or "Unknown"
        if hasattr(track, "original_artist") and not track.original_artist:
            track.original_artist = original_artist
        if original_artist and not str(original_artist).startswith("[DELETED]"):
            track.artistname = f"[DELETED] {original_artist}"

        db.session.commit()
        
        # Log deletion
        log_user_action(current_user.id, 'track_delete', {
            'track_id': track_id,
            'title': getattr(track, "title", None),
            'tombstone': True,
        })
        
        return jsonify(create_success_response({
            'message': 'Track archived (tombstoned) successfully'
        }))
        
    except Exception as e:
        logger.error(f"Error deleting track: {e}")
        db.session.rollback()
        return jsonify(create_error_response("Failed to delete track")), 500

@upload_track_bp.route('/upload/<int:track_id>/download', methods=['GET'])
@login_required
def download_track(track_id: int):
    """Download track file."""
    try:
        track = Track.query.filter_by(id=track_id).first()
        
        if not track:
            return jsonify(create_error_response("Track not found")), 404
        
        if track.is_private and track.user_id != current_user.id:
            return jsonify(create_error_response("Access denied")), 403
        
        # Log download
        log_user_action(current_user.id, 'track_download', {
            'track_id': track_id,
            'title': track.title
        })
        
        # Update download count
        if track.download_count is None:
            track.download_count = 0
        track.download_count += 1
        
        # Create interaction record
        interaction = TInteraction(
            user_id=current_user.id,
            track_id=track.id,
            interaction_type='download',
            timestamp=datetime.utcnow()
        )
        db.session.add(interaction)
        db.session.commit()
        
        return send_file(
            track.audio_path,
            as_attachment=True,
            download_name=f"{track.title} - {track.artist}.{track.audio_filename.split('.')[-1]}"
        )
        
    except Exception as e:
        logger.error(f"Error downloading track: {e}")
        return jsonify(create_error_response("Failed to download track")), 500


ALLOWED_AUDIO_EXTENSIONS_LEGACY = {'mp3', 'wav'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'mov', 'avi'}
ALLOWED_IMAGE_EXTENSIONS_LEGACY = {'jpg', 'jpeg'}

def generate_waveform_ffmpeg(input_file, output_image, width=1280, height=240):
    """
    Generates a waveform image from an input audio file using FFmpeg.
    """
    if not os.path.isfile(input_file):
        app.logger.error(f"The input file does not exist: {input_file}")
        return False

    command = [
        'ffmpeg',
        '-i', input_file,
        '-filter_complex', f'aformat=channel_layouts=stereo,showwavespic=s={width}x{height}',
        '-frames:v', '1',
        '-y', output_image
    ]

    app.logger.info("Running FFmpeg command: %s", " ".join(command))

    try:
        result = subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        app.logger.info("FFmpeg Output: %s", result.stdout)
        app.logger.error("FFmpeg Error Output: %s", result.stderr)

        # Check if the output file is not empty
        if not os.path.exists(output_image) or os.path.getsize(output_image) < 1000:  # Adjust size threshold if necessary
            app.logger.error(f"Output image is too small or does not exist: {os.path.getsize(output_image)} bytes")
            return False

        app.logger.info(f"Waveform image successfully generated at {output_image}")
        return True
    except subprocess.CalledProcessError as e:
        app.logger.error(f"Error generating waveform image: %s", e)
        app.logger.error("FFmpeg Error Output: %s", e.stderr)
        return False

def generate_and_save_waveform_image(audio_filename, save_dir):
    """
    Generate a waveform image from the audio file and save it.
    Returns the filename of the saved waveform image.
    """
    # Generate waveform image (implement the actual logic)
    waveform_image_filename = f"{os.path.splitext(audio_filename)[0]}_waveform.jpg"

    # Assuming you have a function to create and save the waveform image
    # create_waveform_image(audio_file_path, os.path.join(save_dir, waveform_image_filename))

    # Simulate saving the waveform image (for demonstration)
    with open(os.path.join(save_dir, waveform_image_filename), 'w') as f:
        f.write('Waveform image placeholder')  # Replace with actual image saving logic

    return waveform_image_filename

def save_waveform_image(file):
    """
    Save the waveform image file and return its filename.
    If no file is provided, return None.
    """
    if file:
        # Ensure the file has a valid extension
        if file and allowed_file(file.filename, {'png', 'jpg', 'jpeg'}):
            filename = secure_filename(file.filename)
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(file_path)
            return filename
    return None
