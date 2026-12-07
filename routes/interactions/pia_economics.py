"""Monolith PIA (profile interaction) reward economics — single source of truth."""

from __future__ import annotations

from typing import Any, Dict

PINTERACTION_REWARDS: Dict[str, Dict[str, float]] = {
    "stalk": {"mccc": 0.25, "fuel": 0.031, "gas": 0.13},
    "hugg": {"mccc": 0.0, "fuel": 0.52, "gas": 1.03},
    "promote": {"mccc": 0.025, "fuel": 0.0, "gas": 2.13},
    "collab_request": {"mccc": 0.0013, "fuel": 2.13, "gas": 0.0},
    "inspire": {"mccc": 0.5, "fuel": 1.31, "gas": 0.013},
    "propose_trade": {"mccc": 0.075, "fuel": 0.075, "gas": 0.075},
    "favourite": {"mccc": 0.025, "fuel": 1.013, "gas": 1.75},
    "mentor": {"mccc": 2.13, "fuel": 1.0, "gas": 1.0},
    "send_gift": {"mccc": 1.0, "fuel": 1.0, "gas": 1.0},
    "remix_request": {"mccc": 0.031, "fuel": 0.025, "gas": 0.876},
    "mindblown": {"mccc": 1.25, "fuel": 2.31, "gas": 3.1},
    "peek": {"mccc": 0.049, "fuel": 0.021, "gas": 0.043},
}

INTERACTION_VALUE = 0.013
BURN_RATE = 0.18
ACTIVE_FUEL_SHARE = 0.331
ACTIVE_GAS_SHARE = 0.113
PASSIVE_FUEL_SHARE = 0.111
PASSIVE_GAS_SHARE = 0.264
ACTIVE_MCCC_GAIN = 0.00023
PASSIVE_MCCC_GAIN = 0.00016
MCCC_BURN_RATE = 0.000031

_ZERO = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}


def get_pinteraction_reward(interaction_type: str) -> Dict[str, float]:
    return dict(PINTERACTION_REWARDS.get(interaction_type, _ZERO))


def compute_pinteraction_flows(interaction_type: str) -> Dict[str, Any]:
    """Compute sender/receiver/chain resource flows for one PIA."""
    reward = get_pinteraction_reward(interaction_type)

    burned_value = INTERACTION_VALUE * BURN_RATE
    remaining_value = INTERACTION_VALUE - burned_value

    fuel_active = remaining_value * ACTIVE_FUEL_SHARE
    gas_active = remaining_value * ACTIVE_GAS_SHARE
    fuel_passive = remaining_value * PASSIVE_FUEL_SHARE
    gas_passive = remaining_value * PASSIVE_GAS_SHARE
    burned_fuel = burned_value * PASSIVE_FUEL_SHARE
    burned_gas = burned_value * PASSIVE_GAS_SHARE
    burned_mccc = MCCC_BURN_RATE

    sender_mccc = ACTIVE_MCCC_GAIN - reward["mccc"]
    receiver_mccc = PASSIVE_MCCC_GAIN + reward["mccc"]

    # Signed net ecosystem delta — reward.* transfers cancel between sender/receiver.
    total_mccc = float(ACTIVE_MCCC_GAIN) + float(PASSIVE_MCCC_GAIN) + float(burned_mccc)
    total_fuel = float(fuel_passive) - float(fuel_active) + float(burned_fuel)
    total_gas = float(gas_active) + float(gas_passive) + float(burned_gas)

    mccc_display = (
        abs(sender_mccc)
        + abs(receiver_mccc)
        + abs(burned_mccc)
    )

    return {
        "reward": reward,
        "fuel_active": float(fuel_active),
        "gas_active": float(gas_active),
        "fuel_passive": float(fuel_passive),
        "gas_passive": float(gas_passive),
        "burned_fuel": float(burned_fuel),
        "burned_gas": float(burned_gas),
        "burned_mccc": float(burned_mccc),
        "sender_mccc": float(sender_mccc),
        "receiver_mccc": float(receiver_mccc),
        "total_mccc": float(total_mccc),
        "total_fuel": float(total_fuel),
        "total_gas": float(total_gas),
        "display_rewards": {
            "mccc": float(mccc_display),
            "fuel": float(reward["fuel"]) + float(fuel_passive) + float(fuel_active),
            "gas": float(reward["gas"]) + float(gas_passive) + float(gas_active),
            "itc": 0.0,
        },
        "sender_costs": {
            "mccc": float(reward["mccc"]),
            "fuel": float(reward["fuel"]) + float(fuel_active),
            "gas": float(reward["gas"]),
            "itc": 0.0,
        },
        "receiver_rewards": {
            "mccc": float(receiver_mccc),
            "fuel": float(reward["fuel"]) + float(fuel_passive),
            "gas": float(reward["gas"]) + float(gas_passive),
            "itc": 0.0,
        },
    }


