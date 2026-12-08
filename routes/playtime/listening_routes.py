"""
Legacy track playtime route — POST /track/<track_id>/playtime

Records listening playtime, calculates McCC/FUEL/GAS rewards, and commits
listenings blocks to the I3 blockchain (pentapool + BlockModel).
"""

import logging
import os
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

from flask import Blueprint, request, jsonify, flash, current_app
from flask_login import login_required, current_user

from extensions import db
from blockchain_models import (
    User,
    Track,
    UserListening,
    MusicChain,
    MusicChainLog,
    Notification,
    UserFavourite,
    create_notification,
)
from routes.tier.tier_functions import calculate_resource_gain, resolve_tier
from routes.constants.constants import TIER_MULTIPLIERS
from routes.helpers.helpers_complete import (
    log_track_event,
    format_signed,
    format_resource,
    safe_commit,
)
from routes.playtime.playtime_blockchain import record_listening_blockchain
from routes.helpers.listening_dedup import (
    MIN_BLOCK_SECONDS,
    MIN_BLOCK_MINT_COOLDOWN_SECONDS,
    BLOCK_DEDUP_WINDOW_SECONDS,
    is_duplicate_playtime_commit,
    mint_cooldown_active,
)
from utils.decorators import requires_min_resources

try:
    from i3_blockchain_pipeline import I3SubBlock, process_mined_pentablock
except ImportError:
    I3SubBlock = None
    process_mined_pentablock = None

from routes.helpers.guardian_guard import register_guardian_write_guard

listening_playtime_bp = Blueprint("listening_playtime", __name__)
register_guardian_write_guard(listening_playtime_bp, "rewards", label="Listening rewards")
logger = logging.getLogger(__name__)

# Playtime creator notifications — match ITC-style high precision (13 decimals).
PLAYTIME_NOTIFY_PRECISION = 13


def _track_listen_totals_payload(track: Track) -> dict:
    """Canonical total listenings + unique listeners for API/UI sync."""
    from routes.user.listening_stats import track_listening_stats_map

    stats = track_listening_stats_map(
        [track.id],
        {track.id: int(track.listenings or 0)},
    ).get(
        track.id,
        {"total_listenings": int(track.listenings or 0), "unique_listeners": 0},
    )
    return {
        "listenings": int(stats["total_listenings"]),
        "unique_listeners": int(stats["unique_listeners"]),
    }


def _listening_economics_snapshot(*, listener, creator, track, seconds, active_playback,
                                  playlist_fee_applied, playlist_id, playlist_owner_rewards,
                                  rewards_flat, effective_at, reward_seconds=None,
                                  apply_playback_multipliers=True, field_boost=None,
                                  unboosted_rewards=None):
    """Freeze tier, playback thermodynamics, field boost, favourite state and listening resource flows."""
    from routes.helpers.playback_thermodynamics import (
        playback_resource_multipliers, resolve_active_playback, scale_playtime_rewards,
    )
    from routes.helpers.playtime_economics import summarize_playtime_resource_deltas

    listener_tier = resolve_tier(listener, effective_at)
    creator_tier = resolve_tier(creator, effective_at)
    resource_keys = ("mccc", "fuel", "gas")
    reward_seconds = seconds if reward_seconds is None else reward_seconds

    def values_for(rewards):
        scaled = scale_playtime_rewards(rewards, track, active_playback) if apply_playback_multipliers else rewards
        values = {
            role: {key: float(scaled[role][key] or 0) for key in resource_keys}
            for role in ("listener", "creator", "chain")
        }
        if playlist_fee_applied:
            for key in resource_keys:
                amount = values["listener"][key]
                fee = abs(amount) * 0.03 if key == "fuel" and amount < 0 else max(0.0, amount) * 0.03
                values["listener"][key] -= fee
                values.setdefault("playlist_owner", {})[key] = fee
        return values

    actual = {
        "listener": {key: float(rewards_flat.get(f"listener_{key}", 0) or 0) for key in resource_keys},
        "creator": {key: float(rewards_flat.get(f"creator_{key}", 0) or 0) for key in resource_keys},
        "chain": {key: float(rewards_flat.get(f"chain_{key}", 0) or 0) for key in resource_keys},
        "playlist_owner": {
            key: float((playlist_owner_rewards or {}).get(key, 0) or 0) for key in resource_keys
        },
    }
    field_projection = None
    try:
        from musicchain.core.track_field_pressure_loader import deterministic_day_labels, fetch_track_day_events
        from musicchain.core.track_field_pressure import compute_track_field_pressure_state, apply_field_pressure_to_role_bundle

        labels = deterministic_day_labels(effective_at.date())
        day_events = fetch_track_day_events(db.session, track.id, labels)
        field_state = compute_track_field_pressure_state(
            track_id=track.id,
            day_events=day_events,
            day_index=len(day_events) - 1 if day_events else 0,
        )
        field_adjusted = apply_field_pressure_to_role_bundle(
            {role: actual[role] for role in ("listener", "creator", "chain")},
            field_state.pressure_final,
        )
        field_projection = {
            "definition": "Track Field Pressure v1 applied as a separate model projection; not applied to the ledger payout.",
            "state_before_event": field_state.as_dict(),
            "state_after_event": field_state.as_dict(),
            "window_days": len(day_events),
            "window_inputs": {
                "plays": sum(item.plays for item in day_events),
                "likes": sum(item.likes for item in day_events),
                "boosts": sum(item.boosts for item in day_events),
                "comments": sum(item.comments for item in day_events),
                "follows": sum(item.follows for item in day_events),
                "downloads": sum(item.downloads for item in day_events),
                "triad_commits": sum(item.triad_commits for item in day_events),
            },
            "projected_by_role": field_adjusted,
            "delta_from_actual_by_role": {
                role: {key: field_adjusted[role][key] - actual[role][key] for key in resource_keys}
                for role in ("listener", "creator", "chain")
            },
        }
    except Exception:
        logger.debug("Track field pressure snapshot unavailable for track %s", getattr(track, "id", None), exc_info=True)
    iron_rewards = calculate_resource_gain(
        action_type="SEC", play_seconds=reward_seconds,
        listener=SimpleNamespace(tier="Iron"), creator=SimpleNamespace(tier="Iron"),
        action_time=effective_at,
    )
    iron = values_for(iron_rewards)
    scenarios = {"listener": {}, "creator": {}}
    for tier in TIER_MULTIPLIERS:
        listener_rewards = calculate_resource_gain(
            action_type="SEC", play_seconds=reward_seconds,
            listener=SimpleNamespace(tier=tier), creator=SimpleNamespace(tier=creator_tier),
            action_time=effective_at,
        )
        creator_rewards = calculate_resource_gain(
            action_type="SEC", play_seconds=reward_seconds,
            listener=SimpleNamespace(tier=listener_tier), creator=SimpleNamespace(tier=tier),
            action_time=effective_at,
        )
        scenarios["listener"][tier] = values_for(listener_rewards)["listener"]
        scenarios["creator"][tier] = values_for(creator_rewards)["creator"]

    favourite_row = UserFavourite.query.filter_by(user_id=listener.id, track_id=track.id).first()
    favourite = None
    if favourite_row and favourite_row.timestamp:
        favourited_at = favourite_row.timestamp
        event_time = effective_at
        if favourited_at.tzinfo is None:
            favourited_at = favourited_at.replace(tzinfo=timezone.utc)
        if event_time.tzinfo is None:
            event_time = event_time.replace(tzinfo=timezone.utc)
        favourite = favourited_at <= event_time
    unboosted = values_for(unboosted_rewards) if unboosted_rewards is not None else iron
    listener_savings = summarize_playtime_resource_deltas(
        actual["listener"], unboosted.get("listener", {}), iron.get("listener", {})
    )
    creator_savings = summarize_playtime_resource_deltas(
        actual["creator"], unboosted.get("creator", {}), iron.get("creator", {})
    )
    return {
        "snapshot_version": 3,
        "calculation_version": (
            "listening-tier-playback-thermodynamics-v2-field-boost"
            if apply_playback_multipliers else "listening-tier-unscaled-playback-v2-field-boost"
        ),
        "effective_at": effective_at.isoformat(),
        "play_seconds": float(seconds),
        "membership_at_event": {"listener": listener_tier, "creator": creator_tier},
        "field_boost": field_boost or {"active": False, "level": 0, "boost_pct": 0, "multiplier": 1.0, "effective_burn_rate": 0.18},
        "own_track_play": bool(getattr(listener, "id", None) and getattr(creator, "id", None) and int(listener.id) == int(creator.id)),
        "actual": actual,
        "unboosted": unboosted,
        "iron_baseline": iron,
        "delta_vs_iron": {
            role: {key: actual[role][key] - iron.get(role, {}).get(key, 0.0) for key in resource_keys}
            for role in ("listener", "creator", "chain", "playlist_owner")
        },
        "delta_vs_unboosted": {
            role: {key: actual[role][key] - unboosted.get(role, {}).get(key, 0.0) for key in resource_keys}
            for role in ("listener", "creator", "chain", "playlist_owner")
        },
        "resource_savings": {
            "listener": listener_savings,
            "creator": creator_savings,
        },
        "same_event_tier_scenarios": scenarios,
        "playback_thermodynamics": {
            "active_playback": resolve_active_playback(track, active_playback),
            "video_resolution": getattr(track, "video_resolution", None),
            "resource_multipliers": (
                playback_resource_multipliers(track, active_playback)
                if apply_playback_multipliers else dict.fromkeys(resource_keys, 1.0)
            ),
            "playlist_owner_fee_applied": bool(playlist_fee_applied),
            "playlist_owner_fee_rate": 0.03 if playlist_fee_applied else 0.0,
            "playlist_id": int(playlist_id) if playlist_id else None,
        },
        "thermodynamic_field_projection": field_projection,
        "favourite_at_event": favourite,
    }

