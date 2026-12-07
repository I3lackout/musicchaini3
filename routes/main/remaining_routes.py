"""
Remaining main routes module
Handles miscellaneous routes that don't fit into other categories
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app, abort, send_from_directory
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import base64
import io
import os
import requests
import json
import hashlib
import qrcode

from blockchain_models import db, User, Track, UserPurchase
from routes.user.account_deletion_service import perform_account_deletion
from routes.helpers.settings_page import get_user_settings_track, render_settings_page
from routes.constants.constants import CRYPTO_WALLET, wallet_for_coin
from forms import DeleteAccountForm

# Create blueprint
remaining_bp = Blueprint('remaining', __name__, url_prefix='')


@remaining_bp.route('/convert_video_to_mp3/<path:filename>')
@login_required
def convert_video_to_mp3(filename):
    """Serve converted MP3 when present; otherwise fall back to the source video."""
    upload_folder = current_app.config.get('UPLOAD_FOLDER') or os.path.join(
        current_app.root_path, 'static', 'uploads'
    )
    mp3_filename = os.path.splitext(os.path.basename(filename))[0] + '.mp3'
    mp3_path = os.path.join(upload_folder, mp3_filename)
    if os.path.isfile(mp3_path):
        return send_from_directory(upload_folder, mp3_filename)

    video_filename = os.path.basename(filename)
    video_path = os.path.join(upload_folder, video_filename)
    if os.path.isfile(video_path):
        return send_from_directory(upload_folder, video_filename)

    abort(404, description="Audio source not found")


def generate_qr_code(wallet: str, crypto_amount: float = None, coin: str = None) -> str:
    """Generate a base64 data-URI QR code for a wallet address (monolith parity)."""
    if coin and crypto_amount:
        coin_lower = coin.lower()
        if coin_lower == "ethereum":
            uri = f"ethereum:{wallet}?value={crypto_amount}"
        elif coin_lower == "bitcoin":
            uri = f"bitcoin:{wallet}?amount={crypto_amount}"
        elif coin_lower == "tether":
            uri = f"usdt:{wallet}?amount={crypto_amount}"
        else:
            uri = wallet
    else:
        uri = wallet

    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    img_bytes = buffer.getvalue()
    buffer.close()

    return f"data:image/png;base64,{base64.b64encode(img_bytes).decode()}"


@remaining_bp.route('/topup/crypto/verify', methods=['POST'])
@login_required
def verify_crypto_payment():
    """Verify crypto payment and update user balance (disabled)"""
    return jsonify({"success": False, "error": "Crypto top-up is disabled."}), 403


@remaining_bp.route('/topup/crypto', methods=['POST'])
@login_required
def topup_crypto():
    """Generate QR code for crypto top-up (disabled)"""
    return jsonify({"error": "Crypto top-up is disabled."}), 403


@remaining_bp.route('/wallet')
@login_required
def wallet():
    """User's crypto wallet overview (GET /wallet, legacy endpoint name: wallet)."""
    qr_code = generate_qr_code(CRYPTO_WALLET)
    return render_template(
        'wallet.html',
        title="Wallet",
        wallet=CRYPTO_WALLET,
        qr_code=qr_code,
    )


@remaining_bp.route('/disclaimer')
def disclaimer():
    """Legal disclaimer page"""
    return render_template('disclaimer.html', title="Disclaimer")


@remaining_bp.route('/purchases', endpoint='purchases')
@login_required
def purchases():
    """User shop top-up, economics orders and upload pass purchase history."""
    title = "MusicChain - Purchase-History"
    try:
        from economics.entitlements import (
            get_user_purchases,
            get_user_storage_purchases,
            get_user_upload_passes,
            vault_storage_snapshot,
        )
        all_purchases = get_user_purchases(current_user.id)
        upload_passes = get_user_upload_passes(current_user.id)
        storage_purchases = get_user_storage_purchases(current_user.id)
        vault_storage = vault_storage_snapshot(
            current_user.id, getattr(current_user, "badge", None)
        )
    except Exception:
        all_purchases = []
        upload_passes = []
        storage_purchases = []
        vault_storage = {"base_gb": 2, "purchased_gb": 0, "total_gb": 2}

    if not all_purchases:
        legacy = UserPurchase.query.filter_by(user_id=current_user.id).order_by(UserPurchase.created_at.desc()).all()
        for lp in legacy:
            all_purchases.append({
                "id": lp.id,
                "type": "legacy",
                "reference": f"TOPUP-{lp.id}",
                "product_name": lp.bundle_name or "Balance Top-up",
                "product_sku": "topup",
                "quantity": 1,
                "currency": "EUR",
                "amount_minor": int(float(lp.amount or 0) * 100),
                "price_display": f"€{float(lp.amount or 0):.2f}",
                "status": "COMPLETED",
                "is_paid": True,
                "created_at": lp.created_at,
                "created_at_fmt": lp.created_at.strftime("%Y-%m-%d %H:%M") if lp.created_at else "",
                "paid_at_fmt": lp.created_at.strftime("%Y-%m-%d %H:%M") if lp.created_at else "",
            })

    active_passes_count = sum(1 for p in upload_passes if p.get("is_active"))
    consumed_passes_count = sum(1 for p in upload_passes if p.get("is_consumed"))

    return render_template(
        'purchases.html',
        purchases=all_purchases,
        upload_passes=upload_passes,
        storage_purchases=storage_purchases,
        vault_storage=vault_storage,
        active_passes_count=active_passes_count,
        consumed_passes_count=consumed_passes_count,
        title=title,
    )


