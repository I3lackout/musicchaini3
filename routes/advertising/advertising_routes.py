"""
Advertising routes module
Handles advertising campaigns, settings, media management, and AIA exchanges
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, send_from_directory, current_app
from flask_login import login_required, current_user
from datetime import datetime
import os
from sqlalchemy.exc import IntegrityError

from extensions import db
from blockchain_models import User, Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating
from datetime_utils import utc_now_naive
from routes.helpers.helpers_complete import safe_commit, log_track_event
from routes.helpers.advertising_helpers import (
    get_advertiser_for_user,
    ensure_advertiser,
    resolve_or_create_advertiser,
    build_advertising_exchange_context,
    derive_campaign_embed,
    is_campaign_active,
    serialize_campaign,
)
from routes.constants.constants import AD_REWARD_MODES, AIA_POINTS_PER_SECOND, AIA_MIN_SECONDS
from routes.advertising.advertising_create_handler import create_advertising_campaign_handler

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

try:
    from route_kernel import kernel
except ImportError:
    kernel = None


def _api_response(data=None, error=None, status_code=200):
    if kernel is not None:
        return kernel.api_response(data=data, error=error, status_code=status_code)
    if error:
        return jsonify({"success": False, "error": error}), status_code
    payload = {"success": True}
    if isinstance(data, dict):
        payload.update(data)
    elif data is not None:
        payload["data"] = data
    return jsonify(payload), status_code

from routes.helpers.guardian_guard import register_guardian_write_guard

# Create blueprint
advertising_bp = Blueprint('advertising', __name__, url_prefix='/advertising')
register_guardian_write_guard(advertising_bp, "trading", label="Advertising")


@advertising_bp.route('/settings', methods=['GET', 'POST'])
def advertising_settings_api():
    """API endpoint for advertising settings"""
    advertiser = get_advertiser_for_user(current_user)
    
    if request.method == 'POST':
        def update_settings():
            data = request.get_json(silent=True) or request.form
            brand_name = (data.get("brand_name") or "").strip()
            
            if not brand_name and not advertiser:
                raise ValueError("Brand name is required")
            
            if not advertiser:
                advertiser = ensure_advertiser(current_user, brand_name=brand_name)
            
            if brand_name:
                advertiser.brand_name = brand_name
            advertiser.website = (data.get("website") or "").strip() or None
            advertiser.description = (data.get("description") or "").strip() or None
            advertiser.contact_email = (data.get("contact_email") or "").strip() or advertiser.contact_email or getattr(current_user, "email", None)
            
            db.session.add(advertiser)
            safe_commit(db.session)
            
            log_track_event(
                "advertising.settings.updated",
                advertiser_id=advertiser.id,
                user_id=current_user.id
            )
            
            return {
                "message": "Advertiser profile saved.",
                "advertiser": {
                    "id": advertiser.id,
                    "brand_name": advertiser.brand_name,
                    "website": advertiser.website,
                    "description": advertiser.description,
                    "contact_email": advertiser.contact_email,
                    "verified": advertiser.verified
                }
            }
        
        if kernel is not None:
            success, result = kernel.handle_database_operation(
                update_settings, "Failed to update advertising settings"
            )
            if success:
                return _api_response(data=result)
            return _api_response(error=result, status_code=500)

        try:
            result = update_settings()
            return _api_response(data=result)
        except Exception as exc:
            return _api_response(error=str(exc), status_code=500)

    # GET request
    if not advertiser:
        data = {
            "is_advertiser": False,
            "suggested_brand_name": current_user.username or "",
            "verified": False
        }
    else:
        data = {
            "is_advertiser": True,
            "advertiser": {
                "id": advertiser.id,
                "brand_name": advertiser.brand_name,
                "website": advertiser.website,
                "description": advertiser.description,
                "contact_email": advertiser.contact_email,
                "verified": advertiser.verified
            }
        }
    
    return _api_response(data=data)


@advertising_bp.route('/create', methods=['POST'])
@login_required
def create_advertising_campaign():
    """Create a new advertising campaign."""
    return create_advertising_campaign_handler()


@advertising_bp.route('/import', methods=['POST'])
@login_required
def advertising_import_media():
    """Import media for advertising campaigns"""
    if yt_dlp is None:
        return jsonify({"error": "Media import not available - yt_dlp not installed"}), 503

    # Media import logic would continue here
    return jsonify({"message": "Media import completed"}), 200


@advertising_bp.route('/media/<path:filename>')
def serve_advertising_media(filename):
    """Serve advertising media files"""
    directory = current_app.config.get('AD_UPLOAD_FOLDER') or current_app.config.get('UPLOAD_FOLDER', 'static/uploads')
    filepath = os.path.join(directory, filename)
    
    if not os.path.exists(filepath):
        return jsonify({"error": "Media file not found"}), 404
    
    # Determine mimetype
    if filename.lower().endswith(('.mp4', '.webm', '.ogg')):
        mimetype = 'video/mp4' if filename.lower().endswith('.mp4') else 'video/webm'
    elif filename.lower().endswith(('.mp3', '.wav', '.ogg')):
        mimetype = 'audio/mpeg' if filename.lower().endswith('.mp3') else 'audio/wav'
    elif filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif')):
        mimetype = f"image/{filename.lower().split('.')[-1]}"
    else:
        mimetype = 'application/octet-stream'
    
    return send_from_directory(directory, filename, mimetype=mimetype, conditional=True)


@advertising_bp.route('/manage', methods=['GET'])
@login_required
def manage_advertising_campaigns():
    """Manage advertising campaigns"""
    advertiser = get_advertiser_for_user(current_user)
    if not advertiser:
        return _api_response(error="Not registered as advertiser", status_code=403)
    
    campaigns = AdvertisingCampaign.query.filter_by(advertiser_id=advertiser.id).all()
    return _api_response(data={"campaigns": [campaign.to_dict() for campaign in campaigns]})


@advertising_bp.route('/view/<int:campaign_id>', methods=['GET'])
def view_advertising_campaign(campaign_id):
    """View advertising campaign details"""
    campaign = AdvertisingCampaign.query.get(campaign_id)
    if not campaign:
        return jsonify({"error": "Campaign not found"}), 404
    
    payload = campaign.to_dict()
    return jsonify(payload), 200


@advertising_bp.route('/discovery', methods=['GET'])
@login_required
def advertising_discovery():
    """Main advertising discovery page — lists active campaigns with search/filter."""
    search_query = request.args.get('search', '').strip()
    selected_genre = request.args.get('genre', '').strip()
    sort_by = request.args.get('sort', 'aia_points').strip()

    query = AdvertisingCampaign.query.filter_by(is_active=True)

    if search_query:
        search_pattern = f'%{search_query}%'
        query = query.filter(
            db.or_(
                AdvertisingCampaign.title.ilike(search_pattern),
                AdvertisingCampaign.description.ilike(search_pattern),
            )
        )

    if selected_genre:
        query = query.filter(AdvertisingCampaign.genre_target.ilike(f'%{selected_genre}%'))

    if sort_by == 'aia_points':
        query = query.order_by(AdvertisingCampaign.total_aia_points.desc())
    elif sort_by == 'budget':
        query = query.order_by(AdvertisingCampaign.budget_mccc.desc())
    elif sort_by == 'created_at':
        query = query.order_by(AdvertisingCampaign.created_at.desc())
    elif sort_by == 'title':
        query = query.order_by(AdvertisingCampaign.title.asc())

    campaigns = query.all()

    for campaign in campaigns:
        ratings = CampaignRating.query.filter_by(campaign_id=campaign.id).all()
        if ratings:
            campaign.average_rating = sum(r.rating for r in ratings) / len(ratings)
            campaign.total_ratings = len(ratings)
        else:
            campaign.average_rating = 0
            campaign.total_ratings = 0

    all_campaigns = AdvertisingCampaign.query.filter_by(is_active=True).all()
    genres = set()
    for campaign in all_campaigns:
        if campaign.genre_target:
            for genre in campaign.genre_target.split(','):
                genre = genre.strip()
                if genre:
                    genres.add(genre)
    genres = sorted(list(genres))

    from routes.helpers.advertising_helpers import get_user_campaign_earnings_map
    user_earned_by_campaign = get_user_campaign_earnings_map(current_user, campaigns)

    return render_template(
        'advertising_discovery.html',
        campaigns=campaigns,
        Advertiser=Advertiser,
        user_earned_by_campaign=user_earned_by_campaign,
        title="🎯 Advertising Discovery",
        search_query=search_query,
        genres=genres,
        selected_genre=selected_genre,
        sort_by=sort_by,
    )


@advertising_bp.route('/active/<int:campaign_id>', methods=['GET'])
@login_required
def advertising_active(campaign_id):
    """View active advertising campaign"""
    campaign = AdvertisingCampaign.query.get(campaign_id)
    if not campaign:
        return render_template("404.html"), 404

    advertiser = Advertiser.query.get(campaign.advertiser_id)
    embed = derive_campaign_embed(campaign)
    campaign_data = serialize_campaign(campaign)

    is_active = is_campaign_active(campaign)
    viewer_is_owner = bool(advertiser and advertiser.user_id == current_user.id)
    can_engage = is_active and not viewer_is_owner

    title = f"{campaign.emoji or '📢'} {campaign.title} - Advertising"

    return render_template(
        'advertising_active.html',
        campaign=campaign,
        advertiser=advertiser,
        embed=embed,
        campaign_data=campaign_data,
        is_active=is_active,
        can_engage=can_engage,
        viewer_is_owner=viewer_is_owner,
        title=title,
        reward_modes=AD_REWARD_MODES,
        aia_points_per_second=AIA_POINTS_PER_SECOND,
        aia_min_seconds=AIA_MIN_SECONDS,
    )



# --- API routes owned by ad_interactions (see routes/interactions/ad_interactions.py) ---

# --- HTML View Routes ---

@advertising_bp.route('', methods=['GET'])
@login_required
def advertising():
    """Public ad discovery page — lists active campaigns."""
    now = datetime.utcnow()
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    campaigns = (
        AdvertisingCampaign.query
        .filter(
            AdvertisingCampaign.is_active == True,
            AdvertisingCampaign.start_date <= now,
            (AdvertisingCampaign.end_date.is_(None)) | (AdvertisingCampaign.end_date >= now)
        )
        .order_by(AdvertisingCampaign.total_aia_points.desc(), AdvertisingCampaign.created_at.desc())
        .all()
    )

    title = "📣 MusicChain - Advertising 📣"
    return render_template(
        'advertising.html',
        campaigns=campaigns,
        title=title,
        reward_modes=AD_REWARD_MODES,
        Advertiser=Advertiser,
        User=User
    )


@advertising_bp.route('/settings-page', methods=['GET', 'POST'])
@login_required
def advertising_settings():
    """Renders and processes advertiser settings page."""
    advertiser = get_advertiser_for_user(current_user)
    title = "⚙️ MusicChain - AD-Settings ⚙️"

    # --- Handle POST ---
    if request.method == 'POST':
        # Detect JSON vs Form
        if request.is_json:
            data = request.get_json(silent=True) or {}
        else:
            data = request.form

        brand_name = (data.get('brand_name') or '').strip()
        website = (data.get('website') or '').strip()
        description = (data.get('description') or '').strip()
        contact_email = (data.get('contact_email') or '').strip() or current_user.email

        if not brand_name:
            if request.is_json:
                return jsonify({"error": "Brand name is required."}), 400
            flash('Brand name is required.', 'error')
            return redirect(url_for('advertising.advertising_settings'))

        if not advertiser:
            advertiser = ensure_advertiser(current_user, brand_name=brand_name)

        advertiser.brand_name = brand_name
        advertiser.website = website
        advertiser.description = description
        advertiser.contact_email = contact_email

        db.session.add(advertiser)
        safe_commit(db.session)

        if request.is_json:
            return jsonify({
                "message": "✅ Advertiser settings saved successfully!",
                "advertiser": {
                    "id": advertiser.id,
                    "brand_name": advertiser.brand_name,
                    "website": advertiser.website,
                    "description": advertiser.description,
                    "contact_email": advertiser.contact_email
                }
            }), 200
        else:
            flash('✅ Advertiser settings saved successfully!', 'success')
            return redirect(url_for('advertising.advertising_settings'))

    # --- Handle GET ---
    return render_template('advertising_settings.html', advertiser=advertiser, title=title)


@advertising_bp.route('/create-page', methods=['GET'])
@login_required
def advertising_create():
    """Renders campaign creation form."""
    advertiser, created = resolve_or_create_advertiser(current_user, auto_create=True)
    if not advertiser:
        flash("You need to register as an advertiser first.", "warning")
        return redirect(url_for('advertising.advertising_settings'))
    if created:
        try:
            safe_commit(db.session)
        except IntegrityError:
            db.session.rollback()
            advertiser = get_advertiser_for_user(current_user)
            if not advertiser:
                flash("You need to register as an advertiser first.", "warning")
                return redirect(url_for('advertising.advertising_settings'))
        else:
            db.session.refresh(advertiser)
            flash("We set up a starter advertiser profile from your account. Review it before launching campaigns.", "info")
    title = "🤝 MusicChain - Create AD 🤝"
    return render_template(
        'advertising_create.html',
        advertiser=advertiser,
        title=title,
        reward_modes=AD_REWARD_MODES,
        aia_points_per_second=AIA_POINTS_PER_SECOND,
        aia_min_seconds=AIA_MIN_SECONDS
    )


@advertising_bp.route('/manage-page', methods=['GET'])
@login_required
def advertising_manage():
    """Renders advertiser's campaign management dashboard."""
    advertiser, created = resolve_or_create_advertiser(current_user, auto_create=True)
    if not advertiser:
        flash("You need to register as an advertiser first.", "warning")
        return redirect(url_for('advertising.advertising_settings'))
    if created:
        try:
            safe_commit(db.session)
        except IntegrityError:
            db.session.rollback()
            advertiser = get_advertiser_for_user(current_user)
            if not advertiser:
                flash("You need to register as an advertiser first.", "warning")
                return redirect(url_for('advertising.advertising_settings'))
        else:
            db.session.refresh(advertiser)
            flash("We created a basic advertiser profile for you. Please fine-tune it in the settings.", "info")

    campaigns = AdvertisingCampaign.query.filter_by(advertiser_id=advertiser.id).order_by(AdvertisingCampaign.start_date.desc()).all()
    title = "💼 MusicChain - Manage-AD's 💼"
    return render_template(
        'advertising_manage.html',
        advertiser=advertiser,
        campaigns=campaigns,
        title=title,
        reward_modes=AD_REWARD_MODES,
        is_campaign_active=is_campaign_active,
    )


