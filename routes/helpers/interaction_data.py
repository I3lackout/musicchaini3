"""Build enriched interaction rows for stream / musicchain views."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from blockchain_models import User
from routes.helpers.helpers import safe_decimal
from routes.helpers.helpers_complete import format_signed
from routes.tier.tier_functions import calculate_resource_gain


def build_interaction_data(query_result, interaction_type):
    if not query_result:
        return []

    action_map = {
        "like": "Like",
        "boost": "Boost",
        "follow": "TrackFollow",
        "download": "Download",
        "comment": "Comment",
    }
    action_key = action_map.get(interaction_type.lower())
    if action_key is None:
        return []

    iron_listener_stub = SimpleNamespace(badge="Iron")
    iron_creator_stub = SimpleNamespace(badge="Iron")

    listener_ids = set()
    creator_ids = set()
    for row in query_result:
        listener_ids.add(getattr(row, "listener_user_id", None))
        creator_ids.add(getattr(row, "artist_user_id", None))

    listener_ids.discard(None)
    creator_ids.discard(None)

    listeners = (
        {u.id: u for u in User.query.filter(User.id.in_(listener_ids)).all()}
        if listener_ids
        else {}
    )
    creators = (
        {u.id: u for u in User.query.filter(User.id.in_(creator_ids)).all()}
        if creator_ids
        else {}
    )

    def _normalize_rewards(raw):
        normalized = {}
        for key, value in raw.items():
            try:
                if isinstance(value, Decimal):
                    normalized[key] = value.quantize(Decimal("0.00000001"))
                elif isinstance(value, (int, float, str)):
                    normalized[key] = safe_decimal(value)
                else:
                    normalized[key] = Decimal("0")
            except (ValueError, TypeError, InvalidOperation):
                normalized[key] = Decimal("0")
        return normalized

    enriched_data = []
    for row in query_result:
        listener = listeners.get(getattr(row, "listener_user_id", None))
        creator = creators.get(getattr(row, "artist_user_id", None))
        if not listener or not creator:
            continue

        quantity = 1
        if interaction_type.lower() == "boost":
            quantity = int(getattr(row, "interaction_count", None) or getattr(row, "boost_count", None) or 1)
            quantity = max(1, quantity)

        rewards = calculate_resource_gain(action_key, quantity, listener, creator)
        listener_rewards = _normalize_rewards(rewards["listener"])
        creator_rewards = _normalize_rewards(rewards["creator"])
        chain_rewards = _normalize_rewards(rewards["chain"])

        listener_iron_rewards = calculate_resource_gain(
            action_key, quantity, iron_listener_stub, creator
        )
        base_rewards = calculate_resource_gain(
            action_key, quantity, iron_listener_stub, iron_creator_stub
        )
        base_listener_rewards = _normalize_rewards(listener_iron_rewards["listener"])
        base_creator_rewards = _normalize_rewards(base_rewards["creator"])
        base_chain_rewards = _normalize_rewards(base_rewards["chain"])

        listener_delta = {
            k: listener_rewards[k] - base_listener_rewards[k] for k in listener_rewards
        }
        creator_delta = {
            k: creator_rewards[k] - base_creator_rewards[k] for k in creator_rewards
        }
        chain_delta = {k: chain_rewards[k] - base_chain_rewards[k] for k in chain_rewards}

        enriched_data.append(
            {
                "track_id": getattr(row, "id", None),
                "trackname": getattr(row, "trackname", None),
                "genre": getattr(row, "genre", None),
                "artist_username": getattr(row, "artist_username", None),
                "artist_user_id": getattr(row, "artist_user_id", None),
                "interaction_timestamp": getattr(row, "interaction_timestamp", None),
                "listener_username": getattr(row, "listener_username", None),
                "listener_user_id": getattr(row, "listener_user_id", None),
                "action": getattr(row, "action", None),
                "type": interaction_type,
                "interaction_username": getattr(row, "interaction_username", None),
                "listener_rewards": listener_rewards,
                "creator_rewards": creator_rewards,
                "chain_rewards": chain_rewards,
                "listener_rewards_base": base_listener_rewards,
                "creator_rewards_base": base_creator_rewards,
                "chain_rewards_base": base_chain_rewards,
                "listener_rewards_delta": listener_delta,
                "creator_rewards_delta": creator_delta,
                "chain_rewards_delta": chain_delta,
                "listener_rewards_fmt": {
                    k: format_signed(v, precision=10) for k, v in listener_rewards.items()
                },
                "creator_rewards_fmt": {
                    k: format_signed(v, precision=10) for k, v in creator_rewards.items()
                },
                "chain_rewards_fmt": {
                    k: format_signed(v, precision=10) for k, v in chain_rewards.items()
                },
                "listener_rewards_base_fmt": {
                    k: format_signed(v, precision=10)
                    for k, v in base_listener_rewards.items()
                },
                "creator_rewards_base_fmt": {
                    k: format_signed(v, precision=10)
                    for k, v in base_creator_rewards.items()
                },
                "chain_rewards_base_fmt": {
                    k: format_signed(v, precision=10) for k, v in base_chain_rewards.items()
                },
                "listener_rewards_delta_fmt": {
                    k: format_signed(v, precision=10) for k, v in listener_delta.items()
                },
                "creator_rewards_delta_fmt": {
                    k: format_signed(v, precision=10) for k, v in creator_delta.items()
                },
                "chain_rewards_delta_fmt": {
                    k: format_signed(v, precision=10) for k, v in chain_delta.items()
                },
            }
        )

    return enriched_data
