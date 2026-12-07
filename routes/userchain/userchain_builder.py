"""Build User-Chain explorer context (third chain — separate from I3lockchain & Track-Blockchain)."""
import json
import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_

from extensions import db
from datetime_utils import utc_now_naive
from dateutil.parser import parse as parse_dt
from blockchain_models import User, BlockModel
from blockchain_models_onchain import UserActiveChainBlock, UserPassiveChainBlock
from hybrid_bridge_models import IX3ChunkTracker

logger = logging.getLogger(__name__)

BLOCKS_PER_PAGE = 50


def empty_userchain_context(page_error: str | None = None, user_id=None):
    """Minimal context when the full builder fails — avoids nested 500s."""
    return {
        "title": "MusicChain - 👤🔗 User-Chain 👤🔗",
        "unified_blocks": [],
        "total_active": 0,
        "total_passive": 0,
        "total_blocks": 0,
        "current_page": 1,
        "total_pages": 1,
        "blocks_per_page": BLOCKS_PER_PAGE,
        "has_prev": False,
        "has_next": False,
        "network_totals": {"mccc": "0", "fuel": "0", "gas": "0", "events": 0},
        "chunk_progress": {"activist": [], "artist": []},
        "filter_user": None,
        "filter_user_id": user_id,
        "trust_profile": None,
        "trust_build_error": None,
        "trust_ledger": None,
        "page_error": page_error,
    }


USER_CHAIN_BLOCK_TYPES = frozenset({
    "user-active-chain",
    "user-passive-chain",
    "userblock",
    "user_active_chain",
    "user_passive_chain",
})


def _is_user_chain_block_type(block_type) -> bool:
    """User-Chain blocks belong on /userchain — not I3lockchain."""
    bt = (block_type or "").strip().lower()
    if not bt:
        return False
    if bt == "userblock":
        return True
    if bt in USER_CHAIN_BLOCK_TYPES:
        return True
    if bt.startswith("user_"):
        return True
    if bt.startswith("user-"):
        return True
    return False


def _blockmodel_not_user_chain_filter():
    """SQLAlchemy filter: exclude BlockModel rows mirrored from User-Chain."""
    normalized = func.lower(func.coalesce(BlockModel.block_type, ""))
    return ~or_(
        normalized == "userblock",
        normalized.like("user_%"),
        normalized.like("user-%"),
    )


def _safe_timestamp(ts):
    if isinstance(ts, datetime):
        return ts
    try:
        return parse_dt(ts)
    except Exception:
        return utc_now_naive()


def _format_decimal(value):
    if value is None:
        return "0"
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _load_user_label(user_id):
    if not user_id:
        return None, str(user_id or "—")
    try:
        user = db.session.get(User, user_id)
        if user:
            return user, user.username
    except Exception as exc:
        logger.warning("User-Chain: could not load user %s: %s", user_id, exc)
        try:
            db.session.rollback()
        except Exception:
            pass
    return None, str(user_id)


def _wrap_user_chain_block(block, chain_role, block_type):
    user, username = _load_user_label(block.user_id)
    event_types = block.event_types or {}
    if isinstance(event_types, str):
        try:
            event_types = json.loads(event_types)
        except Exception:
            event_types = {}

    return {
        "id": block.id,
        "block_index": block.block_index,
        "index": block.block_index,
        "block_type": block_type,
        "chain_role": chain_role,
        "hash": block.block_hash or f"{block_type}_{block.id}",
        "block_hash": block.block_hash,
        "previous_hash": block.previous_hash or "-",
        "timestamp": block.created_at or utc_now_naive(),
        "user_id": block.user_id,
        "username": username,
        "event_count": block.event_count or 0,
        "totals_mccc": _format_decimal(block.totals_mccc),
        "totals_fuel": _format_decimal(block.totals_fuel),
        "totals_gas": _format_decimal(block.totals_gas),
        "event_types": event_types,
        "chunk_record_id": block.chunk_record_id,
        "proof_ref": block.proof_ref,
    }


def _fetch_chunk_progress():
    """Per-role chunk tracker progress for the dashboard header."""
    progress = {"activist": [], "artist": []}
    try:
        trackers = (
            IX3ChunkTracker.query
            .filter(IX3ChunkTracker.role.in_(("activist", "artist")))
            .order_by(IX3ChunkTracker.updated_at.desc())
            .limit(20)
            .all()
        )
        for tracker in trackers:
            _, username = _load_user_label(tracker.user_id)
            entry = {
                "user_id": tracker.user_id,
                "username": username if username != str(tracker.user_id) else None,
                "role": tracker.role,
                "current_count": tracker.current_count or 0,
                "chunks_completed": tracker.chunks_completed or 0,
                "totals_mccc": _format_decimal(tracker.totals_mccc),
                "totals_fuel": _format_decimal(tracker.totals_fuel),
                "totals_gas": _format_decimal(tracker.totals_gas),
                "event_types": tracker.event_types or {},
            }
            if tracker.role == "activist":
                progress["activist"].append(entry)
            elif tracker.role == "artist":
                progress["artist"].append(entry)
    except Exception as exc:
        logger.warning("Could not load chunk progress: %s", exc)
    return progress


