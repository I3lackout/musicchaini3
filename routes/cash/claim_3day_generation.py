"""
Cash Claim & 3-Day Generation Routes
Handles daily cash claims and 3-day generation rewards with tier multipliers.
"""

from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone
import logging

from datetime_utils import utc_now_naive, naive_utc, berlin_day_bounds_naive, today_berlin
import json
import hashlib
import math

from extensions import db
from blockchain_models import (
    User,
    BlockModel,
    TransactionModel,
    MusicChainLog,
    Track,
    UserListening,
)
from routes.helpers.helpers_complete import log_track_event, ensure_musicchain_user as _ensure_musicchain_user
from routes.helpers.blockchain_helpers import get_previous_hash_from_chain


def _claim_system_user():
    """Resolve treasury user for reward txs (prefer legacy Isystem3, then MusicChain, then id=1)."""
    for username in ("Isystem3", "MusicChain"):
        user = db.session.query(User).filter_by(username=username).first()
        if user:
            return user
    user = _ensure_musicchain_user()
    if user:
        return user
    return db.session.get(User, 1)

try:
    from utils.decorators import csrf_exempt
except ImportError:
    def csrf_exempt(f):
        return f


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False


CLAIM_COOLDOWN = timedelta(hours=24)
GENERATION_INTERVAL = timedelta(days=3)

# Create blueprint
cash_claim_bp = Blueprint('cash_claim', __name__)

logger = logging.getLogger(__name__)

# Tier multipliers for cash claims
TIER_MULTIPLIERS = {
    "Iron":     (1.0, 1.0, 1.0, 1.0, 1.0),
    "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
    "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
    "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
    "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
    "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
    "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
    "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
    "Pearl":    (6.1, 6.5, 6.5, 6.3, 25.0),
}

# Base rewards for cash claims
DAILY_REWARDS_BASE = {
    "mccc_balance": 0.01,
    "pinteraction_balance": 2,
    "tinteraction_balance": 2,
    "fuel_balance": 0.02,
    "gas_balance": 0.0333,
}

GEN_REWARDS_BASE = {
    "mccc_balance": 0.0431,
    "pinteraction_balance": 4,
    "tinteraction_balance": 6,
    "fuel_balance": 0.03,
    "gas_balance": 0.06,
}

RESOURCE_FIELDS = {
    "McCC": "mccc_balance",
    "PIA": "pinteraction_balance",
    "TIA": "tinteraction_balance",
    "FUEL": "fuel_balance",
    "GAS": "gas_balance",
}


def _wants_json_response():
    """True for fetch/XHR/API clients; form POSTs get redirect + flash."""
    try:
        from routes.utils.mobile_api import is_mobile_api_request
        if is_mobile_api_request():
            return True
    except Exception:
        pass
    if request.is_json:
        return True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = (request.headers.get("Accept") or "").lower()
    if "application/json" in accept and "text/html" not in accept.split(",")[0]:
        return True
    if request.get_json(silent=True) is not None:
        return True
    return False