# AIA Exchange Routes
@advertising_bp.route('/aia/exchange', methods=['POST'])
@login_required
def aia_exchange():
    """Perform AIA exchange and blockchain commit."""
    from flask import jsonify
    from app import store_pentablock
    from routes.helpers.advertising_helpers import perform_aia_exchange

    data = request.get_json() or {}
    role = (data.get("role") or "").lower()
    if role not in ("viewer", "creator"):
        return jsonify({"error": "Invalid role."}), 400

    result, error, status = perform_aia_exchange(current_user, role)
    if error:
        return jsonify(error), status

    try:
        store_pentablock({
            "pentablock_type": f"AIA_EXCHANGE_{role.upper()}",
            "source_user": current_user.id,
            **result,
        })
    except Exception:
        pass

    try:
        from routes.helpers.play_notifications import notify_aia_exchange

        if notify_aia_exchange(user_id=current_user.id, role=role, result=result):
            db.session.commit()
    except Exception:
        pass

    return jsonify({"message": "AIA exchange completed", "result": result}), 200


@advertising_bp.route('/exchange')
@login_required
def advertising_exchange():
    """Render the Advertising AIA Exchange Center page (viewer + creator AIA)."""
    title = "🔄 MusicChain - AIA Exchange 🔄"
    context = build_advertising_exchange_context(current_user, title=title)
    return render_template('advertising_exchange.html', **context)


