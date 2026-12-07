"""User-facing analytics sub-pages (PIA/TIA/SIA + advertising analytics)."""

from math import ceil
from urllib.parse import quote_plus
from datetime import datetime, timedelta

from flask import Blueprint, render_template, request, jsonify, abort
from flask_login import login_required, current_user
from sqlalchemy import func, or_
from sqlalchemy.orm import aliased

from extensions import db
from blockchain_models import (
    User,
    Track,
    PInteraction,
    StreamInteraction,
    LiveSession,
    UserListening,
    UserLike,
    UserBoost,
    Downloadings,
    TrackFollower,
    UserComments,
    Advertiser,
    AdvertisingCampaign,
    AdvertisingView,
    AIAExchange,
)

analytics_user_bp = Blueprint('analytics_user', __name__)

try:
    from routes.helpers.helpers import utc_now_naive
except ImportError:
    def utc_now_naive():
        return datetime.utcnow()

try:
    from routes.tier.tier_functions import calculate_resource_gain
except ImportError:
    from musicchain.adapters.tia_rewards import calculate_resource_gain

@analytics_user_bp.route('/user/<int:user_id>/pinteractions')
@login_required
def PInteractions(user_id):


    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    per_page = 31
    page = request.args.get('page', 1, type=int)

    # Fetch PInteractions where this user is either sender or receiver
    pias = (
        db.session.query(PInteraction)
        .filter(
            (PInteraction.user_id == user.id) |
            (PInteraction.target_user_id == user.id)
        )
        .order_by(PInteraction.timestamp.desc())
        .all()
    )

    from routes.interactions.pia_economics import get_pia_role_resources

    history_data = []
    for pia in pias:
        role = 'sender' if pia.user_id == user.id else 'receiver'
        resources = get_pia_role_resources(
            pia.interaction_type,
            role,
            from_user_id=pia.user_id,
            to_user_id=pia.target_user_id,
        )
        sender = db.session.get(User, pia.user_id)
        receiver = db.session.get(User, pia.target_user_id)
        history_data.append({
            'id': pia.id,
            'interaction_type': pia.interaction_type,
            'timestamp': pia.timestamp,
            'mccc': resources['mccc'],
            'fuel': resources['fuel'],
            'gas': resources['gas'],
            'direction': 'sent' if pia.user_id == user.id else 'received',
            'sender': sender.username if sender else 'Unknown',
            'receiver': receiver.username if receiver else 'Unknown',
        })

    total_pages = ceil(len(history_data) / per_page)
    paginated_data = history_data[(page - 1) * per_page: page * per_page]

    return render_template(
        'PInteractions.html',
        user=user,
        interactions_data=paginated_data,
        page=page,
        total_pages=total_pages,
        title="📊 PInteractions 📊"
    )


