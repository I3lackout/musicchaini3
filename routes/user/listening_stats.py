"""Canonical listening counters for analytics, profile, and stream pages.

Counts are **listening events** (sum of ``user_listening.listenings`` per row),
not distinct listener rows or unique users.
"""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import func

from extensions import db
from blockchain_models import Track, TransactionModel, UserListening

OWN_TRACK_PLAYTIME_DIVISOR = 4.0


def _listen_summary_counts_by_track(track_ids: list[int] | None = None) -> dict[int, int]:
    """Committed listen_summary transaction counts per track."""
    q = db.session.query(
        TransactionModel.track_id,
        func.count(TransactionModel.id),
    ).filter(
        TransactionModel.tx_type == "listen_summary",
        TransactionModel.track_id.isnot(None),
    )
    if track_ids is not None:
        if not track_ids:
            return {}
        q = q.filter(TransactionModel.track_id.in_(track_ids))
    rows = q.group_by(TransactionModel.track_id).all()
    return {int(tid): int(cnt or 0) for tid, cnt in rows if tid is not None}


def _listen_summary_unique_listeners_by_track(track_ids: list[int] | None = None) -> dict[int, int]:
    """Distinct listener user_ids on committed listen_summary transactions per track."""
    q = db.session.query(
        TransactionModel.track_id,
        func.count(func.distinct(TransactionModel.user_id)),
    ).filter(
        TransactionModel.tx_type == "listen_summary",
        TransactionModel.track_id.isnot(None),
        TransactionModel.user_id.isnot(None),
    )
    if track_ids is not None:
        if not track_ids:
            return {}
        q = q.filter(TransactionModel.track_id.in_(track_ids))
    rows = q.group_by(TransactionModel.track_id).all()
    return {int(tid): int(cnt or 0) for tid, cnt in rows if tid is not None}


def is_own_track_play(listener, track, *, track_owner=None) -> bool:
    """Return True when the listener is the track's uploader, artist, or creator."""
    if track is None or listener is None:
        return False
    listener_id = getattr(listener, "id", None)
    if listener_id is not None:
        try:
            lid = int(listener_id)
        except (TypeError, ValueError):
            lid = None
        if lid is not None:
            for owner_attr in ("user_id", "artist_id"):
                owner_val = getattr(track, owner_attr, None)
                if owner_val is not None:
                    try:
                        if int(owner_val) == lid:
                            return True
                    except (TypeError, ValueError):
                        pass
            if track_owner is not None and getattr(track_owner, "id", None) is not None:
                try:
                    if int(track_owner.id) == lid:
                        return True
                except (TypeError, ValueError):
                    pass
    listener_username = (getattr(listener, "username", None) or "").strip().lower()
    track_artistname = (getattr(track, "artistname", None) or "").strip().lower()
    if listener_username and track_artistname and listener_username == track_artistname:
        return True
    return False


def effective_listening_playtime(seconds: float, *, own_track: bool) -> float:
    """Apply the 1/4 self-play divisor when a creator listens to their own track."""
    val = float(seconds or 0.0)
    if val <= 0.0:
        return 0.0
    return (val / OWN_TRACK_PLAYTIME_DIVISOR) if own_track else val


def sum_given_listenings(user_id: int) -> int:
    """How many times this user listened to any track (all sessions)."""
    ul_total = int(
        db.session.query(func.coalesce(func.sum(UserListening.listenings), 0))
        .filter(UserListening.user_id == user_id)
        .scalar()
        or 0
    )
    tx_total = int(
        db.session.query(func.count(TransactionModel.id))
        .filter(
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.user_id == user_id,
        )
        .scalar()
        or 0
    )
    return max(ul_total, tx_total)


def sum_received_listenings(track_owner_user_id: int) -> int:
    """How many listenings this user's uploaded tracks received."""
    ul_total = int(
        db.session.query(func.coalesce(func.sum(UserListening.listenings), 0))
        .join(Track, UserListening.track_id == Track.id)
        .filter(Track.user_id == track_owner_user_id, Track.is_deleted == False)
        .scalar()
        or 0
    )
    tx_total = int(
        db.session.query(func.count(TransactionModel.id))
        .join(Track, TransactionModel.track_id == Track.id)
        .filter(
            TransactionModel.tx_type == "listen_summary",
            Track.user_id == track_owner_user_id,
            Track.is_deleted == False,
        )
        .scalar()
        or 0
    )
    return max(ul_total, tx_total)