def _sanitize_json_value(value):
    """Make claim payloads safe for jsonify (Decimal, datetime, numpy, etc.)."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, dict):
        return {str(k): _sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_json_value(v) for v in value]
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            return str(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return str(value)


def _cash_page_url(*, claimed: bool = False) -> str:
    """Resolve cash dashboard URL without raising BuildError, preserving mobile/pwa flags."""
    params = {}
    if claimed:
        params["claimed"] = 1
    if request:
        for arg in ("pwa", "mobile_app", "mobile_web_view"):
            val = request.args.get(arg)
            if not val and request.referrer:
                try:
                    from urllib.parse import urlparse, parse_qs
                    ref_q = parse_qs(urlparse(request.referrer).query)
                    if arg in ref_q and ref_q[arg]:
                        val = ref_q[arg][0]
                except Exception:
                    pass
            if val:
                params[arg] = val
    try:
        return url_for("cash_claim.cash_page", **params)
    except Exception:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        base = "/cash/"
        return f"{base}?{qs}" if qs else base


def _respond_claim(payload, status=200):
    """Return JSON for API clients, or flash + redirect for browser form POST."""
    try:
        safe_payload = _sanitize_json_value(dict(payload or {}))
        if _wants_json_response():
            if safe_payload.get("success"):
                safe_payload["redirect_url"] = _cash_page_url(claimed=True)
            try:
                from routes.utils.mobile_api import is_mobile_api_request, json_with_session

                if is_mobile_api_request():
                    return json_with_session(safe_payload, status)
            except Exception:
                pass
            return jsonify(safe_payload), status

        for msg in safe_payload.get("messages") or []:
            flash(msg, "success" if "🎉" in str(msg) else "info")

        if safe_payload.get("error"):
            flash(safe_payload["error"], "danger")
            return redirect(_cash_page_url())

        if safe_payload.get("success"):
            flash("🎉 Cash claim successful — balances updated!", "success")
            return redirect(_cash_page_url(claimed=True))

        flash("No rewards were available to claim.", "warning")
        return redirect(_cash_page_url())
    except Exception as exc:
        logger.exception("[CashClaim] response render failed: %s", exc)
        if _wants_json_response():
            return jsonify({
                "success": bool((payload or {}).get("success")),
                "error": "Cash claim response failed.",
                "error_type": type(exc).__name__,
                "messages": (payload or {}).get("messages") or [],
            }), 500 if not (payload or {}).get("success") else 200
        from flask import Response
        return Response(
            "<h1>Cash claim</h1><p>Something went wrong. <a href='/cash/'>Back to Cash</a></p>",
            status=200,
            mimetype="text/html",
        )


@cash_claim_bp.route("/", methods=["GET", "POST"])
@login_required
def cash_page():
    """Cash dashboard — daily/3-day claim UI (GET) and freebie transfer (POST)."""
    try:
        return _cash_page_impl()
    except Exception as exc:
        db.session.rollback()
        logger.exception("[CashClaim] cash page failed")
        log_track_event(
            "cash.view.error",
            user_id=getattr(current_user, "id", None),
            error=str(exc),
            error_type=type(exc).__name__,
        )
        flash("Cash page failed to load. Please try again in a moment.", "danger")
        from flask import Response
        try:
            return redirect(url_for("main.index"))
        except Exception:
            return Response(
                "<h1>Cash</h1><p>Temporarily unavailable. <a href='/'>Home</a></p>",
                status=200,
                mimetype="text/html",
            )


def _cash_page_impl():
    """Render /cash/ dashboard (split for safe error boundary)."""
    title = "MusicChain - Cash"
    user = db.session.get(User, current_user.id) or current_user
    now = utc_now_naive()
    messages = []

    tier_name = get_user_tier(user)
    mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS[tier_name]

    daily_rewards = calculate_daily_rewards(mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)
    gen_rewards = calculate_generation_rewards(user, mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)

    daily_mccc = daily_rewards["McCC"]
    daily_pia = daily_rewards["PIA"]
    daily_tia = daily_rewards["TIA"]
    daily_fuel = daily_rewards["FUEL"]
    daily_gas = daily_rewards["GAS"]

    three_day_mccc = gen_rewards["McCC"]
    three_day_pia = gen_rewards["PIA"]
    three_day_tia = gen_rewards["TIA"]
    three_day_fuel = gen_rewards["FUEL"]
    three_day_gas = gen_rewards["GAS"]

    combined_mccc = daily_mccc * 3 + three_day_mccc
    combined_fuel = daily_fuel * 3 + three_day_fuel
    combined_gas = daily_gas * 3 + three_day_gas

    user.amount_mccc_day = daily_mccc
    user.amount_fuel_day = daily_fuel
    user.amount_gas_day = daily_gas
    user.amount_mccc_3_days = three_day_mccc
    user.amount_fuel_3_days = three_day_fuel
    user.amount_gas_3_days = three_day_gas
    user.amount_mccc_combined_3d = combined_mccc
    user.amount_fuel_combined_3d = combined_fuel
    user.amount_gas_combined_3d = combined_gas

    eligible_daily = check_daily_eligibility(user, now)
    eligible_3day = check_generation_eligibility(user, now)

    if eligible_daily:
        messages.append('🎉 <a href="/cash" style="color: inherit; text-decoration: underline; font-weight: bold;" title="Go to Cash & Claim">Daily Claim available now</a>')
    else:
        remaining = get_daily_cooldown(user, now)
        messages.append(f"⏳ Daily Claim available in {int(remaining // 60)} minutes.")

    if eligible_3day:
        messages.append('🎉 <a href="/cash" style="color: inherit; text-decoration: underline; font-weight: bold;" title="Go to Cash & Claim">3-Day Generation available now</a>')
    else:
        remaining = get_generation_cooldown(user, now)
        messages.append(f"⏳ 3-Day Generation available in {int(remaining // 3600)} hours.")

    try:
        from routes.helpers.notification_delivery import (
            PENDING_DISPATCH_KEY,
            dispatch_notification_ids,
        )
        from routes.helpers.notification_schema import ensure_notification_columns
        from routes.helpers.system_alerts import notify_claim_eligible_if_needed

        ensure_notification_columns()
        queued = notify_claim_eligible_if_needed(db.session, user, now)
        pending = list(db.session.info.pop(PENDING_DISPATCH_KEY, []) or [])
        pending_ids: list[int] = []
        for item in pending:
            try:
                pending_ids.append(
                    int(item.id)
                    if hasattr(item, "id") and getattr(item, "id", None)
                    else int(item)
                )
            except Exception:
                continue
        if safe_commit(db.session):
            try:
                if pending_ids:
                    dispatch_notification_ids(pending_ids)
            except Exception:
                logger.debug("cash-page notification dispatch skipped", exc_info=True)
    except Exception:
        logger.warning("claim eligible notification failed", exc_info=True)
        db.session.rollback()

    log_track_event(
        "cash.view",
        user_id=user.id,
        tier=user.badge,
        last_daily=str(getattr(user, "last_daily_claim", None)),
        last_generation=str(getattr(user, "last_generation_time", None)),
        eligible_daily=eligible_daily,
        eligible_3day=eligible_3day,
    )

    if request.method == "POST" and "transfer_freebies" in request.form:
        if user.transfer_freebies():
            flash("🎉 Freebies successfully transferred!", "success")
            log_track_event("cash.transfer_freebies.success", user_id=user.id)
        else:
            log_track_event("cash.transfer_freebies.failed", user_id=user.id)
        return redirect(_cash_page_url())

    given_playtime = (
        db.session.query(func.sum(UserListening.playtime))
        .join(Track)
        .filter(Track.user_id != user.id)
        .scalar()
        or 0
    )
    received_playtime = (
        db.session.query(func.sum(Track.playtime))
        .filter_by(user_id=user.id)
        .scalar()
        or 0
    )

    listening_mccc = round(received_playtime * 0.00000000361, 10)
    listening_fuel = round(received_playtime * 0.0000000045313, 10)
    listening_gas = round(received_playtime * -0.0000000131, 10)
    listened_mccc = round(given_playtime * 0.0000003521316, 10)
    listened_fuel = round(given_playtime * -0.0000007, 10)
    listened_gas = round(given_playtime * 0.0000003, 10)

    user_data = {
        "mccc_balance": user.mccc_balance,
        "itc_balance": user.itc_balance,
        "balance": user.money_balance,
        "pinteraction_balance": user.pinteraction_balance,
        "tinteraction_balance": user.tinteraction_balance,
        "fuel_balance": user.fuel_balance,
        "gas_balance": user.gas_balance,
    }

    for msg in messages:
        flash(msg, "success" if "🎉" in msg else "info")

    user.count_one_day = user.count_one_day or 0
    user.count_three_days = user.count_three_days or 0

    claim_total_mccc = (daily_mccc * user.count_one_day) + (three_day_mccc * user.count_three_days)
    claim_total_fuel = (daily_fuel * user.count_one_day) + (three_day_fuel * user.count_three_days)
    claim_total_gas = (daily_gas * user.count_one_day) + (three_day_gas * user.count_three_days)

    three_day_pia_total_amount = (daily_pia * 3) + three_day_pia
    three_day_tia_total_amount = (daily_tia * 3) + three_day_tia

    cash_overview = {
        "cash_claims": {
            "three_day": {
                "claim_count": user.count_three_days or 0,
                "total_mccc_claims": float(three_day_mccc * (user.count_three_days or 0)),
                "total_fuel_claims": float(three_day_fuel * (user.count_three_days or 0)),
                "total_gas_claims": float(three_day_gas * (user.count_three_days or 0)),
            }
        }
    }

    temporal_thermo = None
    try:
        from musicchain.core.temporal_thermo import active_temporal_thermo_snapshot

        temporal_thermo = active_temporal_thermo_snapshot(user.id, session=db.session, now=now)
    except Exception:
        temporal_thermo = None

    try:
        return render_template(
            "cash.html",
            title=title,
            user=user,
            user_data=user_data,
            cash_overview=cash_overview,
            temporal_thermo=temporal_thermo,
            listening_mccc=listening_mccc,
            listening_fuel=listening_fuel,
            listening_gas=listening_gas,
            listened_mccc=listened_mccc,
            listened_fuel=listened_fuel,
            listened_gas=listened_gas,
            tier=tier_name,
            three_day_pia_total_amount=three_day_pia_total_amount,
            three_day_tia_total_amount=three_day_tia_total_amount,
            daily_mccc=daily_mccc,
            three_day_mccc=three_day_mccc,
            daily_pia=daily_pia,
            daily_tia=daily_tia,
            three_day_pia=three_day_pia,
            three_day_tia=three_day_tia,
            daily_fuel=daily_fuel,
            daily_gas=daily_gas,
            three_day_fuel=three_day_fuel,
            three_day_gas=three_day_gas,
            three_day_combined_mccc=combined_mccc,
            three_day_combined_fuel=combined_fuel,
            three_day_combined_gas=combined_gas,
            claim_total_mccc=claim_total_mccc,
            claim_total_fuel=claim_total_fuel,
            claim_total_gas=claim_total_gas,
            eligible_daily=eligible_daily,
            eligible_3day=eligible_3day,
        )
    except Exception as tmpl_exc:
        logger.exception("[CashClaim] cash.html render failed: %s", tmpl_exc)
        raise RuntimeError(f"cash template render failed: {tmpl_exc}") from tmpl_exc


@cash_claim_bp.route("/claim", methods=["POST"])
@login_required
@csrf_exempt
def cash_claim():
    """Main cash claim endpoint for daily and 3-day generation rewards."""
    try:
        return _cash_claim_impl()
    except Exception as exc:
        db.session.rollback()
        logger.exception("[CashClaim] Unhandled claim failure")
        log_track_event(
            "cash.claim.error",
            user_id=getattr(current_user, "id", None),
            stage="unhandled",
            error=str(exc),
            error_type=type(exc).__name__,
        )
        return _respond_claim({
            "success": False,
            "error": "Cash claim failed unexpectedly. Please try again or contact support.",
            "error_type": type(exc).__name__,
        }, status=500)


def _cash_claim_impl():
    from musicchain.security.reward_guard import lock_user_row
    from musicchain.core.temporal_thermo import _resolve_default_gov_scalar

    # Resolve optional schema-backed governance before locking/mutating the claim.
    # No schema checks or DDL may run after monetary writes begin.
    thermo_gov_scalar = _resolve_default_gov_scalar(db.session)
    user = lock_user_row(db.session, current_user.id) or db.session.get(User, current_user.id) or current_user
    now = utc_now_naive()

    try:
        from musicchain.core.privileged_membrane import enter_privileged_mutation

        enter_privileged_mutation(
            "interaction.claim",
            actor_user_id=int(user.id),
            subject_user_id=int(user.id),
            payload={"source": "cash_claim"},
        )
    except PermissionError as exc:
        return _respond_claim({
            "success": False,
            "messages": [str(exc)],
            "cooldowns": {},
            "totals": {},
        })
    except Exception:
        pass

    messages = []
    reward_txs = []

    # Get user tier and multipliers
    tier_name = get_user_tier(user)
    mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS[tier_name]

    # Calculate rewards
    daily_rewards_calc = calculate_daily_rewards(mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)
    gen_rewards_calc = calculate_generation_rewards(user, mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)

    # Check eligibility
    daily_claimed = check_daily_eligibility(user, now)
    gen_claimed = check_generation_eligibility(user, now)

    # Log claim request
    log_track_event(
        "cash.claim.request",
        user_id=user.id,
        tier=tier_name,
        daily_eligible=daily_claimed,
        generation_eligible=gen_claimed,
        last_daily=str(getattr(user, "last_daily_claim", None)),
        last_generation=str(getattr(user, "last_generation_time", None)),
    )

    # Calculate totals for UI
    totals = {
        res: float((daily_rewards_calc[res] if daily_claimed else 0) +
                   (gen_rewards_calc[res] if gen_claimed else 0))
        for res in RESOURCE_FIELDS.keys()
    }

    # If nothing to claim, return messages
    if not (daily_claimed or gen_claimed):
        messages.extend(get_cooldown_messages(user, now))
        return _respond_claim({
            "success": False,
            "messages": messages,
            "cooldowns": get_cooldown_info(user, now),
            "totals": totals
        })

    # Capture prior claim timestamps before apply_* mutates them (ignore default signup timestamps when count == 0)
    prev_last_daily_for_thermo = (
        getattr(user, "last_daily_claim", None) if int(getattr(user, "count_one_day", 0) or 0) > 0 else None
    )
    prev_last_gen_for_thermo = (
        getattr(user, "last_generation_time", None) if int(getattr(user, "count_three_days", 0) or 0) > 0 else None
    )

    # Main transactional section — keep post-commit work outside rollback scope
    try:
        block_model = create_claim_block(
            user, daily_claimed, gen_claimed, tier_name, daily_rewards_calc, gen_rewards_calc, totals
        )

        if daily_claimed:
            apply_daily_rewards(user, daily_rewards_calc, reward_txs, block_model.id, tier_name)
            messages.append("🎉 Daily Claim successful!")
        else:
            remaining = get_daily_cooldown(user, now)
            messages.append(f"⏳ Daily Claim available in {int(remaining // 60)} minutes.")

        if gen_claimed:
            apply_generation_rewards(user, gen_rewards_calc, reward_txs, block_model.id, tier_name)
            messages.append("🎉 3-Day Generation successful!")
        else:
            remaining = get_generation_cooldown(user, now)
            messages.append(f"⏳ 3-Day Generation available in {int(remaining // 3600)} hours.")

        db.session.add_all(reward_txs)
        db.session.add(user)
        db.session.flush()

        try:
            create_claim_subblock_and_log(
                user, block_model, daily_claimed, gen_claimed, tier_name, daily_rewards_calc, gen_rewards_calc
            )
        except Exception as sub_exc:
            logger.warning("[CashClaim] Subblock/log skipped: %s", sub_exc)

        # Rewards, eligibility timestamps and ThermoBoost windows commit together.
        # Activation failure must roll back the entire claim, making retries safe.
        from musicchain.core.temporal_thermo import record_claim_temporal_thermo

        temporal_thermo_payload = record_claim_temporal_thermo(
            db.session,
            int(user.id),
            daily_claimed=bool(daily_claimed),
            gen_claimed=bool(gen_claimed),
            prev_last_daily=prev_last_daily_for_thermo,
            prev_last_gen=prev_last_gen_for_thermo,
            now=now,
            gov_scalar=thermo_gov_scalar,
        )

        if not safe_commit(db.session):
            raise RuntimeError("Database commit failed for cash claim")

    except Exception as e:
        db.session.rollback()
        logger.error(f"[CashClaim] Error type: {type(e).__name__}")
        logger.error(f"[CashClaim] Error repr: {e}")
        logger.exception("[CashClaim] Claim transaction failed")

        log_track_event(
            "cash.claim.error",
            user_id=user.id,
            stage="blockchain",
            error=str(e),
            error_type=type(e).__name__,
        )

        return _respond_claim({
            "success": False,
            "messages": [],
            "error": "Failed to commit blockchain rewards. Please try again.",
            "error_type": type(e).__name__,
        }, status=500)

    # Rewards are committed — failures below must not report a failed claim
    try:
        _emit_claim_layer_event_post_commit(
            user,
            block_model,
            daily_claimed,
            gen_claimed,
            daily_rewards_calc,
            gen_rewards_calc,
        )
    except Exception as layer_exc:
        logger.warning("[CashClaim] Post-commit layer emit skipped: %s", layer_exc)

    try:
        from musicchain.core.trust_block_emitters import emit_cash_claim

        emit_cash_claim(int(user.id))
    except Exception:
        pass

    try:
        process_claim_pipeline(block_model)
    except Exception as pipe_exc:
        logger.warning("[CashClaim] Post-commit pipeline failed: %s", pipe_exc)

    log_track_event(
        "cash.claim.success",
        user_id=user.id,
        daily_awarded=daily_claimed,
        generation_awarded=gen_claimed,
        totals=totals,
        messages=messages,
        block_id=str(block_model.id),
    )

    try:
        db.session.refresh(user)
    except Exception:
        pass

    try:
        from blockchain_models import Notification
        now_dt = _claim_now(now)
        daily_rem = check_daily_eligibility(user, now_dt)
        gen_rem = check_generation_eligibility(user, now_dt)
        if not daily_rem:
            Notification.query.filter(
                Notification.user_id == user.id,
                Notification.notif_type == "claim_eligible",
                Notification.group_key == f"claim_daily_{user.id}",
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        if not gen_rem:
            Notification.query.filter(
                Notification.user_id == user.id,
                Notification.notif_type == "claim_eligible",
                Notification.group_key == f"claim_gen_{user.id}",
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        if not daily_rem and not gen_rem:
            Notification.query.filter(
                Notification.user_id == user.id,
                Notification.notif_type == "claim_eligible",
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        safe_commit(db.session)
    except Exception as cleanup_err:
        logger.debug("[CashClaim] Post-claim notification cleanup error: %s", cleanup_err)

    if temporal_thermo_payload and temporal_thermo_payload.get("active"):
        messages.append(
            f"🌡️ Temporal ThermoBoost active for 310m (+{temporal_thermo_payload['active_combined_boost_pct']:.2f}% • {temporal_thermo_payload['band_label']})!"
        )

    return _respond_claim({
        "success": True,
        "messages": messages,
        "rewards_applied": {
            "daily": daily_claimed,
            "generation": gen_claimed,
        },
        "totals": totals,
        "tier": tier_name,
        "block_id": int(block_model.id),
        "balances": _user_balance_snapshot(user),
        "cooldowns": get_cooldown_info(user, now),
        "temporal_thermo": temporal_thermo_payload,
    })


@cash_claim_bp.route("/api/daily", methods=["GET"])
@login_required
def get_daily_cash_claims():
    """Get daily cash claim statistics."""
    try:
        today_start, today_end = berlin_day_bounds_naive()
        
        # Get today's claims
        today_claims = db.session.query(BlockModel).filter(
            BlockModel.creator_id == current_user.id,
            BlockModel.timestamp >= today_start,
            BlockModel.timestamp < today_end,
            BlockModel.block_type.in_(['daily', 'daily_and_generation'])
        ).all()
        
        # Calculate totals
        total_fuel = 0.0
        total_gas = 0.0
        total_mccc = 0.0
        
        for claim in today_claims:
            try:
                data = json.loads(claim.data or '{}')
                rewards = data.get('rewards', {})
                daily_rewards = rewards.get('daily', {})
                
                total_fuel += daily_rewards.get('FUEL', 0)
                total_gas += daily_rewards.get('GAS', 0)
                total_mccc += daily_rewards.get('McCC', 0)
            except:
                continue
        
        from routes.utils.mobile_api import json_with_session

        return json_with_session({
            "date": today_berlin().isoformat(),
            "claims_count": len(today_claims),
            "total_fuel": round(total_fuel, 6),
            "total_gas": round(total_gas, 6),
            "total_mccc": round(total_mccc, 6),
            "total_resources": round(total_fuel + total_gas + total_mccc, 6)
        })
        
    except Exception as e:
        logger.error(f"Error in get_daily_cash_claims: {e}")
        return jsonify({"error": str(e)}), 500


@cash_claim_bp.route("/api/scoreboard", methods=["GET"])
@login_required
def get_cash_claim_scoreboard():
    """Get cash claim data for scoreboard integration."""
    try:
        # Get user's claim history
        user_claims = db.session.query(BlockModel).filter(
            BlockModel.creator_id == current_user.id,
            BlockModel.block_type.in_(['daily', 'generation', 'daily_and_generation'])
        ).order_by(BlockModel.timestamp.desc()).limit(30).all()
        
        # Calculate statistics
        daily_count = len([c for c in user_claims if 'daily' in c.block_type])
        generation_count = len([c for c in user_claims if 'generation' in c.block_type])
        
        # Calculate total rewards
        total_rewards = {"FUEL": 0.0, "GAS": 0.0, "McCC": 0.0}
        
        for claim in user_claims:
            try:
                data = json.loads(claim.data or '{}')
                rewards = data.get('rewards', {})
                total = rewards.get('total', {})
                
                total_rewards["FUEL"] += total.get('FUEL', 0)
                total_rewards["GAS"] += total.get('GAS', 0)
                total_rewards["McCC"] += total.get('McCC', 0)
            except:
                continue
        
        # Get eligibility status
        now = utc_now_naive()
        daily_eligible = check_daily_eligibility(current_user, now)
        generation_eligible = check_generation_eligibility(current_user, now)
        
        return jsonify({
            "user_stats": {
                "total_claims": len(user_claims),
                "daily_claims": daily_count,
                "generation_claims": generation_count,
                "total_rewards": {
                    "fuel": round(total_rewards["FUEL"], 6),
                    "gas": round(total_rewards["GAS"], 6),
                    "mccc": round(total_rewards["McCC"], 6),
                    "total": round(sum(total_rewards.values()), 6)
                }
            },
            "eligibility": {
                "daily_eligible": daily_eligible,
                "generation_eligible": generation_eligible,
                "daily_cooldown": get_daily_cooldown(current_user, now),
                "generation_cooldown": get_generation_cooldown(current_user, now)
            },
            "recent_claims": [
                {
                    "id": claim.id,
                    "timestamp": claim.timestamp.isoformat(),
                    "block_type": claim.block_type,
                    "tier": json.loads(claim.data or '{}').get('tier', 'Unknown')
                }
                for claim in user_claims[:10]
            ]
        })
        
    except Exception as e:
        logger.error(f"Error in get_cash_claim_scoreboard: {e}")
        return jsonify({"error": str(e)}), 500


def _has_freebies(user):
    """True when the user has signup freebies ready to transfer."""
    from musicchain.users.economic_node import needs_freebie_tutorial

    return needs_freebie_tutorial(user)


def _freebie_snapshot(user):
    return {
        "free_mccc": float(getattr(user, "free_mccc", 0) or 0),
        "free_fuel": float(getattr(user, "free_fuel", 0) or 0),
        "free_gas": float(getattr(user, "free_gas", 0) or 0),
        "free_pinteractions": int(getattr(user, "free_pinteractions", 0) or 0),
        "free_tinteractions": int(getattr(user, "free_tinteractions", 0) or 0),
    }


def _user_balance_snapshot(user):
    return {
        "mccc": float(getattr(user, "mccc_balance", 0) or 0),
        "fuel": float(getattr(user, "fuel_balance", 0) or 0),
        "gas": float(getattr(user, "gas_balance", 0) or 0),
        "pinteraction": float(getattr(user, "pinteraction_balance", 0) or 0),
        "tinteraction": float(getattr(user, "tinteraction_balance", 0) or 0),
        "itc": float(getattr(user, "itc_balance", 0) or 0),
        "money": float(getattr(user, "money_balance", 0) or 0),
    }


@cash_claim_bp.route("/api/freebie-tutorial", methods=["GET"])
@login_required
def freebie_tutorial_status():
    """Lightweight eligibility check for desktop/mobile freebie walkthrough."""
    try:
        user = db.session.get(User, current_user.id) or current_user
        show = _has_freebies(user)
        from routes.utils.mobile_api import json_with_session

        return json_with_session({
            "show_tutorial": show,
            "freebies_available": show,
            "freebies": _freebie_snapshot(user),
        })
    except Exception as exc:
        logger.exception("[CashClaim] freebie tutorial status failed: %s", exc)
        return jsonify({"show_tutorial": False, "freebies_available": False}), 500


@cash_claim_bp.route("/api/transfer-freebies", methods=["POST"])
@login_required
@csrf_exempt
def transfer_freebies_api():
    """Transfer signup freebies into spendable balances (mobile JSON)."""
    try:
        from musicchain.security.reward_guard import lock_user_row

        user = lock_user_row(db.session, current_user.id) or db.session.get(User, current_user.id) or current_user
        if not _has_freebies(user):
            from routes.utils.mobile_api import json_with_session

            return json_with_session({
                "success": False,
                "error": "No freebies available to transfer.",
                "freebies_available": False,
                "freebies": _freebie_snapshot(user),
            }, status=400)

        if user.transfer_freebies():
            db.session.refresh(user)
            log_track_event("cash.transfer_freebies.success", user_id=user.id)
            from routes.utils.mobile_api import json_with_session

            return json_with_session({
                "success": True,
                "message": "Freebies successfully transferred!",
                "freebies_available": False,
                "freebies": _freebie_snapshot(user),
                "balances": _user_balance_snapshot(user),
            })

        log_track_event("cash.transfer_freebies.failed", user_id=user.id)
        from routes.utils.mobile_api import json_with_session

        return json_with_session({
            "success": False,
            "error": "Freebie transfer failed. Please try again.",
            "freebies_available": _has_freebies(user),
            "freebies": _freebie_snapshot(user),
        }, status=400)
    except Exception as exc:
        db.session.rollback()
        logger.exception("[CashClaim] Freebie transfer failed")
        return jsonify({
            "success": False,
            "error": "Freebie transfer failed unexpectedly.",
            "error_type": type(exc).__name__,
        }), 500


@cash_claim_bp.route("/api/generation-status", methods=["GET"])
@login_required
def get_generation_status():
    """Get daily + 3-day generation claim status and statistics."""
    try:
        now = utc_now_naive()
        user = db.session.get(User, current_user.id) or current_user

        daily_eligible = check_daily_eligibility(user, now)
        generation_eligible = check_generation_eligibility(user, now)
        daily_cooldown = get_daily_cooldown(user, now)
        cooldown = get_generation_cooldown(user, now)

        generation_claims = (
            db.session.query(BlockModel)
            .filter(
                BlockModel.creator_id == user.id,
                BlockModel.block_type.in_(["generation", "daily_and_generation"]),
            )
            .order_by(BlockModel.timestamp.desc())
            .limit(10)
            .all()
        )

        total_generations = len(generation_claims)
        total_mccc = 0.0
        recent_generations = []

        for claim in generation_claims:
            try:
                data = json.loads(claim.data or "{}")
                rewards = data.get("rewards", {})
                gen_rewards = rewards.get("generation", {})
                total_mccc += float(gen_rewards.get("McCC", 0) or 0)
            except Exception:
                data = {}
                gen_rewards = {}

            if len(recent_generations) < 5:
                recent_generations.append({
                    "id": int(claim.id),
                    "timestamp": claim.timestamp.isoformat() if claim.timestamp else None,
                    "tier": data.get("tier", "Unknown"),
                    "mccc_reward": float(gen_rewards.get("McCC", 0) or 0),
                })

        last_gen = getattr(user, "last_generation_time", None)
        last_daily = getattr(user, "last_daily_claim", None)

        temporal_thermo = None
        try:
            from musicchain.core.temporal_thermo import active_temporal_thermo_snapshot

            temporal_thermo = active_temporal_thermo_snapshot(user.id, session=db.session, now=now)
        except Exception:
            temporal_thermo = None

        from routes.utils.mobile_api import json_with_session

        return json_with_session({
            "eligible": generation_eligible,
            "daily_eligible": daily_eligible,
            "generation_eligible": generation_eligible,
            "can_claim": daily_eligible or generation_eligible,
            "generation_ready": generation_eligible,
            "cooldown_hours": int(cooldown // 3600),
            "cooldown_minutes": int((cooldown % 3600) // 60),
            "daily_cooldown_hours": int(daily_cooldown // 3600),
            "daily_cooldown_minutes": int((daily_cooldown % 3600) // 60),
            "daily_cooldown_seconds": math.ceil(daily_cooldown),
            "generation_cooldown_hours": int(cooldown // 3600),
            "generation_cooldown_minutes": int((cooldown % 3600) // 60),
            "generation_cooldown_seconds": math.ceil(cooldown),
            "freebies_available": _has_freebies(user),
            "freebies": _freebie_snapshot(user),
            "total_generations": total_generations,
            "total_mccc_earned": round(total_mccc, 6),
            "last_generation": last_gen.isoformat() if last_gen else None,
            "last_daily_claim": last_daily.isoformat() if last_daily else None,
            "recent_generations": recent_generations,
            "temporal_thermo": temporal_thermo,
        })

    except Exception as e:
        logger.exception("Error in get_generation_status: %s", e)
        return jsonify({"success": False, "error": str(e), "error_type": type(e).__name__}), 500


# Helper functions
def get_user_tier(user):
    """Get user's tier with fallback to Iron."""
    VALID_TIERS = {"Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"}
    tier_name = (user.badge or "").replace("-User", "")
    return tier_name if tier_name in VALID_TIERS else "Iron"


