"""
MusicChain Network Terminal — human triad ecology (Creator / Contributor / Activist).

Role rules (MusicChain triad):
  🎨 Creator     — uploaded ≥1 track
  🤝 Contributor — creator who also activates the field (playtime commits and/or TInteractions)
  🎧 Activist    — no uploads, but playtime commits and/or TInteractions

Contributors ⊆ Creators. Activists are disjoint from Creators (no upload).
Distribution bars use the partition: creator-only · contributor bridge · activist.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func, or_

from musicchain.core.listen_triad import MEMORY_DAYS

logger = logging.getLogger(__name__)

NETWORK_WINDOW_DAYS = MEMORY_DAYS

ROLE_DEFINITIONS = {
    "creator": "Uploaded at least one track",
    "contributor": "Creator who also listens or TInteracts (bridge role)",
    "activist": "No uploads — playtime commits and/or TInteractions only",
}


def _naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.replace(tzinfo=None)
    return dt


def _since_naive(days: int = NETWORK_WINDOW_DAYS) -> datetime:
    return _naive_utc(datetime.utcnow() - timedelta(days=int(days)))


def _distinct_user_ids(query) -> Set[int]:
    try:
        return {int(row[0]) for row in query.all() if row[0] is not None}
    except Exception:
        return set()


def _creator_ids(session, Track, *, since: Optional[datetime] = None) -> Set[int]:
    q = (
        session.query(Track.user_id)
        .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
        .distinct()
    )
    if since is not None:
        q = q.filter(Track.uploaded_at >= since)
    return _distinct_user_ids(q)


def _listen_behavior_ids(session, UserListening, *, since: Optional[datetime] = None) -> Set[int]:
    q = session.query(UserListening.user_id).distinct()
    if since is not None:
        q = q.filter(
            or_(
                UserListening.last_committed_at >= since,
                UserListening.timestamp >= since,
                UserListening.last_listen_at >= since,
            )
        )
    else:
        q = q.filter(
            or_(
                UserListening.committed_playtime > 0,
                UserListening.listenings > 0,
                UserListening.playtime > 0,
            )
        )
    ids = _distinct_user_ids(q)
    if since is not None:
        try:
            from musicchain.models.triad_soul_store import ListenTriadEventRow

            since_aware = since.replace(tzinfo=timezone.utc)
            triad_rows = (
                session.query(ListenTriadEventRow.listener_id)
                .filter(ListenTriadEventRow.committed_at >= since_aware)
                .distinct()
            )
            ids |= _distinct_user_ids(triad_rows)
        except Exception:
            pass
    return ids


def _tinteraction_behavior_ids(session, TInteraction, *, since: Optional[datetime] = None) -> Set[int]:
    q = session.query(TInteraction.user_id).distinct()
    if since is not None:
        q = q.filter(TInteraction.timestamp >= since)
    return _distinct_user_ids(q)


def _activist_behavior_ids(
    session,
    UserListening,
    TInteraction,
    *,
    since: Optional[datetime] = None,
) -> Set[int]:
    """Field activation: playtime commits and/or TInteractions."""
    return _listen_behavior_ids(session, UserListening, since=since) | _tinteraction_behavior_ids(
        session, TInteraction, since=since
    )


def _partition_triad_roles(
    creator_ids: Set[int],
    behavior_ids: Set[int],
) -> Tuple[Set[int], Set[int], Set[int]]:
    """
    Returns (all_creators, contributors, activists).

    contributors = creators ∩ field-activation
    activists    = field-activation − creators
    """
    contributors = creator_ids & behavior_ids
    activists = behavior_ids - creator_ids
    return creator_ids, contributors, activists


def _triad_shares(creators: int, contributors: int, activists: int) -> Dict[str, float]:
    """Normalize partition shares (creator-only + contributor bridge + activist)."""
    creator_only = max(0, int(creators) - int(contributors))
    total = float(creator_only + contributors + activists)
    if total <= 0:
        return {"creator": 0.0, "contributor": 0.0, "activist": 0.0, "creator_only": 0.0}
    return {
        "creator_only": round(creator_only / total * 100.0, 1),
        "creator": round(creator_only / total * 100.0, 1),
        "contributor": round(contributors / total * 100.0, 1),
        "activist": round(activists / total * 100.0, 1),
    }


def _field_stability_index(active_creators: int, active_contributors: int, active_activists: int) -> float:
    return float(active_creators * 3 + active_contributors * 2 + active_activists)


def _classify_network_health(fsi: float) -> Dict[str, str]:
    if fsi < 25:
        return {"state": "dormant", "label": "DORMANT", "badge": "❄️", "color": "dormant"}
    if fsi < 80:
        return {"state": "emerging", "label": "EMERGING", "badge": "🌱", "color": "emerging"}
    if fsi < 200:
        return {"state": "stable", "label": "STABLE", "badge": "🟢", "color": "stable"}
    if fsi < 500:
        return {"state": "expanding", "label": "EXPANDING", "badge": "📈", "color": "expanding"}
    return {"state": "booming", "label": "BOOMING", "badge": "🔥", "color": "booming"}


def _bar_width(pct: float) -> int:
    return max(0, min(10, int(round(float(pct) / 10.0))))


def _classify_user_triad_role(
    user_id: int,
    *,
    creators: Set[int],
    contributors: Set[int],
    activists: Set[int],
) -> Optional[str]:
    """Map user to display role: contributor > activist > creator_only."""
    uid = int(user_id)
    if uid in contributors:
        return "contributor"
    if uid in activists:
        return "activist"
    if uid in creators:
        return "creator"
    return None


ROLE_ICONS = {
    "creator": "🎨",
    "contributor": "🤝",
    "activist": "🎧",
}


def _classify_network_resonance(density_pct: float) -> Dict[str, str]:
    if density_pct < 15.0:
        return {"state": "low", "label": "LOW", "badge": "🌑", "color": "low"}
    if density_pct < 40.0:
        return {"state": "medium", "label": "MEDIUM", "badge": "〰️", "color": "medium"}
    return {"state": "high", "label": "HIGH", "badge": "👻", "color": "high"}


def _track_forms_triad(
    *,
    contributors_on_track: Set[int],
    activists_on_track: Set[int],
    track_owner_id: Optional[int],
) -> bool:
    """Triad = creator leg (track owner) + contributor touch + activist touch."""
    if not track_owner_id:
        return False
    return bool(contributors_on_track) and bool(activists_on_track)


def _iso_z(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return dt.isoformat() + "Z"


def _coalesce_ts(*candidates: Optional[datetime]) -> Optional[datetime]:
    for ts in candidates:
        if ts is not None:
            return _naive_utc(ts)
    return None


def _usernames_by_id(session, User, user_ids: Set[int]) -> Dict[int, str]:
    if not user_ids:
        return {}
    try:
        rows = session.query(User.id, User.username).filter(User.id.in_(list(user_ids))).all()
        return {int(uid): (uname or f"user-{uid}") for uid, uname in rows}
    except Exception:
        return {int(uid): f"user-{uid}" for uid in user_ids}


def _track_labels_by_id(session, Track, track_ids: Set[int]) -> Dict[int, str]:
    if not track_ids:
        return {}
    try:
        rows = (
            session.query(Track.id, Track.title, Track.trackname)
            .filter(Track.id.in_(list(track_ids)))
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
            .all()
        )
        out: Dict[int, str] = {}
        for tid, title, trackname in rows:
            label = (title or trackname or f"Track #{tid}").strip()
            out[int(tid)] = label or f"Track #{tid}"
        return out
    except Exception:
        return {int(tid): f"Track #{tid}" for tid in track_ids}


def _collect_track_role_touches(
    session,
    *,
    since: datetime,
    creators: Set[int],
    contributors: Set[int],
    activists: Set[int],
    models: Dict[str, Any],
) -> Tuple[Dict[int, Dict[str, Set[int]]], Set[int]]:
    """
    Per-track sets of contributor/activist user ids that touched the field in window.
    Returns (touches, tracks_with_activity).
    """
    Track = models["Track"]
    UserListening = models["UserListening"]
    TInteraction = models["TInteraction"]

    touches: Dict[int, Dict[str, Set[int]]] = {}
    tracks_with_activity: Set[int] = set()

    def _touch(track_id: int, user_id: int) -> None:
        tid = int(track_id)
        uid = int(user_id)
        tracks_with_activity.add(tid)
        bucket = touches.setdefault(tid, {"contributor": set(), "activist": set()})
        role = _classify_user_triad_role(
            uid, creators=creators, contributors=contributors, activists=activists
        )
        if role == "contributor":
            bucket["contributor"].add(uid)
        elif role == "activist":
            bucket["activist"].add(uid)

    try:
        listen_rows = (
            session.query(UserListening.user_id, UserListening.track_id)
            .filter(
                or_(
                    UserListening.last_committed_at >= since,
                    UserListening.timestamp >= since,
                    UserListening.last_listen_at >= since,
                )
            )
            .distinct()
            .all()
        )
        for user_id, track_id in listen_rows:
            if track_id and user_id:
                _touch(int(track_id), int(user_id))
    except Exception as exc:
        logger.debug("track touch listens skipped: %s", exc)

    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        since_aware = since.replace(tzinfo=timezone.utc)
        triad_rows = (
            session.query(ListenTriadEventRow.listener_id, ListenTriadEventRow.track_id)
            .filter(ListenTriadEventRow.committed_at >= since_aware)
            .distinct()
            .all()
        )
        for user_id, track_id in triad_rows:
            if track_id and user_id:
                _touch(int(track_id), int(user_id))
    except Exception as exc:
        logger.debug("track touch triad events skipped: %s", exc)

    try:
        tia_rows = (
            session.query(TInteraction.user_id, TInteraction.track_id)
            .filter(TInteraction.timestamp >= since, TInteraction.track_id.isnot(None))
            .distinct()
            .all()
        )
        for user_id, track_id in tia_rows:
            if track_id and user_id:
                _touch(int(track_id), int(user_id))
    except Exception as exc:
        logger.debug("track touch tia skipped: %s", exc)

    try:
        upload_rows = (
            session.query(Track.id)
            .filter(Track.uploaded_at >= since)
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
            .all()
        )
        for (track_id,) in upload_rows:
            if track_id:
                tracks_with_activity.add(int(track_id))
    except Exception as exc:
        logger.debug("track touch uploads skipped: %s", exc)

    return touches, tracks_with_activity


def _triads_formed_13d(
    session,
    *,
    since: datetime,
    creators: Set[int],
    contributors: Set[int],
    activists: Set[int],
    models: Dict[str, Any],
) -> Dict[str, Any]:
    Track = models["Track"]
    touches, tracks_with_activity = _collect_track_role_touches(
        session,
        since=since,
        creators=creators,
        contributors=contributors,
        activists=activists,
        models=models,
    )

    track_ids = set(touches.keys()) | tracks_with_activity
    owners: Dict[int, int] = {}
    if track_ids:
        try:
            rows = (
                session.query(Track.id, Track.user_id)
                .filter(Track.id.in_(list(track_ids)))
                .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
                .all()
            )
            owners = {int(tid): int(uid) for tid, uid in rows if uid}
        except Exception as exc:
            logger.debug("triad owners lookup skipped: %s", exc)

    formed = 0
    for tid in track_ids:
        bucket = touches.get(tid, {"contributor": set(), "activist": set()})
        if _track_forms_triad(
            contributors_on_track=bucket.get("contributor", set()),
            activists_on_track=bucket.get("activist", set()),
            track_owner_id=owners.get(tid),
        ):
            formed += 1

    active_tracks = len(tracks_with_activity) or len(track_ids)
    density = round(formed / active_tracks * 100.0, 1) if active_tracks else 0.0
    resonance = _classify_network_resonance(density)

    return {
        "formed": formed,
        "tracks_with_activity": active_tracks,
        "density_pct": density,
        "resonance": resonance,
        "definition": (
            "A triad forms when a track's creator leg, at least one contributor, "
            "and at least one activist all touch the same track in the memory window."
        ),
    }


def _activity_event(
    *,
    role: str,
    verb: str,
    username: str,
    at: datetime,
    track_id: Optional[int] = None,
    track_title: Optional[str] = None,
    target_username: Optional[str] = None,
    user_id: Optional[int] = None,
    event_id: Optional[str] = None,
) -> Dict[str, Any]:
    icon = ROLE_ICONS.get(role, "•")
    if track_id and track_title:
        object_label = track_title
    elif track_id:
        object_label = f"Track #{track_id}"
    elif target_username:
        object_label = target_username
    else:
        object_label = ""

    if target_username and not track_id:
        label = f"{icon} {username} {verb} {target_username}"
    elif object_label:
        label = f"{icon} {username} {verb} {object_label}"
    else:
        label = f"{icon} {username} {verb}"

    payload = {
        "icon": icon,
        "role": role,
        "verb": verb,
        "username": username,
        "user_id": user_id,
        "track_id": track_id,
        "track_title": track_title,
        "target_username": target_username,
        "at": _iso_z(at),
        "label": label,
        "_sort": _naive_utc(at),
    }
    if event_id:
        payload["event_id"] = event_id
    return payload


def _dedupe_activity_events(
    events: List[Dict[str, Any]],
    *,
    proximity_seconds: float = 45.0,
) -> List[Dict[str, Any]]:
    """
    Collapse duplicate heartbeat lines from overlapping sources or race commits.

    Keeps the newest event when the same user performs the same verb on the same
    track within proximity_seconds (listen_triad_events + user_listening overlap).
    """
    sorted_events = sorted(
        events,
        key=lambda e: e.get("_sort") or datetime.min,
        reverse=True,
    )
    seen_event_ids: Set[str] = set()
    without_dup_ids: List[Dict[str, Any]] = []
    for evt in sorted_events:
        event_id = evt.get("event_id")
        if event_id:
            if event_id in seen_event_ids:
                continue
            seen_event_ids.add(str(event_id))
        without_dup_ids.append(evt)

    listen_anchor_at: Dict[Tuple[int, int], datetime] = {}
    dropped: Set[int] = set()
    for idx, evt in enumerate(without_dup_ids):
        if evt.get("verb") != "listened to":
            continue
        sort_at = evt.get("_sort")
        user_id = evt.get("user_id")
        track_id = evt.get("track_id")
        if sort_at is None or user_id is None or track_id is None:
            continue
        key = (int(user_id), int(track_id))
        anchor = listen_anchor_at.get(key)
        if anchor is not None and abs((sort_at - anchor).total_seconds()) <= proximity_seconds:
            dropped.add(idx)
        else:
            listen_anchor_at[key] = sort_at

    return [evt for idx, evt in enumerate(without_dup_ids) if idx not in dropped]


def _recent_triad_activity(
    session,
    *,
    since: datetime,
    creators: Set[int],
    contributors: Set[int],
    activists: Set[int],
    models: Dict[str, Any],
    limit: int = 12,
) -> List[Dict[str, Any]]:
    """Network heartbeat — recent field events tagged by triad role."""
    User = models["User"]
    Track = models["Track"]
    UserListening = models["UserListening"]
    TInteraction = models["TInteraction"]

    events: List[Dict[str, Any]] = []
    user_ids: Set[int] = set()
    track_ids: Set[int] = set()
    since_aware = since.replace(tzinfo=timezone.utc)

    def _stage(evt: Dict[str, Any]) -> None:
        events.append(evt)
        if evt.get("user_id"):
            user_ids.add(int(evt["user_id"]))
        if evt.get("track_id"):
            track_ids.add(int(evt["track_id"]))

    try:
        uploads = (
            session.query(Track.id, Track.user_id, Track.title, Track.trackname, Track.uploaded_at)
            .filter(Track.uploaded_at >= since)
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
            .order_by(Track.uploaded_at.desc())
            .limit(int(limit) * 2)
            .all()
        )
        for tid, uid, title, trackname, uploaded_at in uploads:
            if not uid or not uploaded_at:
                continue
            track_ids.add(int(tid))
            user_ids.add(int(uid))
            track_title = (title or trackname or f"Track #{tid}").strip()
            _stage(
                _activity_event(
                    role="creator",
                    verb="uploaded",
                    username=f"user-{uid}",
                    user_id=int(uid),
                    track_id=int(tid),
                    track_title=track_title,
                    at=_naive_utc(uploaded_at),
                )
            )
    except Exception as exc:
        logger.debug("recent uploads skipped: %s", exc)

    try:
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        listens = (
            session.query(
                ListenTriadEventRow.event_id,
                ListenTriadEventRow.listener_id,
                ListenTriadEventRow.track_id,
                ListenTriadEventRow.committed_at,
            )
            .filter(ListenTriadEventRow.committed_at >= since_aware)
            .order_by(ListenTriadEventRow.committed_at.desc())
            .limit(int(limit) * 3)
            .all()
        )
        for event_id, listener_id, track_id, committed_at in listens:
            role = _classify_user_triad_role(
                int(listener_id),
                creators=creators,
                contributors=contributors,
                activists=activists,
            ) or "activist"
            _stage(
                _activity_event(
                    role=role,
                    verb="listened to",
                    username=f"user-{listener_id}",
                    user_id=int(listener_id),
                    track_id=int(track_id),
                    at=_naive_utc(committed_at),
                    event_id=str(event_id),
                )
            )
        triad_listens_loaded = True
    except Exception as exc:
        logger.debug("recent triad listens skipped: %s", exc)
        triad_listens_loaded = False

    if not triad_listens_loaded:
        try:
            ul_rows = (
                session.query(
                    UserListening.user_id,
                    UserListening.track_id,
                    UserListening.last_committed_at,
                    UserListening.timestamp,
                    UserListening.last_listen_at,
                )
                .filter(
                    or_(
                        UserListening.last_committed_at >= since,
                        UserListening.timestamp >= since,
                        UserListening.last_listen_at >= since,
                    )
                )
                .order_by(UserListening.last_committed_at.desc(), UserListening.timestamp.desc())
                .limit(int(limit) * 3)
                .all()
            )
            for user_id, track_id, last_committed_at, ts, last_listen_at in ul_rows:
                at = _coalesce_ts(last_committed_at, last_listen_at, ts)
                if not at or not track_id:
                    continue
                role = _classify_user_triad_role(
                    int(user_id),
                    creators=creators,
                    contributors=contributors,
                    activists=activists,
                ) or "activist"
                _stage(
                    _activity_event(
                        role=role,
                        verb="listened to",
                        username=f"user-{user_id}",
                        user_id=int(user_id),
                        track_id=int(track_id),
                        at=at,
                    )
                )
        except Exception as exc:
            logger.debug("recent user listening skipped: %s", exc)

    _VERB_MAP = {
        "boost": "boosted",
        "like": "liked",
        "follow": "followed",
        "comment": "commented on",
        "download": "downloaded",
    }

    try:
        tia_rows = (
            session.query(
                TInteraction.user_id,
                TInteraction.track_id,
                TInteraction.interaction_type,
                TInteraction.timestamp,
            )
            .filter(TInteraction.timestamp >= since, TInteraction.track_id.isnot(None))
            .order_by(TInteraction.timestamp.desc())
            .limit(int(limit) * 3)
            .all()
        )
        for user_id, track_id, interaction_type, ts in tia_rows:
            if not user_id or not track_id or not ts:
                continue
            itype = str(interaction_type or "").lower()
            verb = _VERB_MAP.get(itype, f"{itype} on")
            role = _classify_user_triad_role(
                int(user_id),
                creators=creators,
                contributors=contributors,
                activists=activists,
            ) or "contributor"
            _stage(
                _activity_event(
                    role=role,
                    verb=verb,
                    username=f"user-{user_id}",
                    user_id=int(user_id),
                    track_id=int(track_id),
                    at=_naive_utc(ts),
                )
            )
    except Exception as exc:
        logger.debug("recent tia skipped: %s", exc)

    try:
        from blockchain_models import UserFollower

        follow_rows = (
            session.query(
                UserFollower.profile_follower_id,
                UserFollower.profile_followed_id,
                UserFollower.timestamp,
            )
            .filter(UserFollower.timestamp >= since)
            .order_by(UserFollower.timestamp.desc())
            .limit(int(limit))
            .all()
        )
        for follower_id, followed_id, ts in follow_rows:
            if not follower_id or not followed_id or not ts:
                continue
            role = _classify_user_triad_role(
                int(follower_id),
                creators=creators,
                contributors=contributors,
                activists=activists,
            ) or "activist"
            user_ids.add(int(follower_id))
            user_ids.add(int(followed_id))
            _stage(
                _activity_event(
                    role=role,
                    verb="followed",
                    username=f"user-{follower_id}",
                    user_id=int(follower_id),
                    target_username=f"user-{followed_id}",
                    at=_naive_utc(ts),
                )
            )
    except Exception as exc:
        logger.debug("recent user follows skipped: %s", exc)

    names = _usernames_by_id(session, User, user_ids)
    titles = _track_labels_by_id(session, Track, track_ids)

    for evt in events:
        uid = evt.get("user_id")
        if uid and uid in names:
            evt["username"] = names[uid]
        tid = evt.get("track_id")
        if tid and tid in titles:
            evt["track_title"] = titles[tid]
        target = evt.get("target_username")
        if target and target.startswith("user-"):
            try:
                target_id = int(target.split("-", 1)[1])
                if target_id in names:
                    evt["target_username"] = names[target_id]
            except (ValueError, IndexError):
                pass
        icon = ROLE_ICONS.get(evt.get("role"), "•")
        verb = evt.get("verb", "")
        username = evt.get("username", "user")
        if evt.get("target_username") and not evt.get("track_id"):
            evt["label"] = f"{icon} {username} {verb} {evt['target_username']}"
        elif evt.get("track_title"):
            evt["label"] = f"{icon} {username} {verb} {evt['track_title']}"
        else:
            evt["label"] = f"{icon} {username} {verb}"

    events = _dedupe_activity_events(events)
    events.sort(key=lambda e: e.get("_sort") or datetime.min, reverse=True)
    trimmed = events[: int(limit)]
    for evt in trimmed:
        evt.pop("_sort", None)
        evt.pop("event_id", None)
    return trimmed


def _resources_13d(session, *, since_naive: datetime) -> Dict[str, Any]:
    """Triad-linked resources for the memory window."""
    out = {
        "creator_gas": 0.0,
        "creator_fuel": 0.0,
        "contributor_fuel": 0.0,
        "contributor_gas": 0.0,
        "activist_mccc": 0.0,
        "activist_fuel": 0.0,
        "chain_burn_gas": 0.0,
        "chain_burn_fuel": 0.0,
        "chain_mccc": 0.0,
        "upload_fuel": 0.0,
        "upload_gas": 0.0,
        "source": "fallback",
    }
    since_aware = since_naive.replace(tzinfo=timezone.utc)
    end_aware = datetime.now(timezone.utc)

    try:
        from musicchain.models.economic_layer_store import EconomicLayerEventRow

        rows = (
            session.query(
                EconomicLayerEventRow.source_type,
                func.coalesce(func.sum(EconomicLayerEventRow.fuel_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.gas_delta), 0),
                func.coalesce(func.sum(EconomicLayerEventRow.mccc_delta), 0),
            )
            .filter(
                EconomicLayerEventRow.committed_at >= since_aware,
                EconomicLayerEventRow.committed_at < end_aware,
            )
            .group_by(EconomicLayerEventRow.source_type)
            .all()
        )
        if rows:
            out["source"] = "economic_layer_events"
            for source_type, sf, sg, sm in rows:
                st = str(source_type)
                sf, sg, sm = float(sf), float(sg), float(sm)
                if st == "listen_listener":
                    out["activist_mccc"] += sm
                    out["activist_fuel"] += sf
                elif st == "listen_creator":
                    out["creator_gas"] += sg
                    out["creator_fuel"] += sf
                elif st == "listen_chain":
                    out["chain_burn_gas"] += sg
                    out["chain_burn_fuel"] += sf
                    out["chain_mccc"] += sm
                elif st == "track_upload":
                    out["upload_gas"] += sg
                    out["upload_fuel"] += sf
                    out["creator_gas"] += sg
            return {k: round(v, 12) if isinstance(v, float) else v for k, v in out.items()}
    except Exception as exc:
        logger.debug("network terminal event resources skipped: %s", exc)

    try:
        from routes.scoreboard.daily_aggregation import aggregate_daily_data

        daily = aggregate_daily_data(since_naive, datetime.utcnow(), silent=True)
        out["source"] = "daily_aggregate"
        out["activist_mccc"] = float(daily.get("listens_mccc") or 0)
        out["activist_fuel"] = float(daily.get("listens_fuel") or 0)
        out["contributor_fuel"] = float(daily.get("interactions_fuel") or 0) + float(
            daily.get("tia_fuel") or 0
        )
        out["creator_gas"] = float(daily.get("tracks_gas") or 0)
        out["upload_gas"] = float(daily.get("tracks_gas") or 0)
        out["upload_fuel"] = float(daily.get("tracks_fuel") or 0)
        out["chain_burn_gas"] = float(daily.get("generation_chain_gas") or 0)
        out["chain_burn_fuel"] = float(daily.get("generation_chain_fuel") or 0)
        out["chain_mccc"] = float(daily.get("generation_chain_mccc") or 0)
    except Exception as exc:
        logger.debug("network terminal daily resource fallback skipped: %s", exc)

    return {k: round(v, 12) if isinstance(v, float) else v for k, v in out.items()}


def _top_creators_13d(session, Track, User, UserListening, *, since: datetime, limit: int = 10) -> List[Dict[str, Any]]:
    try:
        rows = (
            session.query(
                Track.user_id.label("creator_id"),
                User.username.label("username"),
                func.count(func.distinct(Track.id)).label("tracks"),
                func.coalesce(func.sum(UserListening.listenings), 0).label("listens"),
                func.coalesce(func.sum(UserListening.committed_playtime), 0).label("playtime"),
            )
            .join(User, User.id == Track.user_id)
            .outerjoin(UserListening, UserListening.track_id == Track.id)
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
            .filter(
                or_(
                    UserListening.last_committed_at >= since,
                    UserListening.timestamp >= since,
                )
            )
            .group_by(Track.user_id, User.username)
            .order_by(func.coalesce(func.sum(UserListening.listenings), 0).desc())
            .limit(int(limit))
            .all()
        )
        result = []
        for rank, row in enumerate(rows, start=1):
            result.append(
                {
                    "rank": rank,
                    "user_id": int(row.creator_id),
                    "username": row.username or f"user-{row.creator_id}",
                    "tracks": int(row.tracks or 0),
                    "listens": int(row.listens or 0),
                    "playtime": float(row.playtime or 0),
                }
            )
        return result
    except Exception as exc:
        logger.debug("top creators query skipped: %s", exc)
        return []


def _triad_counts_block(
    creators: int,
    contributors: int,
    activists: int,
    *,
    total_users: int,
) -> Dict[str, Any]:
    shares = _triad_shares(creators, contributors, activists)
    creator_only = max(0, creators - contributors)
    return {
        "creators": creators,
        "contributors": contributors,
        "activists": activists,
        "creator_only": creator_only,
        "total_users": total_users,
        "creator_ratio_pct": round(creators / total_users * 100, 1) if total_users else 0.0,
        "contributor_ratio_pct": round(contributors / total_users * 100, 1) if total_users else 0.0,
        "activist_ratio_pct": round(activists / total_users * 100, 1) if total_users else 0.0,
        "shares": shares,
        "bars": {
            "creator": _bar_width(shares["creator"]),
            "contributor": _bar_width(shares["contributor"]),
            "activist": _bar_width(shares["activist"]),
        },
    }


def _creator_ids_for_identity(session, Track) -> Set[int]:
    """Lifetime creator ids for Identity Chain aggregates."""
    return _creator_ids(session, Track)


def build_network_terminal_payload(session, models: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Full Network Terminal payload for dashboard embedding."""
    if models is None:
        from blockchain_models import Track, TInteraction, User, UserListening

        models = {
            "Track": Track,
            "User": User,
            "UserListening": UserListening,
            "TInteraction": TInteraction,
        }

    Track = models["Track"]
    User = models["User"]
    UserListening = models["UserListening"]
    TInteraction = models["TInteraction"]

    since = _since_naive(NETWORK_WINDOW_DAYS)

    try:
        total_users = int(
            session.query(func.count(User.id))
            .filter(or_(User.is_deleted == False, User.is_deleted.is_(None)))  # noqa: E712
            .scalar()
            or 0
        )
    except Exception:
        total_users = int(session.query(func.count(User.id)).scalar() or 0)

    lifetime_creators_set = _creator_ids(session, Track)
    lifetime_behavior = _activist_behavior_ids(session, UserListening, TInteraction)
    _, lifetime_contributors_set, lifetime_activists_set = _partition_triad_roles(
        lifetime_creators_set, lifetime_behavior
    )

    active_creators_set = _creator_ids(session, Track, since=since)
    active_behavior = _activist_behavior_ids(session, UserListening, TInteraction, since=since)
    _, active_contributors_set, active_activists_set = _partition_triad_roles(
        active_creators_set, active_behavior
    )

    lifetime_creators = len(lifetime_creators_set)
    lifetime_contributors = len(lifetime_contributors_set)
    lifetime_activists = len(lifetime_activists_set)

    active_creators = len(active_creators_set)
    active_contributors = len(active_contributors_set)
    active_activists = len(active_activists_set)

    fsi = _field_stability_index(active_creators, active_contributors, active_activists)
    health = _classify_network_health(fsi)

    resources = _resources_13d(session, since_naive=since)
    top_creators = _top_creators_13d(session, Track, User, UserListening, since=since)
    triads_formed = _triads_formed_13d(
        session,
        since=since,
        creators=active_creators_set,
        contributors=active_contributors_set,
        activists=active_activists_set,
        models=models,
    )
    recent_activity = _recent_triad_activity(
        session,
        since=since,
        creators=active_creators_set,
        contributors=active_contributors_set,
        activists=active_activists_set,
        models=models,
    )

    multi_role_note = (
        "Creator = uploaded tracks. Contributor = creator who also listens or TInteracts. "
        "Activist = no uploads, only playtime commits and/or TInteractions. "
        "Contributors are a subset of creators; activists never include uploaders."
    )

    identity_chain: Dict[str, Any]
    try:
        from musicchain.identity.creator_identity import build_network_identity_payload

        identity_chain = build_network_identity_payload(session, creator_ids=lifetime_creators_set)
    except Exception as exc:
        logger.debug("identity chain terminal block skipped: %s", exc)
        from musicchain.identity.creator_identity import empty_network_identity_payload

        identity_chain = empty_network_identity_payload()

    active_block = {
        **_triad_counts_block(
            active_creators, active_contributors, active_activists, total_users=total_users
        ),
        "fsi": round(fsi, 1),
        "health": health,
    }

    economic_efficiency: Dict[str, Any]
    try:
        from musicchain.core.economic_efficiency import build_economic_efficiency_payload

        economic_efficiency = build_economic_efficiency_payload(
            session,
            window_days=NETWORK_WINDOW_DAYS,
            active_triad=active_block,
            resources=resources,
        )
    except Exception as exc:
        logger.debug("economic efficiency block skipped: %s", exc)
        from musicchain.core.economic_efficiency import empty_economic_efficiency_payload

        economic_efficiency = empty_economic_efficiency_payload(window_days=NETWORK_WINDOW_DAYS)

    return {
        "window_days": NETWORK_WINDOW_DAYS,
        "as_of": datetime.utcnow().isoformat() + "Z",
        "role_definitions": ROLE_DEFINITIONS,
        "lifetime": _triad_counts_block(
            lifetime_creators, lifetime_contributors, lifetime_activists, total_users=total_users
        ),
        "active": active_block,
        "resources_13d": resources,
        "economic_efficiency": economic_efficiency,
        "top_creators_13d": top_creators,
        "triads_formed_13d": triads_formed,
        "recent_triad_activity": recent_activity,
        "multi_role_note": multi_role_note,
        "identity_chain": identity_chain,
    }


