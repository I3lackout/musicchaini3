from datetime import datetime, timedelta

from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user

from blockchain_models import (
    User,
    Track,
    UserFavourite,
    UserFollower,
    UserStalk,
    PInteraction,
)
from sqlalchemy import func
from extensions import db

def _pia_summary(source_id, target_id):
    counts = (
        db.session.query(PInteraction.interaction_type, func.count(PInteraction.id))
        .filter_by(user_id=source_id, target_user_id=target_id)
        .group_by(PInteraction.interaction_type)
        .all()
    )
    return {row[0]: int(row[1]) for row in counts}


def _pia_outgoing_targets(user_id, interaction_type):
    targets = {
        row[0]
        for row in (
            db.session.query(PInteraction.target_user_id)
            .filter_by(user_id=user_id, interaction_type=interaction_type)
            .distinct()
            .all()
        )
        if row[0]
    }
    if interaction_type == "stalk":
        targets |= {
            row[0]
            for row in (
                db.session.query(UserStalk.target_user_id)
                .filter_by(user_id=user_id)
                .distinct()
                .all()
            )
            if row[0]
        }
    return targets


def _pia_incoming_sources(user_id, interaction_type):
    sources = {
        row[0]
        for row in (
            db.session.query(PInteraction.user_id)
            .filter_by(target_user_id=user_id, interaction_type=interaction_type)
            .distinct()
            .all()
        )
        if row[0]
    }
    if interaction_type == "stalk":
        sources |= {
            row[0]
            for row in (
                db.session.query(UserStalk.user_id)
                .filter_by(target_user_id=user_id)
                .distinct()
                .all()
            )
            if row[0]
        }
    return sources


def _pia_last_timestamp(source_id, target_id):
    row = (
        db.session.query(func.max(PInteraction.timestamp))
        .filter_by(user_id=source_id, target_user_id=target_id)
        .first()
    )
    return row[0] if row and row[0] else None


def _favorite_creator_data(user_id):
    fav_targets = {
        row.target_user_id
        for row in PInteraction.query.filter_by(
            user_id=user_id,
            interaction_type='favourite'
        ).all()
        if row.target_user_id
    }
    stalk_targets = {
        st.target_user_id
        for st in UserStalk.query.filter_by(user_id=user_id).all()
        if st.target_user_id
    } | {
        row.target_user_id
        for row in PInteraction.query.filter_by(
            user_id=user_id,
            interaction_type='stalk'
        ).all()
        if row.target_user_id
    }
    direct_follows = {
        row.profile_followed_id
        for row in UserFollower.query.filter_by(profile_follower_id=user_id).all()
        if row.profile_followed_id
    }
    follow_targets = (fav_targets & stalk_targets) | direct_follows
    favorite_alerts = []
    if follow_targets:
        favorite_alerts = (
            Track.query.filter(Track.user_id.in_(follow_targets))
            .order_by(Track.uploaded_at.desc())
            .limit(40)
            .all()
        )
    favorite_creators = []
    if follow_targets:
        favorite_creators = (
            User.query.filter(User.id.in_(follow_targets))
            .order_by(User.username.asc())
            .all()
        )
    return favorite_creators, favorite_alerts, follow_targets


