#!/usr/bin/env python3
"""
Modified upload_track route with comprehensive debugging
Replace the existing upload_track function with this debug version
"""
import os
import json
import logging
import time
from datetime import datetime
from flask import request, session, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import uuid

# Setup debug logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload_track_debug.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def upload_track_debug(username, db, app, Track, Artist, User, get_remaining_uploads, 
                   TIER_UPLOAD_RULES, compute_track_length, notify_creator_watchers, 
                   ensure_user_status, cleanup_temp_files, normalize_audio, 
                   generate_waveform_image, extract_audio_from_video, MutagenFile):
    """
    Debug version of upload_track route with comprehensive logging
    """
    debug_start = time.time()
    logger.info("🚀 === STARTING UPLOAD_TRACK DEBUG ===")
    
    user = current_user
    user_status = session.get('user_status', {})
    save_dir = app.config['UPLOAD_FOLDER']
    
    logger.info(f"👤 User: {user.username} (ID: {user.id})")
    logger.info(f"📁 Upload Directory: {save_dir}")
    
    if request.method == 'GET':
        logger.info("📄 GET request - rendering upload form")
        return render_template('upload_track.html', user=user, username=username, user_status=user_status)
    
    # ---- common helpers ----
    def respond_error(message, status=400):
        logger.error(f"❌ ERROR RESPONSE: {message} (Status: {status})")
        is_xhr = request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        if is_xhr:
            return jsonify({"error": message}), status
        flash(message, "error")
        return redirect(url_for('upload_track', username=username))
    
    def save_image_if_ok(fileobj):
        logger.debug(f"🖼️ Processing image file: {getattr(fileobj, 'filename', 'None')}")
        if not fileobj or not fileobj.filename:
            logger.debug("🖼️ No image file provided")
            return None
        fname = secure_filename(fileobj.filename.strip())
        _, ext = os.path.splitext(fname)
        ext = ext.lower().lstrip('.')
        if ext not in {'jpg', 'jpeg', 'png', 'webp'}:
            logger.warning(f"🖼️ Invalid image extension: {ext}")
            return None
        unique = f"{uuid.uuid4().hex}.{ext}"
        file_path = os.path.join(save_dir, unique)
        fileobj.save(file_path)
        logger.info(f"🖼️ Image saved: {unique}")
        return unique
    
    # ---- membership quota ----
    quota_start = time.time()
    remaining_uploads = get_remaining_uploads(user)
    quota_time = time.time() - quota_start
    logger.info(f"📊 Upload quota check took {quota_time:.3f}s")
    logger.info(f"📊 Remaining uploads: {remaining_uploads}")
    
    if not remaining_uploads:
        logger.warning("⚠️ Upload limit reached")
        return respond_error("⚠️ Upload limit reached for your Membership.", 403)
    
    is_xhr = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    files = request.files if request.files else {}
    
    logger.info(f"📋 Request type: {'JSON' if request.is_json else 'Form'}")
    logger.info(f"📋 XHR Request: {is_xhr}")
    logger.info(f"📋 Form data keys: {list(data.keys())}")
    logger.info(f"📋 Files keys: {list(files.keys())}")
    
    # Debug all form data
    for key, value in data.items():
        logger.debug(f"📋 Form[{key}]: {value}")
    
    audio = files.get('audio')
    video = files.get('video')
    media_url = (data.get('media_url') or '').strip()
    
    logger.info(f"🎵 Audio file: {getattr(audio, 'filename', 'None')}")
    logger.info(f"🎬 Video file: {getattr(video, 'filename', 'None')}")
    logger.info(f"🔗 Media URL: {media_url}")
    
    # meta fields
    artistname_field = (data.get('artistname') or '').strip()
    trackname = (data.get('trackname') or '').strip()
    title = (data.get('title') or '').strip()
    genre = (data.get('genre') or 'Unclassified').strip()
    description = (data.get('description') or '#iThreeMusicChain!').strip()
    
    logger.info(f"🎨 Artist Name: {artistname_field}")
    logger.info(f"🎵 Track Name: {trackname}")
    logger.info(f"📝 Title: {title}")
    logger.info(f"🎭 Genre: {genre}")
    logger.info(f"📄 Description: {description[:100]}...")
    
    # prevent "need file" conflict
    if not (audio or video or media_url):
        logger.error("❌ No media provided")
        return respond_error("⚠️ You must upload an audio/video file or provide a media URL.")
    
    if audio and video:
        logger.error("❌ Both audio and video provided")
        return respond_error("⚠️ You can only upload either an audio or a video file, not both.")
    
    # ---- duplicate artist/track guard (only if both present) ----
    if artistname_field and trackname:
        dup_start = time.time()
        artist_for_dup = Track.query.filter_by(artistname=artistname_field).first()
        if artist_for_dup:
            maybe_dup = Track.query.filter_by(artist_id=artist_for_dup.artist_id, trackname=trackname).first()
            if maybe_dup:
                dup_time = time.time() - dup_start
                logger.warning(f"⚠️ Duplicate track found in {dup_time:.3f}s")
                return respond_error("⚠️ This Track from this Artist is already uploaded.")
        dup_time = time.time() - dup_start
        logger.info(f"🔍 Duplicate check took {dup_time:.3f}s")
    
    try:
        # ensure artist row
        artist_start = time.time()
        logger.info(f"🎨 Looking up artist: {artistname_field}")
        artist_instance = Artist.query.filter_by(name=artistname_field).first()
        if not artist_instance:
            logger.info(f"🎨 Creating new artist: {artistname_field}")
            artist_instance = Artist(name=artistname_field)
            db.session.add(artist_instance)
            db.session.commit()
        artistname = artist_instance.name
        artist_time = time.time() - artist_start
        logger.info(f"🎨 Artist setup took {artist_time:.3f}s (ID: {artist_instance.id})")
        
        # =========================================================
        # A) EXTERNAL IMPORT (yt-dlp)
        # =========================================================    
        if media_url:
            logger.info(f"🌐 Processing external URL: {media_url}")
            try:
                import yt_dlp
            except ImportError:
                logger.error("❌ yt_dlp not available")
                return respond_error("⚠️ Missing dependency: install yt_dlp via 'pip install yt-dlp'.")

            ydl_opts = {
                "format": "bestaudio/best",
                "outtmpl": os.path.join(save_dir, "%(id)s.%(ext)s"),
                "noplaylist": True,
                "quiet": False,
                "no_warnings": True,
                "cookiefile": "/root/.config/yt-dlp/youtube-cookies.txt",
                "geo_bypass": True,
                "extract_flat": False,
                "postprocessors": [],
                "retries": 3,
                "socket_timeout": 20,
                "age_limit": None,
                "cachedir": False,
            }

            try:
                download_start = time.time()
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(media_url, download=True)
                download_time = time.time() - download_start
                logger.info(f"🌐 Download completed in {download_time:.3f}s")
            except Exception as e:
                if "Sign in to confirm" in str(e):
                    logger.warning("⚠️ YouTube download blocked — requires cookies.")
                    return respond_error("⚠️ YouTube download requires authentication. Please use SoundCloud or another source.")
                else:
                    logger.error(f"❌ yt_dlp failed: {e}")
                    raise

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(media_url, download=True)
                    file_path = ydl.prepare_filename(info)
            except Exception as e:
                logger.error(f"❌ yt_dlp extraction failed: {e}")
                return respond_error(f"⚠️ Could not download media: {e}")

            if not os.path.exists(file_path):
                logger.error(f"❌ Downloaded file not found: {file_path}")
                return respond_error("⚠️ Media file not downloaded properly.")

            # Metadata
            title = info.get("title") or title or "Untitled"
            artistname = info.get("uploader") or artistname or user.username
            duration = int(info.get("duration") or 0)
            provider = info.get("extractor") or "external"
            ext = os.path.splitext(file_path)[1].lower().lstrip('.')
            
            logger.info(f"📊 Extracted metadata:")
            logger.info(f"  • Title: {title}")
            logger.info(f"  • Artist: {artistname}")
            logger.info(f"  • Duration: {duration}s")
            logger.info(f"  • Provider: {provider}")
            logger.info(f"  • Extension: {ext}")

            normalized_audio = os.path.join(save_dir, f"{uuid.uuid4().hex}_normalized.wav")
            waveform_file = os.path.join(save_dir, f"{uuid.uuid4().hex}_waveform.png")

            try:
                process_start = time.time()
                if ext in ("mp3", "m4a", "wav", "flac", "ogg", "opus"):
                    logger.info("🔧 Normalizing audio file")
                    normalize_audio(file_path, normalized_audio)
                else:
                    logger.info("🔧 Extracting audio from video")
                    extract_audio_from_video(file_path, normalized_audio)
                
                logger.info("🔧 Generating waveform")
                generate_waveform_image(normalized_audio, waveform_file)
                process_time = time.time() - process_start
                logger.info(f"🔧 Audio processing took {process_time:.3f}s")
            except Exception as e:
                logger.error(f"❌ Processing failed: {e}")
                return respond_error(f"⚠️ Failed to process audio: {e}")

            track_type = "mix" if duration > 13 * 60 else "song"
            logger.info(f"🎵 Track type: {track_type}")

            # truncate filenames to safe lengths
            audio_filename = shorten_filename(os.path.basename(file_path))
            waveform_image_filename = shorten_filename(os.path.basename(waveform_file))

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=title,
                title=title,
                genre="Imported",
                description=f"Imported from {provider}",
                audio_filename=audio_filename,
                waveform_image_filename=waveform_image_filename,
                background_image_filename=None,
                video_filename=None,
                type=track_type,
            )

            db.session.add(new_track)
            db.session.commit()
            logger.info(f"💾 Track saved to database (ID: {new_track.id})")
            
            compute_track_length(new_track)
            notify_creator_watchers(user.id, new_track)
            cleanup_temp_files(save_dir)
            ensure_user_status(user, force=True)

            msg = f"✅ Imported {title} from {provider} successfully!"
            logger.info(f"✅ Import successful: {msg}")
            
            if request.is_json or is_xhr:
                return jsonify({"success": True, "message": msg}), 201
            flash(msg, "success")
            return redirect(url_for('library', user=user))
    
        # =========================================================
        # B) LOCAL AUDIO
        # =========================================================
        elif audio:
            logger.info("🎵 Processing local audio file")
            filename = secure_filename(audio.filename.strip())
            audio_exts = {'mp3', 'wav', 'flac', 'm4a', 'ogg', 'opus'}
            if not allowed_file(filename, audio_exts):
                logger.error(f"❌ Invalid audio format: {filename}")
                return respond_error("⚠️ Invalid audio file format")

            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            audio_path = os.path.join(save_dir, unique_filename)
            
            save_start = time.time()
            audio.save(audio_path)
            save_time = time.time() - save_start
            logger.info(f"💾 Audio file saved in {save_time:.3f}s: {unique_filename}")

            try:
                metadata_start = time.time()
                mutagen_audio = MutagenFile(audio_path)
                duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
                metadata_time = time.time() - metadata_start
                logger.info(f"📊 Metadata read in {metadata_time:.3f}s: {duration_seconds}s")
            except Exception as e:
                logger.error(f"❌ Failed to read audio metadata: {e}")
                return respond_error("⚠️ Failed to process audio file.")
            
            duration_minutes = (duration_seconds or 0) / 60
            track_type = "mix" if duration_minutes > 13 else "song"
            logger.info(f"🎵 Track type: {track_type} ({duration_minutes:.1f} minutes)")

            waveform_filename = f"{unique_filename}.png"
            waveform_path = os.path.join(save_dir, waveform_filename)
            
            waveform_start = time.time()
            generate_waveform_image(audio_path, waveform_path)
            waveform_time = time.time() - waveform_start
            logger.info(f"🌊 Waveform generated in {waveform_time:.3f}s")

            # optional images
            track_image_file = files.get('track_image')
            background_image_file = files.get('background_image')
            track_image_filename = save_image_if_ok(track_image_file)
            background_image_filename = save_image_if_ok(background_image_file)

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=trackname or title,
                title=title,
                audio_filename=unique_filename,
                track_image_filename=track_image_filename,
                waveform_image_filename=waveform_filename,
                background_image_filename=background_image_filename,
                video_filename=None,
                genre=genre,
                description=description,
                type=track_type,
            )

        # =========================================================
        # C) LOCAL VIDEO
        # =========================================================
        elif video:
            logger.info("🎬 Processing local video file")
            filename = secure_filename(video.filename.strip())
            video_exts = {'mp4', 'mov', 'avi', 'mkv', 'webm'}
            if not allowed_file(filename, video_exts):
                logger.error(f"❌ Invalid video format: {filename}")
                return respond_error("⚠️ Invalid video file format")

            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            video_path = os.path.join(save_dir, unique_filename)
            
            save_start = time.time()
            video.save(video_path)
            save_time = time.time() - save_start
            logger.info(f"💾 Video file saved in {save_time:.3f}s: {unique_filename}")

            # extract/normalize audio for waveform + duration
            extracted_audio_path = os.path.join(save_dir, f"{uuid.uuid4().hex}_extracted.wav")
            normalized_audio_path = os.path.join(save_dir, f"{uuid.uuid4().hex}_normalized.wav")
            
            try:
                extract_start = time.time()
                extract_audio_from_video(video_path, extracted_audio_path)
                normalize_audio(extracted_audio_path, normalized_audio_path)
                extract_time = time.time() - extract_start
                logger.info(f"🔧 Audio extraction/normalization in {extract_time:.3f}s")
            except Exception as e:
                logger.error(f"❌ Error extracting/normalizing audio: {e}")
                return respond_error("⚠️ Could not process video audio track.")

            waveform_filename = f"{uuid.uuid4().hex}_waveform.png"
            waveform_path = os.path.join(save_dir, waveform_filename)
            
            try:
                waveform_start = time.time()
                generate_waveform_image(normalized_audio_path, waveform_path)
                waveform_time = time.time() - waveform_start
                logger.info(f"🌊 Waveform generated in {waveform_time:.3f}s")
            except Exception as e:
                logger.error(f"❌ Waveform generation failed: {e}")

            # duration from normalized audio (if available)
            try:
                duration_start = time.time()
                mutagen_audio = MutagenFile(normalized_audio_path)
                duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
                duration_time = time.time() - duration_start
                logger.info(f"📊 Duration read in {duration_time:.3f}s: {duration_seconds}s")
            except Exception:
                duration_seconds = 0
            duration_minutes = (duration_seconds or 0) / 60
            track_type = "mix" if duration_minutes > 13 else "song"
            logger.info(f"🎵 Track type: {track_type} ({duration_minutes:.1f} minutes)")

            # optional images
            track_image_file = files.get('track_image')
            track_image_filename = save_image_if_ok(track_image_file)

            new_track = Track(
                user_id=user.id,
                artist_id=artist_instance.id,
                artistname=artistname,
                trackname=trackname or title,
                title=title,
                video_filename=unique_filename,
                track_image_filename=track_image_filename,
                background_image_filename=None,
                waveform_image_filename=waveform_filename,
                genre=genre,
                description=description,
                type=track_type,
                audio_filename=None
            )

        # ---- apply tier costs (for local uploads only) ----
        tier_start = time.time()
        user_tier = user.badge or "Iron"
        tier_rules = TIER_UPLOAD_RULES.get(user_tier, TIER_UPLOAD_RULES["Iron"])
        
        logger.info(f"🏆 Applying tier rules for {user_tier}:")
        logger.info(f"  • P-Interaction cost: {tier_rules['pinteraction_balance']}")
        logger.info(f"  • T-Interaction cost: {tier_rules['tinteraction_balance']}")
        logger.info(f"  • Fuel cost: {tier_rules['fuel_cost']}")
        logger.info(f"  • Gas gain: {tier_rules['gas_gain']}")
        
        user.pinteraction_balance -= tier_rules["pinteraction_balance"]
        user.tinteraction_balance -= tier_rules["tinteraction_balance"]
        user.fuel_balance -= tier_rules["fuel_cost"]
        user.gas_balance += tier_rules["gas_gain"]
        
        tier_time = time.time() - tier_start
        logger.info(f"🏆 Tier rules applied in {tier_time:.3f}s")

        # ---- save track ----
        save_start = time.time()
        db.session.add(new_track)
        db.session.commit()
        save_time = time.time() - save_start
        logger.info(f"💾 Track saved to database in {save_time:.3f}s (ID: {new_track.id})")
        
        # ---- post-processing ----
        post_start = time.time()
        compute_track_length(new_track)
        notify_creator_watchers(user.id, new_track)
        ensure_user_status(user, force=True)
        post_time = time.time() - post_start
        logger.info(f"⚙️ Post-processing completed in {post_time:.3f}s")

        msg = (f'🚀 Track uploaded successfully. Tier: {user_tier} | '
               f'Fuel cost: {tier_rules["fuel_cost"]}⛽ | Gas gain: {tier_rules["gas_gain"]}💨')
        
        total_time = time.time() - debug_start
        logger.info(f"🎉 Upload completed successfully in {total_time:.3f}s")
        logger.info(f"🎉 Success message: {msg}")
        
        if request.is_json or is_xhr:
            return jsonify({"success": True, "message": msg, "track": serialize_track(new_track)}), 201
        flash(msg, 'success')
        return redirect(url_for('library', user=user, user_status=user_status))

    except Exception as e:
        logger.error(f"❌ Upload error: {e}")
        logger.error(f"❌ Error type: {type(e).__name__}")
        import traceback
        logger.error(f"❌ Traceback: {traceback.format_exc()}")
        db.session.rollback()
        return respond_error(f"⚠️ Unexpected error: {e}")

def allowed_file(filename, allowed_extensions):
    """Check if file has allowed extension"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def shorten_filename(filename, max_len=120):
    """Prevent DB overflow by truncating filenames."""
    name, ext = os.path.splitext(filename)
    if len(filename) > max_len:
        filename = f"{name[:max_len - len(ext) - 1]}{ext}"
    return filename

def serialize_track(track):
    """Serialize track object for JSON response"""
    return {
        'id': track.id,
        'title': track.title,
        'artistname': track.artistname,
        'genre': track.genre,
        'type': track.type,
        'created_at': track.created_at.isoformat() if track.created_at else None
    }

if __name__ == "__main__":
    print("🔍 Upload Track Debug Function")
    print("This is a debug version of the upload_track route")
    print("Replace the existing upload_track function with this debug version")
    print("Check 'upload_track_debug.log' for detailed debugging information")
