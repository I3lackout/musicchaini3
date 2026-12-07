"""
Shop Routes
Handles shop visits, bundle purchases, and premium feature purchases.
"""

from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime
import decimal
import logging
import json

from extensions import db
from blockchain_models import User, UserPurchase, ShopPurchase, TransactionModel
from routes.helpers.helpers_complete import log_track_event
from routes.shop.shop_blockchain import record_shop_blockchain
from routes.shop.shop_bundles import SHOP_BUNDLES


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False


BURN_RATE = 0.02

# Create blueprint
shop_bp = Blueprint('shop', __name__)

logger = logging.getLogger(__name__)

@shop_bp.route("/", methods=["GET"])
@login_required
def shop():
    """Main shop page with bundle listings."""
    title = "MusicChain - Shop"
    
    # Get user data for display
    user = current_user
    user_status = get_user_status(user)
    user_data = get_user_shop_data(user)
    
    # Calculate bundle statistics
    bundles = SHOP_BUNDLES

    return render_template(
        'shop.html',
        title=title,
        user=user,
        user_status=user_status,
        bundles=bundles,
        decimal=decimal,
        user_data=user_data,
    )


@shop_bp.route("/buy", methods=["POST"])
@login_required
def buy_bundle():
    """Purchase a shop bundle (form bundle_name or mobile JSON tier+resource)."""
    user = current_user
    bundle_name = request.form.get("bundle_name")
    if request.is_json:
        from routes.shop.shop_mobile import resolve_mobile_shop_bundle

        data = request.get_json(silent=True) or {}
        tier = data.get("tier")
        resource = data.get("resource")
        if tier is not None and resource:
            bundle = resolve_mobile_shop_bundle(tier, resource)
            if not bundle:
                return jsonify(error="Invalid shop selection."), 400
            bundle_name = bundle["name"]
    return _respond_bundle_purchase(user, bundle_name)


def _respond_bundle_purchase(user, bundle_name):
    user_id = user.id
    log_track_event("shop.purchase.request", user_id=user_id, bundle=bundle_name)

    if not bundle_name:
        log_track_event("shop.purchase.error", user_id=user_id, bundle=bundle_name, reason="missing_bundle")
        return jsonify(error="No bundle specified."), 400

    bundle = next((b for b in SHOP_BUNDLES if b["name"] == bundle_name), None)
    if not bundle:
        log_track_event("shop.purchase.error", user_id=user_id, bundle=bundle_name, reason="bundle_not_found")
        return jsonify(error="Bundle not found."), 404

    if user.money_balance < bundle["price"]:
        flash("⚠️ Not enough Money on your Balance to buy this Bundle!", "warning")
        log_track_event(
            "shop.purchase.error",
            user_id=user_id,
            bundle=bundle_name,
            reason="insufficient_balance",
            balance=float(user.money_balance or 0),
            price=float(bundle["price"]),
        )
        return jsonify(error="Insufficient balance."), 403

    try:
        price = decimal.Decimal(str(bundle["price"]))

        user.money_balance = decimal.Decimal(str(user.money_balance or 0)) - price
        user.mccc_balance = (user.mccc_balance or 0) + bundle.get("mccc_balance", 0)
        user.fuel_balance = (user.fuel_balance or 0) + bundle.get("fuel_balance", 0)
        user.gas_balance = (user.gas_balance or 0) + bundle.get("gas_balance", 0)
        user.tinteraction_balance = (user.tinteraction_balance or 0) + bundle["tinteractions"]
        user.pinteraction_balance = (user.pinteraction_balance or 0) + bundle["pinteractions"]

        purchase = UserPurchase(
            user_id=user_id,
            bundle_name=bundle_name,
            amount=price,
            balance_type="Purchase",
        )
        db.session.add(purchase)

        tx = TransactionModel(
            from_user=None,
            to_user=user_id,
            track_id=None,
            amount=float(price),
            tx_type="shop",
            user_id=user_id,
            data=json.dumps(
                {
                    "FUEL": bundle.get("fuel_balance", 0),
                    "GAS": bundle.get("gas_balance", 0),
                    "McCC": bundle.get("mccc_balance", 0),
                    "TIA": bundle["tinteractions"],
                    "PIA": bundle["pinteractions"],
                    "emoji": "🛒",
                    "bundle_name": bundle_name,
                }
            ),
            timestamp=datetime.utcnow(),
        )
        record_shop_blockchain(tx, creator_user_id=user_id, bundle=bundle, bundle_name=bundle_name)

        if not safe_commit(db.session):
            raise RuntimeError("Failed to commit shop purchase to database")

        flash(f"Shop bundle '{bundle_name}' purchased successfully!", "success")
        log_track_event(
            "shop.purchase.success",
            user_id=user_id,
            bundle=bundle_name,
            price=bundle["price"],
            resources_received={
                "mccc": bundle.get("mccc_balance", 0),
                "fuel": bundle.get("fuel_balance", 0),
                "gas": bundle.get("gas_balance", 0),
                "tinteractions": bundle["tinteractions"],
                "pinteractions": bundle["pinteractions"],
            },
        )

        from routes.utils.mobile_api import is_mobile_api_request, json_with_session

        payload = {
            "success": True,
            "message": f"Bundle '{bundle_name}' purchased successfully!",
            "bundle_name": bundle_name,
            "balances": get_user_shop_data(user),
        }
        if is_mobile_api_request():
            return json_with_session(payload)
        return jsonify(payload)

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error processing shop purchase: {str(e)}")
        log_track_event(
            "shop.purchase.error",
            user_id=user_id,
            bundle=bundle_name,
            reason="processing_error",
            error=str(e),
        )
        return jsonify(error="Failed to process purchase. Please try again."), 500


