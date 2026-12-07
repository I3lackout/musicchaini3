"""
Track Interactions (TIA) Routes
Extracted from app.py for better organization and maintainability.

These routes handle user track interactions (TIA) with full economic logic,
blockchain integration, and notifications.
"""

from flask import Blueprint, request, jsonify, session, flash, current_app, send_from_directory
from flask_login import login_required, current_user
from sqlalchemy import func, and_, or_
from datetime import datetime, timedelta, timezone
import logging
import json
import os
import traceback
from uuid import uuid4
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from extensions import db
from blockchain_models import (
    User,
    Track,
    UserLike,
    UserBoost,
    Downloadings,
    UserComments,
    Commentings,
    TrackLikenings,
    TrackFollower,
    TInteraction,
    UserListening,
    UserPurchase,
    MusicChain,
    MusicChainLog,
    Notification,
    TransactionModel,
    BlockModel as _BlockModel,
    create_notification,
)
from blockchain_base import BlockchainBlock
from routes.playtime.legacy_listening import ROLES, RESOURCES, legacy_listening_amounts, listening_payload
from routes.tier.tier_functions import calculate_resource_gain, apply_rewards, resolve_tier, get_tier_transition_snapshots
from routes.constants.constants import TIER_MULTIPLIERS
from routes.helpers.helpers_complete import log_track_event, format_signed, safe_commit
from routes.helpers.thermodynamic_shadow import run_shadow_thermodynamic_pair
from routes.helpers.blockchain_helpers import safe_get_hash, get_previous_hash_from_chain
from utils.decorators import requires_min_resources

try:
    from musicchain.adapters.tia_rewards import (
        commit_tia_interaction,
        compute_tia_transition,
        persist_ecvm_edge_transition,
    )
except ImportError:
    commit_tia_interaction = None
    compute_tia_transition = None
    persist_ecvm_edge_transition = None

try:
    from i3_blockchain_pipeline import I3SubBlock, process_mined_pentablock
except ImportError:
    I3SubBlock = None
    process_mined_pentablock = None

from routes.helpers.guardian_guard import register_guardian_write_guard

# Create blueprint
track_interactions_bp = Blueprint('track_interactions', __name__)
membership_evolution_bp = Blueprint('membership_evolution', __name__)
register_guardian_write_guard(track_interactions_bp, "social", label="Track interaction")

logger = logging.getLogger(__name__)


def _balance_plus(current, delta) -> float:
    """Add balance + reward delta without float/Decimal TypeError."""
    return float(current or 0) + float(delta or 0)


def _interaction_economics_snapshot(action_type, timestamp, listener, creator, actual_rewards):
    """Capture event-time economics so later membership changes cannot rewrite history."""
    iron_listener = SimpleNamespace(tier="Iron")
    iron_creator = SimpleNamespace(tier="Iron")
    iron_rewards = calculate_resource_gain(
        action_type=action_type,
        play_seconds=1,
        listener=iron_listener,
        creator=iron_creator,
        action_time=timestamp,
    )

    def serialize_roles(rewards):
        return {
            role: {resource: float(rewards[role][resource]) for resource in ("mccc", "fuel", "gas")}
            for role in ("listener", "creator", "chain")
        }

    actual = serialize_roles(actual_rewards)
    iron = serialize_roles(iron_rewards)
    listener_tier = resolve_tier(listener, timestamp)
    creator_tier = resolve_tier(creator, timestamp)
    event_listener = SimpleNamespace(tier=listener_tier)
    creator_tier_scenarios = {}
    for candidate_tier in TIER_MULTIPLIERS:
        scenario = calculate_resource_gain(
            action_type=action_type,
            play_seconds=1,
            listener=event_listener,
            creator=SimpleNamespace(tier=candidate_tier),
            action_time=timestamp,
        )
        creator_tier_scenarios[candidate_tier] = {
            resource: float(scenario["creator"][resource])
            for resource in ("mccc", "fuel", "gas")
        }
    return {
        "snapshot_version": 2,
        "economic_snapshot": True,
        "calculation_version": "tiered-resource-gain-v1",
        "action_type": action_type,
        "effective_at": timestamp.isoformat(),
        "membership_at_event": {
            "listener": listener_tier,
            "creator": creator_tier,
        },
        "actual": actual,
        "iron_baseline": iron,
        "creator_tier_scenarios": creator_tier_scenarios,
        "creator_tier_scenario_definition": (
            "Creator tier is varied; listener event-time tier and action inputs are held fixed. "
            "These are event-time counterfactuals, not observed earnings."
        ),
        "delta_vs_iron": {
            role: {
                resource: actual[role][resource] - iron[role][resource]
                for resource in ("mccc", "fuel", "gas")
            }
            for role in ("listener", "creator", "chain")
        },
    }


@membership_evolution_bp.route('/api/user/analytics/overview', methods=['GET'])
@track_interactions_bp.route('/api/user/analytics/overview', methods=['GET'])
@login_required
def user_analytics_overview_native():
    """Return the desktop analytics overview through the registered interaction blueprints."""
    from routes.api.api_routes import user_analytics_overview

    return user_analytics_overview()


