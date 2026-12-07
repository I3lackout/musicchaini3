"""
User profile and track management routes.
"""

from flask import Blueprint, render_template, request, abort, flash, redirect, url_for, jsonify, current_app
from flask_login import login_required, current_user
from urllib.parse import quote_plus
from math import ceil

from blockchain_models import User, Track, db
from routes.constants.constants import ROLE_COMBINATIONS
from routes.helpers.helpers_complete import (
    _normalize_role_meta,
    _selection_from_meta,
    _roles_for_selection,
    safe_commit,
)
from routes.helpers.biography_links import apply_biography_link_updates
from routes.helpers.profile_visibility import (
    get_user_visibility_prefs,
    parse_visibility_form,
    save_user_visibility_prefs,
)

profile_bp = Blueprint('profile', __name__)

def format_time(seconds):
    """Format seconds as human-readable time string"""
    if seconds is None:
        return "0s"
    total_seconds = int(seconds)
    
    if total_seconds < 60:
        return f"{total_seconds}s"
    elif total_seconds < 3600:
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"
    else:
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours}:{minutes:02d}:{seconds:02d}"

@profile_bp.route('/<username>/uploaded_tracks/<int:track_id>', methods=['GET'])
@login_required
def uploaded_tracks(username, track_id):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    track = Track.query.filter_by(id=track_id, user_id=user.id).filter(Track.is_deleted == False).first() if track_id and track_id > 0 else None
    user_tracks = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).all() or []
    default_track = track or (user_tracks[0] if user_tracks else None)

    per_page = 13
    page = request.args.get('page', 1, type=int)

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0

    FUEL_PER_SEC_LISTENER = 0
    FUEL_PER_SEC_CREATOR = 0.0000000045313
    FUEL_PER_SEC_CHAIN = 0

    GAS_PER_SEC_LISTENER = 0
    GAS_PER_SEC_CREATOR = -0.0000000131
    GAS_PER_SEC_CHAIN = 0

    uploaded_tracks = []

    for t in user_tracks:
        playtime = t.playtime or 0
        like_count = t.like_count or 0
        boost_count = t.boost_count or 0
        comment_count = t.comment_count or 0
        track_followers_count = t.track_followers_count or 0
        downloads_count = t.downloads_count or 0

        # MCCC calculations per track
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = like_count * 0.00016
        boosts_mccc = boost_count * 0.00016
        followers_mccc = track_followers_count * 0.025
        downloads_mccc = downloads_count * 0.231
        comments_mccc = comment_count * 0.00016

        total_mccc = round(
            listener_mccc + creator_mccc + chain_mccc +
            likes_mccc + boosts_mccc + followers_mccc +
            downloads_mccc + comments_mccc, 10
        )

        listener_fuel = round(playtime * FUEL_PER_SEC_LISTENER, 10)
        creator_fuel = round(playtime * FUEL_PER_SEC_CREATOR, 10)
        chain_fuel = round(playtime * FUEL_PER_SEC_CHAIN, 10)
        likes_fuel = like_count * 0.0062
        boosts_fuel = boost_count * 0.0012
        followers_fuel = track_followers_count * 0.0012
        downloads_fuel = downloads_count * 0.0012
        comments_fuel = comment_count * 0.0037

        total_fuel = round(
            listener_fuel + creator_fuel + chain_fuel +
            likes_fuel + boosts_fuel + followers_fuel +
            downloads_fuel + comments_fuel, 10
        )

        listener_gas = round(playtime * GAS_PER_SEC_LISTENER, 10)
        creator_gas = round(playtime * GAS_PER_SEC_CREATOR, 10)
        chain_gas = round(playtime * GAS_PER_SEC_CHAIN, 10)
        likes_gas = like_count * -0.0028
        boosts_gas = boost_count * 0.0022
        followers_gas = track_followers_count * -0.0028
        downloads_gas = downloads_count * -0.0028
        comments_gas = comment_count * -0.0003

        total_gas = round(
            listener_gas + creator_gas + chain_gas +
            likes_gas + boosts_gas + followers_gas +
            downloads_gas + comments_gas, 10
        )

        uploaded_tracks.append({
            'track': {
                'id': t.id,
                'trackname': t.trackname or f"Track {t.id}",
                'artistname': t.artistname or "Unknown Creator",
                'genre': t.genre or "Unknown"
            },
            'track_id': t.id,
            'encoded_title': quote_plus(t.trackname or f"Track {t.id}"),
            'listenings': t.listenings or 0,
            'playtime': playtime,
            'formatted_playtime': format_time(playtime) if playtime else '0:00',
            'like_count': like_count,
            'boost_count': boost_count,
            'track_followers_count': track_followers_count,
            'downloads_count': downloads_count,
            'comment_count': comment_count,
            'genre': t.genre or 'Unknown',
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'likes_mccc': likes_mccc,
            'boosts_mccc': boosts_mccc,
            'followers_mccc': followers_mccc,
            'downloads_mccc': downloads_mccc,
            'comments_mccc': comments_mccc,
            'total_mccc': total_mccc,
            'listener_fuel': listener_fuel,
            'creator_fuel': creator_fuel,
            'chain_fuel': chain_fuel,
            'likes_fuel': likes_fuel,
            'boosts_fuel': boosts_fuel,
            'followers_fuel': followers_fuel,
            'downloads_fuel': downloads_fuel,
            'comments_fuel': comments_fuel,
            'total_fuel': total_fuel,
            'listener_gas': listener_gas,
            'creator_gas': creator_gas,
            'chain_gas': chain_gas,
            'likes_gas': likes_gas,
            'boosts_gas': boosts_gas,
            'followers_gas': followers_gas,
            'downloads_gas': downloads_gas,
            'comments_gas': comments_gas,
            'total_gas': total_gas,
            'available_owner_gas': user.gas_balance or 0
        })

    total_pages = ceil(len(uploaded_tracks) / per_page)
    paginated_tracks = uploaded_tracks[(page - 1) * per_page: page * per_page]

    return render_template(
        'uploaded_tracks.html',
        user=user,
        track=track,
        title="📊 Your Uploaded Tracks 📊",
        uploaded_tracks=paginated_tracks,
        track_id=track_id,
        page=page,
        total_pages=total_pages,
        default_track=default_track
    )

