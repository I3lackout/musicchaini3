"""
Admin balance adjustments — balances only change after an append-only audit event.

Never silently overwrite mccc/itc: append TrustBlock (ADMIN_BALANCE_ADJUST) first,
then apply the delta. Absolute form posts are converted to deltas from current balances.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

BALANCE_FIELDS = ("mccc_balance", "itc_balance", "fuel_balance", "gas_balance")


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid balance value: {value!r}")


def apply_admin_balance_adjustment(
    *,
    target_user,
    actor_user,
    requested: Dict[str, Any],
    reason: str = "Admin balance adjustment",
    session=None,
) -> Dict[str, Any]:
    """
    Apply absolute balance targets from an admin form, auditing via TrustBlock.

    `requested` may include mccc_balance / itc_balance / fuel_balance / gas_balance.
    Only provided fields are changed.
    """
    from extensions import db
    from musicchain.core.privileged_membrane import enter_privileged_mutation
    from musicchain.core.trust_block_engine import append_trust_block

    sess = session or db.session
    actor_id = int(getattr(actor_user, "id", 0) or 0)
    target_id = int(getattr(target_user, "id", 0) or 0)
    if not actor_id or not target_id:
        raise ValueError("actor and target users required")

    deltas: Dict[str, float] = {}
    before: Dict[str, float] = {}
    after: Dict[str, float] = {}

    for field in BALANCE_FIELDS:
        if field not in requested or requested.get(field) in (None, ""):
            continue
        new_abs = _f(requested.get(field))
        if new_abs is None:
            continue
        old_abs = float(getattr(target_user, field, 0) or 0)
        delta = new_abs - old_abs
        if abs(delta) < 1e-15:
            continue
        before[field] = old_abs
        after[field] = new_abs
        deltas[field] = delta

    if not deltas:
        return {"changed": False, "deltas": {}, "ticket": None}

    ticket = enter_privileged_mutation(
        "user.balance_adjust",
        actor_user_id=actor_id,
        subject_user_id=target_id,
        payload={"deltas": deltas, "reason": reason},
        require_registered=True,
    )

    # Magnitude for TrustBlock: small signed economy signal (capped)
    mccc_delta = float(deltas.get("mccc_balance", 0) or 0)
    score_delta = max(-8.0, min(8.0, round(mccc_delta * 0.01, 4)))
    if abs(score_delta) < 0.01 and deltas:
        score_delta = 0.01 if sum(deltas.values()) >= 0 else -0.01

    append_trust_block(
        sess,
        target_id,
        event_type="ADMIN_BALANCE_ADJUST",
        score_delta=score_delta,
        reason=(reason or "Admin balance adjustment")[:500],
        category="economy",
        group_key=f"admin_adjust_{ticket.ticket_id}",
        metadata={
            "actor_user_id": actor_id,
            "ticket_id": ticket.ticket_id,
            "before": before,
            "after": after,
            "deltas": deltas,
        },
        commit=False,
    )

    for field, new_abs in after.items():
        setattr(target_user, field, new_abs)

    return {
        "changed": True,
        "deltas": deltas,
        "before": before,
        "after": after,
        "ticket": ticket.to_dict(),
    }


__all__ = ["BALANCE_FIELDS", "apply_admin_balance_adjustment"]