@membership_evolution_bp.route('/api/membership-evolution/interactions', methods=['GET'])
@track_interactions_bp.route('/api/membership-evolution/interactions', methods=['GET'])
@login_required
def membership_evolution_interactions():
    """Return this member's immutable TIA snapshots and event-time tier totals."""
    transition_snapshots = get_tier_transition_snapshots(current_user)
    periods = []
    if transition_snapshots:
        first = transition_snapshots[0]
        periods.append({
            "period_id": "membership-period-0",
            "tier": first.get("from_tier", "Unknown"),
            "start_at": None,
            "end_at": first.get("effective_at"),
            "start_time_known": False,
            "attribution_status": "history_start_unknown",
            "upgrade_costs": {},
        })
        for index, transition in enumerate(transition_snapshots):
            periods.append({
                "period_id": f"membership-period-{index + 1}",
                "tier": transition.get("to_tier", "Unknown"),
                "start_at": transition.get("effective_at"),
                "end_at": transition_snapshots[index + 1].get("effective_at") if index + 1 < len(transition_snapshots) else None,
                "start_time_known": True,
                "attribution_status": "tracked_transition_period",
                "upgrade_costs": transition.get("upgrade_costs") or {},
            })
    period_totals = {
        period["period_id"]: {
            **period,
            "interaction_count": 0,
            "claim_count": 0,
            "listening_count": 0,
            "actual": {key: 0.0 for key in ("mccc", "fuel", "gas")},
            "iron_baseline": {key: 0.0 for key in ("mccc", "fuel", "gas")},
            "delta_vs_iron": {key: 0.0 for key in ("mccc", "fuel", "gas")},
            "shop_cash_spent": 0.0,
            "shop_purchase_count": 0,
        }
        for period in periods
    }

    unattributed_period_interactions = 0
    unattributed_period_claims = 0
    unattributed_period_listening_legs = 0

    def find_period_id(event_time, event_tier):
        if not event_time or not periods:
            return None
        event_time = event_time.replace(tzinfo=timezone.utc) if event_time.tzinfo is None else event_time.astimezone(timezone.utc)
        for period in reversed(periods):
            # The first tracked period has no known opening date, but its saved
            # end boundary still lets us attribute event-time snapshots before
            # the first upgrade without pretending we know when membership began.
            if period.get("tier") != event_tier:
                continue
            start = datetime.fromisoformat(period["start_at"]) if period.get("start_at") else None
            end = datetime.fromisoformat(period["end_at"]) if period.get("end_at") else None
            if start and start.tzinfo is None:
                start = start.replace(tzinfo=timezone.utc)
            if end and end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
            if (start is None or event_time >= start) and (end is None or event_time < end):
                return period["period_id"]
        return None

    query = (
        TInteraction.query
        .filter(
            or_(TInteraction.user_id == current_user.id, TInteraction.track_owner_id == current_user.id),
            TInteraction.interaction_type.in_(("like", "boost", "comment", "download", "follow")),
        )
    )
    track_filter = request.args.get("track_id", type=int)
    if track_filter:
        query = query.filter(TInteraction.track_id == track_filter)
    rows = query.order_by(TInteraction.timestamp.asc(), TInteraction.id.asc()).all()
    legacy_transactions = {}
    if any(not (isinstance(row.data, dict) and row.data.get("economic_snapshot")) for row in rows):
        tx_query = TransactionModel.query.filter(
            TransactionModel.tx_type.in_(
                ("tinteraction_like", "tinteraction_boost", "tinteraction_comment",
                 "tinteraction_download", "tinteraction_follow", "tinteraction_track-follow")
            ),
            or_(TransactionModel.from_user == current_user.id, TransactionModel.to_user == current_user.id),
        )
        if track_filter:
            tx_query = tx_query.filter(TransactionModel.track_id == track_filter)
        from collections import Counter, defaultdict
        by_event = defaultdict(list)
        for tx in tx_query:
            tx_type = "tinteraction_follow" if tx.tx_type == "tinteraction_track-follow" else tx.tx_type
            key = (tx.from_user, tx.to_user, tx.track_id, tx_type)
            by_event[key].append(tx)
        matches = {}
        match_counts = Counter()
        for row in rows:
            key = (row.user_id, row.track_owner_id, row.track_id, f"tinteraction_{row.interaction_type}")
            candidates = [
                tx for tx in by_event[key]
                if row.timestamp and tx.timestamp
                and abs((row.timestamp.replace(tzinfo=None) - tx.timestamp.replace(tzinfo=None)).total_seconds()) <= 2
            ]
            if len(candidates) == 1:
                matches[row.id] = candidates[0]
            match_counts.update(tx.id for tx in candidates)
        for row_id, tx in matches.items():
            if match_counts[tx.id] == 1:
                try:
                    payload = json.loads(tx.data or "{}")
                except (TypeError, ValueError):
                    continue
                if isinstance(payload, dict):
                    legacy_transactions[row_id] = payload
    events = []
    totals = {}
    unavailable = 0
    legacy_totals = {resource: Decimal("0") for resource in ("mccc", "fuel", "gas")}
    legacy_iron_totals = dict.fromkeys(legacy_totals, Decimal("0"))
    legacy_actions = {
        "like": "Like", "boost": "Boost", "comment": "Comment",
        "download": "Download", "follow": "TrackFollow",
    }
    iron_user = SimpleNamespace(tier="Iron")
    legacy_counts = dict.fromkeys(legacy_totals, 0)
    legacy_recovered = 0

    for row in rows:
        snapshot = row.data if isinstance(row.data, dict) else {}
        role = "listener" if row.user_id == current_user.id else "creator"
        if not snapshot.get("economic_snapshot"):
            unavailable += 1
            snapshot = {**legacy_transactions.get(row.id, {}), **snapshot}
            prefix = "activist" if role == "listener" else role
            recovered = False
            baseline = None
            for resource in legacy_totals:
                stored = snapshot.get(f"{prefix}_{resource}")
                if stored is None:
                    stored = snapshot.get(f"{role}_{resource}")
                try:
                    amount = Decimal(str(stored))
                except InvalidOperation:
                    continue
                if amount.is_finite():
                    if baseline is None:
                        baseline = calculate_resource_gain(
                            action_type=legacy_actions[row.interaction_type],
                            play_seconds=1,
                            listener=iron_user,
                            creator=iron_user,
                            action_time=row.timestamp,
                        )[role]
                    legacy_totals[resource] += amount
                    legacy_iron_totals[resource] += Decimal(str(baseline[resource]))
                    legacy_counts[resource] += 1
                    recovered = True
            legacy_recovered += int(recovered)
            continue
        tier = snapshot.get("membership_at_event", {}).get(role, "Iron")
        actual = snapshot.get("actual", {}).get(role, {})
        iron = snapshot.get("iron_baseline", {}).get(role, {})
        delta = snapshot.get("delta_vs_iron", {}).get(role, {})
        bucket = totals.setdefault(tier, {
            "event_count": 0,
            "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
        })
        bucket["event_count"] += 1
        for resource in ("mccc", "fuel", "gas"):
            bucket["actual"][resource] += float(actual.get(resource, 0) or 0)
            bucket["iron_baseline"][resource] += float(iron.get(resource, 0) or 0)
            bucket["delta_vs_iron"][resource] += float(delta.get(resource, 0) or 0)
        period_bucket = period_totals.get(find_period_id(row.timestamp, tier))
        if period_bucket:
            period_bucket["interaction_count"] += 1
            for resource in ("mccc", "fuel", "gas"):
                period_bucket["actual"][resource] += float(actual.get(resource, 0) or 0)
                period_bucket["iron_baseline"][resource] += float(iron.get(resource, 0) or 0)
                period_bucket["delta_vs_iron"][resource] += float(delta.get(resource, 0) or 0)
        else:
            unattributed_period_interactions += 1
        events.append({
            "id": row.id,
            "track_id": row.track_id,
            "interaction_type": row.interaction_type,
            "role": role,
            "timestamp": row.timestamp.isoformat() if row.timestamp else None,
            "snapshot": snapshot,
        })

    claim_totals = {}
    claim_rows = [] if track_filter else _BlockModel.query.filter(
        _BlockModel.creator_id == current_user.id,
        _BlockModel.block_type.in_(("daily", "generation", "daily_and_generation")),
    ).order_by(_BlockModel.timestamp.asc(), _BlockModel.id.asc()).all()
    claims_without_snapshot = 0
    claim_projections = {
        tier_name: {"event_count": 0, "total": {key: 0.0 for key in ("mccc", "fuel", "gas")}}
        for tier_name in TIER_MULTIPLIERS
    }
    for claim in claim_rows:
        try:
            claim_data = claim.data if isinstance(claim.data, dict) else json.loads(claim.data or "{}")
        except (TypeError, ValueError):
            claim_data = {}
        snapshot = claim_data.get("membership_economics_snapshot") or {}
        if snapshot.get("snapshot_version") != 1:
            claims_without_snapshot += 1
            continue
        tier = snapshot.get("membership_at_event") or "Iron"
        bucket = claim_totals.setdefault(tier, {
            "event_count": 0,
            "actual": {key: 0.0 for key in ("mccc", "fuel", "gas")},
            "iron_baseline": {key: 0.0 for key in ("mccc", "fuel", "gas")},
            "delta_vs_iron": {key: 0.0 for key in ("mccc", "fuel", "gas")},
        })
        bucket["event_count"] += 1
        actual = snapshot.get("actual") or {}
        iron = snapshot.get("iron_baseline") or {}
        delta = snapshot.get("delta_vs_iron") or {}
        for key in ("mccc", "fuel", "gas"):
            bucket["actual"][key] += float(actual.get(key, 0) or 0)
            bucket["iron_baseline"][key] += float(iron.get(key, 0) or 0)
            bucket["delta_vs_iron"][key] += float(delta.get(key, 0) or 0)
        period_bucket = period_totals.get(find_period_id(claim.timestamp, tier))
        if period_bucket:
            period_bucket["claim_count"] += 1
            for key in ("mccc", "fuel", "gas"):
                period_bucket["actual"][key] += float(actual.get(key, 0) or 0)
                period_bucket["iron_baseline"][key] += float(iron.get(key, 0) or 0)
                period_bucket["delta_vs_iron"][key] += float(delta.get(key, 0) or 0)
        else:
            unattributed_period_claims += 1
        scenarios = snapshot.get("same_claim_tier_scenarios") or {}
        for projected_tier, scenario in scenarios.items():
            if projected_tier not in claim_projections or not isinstance(scenario, dict):
                continue
            projected = claim_projections[projected_tier]
            projected["event_count"] += 1
            for key in ("mccc", "fuel", "gas"):
                projected["total"][key] += float(scenario.get(key, 0) or 0)

    iron_claim_projection = claim_projections.get("Iron", {})
    iron_claim_count = iron_claim_projection.get("event_count", 0)
    iron_claim_per_event = {
        key: iron_claim_projection["total"][key] / iron_claim_count if iron_claim_count else 0.0
        for key in ("mccc", "fuel", "gas")
    }
    for projected in claim_projections.values():
        count = projected["event_count"]
        projected["per_event"] = {
            key: projected["total"][key] / count if count else 0.0
            for key in ("mccc", "fuel", "gas")
        }
        projected["delta_vs_iron_per_event"] = {
            key: projected["per_event"][key] - iron_claim_per_event[key]
            for key in ("mccc", "fuel", "gas")
        }

    listening_groups = {
        key: {
            "commit_count": 0,
            "total_seconds": 0.0,
            "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
        }
        for key in ("favourited", "not_favourited", "unknown_favourite_state")
    }
    listening_by_membership = {}
    creator_listening_by_membership = {}
    thermodynamic_playback = {}
    thermodynamic_field = {
        "event_count": 0,
        "pressure_final_weighted": 0.0,
        "exposure_weighted": 0.0,
        "window_inputs": {key: 0 for key in ("plays", "likes", "boosts", "comments", "follows", "downloads", "triad_commits")},
        "projected_delta_by_role": {role: {resource: 0.0 for resource in ("mccc", "fuel", "gas")} for role in ("listener", "creator", "chain")},
        "role_event_counts": {role: 0 for role in ("listener", "creator")},
    }
    own_track_query = Track.query.filter(Track.user_id == current_user.id, Track.is_deleted == False).with_entities(Track.id, Track.title)
    own_track_rows = own_track_query.all()
    own_track_ids = {track_id for track_id, _title in own_track_rows}
    own_track_titles = {track_id: title for track_id, title in own_track_rows}
    listened_to_track_analytics = {}
    track_favourite_analytics = {}
    personal_listening_tx = db.session.query(TransactionModel.block_id).filter(
        TransactionModel.block_id.isnot(None),
        TransactionModel.user_id == current_user.id,
        TransactionModel.tx_type.in_(("listen_listener", "listen_creator")),
    )
    if track_filter:
        personal_listening_tx = personal_listening_tx.filter(TransactionModel.track_id == track_filter)
    block_owner_conditions = [_BlockModel.user_id == current_user.id]
    if own_track_ids:
        block_owner_conditions.append(_BlockModel.track_id.in_(own_track_ids))
    block_owner = or_(*block_owner_conditions)
    if track_filter:
        block_owner = and_(block_owner, _BlockModel.track_id == track_filter)
    listening_rows_query = _BlockModel.query.filter(
        _BlockModel.block_type == "listenings",
        or_(block_owner, _BlockModel.id.in_(personal_listening_tx)),
    )
    listening_rows = listening_rows_query.order_by(_BlockModel.timestamp.asc(), _BlockModel.id.asc()).all()
    listening_types = ("listen_summary", "listen_listener", "listen_creator")
    block_transactions = {}
    legacy_candidate_ids = []
    for block in listening_rows:
        entries = listening_payload(block.data).get("transactions") or []
        transactions = {
            tx["tx_type"]: tx for tx in entries
            if isinstance(tx, dict) and tx.get("tx_type") in listening_types
        }
        block_transactions[block.id] = transactions
        summary = listening_payload(transactions.get("listen_summary", {}).get("data"))
        if not summary.get("membership_economics_snapshot"):
            legacy_candidate_ids.append(block.id)
    for start in range(0, len(legacy_candidate_ids), 500):
        block_ids = legacy_candidate_ids[start:start + 500]
        for tx in TransactionModel.query.filter(
            TransactionModel.block_id.in_(block_ids), TransactionModel.tx_type.in_(listening_types)
        ).order_by(TransactionModel.id):
            block_transactions[tx.block_id].setdefault(tx.tx_type, tx.to_dict())
    listened_track_ids = {int(row.track_id) for row in listening_rows if row.track_id}
    listened_track_titles = {
        int(track_id): title
        for track_id, title in Track.query.filter(Track.id.in_(listened_track_ids)).with_entities(Track.id, Track.title).all()
    } if listened_track_ids else {}
    listening_snapshot_count = 0
    listening_without_snapshot_count = 0
    legacy_listening_totals = {
        role: {
            "commit_count": 0, "total_seconds": Decimal(0),
            "actual": {}, "iron_baseline": {}, "resource_event_counts": {},
        }
        for role in ROLES
    }
    legacy_recovered_blocks = 0
    for listen_block in listening_rows:
        transactions = block_transactions[listen_block.id]
        snapshot = listening_payload(transactions.get("listen_summary", {}).get("data")).get("membership_economics_snapshot")
        if not isinstance(snapshot, dict) or int(snapshot.get("snapshot_version", 0) or 0) < 1:
            listening_without_snapshot_count += 1
            legs = list(legacy_listening_amounts(transactions, current_user.id))
            legacy_recovered_blocks += bool(legs)
            for role, seconds, actual, iron in legs:
                bucket = legacy_listening_totals[role]
                bucket["commit_count"] += 1
                bucket["total_seconds"] += seconds
                for resource, amount in actual.items():
                    bucket["actual"][resource] = bucket["actual"].get(resource, Decimal(0)) + amount
                    bucket["iron_baseline"][resource] = bucket["iron_baseline"].get(resource, Decimal(0)) + iron[resource]
                    bucket["resource_event_counts"][resource] = bucket["resource_event_counts"].get(resource, 0) + 1
            continue
        listening_snapshot_count += 1
        thermo = snapshot.get("playback_thermodynamics") or {}
        playback_key = f"{thermo.get('active_playback') or 'unknown'} · {thermo.get('video_resolution') or 'audio/no-video'}"
        thermo_bucket = thermodynamic_playback.setdefault(playback_key, {
            "commit_count": 0,
            "total_seconds": 0.0,
            "resource_multiplier_seconds": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            "resource_multipliers": {},
        })
        seconds = float(snapshot.get("play_seconds", 0) or 0)
        if listen_block.track_id in own_track_ids:
            favourite_value = snapshot.get("favourite_at_event")
            favourite_key = "favourited" if favourite_value is True else "not_favourited" if favourite_value is False else "unknown_favourite_state"
            track_row = track_favourite_analytics.setdefault(str(listen_block.track_id), {
                "track_id": listen_block.track_id,
                "track_title": own_track_titles.get(listen_block.track_id) or f"Track {listen_block.track_id}",
                "favourite_groups": {},
            })
            favourite_group = track_row["favourite_groups"].setdefault(favourite_key, {
                "commit_count": 0,
                "total_seconds": 0.0,
                "creator_actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "creator_iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "creator_delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            })
            favourite_group["commit_count"] += 1
            favourite_group["total_seconds"] += seconds
            for resource in ("mccc", "fuel", "gas"):
                favourite_group["creator_actual"][resource] += float(snapshot.get("actual", {}).get("creator", {}).get(resource, 0) or 0)
                favourite_group["creator_iron_baseline"][resource] += float(snapshot.get("iron_baseline", {}).get("creator", {}).get(resource, 0) or 0)
                favourite_group["creator_delta_vs_iron"][resource] += float(snapshot.get("delta_vs_iron", {}).get("creator", {}).get(resource, 0) or 0)
        thermo_bucket["commit_count"] += 1
        thermo_bucket["total_seconds"] += seconds
        for resource in ("mccc", "fuel", "gas"):
            multiplier = float((thermo.get("resource_multipliers") or {}).get(resource, 1.0) or 0)
            thermo_bucket["resource_multiplier_seconds"][resource] += multiplier * seconds
        thermo_bucket["resource_multipliers"] = {
            resource: thermo_bucket["resource_multiplier_seconds"][resource] / thermo_bucket["total_seconds"]
            for resource in ("mccc", "fuel", "gas")
        }
        field_projection = snapshot.get("thermodynamic_field_projection")
        if isinstance(field_projection, dict):
            pressure = float((field_projection.get("state_after_event") or {}).get("pressure_final", 0) or 0)
            thermodynamic_field["event_count"] += 1
            thermodynamic_field["pressure_final_weighted"] += pressure * max(seconds, 0.0)
            thermodynamic_field["exposure_weighted"] += max(seconds, 0.0)
            for key, count in (field_projection.get("window_inputs") or {}).items():
                if key in thermodynamic_field["window_inputs"]:
                    thermodynamic_field["window_inputs"][key] += int(count or 0)
            deltas = field_projection.get("delta_from_actual_by_role") or {}
            if listen_block.user_id == current_user.id:
                thermodynamic_field["role_event_counts"]["listener"] += 1
                for resource in ("mccc", "fuel", "gas"):
                    thermodynamic_field["projected_delta_by_role"]["listener"][resource] += float((deltas.get("listener") or {}).get(resource, 0) or 0)
            if listen_block.track_id in own_track_ids:
                thermodynamic_field["role_event_counts"]["creator"] += 1
                for resource in ("mccc", "fuel", "gas"):
                    thermodynamic_field["projected_delta_by_role"]["creator"][resource] += float((deltas.get("creator") or {}).get(resource, 0) or 0)
        listener_actual = snapshot.get("actual", {}).get("listener", {})
        listener_iron = snapshot.get("iron_baseline", {}).get("listener", {})
        listener_delta = snapshot.get("delta_vs_iron", {}).get("listener", {})
        tier = snapshot.get("membership_at_event", {}).get("listener")
        is_current_user_listener = listen_block.user_id == current_user.id
        if is_current_user_listener:
            favourite_value = snapshot.get("favourite_at_event")
            group_key = "favourited" if favourite_value is True else "not_favourited" if favourite_value is False else "unknown_favourite_state"
            group = listening_groups[group_key]
            group["commit_count"] += 1
            group["total_seconds"] += seconds
            for resource in ("mccc", "fuel", "gas"):
                group["actual"][resource] += float(listener_actual.get(resource, 0) or 0)
                group["iron_baseline"][resource] += float(listener_iron.get(resource, 0) or 0)
                group["delta_vs_iron"][resource] += float(listener_delta.get(resource, 0) or 0)
            listened_track = listened_to_track_analytics.setdefault(str(listen_block.track_id), {
                "track_id": listen_block.track_id,
                "track_title": listened_track_titles.get(int(listen_block.track_id or 0)) or f"Track {listen_block.track_id}",
                "commit_count": 0,
                "total_seconds": 0.0,
                "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "by_membership": {},
            })
            listened_track["commit_count"] += 1
            listened_track["total_seconds"] += seconds
            for resource in ("mccc", "fuel", "gas"):
                listened_track["actual"][resource] += float(listener_actual.get(resource, 0) or 0)
                listened_track["iron_baseline"][resource] += float(listener_iron.get(resource, 0) or 0)
                listened_track["delta_vs_iron"][resource] += float(listener_delta.get(resource, 0) or 0)
            if tier:
                track_tier = listened_track["by_membership"].setdefault(tier, {
                    "commit_count": 0,
                    "total_seconds": 0.0,
                    "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                    "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                    "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                })
                track_tier["commit_count"] += 1
                track_tier["total_seconds"] += seconds
                for resource in ("mccc", "fuel", "gas"):
                    track_tier["actual"][resource] += float(listener_actual.get(resource, 0) or 0)
                    track_tier["iron_baseline"][resource] += float(listener_iron.get(resource, 0) or 0)
                    track_tier["delta_vs_iron"][resource] += float(listener_delta.get(resource, 0) or 0)
        if tier and is_current_user_listener:
            tier_bucket = listening_by_membership.setdefault(tier, {
                "commit_count": 0,
                "total_seconds": 0.0,
                "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            })
            tier_bucket["commit_count"] += 1
            tier_bucket["total_seconds"] += seconds
            for resource in ("mccc", "fuel", "gas"):
                tier_bucket["actual"][resource] += float(listener_actual.get(resource, 0) or 0)
                tier_bucket["iron_baseline"][resource] += float(listener_iron.get(resource, 0) or 0)
                tier_bucket["delta_vs_iron"][resource] += float(listener_delta.get(resource, 0) or 0)
        creator_tier = snapshot.get("membership_at_event", {}).get("creator")
        if creator_tier and listen_block.track_id in own_track_ids:
            creator_actual = snapshot.get("actual", {}).get("creator", {})
            creator_iron = snapshot.get("iron_baseline", {}).get("creator", {})
            creator_delta = snapshot.get("delta_vs_iron", {}).get("creator", {})
            creator_bucket = creator_listening_by_membership.setdefault(creator_tier, {
                "commit_count": 0,
                "total_seconds": 0.0,
                "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            })
            creator_bucket["commit_count"] += 1
            creator_bucket["total_seconds"] += seconds
            for resource in ("mccc", "fuel", "gas"):
                creator_bucket["actual"][resource] += float(creator_actual.get(resource, 0) or 0)
                creator_bucket["iron_baseline"][resource] += float(creator_iron.get(resource, 0) or 0)
                creator_bucket["delta_vs_iron"][resource] += float(creator_delta.get(resource, 0) or 0)
        try:
            effective_at = datetime.fromisoformat(snapshot.get("effective_at")) if snapshot.get("effective_at") else listen_block.timestamp
        except (TypeError, ValueError):
            effective_at = listen_block.timestamp
        listener_period_bucket = period_totals.get(find_period_id(effective_at, tier)) if is_current_user_listener else None
        if listener_period_bucket:
            listener_period_bucket["listening_count"] += 1
            for resource in ("mccc", "fuel", "gas"):
                listener_period_bucket["actual"][resource] += float(listener_actual.get(resource, 0) or 0)
                listener_period_bucket["iron_baseline"][resource] += float(listener_iron.get(resource, 0) or 0)
                listener_period_bucket["delta_vs_iron"][resource] += float(listener_delta.get(resource, 0) or 0)
        elif is_current_user_listener:
            unattributed_period_listening_legs += 1
        creator_period_bucket = period_totals.get(find_period_id(effective_at, creator_tier)) if listen_block.track_id in own_track_ids else None
        if creator_period_bucket:
            creator_actual = snapshot.get("actual", {}).get("creator", {})
            creator_iron = snapshot.get("iron_baseline", {}).get("creator", {})
            creator_delta = snapshot.get("delta_vs_iron", {}).get("creator", {})
            creator_period_bucket["listening_count"] += 1
            for resource in ("mccc", "fuel", "gas"):
                creator_period_bucket["actual"][resource] += float(creator_actual.get(resource, 0) or 0)
                creator_period_bucket["iron_baseline"][resource] += float(creator_iron.get(resource, 0) or 0)
                creator_period_bucket["delta_vs_iron"][resource] += float(creator_delta.get(resource, 0) or 0)
        elif listen_block.track_id in own_track_ids:
            unattributed_period_listening_legs += 1

    for group in [*listening_groups.values(), *listening_by_membership.values(), *creator_listening_by_membership.values()]:
        seconds = group["total_seconds"]
        group["actual_per_minute"] = {
            resource: group["actual"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
    combined_listening_by_membership = {}
    for role, source in (("listener", listening_by_membership), ("creator", creator_listening_by_membership)):
        for tier, group in source.items():
            combined = combined_listening_by_membership.setdefault(tier, {
                "commit_count": 0,
                "total_seconds": 0.0,
                "role_counts": {"listener": 0, "creator": 0},
                "role_seconds": {"listener": 0.0, "creator": 0.0},
                "actual": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "iron_baseline": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
                "delta_vs_iron": {resource: 0.0 for resource in ("mccc", "fuel", "gas")},
            })
            combined["commit_count"] += group["commit_count"]
            combined["total_seconds"] += group["total_seconds"]
            combined["role_counts"][role] += group["commit_count"]
            combined["role_seconds"][role] += group["total_seconds"]
            for resource in ("mccc", "fuel", "gas"):
                combined["actual"][resource] += group["actual"][resource]
                combined["iron_baseline"][resource] += group["iron_baseline"][resource]
                combined["delta_vs_iron"][resource] += group["delta_vs_iron"][resource]
    for group in combined_listening_by_membership.values():
        seconds = group["total_seconds"]
        group["actual_per_minute"] = {
            resource: group["actual"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
        group["delta_vs_iron_per_minute"] = {
            resource: group["delta_vs_iron"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
        group["delta_vs_iron_per_minute"] = {
            resource: group["delta_vs_iron"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
    for track_row in track_favourite_analytics.values():
        for favourite_group in track_row["favourite_groups"].values():
            seconds = favourite_group["total_seconds"]
            favourite_group["creator_actual_per_minute"] = {
                resource: favourite_group["creator_actual"][resource] * 60 / seconds if seconds else 0.0
                for resource in ("mccc", "fuel", "gas")
            }
            favourite_group["creator_delta_vs_iron_per_minute"] = {
                resource: favourite_group["creator_delta_vs_iron"][resource] * 60 / seconds if seconds else 0.0
                for resource in ("mccc", "fuel", "gas")
            }
    for listened_track in listened_to_track_analytics.values():
        seconds = listened_track["total_seconds"]
        listened_track["actual_per_minute"] = {
            resource: listened_track["actual"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
        listened_track["delta_vs_iron_per_minute"] = {
            resource: listened_track["delta_vs_iron"][resource] * 60 / seconds if seconds else 0.0
            for resource in ("mccc", "fuel", "gas")
        }
        for tier_group in listened_track["by_membership"].values():
            tier_seconds = tier_group["total_seconds"]
            tier_group["actual_per_minute"] = {
                resource: tier_group["actual"][resource] * 60 / tier_seconds if tier_seconds else 0.0
                for resource in ("mccc", "fuel", "gas")
            }
            tier_group["delta_vs_iron_per_minute"] = {
                resource: tier_group["delta_vs_iron"][resource] * 60 / tier_seconds if tier_seconds else 0.0
                for resource in ("mccc", "fuel", "gas")
            }

    purchase_rows = UserPurchase.query.filter(
        UserPurchase.user_id == current_user.id,
        func.lower(UserPurchase.balance_type) == "purchase",
    ).all()
    invested_cash = sum(float(row.amount or 0) for row in purchase_rows)
    purchases_unattributed_to_known_period = 0
    for purchase in purchase_rows:
        purchase_time = getattr(purchase, "created_at", None)
        purchase_tier = resolve_tier(current_user, purchase_time) if purchase_time else None
        period_bucket = period_totals.get(find_period_id(purchase_time, purchase_tier)) if purchase_tier else None
        if period_bucket:
            period_bucket["shop_cash_spent"] += float(purchase.amount or 0)
            period_bucket["shop_purchase_count"] += 1
        else:
            purchases_unattributed_to_known_period += 1
    upgrade_spend = {key: 0.0 for key in ("mccc", "fuel", "gas", "money")}
    upgrade_spend_count = 0
    for transition in transition_snapshots:
        costs = transition.get("upgrade_costs") or {}
        if costs:
            upgrade_spend_count += 1
            for key in upgrade_spend:
                upgrade_spend[key] += float(costs.get(key, 0) or 0)
    now_utc = datetime.now(timezone.utc)
    thermodynamic_field["pressure_final_exposure_weighted_average"] = (
        thermodynamic_field["pressure_final_weighted"] / thermodynamic_field["exposure_weighted"]
        if thermodynamic_field["exposure_weighted"] else None
    )
    thermodynamic_field["definition"] = "Track Field Pressure v1 model projection over saved listening snapshots; projected deltas are not ledger payouts."
    thermodynamic_field.pop("pressure_final_weighted", None)
    thermodynamic_field.pop("exposure_weighted", None)
    for period in period_totals.values():
        period["duration_days"] = None
        period["delta_vs_iron_per_day"] = {key: 0.0 for key in ("mccc", "fuel", "gas")}
        period["incremental_resources_per_shop_cash_unit"] = {
            key: (period["delta_vs_iron"][key] / period["shop_cash_spent"])
            if period["shop_cash_spent"] > 0 else None
            for key in ("mccc", "fuel", "gas")
        }
        period["estimated_payback_days_by_resource"] = {key: None for key in ("mccc", "fuel", "gas")}
        if period.get("start_time_known") and period.get("start_at"):
            start_at = datetime.fromisoformat(period["start_at"])
            end_at = datetime.fromisoformat(period["end_at"]) if period.get("end_at") else now_utc
            if start_at.tzinfo is None:
                start_at = start_at.replace(tzinfo=timezone.utc)
            if end_at.tzinfo is None:
                end_at = end_at.replace(tzinfo=timezone.utc)
            duration_days = max(0.0, (end_at - start_at).total_seconds() / 86400.0)
            period["duration_days"] = duration_days
            for resource in ("mccc", "fuel", "gas"):
                delta_per_day = period["delta_vs_iron"][resource] / duration_days if duration_days else 0.0
                period["delta_vs_iron_per_day"][resource] = delta_per_day
                upgrade_cost = float((period.get("upgrade_costs") or {}).get(resource, 0) or 0)
                if upgrade_cost > 0 and delta_per_day > 0:
                    period["estimated_payback_days_by_resource"][resource] = upgrade_cost / delta_per_day

    resource_delta_by_source = {
        "track_interactions": {key: sum(float(row.get("delta_vs_iron", {}).get(key, 0) or 0) for row in totals.values()) for key in ("mccc", "fuel", "gas")},
        "cash_claims": {key: sum(float(row.get("delta_vs_iron", {}).get(key, 0) or 0) for row in claim_totals.values()) for key in ("mccc", "fuel", "gas")},
        "listening": {key: sum(float(row.get("delta_vs_iron", {}).get(key, 0) or 0) for row in [*listening_by_membership.values(), *creator_listening_by_membership.values()]) for key in ("mccc", "fuel", "gas")},
    }
    resource_delta_by_source["combined_snapshot_coverage"] = {
        key: sum(source[key] for source in resource_delta_by_source.values())
        for key in ("mccc", "fuel", "gas")
    }
    for bucket in legacy_listening_totals.values():
        bucket["delta_vs_iron"] = {
            resource: amount - bucket["iron_baseline"][resource]
            for resource, amount in bucket["actual"].items()
        }
    resource_delta_by_source["combined_with_legacy"] = {
        resource: resource_delta_by_source["combined_snapshot_coverage"][resource] + float(
            legacy_totals[resource] - legacy_iron_totals[resource]
            + sum(bucket["delta_vs_iron"].get(resource, Decimal(0)) for bucket in legacy_listening_totals.values())
        )
        for resource in RESOURCES
    }
    resource_delta_per_cash_unit = {
        key: value / invested_cash if invested_cash > 0 else None
        for key, value in resource_delta_by_source["combined_snapshot_coverage"].items()
    }

    return jsonify({
        "snapshot_version": 1,
        "events": events,
        "totals_by_membership": totals,
        "claims_by_membership": claim_totals,
        "claim_counterfactual_by_tier": claim_projections,
        "listening_by_favourite_state": listening_groups,
        "track_favourite_analytics": sorted(track_favourite_analytics.values(), key=lambda item: item["track_title"].lower()),
        "thermodynamic_playback_analytics": thermodynamic_playback,
        "thermodynamic_field_analytics": thermodynamic_field,
        "listening_by_membership": listening_by_membership,
        "combined_listening_by_membership": combined_listening_by_membership,
        "listened_to_track_analytics": sorted(
            listened_to_track_analytics.values(),
            key=lambda item: item["total_seconds"],
            reverse=True,
        ),
        "creator_listening_by_membership": creator_listening_by_membership,
        "listening_snapshot_count": listening_snapshot_count,
        "listening_events_without_snapshots": listening_without_snapshot_count,
        "legacy_listening": {
            "recovered_blocks": legacy_recovered_blocks,
            "unresolved_blocks": listening_without_snapshot_count - legacy_recovered_blocks,
            "by_role": legacy_listening_totals,
        },
        "favourite_analytics_definition": "Passive comparison of listener resource flows per active listening minute; favourites create no micro-transaction.",
        "investment_efficiency": {
            "shop_cash_spent": invested_cash,
            "purchase_count": len(purchase_rows),
            "cash_unit": "money_balance_units",
            "membership_upgrade_spend": upgrade_spend,
            "membership_upgrades_with_cost_snapshots": upgrade_spend_count,
            "incremental_resources_vs_iron": resource_delta_by_source,
            "incremental_resources_per_shop_cash_unit": resource_delta_per_cash_unit,
            "break_even_value": None,
            "break_even_status": "Resource-to-cash valuation by event time is not available; no EUR-equivalent ROI is inferred.",
        },
        "claim_snapshot_count": sum(row["event_count"] for row in claim_totals.values()),
        "claim_events_without_snapshots": claims_without_snapshot,
        "membership_transitions": transition_snapshots,
        "membership_periods": list(period_totals.values()),
        "shop_purchases_unattributed_to_known_period": purchases_unattributed_to_known_period,
        "events_unattributed_to_known_period": {
            "interactions": unattributed_period_interactions,
            "claims": unattributed_period_claims,
            "listening_resource_legs": unattributed_period_listening_legs,
        },
        "snapshot_event_count": len(events),
        "historical_events_without_snapshots": unavailable,
        "legacy_interaction_totals": {
            "events_with_amounts": legacy_recovered,
            "events_without_amounts": unavailable - legacy_recovered,
            "actual": {
                resource: str(amount) if legacy_counts[resource] else None
                for resource, amount in legacy_totals.items()
            },
            "resource_event_counts": legacy_counts,
            "iron_baseline": {
                resource: str(amount) if legacy_counts[resource] else None
                for resource, amount in legacy_iron_totals.items()
            },
            "delta_vs_iron": {
                resource: str(amount - legacy_iron_totals[resource]) if legacy_counts[resource] else None
                for resource, amount in legacy_totals.items()
            },
        },
    })


@membership_evolution_bp.route('/api/profile/username/<username>/performance', methods=['GET'])
@track_interactions_bp.route('/api/profile/username/<username>/performance', methods=['GET'])
@login_required
def profile_performance_by_username(username):
    """Public-profile-safe performance summary resolved by username."""
    profile_user = User.query.filter_by(username=username, is_deleted=False).first()
    if not profile_user:
        return jsonify({'error': 'Profile not found'}), 404
    return profile_performance(profile_user.id)


@membership_evolution_bp.route('/api/profile/<int:profile_id>/performance', methods=['GET'])
@track_interactions_bp.route('/api/profile/<int:profile_id>/performance', methods=['GET'])
@login_required
def profile_performance(profile_id):
    """Public-profile-safe Top Chainers summary based on track data and saved snapshots."""
    profile_user = db.session.get(User, profile_id)
    if not profile_user or getattr(profile_user, 'is_deleted', False):
        return jsonify({'error': 'Profile not found'}), 404

    # Public activity comparison: viewed profile, visitor, favourite creators and a
    # smaller-audience creator from the visitor's own listening graph. Values are activity metrics;
    # private balances and advertiser budgets are deliberately excluded.
    from blockchain_models import (
        PInteraction, StreamInteraction, LiveSession, LiveSessionView,
        AIAExchange, AdvertisingView, AdvertisingCampaign, Advertiser,
    )

    def public_activity(user):
        uid = int(user.id)
        owned_tracks = Track.query.filter(Track.user_id == uid, Track.is_deleted == False)
        track_count = owned_tracks.count()
        received_tia = TInteraction.query.filter(TInteraction.track_owner_id == uid).count()
        given_tia = TInteraction.query.filter(TInteraction.user_id == uid).count()
        received_pia = PInteraction.query.filter(PInteraction.target_user_id == uid).count()
        given_pia = PInteraction.query.filter(PInteraction.user_id == uid).count()

        host_ids = db.session.query(LiveSession.id).filter(LiveSession.host_id == uid).subquery()
        sia_given = StreamInteraction.query.filter(StreamInteraction.user_id == uid).count()
        sia_points_given = db.session.query(func.coalesce(func.sum(StreamInteraction.points), 0.0)).filter(
            StreamInteraction.user_id == uid
        ).scalar() or 0
        hosted_sia = StreamInteraction.query.join(
            LiveSession, LiveSession.id == StreamInteraction.session_id
        ).filter(LiveSession.host_id == uid)
        sia_received = hosted_sia.count()
        sia_points_received = db.session.query(func.coalesce(func.sum(StreamInteraction.points), 0.0)).join(
            LiveSession, LiveSession.id == StreamInteraction.session_id
        ).filter(LiveSession.host_id == uid).scalar() or 0
        live_host_seconds = db.session.query(func.coalesce(func.sum(LiveSessionView.seconds_viewed), 0.0)).filter(
            LiveSessionView.session_id.in_(host_ids)
        ).scalar() or 0
        live_view_seconds = db.session.query(func.coalesce(func.sum(LiveSessionView.seconds_viewed), 0.0)).filter(
            LiveSessionView.user_id == uid
        ).scalar() or 0

        aia_viewer_count = AIAExchange.query.filter(AIAExchange.user_id == uid, AIAExchange.role == 'viewer').count()
        aia_creator_count = AIAExchange.query.filter(AIAExchange.user_id == uid, AIAExchange.role == 'creator').count()
        ad_views = AdvertisingView.query.filter(AdvertisingView.user_id == uid)
        ad_count = ad_views.count()
        ad_seconds = db.session.query(func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0)).filter(
            AdvertisingView.user_id == uid
        ).scalar() or 0
        ad_creator_views = db.session.query(func.count(AdvertisingView.id)).join(
            AdvertisingCampaign, AdvertisingCampaign.id == AdvertisingView.campaign_id
        ).join(Advertiser, Advertiser.id == AdvertisingCampaign.advertiser_id).filter(
            Advertiser.user_id == uid
        ).scalar() or 0

        # Playlist earning windows expose activity volume only, never resource totals.
        try:
            from routes.track.track_routes import PlaylistEarningsWindow
            lia_rows = PlaylistEarningsWindow.query.filter(PlaylistEarningsWindow.user_id == uid)
            lia_count = lia_rows.count()
            lia_seconds = db.session.query(func.coalesce(func.sum(PlaylistEarningsWindow.total_playlist_seconds), 0.0)).filter(
                PlaylistEarningsWindow.user_id == uid
            ).scalar() or 0
            lia_tracks = db.session.query(func.coalesce(func.sum(PlaylistEarningsWindow.tracks_played), 0)).filter(
                PlaylistEarningsWindow.user_id == uid
            ).scalar() or 0
        except Exception:
            # Keep profile comparisons available if the optional playlist module is
            # unavailable in a deployment; report LIA as uncovered below.
            lia_count, lia_seconds, lia_tracks = 0, 0, 0

        from routes.user.listening_stats import listening_stats_for_user
        resolved_listening = listening_stats_for_user(user)

        return {
            'id': uid,
            'username': user.username,
            'profile_picture_path': getattr(user, 'profile_picture_path', None),
            'membership_tier': resolve_tier(user),
            'track_count': track_count,
            'listening': {
                'given_count': int(resolved_listening.get('total_given_listenings') or getattr(user, 'user_total_given_listenings', 0) or 0),
                'given_seconds': float(resolved_listening.get('total_given_playtime') or getattr(user, 'user_total_given_playtime', 0) or 0),
                'received_count': int(resolved_listening.get('total_received_listenings') or getattr(user, 'user_total_received_listenings', 0) or 0),
                'received_seconds': float(resolved_listening.get('total_received_playtime') or getattr(user, 'user_total_received_playtime', 0) or 0),
            },
            'interactions': {'tia_given': given_tia, 'tia_received': received_tia,
                             'pia_given': given_pia, 'pia_received': received_pia},
            'live': {'sia_given': sia_given, 'sia_received': sia_received,
                     'sia_points_given': float(sia_points_given), 'sia_points_received': float(sia_points_received),
                     'host_watch_seconds': float(live_host_seconds), 'viewer_seconds': float(live_view_seconds)},
            'aia': {'viewer_exchanges': aia_viewer_count, 'creator_exchanges': aia_creator_count,
                    'exchanges': aia_viewer_count + aia_creator_count},
            'ads': {'views': ad_count, 'creator_campaign_views': int(ad_creator_views),
                    'seconds_viewed': float(ad_seconds)},
            'playlist_lia': {'earning_windows': lia_count, 'playlist_seconds': float(lia_seconds),
                             'tracks_played': int(lia_tracks)},
            'coverage': {
                'listening': 'profile counters; duration is cumulative',
                'tia': 'event records; historic economic snapshots may be incomplete',
                'pia': 'event records', 'sia_live': 'viewer interactions, host interactions and watch records',
                'aia': 'viewer and creator exchange records', 'ads': 'viewer views and campaign creator view records',
                'playlist_lia': 'playlist earning windows; legacy coverage may be incomplete',
            },
        }

    comparison_profiles = [{'relation': 'viewed_profile', **public_activity(profile_user)}]
    visitor = db.session.get(User, int(current_user.id))
    if visitor:
        comparison_profiles.append({'relation': 'you', **public_activity(visitor)})

        # Use the visitor's actual playtime graph to find familiar creators.
        heard_rows = db.session.query(
            Track.user_id.label('creator_id'),
            func.coalesce(func.sum(UserListening.playtime), 0.0).label('seconds'),
        ).join(Track, Track.id == UserListening.track_id).filter(
            UserListening.user_id == visitor.id,
            Track.user_id != visitor.id,
            Track.is_deleted == False,
        ).group_by(Track.user_id).order_by(func.sum(UserListening.playtime).desc()).limit(30).all()
        heard_ids = [int(row.creator_id) for row in heard_rows]
        if heard_ids:
            heard_users = {int(u.id): u for u in User.query.filter(
                User.id.in_(heard_ids), User.is_deleted == False
            ).all()}
            audience_counts = dict(db.session.query(
                Track.user_id, func.coalesce(func.sum(Track.listenings), 0)
            ).filter(Track.user_id.in_(heard_ids), Track.is_deleted == False).group_by(Track.user_id).all())
            candidates = [heard_users[uid] for uid in heard_ids if uid in heard_users and uid != profile_id]
            most_heard_ids = [int(row.creator_id) for row in heard_rows if int(row.creator_id) != profile_id][:1]
            for uid in most_heard_ids:
                peer = heard_users.get(uid)
                if peer and uid != profile_id and all(item.get('id') != uid for item in comparison_profiles):
                    comparison_profiles.append({'relation': 'favourite_creator', **public_activity(peer)})
            established = max(
                (peer for peer in candidates if int(peer.id) not in most_heard_ids),
                key=lambda peer: (int(audience_counts.get(int(peer.id), 0) or 0), int(peer.id)),
                default=None,
            )
            if established and all(item.get('id') != int(established.id) for item in comparison_profiles):
                comparison_profiles.append({'relation': 'established_creator_you_listen_to', **public_activity(established)})
            newcomer = min(
                (peer for peer in candidates if int(peer.id) not in most_heard_ids and (not established or int(peer.id) != int(established.id))),
                key=lambda peer: (int(audience_counts.get(int(peer.id), 0) or 0), int(peer.id)),
                default=None,
            )
            if newcomer and all(item.get('id') != int(newcomer.id) for item in comparison_profiles):
                comparison_profiles.append({'relation': 'smaller_audience_creator_you_listen_to', **public_activity(newcomer)})

    tier_totals = {}
    resource_names = ('mccc', 'fuel', 'gas')
    projected_totals = {
        tier: {'event_count': 0, 'total': {key: 0.0 for key in resource_names}}
        for tier in TIER_MULTIPLIERS
    }
    interaction_query = TInteraction.query.filter(
        TInteraction.track_owner_id == profile_id,
        TInteraction.interaction_type.in_(('like', 'boost', 'comment', 'download', 'follow')),
    )
    event_count = interaction_query.count()
    snapshot_count = 0
    for row in interaction_query.order_by(TInteraction.timestamp.asc(), TInteraction.id.asc()).yield_per(500):
        snapshot = row.data if isinstance(row.data, dict) else {}
        if not snapshot.get('economic_snapshot'):
            continue
        snapshot_count += 1
        scenarios = snapshot.get('creator_tier_scenarios') or {}
        if snapshot.get('snapshot_version', 0) >= 2 and scenarios:
            for projected_tier in TIER_MULTIPLIERS:
                scenario = scenarios.get(projected_tier)
                if not isinstance(scenario, dict):
                    continue
                target = projected_totals[projected_tier]
                target['event_count'] += 1
                for resource in resource_names:
                    target['total'][resource] += float(scenario.get(resource, 0) or 0)
        tier = snapshot.get('membership_at_event', {}).get('creator')
        actual = snapshot.get('actual', {}).get('creator', {})
        iron = snapshot.get('iron_baseline', {}).get('creator', {})
        if not tier:
            continue
        bucket = tier_totals.setdefault(tier, {
            'event_count': 0,
            'first_event_at': row.timestamp.isoformat() if row.timestamp else None,
            'last_event_at': row.timestamp.isoformat() if row.timestamp else None,
            'actual': {key: 0.0 for key in resource_names},
            'iron_baseline': {key: 0.0 for key in resource_names},
            'delta_vs_iron': {key: 0.0 for key in resource_names},
        })
        bucket['event_count'] += 1
        if row.timestamp:
            bucket['last_event_at'] = row.timestamp.isoformat()
        for resource in resource_names:
            actual_value = float(actual.get(resource, 0) or 0)
            iron_value = float(iron.get(resource, 0) or 0)
            bucket['actual'][resource] += actual_value
            bucket['iron_baseline'][resource] += iron_value
            bucket['delta_vs_iron'][resource] += actual_value - iron_value

    for bucket in tier_totals.values():
        count = max(1, bucket['event_count'])
        bucket['per_event'] = {
            measure: {resource: value / count for resource, value in values.items()}
            for measure, values in (
                ('actual', bucket['actual']),
                ('iron_baseline', bucket['iron_baseline']),
                ('delta_vs_iron', bucket['delta_vs_iron']),
            )
        }

    iron_projection = projected_totals.get('Iron', {})
    iron_count = iron_projection.get('event_count', 0)
    iron_per_event = {
        resource: iron_projection['total'][resource] / iron_count if iron_count else 0.0
        for resource in resource_names
    }
    for bucket in projected_totals.values():
        count = bucket['event_count']
        bucket['per_event'] = {
            resource: bucket['total'][resource] / count if count else 0.0
            for resource in resource_names
        }
        bucket['delta_vs_iron_per_event'] = {
            resource: bucket['per_event'][resource] - iron_per_event[resource]
            for resource in resource_names
        }

    from routes.user.listening_stats import track_listening_stats_map

    all_creator_tracks = (
        Track.query.filter(Track.user_id == profile_id, Track.is_deleted == False)
        .all()
    )
    track_stats = track_listening_stats_map(
        [int(t.id) for t in all_creator_tracks],
        {int(t.id): int(t.listenings or 0) for t in all_creator_tracks},
    )
    tracks = sorted(
        all_creator_tracks,
        key=lambda t: (
            track_stats.get(int(t.id), {}).get('total_listenings', int(t.listenings or 0)),
            float(t.playtime or 0),
            -int(t.id),
        ),
        reverse=True,
    )[:5]
    best_tracks = [{
        'id': track.id,
        'title': track.title,
        'artist': track.artistname or profile_user.username,
        'listenings': int(track_stats.get(int(track.id), {}).get('total_listenings', int(track.listenings or 0))),
        'unique_listeners': int(track_stats.get(int(track.id), {}).get('unique_listeners', 0)),
        'playtime_seconds': float(track.playtime or 0),
        'likes': int(track.like_count or 0),
        'boosts': int(track.boost_count or 0),
        'comments': int(track.comment_count or 0),
        'follows': int(track.track_followers_count or 0),
        'downloads': int(track.downloads_count or 0),
        'uploaded_at': track.uploaded_at.isoformat() if track.uploaded_at else None,
    } for track in tracks]

    return jsonify({
        'profile': {
            'id': profile_user.id,
            'username': profile_user.username,
            'membership_tier': resolve_tier(profile_user),
            'track_count': Track.query.filter(Track.user_id == profile_id, Track.is_deleted == False).count(),
        },
        'top_tracks_metric': 'listenings',
        'best_charting_tracks': best_tracks,
        'creator_snapshot_event_count': snapshot_count,
        'creator_events_without_snapshot': max(0, event_count - snapshot_count),
        'membership_comparison': tier_totals,
        'counterfactual_membership_comparison': {
            'definition': 'Same saved creator-side events modeled with each creator tier; the listener tier at event time is held fixed. These values are projections, not actual historical earnings.',
            'calculation_version': 'tiered-resource-gain-v1',
            'projected_event_count': iron_count,
            'excluded_legacy_events': max(0, snapshot_count - iron_count),
            'tiers': projected_totals,
        },
        'profile_comparison': comparison_profiles,
        'profile_comparison_definition': (
            'Public activity comparison: the viewed profile, you, creators you listen to most, '
            'and a smaller-audience creator from your listening graph. Metrics are event counts or '
            'time totals, not a synthetic efficiency score. Legacy gaps are possible; these activity '
            'totals do not claim event-time membership attribution or complete historical economics.'
        ),
        'efficiency_definition': 'Actual, Iron baseline and delta per saved creator-side TIA event; no wallet balances or synthetic score.',
    })


@track_interactions_bp.route('/like_track', methods=['POST'])
@track_interactions_bp.route('/like/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def like_track(track_id=None):
    """Handle track like interaction with full economic logic."""
    try:
        # Get track_id from JSON, form, or URL param
        if track_id is None:
            if request.is_json:
                data = request.get_json()
                track_id = data.get('track_id')
            else:
                track_id = request.form.get('track_id')

        if not track_id:
            return jsonify({'error': 'Track ID is required'}), 400

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("like.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)

        # --- ONE BOOST PER WEEK CHECK ---
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_like = db.session.query(UserLike).filter(
            UserLike.track_id == track_id,
            UserLike.user_id == current_user.id,
            UserLike.timestamp >= one_week_ago
        ).first()

        if recent_like:
            flash('⚠️ You can only like this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only like once per week',
                'message': 'You can only like this track once per week.'
            }), 403

        if track.user_id == current_user.id:
            flash('⚠️ Cannot like your own Track.', 'warning')
            return jsonify({'error': 'Cannot like your own Track'}), 400

        # Check user balances
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TInteractions available.', 'warning')
            return jsonify({'error': 'Not enough TInteractions available'}), 400

        if current_user.fuel_balance <= 0.0085:
            flash('⚠️ Not enough FUEL available.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400

        # Get track owner for gas balance check
        track_owner = User.query.get(track.user_id)
        if not track_owner:
            return jsonify({'error': 'Track owner not found'}), 404

        if (track_owner.gas_balance or 0) <= 0.0028:
            flash('⚠️ Creator has not enough GAS available.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        # Prevent duplicate likes
        existing_like = db.session.query(UserLike).filter_by(user_id=current_user.id, track_id=track_id).first()
        if existing_like:
            return jsonify({'error': 'Already liked'}), 400

        with db.session.no_autoflush:
            user_like = db.session.query(UserLike).filter_by(user_id=current_user.id, track_id=track_id).first()

        if user_like:
            user_like.like_count = (user_like.like_count or 0) + 1
            user_like.last_liked = datetime.utcnow()
        else:
            user_like = UserLike(
                user_id=current_user.id,
                track_id=track_id,
                like_count=1,
                last_liked=datetime.utcnow(),
                timestamp=datetime.utcnow()
            )
            db.session.add(user_like)

        db.session.flush()

        db.session.add(TrackLikenings(user_id=current_user.id, track_id=track_id, timestamp=datetime.utcnow()))

        track.like_count = (track.like_count or 0) + 1

        # --- Tier-aware rewards -------------------------------------------------
        target_user = db.session.get(User, track.user_id)
        if not target_user:
            return jsonify({'error': 'Target user not found'}), 404

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        current_user.tinteraction_balance = (current_user.tinteraction_balance or 0) - 1

        tier_rewards = calculate_resource_gain(
            action_type="Like",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )
        listener_preview = tier_rewards["listener"]
        creator_preview = tier_rewards["creator"]

        if _balance_plus(current_user.fuel_balance, listener_preview["fuel"]) < 0:
            flash('⚠️ Not enough FUEL available after applying tier rewards.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400
        if _balance_plus(current_user.gas_balance, listener_preview["gas"]) < 0:
            flash('⚠️ Not enough GAS available after applying tier rewards.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400
        if _balance_plus(target_user.gas_balance, creator_preview["gas"]) < 0:
            flash('⚠️ Creator has not enough GAS available.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400


        if not commit_tia_interaction:
            raise RuntimeError("ECVM commit_tia_interaction not available")

        tier_rewards, _ecvm_edge, _ecvm_transition = commit_tia_interaction(
            db.session,
            action_type="Like",
            play_seconds=1,
            listener=current_user,
            creator=target_user,
            musicchain=musicchain,
        )

        listener_rewards = {k: float(v) for k, v in tier_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in tier_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in tier_rewards["chain"].items()}

        current_app.logger.info(
            "🎯 Like rewards | track=%s | listener_badge=%s | creator_badge=%s | listener=%s | creator=%s | chain=%s",
            track.id,
            getattr(current_user, "badge", "Iron"),
            getattr(track_owner, "badge", "Iron"),
            listener_rewards,
            creator_rewards,
            chain_rewards
        )

        listener_mccc_total = listener_rewards["mccc"]
        listener_fuel_total = listener_rewards["fuel"]
        listener_gas_total = listener_rewards["gas"]

        creator_mccc_total = creator_rewards["mccc"]
        creator_fuel_total = creator_rewards["fuel"]
        creator_gas_total = creator_rewards["gas"]

        chain_mccc_total = chain_rewards["mccc"]
        chain_fuel_total = chain_rewards["fuel"]
        chain_gas_total = chain_rewards["gas"]

        reward = {
            'fuel': listener_fuel_total + creator_fuel_total,
            'gas': listener_gas_total + creator_gas_total,
            'mccc': listener_mccc_total + creator_mccc_total
        }

        MUSICCHAIN_TIA_MCCC_GEN = Decimal(str(chain_mccc_total))

        listener_mccc_fmt = format_signed(listener_mccc_total)
        listener_fuel_fmt = format_signed(listener_fuel_total)
        listener_gas_fmt = format_signed(listener_gas_total)
        creator_mccc_fmt = format_signed(creator_mccc_total)
        creator_fuel_fmt = format_signed(creator_fuel_total)
        creator_gas_fmt = format_signed(creator_gas_total)
        chain_mccc_fmt = format_signed(chain_mccc_total)
        chain_fuel_fmt = format_signed(chain_fuel_total)
        chain_gas_fmt = format_signed(chain_gas_total)

        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track_id,
            fuel_delta=chain_fuel_total,
            gas_delta=chain_gas_total,
            mccc_delta=float(MUSICCHAIN_TIA_MCCC_GEN),
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        user = User.query.get(track.user_id) if track.user_id else None

        if user is None:
            return jsonify(success=False, message="User not found"), 404

        if user.id != current_user.id:  # compare actual IDs
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='liked'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    interaction_notif = create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='liked',
                        message=f"💖 {current_user.username} liked your Track '{track.title}' for now a Total of {track.like_count} Likes! 💖",
                        message2=(
                            f"🔥 You, {user.username} {creator_mccc_fmt} McCC 🤑💎, "
                            f"{creator_fuel_fmt} FUEL ⛽, {creator_gas_fmt} GAS 🛢️ from this like."
                        )
                    )

        try:
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track_id, 'like', creator_user=target_user)
        except Exception:
            pass

        safe_commit(db.session)

        # Optionally: get updated liked track IDs for current user
        liked_track_ids = [tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=current_user.id).all()]

        # Log the like interaction
        interaction_timestamp = datetime.now(timezone.utc)
        new_tinteraction = TInteraction(
            user_id=user.id,
            track_id=track_id,
            track_owner_id=track.user_id,
            interaction_type='like',
            timestamp=interaction_timestamp,
            data=_interaction_economics_snapshot(
                "Like", interaction_timestamp, current_user, target_user,
                {"listener": listener_rewards, "creator": creator_rewards, "chain": chain_rewards},
            ),
        )
        db.session.add(new_tinteraction)
        safe_commit(db.session)

        run_shadow_thermodynamic_pair(
            actor_user_id=current_user.id,
            target_user_id=track.user_id,
            event_type="like",
            actor_rewards=listener_rewards,
            target_rewards=creator_rewards,
            track_id=track_id,
            extra_event_data={"interaction_type": "like"},
        )

        flash(
            f"You liked 💖 (-1 TIA) "
            f"{listener_mccc_fmt} McCC | {listener_fuel_fmt} FUEL | {listener_gas_fmt} GAS for you ~ "
            f"{track_owner.username} {creator_mccc_fmt} McCC | {creator_fuel_fmt} FUEL | {creator_gas_fmt} GAS ~ "
            f"MusicChain {chain_mccc_fmt} McCC | {chain_fuel_fmt} FUEL | {chain_gas_fmt} GAS",
            "success"
        )

        target_user = User.query.get(track.user_id) if track.user_id else None  # Get the owner of the track

        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_fuel_total,
            'activist_gas': listener_gas_total,
            'activist_mccc': listener_mccc_total,
            'creator_fuel': creator_fuel_total,
            'creator_gas': creator_gas_total,
            'creator_mccc': creator_mccc_total,
            'burned_fuel': chain_fuel_total,
            'burned_gas': chain_gas_total,
            'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
            'FUEL': reward['fuel'],
            'GAS': reward['gas'],
            'McCC': reward['mccc'],
            'TIA': -1,
            'interaction': 'like',
            'emoji': '💖',
            'track_title': track.title,
            'track_id': track.id
        }

        if compute_tia_transition:
            try:
                ecvm_edge, ecvm_transition, _ = compute_tia_transition(
                    action_type="Like",
                    play_seconds=1,
                    listener=current_user,
                    creator=track_owner,
                )
                tx_payload["ecvm"] = {
                    "edge": ecvm_edge,
                    "transition": ecvm_transition,
                }

                if persist_ecvm_edge_transition:
                    persist_ecvm_edge_transition(
                        db.session,
                        edge=ecvm_edge,
                        transition=ecvm_transition,
                        edge_hash=None,
                    )
            except Exception as ecvm_exc:
                current_app.logger.warning("ECVM transition build failed for like: %s", ecvm_exc)

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount=float(creator_mccc_total),
            tx_type='tinteraction_like',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        blockchain = getattr(current_app, "blockchain", None)
        block_model = None

        if blockchain:
            try:
                # Get previous_hash using the safe function that never defaults to "0"
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except ValueError:
                    # If no blocks exist (genesis case), use "0"
                    previous_hash = "0"
                
                try:
                    last_block = blockchain.get_last_block()
                except IndexError:
                    last_block = None
                
                last_proof = last_block.proof if last_block else 0
                chain_index = (last_block.index + 1) if last_block else 1

                block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

                new_block = BlockchainBlock(
                    index=chain_index,
                    timestamp=tx_timestamp,
                    transactions=block_transactions,
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof),
                    block_type="interactions",
                    creator_id=current_user.id
                )
                new_block.hash = new_block.compute_hash()
                blockchain.add_block(new_block)

                latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=safe_get_hash(new_block),
                    data=json.dumps(new_block.to_dict())
                )
                db.session.add(block_model)
                db.session.flush()

                tx.block_id = block_model.id
                db.session.add(tx)

                if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool = {
                        "listenings": [],
                        "interactions": [],
                        "generations": [],
                        "trades": [],
                        "shop": [],
                        "advertising": [],
                        "live_sessions": [],
                    }
                blockchain.pentapool.setdefault("interactions", [])
                blockchain.pentapool["interactions"].append(block_transactions[0])
                current_app.logger.info(
                    "🔗 Like blockchain commit | track=%s | block_index=%s | db_index=%s | tx_id=%s",
                    track.id,
                    new_block.index,
                    block_model.index,
                    tx.id
                )

            except Exception as chain_exc:
                current_app.logger.exception("❌ Like blockchain pipeline failure: %s", chain_exc)
                block_model = None

        if block_model is None:
            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
            fallback_hash = str(uuid4())
            
            # Get previous_hash using the safe function that never defaults to "0"
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                # If no blocks exist (genesis case), use "0"
                previous_hash = "0"
            
            block_model = _BlockModel(
                index=fallback_index,
                timestamp=tx_timestamp,
                previous_hash=previous_hash,
                proof="0",
                block_type="interactions",
                creator_id=current_user.id,
                hash=fallback_hash,
                data=json.dumps({
                    "transactions": [tx_payload],
                    "previous_hash": previous_hash,
                    "fallback": True
                })
            )
            db.session.add(block_model)
            db.session.flush()
            tx.block_id = block_model.id
            db.session.add(tx)
            current_app.logger.info(
                "🪙 Like fallback block created | track=%s | db_index=%s | tx_id=%s",
                track.id,
                block_model.index,
                tx.id
            )

        if 'interaction_notif' in locals() and interaction_notif and block_model and getattr(block_model, 'hash', None):
            interaction_notif.pentablock_hash = block_model.hash

        safe_commit(db.session)

        if blockchain and hasattr(blockchain, 'try_auto_mine'):
            try:
                mined_block = blockchain.try_auto_mine()
                if mined_block:
                    process_mined_pentablock(mined_block)
                    current_app.logger.info(
                        "✅ Auto-mined like block processed | track=%s | block_id=%s",
                        track.id,
                        getattr(mined_block, "id", "unknown")
                    )
            except Exception as auto_exc:
                current_app.logger.exception("⚠️ Auto-mine after like failed: %s", auto_exc)

        current_app.logger.info(f"[TInteraction] Like transaction recorded for track {track.id}")
        if blockchain and hasattr(blockchain, "pentapool"):
            current_app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool.get('interactions', []))}")

        if block_model:
            try:
                total_mccc = Decimal(str(listener_mccc_total + creator_mccc_total + chain_mccc_total))
                total_fuel = listener_fuel_total + creator_fuel_total + chain_fuel_total
                total_gas = listener_gas_total + creator_gas_total + chain_gas_total

                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "like",
                            "user_id": current_user.id,
                            "target_user_id": target_user.id,
                            "PIA": 0,
                            "TIA": -1,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": '💖',
                            "source": "tinteraction"
                        }
                    )
                    db.session.add(i3_subblock)
                    safe_commit(db.session)
                    try:
                        process_mined_pentablock(block_model)
                    except Exception as i3_exc:
                        current_app.logger.exception("⚠️ Failed to process like Pentablock %s: %s", block_model.id, i3_exc)
                    else:
                        current_app.logger.info(
                            "🎵 Like subblock saved | track=%s | pentablock_id=%s | totals={McCC:%s,FUEL:%s,GAS:%s}",
                            track.id,
                            block_model.id,
                            float(total_mccc),
                            total_fuel,
                            total_gas
                        )
            except Exception as e:
                current_app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        log_track_event(
            "like.success",
            track_id=track_id,
            user_id=current_user.id,
            target_user_id=target_user.id if target_user else None,
            like_count=track.like_count,
            fuel_remaining=float(current_user.fuel_balance),
            rewards=reward
        )

        return jsonify({
            'status': 'Liked',
            'message': f'Liked',
            'like_count': track.like_count,
            'fuel_spent': abs(min(listener_fuel_total, 0.0)),
            'fuel_remaining': float(current_user.fuel_balance),
            'musicchain': {
                'balance_fuel': float(musicchain.musicchain_balance_fuel or 0.0),
                'balance_gas': float(musicchain.musicchain_balance_gas or 0.0),
                'interaction': float(musicchain.musicchain_interaction or 0.0),
                'generation': float(getattr(musicchain, "musicchain_generation", 0.0) or 0.0)
            },
            'rewards': {
                'listener': listener_rewards,
                'creator': creator_rewards,
                'chain': chain_rewards,
                'totals': reward
            },
            'burn': {
                'fuel': chain_fuel_total,
                'gas': chain_gas_total,
                'mccc': float(MUSICCHAIN_TIA_MCCC_GEN)
            },
            # This helps frontend update UI dynamically if needed
            'user_liked_track_ids': liked_track_ids
        }), 200

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Like error: {str(e)}\n{tb_str}')
        db.session.rollback()
        log_track_event("like.error", track_id=track_id, user_id=current_user.id if current_user.is_authenticated else None, error=str(e))
        return jsonify({'error': 'An error occurred while liking the track', 'message': str(e)}), 500


@track_interactions_bp.route('/boost_track', methods=['POST'])
@track_interactions_bp.route('/boost/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def boost_track(track_id=None):
    """Handle track boost interaction with full economic logic."""
    try:
        # Handle both JSON data and URL parameter
        if track_id is None:
            data = request.get_json()
            track_id = data.get('track_id')
        
        if not track_id:
            return jsonify({'error': 'Track ID is required'}), 400

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("boost.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)

        # --- ONE BOOST PER WEEK CHECK ---
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_boost = db.session.query(UserBoost).filter(
            UserBoost.track_id == track_id,
            UserBoost.user_id == current_user.id,
            UserBoost.timestamp >= one_week_ago
        ).first()

        if recent_boost:
            flash('⚠️ You can only boost this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only boost once per week',
                'message': 'You can only boost this track once per week.'
            }), 403

        if track.user_id == current_user.id:
            flash('⚠️ Cannot boost your own Track.', 'warning')
            return jsonify({'error': 'Cannot boost your own Track'}), 400

        # Validate balances
        if (current_user.tinteraction_balance or 0) <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400

        if float(current_user.fuel_balance or 0) <= 0.0035:
            flash('⚠️ Not enough FUEL available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400

        if float(current_user.gas_balance or 0) <= 0.0038:
            flash('⚠️ Not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400

        track_owner = User.query.get(track.user_id)
        if float(getattr(track_owner, 'gas_balance', 0) or 0) <= 0.0028:
            flash('⚠️ The creator does not have enough GAS to receive this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        target_user = track_owner
        if not target_user:
            return jsonify({'error': 'Target user not found'}), 404

        with db.session.no_autoflush:
            user_boost = db.session.query(UserBoost).filter_by(
                user_id=current_user.id, track_id=track_id
            ).first()

        if user_boost:
            user_boost.boost_count = (user_boost.boost_count or 0) + 1
            user_boost.last_boost = datetime.utcnow()
        else:
            user_boost = UserBoost(
                user_id=current_user.id,
                track_id=track_id,
                timestamp=datetime.utcnow(),
            )
            user_boost.boost_count = 1
            user_boost.last_boost = datetime.utcnow()
            db.session.add(user_boost)

        track.boost_count = (track.boost_count or 0) + 1
        current_user.tinteraction_balance = (current_user.tinteraction_balance or 0) - 1
        db.session.flush()

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        preview_rewards = calculate_resource_gain(
            action_type="Boost",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )

        listener_rewards = {k: float(v) for k, v in preview_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in preview_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in preview_rewards["chain"].items()}

        if _balance_plus(current_user.fuel_balance, listener_rewards["fuel"]) < 0:
            flash('⚠️ Not enough FUEL available after applying tier rewards.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400
        if _balance_plus(current_user.gas_balance, listener_rewards["gas"]) < 0:
            flash('⚠️ Not enough GAS available after applying tier rewards.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400
        if _balance_plus(target_user.gas_balance, creator_rewards["gas"]) < 0:
            flash('⚠️ The creator does not have enough GAS to receive this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        if not commit_tia_interaction:
            raise RuntimeError("ECVM commit_tia_interaction not available")

        preview_rewards, ecvm_edge, ecvm_transition = commit_tia_interaction(
            db.session,
            action_type="Boost",
            play_seconds=1,
            listener=current_user,
            creator=target_user,
            musicchain=musicchain,
        )

        listener_rewards = {k: float(v) for k, v in preview_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in preview_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in preview_rewards["chain"].items()}

        current_app.logger.info(
            "🎯 Boost rewards | track=%s | listener_badge=%s | creator_badge=%s | listener=%s | creator=%s | chain=%s",
            track.id,
            getattr(current_user, "badge", "Iron"),
            getattr(target_user, "badge", "Iron"),
            listener_rewards,
            creator_rewards,
            chain_rewards
        )

        listener_mccc_total = listener_rewards["mccc"]
        listener_fuel_total = listener_rewards["fuel"]
        listener_gas_total = listener_rewards["gas"]

        creator_mccc_total = creator_rewards["mccc"]
        creator_fuel_total = creator_rewards["fuel"]
        creator_gas_total = creator_rewards["gas"]

        chain_mccc_total = chain_rewards["mccc"]
        chain_fuel_total = chain_rewards["fuel"]
        chain_gas_total = chain_rewards["gas"]

        reward_totals = {
            'mccc': listener_mccc_total + creator_mccc_total,
            'fuel': listener_fuel_total + creator_fuel_total,
            'gas': listener_gas_total + creator_gas_total
        }

        MUSICCHAIN_TIA_MCCC_GEN = Decimal(str(chain_mccc_total))

        listener_mccc_fmt = format_signed(listener_mccc_total)
        listener_fuel_fmt = format_signed(listener_fuel_total)
        listener_gas_fmt = format_signed(listener_gas_total)
        creator_mccc_fmt = format_signed(creator_mccc_total)
        creator_fuel_fmt = format_signed(creator_fuel_total)
        creator_gas_fmt = format_signed(creator_gas_total)
        chain_mccc_fmt = format_signed(chain_mccc_total)
        chain_fuel_fmt = format_signed(chain_fuel_total)
        chain_gas_fmt = format_signed(chain_gas_total)

        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track_id,
            fuel_delta=chain_fuel_total,
            gas_delta=chain_gas_total,
            mccc_delta=float(MUSICCHAIN_TIA_MCCC_GEN),
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        if target_user.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='boosted'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    boost_notif = create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='boosted',
                        message=f"🚀 {current_user.username} boosted your Track '{track.title}'! 🚀",
                        message2=(
                            f"🔥 You, {target_user.username} {creator_mccc_fmt} McCC 🤑💎, "
                            f"{creator_fuel_fmt} FUEL ⛽, {creator_gas_fmt} GAS 🛢️ from this boost."
                        )
                    )

        interaction_timestamp = datetime.now(timezone.utc)
        new_tinteraction = TInteraction(
            user_id=current_user.id,
            track_id=track_id,
            track_owner_id=track.user_id,
            interaction_type='boost',
            timestamp=interaction_timestamp,
            data=_interaction_economics_snapshot(
                "Boost", interaction_timestamp, current_user, target_user,
                {"listener": listener_rewards, "creator": creator_rewards, "chain": chain_rewards},
            ),
        )
        db.session.add(new_tinteraction)

        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_fuel_total,
            'activist_gas': listener_gas_total,
            'activist_mccc': listener_mccc_total,
            'creator_fuel': creator_fuel_total,
            'creator_gas': creator_gas_total,
            'creator_mccc': creator_mccc_total,
            'burned_fuel': chain_fuel_total,
            'burned_gas': chain_gas_total,
            'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
            'FUEL': reward_totals['fuel'],
            'GAS': reward_totals['gas'],
            'McCC': reward_totals['mccc'],
            'TIA': -1,
            'interaction': 'boost',
            'emoji': '🚀',
            'track_title': track.title,
            'track_id': track.id
        }

        if compute_tia_transition:
            try:
                ecvm_edge, ecvm_transition, _ = compute_tia_transition(
                    action_type="Boost",
                    play_seconds=1,
                    listener=current_user,
                    creator=target_user,
                )
                tx_payload["ecvm"] = {
                    "edge": ecvm_edge,
                    "transition": ecvm_transition,
                }

                if persist_ecvm_edge_transition:
                    persist_ecvm_edge_transition(
                        db.session,
                        edge=ecvm_edge,
                        transition=ecvm_transition,
                        edge_hash=None,
                    )
            except Exception as ecvm_exc:
                current_app.logger.warning("ECVM transition build failed for boost: %s", ecvm_exc)

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount=float(creator_mccc_total),
            tx_type='tinteraction_boost',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        blockchain = getattr(current_app, "blockchain", None)
        block_model = None

        if blockchain:
            try:
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except ValueError:
                    previous_hash = "0"
                
                try:
                    last_block = blockchain.get_last_block()
                except IndexError:
                    last_block = None
                
                last_proof = last_block.proof if last_block else 0
                chain_index = (last_block.index + 1) if last_block else 1

                block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

                new_block = BlockchainBlock(
                    index=chain_index,
                    timestamp=tx_timestamp,
                    transactions=block_transactions,
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof),
                    block_type="interactions",
                    creator_id=current_user.id
                )
                new_block.hash = new_block.compute_hash()
                blockchain.add_block(new_block)

                latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=safe_get_hash(new_block),
                    data=json.dumps(new_block.to_dict())
                )
                db.session.add(block_model)
                db.session.flush()

                tx.block_id = block_model.id
                db.session.add(tx)

                if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool = {
                        "listenings": [],
                        "interactions": [],
                        "generations": [],
                        "trades": [],
                        "shop": [],
                        "advertising": [],
                        "live_sessions": [],
                    }
                blockchain.pentapool.setdefault("interactions", [])
                blockchain.pentapool["interactions"].append(block_transactions[0])

                current_app.logger.info(
                    "🔗 Boost blockchain commit | track=%s | block_index=%s | db_index=%s | tx_id=%s",
                    track.id,
                    new_block.index,
                    block_model.index,
                    tx.id
                )

            except Exception as chain_exc:
                current_app.logger.exception("❌ Boost blockchain pipeline failure: %s", chain_exc)
                block_model = None

        if block_model is None:
            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
            fallback_hash = str(uuid4())
            
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"
            
            block_model = _BlockModel(
                index=fallback_index,
                timestamp=tx_timestamp,
                previous_hash=previous_hash,
                proof="0",
                block_type="interactions",
                creator_id=current_user.id,
                hash=fallback_hash,
                data=json.dumps({
                    "transactions": [tx_payload],
                    "previous_hash": previous_hash,
                    "fallback": True
                })
            )
            db.session.add(block_model)
            db.session.flush()
            tx.block_id = block_model.id
            db.session.add(tx)

        try:
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track.id, 'boost', creator_user=target_user)
        except Exception:
            pass

        safe_commit(db.session)

        if blockchain and hasattr(blockchain, 'try_auto_mine'):
            try:
                mined_block = blockchain.try_auto_mine()
                if mined_block:
                    process_mined_pentablock(mined_block)
            except Exception as auto_exc:
                current_app.logger.exception("⚠️ Auto-mine after boost failed: %s", auto_exc)

        current_app.logger.info(f"[TInteraction] Boost transaction recorded for track {track.id}")

        if block_model:
            try:
                total_mccc = Decimal(str(listener_mccc_total + creator_mccc_total + chain_mccc_total))
                total_fuel = listener_fuel_total + creator_fuel_total + chain_fuel_total
                total_gas = listener_gas_total + creator_gas_total + chain_gas_total

                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "boost",
                            "user_id": current_user.id,
                            "target_user_id": target_user.id,
                            "PIA": 0,
                            "TIA": -1,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": '🚀',
                            "source": "tinteraction"
                        }
                    )
                    db.session.add(i3_subblock)
                    safe_commit(db.session)
                    try:
                        process_mined_pentablock(block_model)
                    except Exception as i3_exc:
                        current_app.logger.exception("⚠️ Failed to process boost Pentablock %s: %s", block_model.id, i3_exc)
            except Exception as e:
                current_app.logger.exception(f"Failed to feed boost into i3 pipeline: {e}")

        flash(
            f"You boosted 🚀 (-1 TIA) "
            f"{listener_mccc_fmt} McCC | {listener_fuel_fmt} FUEL | {listener_gas_fmt} GAS for you ~ "
            f"{target_user.username} {creator_mccc_fmt} McCC | {creator_fuel_fmt} FUEL | {creator_gas_fmt} GAS ~ "
            f"MusicChain {chain_mccc_fmt} McCC | {chain_fuel_fmt} FUEL | {chain_gas_fmt} GAS",
            "success"
        )

        return jsonify({
            'status': 'Boosted',
            'message': f'Boosted',
            'boost_count': track.boost_count,
            'fuel_remaining': float(current_user.fuel_balance),
            'rewards': {
                'listener': listener_rewards,
                'creator': creator_rewards,
                'chain': chain_rewards,
                'totals': reward_totals
            },
            'burn': {
                'fuel': chain_fuel_total,
                'gas': chain_gas_total,
                'mccc': float(MUSICCHAIN_TIA_MCCC_GEN)
            }
        }), 200

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Boost error: {str(e)}\n{tb_str}')
        db.session.rollback()
        log_track_event("boost.error", track_id=track_id, user_id=current_user.id if current_user.is_authenticated else None, error=str(e))
        return jsonify({'error': 'An error occurred while boosting the track', 'message': str(e)}), 500


@track_interactions_bp.route('/download_file/<path:filename>', methods=['GET'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def download_track_by_filename(filename):
    """Handle track download interaction with full economic logic."""
    try:
        upload_folder = current_app.config.get('UPLOAD_FOLDER', os.path.join(current_app.root_path, 'static', 'uploads'))
        file_path = os.path.join(upload_folder, filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404

        # Look up the track by filename (simplified)
        track = Track.query.filter(
            (Track.audio_filename == filename) | (Track.video_filename == filename)
        ).first()

        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("download.request", track_id=track.id, user_id=current_user.id, filename=filename)

        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_download = db.session.query(Downloadings).filter(
            Downloadings.track_id == track.id,
            Downloadings.user_id == current_user.id,
            Downloadings.timestamp >= one_week_ago
        ).first()

        if recent_download:
            flash('⚠️ You can only download this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only download once per week',
                'message': 'You can only download this track once per week.'
            }), 403

        if track.user_id == current_user.id:
            flash('⚠️ Cannot download your own Track.', 'warning')
            return jsonify({'error': 'Cannot download your own Track'}), 400

        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400

        target_user = User.query.get(track.user_id)
        if not target_user:
            return jsonify({'error': 'Creator not found'}), 404

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        reward_preview = calculate_resource_gain(
            action_type="Download",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )

        listener_rewards = {k: float(v) for k, v in reward_preview["listener"].items()}
        creator_rewards = {k: float(v) for k, v in reward_preview["creator"].items()}
        chain_rewards = {k: float(v) for k, v in reward_preview["chain"].items()}

        def ensure_resource(entity, attr, delta, owner_label, resource_label):
            if delta >= 0:
                return None
            balance = getattr(entity, attr) or 0.0
            if balance + delta < -1e-9:
                needed = abs(delta)
                flash(
                    f"⚠️ {owner_label} needs at least {needed:.6f} {resource_label} available for this download.",
                    'warning'
                )
                return jsonify({'error': f'Not enough {resource_label.lower()} available'}), 400
            return None

        for check in [
            ensure_resource(current_user, 'mccc_balance', listener_rewards['mccc'], 'You', 'McCC'),
            ensure_resource(current_user, 'fuel_balance', listener_rewards['fuel'], 'You', 'Fuel'),
            ensure_resource(current_user, 'gas_balance', listener_rewards['gas'], 'You', 'Gas'),
            ensure_resource(target_user, 'mccc_balance', creator_rewards['mccc'], target_user.username, 'McCC'),
            ensure_resource(target_user, 'fuel_balance', creator_rewards['fuel'], target_user.username, 'Fuel'),
            ensure_resource(target_user, 'gas_balance', creator_rewards['gas'], target_user.username, 'Gas'),
        ]:
            if check:
                return check

        if not commit_tia_interaction:
            raise RuntimeError("ECVM commit_tia_interaction not available")

        reward_preview, ecvm_edge, ecvm_transition = commit_tia_interaction(
            db.session,
            action_type="Download",
            play_seconds=1,
            listener=current_user,
            creator=target_user,
            musicchain=musicchain,
        )

        with db.session.no_autoflush:
            downloading = db.session.query(Downloadings).filter_by(
                user_id=current_user.id,
                track_id=track.id
            ).first()

        if downloading:
            downloading.download_count = (downloading.download_count or 0) + 1
            downloading.last_downloaded = datetime.utcnow()
            downloading.timestamp = datetime.utcnow()
            downloading.action = 'download'
        else:
            downloading = Downloadings(
                user_id=current_user.id,
                track_id=track.id,
                download_count=1,
                last_downloaded=datetime.utcnow(),
                timestamp=datetime.utcnow(),
                action='download'
            )
            db.session.add(downloading)

        track.downloads_count = (track.downloads_count or 0) + 1
        current_user.tinteraction_balance = (current_user.tinteraction_balance or 0) - 1

        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track.id,
            fuel_delta=chain_rewards['fuel'],
            gas_delta=chain_rewards['gas'],
            mccc_delta=chain_rewards['mccc'],
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        current_app.logger.info(
            "🎯 Download rewards | track=%s | listener_badge=%s | creator_badge=%s | listener=%s | creator=%s | chain=%s",
            track.id,
            getattr(current_user, "badge", "Iron"),
            getattr(target_user, "badge", "Iron"),
            listener_rewards,
            creator_rewards,
            chain_rewards
        )

        listener_mccc_total = listener_rewards["mccc"]
        listener_fuel_total = listener_rewards["fuel"]
        listener_gas_total = listener_rewards["gas"]

        creator_mccc_total = creator_rewards["mccc"]
        creator_fuel_total = creator_rewards["fuel"]
        creator_gas_total = creator_rewards["gas"]

        chain_mccc_total = chain_rewards["mccc"]
        chain_fuel_total = chain_rewards["fuel"]
        chain_gas_total = chain_rewards["gas"]

        reward_totals = {
            "mccc": listener_mccc_total + creator_mccc_total,
            "fuel": listener_fuel_total + creator_fuel_total,
            "gas": listener_gas_total + creator_gas_total
        }

        listener_mccc_fmt = format_signed(listener_mccc_total)
        listener_fuel_fmt = format_signed(listener_fuel_total)
        listener_gas_fmt = format_signed(listener_gas_total)
        creator_mccc_fmt = format_signed(creator_mccc_total)
        creator_fuel_fmt = format_signed(creator_fuel_total)
        creator_gas_fmt = format_signed(creator_gas_total)
        chain_mccc_fmt = format_signed(chain_mccc_total)
        chain_fuel_fmt = format_signed(chain_fuel_total)
        chain_gas_fmt = format_signed(chain_gas_total)

        if target_user.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='downloaded'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='downloaded',
                        message=f"💾 {current_user.username} downloaded your Track '{track.title}' for now a Total of {track.downloads_count} Downloads! 📥",
                        message2=(
                            f"🔥 You, {target_user.username} {creator_mccc_fmt} McCC 🤑💎, "
                            f"{creator_fuel_fmt} FUEL ⛽, {creator_gas_fmt} GAS 🛢️ from this download."
                        )
                    )

        interaction_timestamp = datetime.now(timezone.utc)
        tinteraction = TInteraction(
            user_id=current_user.id,
            track_id=track.id,
            track_owner_id=track.user_id,
            interaction_type='download',
            timestamp=interaction_timestamp,
            data=_interaction_economics_snapshot(
                "Download", interaction_timestamp, current_user, target_user,
                {"listener": listener_rewards, "creator": creator_rewards, "chain": chain_rewards},
            ),
        )
        db.session.add(tinteraction)

        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_fuel_total,
            'activist_gas': listener_gas_total,
            'activist_mccc': listener_mccc_total,
            'creator_fuel': creator_fuel_total,
            'creator_gas': creator_gas_total,
            'creator_mccc': creator_mccc_total,
            'burned_fuel': chain_fuel_total,
            'burned_gas': chain_gas_total,
            'burned_mccc': chain_mccc_total,
            'FUEL': reward_totals['fuel'],
            'GAS': reward_totals['gas'],
            'McCC': reward_totals['mccc'],
            'TIA': -1,
            'interaction': 'download',
            'emoji': '📥',
            'track_title': track.title,
            'track_id': track.id
        }

        if compute_tia_transition:
            try:
                ecvm_edge, ecvm_transition, _ = compute_tia_transition(
                    action_type="Download",
                    play_seconds=1,
                    listener=current_user,
                    creator=target_user,
                )
                tx_payload["ecvm"] = {
                    "edge": ecvm_edge,
                    "transition": ecvm_transition,
                }

                if persist_ecvm_edge_transition:
                    persist_ecvm_edge_transition(
                        db.session,
                        edge=ecvm_edge,
                        transition=ecvm_transition,
                        edge_hash=None,
                    )
            except Exception as ecvm_exc:
                current_app.logger.warning("ECVM transition build failed for download: %s", ecvm_exc)

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount=float(creator_mccc_total),
            tx_type='tinteraction_download',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        blockchain = getattr(current_app, "blockchain", None)
        block_model = None

        if blockchain:
            try:
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except ValueError:
                    previous_hash = "0"
                
                try:
                    last_block = blockchain.get_last_block()
                except IndexError:
                    last_block = None
                
                last_proof = last_block.proof if last_block else 0
                chain_index = (last_block.index + 1) if last_block else 1

                block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

                new_block = BlockchainBlock(
                    index=chain_index,
                    timestamp=tx_timestamp,
                    transactions=block_transactions,
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof),
                    block_type="interactions",
                    creator_id=current_user.id
                )
                new_block.hash = new_block.compute_hash()
                blockchain.add_block(new_block)

                latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=safe_get_hash(new_block),
                    data=json.dumps(new_block.to_dict())
                )
                db.session.add(block_model)
                db.session.flush()

                tx.block_id = block_model.id
                db.session.add(tx)

                if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool = {
                        "listenings": [],
                        "interactions": [],
                        "generations": [],
                        "trades": [],
                        "shop": [],
                        "advertising": [],
                        "live_sessions": [],
                    }
                blockchain.pentapool.setdefault("interactions", [])
                blockchain.pentapool["interactions"].append(block_transactions[0])

                current_app.logger.info(
                    "🔗 Download blockchain commit | track=%s | block_index=%s | db_index=%s | tx_id=%s",
                    track.id,
                    new_block.index,
                    block_model.index,
                    tx.id
                )

            except Exception as chain_exc:
                current_app.logger.exception("❌ Download blockchain pipeline failure: %s", chain_exc)
                block_model = None

        if block_model is None:
            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
            fallback_hash = str(uuid4())
            
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"
            
            block_model = _BlockModel(
                index=fallback_index,
                timestamp=tx_timestamp,
                previous_hash=previous_hash,
                proof="0",
                block_type="interactions",
                creator_id=current_user.id,
                hash=fallback_hash,
                data=json.dumps({
                    "transactions": [tx_payload],
                    "previous_hash": previous_hash,
                    "fallback": True
                })
            )
            db.session.add(block_model)
            db.session.flush()
            tx.block_id = block_model.id
            db.session.add(tx)

        try:
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track.id, 'download', creator_user=target_user)
        except Exception:
            pass

        safe_commit(db.session)

        if blockchain and hasattr(blockchain, 'try_auto_mine'):
            try:
                mined_block = blockchain.try_auto_mine()
                if mined_block:
                    process_mined_pentablock(mined_block)
            except Exception as auto_exc:
                current_app.logger.exception("⚠️ Auto-mine after download failed: %s", auto_exc)

        current_app.logger.info(f"[TInteraction] Download transaction recorded for track {track.id}")

        if block_model:
            try:
                total_mccc = Decimal(str(listener_mccc_total + creator_mccc_total + chain_mccc_total))
                total_fuel = listener_fuel_total + creator_fuel_total + chain_fuel_total
                total_gas = listener_gas_total + creator_gas_total + chain_gas_total

                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "download",
                            "user_id": current_user.id,
                            "target_user_id": target_user.id,
                            "PIA": 0,
                            "TIA": -1,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": '📥',
                            "source": "tinteraction"
                        }
                    )
                    db.session.add(i3_subblock)
                    safe_commit(db.session)
                    try:
                        process_mined_pentablock(block_model)
                    except Exception as i3_exc:
                        current_app.logger.exception("⚠️ Failed to process download Pentablock %s: %s", block_model.id, i3_exc)
            except Exception as e:
                current_app.logger.exception(f"Failed to feed download into i3 pipeline: {e}")

        flash(
            f"You downloaded 📥 (-1 TIA) "
            f"{listener_mccc_fmt} McCC | {listener_fuel_fmt} FUEL | {listener_gas_fmt} GAS for you ~ "
            f"{target_user.username} {creator_mccc_fmt} McCC | {creator_fuel_fmt} FUEL | {creator_gas_fmt} GAS ~ "
            f"MusicChain {chain_mccc_fmt} McCC | {chain_fuel_fmt} FUEL | {chain_gas_fmt} GAS",
            "success"
        )

        log_track_event(
            "download.success",
            track_id=track.id,
            user_id=current_user.id,
            target_user_id=target_user.id if target_user else None,
            download_count=track.downloads_count,
            tia_balance=current_user.tinteraction_balance,
            rewards=reward_totals
        )

        return send_from_directory(
            upload_folder,
            filename,
            as_attachment=True
        )

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Download error: {str(e)}\n{tb_str}')
        db.session.rollback()
        log_track_event("download.error", user_id=current_user.id if current_user.is_authenticated else None, filename=filename, error=str(e))
        return jsonify({'error': 'An error occurred while downloading the track', 'message': str(e)}), 500


@track_interactions_bp.route('/track/<int:track_id>/comment', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def add_comment(track_id):
    """Handle track comment interaction with full economic logic."""
    try:
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_comment = db.session.query(UserComments).filter(
            UserComments.track_id == track_id,
            UserComments.user_id == current_user.id,
            UserComments.timestamp >= one_week_ago
        ).first()

        if recent_comment:
            flash('⚠️ You can only comment once per week on this track.', 'warning')
            return jsonify({
                'error': 'You can only comment once per week',
                'message': 'You can only comment once per week on this track.'
            }), 403

        data = request.get_json() or {}
        comment_text = (data.get('text', '') or '').strip()
        if not comment_text:
            return jsonify({'error': 'Comment text is required'}), 400

        from musicchain.security.content_moderation import check_text_safety

        comment_safe, comment_cats = check_text_safety(comment_text, context="comment")
        if not comment_safe:
            from musicchain.security.security_engine_bridge import record_automated_content_block

            record_automated_content_block(
                db.session,
                user_id=int(current_user.id),
                context="comment",
                categories=comment_cats,
                source_path=request.path,
            )
            safe_commit(db.session)
            return jsonify({
                'error': f"Comment blocked by content moderation ({', '.join(comment_cats)})."
            }), 400

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        if track.user_id == current_user.id:
            flash('⚠️ Cannot comment your own Track.', 'warning')
            return jsonify({'error': 'Cannot comment your own Track'}), 400

        log_track_event(
            "comment.request",
            track_id=track_id,
            user_id=current_user.id,
            target_user_id=track.user_id,
            length=len(comment_text)
        )

        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough Tias available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400
        if current_user.fuel_balance <= 0.001:
            flash('⚠️ Not enough FUEL available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400
        if current_user.gas_balance <= 0.013:
            flash('⚠️ Not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400
        
        # Get track owner for gas balance check
        track_owner = User.query.get(track.user_id)
        if not track_owner:
            return jsonify({'error': 'Track owner not found'}), 404
        
        if track_owner.gas_balance <= 0.0030:
            flash('⚠️ Creator has not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        with db.session.no_autoflush:
            user_comments = db.session.query(UserComments).filter_by(
                user_id=current_user.id,
                track_id=track_id
            ).first()
            commenting_record = db.session.query(Commentings).filter_by(
                user_id=current_user.id,
                track_id=track_id
            ).first()

        if user_comments:
            user_comments.comment_count = (user_comments.comment_count or 0) + 1
            user_comments.last_commented = datetime.utcnow()
            user_comments.text = comment_text
        else:
            user_comments = UserComments(
                user_id=current_user.id,
                track_id=track_id,
                comment_count=1,
                last_commented=datetime.utcnow(),
                timestamp=datetime.utcnow(),
                action='comment',
                text=comment_text
            )
            db.session.add(user_comments)

        if commenting_record:
            commenting_record.comment_count = (commenting_record.comment_count or 0) + 1
            commenting_record.recent_comment = datetime.utcnow()
            commenting_record.comment = comment_text
            commenting_record.count = (commenting_record.count or 0) + 1
        else:
            commenting_record = Commentings(
                user_id=current_user.id,
                track_id=track_id,
                timestamp=datetime.utcnow(),
                comment=comment_text,
                action='comment',
                count=1,
                recent_comment=datetime.utcnow(),
                comment_count=1
            )
            db.session.add(commenting_record)

        track.comment_count = (track.comment_count or 0) + 1
        current_user.tinteraction_balance = (current_user.tinteraction_balance or 0) - 1

        creator = track_owner  # Use the track_owner we already fetched

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        if not commit_tia_interaction:
            raise RuntimeError("ECVM commit_tia_interaction not available")

        comment_rewards, ecvm_edge, ecvm_transition = commit_tia_interaction(
            db.session,
            action_type="Comment",
            play_seconds=1,
            listener=current_user,
            creator=creator,
            musicchain=musicchain,
        )

        listener_rewards = {k: float(v) for k, v in comment_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in comment_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in comment_rewards["chain"].items()}

        listener_mccc_total = listener_rewards["mccc"]
        listener_fuel_total = listener_rewards["fuel"]
        listener_gas_total = listener_rewards["gas"]

        creator_mccc_total = creator_rewards["mccc"]
        creator_fuel_total = creator_rewards["fuel"]
        creator_gas_total = creator_rewards["gas"]

        chain_mccc_total = chain_rewards["mccc"]
        chain_fuel_total = chain_rewards["fuel"]
        chain_gas_total = chain_rewards["gas"]

        reward_totals = {
            "mccc": listener_mccc_total + creator_mccc_total,
            "fuel": listener_fuel_total + creator_fuel_total,
            "gas": listener_gas_total + creator_gas_total
        }

        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track.id,
            fuel_delta=chain_fuel_total,
            gas_delta=chain_gas_total,
            mccc_delta=chain_mccc_total,
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        current_app.logger.info(
            "🎯 Comment rewards | track=%s | listener_badge=%s | creator_badge=%s | listener=%s | creator=%s | chain=%s",
            track.id,
            getattr(current_user, "badge", "Iron"),
            getattr(creator, "badge", "Iron"),
            listener_rewards,
            creator_rewards,
            chain_rewards
        )

        listener_mccc_fmt = format_signed(listener_mccc_total)
        listener_fuel_fmt = format_signed(listener_fuel_total)
        listener_gas_fmt = format_signed(listener_gas_total)
        creator_mccc_fmt = format_signed(creator_mccc_total)
        creator_fuel_fmt = format_signed(creator_fuel_total)
        creator_gas_fmt = format_signed(creator_gas_total)
        chain_mccc_fmt = format_signed(chain_mccc_total)
        chain_fuel_fmt = format_signed(chain_fuel_total)
        chain_gas_fmt = format_signed(chain_gas_total)

        if creator.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='commented'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='commented',
                        message=f"💬 {current_user.username} commented your Track '{track.title}' for now a Total of {track.comment_count} Comments! 💬",
                        message2=(
                            f"🔥 You, {creator.username} {creator_mccc_fmt} McCC 🤑💎, "
                            f"{creator_fuel_fmt} FUEL ⛽, {creator_gas_fmt} GAS 🛢️ from this comment."
                        )
                    )

        now = datetime.now(timezone.utc)
        db.session.add(TInteraction(
            user_id=current_user.id,
            track_id=track_id,
            track_owner_id=track.user_id,
            interaction_type='comment',
            timestamp=now,
            data=_interaction_economics_snapshot(
                "Comment", now, current_user, creator,
                {"listener": listener_rewards, "creator": creator_rewards, "chain": chain_rewards},
            ),
        ))

        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_fuel_total,
            'activist_gas': listener_gas_total,
            'activist_mccc': listener_mccc_total,
            'creator_fuel': creator_fuel_total,
            'creator_gas': creator_gas_total,
            'creator_mccc': creator_mccc_total,
            'burned_fuel': chain_fuel_total,
            'burned_gas': chain_gas_total,
            'burned_mccc': chain_mccc_total,
            'FUEL': reward_totals['fuel'],
            'GAS': reward_totals['gas'],
            'McCC': reward_totals['mccc'],
            'TIA': -1,
            'interaction': 'comment',
            'emoji': '💬',
            'track_title': track.title,
            'track_id': track.id,
            'comment_text': comment_text
        }

        if compute_tia_transition:
            try:
                ecvm_edge, ecvm_transition, _ = compute_tia_transition(
                    action_type="Comment",
                    play_seconds=1,
                    listener=current_user,
                    creator=creator,
                )
                tx_payload["ecvm"] = {
                    "edge": ecvm_edge,
                    "transition": ecvm_transition,
                }

                if persist_ecvm_edge_transition:
                    persist_ecvm_edge_transition(
                        db.session,
                        edge=ecvm_edge,
                        transition=ecvm_transition,
                        edge_hash=None,
                    )
            except Exception as ecvm_exc:
                current_app.logger.warning("ECVM transition build failed for comment: %s", ecvm_exc)

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=creator.id,
            track_id=track.id,
            amount=float(creator_mccc_total),
            tx_type='tinteraction_comment',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        blockchain = getattr(current_app, "blockchain", None)
        block_model = None

        if blockchain:
            try:
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except ValueError:
                    previous_hash = "0"
                
                try:
                    last_block = blockchain.get_last_block()
                except IndexError:
                    last_block = None
                
                last_proof = last_block.proof if last_block else 0
                chain_index = (last_block.index + 1) if last_block else 1

                block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

                new_block = BlockchainBlock(
                    index=chain_index,
                    timestamp=tx_timestamp,
                    transactions=block_transactions,
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof),
                    block_type="interactions",
                    creator_id=current_user.id
                )
                new_block.hash = new_block.compute_hash()
                blockchain.add_block(new_block)

                latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=safe_get_hash(new_block),
                    data=json.dumps(new_block.to_dict())
                )
                db.session.add(block_model)
                db.session.flush()

                tx.block_id = block_model.id
                db.session.add(tx)

                if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool = {
                        "listenings": [],
                        "interactions": [],
                        "generations": [],
                        "trades": [],
                        "shop": [],
                        "advertising": [],
                        "live_sessions": [],
                    }
                blockchain.pentapool.setdefault("interactions", [])
                blockchain.pentapool["interactions"].append(block_transactions[0])

                current_app.logger.info(
                    "🔗 Comment blockchain commit | track=%s | block_index=%s | db_index=%s | tx_id=%s",
                    track.id,
                    new_block.index,
                    block_model.index,
                    tx.id
                )

            except Exception as chain_exc:
                current_app.logger.exception("❌ Comment blockchain pipeline failure: %s", chain_exc)
                block_model = None

        if block_model is None:
            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
            fallback_hash = str(uuid4())
            
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"
            
            block_model = _BlockModel(
                index=fallback_index,
                timestamp=tx_timestamp,
                previous_hash=previous_hash,
                proof="0",
                block_type="interactions",
                creator_id=current_user.id,
                hash=fallback_hash,
                data=json.dumps({
                    "transactions": [tx_payload],
                    "previous_hash": previous_hash,
                    "fallback": True
                })
            )
            db.session.add(block_model)
            db.session.flush()
            tx.block_id = block_model.id
            db.session.add(tx)

        try:
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track.id, 'comment', creator_user=target_user)
        except Exception:
            pass

        safe_commit(db.session)

        if blockchain and hasattr(blockchain, 'try_auto_mine'):
            try:
                mined_block = blockchain.try_auto_mine()
                if mined_block:
                    process_mined_pentablock(mined_block)
            except Exception as auto_exc:
                current_app.logger.exception("⚠️ Auto-mine after comment failed: %s", auto_exc)

        current_app.logger.info(f"[TInteraction] Comment transaction recorded for track {track.id}")

        if block_model:
            try:
                total_mccc = Decimal(str(listener_mccc_total + creator_mccc_total + chain_mccc_total))
                total_fuel = listener_fuel_total + creator_fuel_total + chain_fuel_total
                total_gas = listener_gas_total + creator_gas_total + chain_gas_total

                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "comment",
                            "user_id": current_user.id,
                            "target_user_id": creator.id,
                            "PIA": 0,
                            "TIA": -1,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": '💬',
                            "source": "tinteraction",
                            "comment_text": comment_text
                        }
                    )
                    db.session.add(i3_subblock)
                    safe_commit(db.session)
                    try:
                        process_mined_pentablock(block_model)
                    except Exception as i3_exc:
                        current_app.logger.exception("⚠️ Failed to process comment Pentablock %s: %s", block_model.id, i3_exc)
            except Exception as e:
                current_app.logger.exception(f"Failed to feed comment into i3 pipeline: {e}")

        flash(
            f"You commented 💬 (-1 TIA) "
            f"{listener_mccc_fmt} McCC | {listener_fuel_fmt} FUEL | {listener_gas_fmt} GAS for you ~ "
            f"{creator.username} {creator_mccc_fmt} McCC | {creator_fuel_fmt} FUEL | {creator_gas_fmt} GAS ~ "
            f"MusicChain {chain_mccc_fmt} McCC | {chain_fuel_fmt} FUEL | {chain_gas_fmt} GAS",
            "success"
        )

        log_track_event(
            "comment.success",
            track_id=track_id,
            user_id=current_user.id,
            target_user_id=creator.id if creator else None,
            comment_count=track.comment_count,
            tia_balance=current_user.tinteraction_balance
        )

        db.session.refresh(commenting_record)

        return jsonify({
            'success': True,
            'message': 'Track commented',
            'comment': {
                'id': commenting_record.id,
                'text': comment_text,
                'user_id': current_user.id
            },
            'comment_count': track.comment_count,
            'remaining_tinteraction_balance': current_user.tinteraction_balance,
            'rewards': {
                'listener': listener_rewards,
                'creator': creator_rewards,
                'chain': chain_rewards,
                'totals': reward_totals
            },
            'burn': {
                'fuel': chain_fuel_total,
                'gas': chain_gas_total,
                'mccc': chain_mccc_total
            }
        }), 201

    except Exception as e:
        db.session.rollback()
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Comment error: {str(e)}\n{tb_str}')
        return jsonify({'error': str(e)}), 500


@track_interactions_bp.route('/track/<int:track_id>/comments', methods=['GET'])
@login_required
def get_track_comments(track_id):
    """Get comments for a track."""
    track = db.session.get(Track, track_id)
    if not track:
        return jsonify({"comments": [], "error": "Track not found"}), 404

    comments = (
        db.session.query(UserComments, User.username)
        .join(User, UserComments.user_id == User.id)
        .filter(UserComments.track_id == track_id)
        .order_by(UserComments.timestamp.desc())
        .limit(200)
        .all()
    )

    payload = [
        {
            "id": comment.id,
            "user_id": comment.user_id,
            "username": username,
            "text": comment.text,
            "created_at": (comment.timestamp or comment.last_commented or datetime.utcnow()).isoformat()
        }
        for comment, username in comments
    ]

    from musicchain.security.content_moderation import filter_items_excluding_blocked, get_blocked_user_ids

    blocked_ids = get_blocked_user_ids(db.session, getattr(current_user, "id", None))
    payload = filter_items_excluding_blocked(payload, blocked_ids, user_key="user_id")

    log_track_event(
        "comment.fetch",
        user_id=current_user.id,
        track_id=track_id,
        count=len(payload)
    )

    return jsonify({"comments": payload})


@track_interactions_bp.route('/follow_track/<int:track_id>', methods=['POST'])
@track_interactions_bp.route('/track-follow/<int:track_id>', methods=['POST'])
@track_interactions_bp.route('/pinteraction/follow_track/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def follow_track(track_id):
    """Handle track follow interaction with full economic logic."""
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        log_track_event("follow.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)

        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_track_follow = db.session.query(TrackFollower).filter(
            TrackFollower.track_id == track_id,
            TrackFollower.user_id == current_user.id,
            TrackFollower.timestamp >= one_week_ago
        ).first()

        if recent_track_follow:
            flash('⚠️ You can only track-follow this track once per week.', 'warning')
            return jsonify({
                'error': 'You can only track-follow once per week',
                'message': 'You can only track-follow this track once per week.'
            }), 403

        if track.user_id == current_user.id:
            flash('⚠️ Cannot follow your own Track.', 'warning')
            return jsonify({'error': 'Cannot follow your own Track'}), 400

        target_user = User.query.get(track.user_id)
        if not target_user:
            return jsonify({'error': 'Target user not found'}), 404

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        reward_preview = calculate_resource_gain(
            action_type="TrackFollow",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )

        listener_rewards = {k: float(v) for k, v in reward_preview["listener"].items()}
        creator_rewards = {k: float(v) for k, v in reward_preview["creator"].items()}
        chain_rewards = {k: float(v) for k, v in reward_preview["chain"].items()}

        def ensure_resource(entity, attr, delta, owner_label, resource_label):
            delta_val = float(delta or 0.0)
            if delta_val >= 0:
                return None
            balance = float(getattr(entity, attr) or 0.0)
            if balance + delta_val < -1e-9:
                needed = abs(delta_val)
                flash(f"⚠️ {owner_label} needs at least {needed:.6f} {resource_label} to follow this track.", 'warning')
                return jsonify({'error': f'Not enough {resource_label.lower()} available'}), 400
            return None

        for check in [
            ensure_resource(current_user, 'mccc_balance', listener_rewards['mccc'], 'You', 'McCC'),
            ensure_resource(current_user, 'fuel_balance', listener_rewards['fuel'], 'You', 'Fuel'),
            ensure_resource(current_user, 'gas_balance', listener_rewards['gas'], 'You', 'Gas'),
            ensure_resource(target_user, 'mccc_balance', creator_rewards['mccc'], target_user.username, 'McCC'),
            ensure_resource(target_user, 'fuel_balance', creator_rewards['fuel'], target_user.username, 'Fuel'),
            ensure_resource(target_user, 'gas_balance', creator_rewards['gas'], target_user.username, 'Gas'),
        ]:
            if check:
                return check

        with db.session.no_autoflush:
            track_follower = db.session.query(TrackFollower).filter_by(
                user_id=current_user.id,
                track_id=track_id,
                followed_id=target_user.id
            ).first()

        if track_follower:
            track_follower.track_follower_count = (track_follower.track_follower_count or 0) + 1
            track_follower.last_track_follower = datetime.utcnow()
        else:
            track_follower = TrackFollower(
                user_id=current_user.id,
                track_id=track_id,
                followed_id=target_user.id,
                follower_id=current_user.id,
                track_follower_count=1,
                last_track_follower=datetime.utcnow(),
                timestamp=datetime.utcnow(),
                action="follow",
                count=1
            )
            db.session.add(track_follower)

        track.track_followers_count = (track.track_followers_count or 0) + 1
        current_user.tinteraction_balance = (current_user.tinteraction_balance or 0) - 1

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        if not commit_tia_interaction:
            raise RuntimeError("ECVM commit_tia_interaction not available")

        reward_preview, ecvm_edge, ecvm_transition = commit_tia_interaction(
            db.session,
            action_type="TrackFollow",
            play_seconds=1,
            listener=current_user,
            creator=target_user,
            musicchain=musicchain,
        )

        listener_rewards = {k: float(v) for k, v in reward_preview['listener'].items()}
        creator_rewards = {k: float(v) for k, v in reward_preview['creator'].items()}
        chain_rewards = {k: float(v) for k, v in reward_preview['chain'].items()}

        listener_mccc_total = listener_rewards['mccc']
        listener_fuel_total = listener_rewards['fuel']
        listener_gas_total = listener_rewards['gas']

        creator_mccc_total = creator_rewards['mccc']
        creator_fuel_total = creator_rewards['fuel']
        creator_gas_total = creator_rewards['gas']

        chain_mccc_total = chain_rewards['mccc']
        chain_fuel_total = chain_rewards['fuel']
        chain_gas_total = chain_rewards['gas']

        reward_totals = {
            'mccc': listener_mccc_total + creator_mccc_total,
            'fuel': listener_fuel_total + creator_fuel_total,
            'gas': listener_gas_total + creator_gas_total,
            'itc': 0.0,
        }

        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track_id,
            fuel_delta=chain_fuel_total,
            gas_delta=chain_gas_total,
            mccc_delta=chain_mccc_total,
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        listener_mccc_fmt = format_signed(listener_mccc_total)
        listener_fuel_fmt = format_signed(listener_fuel_total)
        listener_gas_fmt = format_signed(listener_gas_total)
        creator_mccc_fmt = format_signed(creator_mccc_total)
        creator_fuel_fmt = format_signed(creator_fuel_total)
        creator_gas_fmt = format_signed(creator_gas_total)
        chain_mccc_fmt = format_signed(chain_mccc_total)
        chain_fuel_fmt = format_signed(chain_fuel_total)
        chain_gas_fmt = format_signed(chain_gas_total)

        if target_user.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='t-followed'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='t-followed',
                        message=f"👀 {current_user.username} followed your Track '{track.title}' for now a Total of {track.track_followers_count} Follows! 👣",
                        message2=(
                            f"🔥 You, {target_user.username} {creator_mccc_fmt} McCC 🤑💎, "
                            f"{creator_fuel_fmt} FUEL ⛽, {creator_gas_fmt} GAS 🛢️ from this follow."
                        )
                    )

        interaction_timestamp = datetime.now(timezone.utc)
        tinteraction = TInteraction(
            user_id=current_user.id,
            track_id=track.id,
            track_owner_id=track.user_id,
            interaction_type='follow',
            timestamp=interaction_timestamp,
            data=_interaction_economics_snapshot(
                "TrackFollow", interaction_timestamp, current_user, target_user,
                {"listener": listener_rewards, "creator": creator_rewards, "chain": chain_rewards},
            ),
        )
        db.session.add(tinteraction)

        try:
            from musicchain.core.live_resource_terminal import get_live_resource_cache
            from musicchain.core.track_hunter import record_hunter_position
            from musicchain.core.track_resonance import apply_follow_resonance

            apply_follow_resonance(db.session, track, current_user)
            try:
                from musicchain.core.discovery_events import consider_followup_discovery

                consider_followup_discovery(
                    db.session,
                    listener_id=int(current_user.id),
                    creator_id=int(target_user.id),
                    track_id=int(track.id),
                    trigger="follow",
                )
            except Exception:
                current_app.logger.debug(
                    "successful_discovery follow emit skipped",
                    exc_info=True,
                )
            cache_payload = get_live_resource_cache().get_payload()
            entered_rank = 313
            entered_weight = 0.0
            for row in cache_payload.get('tracks', []):
                if row.get('track_id') == track.id:
                    entered_rank = int(row.get('rank') or 313)
                    entered_weight = float(row.get('weight_score') or 0)
                    break
            record_hunter_position(
                db.session,
                current_user.id,
                track.id,
                entered_rank,
                entered_weight,
            )
            from musicchain.core.boom_pressure_engine import boom_pressure_hook
            boom_pressure_hook(db.session, track.id, 'follow', creator_user=target_user)
        except Exception as resonance_exc:
            current_app.logger.warning(
                "Resonance/hunter follow hook failed for track %s: %s",
                track.id,
                resonance_exc,
            )

        flash(
            f"You followed a track! 👀👣 -1 TIA ~ "
            f"You {listener_mccc_fmt} McCC | {listener_fuel_fmt} FUEL | {listener_gas_fmt} GAS ~ "
            f"{target_user.username} {creator_mccc_fmt} McCC | {creator_fuel_fmt} FUEL | {creator_gas_fmt} GAS ~ "
            f"MusicChain {chain_mccc_fmt} McCC | {chain_fuel_fmt} FUEL | {chain_gas_fmt} GAS",
            "success"
        )

        tx_timestamp = datetime.utcnow()
        tx_payload = {
            'activist_fuel': listener_fuel_total,
            'activist_gas': listener_gas_total,
            'activist_mccc': listener_mccc_total,
            'creator_fuel': creator_fuel_total,
            'creator_gas': creator_gas_total,
            'creator_mccc': creator_mccc_total,
            'burned_fuel': chain_fuel_total,
            'burned_gas': chain_gas_total,
            'burned_mccc': chain_mccc_total,
            'FUEL': reward_totals['fuel'],
            'GAS': reward_totals['gas'],
            'McCC': reward_totals['mccc'],
            'TIA': -1,
            'interaction': 'track-follow',
            'emoji': '👣',
            'track_title': track.title,
            'track_id': track.id
        }

        if compute_tia_transition:
            try:
                ecvm_edge, ecvm_transition, _ = compute_tia_transition(
                    action_type="TrackFollow",
                    play_seconds=1,
                    listener=current_user,
                    creator=target_user,
                )
                tx_payload["ecvm"] = {
                    "edge": ecvm_edge,
                    "transition": ecvm_transition,
                }

                if persist_ecvm_edge_transition:
                    persist_ecvm_edge_transition(
                        db.session,
                        edge=ecvm_edge,
                        transition=ecvm_transition,
                        edge_hash=None,
                    )
            except Exception as ecvm_exc:
                current_app.logger.warning("ECVM transition build failed for track_follow: %s", ecvm_exc)

        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount=float(creator_mccc_total),
            tx_type='tinteraction_track-follow',
            user_id=current_user.id,
            data=json.dumps(tx_payload),
            timestamp=tx_timestamp
        )

        blockchain = getattr(current_app, "blockchain", None)
        block_model = None

        if blockchain:
            try:
                try:
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except ValueError:
                    previous_hash = "0"
                
                try:
                    last_block = blockchain.get_last_block()
                except IndexError:
                    last_block = None
                
                last_proof = last_block.proof if last_block else 0
                chain_index = (last_block.index + 1) if last_block else 1

                block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else tx_payload]

                new_block = BlockchainBlock(
                    index=chain_index,
                    timestamp=tx_timestamp,
                    transactions=block_transactions,
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof),
                    block_type="interactions",
                    creator_id=current_user.id
                )
                new_block.hash = new_block.compute_hash()
                blockchain.add_block(new_block)

                latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=safe_get_hash(new_block),
                    data=json.dumps(new_block.to_dict())
                )
                db.session.add(block_model)
                db.session.flush()

                tx.block_id = block_model.id
                db.session.add(tx)

                if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool = {
                        "listenings": [],
                        "interactions": [],
                        "generations": [],
                        "trades": [],
                        "shop": [],
                        "advertising": [],
                        "live_sessions": [],
                    }
                blockchain.pentapool.setdefault("interactions", [])
                blockchain.pentapool["interactions"].append(block_transactions[0])

                current_app.logger.info(
                    "🔗 Track follow blockchain commit | track=%s | block_index=%s | db_index=%s | tx_id=%s",
                    track.id,
                    new_block.index,
                    block_model.index,
                    tx.id
                )

            except Exception as chain_exc:
                current_app.logger.exception("❌ Track follow blockchain pipeline failure: %s", chain_exc)
                block_model = None

        if block_model is None:
            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
            fallback_hash = str(uuid4())
            
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"
            
            block_model = _BlockModel(
                index=fallback_index,
                timestamp=tx_timestamp,
                previous_hash=previous_hash,
                proof="0",
                block_type="interactions",
                creator_id=current_user.id,
                hash=fallback_hash,
                data=json.dumps({
                    "transactions": [tx_payload],
                    "previous_hash": previous_hash,
                    "fallback": True
                })
            )
            db.session.add(block_model)
            db.session.flush()
            tx.block_id = block_model.id
            db.session.add(tx)

        safe_commit(db.session)

        if blockchain and hasattr(blockchain, 'try_auto_mine'):
            try:
                mined_block = blockchain.try_auto_mine()
                if mined_block:
                    process_mined_pentablock(mined_block)
                    current_app.logger.info(
                        "✅ Auto-mined follow block processed | track=%s | block_id=%s",
                        track.id,
                        getattr(mined_block, "id", "unknown")
                    )
            except Exception as auto_exc:
                current_app.logger.exception("⚠️ Auto-mine after follow failed: %s", auto_exc)

        current_app.logger.info(f"[TInteraction] Follow transaction recorded for track {track.id}")

        if block_model:
            try:
                total_mccc = Decimal(str(chain_mccc_total))
                total_fuel = float(chain_fuel_total)
                total_gas = float(chain_gas_total)

                if total_mccc or total_fuel or total_gas:
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id if block_model else None,
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "track-follow",
                            "user_id": current_user.id,
                            "target_user_id": target_user.id,
                            "PIA": 0,
                            "TIA": -1,
                            "timestamp": datetime.utcnow().isoformat(),
                            'emoji': '👣',
                            "source": "tinteraction"
                        }
                    )
                    db.session.add(i3_subblock)
                    safe_commit(db.session)
                    try:
                        process_mined_pentablock(block_model)
                    except Exception as i3_exc:
                        current_app.logger.exception("⚠️ Failed to process follow Pentablock %s: %s", block_model.id, i3_exc)
            except Exception as e:
                current_app.logger.exception(f"Failed to feed follow into i3 pipeline: {e}")

        log_track_event(
            "follow.success",
            track_id=track_id,
            user_id=current_user.id,
            target_user_id=target_user.id if target_user else None,
            followers=track.track_followers_count,
            tia_balance=current_user.tinteraction_balance
        )

        return jsonify({
            'status': 'followed',
            'message': 'Track followed',
            'follow_count': track.track_followers_count,
            'track_followers_count': track.track_followers_count,
            'tinteraction_id': tinteraction.id,
            'remaining_tinteraction_balance': current_user.tinteraction_balance,
            'musicchain': {
                'balance_fuel': float(musicchain.musicchain_balance_fuel or 0.0),
                'balance_gas': float(musicchain.musicchain_balance_gas or 0.0),
                'interaction': float(musicchain.musicchain_interaction or 0.0),
                'generation': float(musicchain.musicchain_generation or 0.0)
            },
            'rewards': {
                'listener': listener_rewards,
                'creator': creator_rewards,
                'chain': chain_rewards
            }
        }), 200

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Follow error: {str(e)}\n{tb_str}')
        db.session.rollback()
        log_track_event("follow.error", track_id=track_id if 'track_id' in locals() else None, user_id=current_user.id if current_user.is_authenticated else None, error=str(e))
        return jsonify({'error': 'An error occurred while following the track', 'message': str(e)}), 500


