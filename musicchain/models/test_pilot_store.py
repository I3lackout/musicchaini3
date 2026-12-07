"""Test Pilot Program — community testing, PoC reputation, campaigns."""

from __future__ import annotations

from datetime import datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


CONTRIBUTION_KINDS = (
    "bug",
    "improvement",
    "ui",
    "performance",
    "blockchain",
)

CONTRIBUTION_STATUSES = (
    "submitted",
    "reviewing",
    "accepted",
    "implemented",
    "rejected",
)

FEATURE_STATUSES = (
    "open",
    "planned",
    "in_progress",
    "released",
)


class TestPilotProfile(db.Model):
    __tablename__ = "test_pilot_profile"
    __table_args__ = ({"extend_existing": True},)

    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), primary_key=True)
    is_enrolled: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=True)
    level: Mapped[int] = mapped_column(db.Integer, nullable=False, default=1)
    xp: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    reputation_score: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    accepted_reports: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    suggestions_submitted: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    suggestions_implemented: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    member_since_version: Mapped[str] = mapped_column(db.String(32), nullable=False, default="Beta v0.8")
    badge_slug: Mapped[str] = mapped_column(db.String(64), nullable=False, default="test_pilot")
    features_helped_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    enrolled_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        features = self.features_helped_json or {}
        helped = features.get("features") if isinstance(features, dict) else []
        return {
            "user_id": int(self.user_id),
            "is_enrolled": bool(self.is_enrolled),
            "level": int(self.level),
            "xp": int(self.xp),
            "reputation_score": int(self.reputation_score),
            "accepted_reports": int(self.accepted_reports),
            "suggestions_submitted": int(self.suggestions_submitted),
            "suggestions_implemented": int(self.suggestions_implemented),
            "member_since_version": self.member_since_version,
            "badge_slug": self.badge_slug,
            "features_helped": helped or [],
            "enrolled_at": self.enrolled_at.isoformat() if self.enrolled_at else None,
        }


class TestPilotContribution(db.Model):
    __tablename__ = "test_pilot_contribution"
    __table_args__ = (
        Index("idx_tpc_user", "user_id"),
        Index("idx_tpc_status", "status"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    kind: Mapped[str] = mapped_column(db.String(24), nullable=False)
    title: Mapped[str] = mapped_column(db.String(255), nullable=False)
    description: Mapped[str] = mapped_column(db.Text, nullable=False)
    feature_area: Mapped[str] = mapped_column(db.String(128), nullable=True)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="submitted")
    impact_score: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    reward_itc: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    reward_mccc: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    campaign_id: Mapped[int | None] = mapped_column(db.BigInteger, db.ForeignKey("test_pilot_campaign.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "user_id": int(self.user_id),
            "kind": self.kind,
            "title": self.title,
            "description": self.description,
            "feature_area": self.feature_area,
            "status": self.status,
            "impact_score": int(self.impact_score or 0),
            "reward_itc": float(self.reward_itc or 0),
            "reward_mccc": float(self.reward_mccc or 0),
            "campaign_id": int(self.campaign_id) if self.campaign_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TestPilotCampaign(db.Model):
    __tablename__ = "test_pilot_campaign"
    __table_args__ = ({"extend_existing": True},)

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    mission_number: Mapped[int] = mapped_column(db.Integer, nullable=False)
    title: Mapped[str] = mapped_column(db.String(255), nullable=False)
    goal: Mapped[str] = mapped_column(db.Text, nullable=False)
    feature_area: Mapped[str] = mapped_column(db.String(128), nullable=True)
    reward_itc: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    reward_mccc: Mapped[float] = mapped_column(db.Float, nullable=False, default=0.0)
    badge_xp: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    duration_hours: Mapped[int] = mapped_column(db.Integer, nullable=False, default=48)
    target_participants: Mapped[int] = mapped_column(db.Integer, nullable=False, default=50)
    completed_count: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=True)
    starts_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    ends_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": int(self.id),
            "mission_number": int(self.mission_number),
            "title": self.title,
            "goal": self.goal,
            "feature_area": self.feature_area,
            "reward_itc": float(self.reward_itc or 0),
            "reward_mccc": float(self.reward_mccc or 0),
            "badge_xp": int(self.badge_xp or 0),
            "duration_hours": int(self.duration_hours or 0),
            "target_participants": int(self.target_participants or 0),
            "completed_count": int(self.completed_count or 0),
            "is_active": bool(self.is_active),
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
        }


class TestPilotCampaignJoin(db.Model):
    __tablename__ = "test_pilot_campaign_join"
    __table_args__ = (
        Index("idx_tpcj_campaign_user", "campaign_id", "user_id", unique=True),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("test_pilot_campaign.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    completed: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)
    joined_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)


class TestPilotSurveyResponse(db.Model):
    __tablename__ = "test_pilot_survey_response"
    __table_args__ = ({"extend_existing": True},)

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    campaign_id: Mapped[int | None] = mapped_column(db.BigInteger, db.ForeignKey("test_pilot_campaign.id"), nullable=True)
    feature_name: Mapped[str] = mapped_column(db.String(128), nullable=False)
    overall_stars: Mapped[int] = mapped_column(db.Integer, nullable=False, default=5)
    ease_emoji: Mapped[str] = mapped_column(db.String(8), nullable=True)
    confuse_text: Mapped[str] = mapped_column(db.Text, nullable=True)
    slow_text: Mapped[str] = mapped_column(db.Text, nullable=True)
    use_again: Mapped[str] = mapped_column(db.String(16), nullable=True)
    importance_stars: Mapped[int] = mapped_column(db.Integer, nullable=False, default=3)
    ideas_text: Mapped[str] = mapped_column(db.Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)


class CommunityFeatureIdea(db.Model):
    """Feature board with votes and pipeline status."""

    __tablename__ = "community_feature_idea"
    __table_args__ = ({"extend_existing": True},)

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    title: Mapped[str] = mapped_column(db.String(200), nullable=False)
    description: Mapped[str] = mapped_column(db.Text, nullable=False)
    status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="open")
    vote_count: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    feature_area: Mapped[str] = mapped_column(db.String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self, *, voted: bool = False) -> dict:
        return {
            "id": int(self.id),
            "user_id": int(self.user_id),
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "vote_count": int(self.vote_count or 0),
            "feature_area": self.feature_area,
            "voted": bool(voted),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CommunityFeatureVote(db.Model):
    __tablename__ = "community_feature_vote"
    __table_args__ = (
        Index("idx_cfv_idea_user", "idea_id", "user_id", unique=True),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    idea_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("community_feature_idea.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