# One active playback listener per authenticated user.
# Uses durable MariaDB/SQLite TVPlaybackLeaseStore when configured (Waitress multi-worker safe)
# and falls back to the process-local map in lightweight unit-test contexts.
_playback_browser_leases = {}
_PLAYBACK_LEASE_TTL_SECONDS = 120


def _durable_lease_store():
    try:
        from flask import current_app, has_app_context
        if not has_app_context():
            return None
        sa_uri = str(current_app.config.get("SQLALCHEMY_DATABASE_URI") or "")
        explicit = current_app.config.get("TV_AUTH_STORE_PATH") or current_app.config.get("TV_AUTH_DATABASE_URI")
        from musicchain.security.tv_device_auth import is_mariadb_target
        if not explicit and not is_mariadb_target(sa_uri):
            return None
        from routes.auth.tv_auth_routes import playback_lease_store
        return playback_lease_store()
    except Exception:
        return None


def _tv_playtime_rewards_enabled() -> bool:
    """TV listening rewards are enabled by default (owner decision).

    Operators can disable them explicitly with ``TV_PLAYTIME_REWARDS_ENABLED`` in
    app config or the environment (``0/false/no/off``). This mirrors the canonical
    ``musicchain.core.tv_blockchain_bridge.tv_playtime_rewards_enabled`` policy so
    the playtime guard and the TV lease bridge cannot disagree.
    """
    try:
        from flask import current_app, has_app_context
        if has_app_context():
            raw = current_app.config.get("TV_PLAYTIME_REWARDS_ENABLED")
            if raw is not None:
                if isinstance(raw, bool):
                    return raw
                return str(raw).strip().lower() in ("1", "true", "yes", "on")
    except Exception:
        pass
    raw_env = os.environ.get("TV_PLAYTIME_REWARDS_ENABLED")
    if raw_env is None:
        return True
    return str(raw_env).strip().lower() in ("1", "true", "yes", "on")


def _lease_is_active(lease, now_ts: float) -> bool:
    if not lease:
        return False
    age = now_ts - float(lease.get("ts") or 0)
    return age < _PLAYBACK_LEASE_TTL_SECONDS


def _enforce_playback_lease(
    uid: int,
    client_browser_id: str,
    now_ts: float,
    *,
    allow_takeover: bool = False,
    device_kind: str = "web",
    role: str = "listener",
    tv_device_id: str | None = None,
    track_id: int | None = None,
) -> bool:
    """
    Return True when this client may commit playtime.

    A phone/web client acting as TV Remote controller (``role='remote_controller'``)
    never holds an active listener lease or commits listening rewards. When another
    client holds an active lease, reject unless ``allow_takeover`` is set.
    """
    if role == "remote_controller":
        return False

    # Legacy clients that predate client-id leases (desktop ``library.js`` before
    # the browser_id rollout and shipped Android builds) send no browser_id.
    # Grandfather them so legitimate listening keeps earning, but never let them
    # hold, renew or steal the exclusive lease: they are allowed as ephemeral
    # listeners and cannot lock other devices out. Remote controllers are still
    # rejected above, and identified clients keep exclusive-lease arbitration.
    if not (client_browser_id or "").strip():
        return True

    durable = _durable_lease_store()
    if durable is not None:
        res = durable.acquire_or_renew(
            uid,
            client_browser_id,
            device_kind=device_kind,
            tv_device_id=tv_device_id,
            track_id=track_id,
            ttl_s=_PLAYBACK_LEASE_TTL_SECONDS,
            allow_takeover=allow_takeover,
            role=role,
        )
        return bool(res.get("allowed"))

    lease = _playback_browser_leases.get(uid)
    if _lease_is_active(lease, now_ts):
        holder = (lease.get("browser_id") or "").strip()
        if client_browser_id and client_browser_id == holder:
            lease["ts"] = now_ts
            lease["device_kind"] = device_kind
            return True
        if allow_takeover and client_browser_id:
            _playback_browser_leases[uid] = {
                "browser_id": client_browser_id,
                "ts": now_ts,
                "device_kind": device_kind,
            }
            return True
        return False

    if client_browser_id:
        _playback_browser_leases[uid] = {
            "browser_id": client_browser_id,
            "ts": now_ts,
            "device_kind": device_kind,
        }
    elif lease:
        _playback_browser_leases.pop(uid, None)
    return True