def sum_given_playtime(user_id: int) -> float:
    """Seconds this user spent listening (given playtime)."""
    total = (
        db.session.query(func.coalesce(func.sum(UserListening.playtime), 0.0))
        .filter(UserListening.user_id == user_id)
        .scalar()
    )
    return float(total or 0.0)


def sum_received_playtime(track_owner_user_id: int) -> float:
    """Seconds listeners spent on this user's tracks."""
    total = (
        db.session.query(func.coalesce(func.sum(UserListening.playtime), 0.0))
        .join(Track, UserListening.track_id == Track.id)
        .filter(Track.user_id == track_owner_user_id, Track.is_deleted == False)
        .scalar()
    )
    return float(total or 0.0)


def sum_track_listening_events_map(track_ids: list[int]) -> dict[int, int]:
    """Sum of listening events per track from the user_listening ledger + committed listen_summary txs."""
    if not track_ids:
        return {}
    rows = (
        db.session.query(
            UserListening.track_id,
            func.coalesce(func.sum(UserListening.listenings), 0),
        )
        .filter(UserListening.track_id.in_(track_ids))
        .group_by(UserListening.track_id)
        .all()
    )
    ul_map = {int(tid): int(cnt or 0) for tid, cnt in rows if tid is not None}
    tx_map = _listen_summary_counts_by_track(track_ids)
    return {
        int(tid): max(ul_map.get(int(tid), 0), tx_map.get(int(tid), 0))
        for tid in track_ids
    }


def count_track_unique_listeners_map(track_ids: list[int]) -> dict[int, int]:
    """Distinct users with at least one listening row or listen_summary tx per track."""
    if not track_ids:
        return {}
    rows = (
        db.session.query(
            UserListening.track_id,
            func.count(func.distinct(UserListening.user_id)),
        )
        .filter(UserListening.track_id.in_(track_ids))
        .group_by(UserListening.track_id)
        .all()
    )
    ul_map = {int(tid): int(cnt or 0) for tid, cnt in rows if tid is not None}
    tx_map = _listen_summary_unique_listeners_by_track(track_ids)
    return {
        int(tid): max(ul_map.get(int(tid), 0), tx_map.get(int(tid), 0))
        for tid in track_ids
    }


def track_listening_stats_map(
    track_ids: list[int],
    denormalized_by_id: dict[int, int] | None = None,
) -> dict[int, dict[str, int]]:
    """
    Per-track listening breakdown for UI and APIs.

    Returns ``total_listenings`` (event sum, max with Track.listenings and listen_summary txs)
    and ``unique_listeners`` (distinct users on that track).
    """
    if not track_ids:
        return {}
    denorm = denormalized_by_id or {}
    ledger_events = sum_track_listening_events_map(track_ids)
    ledger_unique = count_track_unique_listeners_map(track_ids)
    out: dict[int, dict[str, int]] = {}
    for tid in track_ids:
        tid_int = int(tid)
        total = max(
            int(denorm.get(tid_int, 0) or 0),
            ledger_events.get(tid_int, 0),
        )
        out[tid_int] = {
            "total_listenings": total,
            "unique_listeners": ledger_unique.get(tid_int, 0),
        }
    return out


def effective_track_listening_totals(
    track_ids: list[int],
    denormalized_by_id: dict[int, int] | None = None,
) -> dict[int, int]:
    """Display total listenings: max(Track.listenings, ledger sum) per track."""
    stats = track_listening_stats_map(track_ids, denormalized_by_id)
    return {tid: data["total_listenings"] for tid, data in stats.items()}


def sum_platform_listening_events() -> int:
    """Total listening events across all tracks."""
    ul_total = int(db.session.query(func.coalesce(func.sum(UserListening.listenings), 0)).scalar() or 0)
    tx_total = int(
        db.session.query(func.count(TransactionModel.id))
        .filter(TransactionModel.tx_type == "listen_summary")
        .scalar()
        or 0
    )
    return max(ul_total, tx_total)


def count_platform_unique_listeners() -> int:
    """Distinct users who have listened to at least one track."""
    total = db.session.query(func.count(func.distinct(UserListening.user_id))).scalar()
    return int(total or 0)


