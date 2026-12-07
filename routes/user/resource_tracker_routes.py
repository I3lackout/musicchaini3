"""
Resource tracker API routes used by static/js/resource_tracker_new.js.

Legacy monolith paths at the app root (no url_prefix).
"""

from datetime import date, datetime, timedelta

from datetime_utils import berlin_day_bounds_naive, today_berlin

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import Float, Integer, cast, func

from blockchain_models import MusicChainLog, Track, TransactionModel, UserListening, db
from routes.helpers.playback_thermodynamics import (
    playback_resource_multipliers,
    resolve_active_playback,
)
from routes.helpers.playtime_economics import (
    build_playtime_resources_payload,
    listener_playtime_sec_rates,
    resolve_listener_field_boost,
    sum_user_committed_playtime_seconds,
)
from routes.helpers.stats_helpers import count_listening_commits
from routes.tier.tier_functions import resolve_tier, split_mults

resource_tracker_bp = Blueprint("resource_tracker", __name__)


def _today_start():
    return berlin_day_bounds_naive()[0]


def _today_end():
    return berlin_day_bounds_naive()[1]


def _today_listenings():
    return (
        db.session.query(UserListening)
        .filter(UserListening.user_id == current_user.id)
        .filter(UserListening.listened_at >= _today_start())
        .all()
    )


def _today_listen_commits():
    return count_listening_commits(_today_start(), _today_end(), user_id=current_user.id)


def _today_playtime_seconds() -> float:
    ul_playtime = sum(ul.playtime or 0 for ul in _today_listenings())
    committed = sum_user_committed_playtime_seconds(current_user.id, _today_start(), _today_end())
    return max(float(ul_playtime), float(committed))


def _playtime_payload(tracked_seconds: float) -> dict:
    return build_playtime_resources_payload(
        current_user,
        tracked_seconds=tracked_seconds,
        day_start=_today_start(),
        day_end=_today_end(),
    )


@resource_tracker_bp.route("/user_current_balances", methods=["GET"])
@login_required
def get_user_current_balances():
    """Current fuel, gas, and mccc balances for the logged-in user."""
    try:
        return jsonify(
            {
                "fuel": float(current_user.fuel_balance or 0),
                "gas": float(current_user.gas_balance or 0),
                "mccc": float(current_user.mccc_balance or 0),
            }
        )
    except Exception as exc:
        current_app.logger.error("Error fetching current balances: %s", exc)
        return jsonify({"error": "Failed to fetch balances"}), 500


@resource_tracker_bp.route("/user_session_stats", methods=["GET"])
@login_required
def get_user_session_stats():
    """Today's listening session stats and listener-side resource flows."""
    try:
        today_listenings = _today_listenings()
        songs_listened = _today_listen_commits()
        total_playtime = _today_playtime_seconds()
        playtime = _playtime_payload(total_playtime)

        return jsonify(
            {
                "songs_listened": songs_listened,
                "session_duration": total_playtime,
                "resources_earned": playtime["totals"],
                "resources_estimated": playtime["totals_estimated"],
                "resources_committed": playtime["totals_committed"],
                "resources_source": playtime["totals_source"],
                "committed_playtime_seconds": playtime["committed_seconds"],
                "rates": playtime["rates_per_second"],
                "playtime": playtime,
            }
        )
    except Exception as exc:
        current_app.logger.error("Error fetching session stats: %s", exc)
        return jsonify({"error": "Failed to fetch session stats"}), 500


@resource_tracker_bp.route("/user_stats", methods=["GET"])
@login_required
def get_user_daily_stats():
    """Daily listening totals and aggregated resource estimates."""
    try:
        today_listenings = _today_listenings()
        songs_listened_today = _today_listen_commits()
        total_playtime = _today_playtime_seconds()
        playtime = _playtime_payload(total_playtime)

        return jsonify(
            {
                "songs_listened_today": songs_listened_today,
                "blockchain_commits_today": songs_listened_today,
                "aggregated_resources": playtime["totals"],
                "playtime": playtime,
            }
        )
    except Exception as exc:
        current_app.logger.error("Error fetching user stats: %s", exc)
        return jsonify({"error": "Failed to fetch user stats"}), 500