def _get_user_listening_locked(track_id: int, user_id: int) -> UserListening:
    """Load or create UserListening under row lock to serialize concurrent commits."""
    row = (
        UserListening.query.filter_by(track_id=track_id, user_id=user_id)
        .with_for_update()
        .first()
    )
    if row:
        return row
    row = UserListening(track_id=track_id, user_id=user_id)
    db.session.add(row)
    db.session.flush()
    return (
        UserListening.query.filter_by(track_id=track_id, user_id=user_id)
        .with_for_update()
        .first()
    )


def _is_duplicate_playtime_commit(user_listening, now, incremental_request, end_track):
    return is_duplicate_playtime_commit(user_listening, now, incremental_request, end_track)


def _mint_cooldown_active(user_listening, now):
    return mint_cooldown_active(user_listening, now)


def enforce_playtime_request_guard(uid: int, data: dict):
    """Enforce TV-reward disabled gate, remote_controller rejection, and exclusive listener lease.

    Returns ``None`` when playback commit may proceed, or a ``(response, status_code)`` tuple.
    """
    device_kind = (data.get("device_kind") or "web").strip().lower()
    role = (data.get("role") or "listener").strip().lower()
    tv_device_id = (data.get("tv_device_id") or request.headers.get("X-TV-Device-Id") or "").strip() or None
    client_browser_id = (data.get("browser_id") or "").strip()
    track_id = data.get("track_id")
    if tv_device_id:
        device_kind = "tv"
    # The i3TV+ app commits through the TV write-bridge without a device_kind
    # field, but always uses an ``i3tv-`` browser_id. Classify those commits as TV
    # so the TV reward policy is honored on the actual playtime mutations too.
    if device_kind == "web" and not data.get("device_kind") and client_browser_id.startswith("i3tv-"):
        device_kind = "tv"

    if device_kind == "tv" and not _tv_playtime_rewards_enabled():
        return jsonify({
            "message": "TV playtime reward mutations are disabled.",
            "committed": False,
            "tv_rewards_disabled": True,
            "delta_seconds": 0.0,
        }), 403

    now_ts = datetime.now(timezone.utc).timestamp()
    if not _enforce_playback_lease(
        uid,
        client_browser_id,
        now_ts,
        allow_takeover=bool(client_browser_id and role != "remote_controller"),
        device_kind=device_kind,
        role=role,
        tv_device_id=tv_device_id,
        track_id=track_id,
    ):
        return jsonify({
            "message": "Playtime commit skipped — playback active on another client or controller.",
            "committed": False,
            "lease_rejected": True,
            "duplicate": False,
            "delta_seconds": 0.0,
        }), 200
    return None


