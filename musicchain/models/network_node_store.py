"""Persistent invite tree — each validated signup is a new network node."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class NetworkNodeInvitation(db.Model):
    """
    Inviter → invitee link with activation lifecycle.

    States: pending → validated → dormant (invitee inactive) | rooted (30d+ active).
    """

    __tablename__ = "network_node_invitation"
    __table_args__ = (
        Index("idx_nni_inviter", "inviter_id"),
        Index("idx_nni_invitee", "invitee_id"),
        Index("idx_nni_state", "state"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    inviter_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    invitee_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, unique=True)
    invite_code: Mapped[str] = mapped_column(db.String(64), nullable=False)
    state: Mapped[str] = mapped_column(db.String(24), nullable=False, default="pending")
    progress_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    rewards_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    validated_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)
    rooted_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "inviter_id": int(self.inviter_id),
            "invitee_id": int(self.invitee_id),
            "invite_code": self.invite_code,
            "state": self.state,
            "progress": self.progress_json or {},
            "rewards": self.rewards_json or {},
            "validated_at": self.validated_at.isoformat() if self.validated_at else None,
            "rooted_at": self.rooted_at.isoformat() if self.rooted_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
