"""Live watch + SIA aggregation for MusicChain pages."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import text

from routes.helpers.helpers_complete import format_signed
from routes.tier.tier_functions import calculate_resource_gain, resolve_tier, split_mults

try:
    from routes.constants.constants import IRON_TIER_STUB, STREAM_INTERACTION_TOKENS
except ImportError:
    from routes.constants.constants import IRON_TIER_STUB, STREAM_INTERACTION_TOKENS


def _db():
    from extensions import db

    return db


def _user_model():
    from blockchain_models import User

    return User


def _parse_metadata(metadata_json):
    if not metadata_json:
        return {}
    if isinstance(metadata_json, dict):
        return metadata_json
    try:
        return json.loads(metadata_json) or {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _tx_event_payload(raw):
    """Unwrap live-session tx JSON — fields live in nested ``data`` on chain rows."""
    root = _parse_metadata(raw)
    if not isinstance(root, dict):
        return {}
    nested = root.get("data")
    if isinstance(nested, dict):
        merged = dict(nested)
        for key in (
            "session_id",
            "session_title",
            "watch_time_seconds",
            "viewer_id",
            "host_id",
            "viewer_username",
            "host_username",
            "interaction",
            "points",
            "sia_points",
            "multiplier",
            "label",
            "icon",
        ):
            if merged.get(key) in (None, "") and root.get(key) not in (None, ""):
                merged[key] = root.get(key)
        return merged
    return root


def _coerce_timestamp(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def _iter_block_transactions(raw):
    parsed = _parse_metadata(raw)
    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, dict):
                yield item
    elif isinstance(parsed, dict):
        if parsed.get("tx_type"):
            yield parsed
        for item in parsed.get("transactions") or []:
            if isinstance(item, dict):
                yield item


def _invert_tier(value: float, token: str, mults: dict) -> float:
    if token == "mccc":
        mult = mults.get("mccc_gain") or 1.0
    elif token == "fuel":
        mult = mults.get("fuel_gain") if value >= 0 else mults.get("fuel_cost")
        mult = mult or 1.0
    elif token == "gas":
        mult = mults.get("gas_gain") if value >= 0 else mults.get("gas_cost")
        mult = mult or 1.0
    else:
        mult = 1.0
    if mult == 0:
        mult = 1.0
    return value / mult


def _matches_search(search_query: str, *values) -> bool:
    if not search_query:
        return True
    needle = search_query.lower()
    return any(needle in str(value or "").lower() for value in values)


def _load_sessions_map(session_ids):
    if not session_ids:
        return {}
    from blockchain_models import LiveSession

    return {
        session.id: session
        for session in LiveSession.query.filter(LiveSession.id.in_(session_ids)).all()
    }


def _load_users_map(user_ids):
    if not user_ids:
        return {}
    return {
        user.id: user
        for user in _user_model().query.filter(_user_model().id.in_(user_ids)).all()
    }


def _aggregate_watchtime_from_tx(
    tx_type,
    user_id,
    timestamp,
    payload,
    *,
    tx_id=None,
    aggregates,
    session_ids,
    user_ids,
):
    session_id = payload.get("session_id")
    viewer_id = user_id or payload.get("viewer_id")
    try:
        session_id = int(session_id)
        viewer_id = int(viewer_id)
    except (TypeError, ValueError):
        return
    if not session_id or not viewer_id:
        return
    if "watchtime_viewer" not in str(tx_type or "").lower():
        return

    seconds = float(payload.get("watch_time_seconds") or 0.0)
    if seconds <= 0:
        return

    session_ids.add(session_id)
    user_ids.add(viewer_id)
    key = (session_id, viewer_id)
    entry = aggregates.setdefault(
        key,
        {
            "view_id": f"tx-{tx_id}" if tx_id is not None else f"blk-{session_id}-{viewer_id}",
            "session_id": session_id,
            "viewer_id": viewer_id,
            "seconds_viewed": 0.0,
            "last_watched_at": _coerce_timestamp(timestamp),
            "session_title": payload.get("session_title"),
        },
    )
    entry["seconds_viewed"] += seconds
    tx_ts = _coerce_timestamp(timestamp)
    if tx_ts and (
        not entry["last_watched_at"] or tx_ts > entry["last_watched_at"]
    ):
        entry["last_watched_at"] = tx_ts


def _fetch_blockchain_watch_entries(search_query: str, limit: int = 500):
    """Aggregate viewer watchtime from transactions and watchtime blocks."""
    from blockchain_models import BlockModel, TransactionModel
    from sqlalchemy import or_

    aggregates = {}
    session_ids = set()
    user_ids = set()

    txs = (
        _db()
        .session.query(TransactionModel)
        .filter(TransactionModel.tx_type.like("live_session_watchtime_viewer%"))
        .order_by(TransactionModel.timestamp.desc())
        .limit(max(limit * 4, 500))
        .all()
    )
    for tx in txs:
        payload = _tx_event_payload(tx.data)
        _aggregate_watchtime_from_tx(
            tx.tx_type,
            tx.user_id,
            tx.timestamp,
            payload,
            tx_id=tx.id,
            aggregates=aggregates,
            session_ids=session_ids,
            user_ids=user_ids,
        )

    blocks = (
        _db()
        .session.query(BlockModel)
        .filter(
            or_(
                BlockModel.block_type == "watchtime",
                BlockModel.block_type == "LIVE_SESSION_WATCHTIME",
            )
        )
        .order_by(BlockModel.timestamp.desc())
        .limit(max(limit * 2, 200))
        .all()
    )
    for block in blocks:
        for tx_data in _iter_block_transactions(block.data):
            payload = _tx_event_payload(tx_data)
            _aggregate_watchtime_from_tx(
                tx_data.get("tx_type"),
                tx_data.get("user_id"),
                tx_data.get("timestamp") or block.timestamp,
                payload,
                tx_id=block.id,
                aggregates=aggregates,
                session_ids=session_ids,
                user_ids=user_ids,
            )

    sessions = _load_sessions_map(session_ids)
    users = _load_users_map(user_ids | {s.host_id for s in sessions.values() if s.host_id})

    rows = []
    for (session_id, viewer_id), entry in aggregates.items():
        session = sessions.get(session_id)
        if not session:
            continue
        host_id = session.host_id
        host_user = users.get(host_id)
        viewer_user = users.get(viewer_id)
        host_username = host_user.username if host_user else "Unknown"
        viewer_username = viewer_user.username if viewer_user else "Unknown"
        session_title = entry.get("session_title") or session.title

        if not _matches_search(
            search_query,
            viewer_username,
            host_username,
            session_title,
        ):
            continue

        rows.append(
            {
                "view_id": entry["view_id"],
                "session_id": session_id,
                "viewer_id": viewer_id,
                "seconds_viewed": entry["seconds_viewed"],
                "last_watched_at": entry["last_watched_at"],
                "session_title": session_title,
                "session_active": bool(session.is_active),
                "session_viewers": session.viewers_count or 0,
                "session_start": session.start_time,
                "session_end": session.ended_at,
                "viewer_username": viewer_username,
                "host_username": host_username,
                "host_id": host_id,
                "is_host_viewer": viewer_id == host_id,
            }
        )

    rows.sort(
        key=lambda item: (item.get("last_watched_at") or datetime.min, item.get("session_id") or 0),
        reverse=True,
    )
    return rows[:limit]


def _blockchain_sia_action(tx_type: str, payload: dict) -> str:
    action = (payload or {}).get("interaction")
    if action:
        return str(action).lower()
    tx_type = str(tx_type or "").lower()
    prefix = "live_session_sia_viewer_"
    if tx_type.startswith(prefix):
        return tx_type[len(prefix) :] or "love"
    return "love"


def _payload_role_maps(payload: dict, tokens):
    payload = payload or {}
    return (
        {
            token: float(payload.get(f"viewer_{token}") or 0.0)
            for token in tokens
        },
        {
            token: float(payload.get(f"host_{token}") or 0.0)
            for token in tokens
        },
        {
            token: float(payload.get(f"chain_{token}") or 0.0)
            for token in tokens
        },
    )


def _fetch_blockchain_sia_rows(search_query: str, limit: int = 500):
    """Load SIA viewer interactions from blockchain transactions and SIA blocks."""
    from blockchain_models import BlockModel, TransactionModel
    from sqlalchemy import or_

    prepared = []
    session_ids = set()
    user_ids = set()

    txs = (
        _db()
        .session.query(TransactionModel)
        .filter(TransactionModel.tx_type.like("live_session_sia_viewer_%"))
        .order_by(TransactionModel.timestamp.desc())
        .limit(max(limit * 2, 500))
        .all()
    )
    for tx in txs:
        payload = _tx_event_payload(tx.data)
        session_id = payload.get("session_id")
        viewer_id = tx.user_id or payload.get("viewer_id")
        try:
            session_id = int(session_id)
            viewer_id = int(viewer_id)
        except (TypeError, ValueError):
            continue
        if not session_id or not viewer_id:
            continue
        session_ids.add(session_id)
        user_ids.add(viewer_id)
        prepared.append(
            {
                "id": tx.id,
                "session_id": session_id,
                "viewer_id": viewer_id,
                "tx_type": tx.tx_type,
                "timestamp": tx.timestamp,
                "payload": payload,
            }
        )

    blocks = (
        _db()
        .session.query(BlockModel)
        .filter(
            or_(
                BlockModel.block_type == "sia_interaction",
                BlockModel.block_type == "LIVE_SESSION_SIA",
            )
        )
        .order_by(BlockModel.timestamp.desc())
        .limit(max(limit, 200))
        .all()
    )
    for block in blocks:
        for tx_data in _iter_block_transactions(block.data):
            tx_type = str(tx_data.get("tx_type") or "")
            if "sia_viewer" not in tx_type.lower():
                continue
            payload = _tx_event_payload(tx_data)
            session_id = payload.get("session_id")
            viewer_id = tx_data.get("user_id") or payload.get("viewer_id")
            try:
                session_id = int(session_id)
                viewer_id = int(viewer_id)
            except (TypeError, ValueError):
                continue
            if not session_id or not viewer_id:
                continue
            session_ids.add(session_id)
            user_ids.add(viewer_id)
            prepared.append(
                {
                    "id": f"blk-{block.id}-{len(prepared)}",
                    "session_id": session_id,
                    "viewer_id": viewer_id,
                    "tx_type": tx_type,
                    "timestamp": _coerce_timestamp(tx_data.get("timestamp")) or block.timestamp,
                    "payload": payload,
                }
            )

    sessions = _load_sessions_map(session_ids)
    users = _load_users_map(user_ids | {s.host_id for s in sessions.values() if s.host_id})

    rows = []
    for item in prepared:
        session_id = item["session_id"]
        viewer_id = item["viewer_id"]
        payload = item["payload"]
        session = sessions.get(session_id)
        if not session:
            continue
        host_id = session.host_id

        viewer_user = users.get(viewer_id)
        host_user = users.get(host_id)
        viewer_username = viewer_user.username if viewer_user else "Unknown"
        host_username = host_user.username if host_user else "Unknown"
        session_title = payload.get("session_title") or session.title
        action = _blockchain_sia_action(item["tx_type"], payload)

        if not _matches_search(
            search_query,
            viewer_username,
            host_username,
            session_title,
            action,
        ):
            continue

        viewer_map, host_map, chain_map = _payload_role_maps(payload, ("mccc", "fuel", "gas"))
        metadata = {
            "viewer": viewer_map,
            "host": host_map,
            "chain": chain_map,
            "multiplier": payload.get("multiplier", 1),
            "label": payload.get("label"),
            "icon": payload.get("icon"),
        }

        class _Row:
            pass

        row = _Row()
        row.id = item["id"]
        row.session_id = session_id
        row.user_id = viewer_id
        row.action = action
        row.timestamp = item["timestamp"]
        row.mccc_delta = viewer_map["mccc"]
        row.fuel_delta = viewer_map["fuel"]
        row.gas_delta = viewer_map["gas"]
        row.points = float(payload.get("points") or payload.get("sia_points") or 0.0)
        row.metadata_json = metadata
        row.viewer_username = viewer_username
        row.viewer_id = viewer_id
        row.host_username = host_username
        row.host_id = host_id
        row.session_title = session_title
        row.session_active = bool(session.is_active)
        row.session_viewers = session.viewers_count or 0
        rows.append(row)

    rows.sort(
        key=lambda row: getattr(row, "timestamp", None) or datetime.min,
        reverse=True,
    )
    return rows[:limit]


def _merge_sia_rows(db_rows, chain_rows, limit: int = 500):
    """Merge stream_interaction rows with blockchain rows, avoiding duplicates."""
    merged = []
    seen = set()

    def _row_key(row):
        ts = getattr(row, "timestamp", None)
        bucket = ts.strftime("%Y-%m-%d %H:%M") if ts else ""
        return (
            getattr(row, "session_id", None),
            getattr(row, "viewer_id", None) or getattr(row, "user_id", None),
            getattr(row, "action", None),
            bucket,
        )

    for row in list(db_rows) + list(chain_rows):
        key = _row_key(row)
        if key in seen:
            continue
        seen.add(key)
        merged.append(row)

    merged.sort(
        key=lambda row: getattr(row, "timestamp", None) or datetime.min,
        reverse=True,
    )
    return merged[:limit]


def _sia_resource_maps(interaction, metadata, tokens):
    """Resolve viewer/host/chain maps from metadata or interaction columns."""
    if metadata:
        has_role_maps = any(metadata.get(role) for role in ("viewer", "host", "chain"))
        if has_role_maps:
            return (
                {
                    token: float((metadata.get("viewer") or {}).get(token, 0.0) or 0.0)
                    for token in tokens
                },
                {
                    token: float((metadata.get("host") or {}).get(token, 0.0) or 0.0)
                    for token in tokens
                },
                {
                    token: float((metadata.get("chain") or {}).get(token, 0.0) or 0.0)
                    for token in tokens
                },
            )

    action = interaction.action or "love"
    multiplier = int(metadata.get("multiplier", 1) or 1) if metadata else 1
    from routes.helpers.helpers_complete import get_stream_interaction_spec

    spec = get_stream_interaction_spec(action)
    if not spec:
        return (
            {token: 0.0 for token in tokens},
            {token: 0.0 for token in tokens},
            {token: 0.0 for token in tokens},
        )

    viewer_map = {
        "mccc": float(interaction.mccc_delta or 0),
        "fuel": float(interaction.fuel_delta or 0),
        "gas": float(interaction.gas_delta or 0),
    }
    host_map = {
        token: float(spec.get("host", {}).get(token, 0) or 0) * multiplier
        for token in tokens
    }
    chain_map = {
        token: float(spec.get("chain", {}).get(token, 0) or 0) * multiplier
        for token in tokens
    }
    return viewer_map, host_map, chain_map


def build_musicchain_live_watch_state(search_query: str, tokens: tuple[str, ...]):
    """Aggregate live watch from live_session_view and blockchain transactions."""
    watch_roles = ("activist", "artist", "chain")
    resource_tokens = tuple(token for token in tokens if token in ("mccc", "fuel", "gas"))

    sessions_sql = """
    SELECT
        ls.id, ls.title, ls.is_active, ls.viewers_count,
        ls.start_time, ls.ended_at,
        host.username, host.id
    FROM live_session ls
    INNER JOIN user host ON host.id = ls.host_id
    ORDER BY ls.start_time DESC
    LIMIT 100
    """
    if search_query:
        like_pattern = f"%{search_query}%"
        sessions_sql = sessions_sql.replace(
            "ORDER BY ls.start_time DESC",
            (
                f"WHERE host.username LIKE '{like_pattern}' "
                f"OR ls.title LIKE '{like_pattern}' "
                "ORDER BY ls.start_time DESC"
            ),
        )

    session_totals = {}
    for row in _db().session.execute(text(sessions_sql)).fetchall():
        (
            session_id,
            session_title,
            session_active,
            session_viewers,
            session_start,
            session_end,
            host_username,
            host_id,
        ) = row
        session_totals[session_id] = {
            "session_id": session_id,
            "session_title": session_title,
            "host_username": host_username,
            "host_id": host_id,
            "is_active": bool(session_active),
            "viewers_count": session_viewers or 0,
            "total_seconds": 0.0,
            "session_start": session_start,
            "session_end": session_end,
            "last_activity": session_end or session_start,
            "resource_totals": {
                role: {
                    "tier": {token: 0.0 for token in resource_tokens},
                    "base": {token: 0.0 for token in resource_tokens},
                }
                for role in watch_roles
            },
        }

    watch_sql = """
    SELECT
        lsv.id, lsv.session_id, lsv.user_id, lsv.seconds_viewed,
        lsv.created_at, lsv.last_watched_at,
        ls.title as session_title, ls.is_active as session_active,
        ls.viewers_count as session_viewers, ls.start_time as session_start,
        ls.ended_at as session_end,
        viewer.username as viewer_username, viewer.id as viewer_id,
        host.username as host_username, host.id as host_id
    FROM live_session_view lsv
    INNER JOIN live_session ls ON ls.id = lsv.session_id
    INNER JOIN user viewer ON viewer.id = lsv.user_id
    INNER JOIN user host ON host.id = ls.host_id
    WHERE COALESCE(lsv.seconds_viewed, 0) > 0
    """
    if search_query:
        like_pattern = f"%{search_query}%"
        watch_sql += (
            f" AND (viewer.username LIKE '{like_pattern}' "
            f"OR host.username LIKE '{like_pattern}' "
            f"OR ls.title LIKE '{like_pattern}')"
        )
    watch_sql += " ORDER BY lsv.last_watched_at DESC LIMIT 500"

    live_rows = _db().session.execute(text(watch_sql)).fetchall()
    blockchain_rows = _fetch_blockchain_watch_entries(search_query, limit=500)

    watch_entries = {}
    for row in live_rows:
        (
            lsv_id,
            session_id,
            _lsv_user_id,
            lsv_seconds_viewed,
            _lsv_created_at,
            lsv_last_watched_at,
            session_title,
            session_active,
            session_viewers,
            session_start,
            session_end,
            viewer_username,
            viewer_id,
            host_username,
            host_id,
        ) = row
        seconds = float(lsv_seconds_viewed or 0.0)
        if seconds <= 0:
            continue
        key = (session_id, viewer_id)
        watch_entries[key] = {
            "view_id": lsv_id,
            "session_id": session_id,
            "viewer_id": viewer_id,
            "seconds_viewed": seconds,
            "last_watched_at": lsv_last_watched_at,
            "session_title": session_title,
            "session_active": bool(session_active),
            "session_viewers": session_viewers or 0,
            "session_start": session_start,
            "session_end": session_end,
            "viewer_username": viewer_username,
            "host_username": host_username,
            "host_id": host_id,
        }

    for entry in blockchain_rows:
        key = (entry["session_id"], entry["viewer_id"])
        existing = watch_entries.get(key)
        if existing:
            existing["seconds_viewed"] = max(
                float(existing["seconds_viewed"] or 0.0),
                float(entry["seconds_viewed"] or 0.0),
            )
            latest = entry.get("last_watched_at")
            if latest and (
                not existing.get("last_watched_at")
                or latest > existing["last_watched_at"]
            ):
                existing["last_watched_at"] = latest
        else:
            watch_entries[key] = entry

    watch_user_ids = set()
    for entry in watch_entries.values():
        if entry.get("viewer_id"):
            watch_user_ids.add(entry["viewer_id"])
        if entry.get("host_id"):
            watch_user_ids.add(entry["host_id"])

    watch_user_map = {}
    if watch_user_ids:
        watch_user_map = {
            user.id: user
            for user in _user_model().query.filter(_user_model().id.in_(watch_user_ids)).all()
        }

    live_watch_totals = {role: {token: 0.0 for token in resource_tokens} for role in watch_roles}
    live_watch_totals_base = {role: {token: 0.0 for token in resource_tokens} for role in watch_roles}
    live_watch_totals_diff = {role: {token: 0.0 for token in resource_tokens} for role in watch_roles}

    base_per_sec_raw = calculate_resource_gain("SEC", 1.0, IRON_TIER_STUB, IRON_TIER_STUB)
    for role in ("listener", "creator", "chain"):
        for token in resource_tokens:
            base_per_sec_raw[role].setdefault(token, 0.0)
    base_per_sec = {
        "activist": {token: float(base_per_sec_raw["listener"][token]) for token in resource_tokens},
        "artist": {token: float(base_per_sec_raw["creator"][token]) for token in resource_tokens},
        "chain": {token: float(base_per_sec_raw["chain"][token]) for token in resource_tokens},
    }

    live_watch_details = []
    viewers_seen = set()
    total_watch_seconds = 0.0

    for entry in watch_entries.values():
        session_id = entry["session_id"]
        viewer_id = entry["viewer_id"]
        host_id = entry["host_id"]
        session_title = entry["session_title"]
        session_active = entry.get("session_active", False)
        session_viewers = entry.get("session_viewers", 0)
        session_start = entry.get("session_start")
        session_end = entry.get("session_end")
        viewer_username = entry["viewer_username"]
        host_username = entry["host_username"]
        lsv_id = entry.get("view_id")
        lsv_last_watched_at = entry.get("last_watched_at")

        seconds = float(entry.get("seconds_viewed") or 0.0)
        if seconds <= 0:
            continue

        total_watch_seconds += seconds
        viewers_seen.add(viewer_id)

        session_total = session_totals.setdefault(
            session_id,
            {
                "session_id": session_id,
                "session_title": session_title,
                "host_username": host_username,
                "host_id": host_id,
                "is_active": bool(session_active),
                "viewers_count": session_viewers or 0,
                "total_seconds": 0.0,
                "session_start": session_start,
                "session_end": session_end,
                "last_activity": lsv_last_watched_at or session_end or session_start,
                "resource_totals": {
                    role: {
                        "tier": {token: 0.0 for token in resource_tokens},
                        "base": {token: 0.0 for token in resource_tokens},
                    }
                    for role in watch_roles
                },
            },
        )
        session_total["total_seconds"] += seconds
        latest_activity = lsv_last_watched_at or session_end or session_start
        if latest_activity and (
            not session_total.get("last_activity")
            or latest_activity > session_total["last_activity"]
        ):
            session_total["last_activity"] = latest_activity

        session_resources = session_total["resource_totals"]
        viewer_obj = watch_user_map.get(viewer_id)
        host_obj = watch_user_map.get(host_id)

        entry_tier = {role: {token: 0.0 for token in resource_tokens} for role in ("viewer", "host", "chain")}
        entry_base = {role: {token: 0.0 for token in resource_tokens} for role in ("viewer", "host", "chain")}

        tier_rewards = calculate_resource_gain(
            "SEC",
            seconds,
            viewer_obj or IRON_TIER_STUB,
            host_obj or IRON_TIER_STUB,
        )
        for token in resource_tokens:
            viewer_tier = float(tier_rewards["listener"][token])
            host_tier = float(tier_rewards["creator"][token])
            chain_tier = float(tier_rewards["chain"][token])

            viewer_base = base_per_sec["activist"][token] * seconds
            host_base = base_per_sec["artist"][token] * seconds
            chain_base = base_per_sec["chain"][token] * seconds

            entry_tier["viewer"][token] = viewer_tier
            entry_tier["host"][token] = host_tier
            entry_tier["chain"][token] = chain_tier
            entry_base["viewer"][token] = viewer_base
            entry_base["host"][token] = host_base
            entry_base["chain"][token] = chain_base

            live_watch_totals["activist"][token] += viewer_tier
            live_watch_totals_base["activist"][token] += viewer_base
            live_watch_totals_diff["activist"][token] += viewer_tier - viewer_base

            live_watch_totals["artist"][token] += host_tier
            live_watch_totals_base["artist"][token] += host_base
            live_watch_totals_diff["artist"][token] += host_tier - host_base

            live_watch_totals["chain"][token] += chain_tier
            live_watch_totals_base["chain"][token] += chain_base
            live_watch_totals_diff["chain"][token] += chain_tier - chain_base

            session_resources["activist"]["tier"][token] += viewer_tier
            session_resources["activist"]["base"][token] += viewer_base
            session_resources["artist"]["tier"][token] += host_tier
            session_resources["artist"]["base"][token] += host_base
            session_resources["chain"]["tier"][token] += chain_tier
            session_resources["chain"]["base"][token] += chain_base

        entry_rewards = {}
        for role_key in ("viewer", "host", "chain"):
            entry_rewards[role_key] = {
                "tier_fmt": {
                    token: format_signed(entry_tier[role_key][token], precision=10)
                    for token in resource_tokens
                },
                "base_fmt": {
                    token: format_signed(entry_base[role_key][token], precision=10)
                    for token in resource_tokens
                },
                "delta_fmt": {
                    token: format_signed(
                        entry_tier[role_key][token] - entry_base[role_key][token],
                        precision=10,
                    )
                    for token in resource_tokens
                },
            }

        live_watch_details.append(
            {
                "view_id": lsv_id,
                "session_id": session_id,
                "session_title": session_title,
                "host_username": host_username,
                "host_id": host_id,
                "viewer_username": viewer_username,
                "viewer_id": viewer_id,
                "seconds_viewed": seconds,
                "last_watched_at": lsv_last_watched_at,
                "is_active": bool(session_active),
                "rewards": entry_rewards,
            }
        )

    live_watch_details.sort(
        key=lambda entry: (entry.get("last_watched_at") or datetime.min, entry.get("session_id") or 0),
        reverse=True,
    )

    missing_host_ids = {
        int(s["host_id"])
        for s in session_totals.values()
        if s.get("host_id") and int(s["host_id"]) not in watch_user_map
    }
    if missing_host_ids:
        for u in _user_model().query.filter(_user_model().id.in_(missing_host_ids)).all():
            watch_user_map[u.id] = u

    for session_data in session_totals.values():
        host_obj = watch_user_map.get(session_data.get("host_id"))
        last_act = (
            session_data.get("last_activity")
            or session_data.get("session_end")
            or session_data.get("session_start")
        )
        session_data["host_tier"] = resolve_tier(host_obj) if host_obj else "Iron"
        session_data["last_activity_ts"] = (
            int(last_act.timestamp()) if hasattr(last_act, "timestamp") else 0
        )
        resource_totals = session_data.get("resource_totals") or {}
        formatted_roles = {}
        for role in watch_roles:
            role_totals = resource_totals.get(role, {})
            tier_map = role_totals.get("tier", {})
            base_map = role_totals.get("base", {})
            formatted_roles[role] = {
                "tier_fmt": {
                    token: format_signed(tier_map.get(token, 0.0), precision=10)
                    for token in resource_tokens
                },
                "base_fmt": {
                    token: format_signed(base_map.get(token, 0.0), precision=10)
                    for token in resource_tokens
                },
                "delta_fmt": {
                    token: format_signed(
                        tier_map.get(token, 0.0) - base_map.get(token, 0.0),
                        precision=10,
                    )
                    for token in resource_tokens
                },
            }
        session_data["rewards"] = formatted_roles

    live_watch_sessions = sorted(
        session_totals.values(),
        key=lambda item: (
            item.get("last_activity")
            or item.get("session_end")
            or item.get("session_start")
            or datetime.min,
            item.get("session_id") or 0,
        ),
        reverse=True,
    )

    live_watch_totals_formatted = {token: {} for token in tokens}
    live_watch_totals_base_formatted = {token: {} for token in tokens}
    live_watch_totals_diff_formatted = {token: {} for token in tokens}
    for token in resource_tokens:
        for role in watch_roles:
            live_watch_totals_formatted[token][role] = format_signed(
                live_watch_totals[role][token], precision=10
            )
            live_watch_totals_base_formatted[token][role] = format_signed(
                live_watch_totals_base[role][token], precision=10
            )
            live_watch_totals_diff_formatted[token][role] = format_signed(
                live_watch_totals_diff[role][token], precision=10
            )

    average_seconds = total_watch_seconds / len(live_watch_details) if live_watch_details else 0.0
    live_watch_summary = {
        "total_seconds": total_watch_seconds,
        "total_sessions": len(session_totals),
        "unique_viewers": len(viewers_seen),
        "average_seconds": average_seconds,
        "entries_count": len(live_watch_details),
    }

    return {
        "live_watch_details": live_watch_details,
        "live_watch_sessions": live_watch_sessions,
        "live_watch_summary": live_watch_summary,
        "live_watch_totals": live_watch_totals,
        "live_watch_totals_formatted": live_watch_totals_formatted,
        "live_watch_totals_base_formatted": live_watch_totals_base_formatted,
        "live_watch_totals_diff_formatted": live_watch_totals_diff_formatted,
        "watch_user_ids": watch_user_ids | {entry.get("host_id") for entry in watch_entries.values() if entry.get("host_id")},
    }


def _sia_object_from_sql_row(row):
    (
        si_id,
        session_id,
        si_user_id,
        action,
        timestamp,
        mccc_delta,
        fuel_delta,
        gas_delta,
        points,
        metadata_json,
        viewer_username,
        viewer_id,
        host_username,
        host_id,
        session_title,
        session_active,
        session_viewers,
    ) = row

    class _Row:
        pass

    obj = _Row()
    obj.id = si_id
    obj.session_id = session_id
    obj.user_id = si_user_id
    obj.action = action
    obj.timestamp = timestamp
    obj.mccc_delta = mccc_delta
    obj.fuel_delta = fuel_delta
    obj.gas_delta = gas_delta
    obj.points = points
    obj.metadata_json = metadata_json
    obj.viewer_username = viewer_username
    obj.viewer_id = viewer_id
    obj.host_username = host_username
    obj.host_id = host_id
    obj.session_title = session_title
    obj.session_active = session_active
    obj.session_viewers = session_viewers
    return obj


def _fetch_stream_interaction_rows(search_query: str, *, exclude_host_self: bool = True):
    sql = """
    SELECT
        si.id, si.session_id, si.user_id, si.action, si.timestamp,
        si.mccc_delta, si.fuel_delta, si.gas_delta, si.points, si.metadata_json,
        viewer.username as viewer_username, viewer.id as viewer_id,
        host.username as host_username, host.id as host_id,
        ls.title as session_title, ls.is_active as session_active,
        ls.viewers_count as session_viewers
    FROM stream_interaction si
    INNER JOIN live_session ls ON ls.id = si.session_id
    INNER JOIN user viewer ON viewer.id = si.user_id
    INNER JOIN user host ON host.id = ls.host_id
    WHERE si.action IN ('love', 'boost', 'tip')
    """
    if exclude_host_self:
        sql += " AND si.user_id != ls.host_id"

    if search_query:
        like_pattern = f"%{search_query}%"
        connector = " AND " if "WHERE" in sql else " WHERE "
        sql += (
            f"{connector}(viewer.username LIKE '{like_pattern}' "
            f"OR host.username LIKE '{like_pattern}' "
            f"OR ls.title LIKE '{like_pattern}' "
            f"OR si.action LIKE '{like_pattern}')"
        )

    sql += " ORDER BY si.timestamp DESC LIMIT 500"
    return [
        _sia_object_from_sql_row(row)
        for row in _db().session.execute(text(sql)).fetchall()
    ]


def build_stream_sia_state(search_query: str):
    """Build SIA totals + recent list for stream.html mode=sia."""
    tokens = STREAM_INTERACTION_TOKENS
    roles = ("viewer", "host", "chain")
    action_icons = {"love": "❤️", "boost": "⚡", "tip": "💸"}

    rows = _merge_sia_rows(
        _fetch_stream_interaction_rows(search_query, exclude_host_self=False),
        _fetch_blockchain_sia_rows(search_query, limit=500),
        limit=500,
    )

    sia_totals = {role: {token: 0.0 for token in tokens} for role in roles}
    sia_breakdown = {}
    sia_recent = []
    sia_points_total = 0.0
    sia_multiplier_breakdown = {1: 0, 3: 0, 5: 0, 8: 0, 13: 0}

    for row in rows:
        metadata = _parse_metadata(row.metadata_json)

        class _Interaction:
            pass

        interaction = _Interaction()
        interaction.action = row.action
        interaction.mccc_delta = row.mccc_delta
        interaction.fuel_delta = row.fuel_delta
        interaction.gas_delta = row.gas_delta
        interaction.points = row.points

        viewer_map, host_map, chain_map = _sia_resource_maps(interaction, metadata, tokens)
        point_value = float(row.points or 0.0)
        sia_points_total += point_value

        for token in tokens:
            sia_totals["viewer"][token] += viewer_map[token]
            sia_totals["host"][token] += host_map[token]
            sia_totals["chain"][token] += chain_map[token]

        action_bucket = sia_breakdown.setdefault(
            row.action,
            {
                "count": 0,
                "viewer": {token: 0.0 for token in tokens},
                "host": {token: 0.0 for token in tokens},
                "chain": {token: 0.0 for token in tokens},
            },
        )
        action_bucket["count"] += 1
        for token in tokens:
            action_bucket["viewer"][token] += viewer_map[token]
            action_bucket["host"][token] += host_map[token]
            action_bucket["chain"][token] += chain_map[token]

        multiplier = int(metadata.get("multiplier", 1) or 1)
        if multiplier in sia_multiplier_breakdown:
            sia_multiplier_breakdown[multiplier] += 1
        else:
            sia_multiplier_breakdown[1] += 1

        multiplier_text = f" x{multiplier}" if multiplier > 1 else ""
        label = metadata.get("label") or f"{(row.action or 'love').title()}{multiplier_text}"
        icon = metadata.get("icon")
        sia_recent.append(
            {
                "id": row.id,
                "session_id": row.session_id,
                "session_title": row.session_title or "Unknown",
                "action": row.action,
                "label": label,
                "icon": action_icons.get(row.action, icon or "💥"),
                "viewer_username": row.viewer_username,
                "viewer_id": row.viewer_id,
                "host_username": row.host_username,
                "host_id": row.host_id,
                "timestamp": row.timestamp,
                "viewer_rewards": {
                    token: format_signed(viewer_map[token], precision=10) for token in tokens
                },
                "host_rewards": {
                    token: format_signed(host_map[token], precision=10) for token in tokens
                },
                "chain_rewards": {
                    token: format_signed(chain_map[token], precision=10) for token in tokens
                },
                "points": point_value,
            }
        )

    sia_audience_totals = {
        token: sia_totals["viewer"][token] + sia_totals["host"][token] for token in tokens
    }
    sia_totals_formatted = {
        role: {token: format_signed(amount, precision=10) for token, amount in sia_totals[role].items()}
        for role in roles
    }
    sia_totals_formatted["audience"] = {
        token: format_signed(sia_audience_totals[token], precision=10) for token in tokens
    }
    sia_breakdown_formatted = {
        action: {
            "count": data["count"],
            "viewer_host": {
                token: format_signed(
                    data["viewer"].get(token, 0.0) + data["host"].get(token, 0.0),
                    precision=10,
                )
                for token in tokens
            },
            "viewer": {
                token: format_signed(value, precision=10) for token, value in data["viewer"].items()
            },
            "host": {
                token: format_signed(value, precision=10) for token, value in data["host"].items()
            },
            "chain": {
                token: format_signed(value, precision=10) for token, value in data["chain"].items()
            },
        }
        for action, data in sia_breakdown.items()
    }

    return {
        "tokens": tokens,
        "sia_totals": sia_totals,
        "sia_totals_formatted": sia_totals_formatted,
        "sia_audience_totals": sia_audience_totals,
        "sia_breakdown": sia_breakdown,
        "sia_breakdown_formatted": sia_breakdown_formatted,
        "sia_recent_interactions": sia_recent[:150],
        "sia_points_total": sia_points_total,
        "sia_multiplier_breakdown": sia_multiplier_breakdown,
        "chain_totals": sia_totals["chain"],
        "participant_user_ids": {
            row.viewer_id for row in rows if row.viewer_id
        }
        | {row.host_id for row in rows if row.host_id},
    }


def build_musicchain_live_sia_state(search_query: str, tokens: tuple[str, ...]):
    """SIA interaction list + totals for musicchain live tab."""
    resource_tokens = tuple(token for token in tokens if token in ("mccc", "fuel", "gas"))
    roles = ("viewer", "host", "chain")
    rows = _merge_sia_rows(
        _fetch_stream_interaction_rows(search_query, exclude_host_self=False),
        _fetch_blockchain_sia_rows(search_query, limit=500),
        limit=500,
    )

    interaction_user_ids = {
        row.viewer_id for row in rows if row.viewer_id
    } | {row.host_id for row in rows if row.host_id}
    interaction_users = {
        user.id: user
        for user in _user_model().query.filter(_user_model().id.in_(interaction_user_ids or {0})).all()
    }

    live_interaction_totals = {role: {token: 0.0 for token in resource_tokens} for role in roles}
    live_interaction_totals_base = {role: {token: 0.0 for token in resource_tokens} for role in roles}
    live_interaction_totals_diff = {role: {token: 0.0 for token in resource_tokens} for role in roles}
    live_interactions = []
    live_sia_interactions = []
    live_points_total = 0.0

    for row in rows:
        metadata = _parse_metadata(row.metadata_json)
        multiplier = int(metadata.get("multiplier", 1) or 1)

        class _Interaction:
            pass

        interaction = _Interaction()
        interaction.id = row.id
        interaction.session_id = row.session_id
        interaction.user_id = row.user_id
        interaction.action = row.action
        interaction.timestamp = row.timestamp
        interaction.mccc_delta = row.mccc_delta
        interaction.fuel_delta = row.fuel_delta
        interaction.gas_delta = row.gas_delta
        interaction.points = row.points
        interaction.metadata_json = row.metadata_json

        viewer_map, host_map, chain_map = _sia_resource_maps(interaction, metadata, resource_tokens)
        role_maps = {"viewer": viewer_map, "host": host_map, "chain": chain_map}

        viewer_obj = interaction_users.get(row.viewer_id)
        host_obj = interaction_users.get(row.host_id)
        role_mults = {
            "viewer": split_mults(viewer_obj),
            "host": split_mults(host_obj),
            "chain": split_mults(IRON_TIER_STUB),
        }

        entry_rewards = {}
        for role in roles:
            tier_fmt = {}
            base_fmt = {}
            delta_fmt = {}
            for token in resource_tokens:
                tier_val = float(role_maps[role].get(token, 0.0) or 0.0)
                if role == "chain":
                    base_val = tier_val
                else:
                    base_val = _invert_tier(tier_val, token, role_mults[role])
                delta_val = tier_val - base_val

                live_interaction_totals[role][token] += tier_val
                live_interaction_totals_base[role][token] += base_val
                live_interaction_totals_diff[role][token] += delta_val

                tier_fmt[token] = format_signed(tier_val, precision=10)
                base_fmt[token] = format_signed(base_val, precision=10)
                delta_fmt[token] = format_signed(delta_val, precision=10)

            entry_rewards[role] = {
                "tier_fmt": tier_fmt,
                "base_fmt": base_fmt,
                "delta_fmt": delta_fmt,
            }

        point_value = float(row.points or 0.0)
        live_points_total += point_value

        live_interactions.append(
            {
                "interaction_id": row.id,
                "session_id": row.session_id,
                "session_title": row.session_title,
                "session_active": bool(row.session_active),
                "session_viewers": row.session_viewers or 0,
                "viewer_username": row.viewer_username,
                "viewer_id": row.viewer_id,
                "host_username": row.host_username,
                "host_id": row.host_id,
                "action": row.action,
                "points": point_value,
                "timestamp": row.timestamp.strftime("%Y-%m-%d %H:%M:%S") if row.timestamp else "-",
                "rewards": entry_rewards,
            }
        )

        live_sia_interactions.append(
            {
                "interaction_id": row.id,
                "session_id": row.session_id,
                "user_id": row.user_id,
                "action": row.action,
                "timestamp": row.timestamp,
                "mccc_delta": float(row.mccc_delta or 0),
                "fuel_delta": float(row.fuel_delta or 0),
                "gas_delta": float(row.gas_delta or 0),
                "points": point_value,
                "multiplier": multiplier,
                "session_title": row.session_title,
                "host_id": row.host_id,
                "host_username": row.host_username,
                "viewer_username": row.viewer_username,
            }
        )

    live_interaction_totals_formatted = {token: {} for token in tokens}
    live_interaction_totals_base_formatted = {token: {} for token in tokens}
    live_interaction_totals_diff_formatted = {token: {} for token in tokens}
    for token in resource_tokens:
        for role in roles:
            live_interaction_totals_formatted[token][role] = format_signed(
                live_interaction_totals[role][token], precision=10
            )
            live_interaction_totals_base_formatted[token][role] = format_signed(
                live_interaction_totals_base[role][token], precision=10
            )
            live_interaction_totals_diff_formatted[token][role] = format_signed(
                live_interaction_totals_diff[role][token], precision=10
            )

    return {
        "live_interactions": live_interactions,
        "live_sia_interactions": live_sia_interactions,
        "live_points_total": live_points_total,
        "live_interaction_totals": live_interaction_totals,
        "live_interaction_totals_formatted": live_interaction_totals_formatted,
        "live_interaction_totals_base_formatted": live_interaction_totals_base_formatted,
        "live_interaction_totals_diff_formatted": live_interaction_totals_diff_formatted,
        "participant_user_ids": interaction_user_ids,
    }


def burned_resources_from_chain_totals(chain_by_token):
    """Display dict for MusicChain treasury credits (positive inflows only)."""
    mccc = max(0.0, float(chain_by_token.get("mccc", 0) or 0))
    fuel = max(0.0, float(chain_by_token.get("fuel", 0) or 0))
    gas = max(0.0, float(chain_by_token.get("gas", 0) or 0))
    itc = max(0.0, float(chain_by_token.get("itc", 0) or 0))
    return {
        "mccc": round(mccc, 10),
        "fuel": round(fuel, 10),
        "gas": round(gas, 10),
        "itc": round(itc, 10),
        "total": round(mccc + fuel + gas + itc, 10),
    }


def stream_burned_resources(
    reason_patterns,
    modeled_chain_by_token,
    *,
    track_ids=None,
    user_ids=None,
):
    """Prefer MusicChainLog treasury credits; fall back to modeled chain-leg sums."""
    from flask import current_app

    try:
        from hybrid_bridge import aggregate_musicchain_burned_from_logs

        logged = aggregate_musicchain_burned_from_logs(
            tuple(reason_patterns),
            track_ids=track_ids,
            user_ids=user_ids,
        )
        if any(abs(logged.get(key, 0)) > 1e-12 for key in ("mccc", "fuel", "gas", "itc", "total")):
            result = burned_resources_from_chain_totals(logged)
            result["source"] = "logs"
            return result
    except Exception:
        current_app.logger.exception("MusicChainLog burn aggregation failed")

    result = burned_resources_from_chain_totals(modeled_chain_by_token)
    result["source"] = "modeled"
    return result


def apply_treasury_burns_to_listening_totals(
    total_rewards,
    burned_resources,
    tokens,
    *,
    chain_role="musicchain",
):
    """Align Chain-role totals with MusicChainLog burns (totals[role][token] layout)."""
    if burned_resources.get("source") != "logs":
        return
    chain = total_rewards.setdefault(chain_role, {})
    for token in tokens:
        chain[token] = float(burned_resources.get(token, 0) or 0)


def apply_treasury_burns_to_chain_totals(
    total_rewards,
    total_rewards_base,
    total_rewards_diff,
    burned_resources,
    tokens,
    *,
    chain_role="musicchain",
):
    """Align Chain-role totals with MusicChainLog burns (totals[token][role] layout)."""
    if burned_resources.get("source") != "logs":
        return
    from routes.helpers.helpers import safe_decimal
    from decimal import Decimal

    for token in tokens:
        val = safe_decimal(burned_resources.get(token, 0))
        total_rewards[token][chain_role] = val
        total_rewards_base[token][chain_role] = val
        total_rewards_diff[token][chain_role] = Decimal("0")


def _sia_action_from_tx(tx_type: str, payload: dict) -> str:
    action = (payload or {}).get("interaction")
    if action:
        return str(action).lower()
    tx_type = str(tx_type or "").lower()
    prefix = "live_session_sia_viewer_"
    if tx_type.startswith(prefix):
        return tx_type[len(prefix) :] or "love"
    for candidate in ("love", "boost", "tip"):
        if candidate in tx_type:
            return candidate
    return "love"


def aggregate_live_session_metrics_window(start: datetime, end: datetime | None) -> dict[str, float | int]:
    """Aggregate live watchtime + SIA counts from on-chain transaction rows."""
    from blockchain_models import TransactionModel

    sia_counts = {"love": 0, "boost": 0, "tip": 0}
    watch_seconds = 0.0
    unique_viewers: set[int] = set()
    mccc_flow = fuel_flow = gas_flow = 0.0
    sia_points = 0.0

    def _time_filter(query, column):
        query = query.filter(column >= start)
        if end is not None:
            query = query.filter(column < end)
        return query

    sia_q = _time_filter(
        _db()
        .session.query(TransactionModel)
        .filter(TransactionModel.tx_type.like("live_session_sia_viewer_%")),
        TransactionModel.timestamp,
    )
    for tx in sia_q.all():
        payload = _tx_event_payload(tx.data)
        action = _sia_action_from_tx(tx.tx_type, payload)
        if action in sia_counts:
            sia_counts[action] += 1
        mccc_flow += abs(float(payload.get("viewer_mccc") or 0))
        fuel_flow += abs(float(payload.get("viewer_fuel") or 0))
        gas_flow += abs(float(payload.get("viewer_gas") or 0))
        sia_points += float(payload.get("points") or payload.get("sia_points") or 0)

    watch_q = _time_filter(
        _db()
        .session.query(TransactionModel)
        .filter(TransactionModel.tx_type.like("live_session_watchtime_viewer%")),
        TransactionModel.timestamp,
    )
    for tx in watch_q.all():
        payload = _tx_event_payload(tx.data)
        seconds = float(payload.get("watch_time_seconds") or 0)
        if seconds <= 0:
            continue
        watch_seconds += seconds
        viewer_id = tx.user_id or payload.get("viewer_id")
        if viewer_id is not None:
            try:
                unique_viewers.add(int(viewer_id))
            except (TypeError, ValueError):
                pass

    interactions_total = sum(sia_counts.values())
    if sia_points <= 0 and interactions_total > 0:
        try:
            from live_session_economics import sia_points_for

            sia_points = sum(
                float(sia_points_for(action, 1)) * sia_counts[action]
                for action in sia_counts
            )
        except Exception:
            sia_points = float(interactions_total)

    return {
        "watch_seconds": watch_seconds,
        "unique_viewers": len(unique_viewers),
        "interactions_total": interactions_total,
        "love": sia_counts["love"],
        "boost": sia_counts["boost"],
        "tip": sia_counts["tip"],
        "mccc_flow": mccc_flow,
        "fuel_flow": fuel_flow,
        "gas_flow": gas_flow,
        "sia_points": sia_points,
    }
