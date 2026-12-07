"""
Advertising Interactions (AIA) Routes
Extracted from app.py for better organization and maintainability.

These routes handle advertising interactions like ad viewing, AIA exchange, and campaign management
with full economic integration and blockchain support.
"""

from flask import Blueprint, request, jsonify, session, url_for, redirect, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
import logging
import traceback

from extensions import db
from blockchain_models import (
    User,
    Advertiser,
    AdvertisingCampaign,
    AdvertisingView,
    CampaignRating,
    AIAExchange,
)
from routes.helpers.helpers_complete import safe_commit, log_track_event
from routes.helpers.advertising_helpers import (
    get_advertiser_for_user,
    ensure_advertiser,
    award_creator_aia_for_ad_view,
    commit_advertising_view_blockchain,
    perform_aia_exchange,
)
from routes.constants.constants import (
    AIA_POINTS_PER_SECOND,
    AIA_MIN_SECONDS,
    AD_DAILY_CLAIM_LIMIT,
)
from datetime_utils import utc_now_naive

AD_DAILY_WATCH_LIMIT_SECONDS = 183 * 60  # 183 minutes

from routes.helpers.guardian_guard import register_guardian_write_guard

# Create blueprint
ad_interactions_bp = Blueprint('ad_interactions', __name__)
register_guardian_write_guard(ad_interactions_bp, "rewards", label="Ad interaction")


@ad_interactions_bp.route('/settings', methods=['GET', 'POST'])
@login_required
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
        
        try:
            result = update_settings()
            return jsonify(result), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500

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
    
    return jsonify(data), 200


logger = logging.getLogger(__name__)


@ad_interactions_bp.route('/aia/<int:view_id>', methods=['POST'])
@login_required
def update_advertising_aia_status(view_id):
    """Update AIA status for an advertising view."""
    try:
        view = AdvertisingView.query.get_or_404(view_id)
        campaign = AdvertisingCampaign.query.get(view.campaign_id) if view.campaign_id else None
        advertiser = Advertiser.query.get(campaign.advertiser_id) if campaign and campaign.advertiser_id else None
        
        if not advertiser or advertiser.user_id != current_user.id:
            return jsonify({"error": "Not authorized to update this view."}), 403

        data = request.get_json(silent=True) or {}
        status = (data.get("status") or "").lower()
        if status not in {"pending", "converted", "deducted"}:
            return jsonify({"error": "Invalid AIA status value."}), 400

        if status == view.aia_status:
            return jsonify({
                "message": "Status unchanged.",
                "view_id": view.id,
                "status": view.aia_status
            }), 200

        user = User.query.get(view.user_id)
        if status == "deducted" and user:
            points = view.aia_points or 0.0
            if points:
                user.ad_interaction_points = max(0.0, (user.ad_interaction_points or 0.0) - points)
                db.session.add(user)

        view.aia_status = status
        db.session.add(view)
        safe_commit(db.session)

        log_track_event("aia.status_update", 
                       view_id=view_id,
                       old_status=view.aia_status,
                       new_status=status,
                       user_id=current_user.id)

        return jsonify({
            "message": "AIA status updated",
            "view_id": view.id,
            "status": view.aia_status,
            "aia_points": view.aia_points
        }), 200

    except Exception as e:
        logger.error(f"Error updating AIA status: {str(e)}")
        db.session.rollback()
        return jsonify({"error": "Failed to update AIA status"}), 500


