"""Versioned economic policy snapshots — I³ank parameter adjustments (never user balances)."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class EconomicPolicySnapshot(db.Model):
    """Active global multipliers on protocol rate knobs (SEC / per-second economics)."""

    __tablename__ = "economic_policy_snapshot"
    __table_args__ = (
        Index("idx_econ_policy_status", "status"),
        Index("idx_econ_policy_effective", "effective_at"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="pending")
    mode: Mapped[str] = mapped_column(db.String(24), nullable=False, default="adaptive")
    trigger: Mapped[str] = mapped_column(db.String(48), nullable=False, default="recommendation")
    primary_knob: Mapped[str] = mapped_column(db.String(64), nullable=False)
    delta_pct: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    multipliers_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    recommendation_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    expected_outcomes_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    superseded_by_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    effective_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "mode": self.mode,
            "trigger": self.trigger,
            "primary_knob": self.primary_knob,
            "delta_pct": float(self.delta_pct or 0),
            "multipliers": dict(self.multipliers_json or {}),
            "recommendation": dict(self.recommendation_json or {}),
            "expected_outcomes": dict(self.expected_outcomes_json or {}),
            "notes": self.notes,
            "created_by_id": self.created_by_id,
            "approved_by_id": self.approved_by_id,
            "superseded_by_id": self.superseded_by_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "effective_at": self.effective_at.isoformat() if self.effective_at else None,
            "superseded_at": self.superseded_at.isoformat() if self.superseded_at else None,
        }
