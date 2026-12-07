"""Creator Eligibility V1.2 — Persistent social account verification & audit models."""

from __future__ import annotations

from sqlalchemy import Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from datetime_utils import utc_now_naive
from extensions import db

_PK_INT = db.BigInteger().with_variant(db.Integer, "sqlite")

SOCIAL_VERIFICATION_STATUSES = (
    "pending",
    "verified",
    "expired",
    "revoked",
)

SOCIAL_VERIFICATION_METHODS = (
    "oauth",
    "ownership_challenge",
)


class CreatorSocialVerificationRow(db.Model):
    """Per-creator external social verification (V1.2 strict 3-provider gate)."""

    __tablename__ = "creator_social_verification"
    __table_args__ = (
        UniqueConstraint("user_id", "provider", name="uq_csv_user_provider"),
        Index("idx_csv_provider_ext_id", "provider", "provider_user_id"),
        Index("idx_csv_user_status", "user_id", "status"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(db.String(32), nullable=False)
    provider_user_id: Mapped[str | None] = mapped_column(db.String(191), nullable=True)
    # Populated ONLY while verified ('{provider}:{provider_user_id}'); NULL on revoked/expired/pending
    # so DB UNIQUE enforces one active creator per external account without breaking audit history.
    active_identity_key: Mapped[str | None] = mapped_column(db.String(191), nullable=True, unique=True)
    profile_url: Mapped[str | None] = mapped_column(db.String(512), nullable=True)
    verification_method: Mapped[str] = mapped_column(db.String(32), nullable=False, default="ownership_challenge")
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="pending")
    ownership_confirmed: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)
    verified_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    expires_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    last_checked_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    revoked_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(db.String(255), nullable=True)
    proof_reference: Mapped[str | None] = mapped_column(db.String(255), nullable=True)
    # Strictly internal encrypted blob if a future OAuth flow stores an access token; NEVER exposed.
    encrypted_token_blob: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive)
    updated_at: Mapped[object] = mapped_column(
        db.DateTime, nullable=False, default=utc_now_naive, onupdate=utc_now_naive
    )

    def is_currently_valid(self, now=None) -> bool:
        now = now or utc_now_naive()
        if self.status != "verified" or not self.ownership_confirmed:
            return False
        if not (self.provider_user_id or "").strip() or not (self.active_identity_key or "").strip():
            return False
        if self.expires_at is None or self.expires_at <= now:
            return False
        return True

    def to_public_dict(self, now=None) -> dict:
        now = now or utc_now_naive()
        valid = self.is_currently_valid(now=now)
        effective_status = self.status
        if self.status == "verified" and not valid:
            effective_status = "expired"
        return {
            "id": int(self.id),
            "user_id": int(self.user_id),
            "provider": self.provider,
            "provider_user_id": self.provider_user_id,
            "profile_url": self.profile_url,
            "verification_method": self.verification_method,
            "status": effective_status,
            "ownership_confirmed": bool(self.ownership_confirmed),
            "currently_valid": valid,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "last_checked_at": self.last_checked_at.isoformat() if self.last_checked_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "revoked_reason": self.revoked_reason,
            "proof_reference": self.proof_reference,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CreatorSocialChallengeRow(db.Model):
    """Single-use expiring verification challenge / OAuth state tracker (anti-replay)."""

    __tablename__ = "creator_social_challenge"
    __table_args__ = (
        Index("idx_csc_user_provider_created", "user_id", "provider", "created_at"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    challenge_id: Mapped[str] = mapped_column(db.String(64), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(db.String(32), nullable=False)
    method: Mapped[str] = mapped_column(db.String(32), nullable=False, default="ownership_challenge")
    profile_url: Mapped[str] = mapped_column(db.String(512), nullable=False)
    claimed_handle: Mapped[str | None] = mapped_column(db.String(191), nullable=True)
    challenge_code: Mapped[str] = mapped_column(db.String(64), nullable=False)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="pending")
    expires_at: Mapped[object] = mapped_column(db.DateTime, nullable=False)
    consumed_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive)


class CreatorSocialAuditLogRow(db.Model):
    """Immutable audit log & rate-limit source for social verification lifecycle."""

    __tablename__ = "creator_social_audit_log"
    __table_args__ = (
        Index("idx_csal_user_action_created", "user_id", "action", "created_at"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=False, index=True)
    provider: Mapped[str | None] = mapped_column(db.String(32), nullable=True)
    action: Mapped[str] = mapped_column(db.String(48), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(_PK_INT, nullable=True)
    detail_json: Mapped[dict | None] = mapped_column(db.JSON, nullable=True)
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive, index=True)
