"""
Membership Routes
Handles membership tier management, upgrades, and resource delivery.
"""

from datetime import datetime
from decimal import Decimal
import logging
from math import isfinite

from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user

from extensions import db
from blockchain_models import (
    User,
    Track,
    TIER_ORDER,
    TIER_REQUIREMENTS,
    TIER_ICONS,
    attempt_membership_upgrade,
    deliver_resources,
)

try:
    from blockchain_models import evaluate_membership_upgrade as _evaluate_membership_upgrade
except ImportError:
    _evaluate_membership_upgrade = None
from routes.tier.tier_functions import normalize_tier_name
from utils.logging import log_track_event
from application.legacy_routing import legacy_url_for
from routes.helpers.mobile_web import mobile_template

# Create blueprint
membership_bp = Blueprint('membership', __name__)

logger = logging.getLogger(__name__)


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False


def _template_format_helpers():
    try:
        from routes.helpers.helpers_complete import (
            format_balance_template,
            format_unit_template,
            get_unit_display_name_template,
            get_unit_symbol_template,
        )

        return {
            "format_unit_template": format_unit_template,
            "get_unit_display_name_template": get_unit_display_name_template,
            "get_unit_symbol_template": get_unit_symbol_template,
            "format_balance_template": format_balance_template,
        }
    except Exception:
        def _plain(value, unit=None, show_symbol=True):
            return value

        def _plain_name(unit):
            return str(unit or "").upper()

        def _plain_symbol(unit):
            return ""

        return {
            "format_unit_template": _plain,
            "get_unit_display_name_template": _plain_name,
            "get_unit_symbol_template": _plain_symbol,
            "format_balance_template": _plain,
        }


def _membership_redirect():
    try:
        return redirect(url_for('membership.membership_page'))
    except Exception:
        return redirect('/membership/')


# Upload limits per tier
UPLOAD_LIMITS = {
    "iron": 5,
    "bronze": 9,
    "silver": 18,
    "gold": 35,
    "platinum": 71,
    "emerald": 109,
    "diamond": 159,
    "saphir": 231,
    "pearl": 320,
}

# Extend icons for tiers referenced in multipliers but missing from blockchain_models.TIER_ICONS.
MEMBERSHIP_TIER_ICONS = {
    **TIER_ICONS,
    "Pearl": "🦪",
}


def _membership_display_tier(user):
    """Normalize badge for template lookups (TIER_ICONS keys are title-case)."""
    badge = getattr(user, "badge", None)
    if not badge:
        return "Iron"
    raw = str(badge).strip().replace("-User", "")
    tier = normalize_tier_name(raw)
    if tier in MEMBERSHIP_TIER_ICONS:
        return tier
    title = raw.replace("tier_", "").replace("_tier", "").title()
    if title in MEMBERSHIP_TIER_ICONS:
        return title
    if title in TIER_ORDER:
        return title
    return "Iron"


