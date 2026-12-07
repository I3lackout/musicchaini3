"""Economic-node lifecycle — active / ghost / dormant / soft-disabled participants."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

# Participation states (economic graph nodes, not auth roles)
ACTIVE = "active"
DORMANT = "dormant"
GHOST = "ghost"
SOFT_DISABLED = "soft_disabled"
BANNED = "banned"

LEADERBOARD_VISIBLE = frozenset({ACTIVE, DORMANT})
ECONOMIC_COUNTABLE = frozenset({ACTIVE, DORMANT})

DEFAULT_STARTER_FREE_MCCC = Decimal("3.1333")
LEGACY_STARTER_FREE_MCCC = Decimal("1.03")


def _f(value) -> float:
    try:
        return float(Decimal(str(value or 0)))
    except Exception:
        return 0.0


def needs_freebie_tutorial(user) -> bool:
    """True until the one-time signup freebie transfer has been completed."""
    if getattr(user, "freebie_claimed_at", None):
        return False
    return (
        int(getattr(user, "free_pinteractions", 0) or 0) > 0
        or int(getattr(user, "free_tinteractions", 0) or 0) > 0
        or _f(getattr(user, "free_fuel", 0)) > 0
        or _f(getattr(user, "free_gas", 0)) > 0
        or _f(getattr(user, "free_mccc", 0)) > 0
    )


def has_claimed_freebies(user) -> bool:
    if getattr(user, "freebie_claimed_at", None):
        return True
    if int(getattr(user, "free_pinteractions", 0) or 0) < 130:
        return True
    if int(getattr(user, "free_tinteractions", 0) or 0) < 130:
        return True
    if _f(getattr(user, "free_fuel", 0)) < 15:
        return True
    if _f(getattr(user, "free_gas", 0)) < 31:
        return True
    if _f(getattr(user, "free_mccc", 0)) <= 0:
        return True
    return False


def has_wallet_activity(user) -> bool:
    if _f(getattr(user, "mccc_balance", 0)) > float(DEFAULT_STARTER_FREE_MCCC):
        return True
    if _f(getattr(user, "itc_balance", 0)) > 0:
        return True
    if _f(getattr(user, "fuel_balance", 0)) > 0:
        return True
    if _f(getattr(user, "gas_balance", 0)) > 0:
        return True
    if _f(getattr(user, "mc_balance", 0)) > 0:
        return True
    if int(getattr(user, "pinteraction_balance", 0) or 0) > 0:
        return True
    if int(getattr(user, "tinteraction_balance", 0) or 0) > 0:
        return True
    if _f(getattr(user, "activated_mccc", 0)) > 0:
        return True
    if _f(getattr(user, "activated_itc", 0)) > 0:
        return True
    return False


def has_interaction_activity(user) -> bool:
    if int(getattr(user, "user_total_given_listenings", 0) or 0) > 0:
        return True
    if int(getattr(user, "user_total_received_listenings", 0) or 0) > 0:
        return True
    if _f(getattr(user, "user_total_given_playtime", 0)) > 0:
        return True
    if _f(getattr(user, "total_playtime_given", 0)) > 0:
        return True
    if int(getattr(user, "total_uploads", 0) or 0) > 0:
        return True
    if int(getattr(user, "total_sent_interactions", 0) or 0) > 0:
        return True
    return False


def has_economic_participation(user) -> bool:
    """User entered the economic system (freebie, interaction, or wallet movement)."""
    return has_claimed_freebies(user) or has_interaction_activity(user) or has_wallet_activity(user)


def is_active_economic_node(user) -> bool:
    """Counts in leaderboards and protocol economics."""
    state = (getattr(user, "economic_node_state", None) or "").strip().lower()
    if state in (SOFT_DISABLED, BANNED, GHOST):
        return False
    if state in (ACTIVE, DORMANT):
        return True
    return has_economic_participation(user)


def classify_economic_node(user) -> str:
    state = (getattr(user, "economic_node_state", None) or "").strip().lower()
    if state == BANNED:
        return BANNED
    if state == SOFT_DISABLED:
        return SOFT_DISABLED
    if has_economic_participation(user):
        return ACTIVE
    return GHOST


def user_node_summary(user) -> dict[str, Any]:
    state = classify_economic_node(user)
    return {
        "economic_node_state": state,
        "freebie_claimed": has_claimed_freebies(user),
        "has_interaction_activity": has_interaction_activity(user),
        "has_wallet_activity": has_wallet_activity(user),
        "is_active_economic_node": is_active_economic_node(user),
        "counts_in_leaderboard": state in LEADERBOARD_VISIBLE or (
            state == GHOST and has_economic_participation(user)
        ),
    }


def promote_to_active_node(user, *, reason: str = "participation") -> None:
    """Mark user as an active economic participant."""
    now = datetime.utcnow()
    user.economic_node_state = ACTIVE
    user.economic_node_state_at = now
    user.is_active = True
    if reason == "freebie_claim" and not getattr(user, "freebie_claimed_at", None):
        user.freebie_claimed_at = now
    if getattr(user, "soft_disabled_at", None):
        user.soft_disabled_at = None


def mark_ghost_node(user) -> None:
    if classify_economic_node(user) == ACTIVE:
        return
    user.economic_node_state = GHOST
    user.economic_node_state_at = datetime.utcnow()


def soft_disable_node(user) -> None:
    user.economic_node_state = SOFT_DISABLED
    user.economic_node_state_at = datetime.utcnow()
    user.soft_disabled_at = datetime.utcnow()
    user.is_active = False


def reactivate_soft_disabled_node(user) -> None:
    """Grace recovery — restore login; user must activate economy again."""
    user.is_active = True
    user.soft_disabled_at = None
    user.inactivity_warning_sent_at = None
    if has_economic_participation(user):
        promote_to_active_node(user, reason="reactivation")
    else:
        mark_ghost_node(user)


def sync_economic_node_state(user) -> str:
    """Recompute state from participation signals without downgrading soft-disabled/banned."""
    current = (getattr(user, "economic_node_state", None) or "").strip().lower()
    if current in (BANNED, SOFT_DISABLED):
        return current
    if has_economic_participation(user):
        promote_to_active_node(user)
        return ACTIVE
    if current == ACTIVE:
        user.economic_node_state = DORMANT
        user.economic_node_state_at = datetime.utcnow()
        return DORMANT
    mark_ghost_node(user)
    return GHOST


def leaderboard_eligible(user) -> bool:
    if getattr(user, "is_deleted", False):
        return False
    if not is_active_economic_node(user):
        return False
    if not has_economic_participation(user):
        return False
    return True