def calculate_daily_rewards(mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult):
    """Calculate daily rewards with multipliers."""
    return {
        "McCC": DAILY_REWARDS_BASE["mccc_balance"] * mccc_mult,
        "PIA": DAILY_REWARDS_BASE["pinteraction_balance"] * pia_mult,
        "TIA": DAILY_REWARDS_BASE["tinteraction_balance"] * tia_mult,
        "FUEL": DAILY_REWARDS_BASE["fuel_balance"] * fuel_mult,
        "GAS": DAILY_REWARDS_BASE["gas_balance"] * gas_mult,
    }


def calculate_generation_rewards(user, mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult):
    """Calculate generation rewards with multipliers and stacking."""
    base_gen_mccc = GEN_REWARDS_BASE["mccc_balance"] * mccc_mult
    try:
        stacked = user.apply_holding_stacks(base=float(base_gen_mccc))
        three_day_gen_mccc = stacked if stacked is not None else float(base_gen_mccc)
    except Exception:
        three_day_gen_mccc = float(base_gen_mccc)
    
    return {
        "McCC": three_day_gen_mccc,
        "PIA": GEN_REWARDS_BASE["pinteraction_balance"] * pia_mult,
        "TIA": GEN_REWARDS_BASE["tinteraction_balance"] * tia_mult,
        "FUEL": GEN_REWARDS_BASE["fuel_balance"] * fuel_mult,
        "GAS": GEN_REWARDS_BASE["gas_balance"] * gas_mult,
    }