@analytics_user_bp.route('/user/<int:user_id>/sinteractions')
@login_required
def SInteractions(user_id):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)

    per_page = 31
    page = request.args.get('page', 1, type=int)

    Viewer = aliased(User)
    Host = aliased(User)

    query = (
        db.session.query(
            StreamInteraction,
            Viewer.username.label("viewer_username"),
            Viewer.id.label("viewer_id"),
            Host.username.label("host_username"),
            Host.id.label("host_id"),
            LiveSession.title.label("session_title")
        )
        .join(Viewer, Viewer.id == StreamInteraction.user_id)
        .join(LiveSession, LiveSession.id == StreamInteraction.session_id)
        .join(Host, Host.id == LiveSession.host_id)
        .filter(
            or_(
                StreamInteraction.user_id == user.id,
                LiveSession.host_id == user.id
            )
        )
        .order_by(StreamInteraction.timestamp.desc())
    )

    rows = query.all()

    def _safe_float(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    interactions = []
    summary = {}

    def _accumulate(action, mccc, fuel, gas):
        bucket = summary.setdefault(action, {"count": 0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0})
        bucket["count"] += 1
        bucket["mccc"] += mccc
        bucket["fuel"] += fuel
        bucket["gas"] += gas

    for row in rows:
        interaction = row.StreamInteraction
        meta = interaction.metadata_json or {}
        from routes.constants.constants import STREAM_INTERACTION_TOKENS
        viewer_map = meta.get("viewer", {}) or {}
        host_map = meta.get("host", {}) or {
            token: getattr(interaction, f"{token}_delta", 0.0)
            for token in STREAM_INTERACTION_TOKENS
        }

        if interaction.user_id == user.id:
            viewer_mccc = round(_safe_float(viewer_map.get("mccc")), 10)
            viewer_fuel = round(_safe_float(viewer_map.get("fuel")), 10)
            viewer_gas = round(_safe_float(viewer_map.get("gas")), 10)

            interactions.append({
                "id": interaction.id,
                "action": interaction.action,
                "timestamp": interaction.timestamp,
                "session_title": row.session_title,
                "role": "viewer",
                "counterparty": row.host_username,
                "mccc": viewer_mccc,
                "fuel": viewer_fuel,
                "gas": viewer_gas,
                "points": float(interaction.points or 0.0),
            })
            _accumulate(interaction.action, viewer_mccc, viewer_fuel, viewer_gas)

        if row.host_id == user.id:
            host_mccc = round(_safe_float(host_map.get("mccc")), 10)
            host_fuel = round(_safe_float(host_map.get("fuel")), 10)
            host_gas = round(_safe_float(host_map.get("gas")), 10)

            interactions.append({
                "id": interaction.id,
                "action": interaction.action,
                "timestamp": interaction.timestamp,
                "session_title": row.session_title,
                "role": "host",
                "counterparty": row.viewer_username,
                "mccc": host_mccc,
                "fuel": host_fuel,
                "gas": host_gas,
                "points": float(interaction.points or 0.0),
            })
            _accumulate(interaction.action, host_mccc, host_fuel, host_gas)

    total_pages = ceil(len(interactions) / per_page) if interactions else 1
    start = (page - 1) * per_page
    end = start + per_page
    paginated_data = interactions[start:end]

    for aggregates in summary.values():
        aggregates["mccc"] = round(aggregates["mccc"], 10)
        aggregates["fuel"] = round(aggregates["fuel"], 10)
        aggregates["gas"] = round(aggregates["gas"], 10)

    return render_template(
        'SInteractions.html',
        user=user,
        interactions_data=paginated_data,
        page=page,
        total_pages=total_pages,
        title="📊 SInteractions 📊",
        summary_data=summary
    )

TINTERACTION_TOKENS = ("mccc", "fuel", "gas")


def _round_token_map(data):
    return {token: round(float(data.get(token, 0.0)), 10) for token in TINTERACTION_TOKENS}


def _check_week_cooldown(last_timestamp):
    """Check if a week has passed since the last interaction timestamp."""
    if not last_timestamp:
        return True  # No previous interaction, can perform action
    now = utc_now_naive()
    week_ago = now - timedelta(days=7)
    return last_timestamp < week_ago


def _init_tinteraction_summary(quantity_label):
    return {
        "entries": 0,
        "quantity": 0.0,
        "quantity_label": quantity_label,
        "listener": {token: 0.0 for token in TINTERACTION_TOKENS},
        "creator": {token: 0.0 for token in TINTERACTION_TOKENS},
        "chain": {token: 0.0 for token in TINTERACTION_TOKENS},
    }


def _accumulate_tinteraction_summary(summary, quantity, rewards):
    summary["entries"] += 1
    summary["quantity"] += float(quantity or 0.0)
    for role in ("listener", "creator", "chain"):
        for token in TINTERACTION_TOKENS:
            summary[role][token] += float(rewards[role].get(token, 0.0))


def _finalize_tinteraction_summary(summary):
    summary["quantity"] = round(summary["quantity"], 10)
    for role in ("listener", "creator", "chain"):
        summary[role] = _round_token_map(summary[role])
    return summary


def _format_timestamp(dt):
    if not dt:
        return "N/A"
    if isinstance(dt, str):
        return dt
    try:
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(dt)


def _get_track_creator(track):
    creator = getattr(track, "user", None)
    if creator:
        return creator
    if getattr(track, "user_id", None):
        return db.session.get(User, track.user_id)
    return None


def _fetch_listened_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Play Seconds"))

    rows = (
        UserListening.query
        .filter_by(user_id=user.id, track_id=track.id)
        .order_by(UserListening.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Play Seconds")
    entries = []

    for row in rows:
        seconds = (
            row.user_given_playtime_specific_track or
            row.playtime or
            row.committed_playtime or
            row.time_difference or
            0.0
        )
        seconds = float(seconds or 0.0)
        if seconds <= 0.0:
            continue

        listen_count = row.user_given_listening_specific_track or row.listenings or 1
        
        # Calculate rewards for a single listen (splitting seconds evenly)
        single_seconds = seconds / listen_count
        single_rewards = calculate_resource_gain("SEC", single_seconds, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.listened_at)

        # Create individual entries for each listen
        for i in range(listen_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.listened_at),
                "quantity": round(single_seconds, 4),
                "quantity_label": "Play Seconds",
                "count": 1,
                "count_label": "Listens",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": None,
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total seconds
        total_rewards = calculate_resource_gain("SEC", seconds, user, creator)
        _accumulate_tinteraction_summary(summary, seconds, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


def _fetch_liked_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Likes"))

    rows = (
        UserLike.query
        .filter_by(user_id=user.id, track_id=track.id)
        .order_by(UserLike.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Likes")
    entries = []

    for row in rows:
        like_count = row.like_count or 1
        
        # Calculate rewards for a single like
        single_rewards = calculate_resource_gain("Like", 1, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.last_liked)

        # Create individual entries for each like
        for i in range(like_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.last_liked),
                "quantity": 1,
                "quantity_label": "Likes",
                "count": 1,
                "count_label": "Likes",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": None,
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total count
        total_rewards = calculate_resource_gain("Like", like_count, user, creator)
        _accumulate_tinteraction_summary(summary, like_count, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


def _fetch_boosted_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Boosts"))

    rows = (
        UserBoost.query
        .filter_by(user_id=user.id, track_id=track.id)
        .order_by(UserBoost.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Boosts")
    entries = []

    for row in rows:
        boost_count = row.boost_count or 1
        
        # Calculate rewards for a single boost
        single_rewards = calculate_resource_gain("Boost", 1, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.last_boost)

        # Create individual entries for each boost
        for i in range(boost_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.last_boost),
                "quantity": 1,
                "quantity_label": "Boosts",
                "count": 1,
                "count_label": "Boosts",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": None,
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total count
        total_rewards = calculate_resource_gain("Boost", boost_count, user, creator)
        _accumulate_tinteraction_summary(summary, boost_count, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


def _fetch_track_followed_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Follows"))

    rows = (
        TrackFollower.query
        .filter_by(track_id=track.id, follower_id=user.id)
        .order_by(TrackFollower.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Track Follows")
    entries = []

    for row in rows:
        follow_count = (
            (getattr(row, "track_follower_count", None) or 0)
            or (getattr(row, "count", None) or 0)
            or 1
        )
        
        # Calculate rewards for a single follow
        single_rewards = calculate_resource_gain("TrackFollow", 1, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.last_track_follower)

        # Create individual entries for each follow
        for i in range(follow_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.last_track_follower),
                "quantity": 1,
                "quantity_label": "Track Follows",
                "count": 1,
                "count_label": "Track Follows",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": None,
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total count
        total_rewards = calculate_resource_gain("TrackFollow", follow_count, user, creator)
        _accumulate_tinteraction_summary(summary, follow_count, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


def _fetch_downloaded_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Downloads"))

    rows = (
        Downloadings.query
        .filter_by(user_id=user.id, track_id=track.id)
        .order_by(Downloadings.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Downloads")
    entries = []

    for row in rows:
        download_count = row.download_count or 1
        
        # Calculate rewards for a single download
        single_rewards = calculate_resource_gain("Download", 1, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.last_downloaded)

        # Create individual entries for each download
        for i in range(download_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.last_downloaded),
                "quantity": 1,
                "quantity_label": "Downloads",
                "count": 1,
                "count_label": "Downloads",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": None,
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total count
        total_rewards = calculate_resource_gain("Download", download_count, user, creator)
        _accumulate_tinteraction_summary(summary, download_count, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


def _fetch_commented_entries(user, track):
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Comments"))

    rows = (
        UserComments.query
        .filter_by(user_id=user.id, track_id=track.id)
        .order_by(UserComments.timestamp.desc())
        .all()
    )

    summary = _init_tinteraction_summary("Comments")
    entries = []

    for row in rows:
        comment_count = row.comment_count or 1
        
        # Calculate rewards for a single comment
        single_rewards = calculate_resource_gain("Comment", 1, user, creator)
        single_listener_rewards = _round_token_map(single_rewards["listener"])
        single_creator_rewards = _round_token_map(single_rewards["creator"])
        single_chain_rewards = _round_token_map(single_rewards["chain"])
        
        can_perform_again = _check_week_cooldown(row.timestamp or row.last_commented)

        # Create individual entries for each comment
        for i in range(comment_count):
            entries.append({
                "ix_id": row.id,
                "timestamp": _format_timestamp(row.timestamp or row.last_commented),
                "quantity": 1,
                "quantity_label": "Comments",
                "count": 1,
                "count_label": "Comments",
                "listener": single_listener_rewards,
                "creator": single_creator_rewards,
                "chain": single_chain_rewards,
                "note": getattr(row, "text", None),
                "can_perform_again": can_perform_again,
            })

        # Accumulate summary with total count
        total_rewards = calculate_resource_gain("Comment", comment_count, user, creator)
        _accumulate_tinteraction_summary(summary, comment_count, total_rewards)

    return entries, _finalize_tinteraction_summary(summary)


TINTERACTION_DETAIL_CONFIG = {
    "listened": {
        "template": "user_tinteraction_listened.html",
        "label": "Listened",
        "title": "🎧 Your Listened Interactions on {creator}'s \"{track}\"",
        "fetcher": _fetch_listened_entries,
    },
    "liked": {
        "template": "user_tinteraction_liked.html",
        "label": "Liked",
        "title": "💖 Your Likes on {creator}'s \"{track}\"",
        "fetcher": _fetch_liked_entries,
    },
    "boosted": {
        "template": "user_tinteraction_boosted.html",
        "label": "Boosted",
        "title": "🔋 Your Boosts on {creator}'s \"{track}\"",
        "fetcher": _fetch_boosted_entries,
    },
    "track-followed": {
        "template": "user_tinteraction_track_followed.html",
        "label": "Track-Followed",
        "title": "👣 Your Track-Followed Interactions on {creator}'s \"{track}\"",
        "fetcher": _fetch_track_followed_entries,
    },
    "downloaded": {
        "template": "user_tinteraction_downloaded.html",
        "label": "Downloaded",
        "title": "📥 Your Downloads of {creator}'s \"{track}\"",
        "fetcher": _fetch_downloaded_entries,
    },
    "commented": {
        "template": "user_tinteraction_commented.html",
        "label": "Commented",
        "title": "💬 Your Comments on {creator}'s \"{track}\"",
        "fetcher": _fetch_commented_entries,
    },
}

TINTERACTION_DETAIL_CONFIG["track_followed"] = TINTERACTION_DETAIL_CONFIG["track-followed"]
TINTERACTION_DETAIL_CONFIG["track-follow"] = TINTERACTION_DETAIL_CONFIG["track-followed"]


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/<string:action>')
@login_required
def user_tinteraction_detail(username, track_id, action):
    config = TINTERACTION_DETAIL_CONFIG.get(action.lower())
    if not config:
        abort(404)

    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    if current_user.id != user.id:
        abort(403)

    track = (
        Track.query
        .filter_by(id=track_id)
        .first()
    )
    if not track or track.is_deleted:
        abort(404, description="Track not found or has been deleted")

    creator = _get_track_creator(track)
    creator_username = creator.username if creator else "Unknown"
    entries, summary = config["fetcher"](user, track)
    track_name = track.trackname or getattr(track, "title", None) or getattr(track, "name", None) or f"Track #{track.id}"
    title = config["title"].format(username=user.username, track=track_name, creator=creator_username)
    default_track = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).first()

    return render_template(
        config["template"],
        title=title,
        user=user,
        track=track,
        track_name=track_name,
        entries=entries,
        summary=summary,
        action_label=config["label"],
        action_key=action.lower(),
        creator_username=creator_username,
        default_track=default_track,
    )


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/listened')
@login_required
def user_tinteraction_listened(username, track_id):
    return user_tinteraction_detail(username, track_id, 'listened')


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/liked')
@login_required
def user_tinteraction_liked(username, track_id):
    return user_tinteraction_detail(username, track_id, 'liked')


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/boosted')
@login_required
def user_tinteraction_boosted(username, track_id):
    return user_tinteraction_detail(username, track_id, 'boosted')


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/track-followed')
@login_required
def user_tinteraction_track_followed(username, track_id):
    return user_tinteraction_detail(username, track_id, 'track-followed')


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/downloaded')
@login_required
def user_tinteraction_downloaded(username, track_id):
    return user_tinteraction_detail(username, track_id, 'downloaded')


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/commented')
@login_required
def user_tinteraction_commented(username, track_id):
    return user_tinteraction_detail(username, track_id, 'commented')


def _fetch_total_entries(user, track):
    """Aggregate all interaction types for totals view."""
    creator = _get_track_creator(track)
    if not creator:
        return [], _finalize_tinteraction_summary(_init_tinteraction_summary("Total Interactions"))

    # Get all entries from each interaction type
    all_entries = []
    total_summary = _init_tinteraction_summary("Total Interactions")

    # Fetch from all interaction types
    actions = ["listened", "liked", "boosted", "track-followed", "downloaded", "commented"]
    for action in actions:
        config = TINTERACTION_DETAIL_CONFIG.get(action)
        if config and "fetcher" in config:
            entries, summary = config["fetcher"](user, track)
            all_entries.extend(entries)
            # Accumulate summary
            total_summary["entries"] += summary["entries"]
            total_summary["quantity"] += summary["quantity"]
            for token in TINTERACTION_TOKENS:
                total_summary["listener"][token] += summary["listener"][token]
                total_summary["creator"][token] += summary["creator"][token]
                total_summary["chain"][token] += summary["chain"][token]

    # Sort all entries by timestamp
    all_entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    return all_entries, _finalize_tinteraction_summary(total_summary)


TINTERACTION_DETAIL_CONFIG["totals"] = {
    "template": "user_tinteraction_listened.html",
    "label": "Totals",
    "title": "📊 Total Interactions on {creator}'s \"{track}\"",
    "fetcher": _fetch_total_entries,
}


@analytics_user_bp.route('/user/<username>/tinteractions/<int:track_id>/totals')
@login_required
def total_track_tinteraction_resources(username, track_id):
    return user_tinteraction_detail(username, track_id, 'totals')


@analytics_user_bp.route('/user/<int:user_id>/tinteractions/<int:track_id>/<string:username>')
@login_required
def TInteractions(user_id, track_id, username):
    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    FUEL_PER_SEC_LISTENER = -0.0000007
    GAS_PER_SEC_LISTENER = 0.0000003
    LIKE_MCCC = 0.00023
    LIKE_FUEL = -0.00850
    LIKE_GAS = -0.00023
    BOOST_MCCC = 0.00039
    BOOST_FUEL = -0.00350
    BOOST_GAS = -0.00380
    FOLLOW_MCCC = -0.025
    FOLLOW_FUEL = -0.00350
    FOLLOW_GAS = 0.00120
    DOWNLOAD_MCCC = -0.231
    DOWNLOAD_FUEL = -0.00350
    DOWNLOAD_GAS = 0.00120
    COMMENT_MCCC = 0.00023
    COMMENT_FUEL = -0.00100
    COMMENT_GAS = -0.00130

    user = User.query.filter_by(username=username).first()
    if not user or user.is_deleted:
        abort(404, description="User not found or has been deleted")
    tracks = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).all()
    track = db.session.get(Track, track_id) if track_id and track_id > 0 else None
    other_tracks = Track.query.filter(Track.user_id != user.id).filter(Track.is_deleted == False).all()

    per_page = 31
    page = request.args.get('page', 1, type=int)

    interactions_data = []

    for t in other_tracks:
        listenings = UserListening.query.filter_by(user_id=user.id, track_id=t.id).all()
        listenings_count = len(listenings)  # Count actual listening entries
        total_playtime = sum(
            float(entry.user_given_playtime_specific_track or entry.playtime or 0.0)
            for entry in listenings
        )

        like_entries = UserLike.query.filter_by(user_id=user.id, track_id=t.id).all()
        liked_count = sum(int(entry.like_count or 1) for entry in like_entries)

        boost_entries = UserBoost.query.filter_by(user_id=user.id, track_id=t.id).all()
        boost_count = sum(int(entry.boost_count or 1) for entry in boost_entries)

        download_entries = Downloadings.query.filter_by(user_id=user.id, track_id=t.id).all()
        download_count = sum(int(entry.download_count or 1) for entry in download_entries)

        follow_entries = TrackFollower.query.filter_by(track_id=t.id, follower_id=user.id).all()
        follow_count = sum(
            int(
                getattr(entry, "track_follower_count", None)
                or getattr(entry, "count", None)
                or 1
            )
            for entry in follow_entries
        )

        comment_entries = UserComments.query.filter_by(user_id=user.id, track_id=t.id).all()
        comment_count = sum(int(entry.comment_count or 1) for entry in comment_entries)

        liked = liked_count > 0
        boosted = boost_count > 0
        downloaded = download_count > 0
        followed = follow_count > 0
        commented = comment_count > 0

        if liked or boosted or downloaded or followed or commented or listenings_count:
            # Calculate MCCC components
            listener_mccc = round(total_playtime * MCCC_PER_SEC_LISTENER, 10)
            likes_mccc = (t.like_count or 0) * LIKE_MCCC
            boosts_mccc = (t.boost_count or 0) * BOOST_MCCC
            followers_mccc = (t.track_followers_count or 0) * FOLLOW_MCCC
            downloads_mccc = (t.downloads_count or 0) * DOWNLOAD_MCCC
            comments_mccc = (t.comment_count or 0) * COMMENT_MCCC
            total_mccc = round(
                listener_mccc +
                likes_mccc + boosts_mccc + followers_mccc +
                downloads_mccc + comments_mccc, 10
            )
            listener_fuel = round(total_playtime * FUEL_PER_SEC_LISTENER, 10)
            likes_fuel = (t.like_count or 0) * LIKE_FUEL
            boosts_fuel = (t.boost_count or 0) * BOOST_FUEL
            followers_fuel = (t.track_followers_count or 0) * FOLLOW_FUEL
            downloads_fuel = (t.downloads_count or 0) * DOWNLOAD_FUEL
            comments_fuel = (t.comment_count or 0) * COMMENT_FUEL
            total_fuel = round(
                listener_fuel +
                likes_fuel + boosts_fuel + followers_fuel +
                downloads_fuel + comments_fuel, 10
            )
            listener_gas = round(total_playtime * GAS_PER_SEC_LISTENER, 10)
            likes_gas = (t.like_count or 0) * LIKE_GAS
            boosts_gas = (t.boost_count or 0) * BOOST_GAS
            followers_gas = (t.track_followers_count or 0) * FOLLOW_GAS
            downloads_gas = (t.downloads_count or 0) * DOWNLOAD_GAS
            comments_gas = (t.comment_count or 0) * COMMENT_GAS
            total_gas = round(
                listener_gas +
                likes_gas + boosts_gas + followers_gas +
                downloads_gas + comments_gas, 10
            )

            interactions_data.append({
                'track': {
                    'id': t.id,
                    'trackname': t.trackname or f"Track {t.id}",
                    'artistname': t.artistname or "Unknown Artist",
                    'genre': t.genre or "Unknown",
                    'like_count': t.like_count or 0,
                    'boost_count': t.boost_count or 0,
                    'downloads_count': t.downloads_count or 0,
                    'track_followers_count': t.track_followers_count or 0,
                    'comment_count': t.comment_count or 0,
                    'listenings': t.listenings or 0,
                    'playtime': t.playtime or 0.0
                },
                'track_id': t.id,
                'encoded_title': quote_plus(t.title or f"Track {t.id}"),
                'liked': liked,
                'liked_count': liked_count,
                'boosted': boosted,
                'boosted_count': boost_count,
                'downloaded': downloaded,
                'downloaded_count': download_count,
                'followed': followed,
                'followed_count': follow_count,
                'commented': commented,
                'commented_count': comment_count,
                'listenings_count': listenings_count,
                'total_playtime': total_playtime,
                'genre': t.genre,
                'artist': t.artistname,
                'listener_mccc': listener_mccc,
                'total_mccc': total_mccc,
                'listener_fuel': listener_fuel,
                'total_fuel': total_fuel,
                'listener_gas': listener_gas,
                'total_gas': total_gas,
            })

    total_pages = ceil(len(interactions_data) / per_page)
    paginated_data = interactions_data[(page - 1) * per_page: page * per_page]
    default_track = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).first()

    return render_template(
        'TInteractions.html',
        user=user,
        track=track,
        tracks=tracks,
        interactions_data=paginated_data,
        title="📊 TInteractions 📊",
        page=page,
        total_pages=total_pages,
        default_track=default_track
    )

def _parse_daterange():
    # Default: last 13 days (inclusive)
    end = request.args.get("end")
    start = request.args.get("start")
    try:
        end_dt = datetime.fromisoformat(end) if end else utc_now_naive()
    except Exception:
        end_dt = utc_now_naive()
    try:
        start_dt = datetime.fromisoformat(start) if start else (end_dt - timedelta(days=12))
    except Exception:
        start_dt = end_dt - timedelta(days=12)
    # clamp to day edges
    start_dt = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    end_dt = end_dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    return start_dt, end_dt

def _daily_bins(start_dt, end_dt):
    labels = []
    cur = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    while cur.date() <= end_dt.date():
        labels.append(cur.date().isoformat())
        cur += timedelta(days=1)
    return labels

@analytics_user_bp.route('/advertising_analytics')
@login_required
def advertising_analytics():
    """
    One template, two perspectives (Creator/Viewer) over a date range.
    Query params:
      start=YYYY-MM-DD & end=YYYY-MM-DD
      campaign_id=<id> (optional filter)
    """
    start_dt, end_dt = _parse_daterange()
    campaign_id = request.args.get("campaign_id", type=int)

    # -------------------------------------------------------
    # CREATOR (ADVERTISER) PANEL — campaigns I own
    # -------------------------------------------------------
    advertiser = Advertiser.query.filter_by(user_id=current_user.id).first()
    creator_campaigns = []
    if advertiser:
        q = db.session.query(AdvertisingCampaign.id, AdvertisingCampaign.title).filter(
            AdvertisingCampaign.advertiser_id == advertiser.id
        )
        if campaign_id:
            q = q.filter(AdvertisingCampaign.id == campaign_id)
        creator_campaigns = q.all()

    creator_campaign_ids = [c.id for c in creator_campaigns] or [-1]
    creator_names = {c.id: c.title for c in creator_campaigns}

    # Daily aggregates per campaign (creator "spent" = sum of viewer-awarded AIA points on my campaigns)
    creator_daily_rows = db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.date(AdvertisingView.timestamp).label("d"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(creator_campaign_ids),
        AdvertisingView.timestamp.between(start_dt, end_dt),
        # Uncomment if you only want verified views:
        # AdvertisingView.verified.is_(True),
    ).group_by("cid", "d").all()

    # Totals per campaign
    creator_totals_rows = db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(creator_campaign_ids),
        AdvertisingView.timestamp.between(start_dt, end_dt),
        # AdvertisingView.verified.is_(True),
    ).group_by("cid").all()

    creator_days = _daily_bins(start_dt, end_dt)
    day_index = {d: i for i, d in enumerate(creator_days)}

    creator_progression = {}  # cid -> dict(labels, aia_spent[], views[], seconds[], mccc[], fuel[], gas[], name)
    for cid in creator_campaign_ids:
        creator_progression[cid] = {
            "labels": creator_days,
            "aia_spent": [0.0] * len(creator_days),
            "views": [0] * len(creator_days),
            "seconds": [0.0] * len(creator_days),
            "mccc": [0.0] * len(creator_days),
            "fuel": [0.0] * len(creator_days),
            "gas": [0.0] * len(creator_days),
            "name": creator_names.get(cid, f"Campaign {cid}"),
        }

    for r in creator_daily_rows:
        d = r.d.isoformat() if hasattr(r.d, "isoformat") else str(r.d)
        i = day_index.get(d)
        if i is None or r.cid not in creator_progression:
            continue
        p = creator_progression[r.cid]
        p["aia_spent"][i] += float(r.aia or 0.0)
        p["views"][i] += int(r.views or 0)
        p["seconds"][i] += float(r.seconds or 0.0)
        p["mccc"][i] += float(r.mccc or 0.0)
        p["fuel"][i] += float(r.fuel or 0.0)
        p["gas"][i] += float(r.gas or 0.0)

    creator_table = []
    for r in creator_totals_rows:
        creator_table.append({
            "campaign_id": r.cid,
            "name": creator_names.get(r.cid, f"Campaign {r.cid}"),
            "views": int(r.views or 0),
            "seconds": float(r.seconds or 0.0),
            "aia_spent": float(r.aia or 0.0),
            "mccc": float(r.mccc or 0.0),
            "fuel": float(r.fuel or 0.0),
            "gas": float(r.gas or 0.0),
        })
    creator_table.sort(key=lambda x: (x["aia_spent"], x["views"]), reverse=True)

    # -------------------------------------------------------
    # VIEWER PANEL — campaigns I watched
    # -------------------------------------------------------
    viewer_campaign_rows = db.session.query(
        AdvertisingCampaign.id, AdvertisingCampaign.title
    ).join(AdvertisingView, AdvertisingView.campaign_id == AdvertisingCampaign.id).filter(
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
        # AdvertisingView.verified.is_(True),
    )
    if campaign_id:
        viewer_campaign_rows = viewer_campaign_rows.filter(AdvertisingCampaign.id == campaign_id)
    viewer_pairs = viewer_campaign_rows.all()
    viewer_names = {cid: title for cid, title in viewer_pairs}
    viewer_campaign_ids = list(viewer_names.keys()) or [-1]

    viewer_daily_rows = db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.date(AdvertisingView.timestamp).label("d"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(viewer_campaign_ids),
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
        # AdvertisingView.verified.is_(True),
    ).group_by("cid", "d").all()

    viewer_totals_rows = db.session.query(
        AdvertisingView.campaign_id.label("cid"),
        func.count(AdvertisingView.id).label("views"),
        func.sum(AdvertisingView.seconds_viewed).label("seconds"),
        func.sum(AdvertisingView.aia_points).label("aia"),
        func.sum(AdvertisingView.reward_mccc).label("mccc"),
        func.sum(AdvertisingView.reward_fuel).label("fuel"),
        func.sum(AdvertisingView.reward_gas).label("gas"),
    ).filter(
        AdvertisingView.campaign_id.in_(viewer_campaign_ids),
        AdvertisingView.user_id == current_user.id,
        AdvertisingView.timestamp.between(start_dt, end_dt),
        # AdvertisingView.verified.is_(True),
    ).group_by("cid").all()

    viewer_days = _daily_bins(start_dt, end_dt)
    vday_index = {d: i for i, d in enumerate(viewer_days)}

    viewer_progression = {}  # cid -> dict(labels, aia_given_to_me[], views[], seconds[], name, mccc,fuel,gas)
    for cid in viewer_campaign_ids:
        viewer_progression[cid] = {
            "labels": viewer_days,
            "aia_given_to_me": [0.0] * len(viewer_days),
            "views": [0] * len(viewer_days),
            "seconds": [0.0] * len(viewer_days),
            "mccc": [0.0] * len(viewer_days),
            "fuel": [0.0] * len(viewer_days),
            "gas": [0.0] * len(viewer_days),
            "name": viewer_names.get(cid, f"Campaign {cid}"),
        }

    for r in viewer_daily_rows:
        d = r.d.isoformat() if hasattr(r.d, "isoformat") else str(r.d)
        i = vday_index.get(d)
        if i is None or r.cid not in viewer_progression:
            continue
        p = viewer_progression[r.cid]
        p["aia_given_to_me"][i] += float(r.aia or 0.0)
        p["views"][i] += int(r.views or 0)
        p["seconds"][i] += float(r.seconds or 0.0)
        p["mccc"][i] += float(r.mccc or 0.0)
        p["fuel"][i] += float(r.fuel or 0.0)
        p["gas"][i] += float(r.gas or 0.0)

    viewer_table = []
    for r in viewer_totals_rows:
        viewer_table.append({
            "campaign_id": r.cid,
            "name": viewer_names.get(r.cid, f"Campaign {r.cid}"),
            "views": int(r.views or 0),
            "seconds": float(r.seconds or 0.0),
            "aia_given_to_me": float(r.aia or 0.0),
            "mccc": float(r.mccc or 0.0),
            "fuel": float(r.fuel or 0.0),
            "gas": float(r.gas or 0.0),
        })
    viewer_table.sort(key=lambda x: (x["aia_given_to_me"], x["views"]), reverse=True)

    # -------------------------------------------------------
    # AIAExchange SUMMARY (not per-campaign, but useful context)
    # -------------------------------------------------------
    exchange_rows = db.session.query(
        AIAExchange.role,
        func.count(AIAExchange.id),
        func.sum(AIAExchange.used_aia),
        func.sum(AIAExchange.mccc_gain),
        func.sum(AIAExchange.fuel_gain),
        func.sum(AIAExchange.gas_gain),
        func.sum(AIAExchange.burned_mccc),
        func.sum(AIAExchange.burned_fuel),
        func.sum(AIAExchange.burned_gas),
    ).filter(
        AIAExchange.user_id == current_user.id,
        AIAExchange.timestamp.between(start_dt, end_dt),
    ).group_by(AIAExchange.role).all()

    exchange_summary = {
        "viewer": {"count": 0, "used_aia": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0,
                   "burn_mccc": 0.0, "burn_fuel": 0.0, "burn_gas": 0.0},
        "creator": {"count": 0, "used_aia": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0,
                    "burn_mccc": 0.0, "burn_fuel": 0.0, "burn_gas": 0.0},
    }
    for role, cnt, used, m, f, g, bm, bf, bg in exchange_rows:
        entry = exchange_summary.get(role, {})
        if entry:
            entry["count"] = int(cnt or 0)
            entry["used_aia"] = float(used or 0.0)
            entry["mccc"] = float(m or 0.0)
            entry["fuel"] = float(f or 0.0)
            entry["gas"] = float(g or 0.0)
            entry["burn_mccc"] = float(bm or 0.0)
            entry["burn_fuel"] = float(bf or 0.0)
            entry["burn_gas"] = float(bg or 0.0)

    context = {
        "start": start_dt.date().isoformat(),
        "end": end_dt.date().isoformat(),
        "campaign_id": campaign_id,

        "creator_table": creator_table,
        "creator_progression": creator_progression,
        "creator_has_data": any(r["aia_spent"] for r in creator_table),

        "viewer_table": viewer_table,
        "viewer_progression": viewer_progression,
        "viewer_has_data": any(r["aia_given_to_me"] for r in viewer_table),

        "exchange_summary": exchange_summary,
    }

    title = "📣📊 MusicChain - Advertising-Analytics 📊📣"

    return render_template("advertising_analytics.html", **context, title=title)