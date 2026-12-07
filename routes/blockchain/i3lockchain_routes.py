"""I3lockchain unified block explorer view + mobile JSON API."""

import json
import logging
import traceback
from datetime import datetime

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import login_required

from routes.blockchain.i3lockchain_builder import build_i3lockchain_context

logger = logging.getLogger(__name__)

i3lockchain_bp = Blueprint("i3lockchain", __name__)


def _iso_timestamp(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value or "")


def _serialize_tx(tx):
    if isinstance(tx, dict):
        from_user = tx.get("from_user")
        to_user = tx.get("to_user")
        data = tx.get("data")
        if isinstance(data, (dict, list)):
            data = json.dumps(data, ensure_ascii=False)
        return {
            "tx_type": str(tx.get("tx_type", "")),
            "amount": str(tx.get("amount", "")),
            "from_user": getattr(from_user, "username", None) or str(from_user or ""),
            "to_user": getattr(to_user, "username", None) or str(to_user or ""),
            "note": str(tx.get("note", "") or ""),
            "data": data if data is not None else "",
        }

    from_user = getattr(tx, "from_user", None)
    to_user = getattr(tx, "to_user", None)
    raw_data = getattr(tx, "data", None)
    if isinstance(raw_data, (dict, list)):
        raw_data = json.dumps(raw_data, ensure_ascii=False)

    return {
        "tx_type": str(getattr(tx, "tx_type", "") or ""),
        "amount": str(getattr(tx, "amount", "") or ""),
        "from_user": getattr(from_user, "username", None) or str(from_user or ""),
        "to_user": getattr(to_user, "username", None) or str(to_user or ""),
        "note": str(getattr(tx, "note", "") or ""),
        "data": raw_data if raw_data is not None else "",
    }


def _serialize_subblock(sb):
    if isinstance(sb, dict):
        return {
            "id": sb.get("id"),
            "mc_used": float(sb.get("mc_used", 0) or 0),
            "fuel_used": float(sb.get("fuel_used", 0) or 0),
            "gas_used": float(sb.get("gas_used", 0) or 0),
        }
    return {
        "id": getattr(sb, "id", None),
        "mc_used": float(getattr(sb, "mc_used", 0) or 0),
        "fuel_used": float(getattr(sb, "fuel_used", 0) or 0),
        "gas_used": float(getattr(sb, "gas_used", 0) or 0),
    }


def _serialize_genesis_map(context):
    genesis = {}
    for key in ("genesis_block", "genesis_pentablock", "genesis_itcblock"):
        raw = context.get(key)
        if raw:
            genesis[key] = serialize_i3_block_for_api(raw)
    return genesis


def _blocks_for_mobile_api(context):
    """Paginated queue blocks plus genesis pinned at top (genesis asc, queue desc)."""
    paginated = [
        serialize_i3_block_for_api(b) for b in (context.get("unified_blocks") or [])
    ]
    genesis_map = _serialize_genesis_map(context)
    genesis_blocks = sorted(
        genesis_map.values(),
        key=lambda b: (b.get("index") is None, b.get("index", 0)),
    )

    seen_indexes = {b.get("index") for b in genesis_blocks}
    queue_blocks = [
        b for b in paginated if b.get("index") not in seen_indexes
    ]
    queue_blocks.sort(key=lambda b: (b.get("index") is None, b.get("index", 0)), reverse=True)

    merged = genesis_blocks + queue_blocks
    return merged, genesis_map


def serialize_i3_block_for_api(block):
    txs = [_serialize_tx(tx) for tx in (block.get("transactions_rel") or [])]
    subblocks = [_serialize_subblock(sb) for sb in (block.get("subblocks") or [])]

    return {
        "index": block.get("index"),
        "block_type": block.get("block_type"),
        "hash": block.get("hash"),
        "timestamp": _iso_timestamp(block.get("timestamp")),
        "nonce": block.get("nonce"),
        "previous_hash": block.get("previous_hash"),
        "transactions": txs,
        "transactions_count": len(txs),
        "subblocks": subblocks,
        "subblocks_count": len(subblocks),
        "interaction_type": block.get("interaction_type", ""),
        "username": block.get("username", ""),
        "user_id": block.get("user_id", ""),
        "track_id": block.get("track_id", ""),
        "is_phantom": bool(block.get("is_phantom", False)),
        "action_type": block.get("action_type"),
    }


@i3lockchain_bp.route("/I3lockchain", endpoint="I3lockchain_view")
@i3lockchain_bp.route("/I3lockchain/<int:page>", endpoint="I3lockchain_view")
@login_required
def I3lockchain_view(page=1):
    try:
        from routes.helpers.pentablock_tx_display import (
            build_live_session_summary_block_display,
            build_pentablock_tx_display,
        )

        search_query = (request.args.get("q") or "").strip()
        context = build_i3lockchain_context(page=page, search_query=search_query)
        context.setdefault("pentablock_tx_display", build_pentablock_tx_display)
        context.setdefault(
            "live_session_summary_block_display",
            build_live_session_summary_block_display,
        )
        return render_template("I3lockchain_view.html", **context)
    except Exception:
        logger.exception("I3lockchain_view failed (page=%s)", page)
        if current_app.debug:
            return f"<pre>{traceback.format_exc()}</pre>", 500
        try:
            return render_template("500.html"), 500
        except Exception:
            logger.exception("I3lockchain_view 500 template failed")
            return "Internal Server Error", 500


@i3lockchain_bp.route("/api/i3lockchain/blocks", methods=["GET"])
def api_i3lockchain_blocks():
    """Paginated unified I3lockchain blocks for mobile (excludes track/user chain blocks)."""
    try:
        page = max(1, request.args.get("page", 1, type=int))
        per_page = min(max(1, request.args.get("per_page", 50, type=int)), 100)

        search_query = (request.args.get("q") or "").strip()
        context = build_i3lockchain_context(
            page=page,
            blocks_per_page=per_page,
            search_query=search_query,
        )
        blocks, genesis = _blocks_for_mobile_api(context)

        return jsonify({
            "success": True,
            "blocks": blocks,
            "genesis": genesis,
            "overview": {
                "musicchain_balance_itc": str(context.get("musicchain_balance_itc", 0)),
                "total_itcs": str(context.get("total_itcs", 0)),
                "total_itcs_display": context.get("total_itcs_display", ""),
            },
            "pagination": {
                "current_page": context.get("current_page", page),
                "total_pages": context.get("total_pages", 1),
                "total_blocks": context.get("total_blocks", len(blocks)),
                "blocks_per_page": context.get("blocks_per_page", per_page),
                "has_prev": context.get("has_prev", False),
                "has_next": context.get("has_next", False),
                "q": context.get("search_query", ""),
            },
        })
    except Exception as exc:
        logger.exception("api_i3lockchain_blocks failed")
        return jsonify({"success": False, "error": str(exc)}), 500
