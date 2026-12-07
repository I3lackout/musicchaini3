"""Content Moderation, User Blocking & Reporting (Google Play UGC & Safety Compliance)."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Iterable

from sqlalchemy import UniqueConstraint

from extensions import db

REPORT_CATEGORIES = (
    "nudity_sexual",
    "graphic_violence",
    "harassment_hate",
    "drugs_weapons",
    "spam_scam",
    "copyright",
    "other",
)

REPORT_TARGET_TYPES = (
    "user",
    "track",
    "comment",
    "live_session",
    "chat_message",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserBlock(db.Model):
    """Stores user-to-user blocks so blocked users' content is hidden."""

    __tablename__ = "user_blocks"
    __table_args__ = (
        UniqueConstraint("blocker_user_id", "blocked_user_id", name="uq_user_block_pair"),
    )

    id = db.Column(db.Integer, primary_key=True)
    blocker_user_id = db.Column(db.Integer, nullable=False, index=True)
    blocked_user_id = db.Column(db.Integer, nullable=False, index=True)
    reason = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)


class ContentReport(db.Model):
    """Stores user reports against users, tracks, comments, live sessions, or chat messages."""

    __tablename__ = "content_reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_user_id = db.Column(db.Integer, nullable=False, index=True)
    target_type = db.Column(db.String(32), nullable=False, index=True)
    target_id = db.Column(db.Integer, nullable=False, index=True)
    target_user_id = db.Column(db.Integer, nullable=True, index=True)
    category = db.Column(db.String(32), nullable=False, index=True)
    details = db.Column(db.String(500), nullable=False, default="")
    status = db.Column(db.String(32), nullable=False, default="open", index=True)
    reviewed_by_user_id = db.Column(db.Integer, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow, index=True)


_PROHIBITED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "nudity_sexual",
        re.compile(
            r"\b(porn(?:ography)?|xxx|nsfw|nude(?:s|ity)?|hentai|onlyfans|sex\s*tape|hardcore\s*sex|child\s*porn|csam)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "graphic_violence",
        re.compile(
            r"\b(gore|behead(?:ing)?|snuff\s*film|mass\s*shooting|kill\s*yourself|kys|suicide\s*pact|bomb\s*making)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "harassment_hate",
        re.compile(
            r"\b(nigger|faggot|kike|heil\s*hitler|white\s*supremacy|lynch\s*mob)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "drugs_weapons",
        re.compile(
            r"\b(buy\s+(?:cocaine|heroin|meth|fentanyl|lsd|mdma)|sell\s+(?:cocaine|heroin|meth|fentanyl|guns?|firearms?))\b",
            re.IGNORECASE,
        ),
    ),
)


def check_text_safety(text: str | None, *, context: str = "general") -> tuple[bool, list[str]]:
    """Return (is_safe, matched_categories) for upload metadata, comments, or live chat."""
    raw = (text or "").strip()
    if not raw:
        return True, []
    matched: list[str] = []
    for category, pattern in _PROHIBITED_PATTERNS:
        if pattern.search(raw):
            matched.append(category)
    return len(matched) == 0, matched


def validate_upload_policy(
    *,
    title: str | None = "",
    description: str | None = "",
    tags: str | None = "",
    lyrics: str | None = "",
    filename: str | None = "",
    require_attestation: bool = False,
    policy_accepted: bool = True,
) -> tuple[bool, str | None]:
    """Validate upload metadata and optional user content-policy attestation."""
    if require_attestation and not policy_accepted:
        return False, "Please confirm that your upload complies with our Content & Safety Policy (no nudity, graphic violence, hate speech, or illegal content)."

    combined = " ".join(part for part in (title, description, tags, lyrics, filename) if part)
    is_safe, categories = check_text_safety(combined, context="upload")
    if not is_safe:
        cats = ", ".join(categories)
        return False, f"Upload blocked by Content Safety Policy ({cats}). Nudity, graphic violence, hate speech, and illegal goods are not permitted."
    return True, None


def get_blocked_user_ids(session, user_id: int | None) -> set[int]:
    """Return all user IDs blocked by `user_id`."""
    if not user_id:
        return set()
    try:
        rows = (
            session.query(UserBlock.blocked_user_id)
            .filter(UserBlock.blocker_user_id == int(user_id))
            .all()
        )
        return {int(r[0]) for r in rows}
    except Exception:
        return set()


def block_user(session, *, blocker_user_id: int, blocked_user_id: int, reason: str = "") -> tuple[bool, str]:
    """Idempotently block `blocked_user_id` for `blocker_user_id`."""
    if int(blocker_user_id) == int(blocked_user_id):
        return False, "You cannot block yourself."
    existing = (
        session.query(UserBlock)
        .filter_by(blocker_user_id=int(blocker_user_id), blocked_user_id=int(blocked_user_id))
        .first()
    )
    if existing:
        return True, "User is already blocked."
    session.add(
        UserBlock(
            blocker_user_id=int(blocker_user_id),
            blocked_user_id=int(blocked_user_id),
            reason=(reason or "")[:255],
        )
    )
    session.flush()
    return True, "User blocked."


def unblock_user(session, *, blocker_user_id: int, blocked_user_id: int) -> tuple[bool, str]:
    """Remove block on `blocked_user_id` for `blocker_user_id`."""
    existing = (
        session.query(UserBlock)
        .filter_by(blocker_user_id=int(blocker_user_id), blocked_user_id=int(blocked_user_id))
        .first()
    )
    if not existing:
        return True, "User was not blocked."
    session.delete(existing)
    session.flush()
    return True, "User unblocked."


def submit_content_report(
    session,
    *,
    reporter_user_id: int,
    target_type: str,
    target_id: int,
    target_user_id: int | None = None,
    category: str = "other",
    details: str = "",
) -> tuple[bool, dict]:
    """Submit a content or user report (prevents duplicate open reports per reporter+target)."""
    norm_type = (target_type or "").strip().lower()
    if norm_type not in REPORT_TARGET_TYPES:
        return False, {"error": f"Invalid target_type. Allowed: {', '.join(REPORT_TARGET_TYPES)}"}

    norm_cat = (category or "other").strip().lower()
    if norm_cat not in REPORT_CATEGORIES:
        return False, {"error": f"Invalid category. Allowed: {', '.join(REPORT_CATEGORIES)}"}

    existing = (
        session.query(ContentReport)
        .filter_by(
            reporter_user_id=int(reporter_user_id),
            target_type=norm_type,
            target_id=int(target_id),
            status="open",
        )
        .first()
    )
    if existing:
        return True, {"report_id": int(existing.id), "duplicate": True, "status": existing.status}

    row = ContentReport(
        reporter_user_id=int(reporter_user_id),
        target_type=norm_type,
        target_id=int(target_id),
        target_user_id=int(target_user_id) if target_user_id is not None else None,
        category=norm_cat,
        details=(details or "").strip()[:500],
        status="open",
    )
    session.add(row)
    session.flush()
    return True, {"report_id": int(row.id), "duplicate": False, "status": row.status}


def filter_items_excluding_blocked(items: Iterable[dict], blocked_ids: set[int], *, user_key: str = "user_id") -> list[dict]:
    """Filter serialized dict items whose `user_key` is in `blocked_ids`."""
    if not blocked_ids:
        return list(items)
    return [item for item in items if int(item.get(user_key) or 0) not in blocked_ids]