@ad_interactions_bp.route('/aia/exchange', methods=['POST'])
@login_required
def aia_exchange():
    """Perform AIA exchange and blockchain commit."""
    try:
        data = request.get_json() or {}
        role = data.get("role", "").lower()

        if role not in ["viewer", "creator"]:
            return jsonify({"error": "Invalid role."}), 400

        user = current_user
        result, error, status = perform_aia_exchange(user, role)
        if error:
            return jsonify(error), status

        # Log the exchange
        log_track_event("aia.exchange",
                       user_id=user.id,
                       role=role,
                       used_aia=result['used_aia'],
                       mccc=result['mccc'],
                       fuel=result['fuel'],
                       gas=result['gas'])

        # Blockchain integration - store pentablock for I3lockchain
        blockchain_integrated = False
        try:
            from app import store_pentablock
            store_pentablock({
                "pentablock_type": f"AIA_EXCHANGE_{role.upper()}",
                "source_user": user.id,
                **result,
            })
            blockchain_integrated = True
        except Exception as pentablock_exc:
            logger.warning("store_pentablock not available for AIA exchange: %s", pentablock_exc)

        try:
            from routes.helpers.play_notifications import notify_aia_exchange

            if notify_aia_exchange(user_id=user.id, role=role, result=result):
                safe_commit(db.session)
        except Exception:
            logger.debug("aia_exchange notification skipped", exc_info=True)

        message = (
            f"✅ {role.capitalize()} AIA exchange successful! "
            f"Used {int(result['used_aia'])} AIA → +{result['mccc']:.8f} McCC, "
            f"+{result['fuel']:.8f} Fuel, +{result['gas']:.8f} Gas."
        )

        return jsonify({
            "message": message,
            "result": result,
            "role": role,
            "blockchain_integrated": blockchain_integrated
        }), 200

    except Exception as e:
        logger.error(f"Error performing AIA exchange: {str(e)}")
        return jsonify({"error": "Failed to perform AIA exchange"}), 500