@profile_bp.route("/biography", methods=['GET', 'POST'])
@profile_bp.route("/user/biography", methods=['GET', 'POST'])
@login_required
def biography():
    title = "MusicChain - Biography"

    error_message = None  # Initialize error_message variable

    if request.method == 'POST':
        try:
            biography_text = request.form.get('biography')

            user = User.query.get(current_user.id)

            user.biography = biography_text

            link_summary = apply_biography_link_updates(user, request.form)

            safe_commit(db.session)

            if request.is_json:
                return jsonify({
                    'success': True,
                    'message': 'Biography updated successfully.',
                    'links': link_summary,
                }), 200

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error updating biography and links: {e}")
            error_message = 'An error occurred while updating the biography and links.'
        else:
            n = len(link_summary.get("updated", [])) + len(link_summary.get("cleared", []))
            if n:
                flash(
                    f"Biography saved. Updated {n} link(s).",
                    "success",
                )
            else:
                flash("Biography saved (no link fields were checked for update).", "success")
            return redirect(url_for('biography'))

    return render_template('biography.html', title=title, user=current_user, error_message=error_message)

@profile_bp.route("/profile_information", methods=['GET', 'POST'])
@login_required
def profile_information():
    title = "MusicChain - Profile-Information"
    selection_meta = _normalize_role_meta(current_user.role_in_music_industry)
    selected_role = _selection_from_meta(selection_meta) or "activist"

    if request.method == 'POST':
        try:
            # Log entire form data
            current_app.logger.info(f"Full form data received: {request.form}")

            # Retrieve form values
            country = request.form.get('country')
            town = request.form.get('town')
            name = request.form.get('name')
            label = request.form.get('label')
            selected_role = request.form.get('role_in_music_industry')

            # Debugging: Log the received name
            current_app.logger.info(f"Extracted name from form: {name}")

            user = User.query.get(current_user.id)

            # Assign values
            user.country = country
            user.town = town
            user.name = name
            user.label = label
            if selected_role not in ROLE_COMBINATIONS:
                selected_role = "activist"
            role_meta = _normalize_role_meta(user.role_in_music_industry)
            role_meta["selection"] = selected_role
            role_meta["roles"] = _roles_for_selection(selected_role)
            user.role_in_music_industry = role_meta

            # Debugging: Log before commit
            current_app.logger.info(f"Before commit - Name: {user.name}, Label: {user.label}")

            db.session.add(user)  # Ensure it's added to session
            safe_commit(db.session)

            flash("Profile updated successfully!", "success")
            return redirect(url_for('profile_information'))

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error updating profile: {e}", exc_info=True)
            flash("Error updating profile", "danger")
            return redirect(url_for('profile_information'))

    return render_template(
        'profile_information.html',
        user=current_user,
        title=title,
        selected_role=selected_role,
    )


