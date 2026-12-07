"""
EligibilityEngine — single policy surface for TrustBlock-derived permissions.

Upload and future gates (livestream, monetization) should call evaluate()
instead of scattering threshold checks.
"""

from __future__ import annotations

from typing import Any, Dict

from musicchain.core.trust_block_engine import (
    EligibilityResult,
    append_trust_block,
    evaluate_eligibility,
    trust_ledger_summary,
    verify_trust_chain,
)


def evaluate(user, **kwargs) -> Dict[str, Any]:
    """Public API matching the product brief: EligibilityEngine.evaluate(user)."""
    result: EligibilityResult = evaluate_eligibility(user, **kwargs)
    return result.to_dict()


def evaluate_result(user, **kwargs) -> EligibilityResult:
    return evaluate_eligibility(user, **kwargs)


def assert_can_upload(user) -> EligibilityResult:
    """Raise PermissionError when Level 0 (Observer)."""
    result = evaluate_eligibility(user)
    if not result.can_upload:
        raise PermissionError(result.reason)
    return result


def assert_can_livestream(user) -> EligibilityResult:
    """Raise PermissionError when below Trusted Artist (Level 3)."""
    result = evaluate_eligibility(user)
    if not result.livestream:
        raise PermissionError(
            f"Livestream requires Trusted Artist (Level 3+). "
            f"Current: {result.level_label} ({result.trust_score:.1f}/100)."
        )
    return result


def assert_can_monetize(user) -> EligibilityResult:
    """Raise PermissionError when below Trusted Artist (Level 3)."""
    result = evaluate_eligibility(user)
    if not result.monetization:
        raise PermissionError(
            f"Monetization requires Trusted Artist (Level 3+). "
            f"Current: {result.level_label} ({result.trust_score:.1f}/100)."
        )
    return result


def assert_can_collab(user) -> EligibilityResult:
    """Remix / collab requests — Level 3+."""
    return assert_can_monetize(user)


def assert_core_creator(user) -> EligibilityResult:
    """Governance / verified badge — Level 4."""
    result = evaluate_eligibility(user)
    if not result.verified_badge and result.level < 4:
        raise PermissionError(
            f"Core Creator (Level 4) required. "
            f"Current: {result.level_label} ({result.trust_score:.1f}/100)."
        )
    return result


__all__ = [
    "EligibilityResult",
    "append_trust_block",
    "assert_can_collab",
    "assert_can_livestream",
    "assert_can_monetize",
    "assert_can_upload",
    "assert_core_creator",
    "evaluate",
    "evaluate_result",
    "trust_ledger_summary",
    "verify_trust_chain",
]
