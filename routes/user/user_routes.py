"""
User routes module
Handles user profiles, user track management, and user interactions
"""

from urllib.parse import quote_plus

from flask import Blueprint, render_template, request, abort, jsonify, redirect, flash, url_for
from flask_login import login_required, current_user
from sqlalchemy import func, desc
from math import ceil
from datetime import datetime

from blockchain_models import (
    db, User, Track, UserLike, UserBoost, TrackFollower, Downloadings,
    Commentings, UserComments, UserFavourite, UserListening, PInteraction, TInteraction,
    UserFollower, TIER_ICONS,
)
from routes.tier.tier_functions import calculate_resource_gain, compute_track_reward_totals, normalize_tier_name
from routes.trackblockchain.blockchain_ui_helpers import (
    build_soul_projections_for_trackblocks,
    get_user_profile_trackblocks,
)
from musicchain.analytics.field_weighting import parse_field_weight
from routes.user.listening_stats import track_listening_stats_map
from routes.helpers.tia_i18n import tia_title

# Create blueprint
user_bp = Blueprint('user', __name__, url_prefix='/user')

_LISTENING_REWARD_KEYS = ("mccc", "fuel", "gas")


def _listening_rewards(rewards):
    """Normalize tier calculator output to float dicts for templates/totals."""
    def _role(role_dict):
        return {key: float(role_dict.get(key, 0) or 0) for key in _LISTENING_REWARD_KEYS}

    return {
        'listener': _role(rewards['listener']),
        'creator': _role(rewards['creator']),
        'musicchain': _role(rewards['chain']),
    }


def _zero_reward_totals():
    return {
        'listener': {key: 0.0 for key in _LISTENING_REWARD_KEYS},
        'creator': {key: 0.0 for key in _LISTENING_REWARD_KEYS},
        'musicchain': {key: 0.0 for key in _LISTENING_REWARD_KEYS},
    }


def _track_listen_stats_by_id(tracks: list) -> dict[int, dict[str, int]]:
    """Canonical per-track totals: sum(listenings) with Track.listenings fallback."""
    track_ids = [int(t.id) for t in tracks]
    denorm = {int(t.id): int(t.listenings or 0) for t in tracks}
    return track_listening_stats_map(track_ids, denorm)


def _breakdown_rewards(reward_summary, breakdown_key):
    breakdown = (reward_summary or {}).get('breakdown', {}).get(breakdown_key)
    if not breakdown:
        return _zero_reward_totals()
    return {
        'listener': {key: float(breakdown['listener'][key]) for key in _LISTENING_REWARD_KEYS},
        'creator': {key: float(breakdown['creator'][key]) for key in _LISTENING_REWARD_KEYS},
        'musicchain': {key: float(breakdown['chain'][key]) for key in _LISTENING_REWARD_KEYS},
    }


def _interaction_rewards(action, count, listener, creator):
    calculated = calculate_resource_gain(action, count, listener, creator)
    return {
        'listener': calculated['listener'],
        'creator': calculated['creator'],
        'musicchain': calculated['chain'],
    }


def _resolve_user_track(username, track_id):
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    track = (
        Track.query.filter_by(id=track_id, user_id=user.id)
        .filter(Track.is_deleted == False)
        .first()
        if track_id and track_id > 0
        else None
    )
    if not track:
        track = (
            Track.query.filter_by(user_id=user.id)
            .filter(Track.is_deleted == False)
            .first()
        )
        if not track:
            flash("No tracks found for this user.", "warning")
            return user, None
    return user, track


def _profile_user_data(profile_user):
    """Balance dict for user.html resource display."""
    return {
        "itc_balance": profile_user.itc_balance,
        "fuel_balance": profile_user.fuel_balance,
        "gas_balance": profile_user.gas_balance,
        "pinteraction_balance": profile_user.pinteraction_balance,
        "tinteraction_balance": profile_user.tinteraction_balance,
        "mccc_balance": profile_user.mccc_balance,
        "balance": profile_user.money_balance,
    }


def _profile_stats_context(profile_user):
    """Interaction and listening stats for user.html."""
    from routes.user.listening_stats import listening_stats_for_user

    track_count = (
        Track.query.filter_by(user_id=profile_user.id)
        .filter(Track.is_deleted == False)
        .count()
    )
    listening = listening_stats_for_user(profile_user)
    return {
        "track_count": track_count,
        **listening,
        "like_count": UserLike.query.filter_by(user_id=profile_user.id).count(),
        "likening_count": (
            db.session.query(UserLike)
            .join(Track, UserLike.track_id == Track.id)
            .filter(Track.user_id == profile_user.id)
            .count()
        ),
        "boost_count": UserBoost.query.filter_by(user_id=profile_user.id).count(),
        "boosting_count": (
            db.session.query(UserBoost)
            .join(Track, UserBoost.track_id == Track.id)
            .filter(Track.user_id == profile_user.id)
            .count()
        ),
        "track_follow_count": TrackFollower.query.filter_by(follower_id=profile_user.id).count(),
        "track_following_count": (
            db.session.query(TrackFollower)
            .join(Track, TrackFollower.track_id == Track.id)
            .filter(Track.user_id == profile_user.id)
            .count()
        ),
        "download_count": Downloadings.query.filter_by(user_id=profile_user.id).count(),
        "downloading_count": (
            db.session.query(Downloadings)
            .join(Track, Downloadings.track_id == Track.id)
            .filter(Track.user_id == profile_user.id)
            .count()
        ),
        "comment_count": UserComments.query.filter_by(user_id=profile_user.id).count(),
        "commenting_count": (
            db.session.query(UserComments)
            .join(Track, UserComments.track_id == Track.id)
            .filter(Track.user_id == profile_user.id)
            .filter(UserComments.user_id != profile_user.id)
            .count()
        ),
    }