def _claim_now(now=None):
    """Current UTC time as naive datetime (legacy DB columns)."""
    return naive_utc(now) or utc_now_naive()


def _last_daily_claim(user):
    return naive_utc(user.last_daily_claim) or datetime.min


def _last_generation_time(user):
    return naive_utc(user.last_generation_time) or datetime.min


def check_daily_eligibility(user, now):
    """Check if user is eligible for daily claim."""
    last = _last_daily_claim(user)
    if last == datetime.min:
        return True
    now_dt = _claim_now(now)
    delta = now_dt - last
    if delta >= CLAIM_COOLDOWN:
        return True
    # Cooldown drift protection: allow claim if >= 20 hours have passed,
    # or if a new Berlin calendar day has started and at least 4 hours passed.
    if delta >= timedelta(hours=20):
        return True
    try:
        from datetime_utils import to_berlin
        if to_berlin(now_dt).date() > to_berlin(last).date() and delta >= timedelta(hours=4):
            return True
    except Exception:
        pass
    return False


def check_generation_eligibility(user, now):
    """Check if user is eligible for generation claim."""
    return (_claim_now(now) - _last_generation_time(user)) >= GENERATION_INTERVAL


def get_daily_cooldown(user, now):
    """Get remaining daily cooldown in seconds."""
    if check_daily_eligibility(user, now):
        return 0
    last = naive_utc(user.last_daily_claim)
    if last:
        target = last + timedelta(hours=20)
        now_dt = _claim_now(now)
        rem = (target - now_dt).total_seconds()
        return max(rem, 0)
    return 0


