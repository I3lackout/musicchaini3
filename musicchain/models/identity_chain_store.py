"""Creator Identity Chain — evidence-backed creator verification (not pay-to-badge)."""

from __future__ import annotations

from datetime import datetime

from extensions import db


class CreatorIdentityRow(db.Model):
    """Per-creator identity state on the Identity Chain."""

    __tablename__ = "creator_identity"
    __table_args__ = {"extend_existing": True}

    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), primary_key=True)
    challenge_token = db.Column(db.String(64), nullable=False, unique=True, index=True)
    creator_pubkey = db.Column(db.String(128), nullable=True)
    self_claim_text = db.Column(db.Text, nullable=True)
    evidence_score = db.Column(db.Float, nullable=False, default=0.0)
    signature_confidence = db.Column(db.Float, nullable=False, default=0.0)
    level = db.Column(db.Integer, nullable=False, default=1)
    level_label = db.Column(db.String(64), nullable=False, default="self_claimed")
    website_verified = db.Column(db.Boolean, nullable=False, default=False)
    social_verified = db.Column(db.Boolean, nullable=False, default=False)
    community_verified = db.Column(db.Boolean, nullable=False, default=False)
    disputed = db.Column(db.Boolean, nullable=False, default=False)
    identity_pressure = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    user = db.relationship(
        "User",
        backref=db.backref("creator_identity", uselist=False, cascade="all, delete-orphan"),
    )


class CreatorIdentityClaimRow(db.Model):
    """Level 1 — self-claimed track ownership."""

    __tablename__ = "creator_identity_claim"
    __table_args__ = (
        db.UniqueConstraint("user_id", "track_id", name="uq_creator_identity_claim"),
        {"extend_existing": True},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey("track.id"), nullable=False, index=True)
    claim_text = db.Column(db.String(512), nullable=True)
    evidence_score = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(32), nullable=False, default="claimed")  # claimed | supported | disputed
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", backref=db.backref("identity_claims", lazy="dynamic"))
    track = db.relationship("Track", backref=db.backref("identity_claims", lazy="dynamic"))


class CreatorIdentityProofRow(db.Model):
    """Level 2 — proof-of-control (website / social)."""

    __tablename__ = "creator_identity_proof"
    __table_args__ = {"extend_existing": True}

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    proof_type = db.Column(db.String(32), nullable=False)  # website | social
    proof_url = db.Column(db.String(512), nullable=False)
    platform = db.Column(db.String(64), nullable=True)  # instagram | tiktok | youtube | x | other
    status = db.Column(db.String(32), nullable=False, default="pending")  # pending | verified | failed
    verified_at = db.Column(db.DateTime, nullable=True)
    meta = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", backref=db.backref("identity_proofs", lazy="dynamic"))


class CreatorAttestationRow(db.Model):
    """Level 3 — community attestation from established creators."""

    __tablename__ = "creator_attestation"
    __table_args__ = (
        db.UniqueConstraint("attester_id", "subject_id", name="uq_creator_attestation_pair"),
        {"extend_existing": True},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    attester_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    subject_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    weight = db.Column(db.Float, nullable=False, default=1.0)
    message = db.Column(db.String(280), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    attester = db.relationship("User", foreign_keys=[attester_id], backref="attestations_given")
    subject = db.relationship("User", foreign_keys=[subject_id], backref="attestations_received")
