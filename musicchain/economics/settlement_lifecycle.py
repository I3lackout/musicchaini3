"""Settlement epoch lifecycle state machine."""

from __future__ import annotations

CREATED = "created"
SEALED = "sealed"
READY_FOR_ANCHOR = "ready_for_anchor"
ANCHORING = "anchoring"
ANCHORED = "anchored"
FAILED = "failed"
LOCAL_ONLY = "local_only"

VALID_STATES = frozenset({
    CREATED,
    SEALED,
    READY_FOR_ANCHOR,
    ANCHORING,
    ANCHORED,
    FAILED,
    LOCAL_ONLY,
})

TRANSITIONS: dict[str, frozenset[str]] = {
    CREATED: frozenset({SEALED}),
    SEALED: frozenset({READY_FOR_ANCHOR}),
    READY_FOR_ANCHOR: frozenset({ANCHORING, LOCAL_ONLY}),
    ANCHORING: frozenset({ANCHORED, FAILED, LOCAL_ONLY}),
    FAILED: frozenset({READY_FOR_ANCHOR, ANCHORING}),
    LOCAL_ONLY: frozenset({READY_FOR_ANCHOR, ANCHORING}),
    ANCHORED: frozenset(),
}

LEGACY_ANCHOR_MAP = {
    "pending": READY_FOR_ANCHOR,
    "anchored": ANCHORED,
    "failed": FAILED,
    "local_only": LOCAL_ONLY,
}

DISPLAY_LABELS = {
    CREATED: "Created",
    SEALED: "Sealed",
    READY_FOR_ANCHOR: "Ready for Ethereum anchor",
    ANCHORING: "Anchoring on Ethereum…",
    ANCHORED: "Ethereum: Anchored ✔",
    FAILED: "Ethereum: Failed — retry available",
    LOCAL_ONLY: "Ethereum: Local witness (RPC not configured)",
}


def normalize_lifecycle_state(value: str | None, anchor_status: str | None = None) -> str:
    raw = (value or "").strip().lower()
    if raw in VALID_STATES:
        return raw
    legacy = (anchor_status or raw or "").strip().lower()
    return LEGACY_ANCHOR_MAP.get(legacy, READY_FOR_ANCHOR)


def can_transition(current: str, target: str) -> bool:
    current = normalize_lifecycle_state(current)
    target = normalize_lifecycle_state(target)
    if current == target:
        return True
    return target in TRANSITIONS.get(current, frozenset())


def transition(current: str, target: str) -> str:
    current = normalize_lifecycle_state(current)
    target = normalize_lifecycle_state(target)
    if not can_transition(current, target):
        raise ValueError(f"Invalid settlement transition {current} -> {target}")
    return target


def display_label(state: str | None, anchor_status: str | None = None) -> str:
    return DISPLAY_LABELS.get(normalize_lifecycle_state(state, anchor_status), "Unknown")