def get_generation_cooldown(user, now):
    """Get remaining generation cooldown in seconds."""
    last = naive_utc(user.last_generation_time)
    if last:
        return max((last + GENERATION_INTERVAL - _claim_now(now)).total_seconds(), 0)
    return 0


def get_cooldown_messages(user, now):
    """Get cooldown messages for UI."""
    messages = []
    now = _claim_now(now)

    last_daily = naive_utc(user.last_daily_claim)
    if last_daily:
        remaining = max((last_daily + CLAIM_COOLDOWN - now).total_seconds(), 0)
        messages.append(f"⏳ Daily Claim available in {int(remaining // 60)} minutes.")
    else:
        messages.append("🎉 Daily Claim available now.")

    last_gen = naive_utc(user.last_generation_time)
    if last_gen:
        remaining = max((last_gen + GENERATION_INTERVAL - now).total_seconds(), 0)
        messages.append(f"⏳ 3-Day Generation available in {int(remaining // 3600)} hours.")
    else:
        messages.append("🎉 3-Day Generation available now.")
    
    return messages


def get_cooldown_info(user, now):
    """Get detailed cooldown information."""
    return {
        "daily_cooldown_seconds": get_daily_cooldown(user, now),
        "generation_cooldown_seconds": get_generation_cooldown(user, now),
        "daily_available": check_daily_eligibility(user, now),
        "generation_available": check_generation_eligibility(user, now)
    }


