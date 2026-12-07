"""Notification text for tier reward breakdowns (track TIA / favourites)."""

from __future__ import annotations

from routes.helpers.helpers_complete import format_signed


def creator_reward_message2(
    creator_username: str,
    creator_rewards: dict,
    *,
    event_label: str = "interaction",
    precision: int = 10,
) -> str:
    """Single-line creator payout (matches like/boost notifications)."""
    mccc = format_signed(float(creator_rewards.get("mccc", 0) or 0), precision=precision)
    fuel = format_signed(float(creator_rewards.get("fuel", 0) or 0), precision=precision)
    gas = format_signed(float(creator_rewards.get("gas", 0) or 0), precision=precision)
    return (
        f"🔥 You, {creator_username} {mccc} McCC 🤑💎, "
        f"{fuel} FUEL ⛽, {gas} GAS 🛢️ from this {event_label}."
    )


def track_reward_breakdown_message2(
    *,
    creator_username: str,
    creator_rewards: dict,
    listener_rewards: dict | None = None,
    chain_rewards: dict | None = None,
    event_label: str = "love",
    max_len: int = 255,
    precision: int = 10,
) -> str:
    """
    Creator + listener + chain breakdown for inbox message2.
    Falls back to creator-only line if the full string would exceed max_len.
    """
    creator_line = creator_reward_message2(
        creator_username, creator_rewards, event_label=event_label, precision=precision
    )
    if not listener_rewards and not chain_rewards:
        return creator_line[:max_len]

    def _triple(label: str, rewards: dict) -> str:
        return (
            f"{label}: {format_signed(rewards.get('mccc', 0), precision=precision)} McCC, "
            f"{format_signed(rewards.get('fuel', 0), precision=precision)} FUEL, "
            f"{format_signed(rewards.get('gas', 0), precision=precision)} GAS"
        )

    segments = [_triple("You", creator_rewards)]
    if listener_rewards:
        segments.append(_triple("Listener", listener_rewards))
    if chain_rewards:
        segments.append(_triple("Chain", chain_rewards))

    full = " | ".join(segments)
    if len(full) <= max_len:
        return full
    return creator_line[:max_len]