@remaining_bp.route('/settings', defaults={'track_id': None}, methods=['GET', 'POST'])
@login_required
def settings(track_id=None):
    """User settings page"""
    try:
        if request.method == 'POST':
            # Update user settings
            email = request.form.get('email', '').strip()
            bio = request.form.get('bio', '').strip()
            location = request.form.get('location', '').strip()
            website = request.form.get('website', '').strip()

            # Update user profile
            if email:
                current_user.email = email
            if bio:
                current_user.bio = bio
            if location:
                current_user.location = location
            if website:
                current_user.website = website

            current_user.updated_at = datetime.utcnow()
            db.session.commit()

            flash('Settings updated successfully!', 'success')
            return redirect(url_for('remaining.settings'))

        return render_settings_page(track_id)

    except Exception as e:
        return render_template('error.html', title="Error", error=str(e))


@remaining_bp.route('/settings/<int:track_id>', methods=['GET', 'POST'])
@login_required
def track_settings(track_id):
    """Track-specific settings"""
    try:
        track = Track.query.get_or_404(track_id)
        
        # Check if user owns this track
        if track.user_id != current_user.id:
            return render_template('403.html', title="Access Denied")

        if request.method == 'POST':
            # Update track settings
            title = request.form.get('title', '').strip()
            genre = request.form.get('genre', '').strip()
            description = request.form.get('description', '').strip()
            is_public = request.form.get('is_public') == 'on'

            # Update track
            if title:
                track.title = title
            if genre:
                track.genre = genre
            if description:
                track.description = description
            track.is_public = is_public
            track.updated_at = datetime.utcnow()
            db.session.commit()

            flash('Track settings updated successfully!', 'success')
            return redirect(url_for('remaining.track_settings', track_id=track_id))

        # Get current track settings
        track_settings_data = {
            'title': track.title,
            'genre': track.genre,
            'description': track.description or '',
            'is_public': track.is_public,
            'created_at': track.created_at,
            'updated_at': track.updated_at
        }

        return render_template('track_settings.html', title="Track Settings", track=track, track_settings=track_settings_data)

    except Exception as e:
        return render_template('error.html', title="Error", error=str(e))


@remaining_bp.route('/delete_account', methods=['GET'])
@login_required
def delete_account_page():
    """Delete account page"""
    form = DeleteAccountForm()
    return render_template('delete_account.html', title="Delete Account", form=form)


@remaining_bp.route('/delete_account', methods=['POST'])
@login_required
def delete_account():
    """Delete user account (ActionBlock + notifications + track tombstones)."""
    try:
        form = DeleteAccountForm()
        if not form.validate_on_submit():
            flash('Invalid form submission. Please try again.', 'error')
            return redirect(url_for('delete_account_page'))

        confirmation_text = (
            form.confirmation_text.data
            or request.form.get('confirmation_text', '').strip()
        )
        if confirmation_text != 'DELETE MY ACCOUNT':
            flash('Invalid confirmation text. Please type "DELETE MY ACCOUNT" exactly.', 'error')
            return redirect(url_for('delete_account_page'))

        user = current_user._get_current_object()
        result = perform_account_deletion(user, confirmation_text)

        from flask_login import logout_user
        logout_user()

        success_msg = 'Account deleted successfully.'
        if result.get('deleted_track_ids'):
            success_msg += f" {len(result['deleted_track_ids'])} tracks preserved in blockchain."
        if result.get('positive_balances'):
            success_msg += (
                f" Positive balances of {result.get('total_resources', 0):.2f} "
                "resources were recorded for MusicChain."
            )
        flash(success_msg, 'success')
        return redirect(url_for('main.index'))

    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Account deletion failed: %s", exc)
        flash('An error occurred while deleting your account. Please try again.', 'error')
        return redirect(url_for('delete_account_page'))


