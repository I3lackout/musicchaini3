"""Read qualified track activity from the existing listening and interaction ledgers."""

import json
from datetime import date

from sqlalchemy import func

from blockchain_models import BlockModel, TransactionModel, User
from datetime_utils import naive_utc, utc_now_naive
from extensions import db
from routes.helpers.thermal_lifecycle import calculate_thermal_status


MIN_QUALIFIED_LISTEN_SECONDS = 31
FEEDBACK_TYPES = (
    "tinteraction_like",
    "tinteraction_boost",
    "tinteraction_track-follow",
    "tinteraction_follow",  # Legacy track-follow transactions
    "tinteraction_download",
    "tinteraction_comment",
)


def _activity_query(track, model, now, *columns):
    query = (
        db.session.query(*columns)
        .join(User, User.id == model.user_id)
        .filter(
            model.track_id == track.id,
            model.user_id != track.user_id,
            model.timestamp <= now,
            User.email_verified.is_(True),
            User.is_deleted.is_not(True),
        )
    )
    if track.uploaded_at:
        query = query.filter(model.timestamp >= naive_utc(track.uploaded_at))
    return query


def _has_qualified_comment(data):
    try:
        payload = json.loads(data or "{}")
    except (TypeError, ValueError):
        return False
    text = payload.get("comment_text") if isinstance(payload, dict) else None
    return (
        isinstance(text, str)
        and len(text.strip()) >= 10
        and text != "👁️ Taking a peek at this track!"
    )


def track_thermal_status(track):
    now = utc_now_naive()
    day = func.date(BlockModel.timestamp)
    listening_rows = (
        _activity_query(track, BlockModel, now, day, BlockModel.user_id)
        .filter(
            BlockModel.block_type == "listenings",
            BlockModel.is_mined.is_(True),
            BlockModel.is_phantom.is_not(True),
            BlockModel.committed_playtime >= MIN_QUALIFIED_LISTEN_SECONDS,
        )
        .group_by(day, BlockModel.user_id)
    )
    feedback_rows = _activity_query(
        track, TransactionModel, now,
        TransactionModel.timestamp, TransactionModel.user_id,
        TransactionModel.tx_type, TransactionModel.data,
    ).filter(TransactionModel.tx_type.in_(FEEDBACK_TYPES))

    return calculate_thermal_status(
        naive_utc(track.uploaded_at).date() if track.uploaded_at else None,
        now.date(),
        ((date.fromisoformat(day) if isinstance(day, str) else day, user_id)
         for day, user_id in listening_rows),
        ((timestamp.date(), user_id) for timestamp, user_id, tx_type, data in feedback_rows
         if tx_type != "tinteraction_comment" or _has_qualified_comment(data)),
        history_days=14,
    )