@shop_bp.route("/api/mobile", methods=["GET"])
@login_required
def get_shop_mobile():
    """Mobile shop pricelist — McCC tiers + conversion rates."""
    try:
        from routes.shop.shop_mobile import build_mobile_shop_catalog

        catalog = build_mobile_shop_catalog()
        balances = get_user_shop_data(current_user)
        recent_purchases = (
            db.session.query(UserPurchase)
            .filter(UserPurchase.user_id == current_user.id)
            .order_by(UserPurchase.created_at.desc())
            .limit(8)
            .all()
        )
        from routes.utils.mobile_api import is_mobile_api_request, json_with_session

        payload = {
            "success": True,
            "catalog": catalog,
            "balances": balances,
            "recent_purchases": [
                {
                    "bundle_name": p.bundle_name,
                    "amount": float(p.amount or 0),
                    "timestamp": p.created_at.isoformat() if p.created_at else None,
                }
                for p in recent_purchases
            ],
        }
        if is_mobile_api_request():
            return json_with_session(payload)
        return jsonify(payload)
    except Exception as e:
        logger.error(f"Error in get_shop_mobile: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@shop_bp.route("/api/bundles", methods=["GET"])
@login_required
def get_shop_bundles():
    """Get available shop bundles."""
    try:
        # Get user's current balances for recommendations
        user_balances = {
            "money": float(current_user.money_balance or 0),
            "mccc": float(current_user.mccc_balance or 0),
            "fuel": float(current_user.fuel_balance or 0),
            "gas": float(current_user.gas_balance or 0),
            "tinteractions": current_user.tinteraction_balance or 0,
            "pinteractions": current_user.pinteraction_balance or 0
        }
        
        # Filter bundles user can afford
        affordable_bundles = [b for b in SHOP_BUNDLES if b['price'] <= user_balances["money"]]
        
        # Get user's purchase history
        recent_purchases = db.session.query(UserPurchase).filter(
            UserPurchase.user_id == current_user.id
        ).order_by(UserPurchase.created_at.desc()).limit(10).all()
        
        return jsonify({
            "bundles": SHOP_BUNDLES,
            "affordable_bundles": affordable_bundles,
            "user_balances": user_balances,
            "recent_purchases": [
                {
                    "bundle_name": p.bundle_name,
                    "amount": float(p.amount or 0),
                    "balance_type": p.balance_type,
                    "timestamp": p.created_at.isoformat() if p.created_at else None
                }
                for p in recent_purchases
            ],
            "total_purchases": db.session.query(func.count(UserPurchase.id)).filter(
                UserPurchase.user_id == current_user.id
            ).scalar() or 0
        })
        
    except Exception as e:
        logger.error(f"Error getting shop bundles: {str(e)}")
        return jsonify({"error": str(e)}), 500


@shop_bp.route("/api/purchase-history", methods=["GET"])
@login_required
def get_purchase_history():
    """Get user's purchase history."""
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        # Query purchases with pagination
        purchases_query = db.session.query(UserPurchase).filter(
            UserPurchase.user_id == current_user.id
        ).order_by(UserPurchase.created_at.desc())
        
        total_purchases = purchases_query.count()
        purchases = purchases_query.offset((page - 1) * per_page).limit(per_page).all()
        
        # Calculate statistics
        total_spent = db.session.query(func.sum(UserPurchase.amount)).filter(
            UserPurchase.user_id == current_user.id
        ).scalar() or 0
        
        # Group by bundle type
        bundle_stats = db.session.query(
            UserPurchase.bundle_name,
            func.count(UserPurchase.id).label('count'),
            func.sum(UserPurchase.amount).label('total_spent')
        ).filter(
            UserPurchase.user_id == current_user.id
        ).group_by(UserPurchase.bundle_name).all()
        
        return jsonify({
            "purchases": [
                {
                    "id": p.id,
                    "bundle_name": p.bundle_name,
                    "amount": float(p.amount or 0),
                    "balance_type": p.balance_type,
                    "timestamp": p.created_at.isoformat() if p.created_at else None
                }
                for p in purchases
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total_purchases,
                "pages": (total_purchases + per_page - 1) // per_page
            },
            "statistics": {
                "total_spent": float(total_spent),
                "total_purchases": total_purchases,
                "average_purchase": float(total_spent / total_purchases) if total_purchases > 0 else 0
            },
            "bundle_statistics": [
                {
                    "bundle_name": stat.bundle_name,
                    "count": stat.count,
                    "total_spent": float(stat.total_spent or 0)
                }
                for stat in bundle_stats
            ]
        })
        
    except Exception as e:
        logger.error(f"Error getting purchase history: {str(e)}")
        return jsonify({"error": str(e)}), 500


@shop_bp.route("/api/recommendations", methods=["GET"])
@login_required
def get_shop_recommendations():
    """Get personalized shop recommendations based on user's current balances and usage patterns."""
    try:
        user_balances = {
            "money": float(current_user.money_balance or 0),
            "mccc": float(current_user.mccc_balance or 0),
            "fuel": float(current_user.fuel_balance or 0),
            "gas": float(current_user.gas_balance or 0),
            "tinteractions": current_user.tinteraction_balance or 0,
            "pinteractions": current_user.pinteraction_balance or 0
        }
        
        # Get affordable bundles
        affordable_bundles = [b for b in SHOP_BUNDLES if b['price'] <= user_balances["money"]]
        
        # Calculate recommendations based on lowest resources
        recommendations = []
        
        # Find resources that are running low
        low_resources = []
        if user_balances["mccc"] < 5:
            low_resources.append("mccc")
        if user_balances["fuel"] < 10:
            low_resources.append("fuel")
        if user_balances["gas"] < 20:
            low_resources.append("gas")
        if user_balances["tinteractions"] < 10:
            low_resources.append("tinteractions")
        if user_balances["pinteractions"] < 10:
            low_resources.append("pinteractions")
        
        # Recommend bundles that address low resources
        if low_resources:
            for resource in low_resources:
                best_bundles = sorted(
                    [b for b in affordable_bundles if b.get(f"{resource}_balance", 0) > 0],
                    key=lambda x: x.get(f"{resource}_balance", 0),
                    reverse=True
                )[:3]
                recommendations.extend(best_bundles)
        
        # Remove duplicates and limit to top 5
        seen = set()
        unique_recommendations = []
        for bundle in recommendations:
            if bundle['name'] not in seen:
                seen.add(bundle['name'])
                unique_recommendations.append(bundle)
                if len(unique_recommendations) >= 5:
                    break
        
        # If no specific recommendations, suggest best value bundles
        if not unique_recommendations and affordable_bundles:
            # Calculate value ratio (resources per money)
            value_bundles = []
            for bundle in affordable_bundles:
                total_resources = (
                    bundle.get('mccc_balance', 0) +
                    bundle.get('fuel_balance', 0) +
                    bundle.get('gas_balance', 0) +
                    bundle.get('tinteractions', 0) +
                    bundle.get('pinteractions', 0)
                )
                value_ratio = total_resources / bundle['price']
                value_bundles.append({**bundle, "value_ratio": value_ratio})
            
            unique_recommendations = sorted(value_bundles, key=lambda x: x["value_ratio"], reverse=True)[:3]
        
        return jsonify({
            "recommendations": unique_recommendations,
            "low_resources": low_resources,
            "user_balances": user_balances,
            "affordable_count": len(affordable_bundles)
        })
        
    except Exception as e:
        logger.error(f"Error getting shop recommendations: {str(e)}")
        return jsonify({"error": str(e)}), 500


@shop_bp.route("/purchase_premium_feature", methods=['POST'])
@login_required
def purchase_premium_feature():
    """Purchase premium features with McCC."""
    try:
        feature_price_mc = 500  # Example price in McCC

        if current_user.mccc_balance < feature_price_mc:
            return jsonify({"error": "Insufficient McCC balance!"}), 400

        # Burn 2% of the McCC during purchase
        burn_amount = feature_price_mc * BURN_RATE
        mc_after_burn = feature_price_mc - burn_amount

        # Update user's balance after purchase and burn
        current_user.mccc_balance -= feature_price_mc
        current_user.premium_features += 1  # Add premium feature to user profile

        safe_commit(db.session)

        # Log premium feature purchase
        log_track_event("shop.premium_feature.purchase", user_id=current_user.id, 
                       price=feature_price_mc, burn_amount=burn_amount, mc_received=mc_after_burn)

        return jsonify({"success": f"Purchased premium feature for {mc_after_burn} McCC!"})

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error purchasing premium feature: {str(e)}")
        return jsonify({"error": "Failed to purchase premium feature"}), 500


# Helper functions
def get_user_status(user):
    """Get user's status information for shop display."""
    return {
        'tier': user.badge or 'Iron',
        'level': getattr(user, 'level', 1),
        'experience': getattr(user, 'experience', 0),
        'premium_features': getattr(user, 'premium_features', 0)
    }


def get_user_shop_data(user):
    """Get user's shop-related data."""
    money = float(user.money_balance or 0)
    return {
        'balance': money,
        'money_balance': money,
        'mccc_balance': float(user.mccc_balance or 0),
        'fuel_balance': float(user.fuel_balance or 0),
        'gas_balance': float(user.gas_balance or 0),
        'tinteraction_balance': user.tinteraction_balance or 0,
        'pinteraction_balance': user.pinteraction_balance or 0,
        'total_purchases': db.session.query(func.count(UserPurchase.id)).filter(
            UserPurchase.user_id == user.id
        ).scalar() or 0
    }


def register_shop_routes(app):
    """Register shop routes with the Flask app."""
    if shop_bp.name in app.blueprints:
        return
    app.register_blueprint(shop_bp, url_prefix='/shop')