def get_pinteraction_tx_totals(flows: Dict[str, Any]) -> Dict[str, float]:
    """Signed net totals for on-chain tx metadata (matches wallet + chain deltas)."""
    return dict(get_pinteraction_scoreboard_totals(flows))


def get_pinteraction_scoreboard_totals(flows: Dict[str, Any]) -> Dict[str, float]:
    """
    Signed net ecosystem delta for the daily scoreboard.

    McCC/FUEL/GAS stay small and net-positive when generative; consumptive legs
    remain negative (never abs'd).
    """
    return {
        "total_mccc": float(flows["total_mccc"]),
        "total_fuel": float(flows["total_fuel"]),
        "total_gas": float(flows["total_gas"]),
    }


def get_pinteraction_signed_legs(flows: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Signed activist / creator / chain legs (sum equals scoreboard net totals)."""
    reward = flows["reward"]
    sender = flows["sender_costs"]
    receiver = flows["receiver_rewards"]
    return {
        "activist": {
            "mccc": float(flows["sender_mccc"]),
            "fuel": -float(sender["fuel"]),
            "gas": float(flows["gas_active"]) - float(reward["gas"]),
        },
        "creator": {
            "mccc": float(receiver["mccc"]),
            "fuel": float(receiver["fuel"]),
            "gas": float(receiver["gas"]),
        },
        "chain": {
            "mccc": float(flows["burned_mccc"]),
            "fuel": float(flows["burned_fuel"]),
            "gas": float(flows["burned_gas"]),
        },
    }


def build_pinteraction_tx_payload(interaction_type: str, emoji: str = "") -> Dict[str, Any]:
    """Build on-chain tx payload with per-interaction reward + leg values."""
    flows = compute_pinteraction_flows(interaction_type)
    totals = get_pinteraction_tx_totals(flows)
    reward = flows["reward"]
    legs = get_pinteraction_signed_legs(flows)
    activist = legs["activist"]
    creator = legs["creator"]
    chain = legs["chain"]
    return {
        "activist_fuel": activist["fuel"],
        "activist_gas": activist["gas"],
        "activist_mccc": activist["mccc"],
        "creator_fuel": creator["fuel"],
        "creator_gas": creator["gas"],
        "creator_mccc": creator["mccc"],
        "burned_fuel": chain["fuel"],
        "burned_gas": chain["gas"],
        "burned_mccc": chain["mccc"],
        "FUEL": float(totals["total_fuel"]),
        "GAS": float(totals["total_gas"]),
        "McCC": float(reward["mccc"]),
        "reward_mccc": float(reward["mccc"]),
        "reward_fuel": float(reward["fuel"]),
        "reward_gas": float(reward["gas"]),
        "total_mccc": totals["total_mccc"],
        "total_fuel": totals["total_fuel"],
        "total_gas": totals["total_gas"],
        "PIA": -1,
        "TIA": 0,
        "interaction": interaction_type,
        "emoji": emoji,
        "source": "pinteraction",
    }


def apply_pinteraction_economics(current_user, target_user, interaction_type: str) -> Dict[str, Any]:
    """Mutate user + MusicChain balances using monolith PIA economics."""
    from blockchain_models import MusicChain, MusicChainLog, db
    from datetime_utils import utc_now, utc_now_naive

    flows = compute_pinteraction_flows(interaction_type)
    reward = flows["reward"]

    current_user.mccc_balance = float(current_user.mccc_balance or 0) - float(reward["mccc"])
    current_user.fuel_balance = float(current_user.fuel_balance or 0) - float(reward["fuel"])
    current_user.gas_balance = float(current_user.gas_balance or 0) - float(reward["gas"])

    current_user.fuel_balance -= flows["fuel_active"]
    current_user.gas_balance += flows["gas_active"]
    current_user.mccc_balance += ACTIVE_MCCC_GAIN

    target_user.fuel_balance = float(target_user.fuel_balance or 0) + flows["fuel_passive"] + float(reward["fuel"])
    target_user.gas_balance = float(target_user.gas_balance or 0) + flows["gas_passive"] + float(reward["gas"])
    target_user.mccc_balance = float(target_user.mccc_balance or 0) + PASSIVE_MCCC_GAIN + float(reward["mccc"])

    musicchain = db.session.query(MusicChain).first()
    if not musicchain:
        musicchain = MusicChain(
            musicchain_balance_gas=flows["burned_gas"],
            musicchain_balance_fuel=flows["burned_fuel"],
            musicchain_balance_mccc=flows["burned_mccc"],
            musicchain_interaction=str(INTERACTION_VALUE),
        )
        db.session.add(musicchain)
    else:
        musicchain.musicchain_balance_gas = float(musicchain.musicchain_balance_gas or 0) + flows["burned_gas"]
        musicchain.musicchain_balance_fuel = float(musicchain.musicchain_balance_fuel or 0) + flows["burned_fuel"]
        musicchain.musicchain_balance_mccc = float(musicchain.musicchain_balance_mccc or 0) + flows["burned_mccc"]
        current_interaction = float(musicchain.musicchain_interaction or 0)
        musicchain.musicchain_interaction = str(current_interaction + INTERACTION_VALUE)

        db.session.add(
            MusicChainLog(
                user_id=current_user.id,
                track_id=None,
                fuel_delta=-abs(flows["burned_fuel"]),
                gas_delta=-abs(flows["burned_gas"]),
                mccc_delta=flows["burned_mccc"],
                itc_delta=0.0,
                reason="burned_PInteraction_passive_resource",
                timestamp=utc_now(),
            )
        )

    flows["musicchain"] = musicchain
    flows["timestamp"] = utc_now_naive()
    return flows


def get_pia_tx_payload(interaction_type: str, from_user_id: int, to_user_id: int) -> Dict[str, Any] | None:
    """Load stored on-chain PIA tx payload when available."""
    from blockchain_models import TransactionModel, db

    tx = (
        db.session.query(TransactionModel)
        .filter(
            TransactionModel.tx_type == f"pinteraction_{interaction_type}",
            TransactionModel.from_user == from_user_id,
            TransactionModel.to_user == to_user_id,
        )
        .order_by(TransactionModel.timestamp.desc())
        .first()
    )
    if not tx or not tx.data:
        return None
    if isinstance(tx.data, str):
        import json
        try:
            return json.loads(tx.data)
        except (TypeError, ValueError):
            return None
    return tx.data if isinstance(tx.data, dict) else None


def get_pia_role_resources(interaction_type: str, role: str, *, from_user_id: int | None = None, to_user_id: int | None = None) -> Dict[str, float]:
    """Return mccc/fuel/gas for sender costs or receiver rewards (stream / PInteractions display)."""
    flows = compute_pinteraction_flows(interaction_type)
    if role == "sender":
        return dict(flows["sender_costs"])
    return dict(flows["receiver_rewards"])


def _pia_effective_count(rows) -> int:
    total = 0
    for row in rows:
        count = int(getattr(row, "pinteraction_count", 0) or 0)
        total += count if count > 0 else 1
    return total


def summarize_user_pia_stats(user_id: int) -> dict[str, dict]:
    """
    Aggregate PIA resource totals per interaction type for analytics.

    Uses monolith economics (compute_pinteraction_flows) × real DB rows,
    not the legacy hardcoded flat rewards (e.g. stalk/favourite ≠ 1 McCC each).
    """
    from blockchain_models import PInteraction

    stats: dict[str, dict] = {}
    for itype in sorted(PINTERACTION_REWARDS.keys()):
        flows = compute_pinteraction_flows(itype)
        sender = flows["sender_costs"]
        receiver = flows["receiver_rewards"]

        given_rows = (
            PInteraction.query.filter_by(user_id=int(user_id), interaction_type=itype).all()
        )
        received_rows = (
            PInteraction.query.filter_by(target_user_id=int(user_id), interaction_type=itype).all()
        )

        given_count = _pia_effective_count(given_rows)
        received_count = _pia_effective_count(received_rows)
        if given_count == 0 and received_count == 0:
            continue

        stats[itype] = {
            "given": {
                "count": given_count,
                "mccc": round(given_count * float(sender["mccc"]), 10),
                "fuel": round(given_count * float(sender["fuel"]), 10),
                "gas": round(given_count * float(sender["gas"]), 10),
            },
            "received": {
                "count": received_count,
                "mccc": round(received_count * float(receiver["mccc"]), 10),
                "fuel": round(received_count * float(receiver["fuel"]), 10),
                "gas": round(received_count * float(receiver["gas"]), 10),
            },
        }
    return stats
