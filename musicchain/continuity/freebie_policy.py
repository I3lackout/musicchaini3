"""Signup freebie packs — legacy beta vs new era (post junk-cleanup)."""

from __future__ import annotations

from datetime import timedelta

# Beta-era first freebie (for decomposing pre-reset vault snapshots).
LEGACY_FIRST_FREEBIE: dict[str, float | int] = {
    "mccc": 1.03,
    "fuel": 13.0,
    "gas": 13.0,
    "pinteractions": 130,
    "tinteractions": 130,
}

# New era freebie stacked on restore + fresh signups (Epoch 2).
NEW_ERA_FREEBIE: dict[str, float | int] = {
    "mccc": 3.1333,
    "fuel": 15.0,
    "gas": 31.0,
    "pinteractions": 130,
    "tinteractions": 130,
}

CONTINUITY_INVITE_WINDOW = timedelta(hours=72)

# Bump when deploy verification must confirm server code (not just static JS).
CONTINUITY_BUILD = "20260709a"


def signup_freebie_for_display(
    pack: dict[str, float | int] | None = None,
) -> dict[str, float | int]:
    """Canonical signup pack for marketing copy (frontpage, attention, etc.)."""
    return dict(pack or NEW_ERA_FREEBIE)