def _get_blockchain():
    """Return the app blockchain instance, creating one if missing."""
    from flask import current_app

    blockchain = getattr(current_app, "blockchain", None)
    if blockchain is not None:
        return blockchain

    from blockchain_instance import get_blockchain

    blockchain = get_blockchain()
    current_app.blockchain = blockchain
    return blockchain


def _fast_claim_proof(previous_hash: str, block_index: int, block_type: str) -> str:
    """Deterministic proof for reward blocks — no PoW mining in the HTTP path."""
    seed = f"{previous_hash}|{block_index}|{block_type}|{utc_now_naive().isoformat()}"
    return hashlib.sha256(seed.encode()).hexdigest()[:16]


def _claim_economics_snapshot(user, daily_claimed, gen_claimed, tier_name, totals, effective_at):
    """Capture claim economics and same-claim tier scenarios in the claim block."""
    resource_keys = {"McCC": "mccc", "FUEL": "fuel", "GAS": "gas"}
    actual = {key: float(totals.get(label, 0) or 0) for label, key in resource_keys.items()}
    scenarios = {}
    for candidate_tier, multipliers in TIER_MULTIPLIERS.items():
        mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = multipliers
        candidate_daily = calculate_daily_rewards(mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)
        original_badge = getattr(user, "badge", None)
        try:
            user.badge = candidate_tier
            candidate_generation = calculate_generation_rewards(user, mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult)
        finally:
            user.badge = original_badge
        projected = {key: 0.0 for key in resource_keys.values()}
        if daily_claimed:
            for label, key in resource_keys.items():
                projected[key] += float(candidate_daily.get(label, 0) or 0)
        if gen_claimed:
            for label, key in resource_keys.items():
                projected[key] += float(candidate_generation.get(label, 0) or 0)
        scenarios[candidate_tier] = projected

    iron = scenarios.get("Iron", {key: 0.0 for key in resource_keys.values()})
    return {
        "snapshot_version": 1,
        "calculation_version": "cash-claims-tier-multipliers-v1",
        "effective_at": effective_at.isoformat(),
        "membership_at_event": tier_name,
        "claim_types": [kind for kind, claimed in (("daily", daily_claimed), ("generation", gen_claimed)) if claimed],
        "actual": actual,
        "iron_baseline": iron,
        "delta_vs_iron": {key: actual[key] - iron[key] for key in actual},
        "same_claim_tier_scenarios": scenarios,
        "scenario_definition": "The same eligible claim types and event-time holding stack are modeled under each tier. Projections are not actual earnings.",
    }


