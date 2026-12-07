"""Growth Hacking & Creator Acquisition core services (Phases 2-4)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Mapping, Optional

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from datetime_utils import naive_utc, utc_now_naive
from musicchain.growth.bootstrap import ensure_growth_schema

logger = logging.getLogger(__name__)

PILOT_CREATOR_TARGET = 10
CREATOR_REFERRAL_WINDOW_DAYS = 30
CREATOR_PUBLISH_INVITER_REWARD = {"mccc": "0.08", "fuel": "0.03", "gas": "0.01"}
CREATOR_PUBLISH_CREATOR_REWARD = {"mccc": "0.05", "fuel": "0.02", "gas": "0.01"}

CREATOR_PR_VERIFIED_FEATURES = (
    {
        "key": "independent_first",
        "title": "Independent-first Discovery",
        "detail": (
            "Newcomer and artist discovery highlights newly uploaded playable tracks "
            "and recent activity regardless of follower count."
        ),
    },
    {
        "key": "thermal_lifecycle",
        "title": "Thermal Track Lifecycle",
        "detail": (
            "Qualified 31s+ listening sessions and real interactions move tracks across "
            "documented thermal states from Cold up through Warm, Uplifting, Rising, and Emerging."
        ),
    },
    {
        "key": "creator_intelligence",
        "title": "Creator Intelligence & Analytics",
        "detail": (
            "Track plays, unique listeners, playtime, saves, follows, thermal progression, "
            "and membership XP live in your creator dashboard."
        ),
    },
    {
        "key": "creative_tools",
        "title": "I3 Audio, Canvas & Motion",
        "detail": (
            "Uploads automatically queue the I3 Promo Pack (audio analysis, canvas artwork, "
            "and motion clip rendering) for Studio Vault."
        ),
    },
    {
        "key": "community_referrals",
        "title": "Community, TrustLedger & Referrals",
        "detail": (
            "Listeners and creators earn participation-scale Node & Discovery rewards inside "
            "the Isystem3 resource ledger with anti-self-referral protections."
        ),
    },
)

DEFAULT_CREATOR_CAMPAIGNS = (
    {
        "slug": "first-track-spotlight",
        "title": "First Track Spotlight",
        "description": (
            "Publish your first playable track on musicchaini3, complete your creator profile, "
            "and enter the newcomer discovery shelf."
        ),
        "campaign_kind": "spotlight",
        "target_genre": None,
        "status": "active",
    },
    {
        "slug": "thermal-rising-challenge",
        "title": "Thermal Rising Challenge",
        "description": (
            "Share a track with your community and track real qualified listens (31s+) as your "
            "thermal status climbs from Cold to Rising and Emerging."
        ),
        "campaign_kind": "newcomer_challenge",
        "target_genre": None,
        "status": "active",
    },
    {
        "slug": "genre-builders-cohort",
        "title": "Genre Builders Cohort (Pilot 10+)",
        "description": (
            "Help grow musicchaini3 beyond a single-artist library: DJs, producers, and remix "
            "creators contributing electronic, hip-hop, ambient, and live sets."
        ),
        "campaign_kind": "community_action",
        "target_genre": "Electronic",
        "status": "active",
    },
)


def _safe_str(val: Any, max_len: int = 255) -> str:
    text = str(val or "").strip()
    return text[:max_len] if len(text) > max_len else text


def _load_role_meta(user) -> dict[str, Any]:
    raw = getattr(user, "role_in_music_industry", None)
    if isinstance(raw, dict):
        meta = dict(raw)
        meta.setdefault("roles", [])
        return meta
    if isinstance(raw, list):
        return {"roles": list(raw), "selection": None}
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parsed.setdefault("roles", [])
                return parsed
            if isinstance(parsed, list):
                return {"roles": list(parsed), "selection": None}
        except Exception:
            return {"primary_role": raw.strip(), "roles": []}
    return {"roles": []}


def _save_role_meta(user, updates: Mapping[str, Any]) -> None:
    from sqlalchemy.orm.attributes import flag_modified

    try:
        from routes.helpers.helpers_complete import _normalize_role_meta

        raw = getattr(user, "role_in_music_industry", None)
        if isinstance(raw, str) and raw.strip():
            meta = _load_role_meta(user)
        else:
            meta = _normalize_role_meta(raw)
    except Exception:
        meta = _load_role_meta(user)
    meta.update(dict(updates))
    user.role_in_music_industry = meta
    try:
        flag_modified(user, "role_in_music_industry")
    except Exception:
        pass


def track_is_playable(track) -> bool:
    if track is None or bool(getattr(track, "is_deleted", False)):
        return False
    return bool(
        getattr(track, "audio_filename", None)
        or getattr(track, "video_filename", None)
        or getattr(track, "external_url", None)
    )


def set_track_visibility(track, *, is_published: bool, is_private: bool) -> None:
    """Persist track publish/private flags on Track and progression_json['visibility']."""
    if track is None:
        return
    try:
        track.is_published = bool(is_published)
    except Exception:
        pass
    try:
        track.is_private = bool(is_private)
    except Exception:
        pass
    try:
        existing = getattr(track, "progression_json", None)
        data = dict(existing) if isinstance(existing, dict) else {}
        data["visibility"] = {
            "is_published": bool(is_published),
            "is_private": bool(is_private),
        }
        track.progression_json = data
        flag_modified(track, "progression_json")
    except Exception:
        pass


def track_is_publicly_discoverable(track) -> bool:
    if not track_is_playable(track):
        return False
    prog = getattr(track, "progression_json", None)
    if isinstance(prog, dict):
        vis = prog.get("visibility")
        if isinstance(vis, dict):
            if vis.get("is_published") is False or bool(vis.get("is_private", False)):
                return False
    if getattr(track, "is_published", True) is False:
        return False
    if bool(getattr(track, "is_private", False)):
        return False
    return True


def user_can_play_track(track, viewer=None) -> bool:
    if not track_is_playable(track):
        return False
    if track_is_publicly_discoverable(track):
        return True
    if viewer is not None and getattr(viewer, "is_authenticated", False):
        if getattr(viewer, "id", None) == getattr(track, "user_id", None):
            return True
        if bool(getattr(viewer, "is_admin", False)):
            return True
    return False


def record_funnel_event(
    session,
    event_type: str,
    *,
    visitor_key: Optional[str] = None,
    user_id: Optional[int] = None,
    track_id: Optional[int] = None,
    referral_code: Optional[str] = None,
    source: Optional[str] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    dedupe_visitor: bool = False,
    commit: bool = True,
):
    """Persist an acquisition funnel event without ever blocking user requests."""
    if not ensure_growth_schema():
        return None
    from musicchain.models.growth_store import FUNNEL_EVENT_TYPES, GrowthFunnelEventRow

    etype = _safe_str(event_type, 48)
    if etype not in FUNNEL_EVENT_TYPES:
        raise ValueError(f"Unsupported funnel event type: {etype}")

    vkey = _safe_str(visitor_key, 64) or None
    ref = _safe_str(referral_code, 32).upper() or None
    src = _safe_str(source, 64) or None

    if dedupe_visitor and vkey:
        since = utc_now_naive() - timedelta(hours=24)
        existing = (
            session.query(GrowthFunnelEventRow.id)
            .filter(
                GrowthFunnelEventRow.event_type == etype,
                GrowthFunnelEventRow.visitor_key == vkey,
                GrowthFunnelEventRow.created_at >= since,
            )
            .first()
        )
        if existing is not None:
            return None

    row = GrowthFunnelEventRow(
        event_type=etype,
        visitor_key=vkey,
        user_id=user_id,
        track_id=track_id,
        referral_code=ref,
        source=src,
        metadata_json=dict(metadata) if metadata else None,
        created_at=utc_now_naive(),
    )
    session.add(row)
    if commit:
        try:
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("Failed committing funnel event %s", etype)
            return None
    return row


def _user_artist_name(user, artist=None) -> str:
    meta = _load_role_meta(user)
    return (
        _safe_str(meta.get("artistname"), 100)
        or _safe_str(getattr(artist, "name", None), 100)
        or _safe_str(getattr(user, "name", None), 100)
        or _safe_str(getattr(user, "username", ""), 100)
    )


def _user_genre(user, artist=None) -> str:
    meta = _load_role_meta(user)
    return (
        _safe_str(meta.get("primary_genre"), 100)
        or _safe_str(getattr(artist, "genre", None), 100)
    )


def _ensure_creator_artist_row(session, user, artist_name: str, genre: str, bio: str) -> None:
    from blockchain_models import Artist

    artist = Artist.query.filter_by(username=user.username).first()
    if artist is None:
        artist = Artist(
            username=user.username,
            name=artist_name,
            genre=genre or None,
            bio=bio or getattr(user, "biography", None),
            signed_up_at=getattr(user, "created_at", None) or utc_now_naive(),
        )
        session.add(artist)
    else:
        artist.name = artist_name
        if genre:
            artist.genre = genre
        if bio:
            artist.bio = bio


def _trust_event_types_for_user(user_id: int) -> set[str]:
    from musicchain.core.trust_block_engine import list_trust_blocks

    try:
        blocks = list_trust_blocks(user_id, limit=500)
        return {str(getattr(b, "event_type", "") or "") for b in blocks}
    except Exception:
        return set()


def _is_account_security_restricted(session, user) -> bool:
    if bool(getattr(user, "is_deleted", False)) or getattr(user, "is_active", True) is False:
        return True
    try:
        from blockchain_models import UserI3Profile

        i3_prof = session.query(UserI3Profile).filter_by(user_id=user.id).first()
        state = str(getattr(i3_prof, "state", "") or "").strip().lower()
        if state in {"blackout", "suspended", "banned"}:
            return True
    except Exception:
        pass

    try:
        from musicchain.core.trust_block_engine import list_trust_blocks

        blocks = list_trust_blocks(user.id, limit=500)
        security_deltas = [
            float(getattr(b, "score_delta", 0.0) or 0.0)
            for b in blocks
            if str(getattr(b, "category", "") or "").lower() == "security"
        ]
        if any(str(getattr(b, "event_type", "") or "").upper() == "ACCOUNT_BAN" for b in blocks):
            return True
        if security_deltas and sum(security_deltas) < 0:
            return True
    except Exception:
        pass
    return False


def _unlock_creator_onboarding_trust(session, user) -> dict[str, Any]:
    """Award idempotent TrustBlocks to verified, unrestricted creators completing onboarding."""
    from musicchain.core.trust_block_engine import (
        append_trust_block,
        bootstrap_trust_blocks_if_needed,
        evaluate_eligibility,
    )

    if _is_account_security_restricted(session, user):
        return {"unlocked": False, "reason": "account_restricted"}

    is_verified = bool(getattr(user, "email_verified", False) or getattr(user, "is_verified", False))
    if not is_verified:
        return {"unlocked": False, "reason": "email_unverified"}

    bootstrap_trust_blocks_if_needed(session, user)
    existing_events = _trust_event_types_for_user(user.id)

    # Sum with bootstrap baseline (4+8 identity, 5 security, 2 economy) => 20+15+8+5+2 = 50.0 (Level 2 Verified Creator)
    grants = (
        ("CREATOR_PROFILE_COMPLETE", 8.0, "identity", "Completed artist profile during Creator Onboarding"),
        ("CREATOR_ONBOARDING_READY", 15.0, "creator", "Completed Creator Onboarding readiness checklist"),
        ("CREATOR_COMMUNITY_PLEDGE", 8.0, "community", "Accepted MusicChain-iThree original & remix creator terms"),
    )
    added = []
    for ev_type, delta, category, reason in grants:
        if ev_type in existing_events:
            continue
        append_trust_block(
            session,
            user.id,
            event_type=ev_type,
            score_delta=delta,
            reason=reason,
            category=category,
            group_key=f"{ev_type.lower()}:{user.id}",
            commit=False,
        )
        added.append(ev_type)

    eligibility = evaluate_eligibility(user, session=session, bootstrap=False)
    return {
        "unlocked": eligibility.public_release,
        "added_blocks": added,
        "trust_score": eligibility.trust_score,
        "level": eligibility.level,
        "level_name": eligibility.level_label,
        "can_upload": eligibility.can_upload,
        "public_release": eligibility.public_release,
    }


def complete_creator_profile_step(
    session,
    user,
    *,
    artistname: str,
    genre: str = "",
    biography: str = "",
    role_tags: str = "independent_artist",
    accept_guidelines: bool = True,
) -> dict[str, Any]:
    """Save creator profile metadata and unlock Level 2 upload eligibility for verified creators."""
    ensure_growth_schema()
    clean_artist = _safe_str(artistname, 100)
    if not clean_artist:
        raise ValueError("Artist or DJ name is required.")
    if not accept_guidelines:
        raise ValueError("Please confirm rights and platform guidelines to publish music.")

    clean_genre = _safe_str(genre, 100)
    clean_bio = _safe_str(biography, 1000)
    clean_role = _safe_str(role_tags, 64) or "independent_artist"

    user.name = clean_artist
    if clean_bio:
        user.biography = clean_bio
    _save_role_meta(
        user,
        {
            "artistname": clean_artist,
            "primary_genre": clean_genre,
            "creator_role": clean_role,
            "creator_onboarding_completed_at": utc_now_naive().isoformat(),
            "guidelines_accepted": True,
        },
    )
    _ensure_creator_artist_row(session, user, clean_artist, clean_genre, clean_bio)
    session.flush()

    trust_info = _unlock_creator_onboarding_trust(session, user)
    record_funnel_event(
        session,
        "onboarding_profile_done",
        user_id=user.id,
        source="creator_onboarding",
        metadata={"artistname": clean_artist, "genre": clean_genre, "role": clean_role},
        commit=False,
    )
    session.commit()
    return {
        "status": creator_onboarding_status(session, user),
        "trust": trust_info,
    }


def creator_onboarding_status(session, user) -> dict[str, Any]:
    """Evaluate 5-step Creator Activation funnel for a logged-in user."""
    from blockchain_models import Artist, Track
    from musicchain.core.trust_block_engine import evaluate_eligibility
    from musicchain.network.node_activation import invite_code_for_user

    artist_row = session.query(Artist).filter_by(username=user.username).first()
    meta = _load_role_meta(user)
    profile_artistname = _safe_str(meta.get("artistname") or getattr(artist_row, "name", None) or getattr(user, "name", None), 100)
    profile_genre = _user_genre(user, artist_row)

    is_verified = bool(getattr(user, "email_verified", False) or getattr(user, "is_verified", False))
    has_artist = bool(profile_artistname)
    has_detail = bool(profile_genre or (getattr(user, "biography", None) or "").strip())
    profile_completed = has_artist and has_detail

    eligibility = evaluate_eligibility(user, session=session, bootstrap=is_verified)

    user_tracks = (
        session.query(Track)
        .filter(Track.user_id == user.id, Track.is_deleted.is_(False))
        .all()
    )
    uploaded_playable = [t for t in user_tracks if track_is_playable(t)]
    published_playable = [t for t in uploaded_playable if track_is_publicly_discoverable(t)]

    steps = [
        {
            "key": "account_verified",
            "title": "1. Verify Account",
            "description": "Confirm your email address so your TrustLedger baseline can initialize.",
            "done": is_verified,
            "cta_label": "Verified" if is_verified else "Resend verification",
            "cta_path": None if is_verified else "/resend-verification",
        },
        {
            "key": "profile_completed",
            "title": "2. Artist Identity & Genre",
            "description": "Set your Artist/DJ name, primary genre, and short bio for listener discovery.",
            "done": profile_completed,
            "cta_label": "Update profile" if profile_completed else "Complete artist profile",
            "cta_path": "#onboarding-profile-form",
        },
        {
            "key": "upload_eligible",
            "title": "3. Publishing Readiness (Level 2)",
            "description": (
                f"Current Trust Score: {eligibility.trust_score}/100 ({eligibility.level_label}). "
                "Requires Level 2 (50+) for public releases."
            ),
            "done": bool(eligibility.can_upload and eligibility.public_release),
            "cta_label": "Ready to publish" if eligibility.public_release else "Complete Step 2 to unlock",
            "cta_path": None,
        },
        {
            "key": "first_track_uploaded",
            "title": "4. Upload Your First Track",
            "description": "Upload an original track, DJ mix, or remix in audio or video format.",
            "done": len(uploaded_playable) > 0,
            "cta_label": "Upload another track" if uploaded_playable else "Upload first track",
            "cta_path": f"/user/{user.username}/upload_track",
        },
        {
            "key": "first_track_published",
            "title": "5. Live in Discovery",
            "description": "Your track is public, playable, and discoverable by new listeners.",
            "done": len(published_playable) > 0,
            "cta_label": "View in Discover" if published_playable else "Publish track",
            "cta_path": "/discover" if published_playable else f"/user/{user.username}/upload_track",
        },
    ]

    completed_count = sum(1 for s in steps if s["done"])
    next_step = next((s for s in steps if not s["done"]), steps[-1])
    code = invite_code_for_user(user)
    try:
        from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
        from musicchain.growth.social_verification import (
            SOCIAL_PROVIDER_CATALOG,
            list_user_social_verifications,
        )

        v12_decision = evaluate_creator_publishing_eligibility(session, user).to_dict()
        try:
            social_summary = list_user_social_verifications(session, int(user.id))
        except Exception:
            social_summary = {
                "verified_count": 0,
                "required_count": 3,
                "valid_providers": [],
                "providers": [
                    {
                        "provider": k,
                        "label": m["label"],
                        "placeholder": m["placeholder"],
                        "oauth_configured": False,
                        "status": "unverified",
                        "verification": None,
                    }
                    for k, m in SOCIAL_PROVIDER_CATALOG.items()
                ],
                "oauth_prerequisites": [],
            }
    except Exception:
        v12_decision = None
        social_summary = None

    return {
        "steps": steps,
        "completed_count": completed_count,
        "total_steps": len(steps),
        "progress_pct": int(round((completed_count / len(steps)) * 100)),
        "is_activated": len(published_playable) > 0,
        "uploaded_count": len(uploaded_playable),
        "published_count": len(published_playable),
        "next_step": next_step,
        "eligibility": {
            "trust_score": eligibility.trust_score,
            "level": eligibility.level,
            "level_name": eligibility.level_label,
            "can_upload": eligibility.can_upload,
            "public_release": eligibility.public_release,
        },
        "v12_publishing": v12_decision,
        "social_verifications": social_summary,
        "invite_code": code,
        "invite_path": f"/for-creators?ref={code}",
        "profile_artistname": profile_artistname,
        "profile_genre": profile_genre,
        "profile_role": _safe_str(meta.get("creator_role") or "independent_artist", 64),
    }


def _track_thermal_snapshot(track) -> dict[str, Any]:
    from musicchain.core.thermal_status_labels import STATUS as THERMAL_LABELS

    default_label = THERMAL_LABELS.get(0, "Cold")
    try:
        from routes.helpers.track_thermal_status import track_thermal_status

        res = track_thermal_status(track)
        if isinstance(res, dict):
            score = int(res.get("score") or res.get("level") or 0)
            label = str(res.get("label") or res.get("status") or THERMAL_LABELS.get(score, default_label))
            return {"score": score, "label": label}
        if isinstance(res, tuple) and res:
            score = int(res[0] or 0)
            return {"score": score, "label": THERMAL_LABELS.get(score, default_label)}
    except Exception:
        pass
    return {"score": 0, "label": default_label}


def discover_artists(
    session,
    *,
    genre: Optional[str] = None,
    search: Optional[str] = None,
    mode: str = "all",
    limit: int = 24,
) -> dict[str, Any]:
    """Return discoverable creators & tracks with newcomer scoring independent of follower count."""
    from blockchain_models import Track, User

    now = utc_now_naive()
    rows = (
        session.query(User, Track)
        .join(Track, Track.user_id == User.id)
        .filter(
            User.is_deleted.is_(False),
            User.is_active.isnot(False),
            Track.is_deleted.is_(False),
        )
        .order_by(Track.uploaded_at.desc())
        .all()
    )

    clean_genre = _safe_str(genre, 64).lower()
    clean_search = _safe_str(search, 80).lower()
    genres_seen: set[str] = set()
    by_user: dict[int, dict[str, Any]] = {}

    for creator, track in rows:
        if not track_is_publicly_discoverable(track):
            continue
        t_genre = (getattr(track, "genre", None) or _user_genre(creator) or "").strip()
        if t_genre:
            genres_seen.add(t_genre)

        artist_display = (_user_artist_name(creator) or getattr(track, "artistname", None) or creator.username).strip()
        if clean_genre and t_genre.lower() != clean_genre:
            continue
        if clean_search:
            haystack = f"{creator.username} {artist_display} {track.title} {t_genre}".lower()
            if clean_search not in haystack:
                continue

        entry = by_user.get(creator.id)
        if entry is None:
            joined_at = naive_utc(getattr(creator, "created_at", None)) or now
            days_since_join = max(0, (now - joined_at).days)
            is_newcomer = days_since_join <= 30
            entry = {
                "user_id": int(creator.id),
                "username": creator.username,
                "artistname": artist_display,
                "genre": t_genre or (_user_genre(creator) or "Independent"),
                "biography": (creator.biography or "").strip(),
                "is_newcomer": is_newcomer,
                "days_since_join": days_since_join,
                "track_count": 0,
                "total_listens": 0,
                "latest_track": None,
                "latest_uploaded_at": None,
                "thermal": {"score": 0, "label": "Cold"},
                "newcomer_score": 0.0,
            }
            by_user[creator.id] = entry

        entry["track_count"] += 1
        entry["total_listens"] += int(getattr(track, "listenings", 0) or 0)
        uploaded_at = naive_utc(getattr(track, "uploaded_at", None)) or now
        if entry["latest_uploaded_at"] is None or uploaded_at > entry["latest_uploaded_at"]:
            thermal = _track_thermal_snapshot(track)
            entry["latest_uploaded_at"] = uploaded_at
            entry["thermal"] = thermal
            entry["latest_track"] = {
                "id": int(track.id),
                "title": track.title,
                "genre": t_genre or entry["genre"],
                "listenings": int(getattr(track, "listenings", 0) or 0),
                "playtime": round(float(getattr(track, "playtime", 0.0) or 0.0), 1),
                "likes_count": int(getattr(track, "like_count", 0) or 0),
                "uploaded_at": uploaded_at.isoformat(),
                "has_audio": bool(getattr(track, "audio_filename", None)),
                "has_video": bool(getattr(track, "video_filename", None)),
                "thermal": thermal,
            }

    artists = list(by_user.values())
    for item in artists:
        days_since_upload = max(0, (now - (item["latest_uploaded_at"] or now)).days)
        recency_boost = max(0.0, 45.0 - min(days_since_upload, 45))
        newcomer_boost = 35.0 if item["is_newcomer"] else 0.0
        thermal_boost = max(0, int(item["thermal"]["score"])) * 12.0
        # Explicitly independent of follower count: rewards newly joined creators & fresh playable tracks.
        item["newcomer_score"] = round(recency_boost + newcomer_boost + thermal_boost + min(item["track_count"], 5) * 3.0, 2)
        if item["latest_uploaded_at"] is not None:
            item["latest_uploaded_at_iso"] = item["latest_uploaded_at"].isoformat()
        else:
            item["latest_uploaded_at_iso"] = None

    clean_mode = (mode or "all").lower()
    if clean_mode == "newcomers":
        artists.sort(key=lambda a: (a["is_newcomer"], a["newcomer_score"], a["latest_uploaded_at"] or now), reverse=True)
    elif clean_mode == "rising":
        artists.sort(key=lambda a: (a["thermal"]["score"], a["newcomer_score"], a["total_listens"]), reverse=True)
    else:
        artists.sort(key=lambda a: (a["newcomer_score"], a["latest_uploaded_at"] or now), reverse=True)

    capped = artists[: max(1, min(int(limit or 24), 100))]
    for item in capped:
        item.pop("latest_uploaded_at", None)

    return {
        "mode": clean_mode,
        "total_creators": len(artists),
        "newcomer_count": sum(1 for a in artists if a["is_newcomer"]),
        "genres": sorted(genres_seen),
        "artists": capped,
    }


def discover_tracks_feed(
    session,
    *,
    mode: str = "newcomers",
    genre: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 24,
) -> list[dict[str, Any]]:
    """Return playable public tracks ranked for multi-creator discovery."""
    from blockchain_models import Track, User

    now = utc_now_naive()
    rows = (
        session.query(Track, User)
        .join(User, User.id == Track.user_id)
        .filter(
            Track.is_deleted.is_(False),
            User.is_deleted.is_(False),
            User.is_active.isnot(False),
        )
        .order_by(Track.uploaded_at.desc())
        .all()
    )
    clean_genre = _safe_str(genre, 64).lower()
    clean_search = _safe_str(search, 80).lower()
    tracks_out = []
    for track, creator in rows:
        if not track_is_publicly_discoverable(track):
            continue
        t_genre = (getattr(track, "genre", None) or _user_genre(creator) or "").strip()
        if clean_genre and t_genre.lower() != clean_genre:
            continue
        artist_display = (_user_artist_name(creator) or getattr(track, "artistname", None) or creator.username).strip()
        if clean_search and clean_search not in f"{track.title} {artist_display} {creator.username} {t_genre}".lower():
            continue

        uploaded_at = naive_utc(getattr(track, "uploaded_at", None)) or now
        creator_joined = naive_utc(getattr(creator, "created_at", None)) or now
        is_newcomer = (now - creator_joined).days <= 30
        thermal = _track_thermal_snapshot(track)
        days_old = max(0, (now - uploaded_at).days)
        score = max(0.0, 30.0 - days_old) + (25.0 if is_newcomer else 0.0) + max(0, thermal["score"]) * 15.0
        tracks_out.append(
            {
                "id": int(track.id),
                "title": track.title,
                "genre": t_genre or "Independent",
                "creator_id": int(creator.id),
                "creator_username": creator.username,
                "artistname": artist_display,
                "is_newcomer": is_newcomer,
                "listenings": int(getattr(track, "listenings", 0) or 0),
                "playtime": round(float(getattr(track, "playtime", 0.0) or 0.0), 1),
                "likes_count": int(getattr(track, "like_count", 0) or 0),
                "followers_count": int(getattr(track, "track_followers_count", 0) or 0),
                "uploaded_at": uploaded_at.isoformat(),
                "thermal": thermal,
                "discovery_score": round(score, 2),
                "_sort_ts": uploaded_at,
            }
        )

    clean_mode = (mode or "newcomers").lower()
    if clean_mode == "rising":
        tracks_out.sort(key=lambda t: (t["thermal"]["score"], t["discovery_score"], t["_sort_ts"]), reverse=True)
    elif clean_mode == "latest":
        tracks_out.sort(key=lambda t: t["_sort_ts"], reverse=True)
    else:
        tracks_out.sort(key=lambda t: (t["is_newcomer"], t["discovery_score"], t["_sort_ts"]), reverse=True)

    result = tracks_out[: max(1, min(int(limit or 24), 100))]
    for item in result:
        item.pop("_sort_ts", None)
    return result


def award_creator_publish_referral(session, creator_user, track) -> Optional[dict[str, Any]]:
    """Credit idempotent creator-acquisition referral when an invited creator publishes a real track."""
    ensure_growth_schema()
    if creator_user is None or not track_is_publicly_discoverable(track):
        return None
    if not (getattr(creator_user, "email_verified", False) or getattr(creator_user, "is_verified", False)):
        return None

    from blockchain_models import User
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.network.community_reward_pipeline import mint_community_reward
    from musicchain.network.node_activation import repair_invitation_from_meta

    invitation = (
        session.query(NetworkNodeInvitation)
        .filter_by(invitee_id=creator_user.id)
        .with_for_update()
        .first()
    )
    if invitation is None:
        repair_invitation_from_meta(session, creator_user)
        invitation = (
            session.query(NetworkNodeInvitation)
            .filter_by(invitee_id=creator_user.id)
            .with_for_update()
            .first()
        )
    if invitation is None:
        return None

    # Anti-self-referral & duplicate guards
    if int(invitation.inviter_id) == int(creator_user.id):
        return None
    rewards = dict(invitation.rewards_json or {})
    if rewards.get("creator_published"):
        return None

    joined_at = naive_utc(getattr(creator_user, "created_at", None) or invitation.created_at)
    if joined_at and (utc_now_naive() - joined_at).days > CREATOR_REFERRAL_WINDOW_DAYS:
        return None

    inviter = session.query(User).get(invitation.inviter_id)
    if inviter is None or bool(getattr(inviter, "is_deleted", False)):
        return None
    inv_email = (getattr(inviter, "email", None) or "").strip().lower()
    cre_email = (getattr(creator_user, "email", None) or "").strip().lower()
    if inv_email and cre_email and inv_email == cre_email:
        return None

    inv_tx = mint_community_reward(
        session,
        inviter,
        CREATOR_PUBLISH_INVITER_REWARD,
        reason="growth.creator_published",
        role="inviter",
        invitation_id=invitation.id,
        extra={"track_id": track.id, "creator_id": creator_user.id},
    )
    cre_tx = mint_community_reward(
        session,
        creator_user,
        CREATOR_PUBLISH_CREATOR_REWARD,
        reason="growth.creator_published",
        role="invitee",
        invitation_id=invitation.id,
        extra={"track_id": track.id},
    )
    rewards["creator_published"] = {
        "track_id": int(track.id),
        "awarded_at": utc_now_naive().isoformat(),
        "inviter_tx": inv_tx,
        "creator_tx": cre_tx,
    }
    invitation.rewards_json = rewards
    record_funnel_event(
        session,
        "creator_referral_awarded",
        user_id=creator_user.id,
        track_id=track.id,
        referral_code=invitation.invite_code,
        source="creator_publish",
        metadata={"inviter_id": int(inviter.id)},
        commit=False,
    )
    session.flush()
    return {
        "invitation_id": int(invitation.id),
        "inviter_id": int(inviter.id),
        "creator_id": int(creator_user.id),
        "track_id": int(track.id),
        "inviter_tx": inv_tx,
        "creator_tx": cre_tx,
    }


def on_track_published(session, creator_user, track) -> dict[str, Any]:
    """Post-upload lifecycle hook shared by monolith & blueprint uploaders."""
    ensure_growth_schema()
    result: dict[str, Any] = {"tracked": False, "creator_referral": None}
    if creator_user is None or not track_is_publicly_discoverable(track):
        return result

    from musicchain.models.growth_store import GrowthFunnelEventRow

    prior = (
        session.query(GrowthFunnelEventRow.id)
        .filter_by(user_id=creator_user.id, event_type="first_track_published")
        .first()
    )
    if prior is None:
        record_funnel_event(
            session,
            "first_track_published",
            user_id=creator_user.id,
            track_id=track.id,
            source="upload_track",
            metadata={"title": track.title, "genre": getattr(track, "genre", None)},
            commit=False,
        )
        result["tracked"] = True

    referral = award_creator_publish_referral(session, creator_user, track)
    result["creator_referral"] = referral
    try:
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("on_track_published commit failed")
    return result


def creator_analytics_summary(session, user, *, days: int = 30) -> dict[str, Any]:
    """Summarize plays, unique listeners, playtime, discoveries, and thermal progression for a creator."""
    ensure_growth_schema()
    from blockchain_models import Track, UserListening
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow

    tracks = (
        session.query(Track)
        .filter(Track.user_id == user.id, Track.is_deleted.is_(False))
        .order_by(Track.uploaded_at.desc())
        .all()
    )
    track_ids = [t.id for t in tracks]

    unique_listeners = 0
    if track_ids:
        try:
            unique_listeners = int(
                session.query(func.count(func.distinct(UserListening.user_id)))
                .filter(UserListening.track_id.in_(track_ids), UserListening.user_id != user.id)
                .scalar()
                or 0
            )
        except Exception:
            unique_listeners = 0

    cutoff = utc_now_naive() - timedelta(days=max(1, int(days)))
    total_discoveries = int(
        session.query(func.count(SuccessfulDiscoveryRow.event_id))
        .filter(SuccessfulDiscoveryRow.creator_id == user.id)
        .scalar()
        or 0
    )
    recent_discoveries = int(
        session.query(func.count(SuccessfulDiscoveryRow.event_id))
        .filter(
            SuccessfulDiscoveryRow.creator_id == user.id,
            SuccessfulDiscoveryRow.created_at >= cutoff,
        )
        .scalar()
        or 0
    )

    track_rows = []
    total_plays = 0
    total_playtime = 0.0
    total_likes = 0
    total_boosts = 0
    total_follows = 0
    total_comments = 0
    published_count = 0

    for t in tracks:
        is_pub = track_is_publicly_discoverable(t)
        if is_pub:
            published_count += 1
        plays = int(getattr(t, "listenings", 0) or 0)
        ptime = float(getattr(t, "playtime", 0.0) or 0.0)
        likes = int(getattr(t, "like_count", 0) or 0)
        boosts = int(getattr(t, "boost_count", 0) or 0)
        follows = int(getattr(t, "track_followers_count", 0) or 0)
        comments = int(getattr(t, "comment_count", 0) or 0)
        thermal = _track_thermal_snapshot(t)

        total_plays += plays
        total_playtime += ptime
        total_likes += likes
        total_boosts += boosts
        total_follows += follows
        total_comments += comments

        track_rows.append(
            {
                "id": int(t.id),
                "title": t.title,
                "genre": getattr(t, "genre", None) or "Independent",
                "is_published": is_pub,
                "uploaded_at": t.uploaded_at.isoformat() if getattr(t, "uploaded_at", None) else None,
                "plays": plays,
                "playtime_seconds": round(ptime, 1),
                "likes": likes,
                "boosts": boosts,
                "follows": follows,
                "comments": comments,
                "thermal": thermal,
            }
        )

    engagement_total = total_likes + total_boosts + total_follows + total_comments
    return {
        "creator_id": int(user.id),
        "username": user.username,
        "artistname": _user_artist_name(user),
        "window_days": int(days),
        "totals": {
            "tracks_total": len(tracks),
            "tracks_published": published_count,
            "plays": total_plays,
            "unique_listeners": unique_listeners,
            "playtime_seconds": round(total_playtime, 1),
            "engagement": engagement_total,
            "likes": total_likes,
            "boosts": total_boosts,
            "follows": total_follows,
            "comments": total_comments,
            "discoveries_total": total_discoveries,
            "discoveries_window": recent_discoveries,
        },
        "tracks": track_rows,
    }


def growth_dashboard_metrics(session, *, days: int = 14) -> dict[str, Any]:
    """Compute North Star (Successful Discoveries/day), creator funnel, retention & catalog diversity."""
    ensure_growth_schema()
    from blockchain_models import Track, User
    from musicchain.core.discovery_events import load_discovery_daily_rollup
    from musicchain.models.growth_store import GrowthFunnelEventRow
    from musicchain.models.network_node_store import NetworkNodeInvitation

    now = utc_now_naive()
    window_days = max(1, min(int(days), 90))
    cutoff = now - timedelta(days=window_days)

    north_star = load_discovery_daily_rollup(session, days=window_days)

    event_rows = (
        session.query(GrowthFunnelEventRow.event_type, func.count(GrowthFunnelEventRow.id))
        .filter(GrowthFunnelEventRow.created_at >= cutoff)
        .group_by(GrowthFunnelEventRow.event_type)
        .all()
    )
    funnel_window = {str(k): int(v or 0) for k, v in event_rows}

    all_event_rows = (
        session.query(GrowthFunnelEventRow.event_type, func.count(GrowthFunnelEventRow.id))
        .group_by(GrowthFunnelEventRow.event_type)
        .all()
    )
    funnel_total = {str(k): int(v or 0) for k, v in all_event_rows}

    total_users = int(session.query(func.count(User.id)).filter(User.is_deleted.is_(False)).scalar() or 0)
    verified_users = int(
        session.query(func.count(User.id))
        .filter(User.is_deleted.is_(False), (User.email_verified.is_(True)) | (User.is_verified.is_(True)))
        .scalar()
        or 0
    )

    pub_tracks = (
        session.query(Track, User)
        .join(User, User.id == Track.user_id)
        .filter(
            Track.is_deleted.is_(False),
            User.is_deleted.is_(False),
            User.is_active.isnot(False),
        )
        .all()
    )
    creator_track_counts: dict[int, int] = {}
    playable_tracks_count = 0
    for track, creator in pub_tracks:
        if not track_is_publicly_discoverable(track):
            continue
        playable_tracks_count += 1
        creator_track_counts[creator.id] = creator_track_counts.get(creator.id, 0) + 1

    active_creators = len(creator_track_counts)
    top_creator_share_pct = 0.0
    if playable_tracks_count > 0 and creator_track_counts:
        top_creator_share_pct = round((max(creator_track_counts.values()) / playable_tracks_count) * 100.0, 1)

    ret_7d_cutoff = now - timedelta(days=7)
    retained_7d = int(
        session.query(func.count(User.id))
        .filter(
            User.is_deleted.is_(False),
            User.created_at < ret_7d_cutoff,
            User.last_login >= ret_7d_cutoff,
        )
        .scalar()
        or 0
    )
    eligible_ret_7d = int(
        session.query(func.count(User.id))
        .filter(User.is_deleted.is_(False), User.created_at < ret_7d_cutoff)
        .scalar()
        or 0
    )

    total_invites = int(session.query(func.count(NetworkNodeInvitation.id)).scalar() or 0)
    validated_invites = int(
        session.query(func.count(NetworkNodeInvitation.id))
        .filter(NetworkNodeInvitation.state == "validated")
        .scalar()
        or 0
    )

    landing_visits = funnel_total.get("landing_visit", 0)
    signups = funnel_total.get("signup_completed", 0) or total_users
    first_pub_creators = max(funnel_total.get("first_track_published", 0), active_creators)

    return {
        "window_days": window_days,
        "north_star": north_star,
        "pilot_goal": {
            "target_active_creators": PILOT_CREATOR_TARGET,
            "current_active_creators": active_creators,
            "progress_pct": min(100, int(round((active_creators / PILOT_CREATOR_TARGET) * 100))),
            "playable_tracks": playable_tracks_count,
            "top_creator_share_pct": top_creator_share_pct,
        },
        "funnel": {
            "total": funnel_total,
            "window": funnel_window,
            "landing_visits": landing_visits,
            "registrations": total_users,
            "verified_users": verified_users,
            "onboarding_completed": funnel_total.get("onboarding_profile_done", 0),
            "activated_creators": first_pub_creators,
            "signup_conversion_pct": round((signups / landing_visits) * 100.0, 1) if landing_visits else 0.0,
            "activation_rate_pct": round((active_creators / total_users) * 100.0, 1) if total_users else 0.0,
        },
        "retention": {
            "retained_7d": retained_7d,
            "cohort_7d_total": eligible_ret_7d,
            "retention_7d_pct": round((retained_7d / eligible_ret_7d) * 100.0, 1) if eligible_ret_7d else 0.0,
        },
        "referrals": {
            "total_invitations": total_invites,
            "validated_invitations": validated_invites,
            "creator_publish_awards": funnel_total.get("creator_referral_awarded", 0),
        },
    }


def ensure_default_creator_campaigns(session) -> None:
    if not ensure_growth_schema():
        return
    from musicchain.models.growth_store import CreatorCampaignRow

    if session.query(CreatorCampaignRow.id).first() is not None:
        return
    for spec in DEFAULT_CREATOR_CAMPAIGNS:
        session.add(CreatorCampaignRow(**spec))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()


def list_creator_campaigns(session, *, user_id: Optional[int] = None) -> list[dict[str, Any]]:
    ensure_default_creator_campaigns(session)
    from musicchain.models.growth_store import CreatorCampaignEntryRow, CreatorCampaignRow

    campaigns = (
        session.query(CreatorCampaignRow)
        .order_by(CreatorCampaignRow.created_at.desc())
        .all()
    )
    counts = dict(
        session.query(CreatorCampaignEntryRow.campaign_id, func.count(CreatorCampaignEntryRow.id))
        .group_by(CreatorCampaignEntryRow.campaign_id)
        .all()
    )
    joined_ids: set[int] = set()
    if user_id is not None:
        joined_ids = {
            cid
            for (cid,) in session.query(CreatorCampaignEntryRow.campaign_id)
            .filter(CreatorCampaignEntryRow.user_id == user_id)
            .all()
        }
    out = []
    for c in campaigns:
        item = c.to_dict(entry_count=int(counts.get(c.id, 0) or 0))
        item["joined"] = c.id in joined_ids
        out.append(item)
    return out


def join_creator_campaign(
    session,
    *,
    campaign_id: int,
    user,
    track_id: Optional[int] = None,
    note: str = "",
) -> dict[str, Any]:
    ensure_default_creator_campaigns(session)
    from blockchain_models import Track
    from musicchain.models.growth_store import CreatorCampaignEntryRow, CreatorCampaignRow

    campaign = session.query(CreatorCampaignRow).get(int(campaign_id))
    if campaign is None:
        raise ValueError("Campaign not found.")
    if campaign.status == "completed":
        raise ValueError("Campaign is already completed.")

    if track_id is not None:
        track = session.query(Track).get(int(track_id))
        if track is None or track.user_id != user.id or not track_is_publicly_discoverable(track):
            raise ValueError("Selected track must be your own publicly published playable track.")

    existing = (
        session.query(CreatorCampaignEntryRow)
        .filter_by(campaign_id=campaign.id, user_id=user.id)
        .first()
    )
    if existing is not None:
        return {"entry": existing.to_dict(), "already_joined": True}

    entry = CreatorCampaignEntryRow(
        campaign_id=campaign.id,
        user_id=user.id,
        track_id=track_id,
        note=_safe_str(note, 280) or None,
        status="submitted",
    )
    session.add(entry)
    record_funnel_event(
        session,
        "campaign_joined",
        user_id=user.id,
        track_id=track_id,
        source=f"campaign:{campaign.slug}",
        commit=False,
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = (
            session.query(CreatorCampaignEntryRow)
            .filter_by(campaign_id=campaign.id, user_id=user.id)
            .first()
        )
        return {"entry": existing.to_dict() if existing else None, "already_joined": True}
    return {"entry": entry.to_dict(), "already_joined": False}


def build_creator_pr_assets(base_url: str = "https://musicchaini3.com", ref_code: str = "") -> dict[str, Any]:
    """Return accurate, production-verified Creator PR copy & OpenGraph metadata."""
    clean_base = base_url.rstrip("/")
    landing_url = f"{clean_base}/for-creators"
    cta_url = f"{clean_base}/signup?role=creator"
    if ref_code:
        landing_url = f"{landing_url}?ref={ref_code}"
        cta_url = f"{cta_url}&ref={ref_code}"

    social_post_en = (
        "🎧 CALLING ALL INDEPENDENT ARTISTS, DJs & PRODUCERS!\n\n"
        "Your Music. Your Chain. Your Community.\n"
        "We're building musicchaini3 — an independent music discovery platform where artists, "
        "listeners and contributors grow together.\n\n"
        "🔥 Independent-first discovery: newcomer tracks stand on real listening & engagement — not follower count.\n"
        "📈 Thermal Track Lifecycle: watch your tracks move from Cold to Rising & Emerging through real plays.\n"
        "🎬 I3 Promo Pack: automatic audio analysis, canvas artwork & motion clips in Studio Vault.\n"
        "⛓️ Built around participation, TrustLedger accountability and community referrals.\n\n"
        f"Join the pilot cohort & publish your first track: {landing_url}\n"
        "#musicchaini3 #IndependentArtists #MusicProducers #DJs #NewMusic #IndieMusic #MusicDiscovery"
    )
    return {
        "headline": "Your Music. Your Chain. Your Community.",
        "subheadline": (
            "Release original tracks, DJ mixes & remixes on an independent music discovery network "
            "built around real listening, thermal progression, and community participation."
        ),
        "landing_url": landing_url,
        "cta_url": cta_url,
        "og": {
            "title": "For Creators — Your Music. Your Chain. Your Community. | musicchaini3",
            "description": (
                "Publish independent tracks & DJ mixes, climb Thermal Discovery through real listens, "
                "track Creator Analytics, and generate I3 Audio/Canvas/Motion assets."
            ),
            "url": landing_url,
            "type": "website",
            "site_name": "musicchaini3",
        },
        "features": list(CREATOR_PR_VERIFIED_FEATURES),
        "social_post_en": social_post_en,
    }