def _sync_follow_relations_for_user(user_id):
    """Ensure any user who has both favourite and stalk PIA has a UserFollower record."""
    try:
        out_fav = _pia_outgoing_targets(user_id, "favourite")
        out_stalk = _pia_outgoing_targets(user_id, "stalk")
        for target_id in (out_fav & out_stalk):
            if target_id and target_id != user_id:
                if not UserFollower.query.filter_by(
                    profile_follower_id=user_id,
                    profile_followed_id=target_id,
                ).first():
                    db.session.add(UserFollower(
                        profile_follower_id=user_id,
                        profile_followed_id=target_id,
                        timestamp=datetime.utcnow(),
                    ))

        in_fav = _pia_incoming_sources(user_id, "favourite")
        in_stalk = _pia_incoming_sources(user_id, "stalk")
        for follower_id in (in_fav & in_stalk):
            if follower_id and follower_id != user_id:
                if not UserFollower.query.filter_by(
                    profile_follower_id=follower_id,
                    profile_followed_id=user_id,
                ).first():
                    db.session.add(UserFollower(
                        profile_follower_id=follower_id,
                        profile_followed_id=user_id,
                        timestamp=datetime.utcnow(),
                    ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()

def _favorite_creator_summary(user_id, fav_creator_ids):
    if not fav_creator_ids:
        return [], []

    favorite_summary = (
        db.session.query(
            User.id,
            User.username,
            func.count(UserFavourite.id).label("fav_count"),
        )
        .select_from(User)
        .join(Track, Track.user_id == User.id)
        .join(UserFavourite, UserFavourite.track_id == Track.id)
        .filter(UserFavourite.user_id == user_id)
        .group_by(User.id, User.username)
        .order_by(func.count(UserFavourite.id).desc())
        .limit(8)
        .all()
    )
    favorite_creators = [
        {"id": row.id, "username": row.username, "count": int(row.fav_count or 0)}
        for row in favorite_summary
    ]

    favorite_alerts_map = {}
    favorite_tracks = (
        Track.query.filter(Track.user_id.in_(fav_creator_ids))
        .order_by(Track.uploaded_at.desc())
        .limit(40)
        .all()
    )
    for track in favorite_tracks:
        if track.user_id not in favorite_alerts_map:
            favorite_alerts_map[track.user_id] = track
        if len(favorite_alerts_map) >= len(fav_creator_ids):
            break
    favorite_alerts = list(favorite_alerts_map.values())

    return favorite_creators, favorite_alerts

stalk_bp = Blueprint("stalk_bp", __name__, url_prefix="/stalk")


@stalk_bp.route("/", methods=["GET", "POST"])
@login_required
def hub():
    message = None
    if request.method == "POST":
        action = request.form.get("action") or "add"
        if action == "add":
            username = (request.form.get("username") or "").strip()
            if not username:
                flash("Type a username to stalk.", "warning")
                return redirect(url_for("stalk_bp.hub"))
            target = User.query.filter(func.lower(User.username) == username.lower()).first()
            if not target:
                flash("We couldn't find that user.", "danger")
                return redirect(url_for("stalk_bp.hub"))
            if target.id == current_user.id:
                flash("You already know yourself 😉", "info")
                return redirect(url_for("stalk_bp.hub"))
            existing = UserStalk.query.filter_by(user_id=current_user.id, target_user_id=target.id).first()
            if existing:
                flash(f"You are already stalking {target.username}.", "info")
                return redirect(url_for("stalk_bp.hub"))
            new_stalk = UserStalk(user_id=current_user.id, target_user_id=target.id)
            db.session.add(new_stalk)
            db.session.commit()
            favorite_exists = (
                db.session.query(UserFavourite)
                .join(Track, Track.id == UserFavourite.track_id)
                .filter(
                    UserFavourite.user_id == current_user.id,
                    Track.user_id == target.id,
                )
                .first()
            )
            if favorite_exists:
                flash(f"You just followed {target.username} via favorite + stalk.", "success")
            else:
                flash(f"Stalking {target.username} now. We'll highlight anything new they publish.", "success")
            return redirect(url_for("stalk_bp.hub"))

        if action == "remove":
            stalk_id = request.form.get("stalk_id")
            stalk = UserStalk.query.filter_by(id=stalk_id, user_id=current_user.id).first()
            if stalk:
                db.session.delete(stalk)
                db.session.commit()
                flash("Removed stalk subscription.", "info")
            return redirect(url_for("stalk_bp.hub"))

    stalks = (
        db.session.query(UserStalk, User)
        .join(User, UserStalk.target_user_id == User.id)
        .filter(UserStalk.user_id == current_user.id)
        .order_by(UserStalk.timestamp.desc())
        .all()
    )
    creator_ids = {st.target_user_id for st, user in stalks}

    fav_creator_ids = (
        db.session.query(Track.user_id)
        .join(UserFavourite, Track.id == UserFavourite.track_id)
        .filter(UserFavourite.user_id == current_user.id)
        .distinct()
        .all()
    )
    fav_creator_ids = {row[0] for row in fav_creator_ids}
    creator_ids.update(fav_creator_ids)

    if creator_ids:
        since = datetime.utcnow() - timedelta(days=21)
        recent_tracks = (
            Track.query.filter(Track.user_id.in_(creator_ids), Track.uploaded_at >= since)
            .order_by(Track.uploaded_at.desc())
            .limit(18)
            .all()
        )
        # Pre-load user data for each track
        for track in recent_tracks:
            track.user = User.query.get(track.user_id)
    else:
        recent_tracks = []

    favorite_creators, favorite_alerts = _favorite_creator_summary(current_user.id, fav_creator_ids)

    followers = (
        db.session.query(UserFollower, User)
        .join(User, UserFollower.profile_follower_id == User.id)
        .filter(UserFollower.profile_followed_id == current_user.id)
        .order_by(UserFollower.timestamp.desc())
        .limit(8)
        .all()
    )
    stalking_current = (
        db.session.query(UserStalk, User)
        .join(User, UserStalk.user_id == User.id)
        .filter(UserStalk.target_user_id == current_user.id)
        .order_by(UserStalk.timestamp.desc())
        .limit(8)
        .all()
    )
    shared_favorites = []
    if favorite_creators:
        shared = (
            db.session.query(
                User.username,
                func.count(UserFavourite.id).label("shared_count"),
            )
            .join(UserFavourite, UserFavourite.user_id == User.id)
            .filter(
                UserFavourite.track_id.in_(
                    db.session.query(UserFavourite.track_id).filter_by(user_id=current_user.id)
                )
            )
            .filter(User.id != current_user.id)
            .group_by(User.id, User.username)
            .order_by(func.count(UserFavourite.id).desc())
            .limit(6)
            .all()
        )
        shared_favorites = [{"username": row.username, "count": int(row.shared_count)} for row in shared]

    return render_template(
        "stalk_hub.html",
        stalks=stalks,
        recent_tracks=recent_tracks,
        favorite_creators=favorite_creators,
        favorite_alerts=favorite_alerts,
        followers=followers,
        stalking_current=stalking_current,
        shared_favorites=shared_favorites,
        message=message,
    )


@stalk_bp.route("/tracks/<int:target_id>")
@login_required
def creator_tracks(target_id):
    target = User.query.get_or_404(target_id)
    twenty_days_ago = datetime.utcnow() - timedelta(days=20)
    tracks = (
        Track.query.filter(Track.user_id == target.id, Track.uploaded_at >= twenty_days_ago)
        .order_by(Track.uploaded_at.desc())
        .all()
    )
    is_stalking = (
        UserStalk.query.filter_by(user_id=current_user.id, target_user_id=target.id).first() is not None
    )
    return render_template(
        "stalker_creator_tracks.html",
        target=target,
        tracks=tracks,
        is_stalking=is_stalking,
    )


@stalk_bp.route("/favorites-hub")
@login_required
def favorites_hub():
    fav_creator_ids = (
        db.session.query(Track.user_id)
        .join(UserFavourite, Track.id == UserFavourite.track_id)
        .filter(UserFavourite.user_id == current_user.id)
        .distinct()
        .all()
    )
    fav_creator_ids = {row[0] for row in fav_creator_ids}
    favorite_creators, favorite_alerts, favorite_targets = _favorite_creator_data(current_user.id)
    return render_template(
        "favorite_hub.html",
        favorite_creators=favorite_creators,
        favorite_alerts=favorite_alerts,
        has_follow_targets=bool(favorite_targets),
    )


@stalk_bp.route("/following-hub")
@login_required
def following_hub():
    _sync_follow_relations_for_user(current_user.id)

    followers_q = (_pia_incoming_sources(current_user.id, "favourite") & _pia_incoming_sources(
        current_user.id, "stalk"
    )) | {
        row.profile_follower_id
        for row in UserFollower.query.filter_by(profile_followed_id=current_user.id).all()
        if row.profile_follower_id
    }
    followings_q = (_pia_outgoing_targets(current_user.id, "favourite") & _pia_outgoing_targets(
        current_user.id, "stalk"
    )) | {
        row.profile_followed_id
        for row in UserFollower.query.filter_by(profile_follower_id=current_user.id).all()
        if row.profile_followed_id
    }
    shared_favorites = []
    fav_tracks = (
        db.session.query(UserFavourite.track_id)
        .filter(UserFavourite.user_id == current_user.id)
        .distinct()
        .all()
    )
    fav_tracks_ids = {row[0] for row in fav_tracks}
    if fav_tracks_ids:
        shared = (
            db.session.query(
                User.username,
                func.count(UserFavourite.id).label("shared_count"),
            )
            .join(UserFavourite, UserFavourite.user_id == User.id)
            .filter(UserFavourite.track_id.in_(fav_tracks_ids))
            .filter(User.id != current_user.id)
            .group_by(User.id, User.username)
            .order_by(func.count(UserFavourite.id).desc())
            .limit(8)
            .all()
        )
        shared_favorites = [{"username": row.username, "count": int(row.shared_count)} for row in shared]

    followers = []
    for follower_id in followers_q:
        user = User.query.get(follower_id)
        followers.append({
            "username": user.username if user else "Unknown",
            "pia_summary": _pia_summary(follower_id, current_user.id),
            "last_at": _pia_last_timestamp(follower_id, current_user.id),
        })
    followers.sort(key=lambda item: item["last_at"] or datetime.min, reverse=True)
    followers = followers[:8]

    followings = []
    for target_id in followings_q:
        user = User.query.get(target_id)
        followings.append({
            "username": user.username if user else "Unknown",
            "pia_summary": _pia_summary(current_user.id, target_id),
            "last_at": _pia_last_timestamp(current_user.id, target_id),
        })
    followings.sort(key=lambda item: item["last_at"] or datetime.min, reverse=True)
    followings = followings[:8]

    stalking_rows = (
        db.session.query(
            PInteraction.user_id,
            func.max(PInteraction.timestamp).label("last_at")
        )
        .filter_by(target_user_id=current_user.id, interaction_type="stalk")
        .group_by(PInteraction.user_id)
        .order_by(func.max(PInteraction.timestamp).desc())
        .limit(8)
        .all()
    )
    stalking_current = []
    for row in stalking_rows:
        user = User.query.get(row.user_id)
        stalking_current.append({
            "username": user.username if user else "Unknown",
            "last_at": row.last_at,
        })

    return render_template(
        "following_hub.html",
        followers=followers,
        followings=followings,
        shared_favorites=shared_favorites,
        stalking_current=stalking_current,
    )


@stalk_bp.route("/follow-relations")
@login_required
def follow_relations():
    _sync_follow_relations_for_user(current_user.id)

    # Get followers with user data
    followers = (
        db.session.query(UserFollower, User)
        .join(User, UserFollower.profile_follower_id == User.id)
        .filter(UserFollower.profile_followed_id == current_user.id)
        .order_by(UserFollower.timestamp.desc())
        .all()
    )
    
    # Get followings with user data
    followings = (
        db.session.query(UserFollower, User)
        .join(User, UserFollower.profile_followed_id == User.id)
        .filter(UserFollower.profile_follower_id == current_user.id)
        .order_by(UserFollower.timestamp.desc())
        .all()
    )
    shared_favorites = []
    fav_track_ids = (
        db.session.query(UserFavourite.track_id)
        .filter(UserFavourite.user_id == current_user.id)
        .distinct()
        .all()
    )
    fav_track_ids = {row[0] for row in fav_track_ids}
    if fav_track_ids:
        shared = (
            db.session.query(
                User.username,
                func.count(UserFavourite.id).label("shared_count"),
            )
            .join(UserFavourite, UserFavourite.user_id == User.id)
            .filter(UserFavourite.track_id.in_(fav_track_ids))
            .filter(User.id != current_user.id)
            .group_by(User.id, User.username)
            .order_by(func.count(UserFavourite.id).desc())
            .limit(8)
            .all()
        )
        shared_favorites = [{"username": row.username, "count": int(row.shared_count)} for row in shared]

    return render_template(
        "follow_relations.html",
        followers=followers,
        followings=followings,
        shared_favorites=shared_favorites,
    )


@stalk_bp.route("/creator/<int:target_id>/favorites")
@login_required
def creator_favorites(target_id):
    target = User.query.get_or_404(target_id)
    tracks = (
        Track.query.join(UserFavourite, UserFavourite.track_id == Track.id)
        .filter(
            UserFavourite.user_id == current_user.id,
            Track.user_id == target.id,
        )
        .order_by(Track.uploaded_at.desc())
        .all()
    )
    return render_template(
        "stalker_creator_favorites.html",
        target=target,
        tracks=tracks,
    )


@stalk_bp.route("/collab-remix-hub")
@login_required
def collab_remix_hub():
    """Personalized Hub for Collaboration Requests and Remix Requests."""
    incoming_collabs = (
        PInteraction.query.filter_by(target_user_id=current_user.id, interaction_type="collab_request")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )
    incoming_remixes = (
        PInteraction.query.filter_by(target_user_id=current_user.id, interaction_type="remix_request")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )
    outgoing_collabs = (
        PInteraction.query.filter_by(user_id=current_user.id, interaction_type="collab_request")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )
    outgoing_remixes = (
        PInteraction.query.filter_by(user_id=current_user.id, interaction_type="remix_request")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )

    user_ids = {p.user_id for p in incoming_collabs + incoming_remixes} | {p.target_user_id for p in outgoing_collabs + outgoing_remixes}
    users_by_id = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}

    return render_template(
        "collab_remix_hub.html",
        incoming_collabs=incoming_collabs,
        incoming_remixes=incoming_remixes,
        outgoing_collabs=outgoing_collabs,
        outgoing_remixes=outgoing_remixes,
        users_by_id=users_by_id,
    )


@stalk_bp.route("/exchange-hub")
@login_required
def exchange_hub():
    """Personalized Hub for Trade Proposals & Token Exchanges."""
    incoming_trades = (
        PInteraction.query.filter_by(target_user_id=current_user.id, interaction_type="propose_trade")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )
    outgoing_trades = (
        PInteraction.query.filter_by(user_id=current_user.id, interaction_type="propose_trade")
        .order_by(PInteraction.timestamp.desc())
        .limit(50)
        .all()
    )

    user_ids = {p.user_id for p in incoming_trades} | {p.target_user_id for p in outgoing_trades}
    users_by_id = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}

    return render_template(
        "exchange_hub.html",
        incoming_trades=incoming_trades,
        outgoing_trades=outgoing_trades,
        users_by_id=users_by_id,
    )


