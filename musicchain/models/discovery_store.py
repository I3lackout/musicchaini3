"""MCIP-0009 successful_discovery facts — one row per (listener, creator)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from extensions import db
from sqlalchemy import Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class SuccessfulDiscoveryRow(db.Model):
    """Deduplicated successful discovery projection."""

    __tablename__ = "successful_discovery"
    __table_args__ = (
        UniqueConstraint("listener_id", "creator_id", name="uq_successful_discovery_pair"),
        Index("idx_discovery_listener_time", "listener_id", "created_at"),
        Index("idx_discovery_creator_time", "creator_id", "created_at"),
        Index("idx_discovery_created", "created_at"),
    )

    event_id: Mapped[str] = mapped_column(db.String(36), primary_key=True)
    listener_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    creator_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    track_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False)
    trigger: Mapped[str] = mapped_column(db.String(32), nullable=False)
    listen_seconds: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    artist_play_count_at_event: Mapped[int] = mapped_column(db.BigInteger, nullable=False, default=0)
    triad_event_id: Mapped[str | None] = mapped_column(db.String(36), nullable=True)
    trust_score_snapshot: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    payload: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.utcnow(),
    )

    def to_dict(self) -> Dict[str, Any]:
        blob = dict(self.payload or {})
        blob.setdefault("event_type", "successful_discovery")
        blob["event_id"] = self.event_id
        blob["listener_id"] = int(self.listener_id)
        blob["creator_id"] = int(self.creator_id)
        blob["track_id"] = int(self.track_id)
        blob["trigger"] = self.trigger
        blob["listen_seconds"] = float(self.listen_seconds or 0.0)
        blob["artist_play_count_at_event"] = int(self.artist_play_count_at_event or 0)
        blob["triad_event_id"] = self.triad_event_id
        blob["trust_score_snapshot"] = float(self.trust_score_snapshot or 0.0)
        created = self.created_at
        if created is not None:
            blob["created_at"] = created.isoformat()
        return blob
