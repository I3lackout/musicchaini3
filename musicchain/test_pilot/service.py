"""Test Pilot Program business logic — PoC reputation, campaigns, alerts."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from decimal import Decimal

from extensions import db

logger = logging.getLogger(__name__)

LEVEL_XP_STEP = 120
KIND_XP = {
    "bug": 25,
    "improvement": 20,
    "ui": 15,
    "performance": 20,
    "blockchain": 35,
}


def _level_from_xp(xp: int) -> int:
    return max(1, min(10, 1 + xp // LEVEL_XP_STEP))


def ensure_pilot_profile(session, user) -> "TestPilotProfile":
    from musicchain.models.test_pilot_store import TestPilotProfile

    row = session.get(TestPilotProfile, int(user.id))
    if row:
        return row
    row = TestPilotProfile(user_id=int(user.id))
    session.add(row)
    return row


def enroll_pilot(session, user) -> dict:
    profile = ensure_pilot_profile(session, user)
    profile.is_enrolled = True
    if not profile.enrolled_at:
        profile.enrolled_at = datetime.utcnow()
    return profile.to_dict()


def empty_dashboard() -> dict:
    return {
        "profile": {
            "user_id": 0,
            "is_enrolled": False,
            "level": 1,
            "xp": 0,
            "reputation_score": 0,
            "accepted_reports": 0,
            "suggestions_submitted": 0,
            "suggestions_implemented": 0,
            "member_since_version": "Beta v0.8",
            "badge_slug": "test_pilot",
            "features_helped": [],
            "enrolled_at": None,
        },
        "level_label": "⭐ Test Pilot Level 1",
        "contributions": [],
        "campaigns": [],
        "feature_ideas": [],
        "contribution_kinds": [
            ("bug", "🐞 Bug Report", "Something is broken."),
            ("improvement", "💡 Improvement Idea", "This would be easier if…"),
            ("ui", "🎨 UI/UX Feedback", "Buttons, colors, mobile layout."),
            ("performance", "⚡ Performance", "Slow loads, buffering, rendering."),
            ("blockchain", "🧱 Blockchain Logic", "Rewards, economy, gas/fuel, fairness."),
        ],
    }


def pilot_dashboard(session, user) -> dict:
    from musicchain.models.test_pilot_store import (
        CommunityFeatureIdea,
        TestPilotCampaign,
        TestPilotCampaignJoin,
        TestPilotContribution,
    )

    profile = ensure_pilot_profile(session, user)
    uid = int(user.id)

    contributions = (
        session.query(TestPilotContribution)
        .filter(TestPilotContribution.user_id == uid)
        .order_by(TestPilotContribution.created_at.desc())
        .limit(20)
        .all()
    )

    campaigns = (
        session.query(TestPilotCampaign)
        .filter(TestPilotCampaign.is_active.is_(True))
        .order_by(TestPilotCampaign.mission_number.desc())
        .limit(5)
        .all()
    )

    joined_ids = {
        int(r.campaign_id)
        for r in session.query(TestPilotCampaignJoin)
        .filter(TestPilotCampaignJoin.user_id == uid)
        .all()
    }

    ideas = (
        session.query(CommunityFeatureIdea)
        .order_by(CommunityFeatureIdea.vote_count.desc(), CommunityFeatureIdea.created_at.desc())
        .limit(12)
        .all()
    )

    stars = "⭐" * min(profile.level, 5)
    return {
        "profile": profile.to_dict(),
        "level_label": f"{stars} Test Pilot Level {profile.level}",
        "contributions": [c.to_dict() for c in contributions],
        "campaigns": [
            {
                **c.to_dict(),
                "joined": int(c.id) in joined_ids,
                "participants_label": f"{c.completed_count}/{c.target_participants} participants",
            }
            for c in campaigns
        ],
        "feature_ideas": [i.to_dict() for i in ideas],
        "contribution_kinds": [
            ("bug", "🐞 Bug Report", "Something is broken."),
            ("improvement", "💡 Improvement Idea", "This would be easier if…"),
            ("ui", "🎨 UI/UX Feedback", "Buttons, colors, mobile layout."),
            ("performance", "⚡ Performance", "Slow loads, buffering, rendering."),
            ("blockchain", "🧱 Blockchain Logic", "Rewards, economy, gas/fuel, fairness."),
        ],
    }


def submit_contribution(session, user, *, kind: str, title: str, description: str, feature_area: str = "", campaign_id=None) -> dict:
    from musicchain.models.test_pilot_store import TestPilotContribution

    kind = (kind or "improvement").strip().lower()
    if kind not in KIND_XP:
        kind = "improvement"

    profile = ensure_pilot_profile(session, user)
    row = TestPilotContribution(
        user_id=int(user.id),
        kind=kind,
        title=title.strip()[:255],
        description=description.strip(),
        feature_area=(feature_area or "").strip()[:128] or None,
        campaign_id=int(campaign_id) if campaign_id else None,
    )
    session.add(row)
    session.flush()

    reward_str: dict = {}
    try:
        from action_block_factory import ActionBlockFactory
        from musicchain.network.community_reward_pipeline import mint_test_pilot_contribution_reward

        pilot_block = ActionBlockFactory.create_test_pilot_contribution_block(
            user_id=int(user.id),
            contribution_id=int(row.id),
            kind=kind,
            title=row.title,
            campaign_id=campaign_id,
        )
        reward_str = mint_test_pilot_contribution_reward(
            session, user, row, action_block=pilot_block
        )
        row.reward_mccc = float(reward_str.get("mccc") or 0)
        row.reward_itc = float(reward_str.get("itc") or 0)
    except Exception:
        logger.debug("Test pilot contribution ActionBlock/reward skipped", exc_info=True)

    profile.suggestions_submitted = int(profile.suggestions_submitted or 0) + 1
    profile.xp = int(profile.xp or 0) + KIND_XP.get(kind, 10)
    profile.level = _level_from_xp(profile.xp)
    profile.reputation_score = int(profile.reputation_score or 0) + 5

    from musicchain.network.community_reward_pipeline import format_reward_alert

    _notify_pilot(
        session,
        user.id,
        "test_pilot.contribution",
        f"🧪 Contribution received — {title[:80]}",
        format_reward_alert(reward_str) if reward_str else "Thanks for helping improve MusicChain.",
    )
    return row.to_dict()


def join_campaign(session, user, campaign_id: int) -> dict:
    from musicchain.models.test_pilot_store import TestPilotCampaign, TestPilotCampaignJoin

    campaign = session.get(TestPilotCampaign, int(campaign_id))
    if not campaign or not campaign.is_active:
        return {"error": "Campaign not found"}

    existing = (
        session.query(TestPilotCampaignJoin)
        .filter(
            TestPilotCampaignJoin.campaign_id == int(campaign_id),
            TestPilotCampaignJoin.user_id == int(user.id),
        )
        .first()
    )
    if existing:
        return {"joined": True, "campaign": campaign.to_dict()}

    session.add(
        TestPilotCampaignJoin(
            campaign_id=int(campaign_id),
            user_id=int(user.id),
        )
    )
    session.flush()

    join_reward: dict = {}
    try:
        from action_block_factory import ActionBlockFactory
        from musicchain.network.community_reward_pipeline import mint_test_pilot_campaign_join_reward

        pilot_block = ActionBlockFactory.create_test_pilot_campaign_block(
            user_id=int(user.id),
            campaign_id=int(campaign.id),
            mission_number=int(campaign.mission_number or 0),
            title=str(campaign.title or ""),
        )
        join_reward = mint_test_pilot_campaign_join_reward(
            session, user, campaign, action_block=pilot_block
        )
    except Exception:
        logger.debug("Test pilot campaign ActionBlock/reward skipped", exc_info=True)

    from musicchain.network.community_reward_pipeline import format_reward_alert

    _notify_pilot(
        session,
        user.id,
        "campaign",
        f"🧪 Test Mission #{campaign.mission_number} joined",
        format_reward_alert(join_reward) if join_reward else campaign.title,
    )
    return {"joined": True, "campaign": campaign.to_dict()}


def submit_survey(session, user, payload: dict) -> dict:
    from musicchain.models.test_pilot_store import TestPilotSurveyResponse

    row = TestPilotSurveyResponse(
        user_id=int(user.id),
        campaign_id=payload.get("campaign_id"),
        feature_name=(payload.get("feature_name") or "Feature").strip()[:128],
        overall_stars=int(payload.get("overall_stars") or 5),
        ease_emoji=(payload.get("ease_emoji") or "")[:8] or None,
        confuse_text=(payload.get("confuse_text") or "").strip() or None,
        slow_text=(payload.get("slow_text") or "").strip() or None,
        use_again=(payload.get("use_again") or "")[:16] or None,
        importance_stars=int(payload.get("importance_stars") or 3),
        ideas_text=(payload.get("ideas_text") or "").strip() or None,
    )
    session.add(row)
    profile = ensure_pilot_profile(session, user)
    profile.xp = int(profile.xp or 0) + 15
    profile.level = _level_from_xp(profile.xp)
    try:
        from musicchain.network.community_reward_pipeline import (
            format_reward_alert,
            mint_test_pilot_survey_reward,
        )

        survey_reward = mint_test_pilot_survey_reward(
            session, user, campaign_id=payload.get("campaign_id")
        )
        if survey_reward:
            _notify_pilot(
                session,
                user.id,
                "test_pilot.survey",
                "🧪 Survey saved — thanks for the feedback",
                format_reward_alert(survey_reward),
            )
    except Exception:
        logger.debug("Test pilot survey reward skipped", exc_info=True)
    return {"saved": True}


def create_feature_idea(session, user, *, title: str, description: str, feature_area: str = "") -> dict:
    from musicchain.models.test_pilot_store import CommunityFeatureIdea

    row = CommunityFeatureIdea(
        user_id=int(user.id),
        title=title.strip()[:200],
        description=description.strip(),
        feature_area=(feature_area or "").strip()[:128] or None,
    )
    session.add(row)
    profile = ensure_pilot_profile(session, user)
    profile.suggestions_submitted = int(profile.suggestions_submitted or 0) + 1
    return row.to_dict()


def vote_feature_idea(session, user, idea_id: int) -> dict:
    from musicchain.models.test_pilot_store import CommunityFeatureIdea, CommunityFeatureVote

    idea = session.get(CommunityFeatureIdea, int(idea_id))
    if not idea:
        return {"error": "Idea not found"}

    existing = (
        session.query(CommunityFeatureVote)
        .filter(
            CommunityFeatureVote.idea_id == int(idea_id),
            CommunityFeatureVote.user_id == int(user.id),
        )
        .first()
    )
    if existing:
        return idea.to_dict(voted=True)

    session.add(CommunityFeatureVote(idea_id=int(idea_id), user_id=int(user.id)))
    idea.vote_count = int(idea.vote_count or 0) + 1
    # Phase 5 — record governance participation as TrustBlock (open to pilots)
    try:
        from musicchain.core.trust_block_emitters import emit_governance_participation

        emit_governance_participation(
            int(user.id),
            kind="feature_vote",
            ref=str(idea_id),
            commit=False,
        )
    except Exception:
        pass
    return idea.to_dict(voted=True)


def seed_default_campaign(session) -> None:
    from musicchain.models.test_pilot_store import TestPilotCampaign

    mission27 = (
        session.query(TestPilotCampaign)
        .filter(TestPilotCampaign.mission_number == 27)
        .first()
    )
    if mission27:
        mission27.reward_itc = 0.31
        return

    if session.query(TestPilotCampaign).count():
        return

    now = datetime.utcnow()
    session.add(
        TestPilotCampaign(
            mission_number=27,
            title="Stress-test Live Sessions",
            goal="Join a Live Session as host or viewer with 50+ concurrent participants when possible.",
            feature_area="Live Sessions",
            reward_itc=0.31,
            reward_mccc=0.05,
            badge_xp=40,
            duration_hours=48,
            target_participants=50,
            completed_count=37,
            is_active=True,
            starts_at=now - timedelta(hours=6),
            ends_at=now + timedelta(hours=42),
        )
    )


def _notify_pilot(session, user_id: int, notif_type: str, message: str, message2: str | None = None) -> None:
    try:
        from routes.helpers.notification_delivery import stage_notification

        stage_notification(session, int(user_id), None, notif_type, message, message2)
    except Exception:
        logger.debug("notification stage skipped", exc_info=True)


def notify_seed_node_event(session, user_id: int, message: str, message2: str | None = None) -> None:
    _notify_pilot(session, user_id, "seed_node", message, message2)


def notify_system_alert(session, user_id: int, message: str, message2: str | None = None) -> None:
    _notify_pilot(session, user_id, "system_alert", message, message2)