def top_tracks_listening_breakdown(limit: int = 10) -> list[dict]:
    """
    Per-track listening events vs unique listeners.

    Example: track A → 200 listenings from 33 listeners.
    """
    rows = (
        db.session.query(
            Track.id,
            Track.trackname,
            Track.artistname,
            func.coalesce(func.sum(UserListening.listenings), 0).label("total_listenings"),
            func.count(func.distinct(UserListening.user_id)).label("unique_listeners"),
        )
        .join(UserListening, UserListening.track_id == Track.id)
        .filter(Track.is_deleted == False)
        .group_by(Track.id, Track.trackname, Track.artistname)
        .having(func.coalesce(func.sum(UserListening.listenings), 0) > 0)
        .order_by(func.coalesce(func.sum(UserListening.listenings), 0).desc())
        .limit(limit)
        .all()
    )

    highlights: list[dict] = []
    for track_id, trackname, artistname, total_listenings, unique_listeners in rows:
        events = int(total_listenings or 0)
        listeners = int(unique_listeners or 0)
        avg = round(events / listeners, 1) if listeners > 0 else 0.0
        highlights.append(
            {
                "track_id": int(track_id),
                "trackname": trackname or "Untitled",
                "artistname": artistname or "",
                "total_listenings": events,
                "unique_listeners": listeners,
                "avg_listenings_per_listener": avg,
            }
        )
    return highlights


def summarize_given_playtime(user_id: int, *, user=None) -> dict[str, float | int]:
    """Summarize given playtime with creator self-plays divided by 4."""
    from blockchain_models import User

    listener = user
    if listener is None:
        listener = db.session.get(User, int(user_id))
    listener_stub = listener or SimpleNamespace(id=int(user_id), username=None)

    rows = (
        db.session.query(UserListening.playtime, Track)
        .outerjoin(Track, UserListening.track_id == Track.id)
        .filter(UserListening.user_id == int(user_id))
        .all()
    )

    external_playtime = 0.0
    own_raw_playtime = 0.0
    own_plays_count = 0
    for row_playtime, track in rows:
        secs = float(row_playtime or 0.0)
        if is_own_track_play(listener_stub, track):
            own_plays_count += 1
            if secs > 0.0:
                own_raw_playtime += secs
        elif secs > 0.0:
            external_playtime += secs

    own_effective_playtime = effective_listening_playtime(own_raw_playtime, own_track=True)
    return {
        "external_playtime": external_playtime,
        "own_raw_playtime": own_raw_playtime,
        "own_effective_playtime": own_effective_playtime,
        "effective_given_playtime": external_playtime + own_effective_playtime,
        "raw_given_playtime": external_playtime + own_raw_playtime,
        "own_plays_count": own_plays_count,
    }


def listening_stats_for_user(user) -> dict:
    """Resolved listening stats with User-column fallbacks and 1/4 self-play adjustment."""
    user_id = int(user.id)

    given_listenings = sum_given_listenings(user_id)
    if given_listenings <= 0:
        given_listenings = int(getattr(user, "user_total_given_listenings", 0) or 0)

    given_summary = summarize_given_playtime(user_id, user=user)
    raw_user_col_playtime = float(getattr(user, "user_total_given_playtime", 0) or 0)
    if given_summary["raw_given_playtime"] > 0:
        if raw_user_col_playtime > given_summary["raw_given_playtime"]:
            given_playtime = max(
                0.0,
                raw_user_col_playtime
                - float(given_summary["own_raw_playtime"])
                + float(given_summary["own_effective_playtime"]),
            )
        else:
            given_playtime = float(given_summary["effective_given_playtime"])
    else:
        given_playtime = raw_user_col_playtime

    received_listenings = sum_received_listenings(user_id)
    received_playtime = sum_received_playtime(user_id)
    if received_playtime <= 0:
        received_playtime = float(getattr(user, "user_total_received_playtime", 0) or 0)

    return {
        "total_given_listenings": given_listenings,
        "total_given_playtime": given_playtime,
        "total_received_listenings": received_listenings,
        "total_received_playtime": received_playtime,
        "own_plays_count": int(given_summary["own_plays_count"]),
        "own_plays_playtime": float(given_summary["own_raw_playtime"]),
        "own_plays_effective_playtime": float(given_summary["own_effective_playtime"]),
    }


def just_listened_resource_points(user, *, limit: int = 130) -> list[dict]:
    """
    Per-listening resource deltas when this user listened to others' tracks (listener role).
    """
    return _profile_listening_points(user, role="listened", limit=limit)


def just_listening_resource_points(user, *, limit: int = 130) -> list[dict]:
    """
    Per-listening resource deltas when others listened to this user's tracks (creator role).
    """
    return _profile_listening_points(user, role="listening", limit=limit)


