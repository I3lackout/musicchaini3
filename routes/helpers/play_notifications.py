"""Inbox notifications for plays, ads, and live sessions across all 3 rubrics."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Mapping, Optional

from extensions import db
from routes.helpers.helpers_complete import format_signed
from routes.helpers.notification_delivery import stage_notification

logger = logging.getLogger(__name__)

PLAY_NOTIF_COOLDOWN_SECONDS = 600
AD_RATING_COOLDOWN_SECONDS = 300
LIVE_INTERACTION_COOLDOWN_SECONDS = 60


def _reward_summary_line(
    prefix: str,
    rewards: Mapping[str, Any] | None,
    *,
    suffix: str = "",
    precision: int = 10,
) -> str:
    data = rewards or {}
    mccc = format_signed(data.get("mccc", 0) or 0, precision=precision)
    fuel = format_signed(data.get("fuel", 0) or 0, precision=precision)
    gas = format_signed(data.get("gas", 0) or 0, precision=precision)
    line = f"{prefix} {mccc} McCC 💎, {fuel} FUEL ⛽, {gas} GAS 🛢️"
    if suffix:
        line = f"{line} {suffix}"
    return line[:255]


def _recent_notif_exists(
    user_id: int,
    *,
    notif_type: str,
    track_id: Optional[int] = None,
    group_key: Optional[str] = None,
    within_seconds: int = PLAY_NOTIF_COOLDOWN_SECONDS,
) -> bool:
    if within_seconds <= 0:
        return False
    from blockchain_models import Notification

    since = datetime.utcnow() - timedelta(seconds=within_seconds)
    with db.session.no_autoflush:
        query = Notification.query.filter(
            Notification.user_id == int(user_id),
            Notification.notif_type == notif_type,
            Notification.timestamp >= since,
        )
        if track_id is not None:
            query = query.filter(Notification.track_id == int(track_id))
        if group_key:
            query = query.filter(Notification.group_key == group_key[:100])
        return query.first() is not None


def _stage_with_cooldown(
    *,
    user_id: Optional[int],
    notif_type: str,
    message: str,
    message2: Optional[str] = None,
    track_id: Optional[int] = None,
    group_key: Optional[str] = None,
    pentablock_hash: Optional[str] = None,
    cooldown_seconds: int = PLAY_NOTIF_COOLDOWN_SECONDS,
) -> bool:
    if not user_id:
        return False
    uid = int(user_id)
    try:
        if _recent_notif_exists(
            uid,
            notif_type=notif_type,
            track_id=track_id,
            group_key=group_key,
            within_seconds=cooldown_seconds,
        ):
            return False
        row = stage_notification(
            db.session,
            user_id=uid,
            track_id=track_id,
            notif_type=notif_type,
            message=message[:255],
            message2=message2[:255] if message2 else None,
            group_key=group_key[:100] if group_key else None,
            pentablock_hash=pentablock_hash,
        )
        return row is not None
    except Exception:
        logger.debug(
            "play notification skipped type=%s user=%s", notif_type, uid, exc_info=True
        )
        return False


def notify_track_own_play(
    *,
    listener_id: int,
    track,
    listener_rewards: Mapping[str, Any],
    pentablock_hash: Optional[str] = None,
    savings_line: str = "",
) -> bool:
    """Stage an own-play Outbox notification with earned resources + boost/tier savings."""
    track_id = getattr(track, "id", None)
    title = getattr(track, "title", None) or "Untitled track"
    base_line = _reward_summary_line("🤑 You earned", listener_rewards)
    if savings_line:
        candidate = f"{base_line} | {savings_line}"
        if len(candidate) > 255:
            compact_base = _reward_summary_line("🤑 You earned", listener_rewards, precision=8)
            candidate = f"{compact_base} | {savings_line}"
        message2 = candidate[:255]
    else:
        message2 = base_line
    return _stage_with_cooldown(
        user_id=listener_id,
        track_id=track_id,
        notif_type="playtime_own",
        message=f'🎧 You played "{title}"',
        message2=message2,
        group_key=f"track_play_own_{track_id}" if track_id else None,
        pentablock_hash=pentablock_hash,
        cooldown_seconds=PLAY_NOTIF_COOLDOWN_SECONDS,
    )


def notify_ad_view_play(
    *,
    viewer,
    campaign,
    advertiser,
    seconds_viewed: float,
    gross_rewards: Mapping[str, Any],
    aia_points: float,
    pentablock_hash: Optional[str] = None,
) -> int:
    """Stage notifications for both advertiser and viewer on an ad play."""
    viewer_id = int(getattr(viewer, "id", 0) or 0)
    viewer_name = getattr(viewer, "username", None) or "A viewer"
    campaign_id = getattr(campaign, "id", None)
    campaign_title = getattr(campaign, "title", None) or "Ad campaign"
    duration = int(round(float(seconds_viewed or 0)))
    staged = 0

    creator_user_id = getattr(advertiser, "user_id", None) if advertiser else None
    if creator_user_id and int(creator_user_id) != viewer_id:
        if _stage_with_cooldown(
            user_id=int(creator_user_id),
            notif_type="ad_view",
            message=f'📢 {viewer_name} watched your ad "{campaign_title}" ({duration}s)',
            message2=_reward_summary_line(
                f"🔥 +{float(aia_points or 0):.2f} Creator AIA · Viewer earned",
                gross_rewards,
            ),
            group_key=f"ad_view_{campaign_id}_{viewer_id}" if campaign_id else None,
            pentablock_hash=pentablock_hash,
            cooldown_seconds=PLAY_NOTIF_COOLDOWN_SECONDS,
        ):
            staged += 1

    if _stage_with_cooldown(
        user_id=viewer_id,
        notif_type="ad_playtime_own",
        message=f'📺 You played ad "{campaign_title}" ({duration}s)',
        message2=_reward_summary_line(
            "🤑 You earned",
            gross_rewards,
            suffix=f"· +{float(aia_points or 0):.2f} AIA",
        ),
        group_key=f"ad_play_own_{campaign_id}" if campaign_id else None,
        pentablock_hash=pentablock_hash,
        cooldown_seconds=PLAY_NOTIF_COOLDOWN_SECONDS,
    ):
        staged += 1

    return staged


def notify_ad_rating(
    *,
    rater,
    campaign,
    advertiser,
    rating: int,
    comment: str = "",
    is_update: bool = False,
) -> bool:
    """Stage notifications for both advertiser (input) and rater (output) on ad rating."""
    creator_user_id = getattr(advertiser, "user_id", None) if advertiser else None
    rater_id = int(getattr(rater, "id", 0) or 0)
    rater_name = getattr(rater, "username", None) or "A user"
    campaign_id = getattr(campaign, "id", None)
    campaign_title = getattr(campaign, "title", None) or "Ad campaign"
    fallback_msg2 = "Updated campaign rating" if is_update else "New campaign rating"
    clean_comment = (comment or "").strip()

    staged_any = False
    if creator_user_id and int(creator_user_id) != rater_id:
        if _stage_with_cooldown(
            user_id=int(creator_user_id),
            notif_type="ad_rated",
            message=f'⭐ {rater_name} rated your ad "{campaign_title}" ({int(rating)}/5)',
            message2=clean_comment or fallback_msg2,
            group_key=f"ad_rated_{campaign_id}_{rater_id}" if campaign_id else None,
            cooldown_seconds=AD_RATING_COOLDOWN_SECONDS,
        ):
            staged_any = True

    if rater_id:
        if _stage_with_cooldown(
            user_id=rater_id,
            notif_type="ad_rated_own",
            message=f'⭐ You rated ad "{campaign_title}" ({int(rating)}/5)',
            message2=clean_comment or fallback_msg2,
            group_key=f"ad_rated_own_{campaign_id}" if campaign_id else None,
            cooldown_seconds=AD_RATING_COOLDOWN_SECONDS,
        ):
            staged_any = True

    return staged_any


def notify_aia_exchange(*, user_id: int, role: str, result: Mapping[str, Any]) -> bool:
    """Stage a confirmation notification after an AIA-to-resource exchange."""
    used_aia = int(float(result.get("used_aia", 0) or 0))
    return _stage_with_cooldown(
        user_id=int(user_id),
        notif_type="aia_exchange",
        message=f"💱 {role.capitalize()} AIA exchange: {used_aia} AIA converted",
        message2=_reward_summary_line("🤑 You received", result, precision=8),
        group_key=f"aia_exchange_{role}_{int(user_id)}",
        cooldown_seconds=0,
    )


def notify_live_watch_play(
    *,
    viewer,
    live_session,
    viewer_rewards: Mapping[str, Any] | None = None,
    host_rewards: Mapping[str, Any] | None = None,
    seconds_watched: Optional[float] = None,
) -> int:
    """Stage notifications for both host and viewer on live session watchtime."""
    viewer_id = int(getattr(viewer, "id", 0) or 0)
    viewer_name = getattr(viewer, "username", None) or "A viewer"
    session_id = getattr(live_session, "id", None)
    session_title = getattr(live_session, "title", None) or "Live session"
    host_id = getattr(live_session, "host_id", None)
    duration_str = (
        f" ({int(round(float(seconds_watched)))}s)"
        if seconds_watched is not None and float(seconds_watched) > 0
        else ""
    )
    staged = 0

    if host_id and int(host_id) != viewer_id:
        has_host_rewards = any(
            abs(float((host_rewards or {}).get(k, 0) or 0)) > 0
            for k in ("mccc", "fuel", "gas")
        )
        host_msg2 = (
            _reward_summary_line("🤑 You received", host_rewards)
            if has_host_rewards
            else _reward_summary_line("📺 Viewer earned", viewer_rewards)
        )
        if _stage_with_cooldown(
            user_id=int(host_id),
            notif_type="live_watch",
            message=f'🎥 {viewer_name} watched your live session "{session_title}"{duration_str}',
            message2=host_msg2,
            group_key=f"live_watch_{session_id}_{viewer_id}" if session_id else None,
            cooldown_seconds=PLAY_NOTIF_COOLDOWN_SECONDS,
        ):
            staged += 1

    if _stage_with_cooldown(
        user_id=viewer_id,
        notif_type="live_playtime_own",
        message=f'🔴 You watched live session "{session_title}"{duration_str}',
        message2=_reward_summary_line("🤑 You earned", viewer_rewards),
        group_key=f"live_play_own_{session_id}" if session_id else None,
        cooldown_seconds=PLAY_NOTIF_COOLDOWN_SECONDS,
    ):
        staged += 1

    return staged


def notify_live_interaction(
    *,
    sender,
    live_session,
    interaction_type: str,
    multiplier: Any = 1,
    custom_message: str = "",
    notif_prefix: str = "live",
) -> bool:
    """Stage notifications for host (input) and sender (output) on live/session love/boost/tip."""
    host_id = getattr(live_session, "host_id", None) or getattr(live_session, "user_id", None)
    sender_id = int(getattr(sender, "id", 0) or 0)

    kind = (interaction_type or "").lower().strip()
    emoji = {"love": "❤️", "boost": "🔥", "tip": "💰"}.get(kind, "✨")
    sender_name = getattr(sender, "username", None) or "A viewer"
    session_id = getattr(live_session, "id", None)
    session_title = getattr(live_session, "title", None) or "Live session"
    cooldown = 0 if kind == "tip" else LIVE_INTERACTION_COOLDOWN_SECONDS
    clean_msg2 = (custom_message or "").strip() or f"Live session: {session_title}"

    staged_any = False
    if host_id and int(host_id) != sender_id:
        if _stage_with_cooldown(
            user_id=int(host_id),
            notif_type=f"{notif_prefix}_{kind}",
            message=f'{emoji} {sender_name} sent {kind} (x{multiplier}) on "{session_title}"',
            message2=clean_msg2,
            group_key=f"{notif_prefix}_{kind}_{session_id}_{sender_id}" if session_id else None,
            cooldown_seconds=cooldown,
        ):
            staged_any = True

    if sender_id:
        if _stage_with_cooldown(
            user_id=sender_id,
            notif_type=f"{notif_prefix}_{kind}_own",
            message=f'{emoji} You sent {kind} (x{multiplier}) on "{session_title}"',
            message2=clean_msg2,
            group_key=f"{notif_prefix}_{kind}_own_{session_id}" if session_id else None,
            cooldown_seconds=cooldown,
        ):
            staged_any = True

    return staged_any


def notify_session_interaction(
    *,
    sender,
    live_session,
    interaction_type: str,
    multiplier: Any = 1,
    custom_message: str = "",
) -> bool:
    """Stage SIA notifications for host (input) and sender (output)."""
    return notify_live_interaction(
        sender=sender,
        live_session=live_session,
        interaction_type=interaction_type,
        multiplier=multiplier,
        custom_message=custom_message,
        notif_prefix="sia",
    )