def _latest_claim_block_row():
    """Latest block row; row lock is best-effort (skipped when unsupported)."""
    query = db.session.query(BlockModel).order_by(BlockModel.index.desc())
    try:
        return query.with_for_update().first()
    except Exception as lock_exc:
        logger.warning("[CashClaim] with_for_update skipped: %s", lock_exc)
        return query.first()


def create_claim_block(user, daily_claimed, gen_claimed, tier_name, daily_rewards, gen_rewards, totals):
    """Create blockchain block for claim."""
    now = utc_now_naive()
    blockchain = _get_blockchain()
    
    block_type = (
        "daily_and_generation" if daily_claimed and gen_claimed
        else "daily" if daily_claimed else "generation"
    )
    economics_snapshot = _claim_economics_snapshot(user, daily_claimed, gen_claimed, tier_name, totals, now)
    
    block_data = {
        "user_id": user.id,
        "block_type": block_type,
        "timestamp": now.isoformat(),
        "tier": tier_name,
        "rewards": {
            "daily": {k: float(v) for k, v in daily_rewards.items()} if daily_claimed else {},
            "generation": {k: float(v) for k, v in gen_rewards.items()} if gen_claimed else {},
            "total": totals,
        },
        "membership_economics_snapshot": economics_snapshot,
    }
    
    # Create block with retry logic
    for attempt in range(3):
        try:
            latest_db_block = _latest_claim_block_row()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1

            if latest_db_block and latest_db_block.hash:
                previous_hash = latest_db_block.hash
            else:
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except (ValueError, TypeError):
                    previous_hash = "0"

            proof = _fast_claim_proof(previous_hash, new_index, block_type)
            
            block_model = BlockModel(
                index=new_index,
                timestamp=now,
                previous_hash=previous_hash,
                proof=str(proof),
                block_type=block_type,
                creator_id=user.id,
                data=json.dumps(block_data),
            )
            
            block_string = (
                f"{block_model.index}|{block_model.previous_hash}|{block_model.timestamp.isoformat()}|"
                f"{block_model.proof}|{block_model.data or ''}"
            )
            block_model.hash = hashlib.sha256(block_string.encode()).hexdigest()
            
            db.session.add(block_model)
            db.session.flush()
            return block_model
            
        except IntegrityError:
            db.session.rollback()
            if attempt == 2:
                raise
        except Exception as e:
            db.session.rollback()
            if attempt == 2:
                raise e

    raise RuntimeError("Failed to create claim block after retries")


def apply_daily_rewards(user, rewards, reward_txs, block_id, tier_name):
    """Apply daily rewards to user and create transactions."""
    now = utc_now_naive()
    user.count_one_day = (user.count_one_day or 0) + 1
    user.last_daily_claim = now
    
    system_user = _claim_system_user()
    if not system_user:
        raise RuntimeError("System user unavailable for reward transactions")
    
    for res, amt in rewards.items():
        field_name = RESOURCE_FIELDS[res]
        old_val = float(getattr(user, field_name) or 0)
        setattr(user, field_name, old_val + float(amt))
        
        reward_txs.append(
            TransactionModel(
                from_user=system_user.id,
                to_user=user.id,
                track_id=None,
                amount=float(amt),
                tx_type=f"reward_daily_{res.lower()}",
                user_id=user.id,
                block_id=block_id,
                data=json.dumps({"source": "daily", "resource": res, "tier": tier_name, "from_user_display": "Isystem3"}),
                timestamp=now,
            )
        )