@remaining_bp.route('/edit_track', defaults={'track_id': None}, methods=['GET', 'POST'], strict_slashes=False)
@remaining_bp.route('/edit_track/<int:track_id>', methods=['GET', 'POST'], strict_slashes=False)
@login_required
def edit_track(track_id=None):
    """Edit track page"""
    try:
        all_user_tracks = (
            Track.query.filter_by(user_id=current_user.id, is_deleted=False)
            .order_by(Track.timestamp.desc())
            .all()
        )
        if request.method == 'POST':
            from musicchain.security.upload_ownership_guard import (
                record_ownership_waf_event,
                verify_artistname_matches_user,
            )

            submitted_artist = request.form.get('artistname')
            artist_verdict = verify_artistname_matches_user(submitted_artist, current_user)
            if not artist_verdict.allowed:
                record_ownership_waf_event(artist_verdict)
                flash(artist_verdict.message, 'error')
                return render_template('403.html', title="Access Denied"), 403

            # Handle track editing
            from musicchain.growth.eligibility_v12 import enforce_upload_publish_gate, is_draft_requested
            from musicchain.growth.service import set_track_visibility, track_is_publicly_discoverable

            want_draft = is_draft_requested(request.form)
            if track_id:
                # Update existing track
                track = Track.query.get_or_404(track_id)
                if track.user_id != current_user.id:
                    return render_template('403.html', title="Access Denied"), 403
                was_public = track_is_publicly_discoverable(track)
                if not want_draft and not was_public:
                    v12_allowed, save_as_draft, _, v12_decision = enforce_upload_publish_gate(
                        db.session,
                        current_user,
                        want_draft=False,
                        endpoint="remaining:edit_track_publish",
                    )
                    if not v12_allowed:
                        flash(v12_decision.reason, 'error')
                        return render_template('edit_track.html', title="Edit Track", track=track, all_user_tracks=all_user_tracks), 403
                    set_track_visibility(track, is_published=not save_as_draft, is_private=save_as_draft)
                elif want_draft:
                    set_track_visibility(track, is_published=False, is_private=True)

                # Update track fields
                track.title = request.form.get('title', track.title)
                track.artistname = current_user.username
                track.genre = request.form.get('genre', track.genre)
                track.description = request.form.get('description', track.description)
                track.updated_at = datetime.utcnow()
                
                # Handle file upload
                if 'audio_file' in request.files:
                    audio_file = request.files['audio_file']
                    if audio_file and audio_file.filename:
                        # Save audio file
                        filename = save_uploaded_file(audio_file)
                        track.audio_filename = filename

                db.session.commit()
                try:
                    from routes.helpers.creator_alerts import notify_track_followers_updated

                    notify_track_followers_updated(track, editor_user_id=current_user.id)
                except Exception as exc:
                    current_app.logger.warning("Track-follower update alerts skipped: %s", exc)
                flash('Track updated successfully!', 'success')
                return redirect(url_for('remaining.edit_track', track_id=track_id))
            else:
                # Create new track
                title = request.form.get('title', '').strip()
                artistname = current_user.username
                genre = request.form.get('genre', 'Electronic')
                description = request.form.get('description', '')

                # Handle file upload
                audio_filename = None
                if 'audio_file' in request.files:
                    audio_file = request.files['audio_file']
                    if audio_file and audio_file.filename:
                        audio_filename = save_uploaded_file(audio_file)

                # Create new track
                v12_allowed, save_as_draft, _, v12_decision = enforce_upload_publish_gate(
                    db.session,
                    current_user,
                    want_draft=want_draft,
                    endpoint="remaining:create_track",
                )
                if not v12_allowed:
                    flash(v12_decision.reason, 'error')
                    return render_template('edit_track.html', title="New Track", all_user_tracks=all_user_tracks), 403

                new_track = Track(
                    user_id=current_user.id,
                    title=title,
                    artistname=artistname,
                    genre=genre,
                    description=description,
                    audio_filename=audio_filename,
                    created_at=datetime.utcnow(),
                    is_deleted=False
                )
                set_track_visibility(new_track, is_published=not save_as_draft, is_private=save_as_draft)

                db.session.add(new_track)
                db.session.commit()
                try:
                    from blockchain_models import notify_creator_watchers

                    notify_creator_watchers(current_user.id, new_track)
                except Exception as exc:
                    current_app.logger.warning("New track follower alerts skipped: %s", exc)
                flash('Track created successfully!', 'success')
                return redirect(url_for('remaining.edit_track'))

        else:
            # GET request - show edit form
            track = None
            if track_id:
                track = Track.query.get_or_404(track_id)
                if track.user_id != current_user.id:
                    return render_template('403.html', title="Access Denied")
            elif all_user_tracks:
                track = all_user_tracks[0]

            if track:
                return render_template(
                    'edit_track.html',
                    title="Edit Track",
                    track=track,
                    all_user_tracks=all_user_tracks,
                )
            return render_template(
                'edit_track.html',
                title="New Track",
                all_user_tracks=all_user_tracks,
            )

    except Exception as e:
        db.session.rollback()
        flash('Error saving track', 'error')
        return redirect(url_for('remaining.edit_track'))