@listening_playtime_bp.route("/track/<int:track_id>/playtime", methods=["POST"])
@login_required
def update_playtime_route(track_id):
    """Commit incremental playtime and optionally mine a listenings block."""
    try:
        data = request.get_json() or {}
        raw_playtime = data.get("current_playtime")
        if raw_playtime is None:
            raw_playtime = data.get("playtime")

        if raw_playtime is None:
            return jsonify({"error": "Playtime not provided"}), 400

        try:
            current_playtime = float(raw_playtime)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid playtime value"}), 400

        end_track = bool(data.get("end_track", False))
        client_browser_id = (data.get("browser_id") or "").strip()
        device_kind = (data.get("device_kind") or "web").strip().lower()
        role = (data.get("role") or "listener").strip().lower()
        tv_device_id = (data.get("tv_device_id") or request.headers.get("X-TV-Device-Id") or "").strip() or None
        if tv_device_id:
            device_kind = "tv"
        if device_kind == "web" and not data.get("device_kind") and client_browser_id.startswith("i3tv-"):
            device_kind = "tv"

        if device_kind == "tv" and not _tv_playtime_rewards_enabled():
            return jsonify({
                "message": "TV playtime reward mutations are disabled.",
                "committed": False,
                "tv_rewards_disabled": True,
                "track_id": track_id,
                "delta_seconds": 0.0,
            }), 403

        log_track_event(
            "playtime.request",
            track_id=track_id,
            user_id=current_user.id,
            delta_seconds=current_playtime,
            end_track=end_track,
        )

        if current_playtime <= 0:
            return jsonify({"error": "Playtime must be positive"}), 400

        uid = current_user.id
        now_ts = datetime.now(timezone.utc).timestamp()
        if not _enforce_playback_lease(
            uid,
            client_browser_id,
            now_ts,
            allow_takeover=bool(client_browser_id and role != "remote_controller"),
            device_kind=device_kind,
            role=role,
            tv_device_id=tv_device_id,
            track_id=track_id,
        ):
            lease = _playback_browser_leases.get(uid) or {}
            log_track_event(
                "playtime.lease_rejected",
                track_id=track_id,
                user_id=uid,
                client_browser_id=client_browser_id or None,
                lease_browser_id=lease.get("browser_id"),
            )
            return jsonify({
                "message": "Playtime commit skipped — playback active on another client.",
                "committed": False,
                "lease_rejected": True,
                "duplicate": False,
                "track_id": track_id,
                "delta_seconds": 0.0,
            }), 200

        track = Track.query.get(track_id)
        if not track:
            return jsonify({"error": "Track not found"}), 404

        if getattr(track, "is_deleted", False):
            return jsonify({"error": "This track is no longer available"}), 410

        user_listening = _get_user_listening_locked(track_id, current_user.id)

        now = datetime.utcnow()
        previous_listen_at = user_listening.last_listen_at

        pending_before = float(user_listening.paused_pending_playtime or 0.0)
        raw_delta = max(0.0, current_playtime)
        # Client sends incremental seconds since its last successful commit (library.js / mobile).
        incremental_request = raw_delta

        if _is_duplicate_playtime_commit(
            user_listening, now, incremental_request, end_track
        ):
            log_track_event(
                "playtime.duplicate_skipped",
                track_id=track_id,
                user_id=current_user.id,
                delta_seconds=incremental_request,
                end_track=end_track,
            )
            return jsonify({
                "message": "Duplicate playtime commit skipped.",
                "committed": False,
                "duplicate": True,
                "track_id": track_id,
                "delta_seconds": 0.0,
                "pending_seconds": pending_before,
            }), 200

        if previous_listen_at:
            seconds_since_last = max((now - previous_listen_at).total_seconds(), 0.0)
            max_delta = seconds_since_last + 0.75
            if incremental_request > max_delta:
                log_track_event(
                    "playtime.clamped",
                    track_id=track_id,
                    user_id=current_user.id,
                    requested_delta=incremental_request,
                    max_allowed=max_delta,
                )
                incremental_request = max_delta

        pending_total = pending_before + incremental_request
        ready_to_commit = bool(end_track) and pending_total >= MIN_BLOCK_SECONDS
        # A continuous listen must still mine. Cooldown spaces blocks, but once a
        # full cooldown window of playtime is buffered — or the listener pauses —
        # those seconds are committed to this track, not discarded.
        cooldown_blocks_mint = (
            ready_to_commit
            and not end_track
            and pending_total < MIN_BLOCK_MINT_COOLDOWN_SECONDS
            and _mint_cooldown_active(user_listening, now)
        )
        if cooldown_blocks_mint:
            user_listening.paused_pending_playtime = pending_total
            if incremental_request > 0:
                user_listening.last_listen_at = now
            safe_commit(db.session)
            log_track_event(
                "playtime.mint_deferred",
                track_id=track_id,
                user_id=current_user.id,
                delta_seconds=incremental_request,
                pending_seconds=pending_total,
            )
            return jsonify({
                "message": "Playtime buffered on this track until the next listening block.",
                "committed": False,
                "mint_deferred": True,
                "track_id": track_id,
                "delta_seconds": incremental_request,
                "pending_seconds": pending_total,
            }), 200
        track_owner = User.query.get(track.user_id) if track.user_id else None

        # Pre-commit: buffer playtime only — do not inflate listenings/playtime totals yet.
        if not ready_to_commit:
            user_listening.paused_pending_playtime = pending_total
            if incremental_request > 0:
                user_listening.last_listen_at = now
            safe_commit(db.session)
            log_track_event(
                "playtime.deferred",
                track_id=track_id,
                user_id=current_user.id,
                delta_seconds=incremental_request,
                pending_seconds=pending_total,
            )
            return jsonify({
                "message": "Playtime buffered; will commit on pause, stop, or end.",
                "committed": False,
                "mint_deferred": False,
                "has_new_listen": False,
                "track_id": track_id,
                "delta_seconds": incremental_request,
                "pending_seconds": pending_total,
                "track_totals": {
                    "playtime": track.playtime,
                    "time_difference": track.time_difference,
                    **_track_listen_totals_payload(track),
                },
                "user_totals": {
                    "playtime": user_listening.playtime,
                    "time_difference": user_listening.time_difference,
                    "listenings": int(user_listening.listenings or 0),
                    "given_playtime_specific_track": user_listening.user_given_playtime_specific_track,
                    "last_committed_playtime": user_listening.last_committed_playtime,
                    "listened_at": user_listening.listened_at.isoformat() if user_listening.listened_at else None,
                    "pending_playtime": user_listening.paused_pending_playtime,
                },
            }), 200

        user_listening.last_listen_at = now
        commit_seconds = pending_total
        user_listening.paused_pending_playtime = 0.0

        if commit_seconds > 0:
            track.playtime = (track.playtime or 0.0) + commit_seconds
            track.time_difference = (track.time_difference or 0.0) + commit_seconds
            track.listenings = (track.listenings or 0) + 1

            current_user.user_total_given_playtime = (
                (current_user.user_total_given_playtime or 0.0) + commit_seconds
            )
            if track_owner:
                track_owner.user_total_received_playtime = (
                    (track_owner.user_total_received_playtime or 0.0) + commit_seconds
                )

            user_listening.listenings = (user_listening.listenings or 0) + 1
            user_listening.playtime = (user_listening.playtime or 0.0) + commit_seconds
            user_listening.time_difference = (
                (user_listening.time_difference or 0.0) + commit_seconds
            )
            user_listening.user_given_playtime_specific_track = (
                (user_listening.user_given_playtime_specific_track or 0.0) + commit_seconds
            )
            user_listening.user_given_listening_specific_track = max(
                int(user_listening.user_given_listening_specific_track or 0),
                int(user_listening.listenings or 0),
                1,
            )
            user_listening.listened_at = now

            listen_payload = _track_listen_totals_payload(track)
            if listen_payload["listenings"] > int(track.listenings or 0):
                track.listenings = listen_payload["listenings"]

        mint_blockchain = ready_to_commit
        if (
            mint_blockchain
            and not end_track
            and commit_seconds < MIN_BLOCK_MINT_COOLDOWN_SECONDS
            and _mint_cooldown_active(user_listening, now)
        ):
            mint_blockchain = False
            log_track_event(
                "playtime.mint_cooldown",
                track_id=track_id,
                user_id=current_user.id,
                pending_seconds=commit_seconds,
            )

        if not mint_blockchain:
            safe_commit(db.session)
            log_track_event(
                "playtime.mint_deferred",
                track_id=track_id,
                user_id=current_user.id,
                delta_seconds=commit_seconds,
                pending_seconds=0,
            )
            message = (
                "Playtime recorded; block mint deferred "
                f"(min {int(MIN_BLOCK_MINT_COOLDOWN_SECONDS)}s between blocks)."
            )
            return jsonify({
                "message": message,
                "committed": False,
                "mint_deferred": True,
                "has_new_listen": commit_seconds > 0,
                "track_id": track_id,
                "delta_seconds": commit_seconds,
                "pending_seconds": 0,
                "track_totals": {
                    "playtime": track.playtime,
                    "time_difference": track.time_difference,
                    **_track_listen_totals_payload(track),
                },
                "user_totals": {
                    "playtime": user_listening.playtime,
                    "time_difference": user_listening.time_difference,
                    "listenings": int(user_listening.listenings or 0),
                    "given_playtime_specific_track": user_listening.user_given_playtime_specific_track,
                    "last_committed_playtime": user_listening.last_committed_playtime,
                    "listened_at": user_listening.listened_at.isoformat() if user_listening.listened_at else None,
                    "pending_playtime": user_listening.paused_pending_playtime,
                },
            }), 200

        user_listening.last_committed_playtime = (
            (user_listening.last_committed_playtime or 0.0) + commit_seconds
        )
        user_listening.last_committed_at = now

        if track_owner is None:
            return jsonify(success=False, message="Track creator not found"), 404

        from routes.user.listening_stats import effective_listening_playtime, is_own_track_play

        is_own_track = is_own_track_play(current_user, track, track_owner=track_owner)
        reward_seconds = effective_listening_playtime(commit_seconds, own_track=is_own_track)

        base_rewards = calculate_resource_gain(
            action_type="SEC",
            play_seconds=reward_seconds,
            listener=current_user,
            creator=track_owner,
        )

        active_playback = (data.get("active_playback") or data.get("playback_mode") or "").strip().lower()
        if active_playback not in ("audio", "video", "both"):
            active_playback = None

        from routes.helpers.playback_thermodynamics import (
            resolve_active_playback,
            scale_playtime_rewards,
        )
        from routes.helpers.playtime_economics import (
            apply_field_boost_to_playtime_rewards,
            format_playtime_savings_line,
            resolve_listener_field_boost,
            summarize_playtime_resource_deltas,
        )

        resolved_playback_leg = resolve_active_playback(track, active_playback)
        field_boost = resolve_listener_field_boost(current_user.id, session=db.session, now=now)
        unboosted_rewards = scale_playtime_rewards(base_rewards, track, active_playback)
        commit_rewards = apply_field_boost_to_playtime_rewards(
            unboosted_rewards,
            boost_snapshot=field_boost,
        )
        iron_scaled_rewards = scale_playtime_rewards(
            calculate_resource_gain(
                action_type="SEC",
                play_seconds=reward_seconds,
                listener=SimpleNamespace(tier="Iron"),
                creator=SimpleNamespace(tier="Iron"),
                action_time=now,
            ),
            track,
            active_playback,
        )

        listener_rewards = commit_rewards["listener"]
        creator_rewards = commit_rewards["creator"]
        chain_rewards = commit_rewards["chain"]

        def _reward_float(val):
            return float(val or 0)

        listener_mccc = _reward_float(listener_rewards["mccc"])
        listener_fuel = _reward_float(listener_rewards["fuel"])
        listener_gas = _reward_float(listener_rewards["gas"])
        creator_mccc = 0.0 if is_own_track else _reward_float(creator_rewards["mccc"])
        creator_fuel = 0.0 if is_own_track else _reward_float(creator_rewards["fuel"])
        creator_gas = 0.0 if is_own_track else _reward_float(creator_rewards["gas"])
        burned_fuel = _reward_float(chain_rewards["fuel"])
        burned_gas = _reward_float(chain_rewards["gas"])
        musicchain_tia_mccc_gen = _reward_float(chain_rewards["mccc"])

        # Check if listening belongs to a playlist
        playlist_id = data.get("playlist_id") or request.args.get("playlist_id") or request.headers.get("X-Playlist-Id")
        if not playlist_id:
            from flask import session as flask_session
            playlist_id = flask_session.get("active_playlist_id") or flask_session.get("playlist_id")
        if not playlist_id and data.get("session_id"):
            from flask import session as flask_session
            sess_obj = flask_session.get(f"playlist_playtime_session_{data.get('session_id')}")
            if sess_obj and sess_obj.get("playlist_id"):
                playlist_id = sess_obj.get("playlist_id")

        playlist = None
        playlist_owner = None
        playlist_fee_applied = False
        playlist_owner_mccc = 0.0
        playlist_owner_fuel = 0.0
        playlist_owner_gas = 0.0

        if playlist_id:
            try:
                playlist_id = int(playlist_id)
                from routes.track.track_routes import Playlist
                playlist = Playlist.query.get(playlist_id)
            except Exception as pl_err:
                logger.warning("Error fetching playlist %s: %s", playlist_id, pl_err)

        if playlist and playlist.user_id:
            # If playlist is getting listenings from someone else then playlist owner:
            # give playlist listener just 3% resources less and give owner these 3% in terms of resources
            # creator and chain no changes
            if int(playlist.user_id) != int(current_user.id):
                playlist_owner = User.query.get(playlist.user_id)
                if playlist_owner:
                    playlist_fee_applied = True
                    from decimal import Decimal
                    is_mccc_dec = isinstance(listener_mccc, Decimal)
                    fee_mccc = Decimal("0.03") if is_mccc_dec else 0.03
                    if listener_mccc > 0:
                        playlist_owner_mccc = listener_mccc * fee_mccc
                        listener_mccc -= playlist_owner_mccc

                    is_gas_dec = isinstance(listener_gas, Decimal)
                    fee_gas = Decimal("0.03") if is_gas_dec else 0.03
                    if listener_gas > 0:
                        playlist_owner_gas = listener_gas * fee_gas
                        listener_gas -= playlist_owner_gas

                    is_fuel_dec = isinstance(listener_fuel, Decimal)
                    fee_fuel = Decimal("0.03") if is_fuel_dec else 0.03
                    if listener_fuel > 0:
                        playlist_owner_fuel = listener_fuel * fee_fuel
                        listener_fuel -= playlist_owner_fuel
                    elif listener_fuel < 0:
                        playlist_owner_fuel = abs(listener_fuel) * fee_fuel
                        listener_fuel -= playlist_owner_fuel

        rewards_flat = {
            "listener_mccc": listener_mccc,
            "listener_fuel": listener_fuel,
            "listener_gas": listener_gas,
            "creator_mccc": creator_mccc,
            "creator_fuel": creator_fuel,
            "creator_gas": creator_gas,
            "chain_mccc": musicchain_tia_mccc_gen,
            "chain_fuel": burned_fuel,
            "chain_gas": burned_gas,
        }

        from routes.helpers.triad_helpers import listener_is_founding
        from routes.playtime.listen_commit_reducer import (
            prepare_listen_commit,
            finalize_listen_commit_side_effects,
        )

        founding_listener = listener_is_founding(current_user.id)
        listen_commit = prepare_listen_commit(
            track_id=track.id,
            listener_id=current_user.id,
            creator_id=track_owner.id,
            seconds=commit_seconds,
            rewards_flat=rewards_flat,
            listener_is_founding=founding_listener,
        )
        listen_triad = listen_commit.triad

        musicchain = db.session.query(MusicChain).first()
        from hybrid_bridge import credit_musicchain_treasury_from_log

        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_gas=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_interaction=0.0,
                musicchain_balance_mccc=0.0,
            )
            db.session.add(musicchain)
            db.session.flush()

        credit_musicchain_treasury_from_log(
            musicchain,
            reason="burned_listening_playtime_resource",
            mccc=musicchain_tia_mccc_gen,
            fuel=abs(burned_fuel),
            gas=abs(burned_gas),
            user_id=current_user.id,
            track_id=track_id,
            write_log=True,
            session=db.session,
        )
        musicchain.musicchain_interaction = float(musicchain.musicchain_interaction or 0.0) + float(
            abs(burned_fuel) or 0
        )
        db.session.add(musicchain)

        current_user.gas_balance = float(current_user.gas_balance or 0) + listener_gas
        current_user.fuel_balance = float(current_user.fuel_balance or 0) + listener_fuel
        current_user.mccc_balance = float(current_user.mccc_balance or 0) + listener_mccc

        if not is_own_track:
            track_owner.gas_balance = float(track_owner.gas_balance or 0) + creator_gas
            track_owner.fuel_balance = float(track_owner.fuel_balance or 0) + creator_fuel
            track_owner.mccc_balance = float(track_owner.mccc_balance or 0) + creator_mccc

        temporal_pct = float(field_boost.get("temporal_boost_pct", 0.0) or 0.0)
        if temporal_pct > 0.0:
            try:
                from musicchain.core.temporal_thermo import record_temporal_boost_issuance

                t_frac = temporal_pct / 100.0
                base_l = unboosted_rewards["listener"]
                base_c = unboosted_rewards["creator"]
                extra_mccc = max(0.0, float(base_l.get("mccc", 0.0) or 0.0)) * t_frac + (
                    0.0 if is_own_track else max(0.0, float(base_c.get("mccc", 0.0) or 0.0)) * t_frac
                )
                extra_fuel = 0.0 if is_own_track else max(0.0, float(base_c.get("fuel", 0.0) or 0.0)) * t_frac
                extra_gas = max(0.0, float(base_l.get("gas", 0.0) or 0.0)) * t_frac
                record_temporal_boost_issuance(
                    db.session,
                    current_user.id,
                    mccc_delta=extra_mccc,
                    fuel_delta=extra_fuel,
                    gas_delta=extra_gas,
                )
            except Exception:
                pass

        listener_savings_deltas = summarize_playtime_resource_deltas(
            {"mccc": listener_mccc, "fuel": listener_fuel, "gas": listener_gas},
            unboosted_rewards["listener"],
            iron_scaled_rewards["listener"],
        )
        listener_savings_line = format_playtime_savings_line(
            listener_savings_deltas,
            field_boost=field_boost,
            precision=8,
            compact=True,
        )
        creator_savings_line = ""
        if not is_own_track:
            creator_savings_deltas = summarize_playtime_resource_deltas(
                {"mccc": creator_mccc, "fuel": creator_fuel, "gas": creator_gas},
                unboosted_rewards["creator"],
                iron_scaled_rewards["creator"],
            )
            creator_savings_line = format_playtime_savings_line(
                creator_savings_deltas,
                field_boost=field_boost,
                precision=8,
                compact=True,
            )

        flash_messages = []
        base_flash = (
            f'You played your track "{track.title}"' if is_own_track else f'You listened to "{track.title}"'
        )
        flash_text = (
            f"{base_flash} 🎧 {format_signed(listener_mccc, precision=PLAYTIME_NOTIFY_PRECISION)} McCC | "
            f"{format_signed(listener_fuel, precision=PLAYTIME_NOTIFY_PRECISION)} FUEL | "
            f"{format_signed(listener_gas, precision=PLAYTIME_NOTIFY_PRECISION)} GAS for you"
        )
        if not is_own_track:
            flash_text += (
                f" ~ {track_owner.username} {format_signed(creator_mccc, precision=PLAYTIME_NOTIFY_PRECISION)} McCC | "
                f"{format_signed(creator_fuel, precision=PLAYTIME_NOTIFY_PRECISION)} FUEL | "
                f"{format_signed(creator_gas, precision=PLAYTIME_NOTIFY_PRECISION)} GAS"
            )
        flash_text += (
            f" ~ MusicChain {format_signed(musicchain_tia_mccc_gen, precision=PLAYTIME_NOTIFY_PRECISION)} McCC | "
            f"{format_signed(burned_fuel, precision=PLAYTIME_NOTIFY_PRECISION)} FUEL | "
            f"{format_signed(burned_gas, precision=PLAYTIME_NOTIFY_PRECISION)} GAS"
        )
        if listener_savings_line:
            flash_text += f" | {listener_savings_line}"
        flash(flash_text, "success")
        flash_messages.append(flash_text)

        if playlist_fee_applied and playlist_owner:
            playlist_owner.gas_balance = float(playlist_owner.gas_balance or 0) + playlist_owner_gas
            playlist_owner.fuel_balance = float(playlist_owner.fuel_balance or 0) + playlist_owner_fuel
            playlist_owner.mccc_balance = float(playlist_owner.mccc_balance or 0) + playlist_owner_mccc

            if playlist:
                playlist.hit_count = (getattr(playlist, 'hit_count', 0) or 0) + 1

            # Notify both playlist owner and playlist listener
            with db.session.no_autoflush:
                recent_pl_owner_notif = Notification.query.filter_by(
                    user_id=playlist_owner.id,
                    track_id=track.id,
                    notif_type="playlist_stream_reward",
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_pl_owner_notif or (
                    datetime.utcnow() - recent_pl_owner_notif.timestamp
                ).total_seconds() > 300:
                    create_notification(
                        user_id=playlist_owner.id,
                        track_id=track.id,
                        notif_type="playlist_stream_reward",
                        message=f"📻 {current_user.username} streamed \"{track.title}\" from your playlist \"{playlist.name}\"!"[:255],
                        message2=(
                            f"🎁 3% curator reward: +{format_signed(playlist_owner_mccc, precision=10)} McCC 💎, "
                            f"+{format_signed(playlist_owner_fuel, precision=10)} FUEL ⛽, "
                            f"+{format_signed(playlist_owner_gas, precision=10)} GAS 🛢️"
                        )[:255],
                    )

                recent_pl_listener_notif = Notification.query.filter_by(
                    user_id=current_user.id,
                    track_id=track.id,
                    notif_type="playlist_stream_fee",
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_pl_listener_notif or (
                    datetime.utcnow() - recent_pl_listener_notif.timestamp
                ).total_seconds() > 300:
                    create_notification(
                        user_id=current_user.id,
                        track_id=track.id,
                        notif_type="playlist_stream_fee",
                        message=f"🎧 You listened to \"{track.title}\" from {playlist_owner.username}'s playlist \"{playlist.name}\"."[:255],
                        message2=(
                            f"📻 3% curator fee shared with playlist owner: "
                            f"{format_signed(playlist_owner_mccc, precision=10)} McCC 💎, "
                            f"{format_signed(playlist_owner_fuel, precision=10)} FUEL ⛽, "
                            f"{format_signed(playlist_owner_gas, precision=10)} GAS 🛢️"
                        )[:255],
                    )

                flash(
                    f"📻 Playlist \"{playlist.name}\": 3% curator fee shared with {playlist_owner.username} "
                    f"({format_signed(playlist_owner_mccc, precision=10)} McCC | "
                    f"{format_signed(playlist_owner_fuel, precision=10)} FUEL | "
                    f"{format_signed(playlist_owner_gas, precision=10)} GAS)",
                    "info",
                )

        rewards_formatted_flat = {key: format_resource(val) for key, val in rewards_flat.items()}
        rewards_formatted_nested = {
            "listener": {
                "mccc": rewards_formatted_flat["listener_mccc"],
                "fuel": rewards_formatted_flat["listener_fuel"],
                "gas": rewards_formatted_flat["listener_gas"],
            },
            "creator": {
                "mccc": rewards_formatted_flat["creator_mccc"],
                "fuel": rewards_formatted_flat["creator_fuel"],
                "gas": rewards_formatted_flat["creator_gas"],
            },
            "chain": {
                "mccc": rewards_formatted_flat["chain_mccc"],
                "fuel": rewards_formatted_flat["chain_fuel"],
                "gas": rewards_formatted_flat["chain_gas"],
            },
        }

        economic_snapshot = _listening_economics_snapshot(
            listener=current_user,
            creator=track_owner,
            track=track,
            seconds=commit_seconds,
            reward_seconds=reward_seconds,
            active_playback=active_playback,
            playlist_fee_applied=playlist_fee_applied,
            playlist_id=playlist_id,
            playlist_owner_rewards={
                "mccc": playlist_owner_mccc,
                "fuel": playlist_owner_fuel,
                "gas": playlist_owner_gas,
            },
            rewards_flat=rewards_flat,
            effective_at=now,
            field_boost=field_boost,
            unboosted_rewards=base_rewards,
        )

        try:
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track_id, 'play', creator_user=track_owner)
        except Exception:
            pass

        safe_commit(db.session)

        from routes.helpers.thermodynamic_shadow import run_shadow_thermodynamic_hook

        run_shadow_thermodynamic_hook(
            user_id=current_user.id,
            event_type="listening",
            event_data={
                "play_seconds": commit_seconds,
                "action_type": "SEC",
            },
            tier_rewards={
                "mccc": listener_mccc,
                "fuel": listener_fuel,
                "gas": listener_gas,
            },
            track_id=track_id,
            target_user_id=track.user_id,
        )

        block_model = None
        new_block = None
        pentapool_size = 0
        summary_payload = None
        try:
            block_model, new_block, pentapool_size, summary_payload, _triad = record_listening_blockchain(
                track=track,
                listener=current_user,
                track_owner=track_owner,
                commit_seconds=commit_seconds,
                rewards_flat=rewards_flat,
                rewards_formatted_flat=rewards_formatted_flat,
                economic_snapshot=economic_snapshot,
                listener_is_founding=founding_listener,
                event_id=listen_commit.event_id,
            )
        except Exception as chain_exc:
            logger.exception("Blockchain pipeline failure: %s", chain_exc)
            log_track_event(
                "playtime.blockchain.error",
                track_id=track_id,
                user_id=current_user.id,
                error=str(chain_exc),
            )

        if block_model:
            user_listening.mined = True
            user_listening.committed_playtime = (
                (user_listening.committed_playtime or 0.0) + commit_seconds
            )
            block_hash = getattr(block_model, "hash", None)

            if not is_own_track:
                with db.session.no_autoflush:
                    recent_notification = Notification.query.filter_by(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type="playtime",
                    ).order_by(Notification.timestamp.desc()).first()

                    if not recent_notification or (
                        datetime.utcnow() - recent_notification.timestamp
                    ).total_seconds() > 600:
                        creator_msg2 = (
                            f"🤑 You received {format_signed(creator_mccc, precision=10)} McCC 💎, "
                            f"{format_signed(creator_fuel, precision=10)} FUEL ⛽, "
                            f"{format_signed(creator_gas, precision=10)} GAS 🛢️ · "
                            f"🌉 Bridge {listen_triad.stabilizer:.0%}"
                        )
                        if creator_savings_line:
                            creator_msg2 = f"{creator_msg2} | {creator_savings_line}"[:255]
                        create_notification(
                            user_id=track.user_id,
                            track_id=track.id,
                            notif_type="playtime",
                            message=f"🎧 {listen_triad.creator_message(track_title=track.title, listener_name=current_user.username)}"[:255],
                            message2=creator_msg2[:255],
                            pentablock_hash=block_hash,
                        )

            try:
                from routes.helpers.play_notifications import notify_track_own_play

                notify_track_own_play(
                    listener_id=current_user.id,
                    track=track,
                    listener_rewards={
                        "mccc": listener_mccc,
                        "fuel": listener_fuel,
                        "gas": listener_gas,
                    },
                    pentablock_hash=block_hash,
                    savings_line=listener_savings_line,
                )
            except Exception:
                logger.debug("own track play notification skipped", exc_info=True)

            safe_commit(db.session)
            try:
                finalize_listen_commit_side_effects(
                    db.session,
                    listen_commit,
                    track_id=track_id,
                    track_title=track.title or "",
                    rewards_flat=rewards_flat,
                )
                safe_commit(db.session)
            except Exception as soul_exc:
                logger.warning("Soul side-effects after listen commit: %s", soul_exc)

        if block_model and I3SubBlock:
            try:
                total_mccc = (
                    Decimal(str(listener_mccc))
                    + Decimal(str(creator_mccc))
                    + Decimal(str(musicchain_tia_mccc_gen))
                )
                total_fuel = (
                    Decimal(str(listener_fuel))
                    + Decimal(str(creator_fuel))
                    + Decimal(str(burned_fuel))
                )
                total_gas = (
                    Decimal(str(listener_gas))
                    + Decimal(str(creator_gas))
                    + Decimal(str(burned_gas))
                )
                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    db.session.add(I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "listening",
                            "user_id": current_user.id,
                            "target_user_id": track_owner.id if track_owner else None,
                            "own_track_play": is_own_track,
                            "active_playback": resolved_playback_leg,
                            "field_boost_level": int(field_boost.get("level", 0) or 0),
                            "field_boost_pct": int(field_boost.get("boost_pct", 0) or 0),
                            "PIA": 0,
                            "TIA": 0,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": "🎵",
                            "source": "listening",
                            "playtime_seconds": commit_seconds,
                            "event_id": listen_commit.event_id,
                            "genealogy": listen_commit.genealogy,
                        },
                    ))
                    safe_commit(db.session)
            except Exception as sub_exc:
                logger.exception("I3SubBlock after listening failed: %s", sub_exc)

        total_mccc_value = listener_mccc + creator_mccc + musicchain_tia_mccc_gen
        total_fuel_value = listener_fuel + creator_fuel + burned_fuel
        total_gas_value = listener_gas + creator_gas + burned_gas

        response_payload = {
            "message": "Playtime and rewards updated; blockchain commit complete.",
            "committed": True,
            "track_id": track_id,
            "own_track_play": is_own_track,
            "active_playback": resolved_playback_leg,
            "field_boost": field_boost,
            "savings_summary": listener_savings_line,
            "resource_savings": economic_snapshot.get("resource_savings", {}),
            "flash_messages": flash_messages,
            "delta_seconds": commit_seconds,
            "delta_seconds_fmt": format_resource(commit_seconds),
            "event_id": listen_commit.event_id,
            "stabilizer": listen_commit.stabilizer,
            "track_totals": {
                "playtime": float(track.playtime or 0.0),
                "time_difference": float(track.time_difference or 0.0),
                **_track_listen_totals_payload(track),
            },
            "user_totals": {
                "playtime": float(user_listening.playtime or 0.0),
                "time_difference": float(user_listening.time_difference or 0.0),
                "listenings": int(user_listening.listenings or 0),
                "last_committed_playtime": float(user_listening.last_committed_playtime or 0.0),
            },
            "rewards": {
                "listener": {
                    "mccc": listener_mccc,
                    "fuel": listener_fuel,
                    "gas": listener_gas,
                },
                "creator": {
                    "mccc": creator_mccc,
                    "fuel": creator_fuel,
                    "gas": creator_gas,
                },
                "chain": {
                    "mccc": musicchain_tia_mccc_gen,
                    "fuel": burned_fuel,
                    "gas": burned_gas,
                },
            },
            "rewards_formatted": {
                "listener": rewards_formatted_nested["listener"],
                "creator": rewards_formatted_nested["creator"],
                "chain": rewards_formatted_nested["chain"],
                "totals": {
                    "McCC": format_resource(total_mccc_value),
                    "FUEL": format_resource(total_fuel_value),
                    "GAS": format_resource(total_gas_value),
                },
            },
            "totals": {
                "McCC": total_mccc_value,
                "FUEL": total_fuel_value,
                "GAS": total_gas_value,
            },
            "totals_formatted": {
                "McCC": format_resource(total_mccc_value),
                "FUEL": format_resource(total_fuel_value),
                "GAS": format_resource(total_gas_value),
            },
            "pentapool_size": pentapool_size,
        }

        if playlist_fee_applied and playlist_owner and playlist:
            response_payload["rewards"]["playlist_owner"] = {
                "user_id": playlist_owner.id,
                "username": playlist_owner.username,
                "playlist_id": playlist.id,
                "playlist_name": playlist.name,
                "mccc": playlist_owner_mccc,
                "fuel": playlist_owner_fuel,
                "gas": playlist_owner_gas,
                "fee_percent": 3,
            }
            response_payload["rewards_formatted"]["playlist_owner"] = {
                "mccc": format_resource(playlist_owner_mccc),
                "fuel": format_resource(playlist_owner_fuel),
                "gas": format_resource(playlist_owner_gas),
            }

        if block_model and new_block:
            response_payload["block"] = {
                "index": new_block.index,
                "db_index": block_model.index,
                "id": block_model.id,
                "hash": new_block.hash,
                "tx_count": 4,
            }
        elif block_model:
            response_payload["block"] = {
                "index": block_model.index,
                "db_index": block_model.index,
                "id": block_model.id,
                "hash": block_model.hash,
                "tx_count": 4,
            }

        if not block_model:
            response_payload["committed"] = False
            response_payload["message"] = "Listening pentablock was not created."
            response_payload["error"] = response_payload["message"]
            return jsonify(response_payload), 500

        try:
            from app import aggregate_daily_data, write_daily_scoreboard_to_db
            cache = getattr(aggregate_daily_data, "_cache", None)
            if isinstance(cache, dict):
                cache.clear()
            write_daily_scoreboard_to_db()
        except Exception as sb_exc:
            logger.warning("Scoreboard refresh after listening block failed: %s", sb_exc)

        log_track_event(
            "playtime.success",
            track_id=response_payload["track_id"],
            user_id=current_user.id,
            delta_seconds=response_payload["delta_seconds"],
            committed=response_payload["committed"],
            pentapool_size=response_payload["pentapool_size"],
            block_id=block_model.id,
        )
        return jsonify(response_payload), 200

    except Exception as exc:
        logger.exception("Failed to commit playtime: %s", exc)
        db.session.rollback()
        return jsonify({"error": "Failed to commit playtime."}), 500