@track_interactions_bp.route('/unfollow_track/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def unfollow_track(track_id):
    """Handle track unfollow interaction."""
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        log_track_event("unfollow.request", track_id=track_id, user_id=current_user.id, target_user_id=track.user_id)

        # Check if user is actually following this track
        track_follower = db.session.query(TrackFollower).filter_by(
            user_id=current_user.id,
            track_id=track_id
        ).first()

        if not track_follower:
            flash('⚠️ You are not following this track.', 'warning')
            return jsonify({'error': 'You are not following this track'}), 400

        # Remove the follow
        db.session.delete(track_follower)
        
        # Update track follower count
        if track.track_followers_count and track.track_followers_count > 0:
            track.track_followers_count -= 1

        flash(f"You unfollowed the track '{track.title}' 👋", "success")

        log_track_event(
            "unfollow.success",
            track_id=track_id,
            user_id=current_user.id,
            target_user_id=track.user_id,
            followers=track.track_followers_count
        )

        return jsonify({
            'status': 'unfollowed',
            'message': 'Track unfollowed',
            'track_followers_count': track.track_followers_count
        }), 200

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Unfollow error: {str(e)}\n{tb_str}')
        db.session.rollback()
        log_track_event("unfollow.error", track_id=track_id if 'track_id' in locals() else None, user_id=current_user.id if current_user.is_authenticated else None, error=str(e))
        return jsonify({'error': 'An error occurred while unfollowing the track'}), 500


@track_interactions_bp.route('/track/<int:track_id>/followers', methods=['GET'])
@login_required
def get_track_followers(track_id):
    """Get followers for a track."""
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        followers = (
            db.session.query(TrackFollower, User.username, User.badge)
            .join(User, TrackFollower.user_id == User.id)
            .filter(TrackFollower.track_id == track_id)
            .order_by(TrackFollower.timestamp.desc())
            .limit(200)
            .all()
        )

        payload = [
            {
                "id": follower.id,
                "user_id": follower.user_id,
                "username": username,
                "badge": badge or "Iron",
                "followed_at": follower.timestamp.isoformat() if follower.timestamp else None,
                "follow_count": follower.track_follower_count or 0
            }
            for follower, username, badge in followers
        ]

        log_track_event(
            "followers.fetch",
            user_id=current_user.id,
            track_id=track_id,
            count=len(payload)
        )

        return jsonify({
            "followers": payload,
            "total_count": track.track_followers_count or 0
        })

    except Exception as e:
        tb_str = traceback.format_exc()
        current_app.logger.error(f'Get followers error: {str(e)}\n{tb_str}')
        return jsonify({'error': 'An error occurred while fetching track followers'}), 500


def register_track_interaction_routes(app):
    """Register track interaction routes with the Flask app."""
    if track_interactions_bp.name in app.blueprints:
        return
    app.register_blueprint(track_interactions_bp)