@ad_interactions_bp.route('/record/<int:campaign_id>', methods=['POST'], endpoint='record_ad_view')
@login_required
def record_ad_view(campaign_id):
    """Record an advertising view with AIA points calculation."""
    try:
        campaign = AdvertisingCampaign.query.get(campaign_id)
        if not campaign:
            return jsonify({"error": "Campaign not found"}), 404

        advertiser = Advertiser.query.get(campaign.advertiser_id)
        if advertiser and advertiser.user_id == current_user.id:
            return jsonify({"error": "Creators cannot claim their own campaigns."}), 403

        existing_view = AdvertisingView.query.filter_by(
            campaign_id=campaign_id,
            user_id=current_user.id,
        ).first()
        if existing_view:
            return jsonify({"error": "You have already claimed rewards for this campaign."}), 400

        now = utc_now_naive()
        if not campaign.is_active or (campaign.start_date and campaign.start_date > now):
            return jsonify({"error": "Campaign not active"}), 400
        if campaign.end_date and campaign.end_date < now:
            campaign.is_active = False
            db.session.add(campaign)
            safe_commit(db.session)
            return jsonify({"error": "Campaign has ended"}), 400
        if campaign.max_views and campaign.total_views >= campaign.max_views:
            campaign.is_active = False
            db.session.add(campaign)
            safe_commit(db.session)
            return jsonify({"error": "Campaign has reached max views"}), 400

        data = request.get_json(silent=True) or {}
        seconds_viewed = float(data.get("seconds_viewed", 0))
        if seconds_viewed < AIA_MIN_SECONDS:
            return jsonify(
                {"error": f"Viewing time too short. Minimum is {AIA_MIN_SECONDS} seconds."}
            ), 400
        if (campaign.ad_type or "").lower() == "banner":
            seconds_viewed = min(seconds_viewed, 90.0)

        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)

        user_daily_seconds = (
            db.session.query(func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0))
            .filter(
                AdvertisingView.user_id == current_user.id,
                AdvertisingView.timestamp >= today_start,
                AdvertisingView.timestamp < today_end,
            )
            .scalar()
            or 0.0
        )
        if user_daily_seconds >= AD_DAILY_WATCH_LIMIT_SECONDS:
            return jsonify(
                {
                    "error": "Daily viewing limit reached (183 min per day).",
                    "watched_today": float(user_daily_seconds),
                    "limit_seconds": AD_DAILY_WATCH_LIMIT_SECONDS,
                }
            ), 429

        remaining_seconds = AD_DAILY_WATCH_LIMIT_SECONDS - user_daily_seconds
        if seconds_viewed > remaining_seconds:
            return jsonify(
                {
                    "error": f"Daily viewing limit exceeded. You can only watch {int(remaining_seconds)} more seconds today.",
                    "remaining_seconds": remaining_seconds,
                }
            ), 429

        daily_claims = (
            db.session.query(func.count(AdvertisingView.id))
            .filter(
                AdvertisingView.campaign_id == campaign.id,
                AdvertisingView.user_id == current_user.id,
                AdvertisingView.timestamp >= today_start,
                AdvertisingView.timestamp < today_end,
            )
            .scalar()
            or 0
        )
        if daily_claims >= AD_DAILY_CLAIM_LIMIT:
            return jsonify(
                {"error": f"Daily claim limit reached ({AD_DAILY_CLAIM_LIMIT} per campaign)."}
            ), 429

        gross_rewards = {
            "mccc": seconds_viewed * float(campaign.reward_mccc or 0.0),
            "fuel": seconds_viewed * float(campaign.reward_fuel or 0.0),
            "gas": seconds_viewed * float(campaign.reward_gas or 0.0),
        }
        aia_points = max(AIA_POINTS_PER_SECOND * seconds_viewed, 1.0)

        view = AdvertisingView(
            campaign_id=campaign.id,
            user_id=current_user.id,
            seconds_viewed=seconds_viewed,
            reward_mccc=gross_rewards["mccc"],
            reward_fuel=gross_rewards["fuel"],
            reward_gas=gross_rewards["gas"],
            entry_ticket=campaign.entry_ticket,
            reward_mode=campaign.reward_mode,
            aia_points=aia_points,
            aia_status="earned",
        )
        db.session.add(view)

        campaign.total_views = (campaign.total_views or 0) + 1
        if campaign.max_views and campaign.total_views >= campaign.max_views:
            campaign.is_active = False
        campaign.total_seconds_viewed = (campaign.total_seconds_viewed or 0.0) + seconds_viewed
        campaign.total_reward_mccc = (campaign.total_reward_mccc or 0.0) + gross_rewards["mccc"]
        campaign.total_reward_fuel = (campaign.total_reward_fuel or 0.0) + gross_rewards["fuel"]
        campaign.total_reward_gas = (campaign.total_reward_gas or 0.0) + gross_rewards["gas"]
        campaign.total_aia_points = (campaign.total_aia_points or 0.0) + aia_points

        if advertiser:
            advertiser.mccc_spent = (advertiser.mccc_spent or 0.0) + gross_rewards["mccc"]
            advertiser.fuel_spent = (advertiser.fuel_spent or 0.0) + gross_rewards["fuel"]
            advertiser.gas_spent = (advertiser.gas_spent or 0.0) + gross_rewards["gas"]
            db.session.add(advertiser)

        current_user.ad_seconds_viewed = (current_user.ad_seconds_viewed or 0.0) + seconds_viewed
        current_user.ad_interaction_points = (current_user.ad_interaction_points or 0.0) + aia_points
        creator_user = award_creator_aia_for_ad_view(advertiser, aia_points)
        current_user.ad_reward_mccc = (current_user.ad_reward_mccc or 0.0) + gross_rewards["mccc"]
        current_user.ad_reward_fuel = (current_user.ad_reward_fuel or 0.0) + gross_rewards["fuel"]
        current_user.ad_reward_gas = (current_user.ad_reward_gas or 0.0) + gross_rewards["gas"]
        current_user.mccc_balance = (current_user.mccc_balance or 0.0) + gross_rewards["mccc"]
        current_user.fuel_balance = (current_user.fuel_balance or 0.0) + gross_rewards["fuel"]
        current_user.gas_balance = (current_user.gas_balance or 0.0) + gross_rewards["gas"]

        db.session.add(campaign)
        db.session.add(current_user)
        if not safe_commit(db.session):
            db.session.rollback()
            return jsonify({"error": "Failed to save ad view"}), 500

        burn_rate = 0.18
        burn_rewards = {
            resource: float((gross_rewards.get(resource) or 0.0) * burn_rate)
            for resource in ("mccc", "fuel", "gas")
        }
        net_rewards = {
            resource: max((gross_rewards.get(resource) or 0.0) - burn_rewards.get(resource, 0.0), 0.0)
            for resource in ("mccc", "fuel", "gas")
        }
        block_info = commit_advertising_view_blockchain(
            view,
            campaign,
            advertiser,
            current_user,
            net_rewards=net_rewards,
            gross_rewards=gross_rewards,
            burn_rewards=burn_rewards,
            aia_points=aia_points,
            seconds_viewed=seconds_viewed,
            reward_mode=campaign.reward_mode or "mixed",
            burn_rate_label="18%",
        )

        try:
            from routes.helpers.play_notifications import notify_ad_view_play

            if notify_ad_view_play(
                viewer=current_user,
                campaign=campaign,
                advertiser=advertiser,
                seconds_viewed=seconds_viewed,
                gross_rewards=gross_rewards,
                aia_points=aia_points,
                pentablock_hash=(block_info or {}).get("hash") if isinstance(block_info, dict) else None,
            ):
                safe_commit(db.session)
        except Exception:
            logger.debug("ad_view notification skipped", exc_info=True)

        log_track_event(
            "ad.view_recorded",
            user_id=current_user.id,
            campaign_id=campaign_id,
            seconds_viewed=seconds_viewed,
            aia_points=aia_points,
            rewards=gross_rewards,
        )

        return jsonify(
            {
                "message": "Ad view recorded",
                "view_id": view.id,
                "reward": gross_rewards,
                "aia_points": aia_points,
                "user_totals": {
                    "seconds_viewed": current_user.ad_seconds_viewed,
                    "aia_points": current_user.ad_interaction_points,
                    "creator_aia_points": (
                        float(creator_user.ad_creator_interaction_points or 0.0)
                        if creator_user
                        else None
                    ),
                    "rewards": {
                        "mccc": current_user.ad_reward_mccc,
                        "fuel": current_user.ad_reward_fuel,
                        "gas": current_user.ad_reward_gas,
                    },
                },
                "new_balances": {
                    "mccc": float(current_user.mccc_balance or 0.0),
                    "fuel": float(current_user.fuel_balance or 0.0),
                    "gas": float(current_user.gas_balance or 0.0),
                },
                "blockchain_block": block_info,
            }
        ), 200

    except Exception as e:
        logger.error(f"Error recording ad view: {str(e)}")
        logger.error(traceback.format_exc())
        db.session.rollback()
        return jsonify({"error": "Failed to record ad view"}), 500