def build_userchain_context(page=1, user_id=None):
    """Assemble paginated User-Chain explorer data."""
    title = "MusicChain - 👤🔗 User-Chain 👤🔗"
    page_error = None

    try:
        active_blocks = (
            UserActiveChainBlock.query
            .filter_by(user_id=user_id) if user_id
            else UserActiveChainBlock.query
        )
        passive_blocks = (
            UserPassiveChainBlock.query
            .filter_by(user_id=user_id) if user_id
            else UserPassiveChainBlock.query
        )

        active_rows = active_blocks.order_by(UserActiveChainBlock.created_at.asc()).all()
        passive_rows = passive_blocks.order_by(UserPassiveChainBlock.created_at.asc()).all()
    except Exception as exc:
        logger.exception("User-Chain block query failed")
        try:
            db.session.rollback()
        except Exception:
            pass
        active_rows = []
        passive_rows = []
        page_error = f"Could not load User-Chain blocks: {exc}"

    unified = []
    for block in active_rows:
        unified.append(_wrap_user_chain_block(block, "active", "user-active-chain"))
    for block in passive_rows:
        unified.append(_wrap_user_chain_block(block, "passive", "user-passive-chain"))

    unified.sort(key=lambda b: _safe_timestamp(b["timestamp"]), reverse=True)

    total_active = len(active_rows)
    total_passive = len(passive_rows)
    total_blocks = len(unified)
    total_pages = max(1, (total_blocks + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE)

    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * BLOCKS_PER_PAGE
    paginated = unified[start_idx : start_idx + BLOCKS_PER_PAGE]

    totals = {
        "mccc": sum(Decimal(b["totals_mccc"] or 0) for b in unified),
        "fuel": sum(Decimal(b["totals_fuel"] or 0) for b in unified),
        "gas": sum(Decimal(b["totals_gas"] or 0) for b in unified),
        "events": sum(b["event_count"] or 0 for b in unified),
    }

    filter_user = None
    if user_id:
        try:
            filter_user = db.session.get(User, user_id)
        except Exception as exc:
            logger.warning("User-Chain filter user load failed: %s", exc)
            try:
                db.session.rollback()
            except Exception:
                pass
            page_error = page_error or f"Could not load user profile: {exc}"

    trust_profile = None
    trust_build_error = None
    trust_ledger = None
    if user_id:
        try:
            from musicchain.core.user_trust_ledger import (
                build_user_trust_profile,
                ensure_user_trust_ledger_table,
            )

            ensure_user_trust_ledger_table(db.session)
            trust_profile = build_user_trust_profile(db.session, int(user_id), persist=True)
            if trust_profile.get("error"):
                trust_build_error = trust_profile.get("error")
                trust_profile = None
            else:
                db.session.commit()
        except Exception as exc:
            trust_build_error = str(exc)
            logger.warning("TrustLedger profile skipped for user %s: %s", user_id, exc)
            try:
                db.session.rollback()
            except Exception:
                pass

        try:
            from musicchain.core.trust_block_engine import trust_ledger_summary

            target = filter_user or db.session.get(User, int(user_id))
            if target:
                trust_ledger = trust_ledger_summary(target)
        except Exception as exc:
            logger.debug("protocol Trust Ledger skipped for user %s: %s", user_id, exc)

    return {
        "title": title,
        "unified_blocks": paginated,
        "total_active": total_active,
        "total_passive": total_passive,
        "total_blocks": total_blocks,
        "current_page": page,
        "total_pages": total_pages,
        "blocks_per_page": BLOCKS_PER_PAGE,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "network_totals": {
            "mccc": _format_decimal(totals["mccc"]),
            "fuel": _format_decimal(totals["fuel"]),
            "gas": _format_decimal(totals["gas"]),
            "events": totals["events"],
        },
        "chunk_progress": _fetch_chunk_progress(),
        "filter_user": filter_user,
        "filter_user_id": user_id,
        "trust_profile": trust_profile,
        "trust_build_error": trust_build_error,
        "trust_ledger": trust_ledger,
        "page_error": page_error,
    }