def _profile_roles_display(user) -> str:
    """Human-readable industry roles for profile templates."""
    from routes.helpers.helpers_complete import _normalize_role_meta

    meta = _normalize_role_meta(getattr(user, "role_in_music_industry", None))
    raw_roles = meta.get("roles") or []
    if isinstance(raw_roles, str):
        raw_roles = [raw_roles]

    labels: list[str] = []
    for entry in raw_roles:
        if isinstance(entry, str) and entry.strip():
            labels.append(entry.replace("_", " ").strip().title())
        elif isinstance(entry, dict):
            name = entry.get("role") or entry.get("name") or entry.get("title")
            if name:
                labels.append(str(name).replace("_", " ").strip().title())

    if not labels:
        selection = meta.get("selection")
        if selection:
            labels.append(str(selection).replace("_", " ").strip().title())

    return ", ".join(labels)


def _profile_received_pinteractions(profile_user):
    """Recent personal interactions received by the profile user."""
    query = (
        db.session.query(PInteraction)
        .filter_by(target_user_id=profile_user.id)
        .order_by(desc(PInteraction.timestamp))
        .limit(13)
        .all()
    )
    sender_ids = {int(p.user_id) for p in query if getattr(p, "user_id", None)}
    senders_by_id = (
        {int(u.id): u for u in User.query.filter(User.id.in_(sender_ids)).all()}
        if sender_ids
        else {}
    )
    received = []
    for p in query:
        uid = int(p.user_id) if getattr(p, "user_id", None) else None
        sender = senders_by_id.get(uid) if uid else None
        p.sender_user = sender
        p.sender_username = (
            getattr(sender, "username", None) or (f"user-{uid}" if uid else "Unknown")
        )
        p.sender_user_id = uid
        ts = getattr(p, "timestamp", None)
        if hasattr(ts, "strftime"):
            p.display_timestamp = ts.strftime("%Y-%m-%d")
        elif ts:
            p.display_timestamp = str(ts)[:10]
        else:
            p.display_timestamp = "—"
        received.append(p)
    return received


_PIA_FOLLOWER_SUMMARY_TYPES = (
    'favourite', 'stalk', 'hugg', 'promote', 'inspire', 'send_gift',
)


def _viewer_follows_profile(viewer_id, profile_user_id):
    """True when viewer has an active profile follow on profile_user."""
    if not viewer_id or not profile_user_id or viewer_id == profile_user_id:
        return False
    if UserFollower.query.filter_by(
        profile_follower_id=viewer_id,
        profile_followed_id=profile_user_id,
    ).first():
        return True
    return (
        db.session.query(PInteraction)
        .filter_by(
            user_id=viewer_id,
            target_user_id=profile_user_id,
            interaction_type='favourite',
        )
        .first()
        is not None
    )


def _profile_follower_ids(profile_user_id):
    """User ids that follow profile_user (UserFollower + legacy favourite PIA)."""
    follower_ids = {
        row.profile_follower_id
        for row in UserFollower.query.filter_by(profile_followed_id=profile_user_id).all()
        if row.profile_follower_id
    }
    for (uid,) in (
        db.session.query(PInteraction.user_id)
        .filter(
            PInteraction.target_user_id == profile_user_id,
            PInteraction.interaction_type == 'favourite',
            PInteraction.user_id.isnot(None),
        )
        .distinct()
        .all()
    ):
        follower_ids.add(uid)
    follower_ids.discard(profile_user_id)
    return follower_ids


def _profile_followers(profile_user, viewer):
    """Follower cards for user.html (PIA summary + follow-back state)."""
    followers = []
    for uid in _profile_follower_ids(profile_user.id):
        follower = db.session.get(User, uid)
        if not follower or follower.is_deleted:
            continue

        pia_summary = {
            itype: db.session.query(PInteraction)
            .filter_by(
                user_id=follower.id,
                target_user_id=profile_user.id,
                interaction_type=itype,
            )
            .count()
            for itype in _PIA_FOLLOWER_SUMMARY_TYPES
        }

        follower.track_count = (
            Track.query.filter_by(user_id=follower.id, is_deleted=False).count()
        )
        follower.followers_count = UserFollower.query.filter_by(
            profile_followed_id=follower.id,
        ).count()
        if not follower.followers_count:
            follower.followers_count = (
                db.session.query(func.count(func.distinct(PInteraction.user_id)))
                .filter(
                    PInteraction.target_user_id == follower.id,
                    PInteraction.interaction_type == 'favourite',
                )
                .scalar()
                or 0
            )

        follower.pia_summary = pia_summary
        follower.is_following = _viewer_follows_profile(viewer.id, follower.id)
        follower.roles_display = _profile_roles_display(follower)
        followers.append(follower)

    followers.sort(key=lambda user: (user.username or '').lower())
    return followers


