"""Protocol epochs — explicit eras for reward rules and migration policy."""

from __future__ import annotations

from typing import Any

from musicchain.platform_version import PLATFORM_VERSION

# Epoch registry (rules tighten per era; history is never silently erased).
EPOCHS: dict[int, dict[str, Any]] = {
    0: {
        "slug": "pre_alpha",
        "label": "Epoch 0 — Pre-Alpha Testing",
        "validation": "relaxed",
        "description": "Prototype rewards; grandfathered on migration.",
    },
    1: {
        "slug": "closed_beta",
        "label": "Epoch 1 — Closed Beta",
        "validation": "beta",
        "description": "Early adopter allocations; testnet artifacts possible.",
    },
    2: {
        "slug": "economic_stabilization",
        "label": "Epoch 2 — Economic Stabilization",
        "validation": "strict",
        "platform_version": PLATFORM_VERSION,
        "description": "Stricter validation; continuity restore + auditable corrections.",
    },
    3: {
        "slug": "public_launch",
        "label": "Epoch 3 — Public Launch",
        "validation": "production",
        "description": "Public-era reward formulas.",
    },
}

CURRENT_EPOCH = 2

# Equal upgrade bonus when entering CURRENT_EPOCH (0 = disabled).
# Applied on top of grandfathered vault + signup freebie fundamental.
PROTOCOL_MIGRATION_BONUS: dict[str, float | int] = {
    "mccc": 0.0,
    "fuel": 0.0,
    "gas": 0.0,
    "pinteractions": 0,
    "tinteractions": 0,
}

RESTORE_POLICY = "pre_balance_plus_new_freebie_upgrade"


def current_epoch() -> dict[str, Any]:
    return dict(EPOCHS[CURRENT_EPOCH])


def epoch_label(epoch_id: int) -> str:
    return str(EPOCHS.get(epoch_id, {}).get("label") or f"Epoch {epoch_id}")


def migration_context(*, from_epoch: int = 1, to_epoch: int | None = None) -> dict[str, Any]:
    to_epoch = to_epoch if to_epoch is not None else CURRENT_EPOCH
    return {
        "policy": RESTORE_POLICY,
        "from_epoch": from_epoch,
        "to_epoch": to_epoch,
        "from_epoch_label": epoch_label(from_epoch),
        "to_epoch_label": epoch_label(to_epoch),
        "platform_version": PLATFORM_VERSION,
        "migration_bonus_config": dict(PROTOCOL_MIGRATION_BONUS),
    }