@listening_playtime_bp.route("/api/listening/playback-lease", methods=["POST"])
@login_required
def playback_browser_lease():
    """Ensure only one active listener device (web/mobile/tv) holds playback lease per user."""
    data = request.get_json(silent=True) or {}
    browser_id = (data.get("browser_id") or "").strip()
    action = (data.get("action") or "claim").strip().lower()
    device_kind = (data.get("device_kind") or "web").strip().lower()
    role = (data.get("role") or "listener").strip().lower()
    tv_device_id = (data.get("tv_device_id") or "").strip() or None
    track_id = data.get("track_id")

    if not browser_id:
        return jsonify({"ok": False, "error": "browser_id required"}), 400

    if tv_device_id:
        device_kind = "tv"
    # i3TV+ claims use an ``i3tv-`` browser_id and no device_kind; classify them as TV.
    if device_kind == "web" and not data.get("device_kind") and browser_id.startswith("i3tv-"):
        device_kind = "tv"

    uid = current_user.id
    now = datetime.now(timezone.utc).timestamp()
    durable = _durable_lease_store()

    if role == "remote_controller":
        if durable is not None:
            holder = durable.current_holder(uid)
            if holder and holder.get("client_id") == browser_id:
                durable.release(uid, browser_id)
        else:
            lease = _playback_browser_leases.get(uid)
            if lease and lease.get("browser_id") == browser_id:
                _playback_browser_leases.pop(uid, None)
        return jsonify({
            "ok": False,
            "leader": False,
            "reason": "remote_controller_non_rewarded",
        }), 200

    if device_kind == "tv" and not _tv_playtime_rewards_enabled():
        return jsonify({
            "ok": False,
            "leader": False,
            "reason": "tv_rewards_disabled",
        }), 403

    if action == "release":
        if durable is not None:
            durable.release(uid, browser_id)
        else:
            lease = _playback_browser_leases.get(uid)
            if lease and lease.get("browser_id") == browser_id:
                _playback_browser_leases.pop(uid, None)
        return jsonify({"ok": True, "leader": True}), 200

    if action == "heartbeat":
        if durable is not None:
            res = durable.acquire_or_renew(
                uid,
                browser_id,
                device_kind=device_kind,
                tv_device_id=tv_device_id,
                track_id=track_id,
                ttl_s=_PLAYBACK_LEASE_TTL_SECONDS,
                allow_takeover=False,
                role=role,
            )
            if res.get("allowed"):
                return jsonify({"ok": True, "leader": True}), 200
            return jsonify({"ok": False, "leader": False, "reason": res.get("reason", "not_leader")}), 200
        lease = _playback_browser_leases.get(uid)
        if lease and lease.get("browser_id") == browser_id:
            lease["ts"] = now
            return jsonify({"ok": True, "leader": True}), 200
        return jsonify({"ok": False, "leader": False, "reason": "not_leader"}), 200

    # Explicit claim — take over listener lease for this active playback device.
    if durable is not None:
        res = durable.acquire_or_renew(
            uid,
            browser_id,
            device_kind=device_kind,
            tv_device_id=tv_device_id,
            track_id=track_id,
            ttl_s=_PLAYBACK_LEASE_TTL_SECONDS,
            allow_takeover=True,
            role=role,
        )
        return jsonify({"ok": bool(res.get("allowed")), "leader": bool(res.get("allowed")), "reason": res.get("reason")}), 200

    _playback_browser_leases[uid] = {"browser_id": browser_id, "ts": now, "device_kind": device_kind}
    return jsonify({"ok": True, "leader": True}), 200