@profile_bp.route("/settings/creator-identity", methods=["GET"])
@profile_bp.route("/settings/creator_identity", methods=["GET"])
@login_required
def creator_identity_settings():
    """Level-2 proof setup — website / Instagram / etc. from profile links."""
    return render_template(
        "settings_creator_identity.html",
        title="MusicChain - Creator Identity",
        user=current_user,
        visibility_prefs=get_user_visibility_prefs(current_user.id),
    )


@profile_bp.route("/settings/profile-visibility", methods=["GET", "POST"])
@profile_bp.route("/settings/profile_visibility", methods=["GET", "POST"])
@login_required
def profile_visibility_settings():
    """Manage what Activists, Contributors, and Creators see on your profile."""
    if request.method == "POST":
        try:
            payload = (
                request.get_json(silent=True)
                if request.is_json
                else parse_visibility_form(request.form)
            )
            prefs = save_user_visibility_prefs(current_user.id, payload)
            if request.is_json:
                return jsonify({"ok": True, **prefs}), 200
            flash("Profile & membership visibility updated!", "success")
            raw_next = (request.form.get("next_url") or "").strip()
            fallback_url = url_for(request.endpoint or "profile.profile_visibility_settings")
            next_anchor = raw_next if (raw_next.startswith("/") and not raw_next.startswith("//")) else fallback_url
            return redirect(next_anchor)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error("Error saving profile visibility: %s", exc, exc_info=True)
            if request.is_json:
                return jsonify({"ok": False, "error": "Could not save visibility settings."}), 500
            flash("Error updating profile visibility settings.", "danger")
            return redirect(url_for(request.endpoint or "profile.profile_visibility_settings"))

    return render_template(
        "settings_profile_visibility.html",
        title="MusicChain - Profile & Membership Visibility",
        user=current_user,
        visibility_prefs=get_user_visibility_prefs(current_user.id),
    )


@profile_bp.route("/api/settings/profile-visibility", methods=["GET", "POST"])
@login_required
def profile_visibility_api():
    """JSON GET/POST endpoint for audience-based profile visibility settings."""
    if request.method == "POST":
        try:
            raw = request.get_json(silent=True) or {}
            prefs = save_user_visibility_prefs(current_user.id, raw)
            return jsonify({"ok": True, **prefs}), 200
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error("Error updating profile visibility API: %s", exc, exc_info=True)
            return jsonify({"ok": False, "error": "Could not save visibility settings."}), 500

    return jsonify({"ok": True, **get_user_visibility_prefs(current_user.id)}), 200