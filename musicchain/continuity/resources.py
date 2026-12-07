"""Pre-balance consolidation + new-era freebie stacking for continuity restore."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from musicchain.continuity.freebie_policy import LEGACY_FIRST_FREEBIE, NEW_ERA_FREEBIE

NEW_FREEBIE_UPGRADE = dict(NEW_ERA_FREEBIE)
FIRST_FREEBIE_PACK = dict(LEGACY_FIRST_FREEBIE)
SIGNUP_FREEBIE = NEW_FREEBIE_UPGRADE

_BENEFIT_FLOAT_FIELDS = (
    "itc_balance",
    "money_balance",
    "ad_interaction_points",
    "ad_creator_interaction_points",
    "generated_fuel",
    "generated_gas",
)

_BENEFIT_INT_FIELDS = (
    "purchased_pinteractions",
    "purchased_tinteractions",
    "generated_pinteractions",
    "generated_tinteractions",
    "max_pinteraction_balance",
    "max_tinteraction_balance",
    "total_available_interaction_balance",
    "profile_interactions",
    "track_interactions",
)

_RESOURCE_KEYS = ("mccc", "fuel", "gas", "pinteractions", "tinteractions")


def apply_restored_account(user, account: dict[str, Any] | None = None) -> None:
    """Returning members keep verified email — no re-verification flow."""
    account = account or {}
    user.is_verified = True
    user.email_verified = True
    user.is_active = True
    user.is_deleted = False
    if account.get("is_admin") is not None:
        user.is_admin = bool(account.get("is_admin"))


def consolidate_pre_balance(resources: dict[str, Any]) -> dict[str, float | int]:
    """
    One pre-reset total per resource: first freebie + done interactions + whatever was left.

    Combines spendable balance + unclaimed free_* from the vault snapshot.
    """
    resources = resources or {}
    return {
        "mccc": float(resources.get("mccc_balance") or 0) + float(resources.get("free_mccc") or 0),
        "fuel": float(resources.get("fuel_balance") or 0) + float(resources.get("free_fuel") or 0),
        "gas": float(resources.get("gas_balance") or 0) + float(resources.get("free_gas") or 0),
        "pinteractions": int(resources.get("pinteraction_balance") or 0)
        + int(resources.get("free_pinteractions") or 0),
        "tinteractions": int(resources.get("tinteraction_balance") or 0)
        + int(resources.get("free_tinteractions") or 0),
    }


def decompose_pre_balance(resources: dict[str, Any]) -> dict[str, dict[str, float | int]]:
    """
    Split pre-balance for auditable ledger:
    - first_freebie: original signup pack (claimed → inside balance, unclaimed → in free_*)
    - interactions_and_leftover: earned / remaining on top of first freebie
  """
    resources = resources or {}
    pre = consolidate_pre_balance(resources)
    claimed = bool(resources.get("freebie_claimed_at"))

    if claimed:
        first = dict(FIRST_FREEBIE_PACK)
        interactions = {
            key: (float(pre[key]) if key == "mccc" or key in ("fuel", "gas") else int(pre[key]))
            - (float(first[key]) if key in ("mccc", "fuel", "gas") else int(first[key]))
            for key in _RESOURCE_KEYS
        }
        interactions = {k: max(0, v) for k, v in interactions.items()}
    else:
        first = {
            "mccc": float(resources.get("free_mccc") or 0),
            "fuel": float(resources.get("free_fuel") or 0),
            "gas": float(resources.get("free_gas") or 0),
            "pinteractions": int(resources.get("free_pinteractions") or 0),
            "tinteractions": int(resources.get("free_tinteractions") or 0),
        }
        interactions = {
            "mccc": float(resources.get("mccc_balance") or 0),
            "fuel": float(resources.get("fuel_balance") or 0),
            "gas": float(resources.get("gas_balance") or 0),
            "pinteractions": int(resources.get("pinteraction_balance") or 0),
            "tinteractions": int(resources.get("tinteraction_balance") or 0),
        }

    return {
        "pre_balance_one": pre,
        "first_freebie": first,
        "interactions_and_leftover": interactions,
        "freebie_claimed_at_export": resources.get("freebie_claimed_at"),
    }


def merge_restored_resources(
    user,
    resources: dict[str, Any],
    *,
    migration_bonus: dict[str, float | int] | None = None,
) -> dict[str, Any]:
    """
    Stack: pre-balance (one amount) + new-era freebie upgrade + optional protocol bonus.

    pre-balance already includes first freebie + interactions + leftover from before reset.
    new freebie is the fresh pack after junk cleanup — added on top, not replacing history.
    """
    from musicchain.continuity.epochs import PROTOCOL_MIGRATION_BONUS, migration_context

    resources = resources or {}
    bonus = migration_bonus if migration_bonus is not None else PROTOCOL_MIGRATION_BONUS
    pre = consolidate_pre_balance(resources)
    parts = decompose_pre_balance(resources)
    upgrade = dict(NEW_FREEBIE_UPGRADE)

    bonus_mccc = float(bonus.get("mccc") or 0)
    bonus_fuel = float(bonus.get("fuel") or 0)
    bonus_gas = float(bonus.get("gas") or 0)
    bonus_pia = int(bonus.get("pinteractions") or 0)
    bonus_tia = int(bonus.get("tinteractions") or 0)

    user.mccc_balance = float(pre["mccc"]) + float(upgrade["mccc"]) + bonus_mccc
    user.fuel_balance = float(pre["fuel"]) + float(upgrade["fuel"]) + bonus_fuel
    user.gas_balance = float(pre["gas"]) + float(upgrade["gas"]) + bonus_gas
    user.pinteraction_balance = int(pre["pinteractions"]) + int(upgrade["pinteractions"]) + bonus_pia
    user.tinteraction_balance = int(pre["tinteractions"]) + int(upgrade["tinteractions"]) + bonus_tia

    for field in _BENEFIT_FLOAT_FIELDS:
        if field in resources:
            setattr(user, field, float(resources[field] or 0))
    for field in _BENEFIT_INT_FIELDS:
        if field in resources:
            setattr(user, field, int(resources[field] or 0))

    user.free_mccc = 0.0
    user.free_fuel = 0.0
    user.free_gas = 0.0
    user.free_pinteractions = 0
    user.free_tinteractions = 0
    user.freebie_claimed_at = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        from musicchain.continuity.claim_followup import mark_new_era_freebie_claimed

        mark_new_era_freebie_claimed(user)
    except Exception:
        pass

    state = resources.get("economic_node_state")
    if state in ("active", "dormant"):
        user.economic_node_state = state
    elif float(user.mccc_balance or 0) > 0 or int(user.pinteraction_balance or 0) > 0:
        user.economic_node_state = "active"

    return {
        **migration_context(),
        "stacking": "pre_balance_one + new_freebie_upgrade + migration_bonus",
        "pre_balance_one": pre,
        "pre_balance_parts": parts,
        "new_freebie_upgrade": upgrade,
        "grandfathered_vault": dict(pre),
        "freebie_fundamental": dict(upgrade),
        "migration_bonus_applied": {
            "mccc": bonus_mccc,
            "fuel": bonus_fuel,
            "gas": bonus_gas,
            "pinteractions": bonus_pia,
            "tinteractions": bonus_tia,
        },
        "totals_applied": {
            "mccc": float(user.mccc_balance or 0),
            "fuel": float(user.fuel_balance or 0),
            "gas": float(user.gas_balance or 0),
            "pinteractions": int(user.pinteraction_balance or 0),
            "tinteractions": int(user.tinteraction_balance or 0),
        },
    }