@listening_playtime_bp.route("/api/scoreboard/today", methods=["GET"])
@login_required
def scoreboard_today():
    """Live daily totals so the open scoreboard can move after a listening block."""
    from routes.scoreboard.daily_aggregation import aggregate_daily_data, get_today_bounds

    start, end = get_today_bounds()
    data = aggregate_daily_data(start, end, silent=True)
    return jsonify({
        "playtime": float(data.get("playtime") or 0),
        "listens": int(data.get("listens") or 0),
        "interactions": int(data.get("interaction_total") or data.get("interactions") or 0),
        "tracks": int(data.get("tracks") or 0),
        "trades": int(data.get("trades") or 0),
        "trade_delta_mccc": float(data.get("trade_delta_mccc") or 0),
        "trade_delta_fuel": float(data.get("trade_delta_fuel") or 0),
        "trade_delta_gas": float(data.get("trade_delta_gas") or 0),
        "trade_delta_pinteraction": float(data.get("trade_delta_pinteraction") or 0),
        "trade_delta_tinteraction": float(data.get("trade_delta_tinteraction") or 0),
        "trade_pia_count": int(data.get("trade_pia_count") or 0),
        "trade_tia_count": int(data.get("trade_tia_count") or 0),
        "fuel": float(data.get("fuel") or 0),
        "gas": float(data.get("gas") or 0),
        "mccc": float(data.get("mccc") or 0),
        "itc": float(data.get("itc") or 0),
    })


def register_listening_playtime_routes(app):
    """Register legacy /track/<id>/playtime endpoint used by library.js."""
    app.register_blueprint(listening_playtime_bp)