@ad_interactions_bp.route('/rate/<int:campaign_id>', methods=['POST'], endpoint='rate_campaign')
@login_required
def rate_campaign(campaign_id):
    """Rate an advertising campaign."""
    try:
        campaign = AdvertisingCampaign.query.get(campaign_id)
        if not campaign:
            return jsonify({"error": "Campaign not found"}), 404

        advertiser = Advertiser.query.get(campaign.advertiser_id)
        if advertiser and advertiser.user_id == current_user.id:
            return jsonify({"error": "You cannot rate your own campaign"}), 403

        data = request.get_json(silent=True) or {}
        rating = data.get('rating')
        comment = (data.get('comment') or '').strip()
        if not rating or not isinstance(rating, int) or rating < 1 or rating > 5:
            return jsonify({"error": "Rating must be an integer between 1 and 5"}), 400

        existing_rating = CampaignRating.query.filter_by(
            campaign_id=campaign_id,
            user_id=current_user.id,
        ).first()

        if existing_rating:
            existing_rating.rating = rating
            existing_rating.comment = comment or existing_rating.comment
            existing_rating.created_at = utc_now_naive()
            message = "Rating updated successfully!"
        else:
            db.session.add(
                CampaignRating(
                    campaign_id=campaign_id,
                    user_id=current_user.id,
                    rating=rating,
                    comment=comment or None,
                    created_at=utc_now_naive(),
                )
            )
            message = "Rating submitted successfully!"

        if not safe_commit(db.session):
            db.session.rollback()
            return jsonify({"error": "Failed to save rating"}), 500

        try:
            from routes.helpers.play_notifications import notify_ad_rating

            if notify_ad_rating(
                rater=current_user,
                campaign=campaign,
                advertiser=advertiser,
                rating=rating,
                comment=comment,
                is_update=bool(existing_rating),
            ):
                safe_commit(db.session)
        except Exception:
            logger.debug("ad_rated notification skipped", exc_info=True)

        ratings = CampaignRating.query.filter_by(campaign_id=campaign_id).all()
        avg_rating = sum(r.rating for r in ratings) / len(ratings) if ratings else 0.0
        total_ratings = len(ratings)

        log_track_event(
            "campaign.rated",
            user_id=current_user.id,
            campaign_id=campaign_id,
            rating=rating,
        )

        return jsonify(
            {
                "success": True,
                "message": message,
                "rating": rating,
                "average_rating": round(avg_rating, 2),
                "total_ratings": total_ratings,
            }
        ), 200

    except Exception as e:
        logger.error(f"Error rating campaign: {str(e)}")
        logger.error(traceback.format_exc())
        db.session.rollback()
        return jsonify({"error": "Failed to rate campaign"}), 500


