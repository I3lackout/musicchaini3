"""MusicChain i3 KI / AI / KAI Intelligence Layer (Read-Only, Guardian-Gated)."""

from musicchain.ai.kai_context_engine import (
    answer_kai_query,
    build_creator_track_coach,
    build_harmonic_dj_queue,
    classify_kai_intent,
)
from musicchain.ai.ki_search_engine import (
    build_live_track_documents,
    parse_search_intent,
    rank_and_filter_documents,
)
from musicchain.ai.llm_provider import (
    get_gemini_provider_status,
    polish_with_optional_gemini,
)

__all__ = [
    "answer_kai_query",
    "build_creator_track_coach",
    "build_harmonic_dj_queue",
    "build_live_track_documents",
    "classify_kai_intent",
    "get_gemini_provider_status",
    "parse_search_intent",
    "polish_with_optional_gemini",
    "rank_and_filter_documents",
]
