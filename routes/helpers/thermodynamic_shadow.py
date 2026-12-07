"""
Shadow-mode thermodynamic hooks for user interaction routes.

Runs after the primary economic commit so tier balances stay authoritative.
Failures are logged and never block the user-facing interaction.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Mapping, Optional

from extensions import db
from routes.helpers.helpers_complete import safe_commit

logger = logging.getLogger(__name__)


def _tier_dict(mccc: float = 0.0, fuel: float = 0.0, gas: float = 0.0) -> Dict[str, float]:
    return {"mccc": float(mccc or 0.0), "fuel": float(fuel or 0.0), "gas": float(gas or 0.0)}


def _tier_from_mapping(rewards: Mapping[str, Any]) -> Dict[str, float]:
    return _tier_dict(
        rewards.get("mccc", 0.0),
        rewards.get("fuel", 0.0),
        rewards.get("gas", 0.0),
    )


def run_shadow_thermodynamic_hook(
    *,
    user_id,
    event_type: str,
    event_data: Optional[Dict[str, Any]] = None,
    tier_rewards: Optional[Mapping[str, Any]] = None,
    track_id=None,
    target_user_id=None,
) -> bool:
    """
    Process one user through the thermodynamic pipeline and persist shadow rows.

    Returns True when shadow persistence committed; False on skip or failure.
    """
    try:
        from application.legacy_bridge import get_thermodynamic_engine

        thermo = get_thermodynamic_engine()
        if thermo is None or not hasattr(thermo, "persist_shadow_projection"):
            logger.debug("Thermodynamic engine unavailable for shadow hook")
            return False

        uid = str(user_id)
        payload: Dict[str, Any] = {
            "event_type": event_type,
            "user_id": uid,
            "action_type": event_type.upper(),
        }
        if event_data:
            payload.update(event_data)
        if target_user_id is not None:
            payload.setdefault("target_user_id", str(target_user_id))
        if track_id is not None:
            payload.setdefault("track_id", str(track_id))

        resource_tensor, influence_geometry = thermo.process_user_event(
            user_id=uid,
            event_data=payload,
            track_id=str(track_id) if track_id is not None else None,
        )
        thermo.persist_shadow_projection(
            uid,
            resource_tensor,
            influence_geometry,
            db.session,
            tier_rewards=_tier_from_mapping(tier_rewards or {}),
        )
        if not safe_commit(db.session):
            logger.warning("Shadow thermodynamic commit failed for user_id=%s event=%s", uid, event_type)
            return False
        return True
    except Exception as exc:
        logger.warning(
            "Thermodynamic shadow hook failed for user_id=%s event=%s: %s",
            user_id,
            event_type,
            exc,
            exc_info=True,
        )
        return False


def run_shadow_thermodynamic_pair(
    *,
    actor_user_id,
    target_user_id,
    event_type: str,
    actor_rewards: Optional[Mapping[str, Any]] = None,
    target_rewards: Optional[Mapping[str, Any]] = None,
    track_id=None,
    extra_event_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, bool]:
    """
    Shadow-project both sides of a bilateral interaction (listener/creator, actor/target).
    """
    base = dict(extra_event_data or {})
    actor_ok = run_shadow_thermodynamic_hook(
        user_id=actor_user_id,
        event_type=event_type,
        event_data={**base, "role": "actor"},
        tier_rewards=actor_rewards,
        track_id=track_id,
        target_user_id=target_user_id,
    )
    target_ok = run_shadow_thermodynamic_hook(
        user_id=target_user_id,
        event_type=event_type,
        event_data={**base, "role": "target"},
        tier_rewards=target_rewards,
        track_id=track_id,
        target_user_id=actor_user_id,
    )
    return {"actor": actor_ok, "target": target_ok}
