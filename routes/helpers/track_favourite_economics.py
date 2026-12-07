"""Preview-only creator breakdown for free track favourite notifications."""

from __future__ import annotations

import logging

from routes.helpers.notification_reward_text import creator_reward_message2
from routes.tier.tier_functions import calculate_resource_gain

logger = logging.getLogger(__name__)


def preview_favourite_creator_message2(listener, creator) -> str | None:
    """
    Build message2 for track.favourited without spending TIA or moving balances.
    Uses Like-tier preview so the inbox matches other TInteraction notifications.
    """
    if not listener or not creator:
        return None
    if int(getattr(listener, "id", 0) or 0) == int(getattr(creator, "id", 0) or 0):
        return None

    try:
        preview = calculate_resource_gain(
            action_type="Like",
            play_seconds=1,
            listener=listener,
            creator=creator,
        )
        creator_rewards = {
            k: float(v) for k, v in preview["creator"].items()
        }
        return creator_reward_message2(
            str(getattr(creator, "username", "") or "creator"),
            creator_rewards,
            event_label="love",
        )
    except Exception:
        logger.debug("favourite notification preview failed", exc_info=True)
        return None