@ad_interactions_bp.route('/ratings/<int:campaign_id>', methods=['GET'])
def get_campaign_ratings(campaign_id):
    """Get ratings for a campaign."""
    try:
        campaign = AdvertisingCampaign.query.get(campaign_id)
        if not campaign:
            return jsonify({"error": "Campaign not found"}), 404

        # Get ratings with user info
        ratings = (
            db.session.query(CampaignRating, User.username)
            .join(User, CampaignRating.user_id == User.id)
            .filter(CampaignRating.campaign_id == campaign_id)
            .order_by(CampaignRating.created_at.desc())
            .limit(50)
            .all()
        )

        ratings_data = [
            {
                "user_id": rating.user_id,
                "username": username,
                "rating": rating.rating,
                "comment": rating.comment,
                "created_at": rating.created_at.isoformat() if rating.created_at else None,
            }
            for rating, username in ratings
        ]

        # Calculate statistics
        avg_rating = db.session.query(func.avg(CampaignRating.rating)).filter_by(
            campaign_id=campaign_id
        ).scalar() or 0.0

        total_ratings = db.session.query(func.count(CampaignRating.id)).filter_by(
            campaign_id=campaign_id
        ).scalar() or 0

        return jsonify({
            "campaign_id": campaign_id,
            "ratings": ratings_data,
            "average_rating": round(avg_rating, 2),
            "total_ratings": total_ratings
        }), 200

    except Exception as e:
        logger.error(f"Error getting campaign ratings: {str(e)}")
        return jsonify({"error": "Failed to get campaign ratings"}), 500


@ad_interactions_bp.route('/limit-status')
@login_required
def advertising_limit_status():
    """Get user's daily ad viewing limit status."""
    try:
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)

        daily_views = AdvertisingView.query.filter(
            AdvertisingView.user_id == current_user.id,
            AdvertisingView.timestamp >= today_start,
            AdvertisingView.timestamp < today_end
        ).count()

        return jsonify({
            "daily_views": daily_views,
            "daily_limit": 3,  # AD_DAILY_CLAIM_LIMIT
            "remaining_views": max(0, 3 - daily_views),
            "limit_reached": daily_views >= 3
        }), 200

    except Exception as e:
        logger.error(f"Error getting limit status: {str(e)}")
        return jsonify({"error": "Failed to get limit status"}), 500


def register_ad_interaction_routes(app):
    """Register ad interaction routes with the Flask app."""
    app.register_blueprint(ad_interactions_bp, url_prefix='/advertising')