@resource_tracker_bp.route("/user_tier_constants", methods=["GET"])
@login_required
def get_user_tier_constants():
    """Tier name, multipliers, Field Boost, and per-second listener resource flows."""
    try:
        track_id = request.args.get("track_id", type=int)
        active_playback = (request.args.get("active_playback") or "").strip().lower()
        if active_playback not in ("audio", "video", "both"):
            active_playback = None

        track = Track.query.filter_by(id=track_id, is_deleted=False).first() if track_id else None
        field_boost = resolve_listener_field_boost(getattr(current_user, "id", None), session=db.session)
        mults = split_mults(current_user)
        rates = listener_playtime_sec_rates(
            current_user,
            track=track,
            active_playback=active_playback,
            field_boost=field_boost,
        )
        effective_leg = (
            resolve_active_playback(track, active_playback)
            if track is not None
            else (active_playback or "audio")
        )
        playback_mults = (
            playback_resource_multipliers(track, active_playback)
            if track is not None
            else {"mccc": 1.0, "fuel": 1.0, "gas": 1.0}
        )

        return jsonify(
            {
                "current_tier": resolve_tier(current_user),
                "multiplier": mults["mccc_gain"],
                "active_playback": effective_leg,
                "playback_multipliers": playback_mults,
                "field_boost": field_boost,
                "rates": {
                    "fuel_per_second": rates["fuel"],
                    "gas_per_second": rates["gas"],
                    "mccc_per_second": rates["mccc"],
                    "net_fuel_rate": rates["net_fuel_rate"],
                    "fuel_consumption": rates["fuel_consumption"],
                },
                "multipliers": mults,
            }
        )
    except Exception as exc:
        current_app.logger.error("Error fetching tier constants: %s", exc)
        return jsonify({"error": "Failed to fetch tier constants"}), 500


@resource_tracker_bp.route("/user_playtime_resources", methods=["GET"])
@login_required
def get_user_playtime_resources():
    """Playtime resources for RT Calculate Playtime section (rates + ledger-aligned totals)."""
    try:
        total_playtime = _today_playtime_seconds()
        return jsonify(_playtime_payload(total_playtime))
    except Exception as exc:
        current_app.logger.error("Error fetching playtime resources: %s", exc)
        return jsonify({"error": "Failed to fetch playtime resources"}), 500


@resource_tracker_bp.route("/user_daily_resource_snapshot", methods=["GET"])
@login_required
def get_user_daily_resource_snapshot():
    """Daily blockchain log snapshot with activist/passivist resource breakdown."""
    try:
        today = today_berlin()
        day_start, day_end = berlin_day_bounds_naive(today)

        activist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
        passivist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
        resource_day = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}

        logs = (
            MusicChainLog.query.filter(MusicChainLog.user_id == current_user.id)
            .filter(MusicChainLog.timestamp >= day_start, MusicChainLog.timestamp < day_end)
            .all()
        )

        for log in logs:
            deltas = {
                "mccc": float(log.mccc_delta or 0.0),
                "fuel": float(log.fuel_delta or 0.0),
                "gas": float(log.gas_delta or 0.0),
                "itc": float(log.itc_delta or 0.0),
            }
            for key, delta in deltas.items():
                resource_day[key] += delta
                if delta >= 0:
                    passivist_resources[key] += delta
                    day_passivist[key] += delta
                    day_passivist_gain[key] += delta
                else:
                    activist_resources[key] += delta
                    day_activist[key] += delta
                    day_activist_loss[key] += delta

        track_playtime = (
            db.session.query(
                func.coalesce(
                    func.sum(
                        cast(
                            func.json_extract(TransactionModel.data, "$.delta_playtime"),
                            Float,
                        )
                    ),
                    0.0,
                )
            )
            .filter(
                TransactionModel.tx_type == "listen_summary",
                TransactionModel.timestamp >= day_start,
                TransactionModel.timestamp < day_end,
                cast(
                    func.json_extract(TransactionModel.data, "$.listener_id"),
                    Integer,
                )
                == current_user.id,
            )
            .scalar()
            or 0.0
        )

        playtime = _playtime_payload(track_playtime or sum(ul.playtime or 0 for ul in _today_listenings()))

        return jsonify(
            {
                "date": today.isoformat(),
                "track_playtime_seconds": track_playtime,
                "playtime_resources": playtime,
                "net_resources": dict(resource_day),
                "activist_resources": activist_resources,
                "passivist_resources": passivist_resources,
                "resource_breakdown": {
                    "day_totals": resource_day,
                    "day_activist": day_activist,
                    "day_passivist": day_passivist,
                    "day_activist_gain": day_activist_gain,
                    "day_activist_loss": day_activist_loss,
                    "day_passivist_gain": day_passivist_gain,
                    "day_passivist_loss": day_passivist_loss,
                },
                "log_count": len(logs),
            }
        )
    except Exception as exc:
        current_app.logger.error("Error fetching daily resource snapshot: %s", exc)
        return jsonify({"error": "Failed to fetch resource snapshot"}), 500
