"""Append-only economic_layer_events — 3-ledger event sourcing."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class EconomicLayerEventRow(db.Model):
    """Single resource delta tagged with runtime / creation / settlement layer."""

    __tablename__ = "economic_layer_events"
    __table_args__ = (
        Index("idx_economic_layer_time", "economic_layer", "committed_at"),
        Index("idx_economic_layer_track", "track_id", "committed_at"),
        Index("idx_economic_layer_source", "source_type", "committed_at"),
    )

    event_id: Mapped[str] = mapped_column(db.String(36), primary_key=True)
    economic_layer: Mapped[str] = mapped_column(db.String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(db.String(64), nullable=False)
    source_id: Mapped[str | None] = mapped_column(db.String(128), nullable=True)
    track_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    user_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    fuel_delta: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    gas_delta: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    mccc_delta: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    itc_delta: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    payload: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    committed_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.utcnow(),
    )
