"""Fan-out inbox alerts for profile followers and track followers."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Iterable, Optional, Set

from extensions import db

logger = logging.getLogger(__name__)

DEDUP_DEFAULT_SECONDS = 3600
LIVE_DEDUP_SECONDS = 6 * 3600


def _creator_display_name(creator, track=None) -> str:
    if track is not None:
        name = getattr(track, "artistname", None)
        if name:
            return str(name)
    if creator is not None:
        name = getattr(creator, "username", None) or getattr(creator, "display_name", None)
        if name:
            return str(name)
    return "A creator"


def _track_title(track) -> str:
    return (
        getattr(track, "title", None)
        or getattr(track, "trackname", None)
        or "Untitled track"
    )


def profile_follower_ids(creator_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    from blockchain_models import UserFollower

    ids = {
        int(row.profile_follower_id)
        for row in UserFollower.query.filter_by(profile_followed_id=creator_id).all()
        if row.profile_follower_id
    }
    if exclude_user_id:
        ids.discard(int(exclude_user_id))
    return ids


def pia_watcher_ids(
    creator_id: int,
    interaction_type: str,
    *,
    exclude_user_id: Optional[int] = None,
) -> Set[int]:
    """Users who sent a profile PIA (favourite, stalk, …) toward this creator."""
    from blockchain_models import PInteraction

    ids = {
        int(uid)
        for (uid,) in (
            db.session.query(PInteraction.user_id)
            .filter(
                PInteraction.target_user_id == int(creator_id),
                PInteraction.interaction_type == interaction_type,
                PInteraction.user_id.isnot(None),
            )
            .distinct()
            .all()
        )
        if uid
    }
    if exclude_user_id:
        ids.discard(int(exclude_user_id))
    return ids


def user_stalk_watcher_ids(creator_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    """Users stalking this creator via UserStalk (paired with favourite PIA in UI)."""
    from blockchain_models import UserStalk

    ids = {
        int(row.user_id)
        for row in UserStalk.query.filter_by(target_user_id=int(creator_id)).all()
        if row.user_id
    }
    if exclude_user_id:
        ids.discard(int(exclude_user_id))
    return ids


def creator_watch_audience(creator_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    """
    Activists watching a creator — same social graph for live + ad alerts:
      · profile follow (UserFollower)
      · favourite PIA toward creator
      · stalk PIA toward creator
      · UserStalk row toward creator
    """
    cid = int(creator_id)
    audience = profile_follower_ids(cid, exclude_user_id=exclude_user_id)
    audience |= pia_watcher_ids(cid, "favourite", exclude_user_id=exclude_user_id)
    audience |= pia_watcher_ids(cid, "stalk", exclude_user_id=exclude_user_id)
    audience |= user_stalk_watcher_ids(cid, exclude_user_id=exclude_user_id)
    if exclude_user_id:
        audience.discard(int(exclude_user_id))
    return audience


def track_follower_ids(track_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    from blockchain_models import TrackFollower

    ids: Set[int] = set()
    for row in TrackFollower.query.filter_by(track_id=track_id).all():
        uid = row.follower_id or row.user_id
        if uid:
            ids.add(int(uid))
    if exclude_user_id:
        ids.discard(int(exclude_user_id))
    return ids


def favourite_watcher_ids(creator_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    from blockchain_models import Track, UserFavourite

    ids = {
        int(uid)
        for (uid,) in (
            db.session.query(UserFavourite.user_id)
            .join(Track, Track.id == UserFavourite.track_id)
            .filter(Track.user_id == creator_id)
            .distinct()
            .all()
        )
        if uid
    }
    if exclude_user_id:
        ids.discard(int(exclude_user_id))
    return ids


def creator_release_audience(creator_id: int, *, exclude_user_id: Optional[int] = None) -> Set[int]:
    """Watch audience + anyone who favourited any track by this creator (new-track alerts)."""
    audience = creator_watch_audience(creator_id, exclude_user_id=exclude_user_id)
    audience |= favourite_watcher_ids(creator_id, exclude_user_id=exclude_user_id)
    return audience


def _recent_notification_exists(
    user_id: int,
    *,
    notif_type: str,
    group_key: Optional[str] = None,
    track_id: Optional[int] = None,
    within_seconds: int = DEDUP_DEFAULT_SECONDS,
) -> bool:
    from blockchain_models import Notification

    since = datetime.utcnow() - timedelta(seconds=max(within_seconds, 0))
    query = Notification.query.filter(
        Notification.user_id == user_id,
        Notification.notif_type == notif_type,
        Notification.timestamp >= since,
    )
    if group_key:
        query = query.filter(Notification.group_key == group_key)
    if track_id is not None:
        query = query.filter(Notification.track_id == track_id)
    try:
        return query.first() is not None
    except Exception:
        logger.debug("recent notification lookup failed", exc_info=True)
        try:
            from routes.helpers.notification_schema import ensure_notification_columns

            ensure_notification_columns()
            return query.first() is not None
        except Exception:
            return False


def queue_notifications(
    recipient_ids: Iterable[int],
    *,
    notif_type: str,
    message: str,
    message2: Optional[str] = None,
    track_id: Optional[int] = None,
    group_key: Optional[str] = None,
    exclude_user_id: Optional[int] = None,
    dedup_seconds: int = DEDUP_DEFAULT_SECONDS,
) -> int:
    """Stage Notification rows (no commit). Returns count queued."""
    from blockchain_models import Notification

    queued = 0
    seen: Set[int] = set()
    for raw_id in recipient_ids:
        if not raw_id:
            continue
        user_id = int(raw_id)
        if user_id in seen:
            continue
        seen.add(user_id)
        if exclude_user_id and user_id == int(exclude_user_id):
            continue
        if dedup_seconds > 0 and _recent_notification_exists(
            user_id,
            notif_type=notif_type,
            group_key=group_key,
            track_id=track_id,
            within_seconds=dedup_seconds,
        ):
            continue
        try:
            from routes.helpers.notification_preferences import should_deliver_inbox

            if not should_deliver_inbox(user_id, notif_type):
                continue
        except Exception:
            pass
        notif = Notification(
            user_id=user_id,
            track_id=track_id,
            notif_type=notif_type,
            message=message,
            message2=message2,
            group_key=group_key,
        )
        db.session.add(notif)
        try:
            from routes.helpers.push_notifications import queue_push_for_notification

            queue_push_for_notification(notif)
        except Exception:
            pass
        queued += 1
    return queued


def flush_creator_alerts() -> int:
    """Commit staged alerts; never raise to callers."""
    try:
        db.session.commit()
        try:
            from routes.helpers.push_notifications import flush_pending_push_notifications

            flush_pending_push_notifications()
        except Exception as push_exc:
            logger.debug("creator_alerts push flush: %s", push_exc)
        return 1
    except Exception as exc:
        logger.warning("creator_alerts commit failed: %s", exc, exc_info=True)
        try:
            from routes.helpers.push_notifications import clear_pending_push_notifications

            clear_pending_push_notifications()
        except Exception:
            pass
        db.session.rollback()
        return 0


def notify_creator_new_track(creator, track, *, event_label: str = "new_track") -> int:
    """Alert profile followers + favouriters that a creator dropped a new track."""
    from blockchain_models import User

    creator_id = int(getattr(creator, "id", creator))
    creator_obj = creator if getattr(creator, "id", None) else User.query.get(creator_id)
    track_id = getattr(track, "id", None)
    artist = _creator_display_name(creator_obj, track)
    title = _track_title(track)
    notif_type = f"creator.{event_label}"
    audience = creator_release_audience(creator_id, exclude_user_id=creator_id)
    count = queue_notifications(
        audience,
        notif_type=notif_type,
        message=f"🎵 {artist} dropped a new track",
        message2=title,
        track_id=track_id,
        group_key=f"creator_track_{track_id}" if track_id else None,
        exclude_user_id=creator_id,
        dedup_seconds=0,
    )
    if count:
        flush_creator_alerts()
    else:
        logger.info(
            "creator new_track: creator_id=%s track_id=%s audience=%s queued=0",
            creator_id,
            track_id,
            len(audience),
        )
    return count


def notify_creator_live_session(host, session, *, went_live: bool = False) -> int:
    """Alert watchers (follow · favourite PIA · stalk PIA) when artist goes live."""
    host_id = int(getattr(host, "id", host))
    session_id = getattr(session, "id", None)
    artist = _creator_display_name(host)
    session_title = getattr(session, "title", None) or "Live session"
    audience = creator_watch_audience(host_id, exclude_user_id=host_id)
    if went_live:
        message = f"🔴 {artist} is live now"
        notif_type = "creator.live"
        group_key = f"creator_live_on_{session_id}" if session_id else None
    else:
        message = f"🎥 {artist} started a live session"
        notif_type = "creator.live_scheduled"
        group_key = f"creator_live_start_{session_id}" if session_id else None
    count = queue_notifications(
        audience,
        notif_type=notif_type,
        message=message,
        message2=session_title,
        track_id=None,
        group_key=group_key,
        exclude_user_id=host_id,
        dedup_seconds=LIVE_DEDUP_SECONDS,
    )
    if count:
        flush_creator_alerts()
    elif not audience:
        logger.info("creator live: host_id=%s session_id=%s audience=0", host_id, session_id)
    return count


def notify_creator_new_ad(creator, campaign) -> int:
    """Alert watchers (follow · favourite PIA · stalk PIA) on new ad campaigns."""
    creator_id = int(getattr(creator, "id", creator))
    campaign_id = getattr(campaign, "id", None)
    artist = _creator_display_name(creator)
    title = getattr(campaign, "title", None) or getattr(campaign, "campaign_name", "New ad")
    emoji = getattr(campaign, "emoji", None) or "📢"
    audience = creator_watch_audience(creator_id, exclude_user_id=creator_id)
    count = queue_notifications(
        audience,
        notif_type="creator.new_ad",
        message=f"{emoji} {artist} launched a new ad",
        message2=title,
        track_id=None,
        group_key=f"creator_ad_{campaign_id}" if campaign_id else None,
        exclude_user_id=creator_id,
        dedup_seconds=0,
    )
    if count:
        flush_creator_alerts()
    elif not audience:
        logger.info("creator new_ad: creator_id=%s campaign_id=%s audience=0", creator_id, campaign_id)
    return count


def notify_track_followers_updated(track, *, editor_user_id: Optional[int] = None) -> int:
    """Alert users following this specific track when it is updated."""
    track_id = getattr(track, "id", track)
    artist = _creator_display_name(None, track)
    title = _track_title(track)
    exclude = editor_user_id or getattr(track, "user_id", None)
    count = queue_notifications(
        track_follower_ids(int(track_id), exclude_user_id=exclude),
        notif_type="track.followed_update",
        message=f"✏️ {artist} updated a track you follow",
        message2=title,
        track_id=int(track_id),
        group_key=f"track_update_{track_id}",
        exclude_user_id=int(exclude) if exclude else None,
        dedup_seconds=DEDUP_DEFAULT_SECONDS,
    )
    if count:
        flush_creator_alerts()
    return count


def notify_followers_membership_upgraded(
    user,
    *,
    previous_tier: str,
    new_tier: str,
) -> int:
    """Alert profile followers when a creator upgrades membership tier."""
    creator_id = int(getattr(user, "id", 0) or 0)
    if not creator_id or not new_tier or new_tier == previous_tier:
        return 0

    username = (
        getattr(user, "username", None)
        or getattr(user, "display_name", None)
        or "A creator"
    )
    audience = profile_follower_ids(creator_id, exclude_user_id=creator_id)
    if not audience:
        return 0

    group_key = f"membership_up_{creator_id}_{str(new_tier).lower()}"
    count = queue_notifications(
        audience,
        notif_type="creator.membership_upgrade",
        message=f"⬆️ {username} upgraded membership",
        message2=f"Now {new_tier} tier",
        group_key=group_key,
        exclude_user_id=creator_id,
        dedup_seconds=24 * 3600,
    )
    if count:
        flush_creator_alerts()
    return count
