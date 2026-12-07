"""Atomic DB-backed idempotency & row-locking guards for reward/ledger operations."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError

from extensions import db


class RewardIdempotencyKey(db.Model):
    """Stores claimed idempotency keys per economic scope to prevent replay/double-minting."""

    __tablename__ = "reward_idempotency_keys"
    __table_args__ = (
        UniqueConstraint("scope", "idempotency_key", name="uq_reward_idempotency_scope_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    scope = db.Column(db.String(64), nullable=False, index=True)
    idempotency_key = db.Column(db.String(160), nullable=False)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    event_type = db.Column(db.String(64), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="claimed")
    payload_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )


def acquire_reward_idempotency_key(
    session,
    *,
    scope: str,
    idempotency_key: str,
    user_id: int,
    event_type: str = "",
    payload: Optional[dict] = None,
) -> tuple[bool, Optional[RewardIdempotencyKey]]:
    """Atomically claim ``(scope, idempotency_key)`` inside a savepoint.

    Returns ``(True, row)`` when newly claimed, or ``(False, existing_row)`` on replay.
    """
    cleaned_scope = (scope or "").strip()[:64]
    cleaned_key = (idempotency_key or "").strip()[:160]
    if not cleaned_scope or not cleaned_key:
        raise ValueError("scope and idempotency_key are required")

    row = RewardIdempotencyKey(
        scope=cleaned_scope,
        idempotency_key=cleaned_key,
        user_id=int(user_id),
        event_type=(event_type or "")[:64] or None,
        status="claimed",
        payload_json=payload,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
        return True, row
    except IntegrityError:
        existing = (
            session.query(RewardIdempotencyKey)
            .filter_by(scope=cleaned_scope, idempotency_key=cleaned_key)
            .first()
        )
        return False, existing


def lock_user_row(session, user_id: int):
    """Fetch and row-lock a ``User`` row with ``FOR UPDATE``."""
    from blockchain_models import User

    return session.query(User).filter(User.id == int(user_id)).with_for_update().first()


def lock_musicchain_treasury(session):
    """Fetch and row-lock the global ``MusicChain`` treasury row with ``FOR UPDATE``."""
    from blockchain_models import MusicChain

    return session.query(MusicChain).order_by(MusicChain.id.asc()).with_for_update().first()


def parse_finite_positive_decimal(raw_value) -> Optional[Decimal]:
    """Parse a finite, strictly positive Decimal (rejects NaN, Inf, <= 0)."""
    try:
        dec = Decimal(str(raw_value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not dec.is_finite() or dec <= 0:
        return None
    return dec