@remaining_bp.route('/cookies/save', methods=["POST"])
def save_cookies():
    """Save user preferences in cookies"""
    try:
        data = request.get_json()
        
        # Validate cookie data
        if not data:
            return jsonify({"error": "No data provided"}), 400

        # Save preferences
        preferences = {
            'theme': data.get('theme', 'light'),
            'language': data.get('language', 'en'),
            'notifications': data.get('notifications', True),
            'auto_play': data.get('auto_play', False),
            'volume': data.get('volume', 0.8),
            'quality': data.get('quality', 'medium')
        }

        # Create response with cookies
        response = jsonify({
            'success': True,
            'message': 'Preferences saved',
            'preferences': preferences
        })

        # Set cookies
        for key, value in preferences.items():
            response.set_cookie(f'user_pref_{key}', str(value), httponly=True, secure=True)

        return response

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@remaining_bp.route('/cookies/get', methods=["GET"])
def get_cookies():
    """Get user preferences from cookies"""
    try:
        # Get all preference cookies
        preferences = {}
        
        # Extract preferences from cookies
        cookie_keys = [
            'user_pref_theme', 'user_pref_language', 'user_pref_notifications',
            'user_pref_auto_play', 'user_pref_volume', 'user_pref_quality'
        ]
        
        for key in cookie_keys:
            value = request.cookies.get(key)
            if value:
                # Convert cookie key back to preference name
                pref_key = key.replace('user_pref_', '')
                # Convert string values back to appropriate types
                if pref_key in ['notifications', 'auto_play']:
                    preferences[pref_key] = value.lower() == 'true'
                elif pref_key == 'volume':
                    preferences[pref_key] = float(value)
                else:
                    preferences[pref_key] = value

        return jsonify({
            'success': True,
            'preferences': preferences
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@remaining_bp.route('/refresh-csrf', methods=['GET'])
def refresh_csrf():
    """Issue a fresh Flask-WTF CSRF token (used by base.js / library.js)."""
    try:
        from flask_wtf.csrf import generate_csrf

        return jsonify({
            'csrf_token': generate_csrf(),
            'timestamp': datetime.utcnow().isoformat(),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@remaining_bp.route('/get-csrf-token')
def get_csrf_token():
    """Get current CSRF token (Flask-WTF session token, not a random hex string)."""
    try:
        from flask_wtf.csrf import generate_csrf
        from routes.utils.mobile_api import attach_session_cookie_to_json

        payload = {
            'csrf_token': generate_csrf(),
            'timestamp': datetime.utcnow().isoformat(),
        }
        return attach_session_cookie_to_json(payload)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@remaining_bp.route('/upload_profile_picture', methods=['POST'])
@remaining_bp.route('/upload-profile-picture', methods=['POST'])
@login_required
def upload_profile_picture():
    from routes.user.profile_upload import upload_profile_picture as _handle

    return _handle()


@remaining_bp.route('/upload_background_picture', methods=['POST'])
@remaining_bp.route('/upload-background-picture', methods=['POST'])
@login_required
def upload_background_picture():
    from routes.user.profile_upload import upload_background_picture as _handle

    return _handle()


# Helper functions
def save_uploaded_file(file):
    """Save uploaded file and return filename"""
    import os
    import uuid
    from werkzeug.utils import secure_filename
    
    if file and file.filename:
        # Generate unique filename
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        
        # Save file to uploads directory
        upload_dir = 'static/uploads'
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, unique_filename)
        file.save(file_path)
        
        return unique_filename
    
    return None


def generate_block_hash(data):
    """Generate block hash"""
    tx_string = json.dumps(data, sort_keys=True) + str(datetime.utcnow().timestamp())
    return hashlib.sha256(tx_string.encode()).hexdigest()