@stalk_bp.route("/vibes-radar")
@login_required
def vibes_radar():
    """Personalized Hub for Mindblown, Inspire, Hugg, Peek, and Promote PIAs."""
    vibe_types = ["mindblown", "inspire", "hugg", "peek", "promote"]
    
    received_vibes = (
        PInteraction.query.filter(PInteraction.target_user_id == current_user.id, PInteraction.interaction_type.in_(vibe_types))
        .order_by(PInteraction.timestamp.desc())
        .limit(60)
        .all()
    )
    sent_vibes = (
        PInteraction.query.filter(PInteraction.user_id == current_user.id, PInteraction.interaction_type.in_(vibe_types))
        .order_by(PInteraction.timestamp.desc())
        .limit(60)
        .all()
    )

    received_counts = dict(
        db.session.query(PInteraction.interaction_type, func.count(PInteraction.id))
        .filter(PInteraction.target_user_id == current_user.id, PInteraction.interaction_type.in_(vibe_types))
        .group_by(PInteraction.interaction_type)
        .all()
    )
    sent_counts = dict(
        db.session.query(PInteraction.interaction_type, func.count(PInteraction.id))
        .filter(PInteraction.user_id == current_user.id, PInteraction.interaction_type.in_(vibe_types))
        .group_by(PInteraction.interaction_type)
        .all()
    )

    user_ids = {p.user_id for p in received_vibes} | {p.target_user_id for p in sent_vibes}
    users_by_id = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}

    return render_template(
        "vibes_radar.html",
        received_vibes=received_vibes,
        sent_vibes=sent_vibes,
        received_counts=received_counts,
        sent_counts=sent_counts,
        users_by_id=users_by_id,
    )