def _build_profile_tracks_data(tracks, owner, action_sets=None):
    """Track dicts expected by user.html (tracks_data loop)."""
    from routes.helpers.track_enrichment import apply_track_media_urls
    from routes.user.listening_stats import track_listening_stats_map

    track_ids = [t.id for t in tracks]
    listen_stats = track_listening_stats_map(
        track_ids,
        {t.id: (t.listenings or 0) for t in tracks},
    )
    tracks_data = []
    for track in tracks:
        stats = listen_stats.get(
            track.id,
            {"total_listenings": track.listenings or 0, "unique_listeners": 0},
        )
        listenings_count = stats["total_listenings"]
        actions = []
        if action_sets:
            actions = [name for name, ids in action_sets.items() if track.id in ids]

        track_item = {
            "id": track.id,
            "title": track.title,
            "trackname": track.trackname,
            "artistname": track.artistname,
            "user_id": owner.id,
            "username": owner.username,
            "encoded_title": quote_plus(track.title or ""),
            "genre": track.genre,
            "classification": track.classification,
            "audio_filename": track.audio_filename,
            "track_image_filename": track.track_image_filename,
            "background_image_filename": track.background_image_filename,
            "video_filename": track.video_filename,
            "playback_mode": getattr(track, "playback_mode", None),
            "video_resolution": getattr(track, "video_resolution", None),
            "listenings": listenings_count,
            "unique_listeners": stats["unique_listeners"],
            "playtime": track.playtime or 0,
            "like_count": track.like_count,
            "boost_count": track.boost_count,
            "track_followers_count": track.track_followers_count,
            "downloads_count": track.downloads_count,
            "comment_count": track.comment_count,
            "description": track.description,
            "type": track.type,
            "total_mccc": getattr(track, "total_mccc", None) or getattr(track, "stored_mccc", 0) or 0,
            "user": owner,
            "available_owner_gas": owner.gas_balance,
            "actions": actions,
            "is_favourited": bool(action_sets and track.id in action_sets.get('is_favourited', set())),
        }
        apply_track_media_urls(track_item)
        tracks_data.append(track_item)
    return tracks_data


@user_bp.route('/<username>', methods=['GET', 'POST'])
@login_required
def user_profile(username):
    """Main user profile page"""
    profile_user, error_template = check_user_exists(username)
    if error_template:
        return error_template
    
    # Check if this is MusicChain User ID 3 - render special template
    if profile_user.id == 3:
        return render_musicchain_user(profile_user)

    # Personal Interaction Types
    pinteraction_types = [
        'stalk', 'hugg', 'promote', 'collab_request', 'inspire',
        'propose_trade', 'favourite', 'mentor', 'send_gift', 'remix_request',
        'mindblown', 'peek'
    ]

    # Pagination
    try:
        page = max(1, int(request.args.get('page', 1)))
    except (TypeError, ValueError):
        page = 1
    per_page = 5

    # Base track query
    query = Track.query.filter_by(user_id=profile_user.id).filter(Track.is_deleted == False)
    total_tracks = query.count()
    total_pages = ceil(total_tracks / per_page)
    all_user_tracks = query.order_by(Track.timestamp.desc()).all()

    # Interaction sets
    liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=current_user.id).all()}
    boosted_track_ids = {tid for (tid,) in db.session.query(UserBoost.track_id).filter_by(user_id=current_user.id).all()}
    followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=current_user.id).all()}
    downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=current_user.id).all()}
    commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=current_user.id).all()}
    favourited_track_ids = {tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=current_user.id).all()}
    listened_track_ids = {tid for (tid,) in db.session.query(UserListening.track_id).filter_by(user_id=current_user.id).all()}
    playtimed_track_ids = {tid for (tid,) in db.session.query(UserListening.track_id).filter_by(user_id=current_user.id).filter(UserListening.playtime > 0).all()}

    # Current user interactions
    current_user_likes = {ul.track_id: ul.like_count for ul in db.session.query(UserLike).filter_by(user_id=current_user.id).all()}
    current_user_boosts = {ur.track_id: ur.boost_count for ur in db.session.query(UserBoost).filter_by(user_id=current_user.id).all()}
    current_user_comments = {uc.track_id: uc.comment_count for uc in db.session.query(Commentings).filter_by(user_id=current_user.id).all()}
    current_user_downloads = {ud.track_id: ud.download_count for ud in db.session.query(Downloadings).filter_by(user_id=current_user.id).all()}
    current_user_track_followers = {ud.track_id: ud.count for ud in db.session.query(TrackFollower).filter_by(user_id=current_user.id).all()}
    current_user_listens = {ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=current_user.id).all()}
    current_user_playtime = {ud.track_id: (ud.playtime or 0) for ud in db.session.query(UserListening).filter_by(user_id=current_user.id).all()}

    # Count personal interactions received by this profile user
    pinteraction_count = {
        itype: db.session.query(PInteraction)
        .filter_by(target_user_id=profile_user.id, interaction_type=itype)
        .count()
        for itype in pinteraction_types
    }

    action_sets = {
        'liked': liked_track_ids,
        'boosted': boosted_track_ids,
        'followed': followed_track_ids,
        'downloaded': downloaded_track_ids,
        'commented': commented_track_ids,
        'is_favourited': favourited_track_ids,
        'listened': listened_track_ids,
        'playtimed': playtimed_track_ids,
    }

    # Get paginated tracks
    paginated_tracks = query.offset((page - 1) * per_page).limit(per_page).all()
    tracks_data = _build_profile_tracks_data(paginated_tracks, profile_user, action_sets)
    stats = _profile_stats_context(profile_user)
    user_trackblocks, per_track_totals = get_user_profile_trackblocks(profile_user.id)
    replay_soul = request.args.get("replay", "").lower() in ("1", "true", "yes")
    soul_theme = request.args.get("soul_theme", "emoji")
    field_weight = parse_field_weight(request.args.get("field_weight", 1))

    economic_fingerprint = {}
    try:
        from musicchain.core.economic_efficiency import build_user_economic_fingerprint

        economic_fingerprint = build_user_economic_fingerprint(db.session, profile_user.id)
    except Exception:
        economic_fingerprint = {}

    block_track_ids = {int(b["track_id"]) for b in user_trackblocks if b.get("track_id") is not None}
    projection_blocks = list(user_trackblocks)
    for track in paginated_tracks:
        tid = int(track.id)
        if tid not in block_track_ids:
            projection_blocks.append({"track_id": tid})

    soul_by_track = {}
    soul_present_by_track = {}
    energy_proof_by_track = {}
    if projection_blocks:
        soul_by_track, soul_present_by_track, energy_proof_by_track = (
            build_soul_projections_for_trackblocks(
                projection_blocks,
                per_track_totals,
                replay_soul=replay_soul,
                soul_theme=soul_theme,
            )
        )
    followers = _profile_followers(profile_user, current_user)
    first_track = tracks_data[0] if tracks_data else None
    profile_creator_gas = 0.0
    if first_track:
        track_user = first_track.get("user") if isinstance(first_track, dict) else getattr(first_track, "user", None)
        profile_creator_gas = float(getattr(track_user, "gas_balance", 0) or 0)
    else:
        profile_creator_gas = float(getattr(profile_user, "gas_balance", 0) or 0)

    from routes.helpers.user_badges import (
        _ROLE_BADGE_META,
        get_user_badge_and_role,
        get_user_eventchain_badges,
    )

    _badge_role_info = get_user_badge_and_role(profile_user)
    profile_triad_role = _badge_role_info[2] if _badge_role_info else "activist"
    profile_triad_role_icon, profile_triad_role_label = _ROLE_BADGE_META.get(
        profile_triad_role, ("🎧", "Activist")
    )

    return render_template(
        'user.html',
        title=f"MusicChain - {profile_user.username}",
        TIER_ICONS=TIER_ICONS,
        profile_membership_tier=normalize_tier_name(str(profile_user.badge or "").replace("-User", "")),
        profile_triad_role=profile_triad_role,
        profile_triad_role_icon=profile_triad_role_icon,
        profile_triad_role_label=profile_triad_role_label,
        eventchain_badges=get_user_eventchain_badges(profile_user, surface="musicchain"),
        user=profile_user,
        profile_user=profile_user,
        user_data=_profile_user_data(profile_user),
        tracks_data=tracks_data,
        all_user_tracks=paginated_tracks,
        page=page,
        total_pages=total_pages,
        liked_track_ids=liked_track_ids,
        boosted_track_ids=boosted_track_ids,
        followed_track_ids=followed_track_ids,
        downloaded_track_ids=downloaded_track_ids,
        commented_track_ids=commented_track_ids,
        favourited_track_ids=favourited_track_ids,
        listened_track_ids=listened_track_ids,
        playtimed_track_ids=playtimed_track_ids,
        current_user_likes=current_user_likes,
        current_user_boosts=current_user_boosts,
        current_user_comments=current_user_comments,
        current_user_downloads=current_user_downloads,
        current_user_track_followers=current_user_track_followers,
        current_user_listens=current_user_listens,
        current_user_playtime=current_user_playtime,
        pinteraction_count=pinteraction_count,
        pinteraction_types=pinteraction_types,
        received_pinteractions=_profile_received_pinteractions(profile_user),
        followers=followers,
        profile_roles_display=_profile_roles_display(profile_user),
        profile_creator_gas=profile_creator_gas,
        is_following_profile=_viewer_follows_profile(current_user.id, profile_user.id),
        user_trackblocks=user_trackblocks,
        per_track_totals=per_track_totals,
        soul_by_track=soul_by_track,
        soul_present_by_track=soul_present_by_track,
        energy_proof_by_track=energy_proof_by_track,
        field_weight=field_weight,
        block_track_ids=block_track_ids,
        economic_fingerprint=economic_fingerprint,
        **stats,
    )