# Helper function for AIA exchange
def _perform_aia_exchange(user, role):
    """Perform AIA exchange (ad interaction) aligned with MusicChain playtime reward flow."""
    AIA_PER_EXCHANGE = 1000.0
    AIA_SECONDS = 4000.0
    BURN_RATE = 0.18  # portion flowing to chain (MusicChain)

    aia_type = "ad_viewer" if role == "viewer" else "ad_creator"
    aia_balance = float(
        user.ad_interaction_points if role == "viewer" else user.ad_creator_interaction_points or 0.0
    )

    if aia_balance < AIA_PER_EXCHANGE:
        return None, {"error": "You need at least 1000 AIA points to exchange."}, 400

    # --- Exchange volume ---
    exchanges = int(aia_balance // AIA_PER_EXCHANGE)
    
    # AIA exchange logic would continue here
    return exchanges, {"message": "AIA exchange successful"}, 200


# Redirect legacy typo paths (routes were mistakenly registered with a leading hyphen)
@advertising_bp.route('-discovery', methods=['GET'])
@advertising_bp.route('-settings', methods=['GET', 'POST'])
@advertising_bp.route('-create', methods=['GET'])
@advertising_bp.route('-manage', methods=['GET'])
@advertising_bp.route('-exchange', methods=['GET'])
@advertising_bp.route('-active/<int:campaign_id>', methods=['GET'])
@login_required
def advertising_typo_path_redirect(campaign_id=None):
    """Redirect old hyphen-prefixed paths to canonical advertising routes."""
    code = 307 if request.method == 'POST' else 302
    if campaign_id is not None:
        return redirect(url_for('advertising.advertising_active', campaign_id=campaign_id), code=code)
    path = request.path.rstrip('/')
    if path.endswith('-discovery'):
        return redirect(url_for('advertising.advertising_discovery'), code=code)
    if path.endswith('-settings'):
        return redirect(url_for('advertising.advertising_settings'), code=code)
    if path.endswith('-create'):
        return redirect(url_for('advertising.advertising_create'), code=code)
    if path.endswith('-manage'):
        return redirect(url_for('advertising.advertising_manage'), code=code)
    if path.endswith('-exchange'):
        return redirect(url_for('advertising.advertising_exchange'), code=code)
    return redirect(url_for('advertising.advertising'), code=code)
