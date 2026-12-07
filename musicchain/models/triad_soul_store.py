"""Event-sourcing tables for listen_triad + materialized TrackSoul snapshots."""

from __future__ import annotations

from datetime import date, datetime

from extensions import db
from sqlalchemy import Date, Index, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class ListenTriadEventRow(db.Model):
    """Append-only listen_triad facts (mirrors listen_summary chain txs)."""

    __tablename__ = "listen_triad_events"
    __table_args__ = (
        Index("idx_triad_track_time", "track_id", "committed_at"),
        Index("idx_triad_listener", "listener_id", "committed_at"),
    )

    event_id: Mapped[str] = mapped_column(db.String(36), primary_key=True)
    track_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False, index=True)
    listener_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    creator_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    seconds: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    stabilizer: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    listener_is_founding: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)
    payload: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    genealogy: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    committed_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.utcnow(),
    )


class TrackSoulSnapshotRow(db.Model):
    """Materialized reduce_track_soul() cache per (track_id, as_of, reducer_version)."""

    __tablename__ = "track_soul_snapshots"
    __table_args__ = (
        UniqueConstraint("track_id", "as_of", "reducer_version", name="uq_track_soul_snapshot"),
        Index("idx_soul_track_as_of", "track_id", "as_of"),
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    track_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    reducer_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    state: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.utcnow(),
        onupdate=lambda: datetime.utcnow(),
    )
