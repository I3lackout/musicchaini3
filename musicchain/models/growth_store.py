"""Growth Hacking & Creator Acquisition persistence models (funnels & creator campaigns)."""

from __future__ import annotations

from sqlalchemy import Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from datetime_utils import utc_now_naive
from extensions import db

_PK_INT = db.BigInteger().with_variant(db.Integer, "sqlite")

FUNNEL_EVENT_TYPES = (
    "landing_visit",
    "signup_started",
    "signup_completed",
    "email_verified",
    "onboarding_profile_done",
    "first_track_published",
    "discovery_completed",
    "referral_attributed",
    "creator_referral_awarded",
    "campaign_joined",
)

CAMPAIGN_KINDS = (
    "spotlight",
    "newcomer_challenge",
    "community_action",
)

CAMPAIGN_STATUSES = (
    "active",
    "upcoming",
    "completed",
)


class GrowthFunnelEventRow(db.Model):
    __tablename__ = "growth_funnel_event"
    __table_args__ = (
        Index("idx_gfe_type_created", "event_type", "created_at"),
        Index("idx_gfe_user_type", "user_id", "event_type"),
        Index("idx_gfe_visitor_type", "visitor_key", "event_type"),
        Index("idx_gfe_ref_code", "referral_code"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(db.String(48), nullable=False, index=True)
    visitor_key: Mapped[str | None] = mapped_column(db.String(64), nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=True, index=True)
    track_id: Mapped[int | None] = mapped_column(_PK_INT, db.ForeignKey("track.id"), nullable=True, index=True)
    referral_code: Mapped[str | None] = mapped_column(db.String(32), nullable=True)
    source: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(db.JSON, nullable=True)
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive, index=True)

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "event_type": self.event_type,
            "visitor_key": self.visitor_key,
            "user_id": int(self.user_id) if self.user_id is not None else None,
            "track_id": int(self.track_id) if self.track_id is not None else None,
            "referral_code": self.referral_code,
            "source": self.source,
            "metadata": self.metadata_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CreatorCampaignRow(db.Model):
    __tablename__ = "growth_creator_campaign"
    __table_args__ = (
        Index("idx_gcc_status_created", "status", "created_at"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(db.String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(db.String(160), nullable=False)
    description: Mapped[str] = mapped_column(db.Text, nullable=False)
    campaign_kind: Mapped[str] = mapped_column(db.String(32), nullable=False, default="spotlight")
    target_genre: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="active")
    starts_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    ends_at: Mapped[object | None] = mapped_column(db.DateTime, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=True)
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive)

    def to_dict(self, entry_count: int = 0) -> dict:
        return {
            "id": int(self.id),
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "campaign_kind": self.campaign_kind,
            "target_genre": self.target_genre,
            "status": self.status,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
            "entry_count": int(entry_count),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CreatorCampaignEntryRow(db.Model):
    __tablename__ = "growth_creator_campaign_entry"
    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id", name="uq_growth_campaign_user"),
        Index("idx_gcce_campaign", "campaign_id"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(_PK_INT, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(_PK_INT, db.ForeignKey("growth_creator_campaign.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(_PK_INT, db.ForeignKey("user.id"), nullable=False)
    track_id: Mapped[int | None] = mapped_column(_PK_INT, db.ForeignKey("track.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(db.String(280), nullable=True)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="submitted")
    created_at: Mapped[object] = mapped_column(db.DateTime, nullable=False, default=utc_now_naive)

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "campaign_id": int(self.campaign_id),
            "user_id": int(self.user_id),
            "track_id": int(self.track_id) if self.track_id is not None else None,
            "note": self.note,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