@user_bp.route('/<username>/listenings', methods=['GET'])
@login_required
def user_listenings(username):
    """User track listenings page"""
    title = tia_title("track_listenings_for", username=username)

    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    tracks = db.session.query(Track).filter(Track.user_id == user.id).all()
    track_ids = [track.id for track in tracks]

    search_query = request.args.get('search_query', '').strip()
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    if not track_ids:
        return render_template(
            'listenings.html',
            title=title,
            user=user,
            listenings_tracks=[],
            rewards=zero_totals(),
            search_query=search_query,
            track=track,
            track_id=track_id,
        )

    track_stats = _track_listen_stats_by_id(tracks)

    track_playtime_subq = (
        db.session.query(
            UserListening.track_id,
            func.coalesce(func.sum(UserListening.playtime), 0).label('track_playtime_sum'),
        )
        .group_by(UserListening.track_id)
        .subquery()
    )

    listenings_data = (
        db.session.query(
            UserListening.id.label('ix_id'),
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            track_playtime_subq.c.track_playtime_sum.label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            UserListening.listenings.label('user_total_given_listenings'),
            UserListening.playtime.label('user_total_given_playtime'),
            UserListening.listened_at.label('listened_at'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(track_playtime_subq, track_playtime_subq.c.track_id == Track.id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id.in_(track_ids))
        .filter(UserListening.user_id != user.id)
        .order_by(UserListening.listened_at.desc())
        .all()
    )

    formatted_listenings_tracks = []
    reward_totals = zero_totals()

    for row in listenings_data:
        playtime = row.user_total_given_playtime
        listener = User.query.get(row.user_id)
        creator = user
        rewards = calculate_resource_gain("SEC", playtime, listener, creator)
        formatted_rewards = _listening_rewards(rewards)

        for role in roles:
            for token in tokens:
                reward_totals[role][token] += formatted_rewards[role][token]

        stats = track_stats.get(
            int(row.track_id),
            {'total_listenings': 0, 'unique_listeners': 0},
        )
        formatted_listenings_tracks.append({
            'ix_id': row.ix_id,
            'listener_username': row.listener_username,
            'track_id': row.track_id,
            'track_title': row.track_title,
            'artistname': row.artistname,
            'listened_at': row.listened_at,
            'track_total_listenings': int(stats['total_listenings']),
            'track_unique_listeners': int(stats['unique_listeners']),
            'track_total_playtime': row.track_total_playtime,
            'track_current_playtime': row.track_current_playtime,
            'user_total_given_listenings': int(row.user_total_given_listenings or 0),
            'user_total_given_playtime': row.user_total_given_playtime,
            'track_playtime': row.track_total_playtime,
            'genre': row.track_genre,
            'rewards': formatted_rewards,
        })

    return render_template(
        'listenings.html',
        title=title,
        user=user,
        listenings_tracks=formatted_listenings_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id,
        rewards=reward_totals,
    )


@user_bp.route('/<username>/listeneds', methods=['GET'])
@login_required
def user_listeneds(username):
    """User tracks they've listened to"""
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    title = tia_title("track_listened_by", username=username)

    tokens = ("mccc", "fuel", "gas")
    roles = ("listener", "creator", "musicchain")

    def zero_totals():
        return {role: {token: 0.0 for token in tokens} for role in roles}

    track_ids = (
        db.session.query(UserListening.track_id)
        .filter(UserListening.user_id == user.id)
        .distinct()
        .all()
    )
    track_ids = [t[0] for t in track_ids]

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    if not track_ids:
        return render_template(
            'listeneds.html',
            title=title,
            user=user,
            listened_tracks=[],
            rewards=zero_totals(),
            search_query=search_query,
            track=track,
            track_id=track_id,
        )

    listened_tracks = Track.query.filter(Track.id.in_(track_ids)).all()
    track_stats = _track_listen_stats_by_id(listened_tracks)

    track_playtime_subq = (
        db.session.query(
            UserListening.track_id,
            func.coalesce(func.sum(UserListening.playtime), 0).label('track_playtime_sum'),
        )
        .group_by(UserListening.track_id)
        .subquery()
    )

    listeneds_data_query = (
        db.session.query(
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            track_playtime_subq.c.track_playtime_sum.label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            func.coalesce(func.sum(UserListening.listenings), 0).label('user_total_given_listenings'),
            func.coalesce(func.sum(UserListening.playtime), 0).label('user_total_given_playtime'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(track_playtime_subq, track_playtime_subq.c.track_id == Track.id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id.in_(track_ids))
        .filter(UserListening.user_id == user.id)
        .group_by(
            UserListening.user_id,
            User.username,
            Track.id,
            Track.title,
            Track.genre,
            Track.artistname,
            track_playtime_subq.c.track_playtime_sum,
            Track.current_playtime,
        )
    )

    if search_query:
        try:
            if filter_by == 'username':
                listeneds_data_query = listeneds_data_query.filter(
                    User.username.ilike(f"%{search_query}%")
                )
            elif filter_by == 'genre':
                listeneds_data_query = listeneds_data_query.filter(
                    Track.genre.ilike(f"%{search_query}%")
                )
            elif filter_by == 'trackname':
                listeneds_data_query = listeneds_data_query.filter(
                    Track.title.ilike(f"%{search_query}%")
                )
            elif filter_by == 'user_id' and search_query.isdigit():
                listeneds_data_query = listeneds_data_query.filter(
                    Track.user_id == int(search_query)
                )
        except ValueError:
            pass

    results = listeneds_data_query.all()

    if not results:
        return render_template(
            'listeneds.html',
            title=title,
            user=user,
            listened_tracks=[],
            search_query=search_query,
            track=track,
            track_id=track_id,
            rewards=zero_totals(),
        )

    formatted_listened_tracks = []
    reward_totals = zero_totals()

    from routes.user.listening_stats import effective_listening_playtime, is_own_track_play

    for row in results:
        playtime = row.user_total_given_playtime or 0.0
        listener = User.query.get(row.user_id)
        track_row = Track.query.get(row.track_id) if row.track_id else None
        creator = User.query.get(track_row.user_id) if track_row and track_row.user_id else None
        is_own_play = is_own_track_play(listener or user, track_row, track_owner=creator)
        effective_playtime = effective_listening_playtime(playtime, own_track=is_own_play)
        rewards = calculate_resource_gain("SEC", effective_playtime, listener, creator)
        formatted_rewards = _listening_rewards(rewards)
        if is_own_play:
            formatted_rewards['creator'] = {token: 0.0 for token in tokens}

        for role in roles:
            for token in tokens:
                reward_totals[role][token] += formatted_rewards[role][token]

        stats = track_stats.get(
            int(row.track_id),
            {'total_listenings': 0, 'unique_listeners': 0},
        )
        formatted_listened_tracks.append({
            'listener_username': row.listener_username,
            'track_id': row.track_id,
            'track_title': row.track_title,
            'artistname': row.artistname,
            'track_total_listenings': int(stats['total_listenings']),
            'track_unique_listeners': int(stats['unique_listeners']),
            'track_total_playtime': row.track_total_playtime,
            'track_current_playtime': row.track_current_playtime,
            'user_total_given_listenings': int(row.user_total_given_listenings or 0),
            'user_total_given_playtime': playtime,
            'track_playtime': row.track_total_playtime,
            'genre': row.track_genre,
            'rewards': formatted_rewards,
        })

    return render_template(
        'listeneds.html',
        title=title,
        user=user,
        listened_tracks=formatted_listened_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id,
        rewards=reward_totals,
    )


@user_bp.route('/<username>/user_track_listenings/<int:track_id>', methods=['GET'])
@login_required
def user_track_listenings(username, track_id):
    """Detailed view of track listenings for a specific track"""
    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")

    track = (
        Track.query.filter_by(id=track_id, user_id=user.id)
        .filter(Track.is_deleted == False)
        .first()
        if track_id and track_id > 0
        else None
    )
    if not track:
        track = (
            Track.query.filter_by(user_id=user.id)
            .filter(Track.is_deleted == False)
            .first()
        )
        if not track:
            flash("No tracks found for this user.", "warning")
            return redirect(url_for('start', username=user.username))

    title = tia_title("track_listenings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    active_track_id = track.id

    listen_stats = _track_listen_stats_by_id([track]).get(
        active_track_id,
        {"total_listenings": track.listenings or 0, "unique_listeners": 0},
    )
    track_listenings_count = listen_stats["total_listenings"]
    track_unique_listeners = listen_stats["unique_listeners"]
    track_playtime_sum = (
        db.session.query(func.coalesce(func.sum(UserListening.playtime), 0.0))
        .filter(UserListening.track_id == active_track_id)
        .scalar()
        or 0.0
    )

    listenings_data = (
        db.session.query(
            UserListening.id.label('ix_id'),
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            db.literal(track_listenings_count).label('track_total_listenings'),
            db.literal(track_unique_listeners).label('track_unique_listeners'),
            db.literal(track_playtime_sum).label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            UserListening.listenings.label('user_total_given_listenings'),
            UserListening.playtime.label('user_total_given_playtime'),
            UserListening.listened_at.label('listened_at'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id == active_track_id)
        .filter(UserListening.user_id != user.id)
        .order_by(UserListening.listened_at.desc())
        .all()
    )

    if not listenings_data:
        return render_template(
            'user_track_listenings.html',
            title=title,
            user=user,
            track=track,
            listenings_tracks=[],
            search_query=search_query,
            rewards={
                'listener': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0},
                'creator': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0},
                'musicchain': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0},
            },
        )

    formatted_listenings_tracks = []
    total_listener_mccc = 0.0
    total_listener_fuel = 0.0
    total_listener_gas = 0.0
    total_creator_mccc = 0.0
    total_creator_fuel = 0.0
    total_creator_gas = 0.0
    total_musicchain_mccc = 0.0
    total_musicchain_fuel = 0.0
    total_musicchain_gas = 0.0

    for data in listenings_data:
        playtime = data.user_total_given_playtime or 0
        listener = User.query.get(data.user_id)
        creator = User.query.get(track.user_id)
        rewards = calculate_resource_gain("SEC", playtime, listener, creator)
        formatted_rewards = _listening_rewards(rewards)

        total_listener_mccc += formatted_rewards['listener']['mccc']
        total_listener_fuel += formatted_rewards['listener']['fuel']
        total_listener_gas += formatted_rewards['listener']['gas']
        total_creator_mccc += formatted_rewards['creator']['mccc']
        total_creator_fuel += formatted_rewards['creator']['fuel']
        total_creator_gas += formatted_rewards['creator']['gas']
        total_musicchain_mccc += formatted_rewards['musicchain']['mccc']
        total_musicchain_fuel += formatted_rewards['musicchain']['fuel']
        total_musicchain_gas += formatted_rewards['musicchain']['gas']

        formatted_listenings_tracks.append({
            'ix_id': data.ix_id,
            'listener_username': data.listener_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'track_genre': data.track_genre,
            'artistname': data.artistname,
            'listened_at': data.listened_at,
            'track_total_listenings': int(data.track_total_listenings or 0),
            'track_unique_listeners': int(data.track_unique_listeners or 0),
            'track_total_playtime': data.track_total_playtime,
            'track_current_playtime': data.track_current_playtime,
            'user_total_given_listenings': data.user_total_given_listenings,
            'user_total_given_playtime': playtime,
            'rewards': formatted_rewards,
            'user_mccc_balance': formatted_rewards['listener']['mccc'],
            'user_fuel_balance': formatted_rewards['listener']['fuel'],
            'user_gas_balance': formatted_rewards['listener']['gas'],
            'artist_mccc_balance': formatted_rewards['creator']['mccc'],
            'artist_fuel_balance': formatted_rewards['creator']['fuel'],
            'artist_gas_balance': formatted_rewards['creator']['gas'],
            'musicchain_mccc_balance': formatted_rewards['musicchain']['mccc'],
            'musicchain_fuel_balance': formatted_rewards['musicchain']['fuel'],
            'musicchain_gas_balance': formatted_rewards['musicchain']['gas'],
        })

    rewards = {
        'listener': {
            'mccc': total_listener_mccc,
            'fuel': total_listener_fuel,
            'gas': total_listener_gas,
        },
        'creator': {
            'mccc': total_creator_mccc,
            'fuel': total_creator_fuel,
            'gas': total_creator_gas,
        },
        'musicchain': {
            'mccc': total_musicchain_mccc,
            'fuel': total_musicchain_fuel,
            'gas': total_musicchain_gas,
        },
    }

    return render_template(
        'user_track_listenings.html',
        title=title,
        user=user,
        track=track,
        listenings_tracks=formatted_listenings_tracks,
        rewards=rewards,
        search_query=search_query,
    )


@user_bp.route('/<username>/track/user_track_followings/<int:track_id>', methods=['GET'])
@login_required
def user_track_followings(username, track_id):
    """User track followers page."""
    user, track = _resolve_user_track(username, track_id)
    if not track:
        return redirect(url_for('start', username=user.username))

    title = tia_title("track_followings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    rewards = _breakdown_rewards(compute_track_reward_totals(track), 'follows')

    followings_data = (
        db.session.query(TrackFollower, User, Track)
        .join(User, TrackFollower.follower_id == User.id)
        .join(Track, Track.id == TrackFollower.track_id)
        .filter(TrackFollower.track_id == track.id)
        .order_by(TrackFollower.timestamp.desc())
        .all()
    )

    if not followings_data:
        return render_template(
            'user_track_followings.html',
            title=title,
            user=user,
            track=track,
            followings=[],
            follow_count=0,
            rewards=rewards,
            search_query=search_query,
        )

    formatted_followings = []
    for follower_record, follower_user, follower_track in followings_data:
        listener = follower_user
        creator = User.query.get(track.user_id)
        follow_multiplier = follower_record.count or 1
        reward = _interaction_rewards("TrackFollow", follow_multiplier, listener, creator)
        formatted_followings.append({
            'ix_id': follower_record.id,
            'follower_username': follower_user.username,
            'track_id': follower_track.id,
            'track_title': follower_track.trackname or follower_track.title,
            'track_genre': follower_track.genre,
            'artistname': follower_track.artistname,
            'follow_time': (
                follower_record.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                if follower_record.timestamp else 'N/A'
            ),
            'follow_count': follower_record.track_follower_count or track.track_followers_count or 0,
            'follow_multiplier': follow_multiplier,
            'rewards': reward,
            'user_mccc_balance': reward['listener']['mccc'],
            'user_fuel_balance': reward['listener']['fuel'],
            'user_gas_balance': reward['listener']['gas'],
            'artist_mccc_balance': reward['creator']['mccc'],
            'artist_fuel_balance': reward['creator']['fuel'],
            'artist_gas_balance': reward['creator']['gas'],
            'musicchain_mccc_balance': reward['musicchain']['mccc'],
            'musicchain_fuel_balance': reward['musicchain']['fuel'],
            'musicchain_gas_balance': reward['musicchain']['gas'],
        })

    return render_template(
        'user_track_followings.html',
        title=title,
        user=user,
        track=track,
        followings=formatted_followings,
        follow_count=track.track_followers_count or len(formatted_followings),
        rewards=rewards,
        search_query=search_query,
    )


@user_bp.route('/<username>/track/user_track_likenings/<int:track_id>', methods=['GET'])
@login_required
def user_track_likenings(username, track_id):
    """User track likes page."""
    user, track = _resolve_user_track(username, track_id)
    if not track:
        return redirect(url_for('start', username=user.username))

    title = tia_title("track_likenings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    rewards = _breakdown_rewards(compute_track_reward_totals(track), 'likes')

    likenings_rows = (
        UserLike.query
        .filter(UserLike.track_id == track.id)
        .filter(UserLike.user_id != user.id)
        .order_by(UserLike.timestamp.desc())
        .all()
    )

    if not likenings_rows:
        return render_template(
            'user_track_likenings.html',
            title=title,
            user=user,
            track=track,
            likenings_tracks=[],
            rewards=rewards,
            search_query=search_query,
        )

    formatted_likenings_tracks = []
    track_owner = User.query.get(track.user_id) if track.user_id else None
    artist_username = (
        track_owner.username if track_owner and not track_owner.is_deleted else "Deleted User"
    )

    for row in likenings_rows:
        like_count = row.like_count or 1
        listener = User.query.get(row.user_id)
        creator = User.query.get(track.user_id)
        formatted_rewards = _interaction_rewards("Like", like_count, listener, creator)
        formatted_likenings_tracks.append({
            'ix_id': row.id,
            'liker_username': listener.username if listener and not listener.is_deleted else "Deleted User",
            'track_id': track.id,
            'track_title': track.title,
            'artistname': artist_username,
            'track_total_likes': track.like_count or 0,
            'like_time': row.timestamp,
            'track_genre': track.genre,
            'like_count': like_count,
            'rewards': formatted_rewards,
            'liker_deleted': not listener or listener.is_deleted,
            'artist_deleted': not track_owner or track_owner.is_deleted,
        })

    return render_template(
        'user_track_likenings.html',
        title=title,
        user=user,
        search_query=search_query,
        track=track,
        likenings_tracks=formatted_likenings_tracks,
        rewards=rewards,
    )


@user_bp.route('/<username>/track/user_track_boostings/<int:track_id>', methods=['GET'])
@login_required
def user_track_boostings(username, track_id):
    """User track boosts page."""
    user, track = _resolve_user_track(username, track_id)
    if not track:
        return redirect(url_for('start', username=user.username))

    title = tia_title("track_boostings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    rewards = _breakdown_rewards(compute_track_reward_totals(track), 'boosts')

    boost_rows = (
        UserBoost.query
        .filter(UserBoost.track_id == track.id)
        .filter(UserBoost.user_id != user.id)
        .order_by(UserBoost.timestamp.desc())
        .all()
    )

    if not boost_rows:
        return render_template(
            'user_track_boostings.html',
            title=title,
            user=user,
            track=track,
            boostings_tracks=[],
            rewards=rewards,
            search_query=search_query,
        )

    formatted_boostings_tracks = []
    track_owner = User.query.get(track.user_id) if track.user_id else None
    artist_username = (
        track_owner.username if track_owner and not track_owner.is_deleted else "Deleted User"
    )

    for row in boost_rows:
        boost_count = row.boost_count or 1
        listener = User.query.get(row.user_id)
        creator = User.query.get(track.user_id)
        formatted_rewards = _interaction_rewards("Boost", boost_count, listener, creator)
        formatted_boostings_tracks.append({
            'ix_id': row.id,
            'booster_username': listener.username if listener and not listener.is_deleted else "Deleted User",
            'track_id': track.id,
            'track_title': track.title,
            'artistname': artist_username,
            'track_genre': track.genre,
            'boost_count': boost_count,
            'track_boost_total': track.boost_count or 0,
            'boost_time': row.timestamp,
            'rewards': formatted_rewards,
            'booster_deleted': not listener or listener.is_deleted,
            'artist_deleted': not track_owner or track_owner.is_deleted,
        })

    return render_template(
        'user_track_boostings.html',
        title=title,
        user=user,
        search_query=search_query,
        track=track,
        boostings_tracks=formatted_boostings_tracks,
        rewards=rewards,
    )


@user_bp.route('/<username>/track/user_track_downloadings/<int:track_id>', methods=['GET'])
@login_required
def user_track_downloadings(username, track_id):
    """User track downloads page."""
    user, track = _resolve_user_track(username, track_id)
    if not track:
        return redirect(url_for('start', username=user.username))

    title = tia_title("track_downloadings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    rewards = _breakdown_rewards(compute_track_reward_totals(track), 'downloads')

    download_rows = (
        db.session.query(Downloadings, User)
        .join(User, User.id == Downloadings.user_id)
        .filter(Downloadings.track_id == track.id)
        .filter(Downloadings.user_id != user.id)
        .order_by(Downloadings.timestamp.desc())
        .all()
    )

    if not download_rows:
        return render_template(
            'user_track_downloadings.html',
            title=title,
            user=user,
            track=track,
            downloadings_tracks=[],
            rewards=rewards,
            search_query=search_query,
        )

    track_owner = User.query.get(track.user_id) if track.user_id else None
    formatted_downloadings_tracks = []
    for downloading_record, downloader in download_rows:
        download_count = downloading_record.download_count or 1
        reward = _interaction_rewards("Download", download_count, downloader, track_owner)
        formatted_downloadings_tracks.append({
            'ix_id': downloading_record.id,
            'downloader_username': downloader.username,
            'track_id': track.id,
            'track_title': track.title,
            'track_genre': track.genre,
            'artistname': track.artistname,
            'track_total_downloads': track.downloads_count or 0,
            'download_time': (
                downloading_record.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                if downloading_record.timestamp else 'N/A'
            ),
            'download_count': download_count,
            'rewards': reward,
        })

    return render_template(
        'user_track_downloadings.html',
        title=title,
        user=user,
        track=track,
        downloadings_tracks=formatted_downloadings_tracks,
        rewards=rewards,
        search_query=search_query,
    )


@user_bp.route('/<username>/track/user_track_commentings/<int:track_id>', methods=['GET'])
@login_required
def user_track_commentings(username, track_id):
    """User track comments page."""
    user, track = _resolve_user_track(username, track_id)
    if not track:
        return redirect(url_for('start', username=user.username))

    title = tia_title("track_commentings_for_track", username=username, trackname=track.trackname)
    search_query = request.args.get('search_query', '').strip()
    rewards = _breakdown_rewards(compute_track_reward_totals(track), 'comments')

    comment_rows = (
        db.session.query(UserComments, User)
        .join(User, User.id == UserComments.user_id)
        .filter(UserComments.track_id == track.id)
        .filter(UserComments.user_id != user.id)
        .order_by(UserComments.timestamp.desc())
        .all()
    )

    if not comment_rows:
        return render_template(
            'user_track_commentings.html',
            title=title,
            user=user,
            track=track,
            commentings_tracks=[],
            rewards=rewards,
            search_query=search_query,
        )

    total_comments = len(comment_rows)
    track_owner = User.query.get(track.user_id) if track.user_id else None
    formatted_commentings_tracks = []
    for comment_record, commenter in comment_rows:
        reward = _interaction_rewards("Comment", 1, commenter, track_owner)
        formatted_commentings_tracks.append({
            'ix_id': comment_record.id,
            'commenter_id': commenter.id,
            'commenter_username': commenter.username,
            'track_id': track.id,
            'track_title': track.trackname or track.title,
            'track_genre': track.genre,
            'artistname': track.artistname,
            'comment_text': comment_record.text,
            'comment_time': (
                comment_record.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                if comment_record.timestamp else 'N/A'
            ),
            'comments_count': total_comments,
            'rewards': reward,
        })

    return render_template(
        'user_track_commentings.html',
        title=title,
        user=user,
        track=track,
        commentings_tracks=formatted_commentings_tracks,
        rewards=rewards,
        search_query=search_query,
    )


@user_bp.route('/<username>/track/track_resources_breakdown/<int:track_id>', methods=['GET'])
@login_required
def track_resources_breakdown(username, track_id):
    """Track resources breakdown page"""
    title = f"📊 Resources Breakdown For {username} - Track {track_id} 📊"

    profile_user = User.query.filter_by(username=username).first()
    if not profile_user or profile_user.is_deleted:
        abort(404, description="User not found or has been deleted")

    track = Track.query.get_or_404(track_id)
    if track.user_id != profile_user.id:
        abort(404, description="Track does not belong to this user")

    reward_summary = compute_track_reward_totals(track)

    return render_template(
        'track_resources_breakdown.html',
        title=title,
        user=profile_user,
        track=track,
        reward_summary=reward_summary,
    )


# Helper functions
def check_user_exists(username):
    """Check if user exists and return appropriate response."""
    user = User.query.filter_by(username=username).first()
    if user and not user.is_deleted:
        return user, None
    if user and user.is_deleted:
        return None, render_template('user_deleted.html', username=username)

    from routes.user.account_deletion_service import find_deleted_user_by_username

    if find_deleted_user_by_username(username):
        return None, render_template('user_deleted.html', username=username)

    return None, render_template('user_deleted.html', username=username)


def render_musicchain_user(profile_user):
    """Render special template for MusicChain User ID 3"""
    stats = _profile_stats_context(profile_user)
    return render_template(
        'MusicChain_user.html',
        profile_user=profile_user,
        user=profile_user,
        title=f"MusicChain - {profile_user.username}",
        user_data=_profile_user_data(profile_user),
        **stats,
    )

@user_bp.route('/upload-profile-picture-page')
@login_required
def upload_profile_picture_page():
    return render_template(
        'upload_profile_picture.html',
        title="Upload Profile Picture",
        user=current_user,
    )

@user_bp.route('/upload-background-picture-page')
@login_required
def upload_background_picture_page():
    return render_template(
        'upload_background_picture.html',
        title="Upload Background Picture",
        user=current_user,
    )