def apply_generation_rewards(user, rewards, reward_txs, block_id, tier_name):
    """Apply generation rewards to user and create transactions."""
    now = utc_now_naive()
    user.count_three_days = (user.count_three_days or 0) + 1
    user.last_generation_time = now
    
    system_user = _claim_system_user()
    if not system_user:
        raise RuntimeError("System user unavailable for reward transactions")
    
    for res, amt in rewards.items():
        field_name = RESOURCE_FIELDS[res]
        old_val = float(getattr(user, field_name) or 0)
        setattr(user, field_name, old_val + float(amt))
        
        reward_txs.append(
            TransactionModel(
                from_user=system_user.id,
                to_user=user.id,
                track_id=None,
                amount=float(amt),
                tx_type=f"reward_generation_{res.lower()}",
                user_id=user.id,
                block_id=block_id,
                data=json.dumps({"source": "generation", "resource": res, "tier": tier_name, "from_user_display": "Isystem3"}),
                timestamp=now,
            )
        )


def create_claim_subblock_and_log(user, block_model, daily_claimed, gen_claimed, tier_name, daily_rewards, gen_rewards):
    """Create I3 subblock and musicchain log for claim."""
    now = utc_now_naive()
    
    total_mccc = float(
        (daily_rewards.get("McCC", 0) if daily_claimed else 0) +
        (gen_rewards.get("McCC", 0) if gen_claimed else 0)
    )
    total_fuel = (
        (daily_rewards.get("FUEL", 0) if daily_claimed else 0) +
        (gen_rewards.get("FUEL", 0) if gen_claimed else 0)
    )
    total_gas = (
        (daily_rewards.get("GAS", 0) if daily_claimed else 0) +
        (gen_rewards.get("GAS", 0) if gen_claimed else 0)
    )
    
    if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
        try:
            from i3_blockchain_pipeline import I3SubBlock
        except ImportError:
            I3SubBlock = None

        if I3SubBlock is not None:
            i3_subblock = I3SubBlock(
                pentablock_id=block_model.id,
                mc_used=float(total_mccc),
                fuel_used=float(total_fuel),
                gas_used=float(total_gas),
                meta={
                    "interaction_type": "cash_claim",
                    "user_id": user.id,
                    "tier": tier_name,
                    "daily_claimed": daily_claimed,
                    "generation_claimed": gen_claimed,
                    "timestamp": now.isoformat(),
                    "source": "cash/claim",
                },
            )
            db.session.add(i3_subblock)

        musicchain_log = MusicChainLog(
            user_id=user.id,
            track_id=None,
            fuel_delta=float(total_fuel),
            gas_delta=float(total_gas),
            mccc_delta=float(total_mccc),
            itc_delta=0.0,
            reason=("claim_reward_both" if (daily_claimed and gen_claimed)
                    else "claim_reward_daily" if daily_claimed
                    else "claim_reward_generation"),
            timestamp=now,
        )
        db.session.add(musicchain_log)
        return True
    
    return False


def _emit_claim_layer_event_post_commit(
    user,
    block_model,
    daily_claimed,
    gen_claimed,
    daily_rewards,
    gen_rewards,
):
    """Append settlement-layer event after claim commit (best-effort)."""
    total_mccc = float(
        (daily_rewards.get("McCC", 0) if daily_claimed else 0) +
        (gen_rewards.get("McCC", 0) if gen_claimed else 0)
    )
    total_fuel = float(
        (daily_rewards.get("FUEL", 0) if daily_claimed else 0) +
        (gen_rewards.get("FUEL", 0) if gen_claimed else 0)
    )
    total_gas = float(
        (daily_rewards.get("GAS", 0) if daily_claimed else 0) +
        (gen_rewards.get("GAS", 0) if gen_claimed else 0)
    )
    if not (total_mccc or total_fuel or total_gas):
        return False

    reason = (
        "claim_reward_both" if (daily_claimed and gen_claimed)
        else "claim_reward_daily" if daily_claimed
        else "claim_reward_generation"
    )
    now = utc_now_naive()
    committed_at = now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now

    from musicchain.economics.event_store import emit_claim_layer_event

    emitted = emit_claim_layer_event(
        db.session,
        user_id=int(user.id),
        block_id=int(block_model.id),
        fuel_delta=total_fuel,
        gas_delta=total_gas,
        mccc_delta=total_mccc,
        reason=reason,
        daily_claimed=bool(daily_claimed),
        generation_claimed=bool(gen_claimed),
        committed_at=committed_at,
    )
    if emitted:
        safe_commit(db.session)
    return emitted


def process_claim_pipeline(block_model):
    """Process post-claim pipeline."""
    try:
        from i3_blockchain_pipeline import process_mined_pentablock
        process_mined_pentablock(block_model)
    except ImportError:
        logger.warning("[CashClaim] Pipeline processing not available")


from routes.cash.exchange import register_cash_exchange_routes

register_cash_exchange_routes(cash_claim_bp)


@cash_claim_bp.record_once
def _wire_cash_claim_csrf(state):
    """CSRF exempt whenever this blueprint is registered (any bootstrap path)."""
    _register_cash_csrf_exempt(state.app)


def register_cash_claim_routes(app):
    """Register cash claim routes with the Flask app."""
    if cash_claim_bp.name in app.blueprints:
        _register_cash_csrf_exempt(app)
        return
    app.register_blueprint(cash_claim_bp, url_prefix='/cash')
    _register_cash_csrf_exempt(app)


def _register_cash_csrf_exempt(app) -> None:
    """Ensure POST claim/exchange/API views are CSRF-exempt (stub decorator is a no-op)."""
    try:
        from extensions import csrf
    except ImportError:
        return
    if not csrf:
        return
    try:
        csrf.exempt(cash_claim_bp)
    except Exception:
        pass
    for endpoint in (
        "cash_claim",
        "cash_claim.cash_claim",
        "cash_claim.cash_exchange",
        "cash_claim.get_daily_cash_claims",
        "cash_claim.get_generation_status",
        "cash_claim.freebie_tutorial_status",
        "cash_claim.transfer_freebies_api",
        "cash_claim.get_cash_claim_scoreboard",
    ):
        try:
            view = app.view_functions.get(endpoint)
            if view is not None:
                csrf.exempt(view)
                setattr(view, '_csrf_exempt', True)
                if hasattr(csrf, '_exempt_views'):
                    csrf._exempt_views.add(f"{view.__module__}.{view.__name__}")
            csrf.exempt(endpoint)
            if hasattr(csrf, '_exempt_views'):
                csrf._exempt_views.add(endpoint)
        except Exception:
            pass
