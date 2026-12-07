import logging
from decimal import Decimal
from urllib.parse import quote_plus

from flask import Blueprint, jsonify, render_template, session
from flask_login import current_user, login_required
from sqlalchemy import desc, func

from extensions import db
from blockchain_models import Track, User, UserListening

logger = logging.getLogger(__name__)

charts_bp = Blueprint("charts", __name__)

MCCC_PER_SEC_LISTENER = 0.0000003521316
MCCC_PER_SEC_CREATOR = 0.00000000361
MCCC_PER_SEC_CHAIN = 0.00000000301


@charts_bp.route("/charts/")
@login_required
def charts():
    title = "🔥 MusicChain-Charts 🔥"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get("user_status")
    tracks_data = []
    try:
        first_track = (
            Track.query.filter(Track.is_deleted == False)
            .order_by(Track.id.desc())
            .first()
        )
        if first_track:
            tracks_data = [
                {
                    "id": first_track.id,
                    "genre": first_track.genre or "all",
                    "encoded_title": quote_plus(first_track.title or ""),
                }
            ]
    except Exception as exc:
        logger.warning("Could not load nav track for charts page: %s", exc)
    return render_template(
        "charts.html",
        title=title,
        user=user,
        user_status=user_status,
        tracks_data=tracks_data,
    )


@charts_bp.route("/top_tracks", methods=["GET"])
@login_required
def get_top_tracks():
    try:
        listenings_subquery = (
            db.session.query(
                UserListening.track_id,
                func.count(UserListening.id).label("listenings_count"),
            )
            .group_by(UserListening.track_id)
            .subquery()
        )

        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                User.username,
                Track.genre,
                Track.uploaded_at,
                Track.audio_filename,
                Track.track_image_filename,
                func.coalesce(listenings_subquery.c.listenings_count, 0).label("listenings"),
                Track.like_count,
                Track.boost_count,
                Track.track_followers_count,
                Track.downloads_count,
                Track.comment_count,
                (
                    (Track.playtime * Decimal("0.2"))
                    + (func.coalesce(listenings_subquery.c.listenings_count, 0) * 0.2)
                    + (Track.like_count * Decimal("0.2"))
                    + (Track.boost_count * Decimal("0.2"))
                    + (Track.track_followers_count * Decimal("0.3"))
                    + (Track.downloads_count * Decimal("0.25"))
                    + (Track.comment_count * Decimal("0.25"))
                ).label("score"),
            )
            .outerjoin(listenings_subquery, Track.id == listenings_subquery.c.track_id)
            .join(User, Track.user_id == User.id)
            .filter(Track.is_deleted == False)
            .order_by(desc("score"))
            .limit(103)
            .all()
        )
    except Exception as exc:
        logger.exception("Error retrieving top track scores: %s", exc)
        tracks_data = []

    return jsonify(
        [
            {
                "id": track.id,
                "title": track.title,
                "artistname": track.artistname,
                "username": track.username,
                "encoded_title": quote_plus(track.title or ""),
                "genre": track.genre,
                "uploaded_at": track.uploaded_at.isoformat() if track.uploaded_at else None,
                "audio_filename": track.audio_filename,
                "track_image_filename": track.track_image_filename,
                "listenings": int(track.listenings or 0),
                "like_count": track.like_count or 0,
                "boost_count": track.boost_count or 0,
                "track_followers_count": track.track_followers_count or 0,
                "downloads_count": track.downloads_count or 0,
                "score": float(track.score or 0),
            }
            for track in tracks_data
        ]
    )


@charts_bp.route("/top_tracks_playtime", methods=["GET"])
@login_required
def get_top_tracks_by_playtime():
    try:
        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                Track.genre,
                Track.playtime,
            )
            .filter(Track.is_deleted == False)
            .order_by(desc(Track.playtime))
            .limit(50)
            .all()
        )
    except Exception as exc:
        logger.exception("Error retrieving playtime chart data: %s", exc)
        tracks_data = []

    return jsonify(
        [
            {
                "id": track.id,
                "title": track.title,
                "artistname": track.artistname,
                "track_genre": track.genre,
                "genre": track.genre,
                "playtime": float(track.playtime or 0),
            }
            for track in tracks_data
        ]
    )


@charts_bp.route("/top_tracks_engagement", methods=["GET"])
@login_required
def get_top_tracks_by_engagement():
    try:
        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                Track.genre,
                (
                    Track.like_count
                    + Track.boost_count
                    + Track.comment_count
                    + Track.downloads_count
                    + Track.track_followers_count
                ).label("engagement_score"),
            )
            .filter(Track.is_deleted == False)
            .order_by(desc("engagement_score"))
            .limit(50)
            .all()
        )
    except Exception as exc:
        logger.exception("Error retrieving engagement chart data: %s", exc)
        tracks_data = []

    return jsonify(
        [
            {
                "id": track.id,
                "title": track.title,
                "artistname": track.artistname,
                "track_genre": track.genre,
                "genre": track.genre,
                "engagement_score": int(track.engagement_score or 0),
            }
            for track in tracks_data
        ]
    )


@charts_bp.route("/top_tracks_mccc_value", methods=["GET"])
@login_required
def top_tracks_mccc_value():
    try:
        tracks_data = (
            db.session.query(Track, User)
            .join(User, Track.user_id == User.id)
            .filter(Track.is_deleted == False)
            .all()
        )

        track_chart_data = []
        for track, _owner in tracks_data:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.boost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.000466
            total_mccc = round(
                listener_mccc
                + creator_mccc
                + chain_mccc
                + likes_mccc
                + boosts_mccc
                + followers_mccc
                + downloads_mccc
                + comments_mccc,
                10,
            )

            track_chart_data.append(
                {
                    "id": track.id,
                    "title": track.title,
                    "artistname": track.artistname,
                    "genre": track.genre,
                    "mccc_value": total_mccc,
                }
            )

        sorted_tracks = sorted(track_chart_data, key=lambda x: x["mccc_value"], reverse=True)
        return jsonify(sorted_tracks[:50])
    except Exception as exc:
        logger.exception("Error generating McCC chart data: %s", exc)
        return jsonify([]), 500