def listening_listened_timeline(user, *, limit: int = 130) -> dict:
    """Chronological merge of listened + listening points for the analytics chart."""
    listened = _profile_listening_points(user, role="listened", limit=0)
    listening = _profile_listening_points(user, role="listening", limit=0)

    if limit > 0 and (len(listened) + len(listening)) > limit:
        half = limit // 2
        if len(listened) <= half:
            listening = listening[-(limit - len(listened)):]
        elif len(listening) <= half:
            listened = listened[-(limit - len(listening)):]
        else:
            listened = listened[-half:]
            listening = listening[-(limit - half):]

    merged = listened + listening
    merged.sort(key=lambda p: (p.get("sort_at") or "", p.get("kind") or "", p.get("track") or ""))

    if limit > 0 and len(merged) > limit:
        merged = merged[-limit:]

    for idx, point in enumerate(merged, start=1):
        point["point"] = idx

    return {
        "points": merged,
        "listened_count": sum(1 for p in merged if p.get("kind") == "listened"),
        "listening_count": sum(1 for p in merged if p.get("kind") == "listening"),
    }


def _profile_listening_points(user, *, role: str, limit: int = 130) -> list[dict]:
    from blockchain_models import User
    from routes.tier.tier_functions import calculate_resource_gain

    user_id = int(user.id)
    if role == "listened":
        rows = (
            db.session.query(UserListening, Track)
            .join(Track, UserListening.track_id == Track.id)
            .filter(
                UserListening.user_id == user_id,
                Track.is_deleted.is_(False),
            )
            .order_by(UserListening.timestamp.asc(), UserListening.id.asc())
            .all()
        )
        row_pairs = [(listening_row, track, user) for listening_row, track in rows]
    elif role == "listening":
        rows = (
            db.session.query(UserListening, Track, User)
            .join(Track, UserListening.track_id == Track.id)
            .join(User, UserListening.user_id == User.id)
            .filter(
                Track.user_id == user_id,
                UserListening.user_id != user_id,
                Track.is_deleted.is_(False),
            )
            .order_by(UserListening.timestamp.asc(), UserListening.id.asc())
            .all()
        )
        row_pairs = [(listening_row, track, listener) for listening_row, track, listener in rows]
    else:
        raise ValueError(f"Unknown role: {role}")

    points: list[dict] = []
    for listening_row, track, listener in row_pairs:
        creator = user if role == "listening" else db.session.get(User, track.user_id)
        if not creator or not listener:
            continue

        own_track = is_own_track_play(listener, track, track_owner=creator)
        if role == "listening" and own_track:
            continue

        seconds = float(
            listening_row.user_given_playtime_specific_track
            or listening_row.playtime
            or listening_row.committed_playtime
            or getattr(listening_row, "user_total_given_playtime", 0.0)
            or getattr(listening_row, "user_total_given_playtime_l", 0.0)
            or getattr(listening_row, "paused_pending_playtime", 0.0)
            or listening_row.time_difference
            or 0.0
        )
        if seconds <= 0.0:
            continue

        listen_count = int(
            listening_row.user_given_listening_specific_track
            or listening_row.listenings
            or 1
        )
        listen_count = max(listen_count, 1)
        raw_single_seconds = seconds / listen_count
        effective_single_seconds = (
            effective_listening_playtime(raw_single_seconds, own_track=own_track)
            if role == "listened"
            else raw_single_seconds
        )

        ts = listening_row.timestamp or listening_row.listened_at or listening_row.last_listen_at
        ts_label = ts.strftime("%Y-%m-%d %H:%M") if ts else "—"
        sort_at = ts.isoformat() if ts else ""
        track_label = (getattr(track, "trackname", None) or getattr(track, "title", None) or "Track").strip()
        listener_name = getattr(listener, "username", None) or "Listener"

        single_rewards = calculate_resource_gain("SEC", effective_single_seconds, listener, creator)
        bucket = single_rewards["listener"] if role == "listened" else single_rewards["creator"]

        for _ in range(listen_count):
            point_entry = {
                "kind": role,
                "timestamp": ts_label,
                "sort_at": sort_at,
                "track": track_label,
                "listener": listener_name,
                "seconds": round(effective_single_seconds, 6),
                "own_track_play": own_track,
                "mccc": round(float(bucket.get("mccc", 0) or 0), 10),
                "fuel": round(float(bucket.get("fuel", 0) or 0), 10),
                "gas": round(float(bucket.get("gas", 0) or 0), 10),
            }
            if own_track:
                point_entry["raw_seconds"] = round(raw_single_seconds, 6)
            points.append(point_entry)

    if limit > 0 and len(points) > limit:
        points = points[-limit:]

    for idx, point in enumerate(points, start=1):
        point["point"] = idx

    return points
