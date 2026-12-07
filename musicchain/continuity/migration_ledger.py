"""Auditable protocol migration entries — corrections recorded, not silently erased."""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _log_delta(session, user_id: int, *, reason: str, data: dict[str, Any], **deltas) -> None:
    from blockchain_models import MusicChainLog

    row = MusicChainLog(
        user_id=int(user_id),
        reason=reason,
        data=json.dumps(data, default=str),
        mccc_delta=float(deltas.get("mccc") or 0),
        fuel_delta=float(deltas.get("fuel") or 0),
        gas_delta=float(deltas.get("gas") or 0),
        itc_delta=float(deltas.get("itc") or 0),
    )
    session.add(row)


def record_protocol_migration_restore(
    session,
    user,
    breakdown: dict[str, Any],
    *,
    reset_id: int | None = None,
    legacy_user_id: int | None = None,
) -> dict[str, Any] | None:
    """
    Grandfather restore: log vault preservation + freebie fundamental + optional bonus.

    Creates ActionBlock PROTOCOL_MIGRATION_RESTORE and MusicChainLog rows per component.
    """
    if not breakdown:
        return None

    uid = int(user.id)
    result: dict[str, Any] = {"action_block_id": None, "log_reasons": []}

    payload = {
        "reset_id": reset_id,
        "legacy_user_id": legacy_user_id,
        "email": getattr(user, "email", None),
        "breakdown": breakdown,
        "ledger_style": "grandfather_with_freebie_fundamental",
    }

    try:
        from action_block_factory import ActionBlockFactory

        block = ActionBlockFactory.create_protocol_migration_restore_block(uid, payload)
        session.add(block)
        session.flush()
        result["action_block_id"] = int(block.id)
    except Exception as exc:
        logger.warning("Protocol migration ActionBlock skipped for user %s: %s", uid, exc)

    grandfather = breakdown.get("pre_balance_one") or breakdown.get("grandfathered_vault") or {}
    if any(float(grandfather.get(k) or 0) for k in ("mccc", "fuel", "gas")) or any(
        int(grandfather.get(k) or 0) for k in ("pinteractions", "tinteractions")
    ):
        parts = (breakdown.get("pre_balance_parts") or {})
        _log_delta(
            session,
            uid,
            reason="protocol_migration_pre_balance",
            data={
                "epoch_from": breakdown.get("from_epoch"),
                "epoch_to": breakdown.get("to_epoch"),
                "note": "Pre-reset total (first freebie + interactions + leftover)",
                "pre_balance_one": grandfather,
                "first_freebie": parts.get("first_freebie"),
                "interactions_and_leftover": parts.get("interactions_and_leftover"),
            },
            mccc=grandfather.get("mccc"),
            fuel=grandfather.get("fuel"),
            gas=grandfather.get("gas"),
        )
        result["log_reasons"].append("protocol_migration_pre_balance")

    upgrade = breakdown.get("new_freebie_upgrade") or breakdown.get("freebie_fundamental") or {}
    if upgrade:
        _log_delta(
            session,
            uid,
            reason="protocol_migration_freebie_upgrade",
            data={
                "platform_version": breakdown.get("platform_version"),
                "note": "New-era freebie pack stacked after junk cleanup",
                "amounts": upgrade,
            },
            mccc=upgrade.get("mccc"),
            fuel=upgrade.get("fuel"),
            gas=upgrade.get("gas"),
        )
        result["log_reasons"].append("protocol_migration_freebie_upgrade")

    bonus = breakdown.get("migration_bonus_applied") or {}
    if any(float(bonus.get(k) or 0) for k in ("mccc", "fuel", "gas")) or any(
        int(bonus.get(k) or 0) for k in ("pinteractions", "tinteractions")
    ):
        _log_delta(
            session,
            uid,
            reason="protocol_migration_bonus",
            data={
                "platform_version": breakdown.get("platform_version"),
                "note": "Equal protocol migration reward for new era",
                "amounts": bonus,
            },
            mccc=bonus.get("mccc"),
            fuel=bonus.get("fuel"),
            gas=bonus.get("gas"),
        )
        result["log_reasons"].append("protocol_migration_bonus")

    return result


def record_test_reward_burn(
    session,
    user,
    *,
    amounts: dict[str, float],
    reason: str,
    reference: str | None = None,
) -> dict[str, Any] | None:
    """
    Cleanup model: burn only invalid test rewards with an auditable ledger entry.

    amounts: negative deltas applied to user balances before call, or positive burn amounts logged.
    """
    uid = int(user.id)
    payload = {
        "reason": reason,
        "reference": reference,
        "amounts": amounts,
        "ledger_style": "test_reward_burn",
    }

    try:
        from action_block_factory import ActionBlockFactory

        block = ActionBlockFactory.create_protocol_test_reward_burn_block(uid, payload)
        session.add(block)
        session.flush()
    except Exception as exc:
        logger.warning("Test reward burn ActionBlock skipped for user %s: %s", uid, exc)
        return None

    _log_delta(
        session,
        uid,
        reason="protocol_test_reward_burn",
        data={
            "note": reason,
            "reference": reference,
            "amounts": amounts,
        },
        mccc=-abs(float(amounts.get("mccc") or 0)),
        fuel=-abs(float(amounts.get("fuel") or 0)),
        gas=-abs(float(amounts.get("gas") or 0)),
    )
    return {"action_block_id": getattr(block, "id", None), "reason": reason}
