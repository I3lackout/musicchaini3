"""Lifetime interaction facts for reducer (canonical alternative to compute_progression_json)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional


@dataclass
class InteractionFacts:
    """Raw counts before projection merge."""

    listenings: int = 0
    playtime: float = 0.0
    likes: int = 0
    boosts: int = 0
    follows: int = 0
    downloads: int = 0
    comments: int = 0
    track_followers_count: int = 0


def load_lifetime_interaction_facts(session, track_id: int) -> InteractionFacts:
    """Lifetime interaction counts from Track + TInteraction (same sources as progression)."""
    from blockchain_models import Track, TInteraction
    from sqlalchemy import case, func

    track = session.query(Track).filter(Track.id == int(track_id)).first()
    if not track:
        return InteractionFacts()

    interactions_query = session.query(
        func.sum(case((TInteraction.interaction_type == "like", 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == "boost", 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == "follow", 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == "download", 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == "comment", 1), else_=0)),
    ).filter(TInteraction.track_id == int(track_id))

    likes, boosts, follows, downloads, comments = (
        int(v or 0) for v in interactions_query.one()
    )

    from routes.user.listening_stats import effective_track_listening_totals

    resolved_listenings = effective_track_listening_totals(
        [int(track_id)],
        {int(track_id): int(track.listenings or 0)},
    ).get(int(track_id), int(track.listenings or 0))

    return InteractionFacts(
        listenings=resolved_listenings,
        playtime=float(track.playtime or 0),
        likes=likes,
        boosts=boosts,
        follows=follows,
        downloads=downloads,
        comments=comments,
        track_followers_count=int(track.track_followers_count or 0),
    )


def compute_attraction_score(facts: InteractionFacts) -> float:
    """Deterministic attraction score (matches compute_progression_json)."""
    return float(
        Decimal("0.0000003") * facts.likes
        + Decimal("0.0000005") * (facts.follows or facts.track_followers_count or 0)
        + Decimal("0.0000003") * facts.boosts
        + Decimal("0.0000002") * facts.comments
        + Decimal("0.0000007") * facts.downloads
        + Decimal("0.0000001") * Decimal(str(facts.playtime))
        + Decimal("0.0000001") * facts.listenings
    )


def build_interaction_projection(
    facts: InteractionFacts,
    *,
    triad_commits_13d: int = 0,
):
    from musicchain.core.track_soul_reducer import InteractionProjection

    return InteractionProjection(
        listenings=facts.listenings,
        playtime=facts.playtime,
        likes=facts.likes,
        boosts=facts.boosts,
        comments=facts.comments,
        follows=facts.follows,
        downloads=facts.downloads,
        triad_commits_13d=int(triad_commits_13d),
        attraction_score=compute_attraction_score(facts),
    )


def load_lifetime_interaction_projection(
    session,
    track_id: int,
    *,
    triad_commits_13d: int = 0,
):
    facts = load_lifetime_interaction_facts(session, int(track_id))
    return build_interaction_projection(facts, triad_commits_13d=triad_commits_13d)
