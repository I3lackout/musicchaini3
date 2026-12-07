"""Account deletion: ActionBlock, track tombstones, follower notifications."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from flask import current_app
from extensions import db
from blockchain_models import (
    Notification,
    Track,
    User,
    UserFavourite,
    UserFollower,
)

_BALANCE_FIELDS = (
    "money",
    "money_usd",
    "mccc",
    "mc",
    "fuel",
    "gas",
    "itc",
)


def _safe_decimal(value, default: float = 0.0) -> Decimal:
    try:
        from critical_fixes import safe_decimal as _sd

        return Decimal(str(_sd(value, default)))
    except Exception:
        try:
            return Decimal(str(value or default))
        except Exception:
            return Decimal(str(default))


def _positive_balances(user: User) -> Tuple[Dict[str, float], float]:
    positive: Dict[str, float] = {}
    total = Decimal("0")
    for field in _BALANCE_FIELDS:
        attr = f"{field}_balance"
        if not hasattr(user, attr):
            continue
        amount = _safe_decimal(getattr(user, attr, 0))
        if amount > 0:
            positive[field] = float(amount)
            total += amount
    return positive, float(total)


def _tombstone_user_tracks(
    user: User,
    deletion_timestamp: datetime,
) -> List[int]:
    deleted_track_ids: List[int] = []
    for track in Track.query.filter_by(user_id=user.id).all():
        track.is_deleted = True
        track.deleted_at = deletion_timestamp
        track.deleted_by_user_id = user.id
        original_artist = getattr(track, "artistname", None) or "Unknown"
        if hasattr(track, "original_artist"):
            track.original_artist = original_artist
        track.artistname = f"[DELETED] {original_artist}"
        deleted_track_ids.append(track.id)
        try:
            UserFavourite.query.filter_by(track_id=track.id).delete(
                synchronize_session=False
            )
        except Exception:
            pass
    return deleted_track_ids


def _notify_account_deleted(
    user_id: int,
    original_username: str,
    deleted_track_count: int,
) -> None:
    follower_ids = {
        row.profile_follower_id
        for row in UserFollower.query.filter_by(profile_followed_id=user_id).all()
        if row.profile_follower_id and row.profile_follower_id != user_id
    }
    fav_rows = (
        db.session.query(UserFavourite.user_id)
        .join(Track, Track.id == UserFavourite.track_id)
        .filter(Track.user_id == user_id)
        .distinct()
        .all()
    )
    for (uid,) in fav_rows:
        if uid and uid != user_id:
            follower_ids.add(uid)

    if not follower_ids:
        return

    message = f"{original_username} deleted their MusicChain account."
    if deleted_track_count:
        message += f" {deleted_track_count} track(s) were archived on-chain."

    for follower_id in follower_ids:
        db.session.add(
            Notification(
                user_id=follower_id,
                track_id=None,
                notif_type="user.account_deleted",
                message=message,
                message2=original_username,
            )
        )


def _build_account_delete_action_block(
    user: User,
    confirmation_text: str,
    original_username: str,
    original_email: str,
    positive_balances: Dict[str, float],
    deleted_track_ids: List[int],
    total_resources: float,
):
    from action_block_factory import create_account_deletion

    action_block = create_account_deletion(
        user=user,
        confirmation_text=confirmation_text,
        positive_balances=positive_balances,
        deleted_track_ids=deleted_track_ids,
        total_resources=total_resources,
    )
    db.session.add(action_block)
    db.session.flush()

    try:
        from action_block_transactions import enrich_action_block_with_transactions

        enrich_action_block_with_transactions(
            action_block,
            {
                "username": original_username,
                "email": original_email,
                "positive_balances": positive_balances,
                "deleted_track_ids": deleted_track_ids,
                "total_resources": total_resources,
            },
            commit=False,
        )
    except Exception as enrich_exc:
        current_app.logger.warning(
            "ActionBlock enrichment skipped for account deletion: %s", enrich_exc
        )

    try:
        action_block.generate_confirmation_hash()
        action_block.block_hash = action_block._generate_block_hash()
    except Exception:
        pass

    return action_block


def perform_account_deletion(user: User, confirmation_text: str) -> Dict[str, Any]:
    """
    Soft-delete user, tombstone tracks, write ACCOUNT_DELETE ActionBlock,
    and notify followers. Returns summary dict for flash messages.
    """
    deletion_timestamp = datetime.utcnow()
    original_username = user.username
    original_email = user.email

    positive_balances, total_resources = _positive_balances(user)
    deleted_track_ids = _tombstone_user_tracks(user, deletion_timestamp)

    action_block = None
    try:
        action_block = _build_account_delete_action_block(
            user=user,
            confirmation_text=confirmation_text,
            original_username=original_username,
            original_email=original_email,
            positive_balances=positive_balances,
            deleted_track_ids=deleted_track_ids,
            total_resources=total_resources,
        )
    except Exception as block_exc:
        current_app.logger.exception(
            "Failed to build ACCOUNT_DELETE ActionBlock: %s", block_exc
        )
        action_block = None

    if positive_balances and action_block is None:
        try:
            from blockchain_transaction import BlockchainTransaction

            db.session.add(
                BlockchainTransaction(
                    from_user=original_username,
                    to_user="MusicChain-System",
                    track_id=None,
                    amount=total_resources,
                    tx_type="account_deletion",
                    user_id=user.id,
                    data={
                        "user_id": user.id,
                        "username": original_username,
                        "deletion_timestamp": deletion_timestamp.isoformat(),
                        "positive_balances": positive_balances,
                    },
                )
            )
        except Exception as tx_exc:
            current_app.logger.warning(
                "Account deletion blockchain tx skipped: %s", tx_exc
            )

    user.is_deleted = True
    user.deleted_at = deletion_timestamp
    user.deleted_by_user_id = user.id
    user.password_hash = "scrypt:32768:8:1$deleted$deleted"
    user.email = f"deleted_{user.id}@deleted.musicchain.local"
    user.username = f"deleted_user_{user.id}"
    user.session_token = None
    user.remember_token = None
    user.is_active = False
    user.email_verified = False
    user.deletion_info = {
        "original_username": original_username,
        "original_email": original_email,
        "deleted_at": deletion_timestamp.isoformat(),
        "deleted_by": "self",
        "reason": "account_deletion",
        "deleted_track_ids": deleted_track_ids,
        "positive_balances": positive_balances,
        "action_block_hash": action_block.block_hash if action_block else None,
    }

    for field in _BALANCE_FIELDS:
        attr = f"{field}_balance"
        if hasattr(user, attr):
            setattr(user, attr, 0.0)

    _notify_account_deleted(user.id, original_username, len(deleted_track_ids))

    db.session.commit()

    return {
        "original_username": original_username,
        "deleted_track_ids": deleted_track_ids,
        "positive_balances": positive_balances,
        "total_resources": total_resources,
        "action_block_hash": action_block.block_hash if action_block else None,
    }


def find_deleted_user_by_username(username: str) -> Optional[str]:
    """Return original username if an anonymized deleted account matches."""
    if not username:
        return None
    rows = (
        User.query.filter(User.is_deleted.is_(True), User.deletion_info.isnot(None))
        .with_entities(User.deletion_info)
        .all()
    )
    for (info,) in rows:
        if not isinstance(info, dict):
            continue
        if str(info.get("original_username") or "") == username:
            return username
    return None