def _coerce_float(value, default=0.0) -> float:
    if value is None:
        return float(default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _safe_evaluate_membership_upgrade(user):
    """Evaluate upgrade paths; never break page render if helper is missing or DB stats are odd."""
    if _evaluate_membership_upgrade is None:
        logger.warning(
            "evaluate_membership_upgrade unavailable on blockchain_models for user %s",
            getattr(user, "id", None),
        )
        return None
    try:
        return _evaluate_membership_upgrade(user)
    except Exception:
        logger.exception(
            "evaluate_membership_upgrade failed for user %s",
            getattr(user, "id", None),
        )
        return None


def _sync_membership_stats(user):
    """Refresh counters used by upgrade eligibility before POST actions."""
    try:
        live = collect_membership_stats(user.id)
    except Exception:
        logger.exception("collect_membership_stats failed for user %s", getattr(user, "id", None))
        live = {
            "interactions": int(getattr(user, "total_sent_interactions", 0) or 0),
            "playtime_given": float(getattr(user, "user_total_given_playtime", 0) or 0),
            "playtime_received": float(getattr(user, "user_total_received_playtime", 0) or 0),
            "playtime": float(getattr(user, "total_playtime_combined", 0) or 0),
            "uploads": int(getattr(user, "total_uploads", 0) or 0),
        }

    given_f = _coerce_float(live["playtime_given"])
    received_f = _coerce_float(live["playtime_received"])
    combined = _coerce_float(live["playtime"])

    user.total_sent_interactions = int(live["interactions"])
    user.user_total_given_playtime = given_f
    user.user_total_received_playtime = received_f
    user.total_playtime_given = given_f
    user.total_playtime_received = received_f
    user.total_uploads = int(live["uploads"])
    user.mccc_delivered = _coerce_float(user.mccc_delivered)
    user.fuel_delivered = _coerce_float(user.fuel_delivered)
    user.gas_delivered = _coerce_float(user.gas_delivered)
    user.money_delivered = _coerce_float(user.money_delivered)
    user._total_playtime_combined = combined
    return given_f, received_f, combined


def _load_user_tracks(user):
    try:
        return (
            Track.query.filter_by(user_id=user.id)
            .filter(Track.is_deleted == False)
            .all()
        )
    except Exception:
        logger.exception("Membership track query failed for user %s", getattr(user, "id", None))
        try:
            return Track.query.filter_by(user_id=user.id).all()
        except Exception:
            return []


def _upload_quota(user):
    """Base tier allowance plus purchased Batch Upload Pass credits."""
    try:
        from economics.entitlements import upload_quota_snapshot

        return upload_quota_snapshot(user, session=db.session)
    except Exception:
        logger.exception("upload quota lookup failed for user %s", getattr(user, "id", None))
        tier = _membership_display_tier(user).lower()
        limit = UPLOAD_LIMITS.get(tier, 5)
        uploads = len(_load_user_tracks(user))
        cap = max(0, limit - 1)
        return {
            "base": limit,
            "active_credits": 0,
            "consumed_credits": 0,
            "purchased_credits": 0,
            "purchased_credits_owned": 0,
            "purchased_credits_cap": cap,
            "remaining_purchasable_credits": cap,
            "total": limit,
            "used": uploads,
            "remaining": limit - uploads,
        }


def _safe_remaining_uploads(user):
    return _upload_quota(user)["remaining"]


def collect_membership_stats(user_id):
    """Return membership counters from canonical user and track rows."""
    user = db.session.get(User, user_id)
    if user is None:
        return {"interactions": 0, "playtime_given": 0.0, "playtime_received": 0.0, "playtime": 0.0, "uploads": 0}
    playtime_given = _coerce_float(getattr(user, "user_total_given_playtime", 0))
    playtime_received = _coerce_float(getattr(user, "user_total_received_playtime", 0))
    combined = _coerce_float(
        getattr(user, "total_playtime_combined", playtime_given + playtime_received),
        playtime_given + playtime_received,
    )
    uploads = Track.query.filter_by(user_id=user_id).filter(Track.is_deleted == False).count()
    return {
        "interactions": int(getattr(user, "total_sent_interactions", 0) or 0),
        "playtime_given": playtime_given,
        "playtime_received": playtime_received,
        "playtime": combined,
        "uploads": int(uploads or 0),
    }


@membership_bp.route('/', methods=['GET', 'POST'])
@membership_bp.route('', methods=['GET', 'POST'])
@login_required
def membership_page():
    """Main membership page with tier information and upgrade options."""
    try:
        return _render_membership_page()
    except Exception as exc:
        db.session.rollback()
        logger.exception("Membership page failed for user %s", getattr(current_user, "id", None))
        flash(f"❌ Membership page failed: {exc}", "error")
        return _render_membership_fallback(str(exc))


@membership_bp.route('/upgrade-instantly', methods=['GET', 'POST'])
@login_required
def upgrade_instantly_route():
    """Fast-track link to membership upgrade section."""
    return redirect(url_for('membership.membership_page') + '#upgrade')


def _render_membership_fallback(error_message):
    display_tier = _membership_display_tier(current_user)
    return render_template(
        mobile_template('membership.html', 'mobile/membership.html'),
        title="MusicChain - Membership",
        current_user=current_user,
        display_tier=display_tier,
        TIER_ORDER=TIER_ORDER,
        TIER_REQUIREMENTS=TIER_REQUIREMENTS,
        TIER_ICONS=MEMBERSHIP_TIER_ICONS,
        remaining_uploads=_safe_remaining_uploads(current_user),
        UPLOAD_LIMITS=UPLOAD_LIMITS,
        total_playtime_given=float(getattr(current_user, "total_playtime_given", 0) or 0),
        total_playtime_received=float(getattr(current_user, "total_playtime_received", 0) or 0),
        total_playtime_combined=float(getattr(current_user, "_total_playtime_combined", 0) or 0),
        next_tier=None,
        next_playtime_goal=None,
        playtime_progress=0.0,
        tracks=_load_user_tracks(current_user),
        upgrade_check=None,
        membership_error=error_message,
        **_template_format_helpers(),
    )


def _render_membership_page():
    title = "MusicChain - Membership"

    if request.method == 'POST':
        action = request.form.get('action')
        try:
            log_track_event(
                "membership.action.request",
                user_id=current_user.id,
                action=action,
                payload={k: v for k, v in request.form.items() if k != 'csrf_token'}
            )

            if action == 'deliver_resource':
                return handle_resource_delivery()
            if action == 'attempt_upgrade':
                message = attempt_membership_upgrade(current_user._get_current_object())
                flash(message)
        except Exception as exc:
            db.session.rollback()
            logger.exception("Membership POST failed for user %s action=%s", current_user.id, action)
            flash(f"❌ Membership action failed: {exc}", "error")

        return _membership_redirect()

    tracks = _load_user_tracks(current_user)
    total_given, total_received, total_combined = _sync_membership_stats(current_user)
    upload_quota = _upload_quota(current_user)
    remaining_uploads = upload_quota["remaining"]

    current_tier = _membership_display_tier(current_user)
    next_tier_index = TIER_ORDER.index(current_tier) + 1 if current_tier in TIER_ORDER else 1
    next_tier = TIER_ORDER[next_tier_index] if next_tier_index < len(TIER_ORDER) else None

    if next_tier:
        next_playtime_goal = TIER_REQUIREMENTS[next_tier][0]['playtime']
        playtime_progress = round((total_combined / next_playtime_goal) * 100, 2) if next_playtime_goal else 100.0
    else:
        next_playtime_goal = None
        playtime_progress = 100.0

    upgrade_check = _safe_evaluate_membership_upgrade(current_user)

    vault_storage = {"base_gb": 2, "purchased_gb": 0, "total_gb": 2}
    vault_limits = {}
    try:
        from economics.entitlements import VAULT_STORAGE_LIMITS_GB, vault_storage_snapshot

        vault_storage = vault_storage_snapshot(current_user.id, current_tier)
        vault_limits = VAULT_STORAGE_LIMITS_GB
    except Exception as exc:
        logger.warning("Membership vault storage lookup failed: %s", exc)

    try:
        from routes.helpers.system_alerts import notify_membership_upgrade_hint_if_needed

        if notify_membership_upgrade_hint_if_needed(db.session, current_user):
            safe_commit(db.session)
    except Exception:
        db.session.rollback()

    return render_template(
        mobile_template('membership.html', 'mobile/membership.html'),
        title=title,
        current_user=current_user,
        display_tier=current_tier,
        TIER_ORDER=TIER_ORDER,
        TIER_REQUIREMENTS=TIER_REQUIREMENTS,
        TIER_ICONS=MEMBERSHIP_TIER_ICONS,
        remaining_uploads=remaining_uploads,
        upload_quota=upload_quota,
        UPLOAD_LIMITS=UPLOAD_LIMITS,
        total_playtime_given=total_given,
        total_playtime_received=total_received,
        total_playtime_combined=total_combined,
        next_tier=next_tier,
        next_playtime_goal=next_playtime_goal,
        playtime_progress=playtime_progress,
        tracks=tracks,
        upgrade_check=upgrade_check,
        vault_storage=vault_storage,
        vault_limits=vault_limits,
        **_template_format_helpers(),
    )


@membership_bp.route('/api/tier-info', methods=['GET'])
@membership_bp.route('/api/status', methods=['GET'])
@login_required
def get_tier_info():
    """Get current user's tier information, balances, and upgrade progress."""
    try:
        current_tier = _membership_display_tier(current_user)
        total_given, total_received, total_combined = _sync_membership_stats(current_user)
        live_stats = collect_membership_stats(current_user.id)

        next_tier_index = TIER_ORDER.index(current_tier) + 1 if current_tier in TIER_ORDER else 1
        next_tier = TIER_ORDER[next_tier_index] if next_tier_index < len(TIER_ORDER) else None

        next_tier_info = None
        if next_tier:
            next_playtime_goal = TIER_REQUIREMENTS[next_tier][0]['playtime']
            next_tier_info = {
                'name': next_tier,
                'playtime_goal': next_playtime_goal,
                'progress_percentage': round((total_combined / next_playtime_goal) * 100, 2) if next_playtime_goal else 100.0,
                'current_playtime': total_combined,
                'remaining_playtime': max(0, next_playtime_goal - total_combined)
            }

        current_tier_benefits = TIER_REQUIREMENTS.get(current_tier, [{}])[0] if current_tier in TIER_REQUIREMENTS else {}
        upload_quota = _upload_quota(current_user)
        remaining_uploads = upload_quota["remaining"]
        upload_limit = upload_quota["total"]
        current_uploads = upload_quota["used"]
        upgrade_check = _safe_evaluate_membership_upgrade(current_user)

        vault_storage = {"base_gb": 2, "purchased_gb": 0, "total_gb": 2}
        vault_limits = {}
        try:
            from economics.entitlements import VAULT_STORAGE_LIMITS_GB, vault_storage_snapshot

            vault_storage = vault_storage_snapshot(current_user.id, current_tier)
            vault_limits = VAULT_STORAGE_LIMITS_GB
        except Exception as exc:
            logger.warning("Membership API vault storage lookup failed: %s", exc)

        payload = {
            'current_tier': current_tier,
            'current_tier_benefits': current_tier_benefits,
            'total_playtime_given': total_given,
            'total_playtime_received': total_received,
            'total_playtime_combined': total_combined,
            'total_interactions': int(live_stats.get("interactions", 0) or current_user.total_sent_interactions or 0),
            'next_tier': next_tier_info,
            'tier_order': TIER_ORDER,
            'tier_icons': MEMBERSHIP_TIER_ICONS,
            'tier_requirements': TIER_REQUIREMENTS,
            'remaining_uploads': remaining_uploads,
            'upload_limits': UPLOAD_LIMITS,
            'upload_status': {
                'current_uploads': current_uploads,
                'upload_limit': upload_limit,
                'base_upload_limit': upload_quota["base"],
                'purchased_upload_credits': upload_quota["purchased_credits"],
                'purchased_upload_credits_cap': upload_quota["purchased_credits_cap"],
                'remaining_purchasable_upload_credits': upload_quota["remaining_purchasable_credits"],
                'active_upload_credits': upload_quota["active_credits"],
                'consumed_upload_credits': upload_quota["consumed_credits"],
                'remaining_uploads': remaining_uploads,
                'usage_percentage': round((current_uploads / upload_limit) * 100, 2) if upload_limit > 0 else 100.0,
            },
            'fairplay_ratio': float(getattr(current_user, 'fairplay_ratio', None) or 1.0),
            'balances': {
                'mccc': float(current_user.mccc_balance or 0),
                'fuel': float(current_user.fuel_balance or 0),
                'gas': float(current_user.gas_balance or 0),
                'money': float(current_user.money_balance or 0),
                'pinteraction': int(current_user.pinteraction_balance or 0),
                'tinteraction': int(current_user.tinteraction_balance or 0),
            },
            'delivered': {
                'mccc': float(current_user.mccc_delivered or 0),
                'fuel': float(current_user.fuel_delivered or 0),
                'gas': float(current_user.gas_delivered or 0),
                'money': float(current_user.money_delivered or 0),
            },
            'upgrade_check': upgrade_check,
            'vault_storage': vault_storage,
            'vault_limits': vault_limits,
        }
        try:
            from routes.utils.mobile_api import json_with_session
            return json_with_session(payload)
        except Exception:
            return jsonify(payload)

    except Exception as e:
        logger.error(f"Error getting tier info: {str(e)}")
        return jsonify({"error": str(e)}), 500


@membership_bp.route('/api/upgrade-check', methods=['GET'])
@login_required
def check_upgrade_eligibility():
    """Check if user is eligible for tier upgrade."""
    try:
        evaluation = _evaluate_membership_upgrade(current_user)

        return jsonify({
            'upgrade_available': evaluation['eligible'],
            'message': evaluation['message'],
            'current_tier': _membership_display_tier(current_user),
            'check_timestamp': datetime.utcnow().isoformat(),
            'upgrade_check': evaluation,
        })

    except Exception as e:
        logger.error(f"Error checking upgrade eligibility: {str(e)}")
        return jsonify({"error": str(e)}), 500


@membership_bp.route('/api/deliver-resources', methods=['POST'])
@login_required
def deliver_resources_api():
    """API endpoint for resource delivery."""
    try:
        payload = request.get_json(silent=True) or {}
        mccc_str = str(payload.get('mccc', '')).strip()
        fuel_str = str(payload.get('fuel', '')).strip()
        gas_str = str(payload.get('gas', '')).strip()
        money_str = str(payload.get('money', '')).strip()

        if not mccc_str or not fuel_str or not gas_str:
            return jsonify({
                "success": False,
                "error": "Please enter values for all resources before submitting."
            }), 400

        try:
            mccc = float(mccc_str)
            fuel = float(fuel_str)
            gas = float(gas_str)
            money = float(money_str) if money_str else 0.0
        except ValueError:
            return jsonify({
                "success": False,
                "error": "Invalid input. Please enter numeric values only."
            }), 400

        if not all(isfinite(value) and value >= 0 for value in (mccc, fuel, gas, money)):
            return jsonify({"success": False, "error": "Enter finite, non-negative resource amounts."}), 400

        from musicchain.security.reward_guard import lock_user_row

        locked_user = lock_user_row(db.session, current_user.id) or current_user

        pia = int(locked_user.pinteraction_balance or 0)
        tia = int(locked_user.tinteraction_balance or 0)
        if pia < 3 or tia < 3:
            return jsonify({
                "success": False,
                "error": "Need at least 3 PIA and 3 TIA to deliver resources."
            }), 400

        mccc_bal = float(locked_user.mccc_balance or 0)
        fuel_bal = float(locked_user.fuel_balance or 0)
        gas_bal = float(locked_user.gas_balance or 0)
        money_bal = float(locked_user.money_balance or 0)

        if mccc_bal >= mccc and fuel_bal >= fuel and gas_bal >= gas and money_bal >= money:
            locked_user.pinteraction_balance = pia - 3
            locked_user.tinteraction_balance = tia - 3
            locked_user.mccc_balance = mccc_bal - mccc
            locked_user.fuel_balance = fuel_bal - fuel
            locked_user.gas_balance = gas_bal - gas
            locked_user.money_balance = Decimal(str(money_bal - money))

            deliver_resources(locked_user, mccc, fuel, gas, money)

            log_track_event(
                "membership.resource.delivery.success",
                user_id=current_user.id,
                mccc=mccc,
                fuel=fuel,
                gas=gas,
                money=money
            )

            return jsonify({
                "success": True,
                "message": "Resources delivered to MusicChain! PIA's & TIA's each -3 reduced!",
                "delivered_resources": {
                    "mccc": mccc,
                    "fuel": fuel,
                    "gas": gas,
                    "money": money
                },
                "interaction_costs": {
                    "pia_reduced": 3,
                    "tia_reduced": 3
                }
            })

        return jsonify({
            "success": False,
            "error": "Not enough balance to deliver the resources!"
        }), 400

    except Exception as e:
        db.session.rollback()
        logger.exception("Error delivering resources via API")
        log_track_event(
            "membership.resource.delivery.error",
            user_id=current_user.id,
            error=str(e)
        )
        return jsonify({
            "success": False,
            "error": "Failed to deliver resources. Please try again."
        }), 500


@membership_bp.route('/api/tier-requirements', methods=['GET'])
@login_required
def get_all_tier_requirements():
    """Get all tier requirements for reference."""
    try:
        return jsonify({
            "tier_requirements": TIER_REQUIREMENTS,
            "tier_order": TIER_ORDER,
            "tier_icons": TIER_ICONS,
            "upload_limits": UPLOAD_LIMITS
        })

    except Exception as e:
        logger.error(f"Error getting tier requirements: {str(e)}")
        return jsonify({"error": str(e)}), 500


@membership_bp.route('/api/upload-status', methods=['GET'])
@login_required
def get_upload_status():
    """Get user's current upload status and limits."""
    try:
        upload_quota = _upload_quota(current_user)
        current_tier = _membership_display_tier(current_user)
        upload_limit = upload_quota["total"]
        user_tracks = upload_quota["used"]

        return jsonify({
            "current_tier": current_tier,
            "upload_limit": upload_limit,
            "base_upload_limit": upload_quota["base"],
            "purchased_upload_credits": upload_quota["purchased_credits"],
            "purchased_upload_credits_cap": upload_quota["purchased_credits_cap"],
            "remaining_purchasable_upload_credits": upload_quota["remaining_purchasable_credits"],
            "active_upload_credits": upload_quota["active_credits"],
            "consumed_upload_credits": upload_quota["consumed_credits"],
            "current_uploads": user_tracks,
            "remaining_uploads": upload_quota["remaining"],
            "upload_usage_percentage": round((user_tracks / upload_limit) * 100, 2) if upload_limit > 0 else 100
        })

    except Exception as e:
        logger.error(f"Error getting upload status: {str(e)}")
        return jsonify({"error": str(e)}), 500


def handle_resource_delivery():
    """Handle resource delivery from POST request."""
    mccc_str = request.form.get('mccc', '').strip()
    fuel_str = request.form.get('fuel', '').strip()
    gas_str = request.form.get('gas', '').strip()
    money_str = request.form.get('money', '').strip()

    if not mccc_str or not fuel_str or not gas_str:
        flash("❌ Please enter values for McCC, FUEL, and GAS before submitting.", "error")
        return _membership_redirect()

    try:
        mccc = float(mccc_str)
        fuel = float(fuel_str)
        gas = float(gas_str)
        money = float(money_str) if money_str else 0.0
    except ValueError:
        flash("❌ Invalid input. Please enter numeric values only.", "error")
        return _membership_redirect()

    if not all(isfinite(value) and value >= 0 for value in (mccc, fuel, gas, money)):
        flash("Enter finite, non-negative resource amounts.", "error")
        return _membership_redirect()

    from musicchain.security.reward_guard import lock_musicchain_treasury, lock_user_row

    actor = lock_user_row(db.session, current_user.id)
    if not actor:
        flash("❌ User not found.", "error")
        return _membership_redirect()
    lock_musicchain_treasury(db.session)

    pia = int(actor.pinteraction_balance or 0)
    tia = int(actor.tinteraction_balance or 0)
    if pia < 3 or tia < 3:
        flash("❌ Need at least 3 PIA and 3 TIA to deliver resources.", "error")
        return _membership_redirect()

    mccc_bal = float(actor.mccc_balance or 0)
    fuel_bal = float(actor.fuel_balance or 0)
    gas_bal = float(actor.gas_balance or 0)
    money_bal = float(actor.money_balance or 0)

    if mccc_bal >= mccc and fuel_bal >= fuel and gas_bal >= gas and money_bal >= money:
        actor.pinteraction_balance = pia - 3
        actor.tinteraction_balance = tia - 3
        actor.mccc_balance = mccc_bal - mccc
        actor.fuel_balance = fuel_bal - fuel
        actor.gas_balance = gas_bal - gas
        actor.money_balance = Decimal(str(money_bal - money))

        deliver_resources(actor, mccc, fuel, gas, money)
        flash("✅ Resources delivered to MusicChain! PIA's & TIA's each -3 reduced!", "success")

        log_track_event(
            "membership.resource.delivery.success",
            user_id=current_user.id,
            mccc=mccc,
            fuel=fuel,
            gas=gas,
            money=money
        )
    else:
        flash("❌ Not enough balance to deliver the resources!", "error")
        log_track_event(
            "membership.resource.delivery.insufficient",
            user_id=current_user.id,
            mccc=mccc,
            fuel=fuel,
            gas=gas,
            money=money,
            mccc_balance=mccc_bal,
            fuel_balance=fuel_bal,
            gas_balance=gas_bal,
            money_balance=money_bal
        )

    return _membership_redirect()


from routes.helpers.user_badges import (
    get_user_badge_and_role,
    get_user_eventchain_badges,
    render_user_badges,
)


@membership_bp.app_context_processor
def inject_user_badges_helper():
    return {
        "render_user_badges": render_user_badges,
        "get_user_eventchain_badges": get_user_eventchain_badges,
    }


def register_membership_routes(app):
    """Register membership routes with the Flask app."""
    if membership_bp.name not in app.blueprints:
        app.register_blueprint(membership_bp, url_prefix='/membership')

    app.jinja_env.globals['get_user_badge_icon'] = get_user_badge_icon
    app.jinja_env.globals['render_user_badges'] = render_user_badges
    app.jinja_env.globals['get_user_eventchain_badges'] = get_user_eventchain_badges


def get_user_badge_icon(user):
    if not user:
        return ""
    tier = _membership_display_tier(user)
    icon = MEMBERSHIP_TIER_ICONS.get(tier, "")
    if not icon:
        return ""
    return f"<span class='badge {tier.lower()}'>{tier} {icon}</span>"