def empty_network_terminal_payload() -> Dict[str, Any]:
    from musicchain.core.economic_efficiency import empty_economic_efficiency_payload

    health = _classify_network_health(0)
    zero_block = _triad_counts_block(0, 0, 0, total_users=0)
    return {
        "window_days": NETWORK_WINDOW_DAYS,
        "as_of": datetime.utcnow().isoformat() + "Z",
        "role_definitions": ROLE_DEFINITIONS,
        "lifetime": zero_block,
        "active": {**zero_block, "fsi": 0.0, "health": health},
        "resources_13d": {
            "creator_gas": 0.0,
            "contributor_fuel": 0.0,
            "activist_mccc": 0.0,
            "chain_burn_gas": 0.0,
            "source": "empty",
        },
        "economic_efficiency": empty_economic_efficiency_payload(window_days=NETWORK_WINDOW_DAYS),
        "top_creators_13d": [],
        "triads_formed_13d": {
            "formed": 0,
            "tracks_with_activity": 0,
            "density_pct": 0.0,
            "resonance": _classify_network_resonance(0.0),
            "definition": "",
        },
        "recent_triad_activity": [],
        "multi_role_note": "",
        "identity_chain": {
            "title": "Creator Consensus Layer",
            "creators": 0,
            "verified": 0,
            "unverified": 0,
            "emerging": 0,
            "disputed": 0,
            "authenticity_pct": 0.0,
            "identity_pressure_pct": 0.0,
            "trust_density_pct": 0.0,
            "proof_counts": {"website": 0, "social": 0, "community": 0, "signature": 0, "claims": 0},
            "top_verified_creators": [],
        },
    }
