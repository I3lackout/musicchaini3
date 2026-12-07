"""Shared pentablock transaction display helpers for chain explorers."""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

PENTABLOCK_BLOCK_TYPES = frozenset({
    "listenings",
    "interactions",
    "generation",
    "daily",
    "daily_and_generation",
    "trades",
    "shop",
    "watchtime",
    "advertising",
    "sia_interaction",
    "live_session_interaction",
    "live_session_summary",
    "lia_claim",
})

TINTERACTION_TYPES = frozenset({
    "tinteraction_like",
    "tinteraction_boost",
    "tinteraction_track-follow",
    "tinteraction_download",
    "tinteraction_comment",
})

INTERACTION_LABELS = {
    "like": ("💖", "Like"),
    "boost": ("🔋", "Boost"),
    "track-follow": ("👀", "Track follow"),
    "download": ("⬇️", "Download"),
    "comment": ("💬", "Comment"),
}


def format_pentablock_number(value: Any, *, max_decimals: int = 8) -> str:
    """Readable numeric string — no scientific notation, trimmed trailing zeros."""
    if value is None or value == "":
        return "0"
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return "0"

    if max_decimals >= 0:
        quant = Decimal("1." + ("0" * max_decimals))
        dec = dec.quantize(quant, rounding=ROUND_HALF_UP)

    text = format(dec, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _parse_data(raw: Any) -> Dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except (TypeError, ValueError, json.JSONDecodeError):
            return {}
    return {}


def coerce_tx(tx: Any) -> Dict[str, Any]:
    """Normalize ORM model or dict transaction to a plain dict."""
    if isinstance(tx, dict):
        return dict(tx)
    return {
        "tx_type": getattr(tx, "tx_type", "") or "",
        "from_user": getattr(tx, "from_user", None),
        "to_user": getattr(tx, "to_user", None),
        "amount": getattr(tx, "amount", None),
        "track_id": getattr(tx, "track_id", None),
        "data": getattr(tx, "data", None),
    }


def _user_display(user_val: Any, data: Dict[str, Any], *, side: str) -> str:
    key = f"{side}_user_display"
    if data.get(key):
        return str(data[key])
    if user_val is None or user_val == "":
        return "Isystem3"
    if hasattr(user_val, "username"):
        return str(user_val.username or user_val.id)
    return str(user_val)


def _line(emoji: str, label: str, value: Any, *, suffix: str = "") -> Optional[Dict[str, str]]:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    formatted = format_pentablock_number(value) if not isinstance(value, str) or _looks_numeric(value) else value
    if suffix and formatted not in ("", "0"):
        formatted = f"{formatted}{suffix}"
    return {"emoji": emoji, "label": label, "value": formatted}


def _looks_numeric(value: str) -> bool:
    try:
        Decimal(value.replace("s", ""))
        return True
    except (InvalidOperation, ValueError):
        return False


def _fmt_or_raw(data: Dict[str, Any], key: str) -> Optional[str]:
    fmt_key = f"{key}_fmt"
    if data.get(fmt_key) is not None:
        return format_pentablock_number(data[fmt_key])
    if data.get(key) is not None:
        return format_pentablock_number(data[key])
    alt = key.replace("_mccc", "_McCC").replace("_fuel", "_FUEL").replace("_gas", "_GAS")
    if data.get(alt) is not None:
        return format_pentablock_number(data[alt])
    return None


def _resource_lines_for_role(data: Dict[str, Any], role: str) -> List[Dict[str, str]]:
    """Build listener/creator/chain resource lines for a role prefix."""
    label_map = {
        "listener": "Listener",
        "activist": "Activist",
        "creator": "Creator",
        "chain": "Chain",
        "burned": "Chain",
    }
    prefix = label_map.get(role, role.title())
    res_labels = {"mccc": "McCC", "fuel": "FUEL", "gas": "GAS"}
    lines: List[Dict[str, str]] = []
    for res, emoji in (("mccc", "💎"), ("fuel", "⛽"), ("gas", "🛢️")):
        val = _fmt_or_raw(data, f"{role}_{res}")
        if val is not None:
            lines.append({"emoji": emoji, "label": f"{prefix} {res_labels[res]}", "value": val})
    return lines


def _summary_lines(data: Dict[str, Any]) -> List[Dict[str, str]]:
    lines: List[Dict[str, str]] = []
    for key, emoji, label in (
        ("total_mccc", "💰", "Total MCCC"),
        ("total_fuel", "⛽", "Total FUEL"),
        ("total_gas", "🛢️", "Total GAS"),
    ):
        val = _fmt_or_raw(data, key)
        if val is not None:
            lines.append({"emoji": emoji, "label": label, "value": val})
    if not lines:
        for key, emoji, label in (
            ("McCC", "💰", "Total MCCC"),
            ("FUEL", "⛽", "Total FUEL"),
            ("GAS", "🛢️", "Total GAS"),
        ):
            if data.get(key) is not None:
                lines.append({"emoji": emoji, "label": label, "value": format_pentablock_number(data[key])})
    return lines


def _get_nested_dict(data: Dict[str, Any], *path: str) -> Optional[Dict[str, Any]]:
    cur: Any = data
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur if isinstance(cur, dict) else None


def _resource_from_nested_dict(nested: Optional[Dict[str, Any]], res: str) -> Optional[str]:
    if not nested:
        return None
    return _fmt_or_raw(nested, res) or _fmt_or_raw(nested, res.upper())


def _live_session_role_lines(data: Dict[str, Any], role: str) -> List[Dict[str, str]]:
    """Viewer / host / chain resource legs for live session economics."""
    role_labels = {"viewer": "Viewer", "host": "Host", "chain": "Chain"}
    prefix = role_labels.get(role, role.title())
    nested_sources = {
        "viewer": [("viewer_deltas",), ("rewards", "viewer")],
        "host": [("host_deltas",), ("host_totals",), ("rewards", "host"), ("full_totals", "total_resources", "host")],
        "chain": [("burned",), ("rewards", "chain"), ("full_totals", "total_resources", "chain")],
    }
    lines: List[Dict[str, str]] = []
    for res, emoji, label in (("mccc", "💎", "McCC"), ("fuel", "⛽", "FUEL"), ("gas", "🛢️", "GAS")):
        val = _fmt_or_raw(data, f"{role}_{res}")
        if val is None and role == "chain":
            val = _fmt_or_raw(data, f"total_chain_{res}")
        if val is None:
            for path in nested_sources.get(role, []):
                val = _resource_from_nested_dict(_get_nested_dict(data, *path), res)
                if val is not None:
                    break
        if val is not None:
            lines.append({"emoji": emoji, "label": f"{prefix} {label}", "value": val})
    return lines


def _live_session_summary_stats_lines(data: Dict[str, Any]) -> List[Dict[str, str]]:
    """Session-level stats for summary blocks (watchtime, viewers, SIA) — emoji only."""
    lines: List[Dict[str, str]] = []

    wt_breakdown = data.get("watchtime_breakdown") if isinstance(data.get("watchtime_breakdown"), dict) else {}
    watch_seconds = (
        data.get("total_watch_time")
        or data.get("session_duration_seconds")
        or wt_breakdown.get("total_seconds")
    )
    if watch_seconds is not None:
        line = _line("⏱️", "Watchtime", watch_seconds, suffix="s")
        if line:
            lines.append(line)

    total_viewers = data.get("total_viewers")
    peak_viewers = data.get("peak_viewers")
    if total_viewers is not None:
        viewer_text = str(int(total_viewers))
        if peak_viewers is not None:
            viewer_text = f"{viewer_text} (peak {int(peak_viewers)})"
        lines.append({"emoji": "👥", "label": "Viewers", "value": viewer_text})

    sia_points = data.get("sia_points")
    if sia_points is not None and float(sia_points or 0) > 0:
        line = _line("✨", "SIA Points", sia_points)
        if line:
            lines.append(line)

    interaction_breakdown = data.get("interaction_breakdown")
    if not isinstance(interaction_breakdown, dict):
        sia_breakdown = data.get("sia_breakdown")
        if isinstance(sia_breakdown, dict):
            interaction_breakdown = sia_breakdown.get("interaction_types")
    if isinstance(interaction_breakdown, dict):
        for action, emoji in (("love", "💖"), ("boost", "🚀"), ("tip", "💰")):
            count = interaction_breakdown.get(action)
            if count:
                lines.append(
                    {"emoji": emoji, "label": action.title(), "value": str(int(count))}
                )

    watch_blocks = data.get("watchtime_blocks") or wt_breakdown.get("blocks_count")
    sia_blocks = data.get("sia_blocks")
    if not sia_blocks and isinstance(data.get("sia_breakdown"), dict):
        sia_blocks = data["sia_breakdown"].get("blocks_count")
    if watch_blocks and int(watch_blocks or 0) > 0:
        lines.append({"emoji": "⏱️", "label": "Watchtime blocks", "value": str(int(watch_blocks))})
    if sia_blocks and int(sia_blocks or 0) > 0:
        lines.append({"emoji": "🎯", "label": "SIA blocks", "value": str(int(sia_blocks))})

    return lines


def _tx_payload_dict(tx: Any) -> Dict[str, Any]:
    raw = coerce_tx(tx)
    data = raw.get("data")
    if isinstance(data, dict):
        payload = dict(data)
    else:
        payload = _parse_data(data)
    for key in (
        "session_id",
        "session_title",
        "host_username",
        "host_id",
        "rewards",
        "total_mccc",
        "total_fuel",
        "total_gas",
        "sia_points",
        "total_viewers",
        "peak_viewers",
        "total_watch_time",
        "interaction_breakdown",
        "watchtime_breakdown",
        "sia_breakdown",
        "watchtime_blocks",
        "sia_blocks",
    ):
        if payload.get(key) is None and raw.get(key) is not None:
            payload[key] = raw.get(key)
    return payload


def extract_live_session_summary_payload(block: Any) -> Dict[str, Any]:
    """Find the master live_session_host_summary payload on a summary block."""
    txs = []
    raw_data = None
    if isinstance(block, dict):
        txs = block.get("transactions_rel") or []
        raw_data = block.get("data")
    else:
        txs = getattr(block, "transactions_rel", None) or []
        raw_data = getattr(block, "data", None)

    for tx in txs:
        raw = coerce_tx(tx)
        tx_type = str(raw.get("tx_type") or raw.get("type") or "").lower()
        if tx_type in ("live_session_host_summary", "live_session_summary"):
            payload = _tx_payload_dict(tx)
            if payload.get("rewards") or payload.get("session_id"):
                return payload

    parsed = None
    if raw_data is not None:
        if isinstance(raw_data, str):
            try:
                parsed = json.loads(raw_data)
            except (TypeError, ValueError, json.JSONDecodeError):
                parsed = None
        elif isinstance(raw_data, (dict, list)):
            parsed = raw_data

    candidates = []
    if isinstance(parsed, list):
        candidates = parsed
    elif isinstance(parsed, dict):
        nested = parsed.get("transactions")
        if isinstance(nested, list):
            candidates = nested
        elif parsed.get("rewards") or parsed.get("session_id"):
            return parsed

    for item in candidates:
        if not isinstance(item, dict):
            continue
        tx_type = str(item.get("tx_type") or item.get("type") or "").lower()
        if tx_type in ("live_session_host_summary", "live_session_summary"):
            return item
    return {}


def build_live_session_summary_block_display(block: Any) -> Dict[str, Any]:
    """Compact emoji summary for LIVE_SESSION_SUMMARY — no per-leg tx logs."""
    payload = extract_live_session_summary_payload(block)
    context_lines: List[Dict[str, str]] = [
        {"emoji": "📊", "label": "Live session", "value": "Session summary"},
    ]
    if payload:
        for line in _live_session_context_lines(payload, "live_session_host_summary"):
            if line.get("label") == "Live session":
                continue
            context_lines.append(line)
        stats_lines = _live_session_summary_stats_lines(payload)
        context_lines.extend(stats_lines)
        resource_lines = _live_session_resource_lines_for_tx(payload, "live_session_host_summary")
        summary_lines = _live_session_summary_lines(payload)
    else:
        resource_lines = []
        summary_lines = []

    return {
        "context_lines": context_lines,
        "resource_lines": resource_lines,
        "summary_lines": summary_lines,
    }


def _is_live_session_summary_leg_tx(tx_type: str) -> bool:
    t = (tx_type or "").lower()
    return t.startswith(("reward_host_", "reward_viewer_", "burn_chain_"))


def _live_session_summary_lines(data: Dict[str, Any]) -> List[Dict[str, str]]:
    """McCC / FUEL / GAS totals with live-session emoji labels."""
    lines: List[Dict[str, str]] = []
    for mccc_key, fuel_key, gas_key in (
        ("total_mccc", "total_fuel", "total_gas"),
        ("McCC", "FUEL", "GAS"),
    ):
        mccc = _fmt_or_raw(data, mccc_key)
        fuel = _fmt_or_raw(data, fuel_key)
        gas = _fmt_or_raw(data, gas_key)
        if mccc is not None or fuel is not None or gas is not None:
            if mccc is not None:
                lines.append({"emoji": "💎", "label": "McCC Total", "value": mccc})
            if fuel is not None:
                lines.append({"emoji": "⛽", "label": "FUEL Total", "value": fuel})
            if gas is not None:
                lines.append({"emoji": "🛢️", "label": "GAS Total", "value": gas})
            return lines

    nested = _get_nested_dict(data, "total_resources")
    if nested:
        mccc = _resource_from_nested_dict(nested, "mccc")
        fuel = _resource_from_nested_dict(nested, "fuel")
        gas = _resource_from_nested_dict(nested, "gas")
        if mccc is not None:
            lines.append({"emoji": "💎", "label": "McCC Total", "value": mccc})
        if fuel is not None:
            lines.append({"emoji": "⛽", "label": "FUEL Total", "value": fuel})
        if gas is not None:
            lines.append({"emoji": "🛢️", "label": "GAS Total", "value": gas})
    return lines


def _live_session_context_lines(data: Dict[str, Any], tx_type: str) -> List[Dict[str, str]]:
    lines: List[Dict[str, str]] = []
    if tx_type.startswith("live_session_"):
        subtype = tx_type.replace("live_session_", "").replace("_", " ").title()
        lines.append({"emoji": "🎥", "label": "Live session", "value": subtype})
    elif "watchtime" in tx_type.lower():
        lines.append({"emoji": "⏱️", "label": "Watchtime", "value": tx_type.replace("_", " ").title()})

    session_id = data.get("session_id")
    if session_id is not None:
        title = data.get("session_title")
        text = f"session #{session_id}"
        if title:
            text = f'{text} — "{title}"'
        lines.append({"emoji": "📍", "label": "Session", "value": text})

    viewer = data.get("viewer_username")
    host = data.get("host_username")
    if viewer:
        lines.append({"emoji": "👁️", "label": "Viewer", "value": str(viewer)})
    if host:
        lines.append({"emoji": "🎙️", "label": "Host", "value": str(host)})

    pt = _playtime_line(data)
    if pt:
        lines.append(pt)
    return lines


def _live_session_resource_lines_for_tx(data: Dict[str, Any], tx_type: str) -> List[Dict[str, str]]:
    """Role legs to show per live-session transaction type."""
    if tx_type in ("live_session_host_summary", "live_session_watchtime_summary") or tx_type.endswith("_summary"):
        lines: List[Dict[str, str]] = []
        for role in ("viewer", "host", "chain"):
            lines.extend(_live_session_role_lines(data, role))
        return lines

    if "_viewer_" in tx_type or tx_type.endswith("_viewer"):
        lines = _live_session_role_lines(data, "viewer")
        lines.extend(_live_session_role_lines(data, "chain"))
        return lines

    if "_host_" in tx_type or tx_type.endswith("_host"):
        return _live_session_role_lines(data, "host")

    lines = []
    for role in ("viewer", "host", "chain"):
        role_lines = _live_session_role_lines(data, role)
        if role_lines:
            lines.extend(role_lines)
    return lines


def _has_live_session_economics(data: Dict[str, Any]) -> bool:
    keys = (
        "viewer_mccc", "host_mccc", "chain_mccc",
        "viewer_deltas", "host_deltas", "host_totals",
        "total_mccc", "total_resources", "rewards",
    )
    return any(data.get(key) is not None for key in keys)


def _track_context(data: Dict[str, Any], tx: Dict[str, Any], emoji: str, action: str) -> List[Dict[str, str]]:
    track_id = data.get("track_id") or tx.get("track_id")
    title = data.get("track_title") or data.get("title")
    lines: List[Dict[str, str]] = []
    if track_id is not None:
        text = f"{action} track #{track_id}"
        if title:
            text = f'{text} — "{title}"'
        lines.append({"emoji": emoji, "label": "", "value": text})
    return lines


def _playtime_line(data: Dict[str, Any]) -> Optional[Dict[str, str]]:
    for key in ("playtime_seconds_fmt", "delta_playtime_fmt", "playtime_seconds", "delta_playtime", "seconds_viewed"):
        if data.get(key) is not None:
            raw = data[key]
            if key.endswith("_fmt"):
                val = format_pentablock_number(str(raw).rstrip("s"))
            else:
                val = format_pentablock_number(raw)
            return {"emoji": "⏱️", "label": "Playtime", "value": f"{val}s"}
    if data.get("watch_time_seconds") is not None:
        val = format_pentablock_number(data["watch_time_seconds"])
        return {"emoji": "⏱️", "label": "Watchtime", "value": f"{val}s"}
    return None


def is_pentablock_tx_type(tx_type: str) -> bool:
    t = (tx_type or "").lower()
    if not t:
        return False
    if t.startswith(("listen_", "tinteraction_", "pinteraction_", "reward_", "live_session_", "advertising_")):
        return True
    return t in {
        "trade_accept",
        "shop",
        "track_upload",
        "watchtime",
        "aia_exchange_viewer",
        "aia_exchange_creator",
    }


def build_pentablock_tx_display(tx: Any, block_type: Optional[str] = None) -> Dict[str, Any]:
    """
    Build structured display payload for a pentablock transaction row.

    Returns dict with tx_type, from_display, to_display, amount_display,
    context_lines, resource_lines, summary_lines, handled (bool).
    """
    raw = coerce_tx(tx)
    tx_type = str(raw.get("tx_type") or "")
    data = _parse_data(raw.get("data"))
    context_lines: List[Dict[str, str]] = []
    resource_lines: List[Dict[str, str]] = []
    summary_lines: List[Dict[str, str]] = []
    handled = False

    from_display = _user_display(raw.get("from_user"), data, side="from")
    to_display = _user_display(raw.get("to_user"), data, side="to")
    amount_display = format_pentablock_number(raw.get("amount"))

    if block_type == "LIVE_SESSION_SUMMARY" and _is_live_session_summary_leg_tx(tx_type):
        return {
            "tx_type": tx_type,
            "from_display": from_display,
            "to_display": to_display,
            "amount_display": amount_display,
            "context_lines": [],
            "resource_lines": [],
            "summary_lines": [],
            "handled": True,
            "hidden": True,
        }

    # --- Listenings family ---
    if tx_type in ("listen_listener", "listen_creator", "listen_chain", "listen_summary"):
        handled = True
        track_id = data.get("track_id") or raw.get("track_id")
        if track_id is not None:
            context_lines.append({"emoji": "🎧", "label": "Listening", "value": f"track #{track_id}"})
        pt = _playtime_line(data)
        if pt:
            context_lines.append(pt)

        if tx_type == "listen_listener":
            resource_lines.extend(_resource_lines_for_role(data, "listener"))
        elif tx_type == "listen_creator":
            resource_lines.extend(_resource_lines_for_role(data, "creator"))
        elif tx_type == "listen_chain":
            resource_lines.extend(_resource_lines_for_role(data, "chain"))
        elif tx_type == "listen_summary":
            for role in ("listener", "creator", "chain"):
                resource_lines.extend(_resource_lines_for_role(data, role))
            summary_lines = _summary_lines(data)

    # --- Track interactions (TIA) ---
    elif tx_type in TINTERACTION_TYPES or tx_type.startswith("tinteraction_"):
        handled = True
        interaction = data.get("interaction") or tx_type.replace("tinteraction_", "")
        emoji, label = INTERACTION_LABELS.get(interaction, (data.get("emoji") or "💥", interaction.replace("-", " ").title()))
        context_lines.extend(_track_context(data, raw, emoji, label))
        resource_lines.extend(_resource_lines_for_role(data, "activist"))
        resource_lines.extend(_resource_lines_for_role(data, "creator"))
        if data.get("burned_mccc") is not None:
            resource_lines.append({"emoji": "💎", "label": "Chain McCC", "value": format_pentablock_number(data["burned_mccc"])})
        summary_lines = _summary_lines(data)

    # --- Profile interactions (PIA) ---
    elif tx_type.startswith("pinteraction_"):
        handled = True
        interaction = data.get("interaction") or tx_type.replace("pinteraction_", "")
        emoji = data.get("emoji") or "💥"
        context_lines.append({"emoji": emoji, "label": "PIA", "value": str(interaction).replace("_", " ").title()})
        resource_lines.append({
            "emoji": "💰",
            "label": "Reward McCC",
            "value": format_pentablock_number(data.get("reward_mccc", data.get("McCC", raw.get("amount")))),
        })
        for key, label in (("reward_fuel", "Reward FUEL"), ("reward_gas", "Reward GAS")):
            if data.get(key) is not None:
                resource_lines.append({"emoji": "⛽" if "fuel" in key else "🛢️", "label": label, "value": format_pentablock_number(data[key])})
        resource_lines.extend(_resource_lines_for_role(data, "activist"))
        resource_lines.extend(_resource_lines_for_role(data, "creator"))
        if data.get("burned_mccc") is not None:
            resource_lines.append({"emoji": "🔥", "label": "Burned McCC", "value": format_pentablock_number(data["burned_mccc"])})
        summary_lines = _summary_lines(data)

    # --- Trades ---
    elif tx_type == "trade_accept":
        handled = True
        context_lines.append({
            "emoji": "💱",
            "label": "Trade",
            "value": (
                f"{format_pentablock_number(data.get('amount_from', '?'))} {data.get('resource_from', '?')}"
                f" → {format_pentablock_number(data.get('amount_to', '?'))} {data.get('resource_to', '?')}"
            ),
        })
        for key, label in (
            ("net_amount_from", "Net received (accepter)"),
            ("net_amount_to", "Net received (creator)"),
            ("fee_on_from", "Fee (from)"),
            ("fee_on_to", "Fee (to)"),
        ):
            if data.get(key) is not None:
                res = data.get("resource_from" if "from" in key else "resource_to", "")
                context_lines.append({"emoji": "📥" if "net" in key else "🏦", "label": label, "value": f"{format_pentablock_number(data[key])} {res}".strip()})

    # --- Shop ---
    elif tx_type == "shop":
        handled = True
        bundle = data.get("bundle_name") or "bundle"
        context_lines.append({"emoji": data.get("emoji") or "🛒", "label": "Shop purchase", "value": bundle})
        for key, emoji, label in (("McCC", "💎", "McCC"), ("FUEL", "⛽", "FUEL"), ("GAS", "🛢️", "GAS")):
            if data.get(key) is not None:
                resource_lines.append({"emoji": emoji, "label": label, "value": format_pentablock_number(data[key])})
        for key, emoji, label in (("TIA", "📼", "TIA"), ("PIA", "💥", "PIA")):
            if data.get(key) is not None:
                resource_lines.append({"emoji": emoji, "label": label, "value": format_pentablock_number(data[key])})

    # --- Daily / generation rewards ---
    elif tx_type.startswith("reward_daily_") or tx_type.startswith("reward_generation_"):
        handled = True
        source = "daily" if "daily" in tx_type else "generation"
        resource = data.get("resource") or tx_type.rsplit("_", 1)[-1].upper()
        tier = data.get("tier")
        text = f"{source.title()} {resource} reward"
        if tier:
            text = f"{text} ({tier})"
        context_lines.append({"emoji": "🎼", "label": source.title(), "value": text})

    # --- Track upload ---
    elif tx_type == "track_upload":
        handled = True
        track_id = data.get("track_id") or raw.get("track_id")
        tier = data.get("tier")
        if track_id:
            context_lines.append({"emoji": "📤", "label": "Upload", "value": f"track #{track_id}" + (f" ({tier})" if tier else "")})
        breakdown = data.get("cost_breakdown") or data.get("resource_deltas") or {}
        if isinstance(breakdown, dict):
            for res, val in breakdown.items():
                resource_lines.append({"emoji": "💸", "label": str(res), "value": format_pentablock_number(val)})

    # --- Live session ---
    elif tx_type == "live_session_host_summary" or tx_type.startswith("live_session_"):
        handled = True
        context_lines.extend(_live_session_context_lines(data, tx_type))
        resource_lines = _live_session_resource_lines_for_tx(data, tx_type)
        if tx_type.endswith("_summary") or tx_type == "live_session_host_summary":
            summary_lines = _live_session_summary_lines(data)

    # --- Advertising ---
    elif tx_type.startswith("advertising_"):
        handled = True
        context_lines.append({"emoji": data.get("emoji") or "📣", "label": "Advertising", "value": tx_type.replace("advertising_", "").replace("_", " ").title()})
        pt = _playtime_line(data)
        if pt:
            context_lines.append(pt)
        rewards = data.get("rewards") or data.get("burn_fee") or {}
        if isinstance(rewards, dict):
            for res in ("mccc", "fuel", "gas"):
                if rewards.get(res) is not None:
                    emoji = {"mccc": "💎", "fuel": "⛽", "gas": "🛢️"}[res]
                    resource_lines.append({"emoji": emoji, "label": res.upper(), "value": format_pentablock_number(rewards[res])})
        if data.get("aia_points") is not None:
            resource_lines.append({"emoji": "✨", "label": "AIA points", "value": format_pentablock_number(data["aia_points"])})

    # --- Watchtime ---
    elif tx_type == "watchtime" or "watchtime" in tx_type.lower():
        handled = True
        if _has_live_session_economics(data):
            context_lines.extend(_live_session_context_lines(data, tx_type))
            resource_lines = _live_session_resource_lines_for_tx(data, tx_type)
            summary_lines = _live_session_summary_lines(data)
        else:
            pt = _playtime_line(data)
            if pt:
                context_lines.append(pt)
            summary_lines = _summary_lines(data)

    # --- AIA exchange ---
    elif tx_type.startswith("aia_exchange"):
        handled = True
        role = tx_type.removeprefix("aia_exchange_").title()
        context_lines.append({"emoji": "🔁", "label": "Exchange PentaBlock", "value": role})
        if data.get("used_aia") is not None:
            summary_lines.append({
                "emoji": "🎟️",
                "label": "AIA exchanged",
                "value": format_pentablock_number(data["used_aia"]),
            })
        if data.get("seconds") is not None:
            summary_lines.append({
                "emoji": "⏱️",
                "label": "Playtime converted",
                "value": f'{format_pentablock_number(data["seconds"])}s',
            })
        burned = data.get("burned") if isinstance(data.get("burned"), dict) else {}
        calculation = data.get("calculation") if isinstance(data.get("calculation"), dict) else {}
        for resource, emoji, label in (
            ("mccc", "💎", "McCC"),
            ("fuel", "⛽", "FUEL"),
            ("gas", "🛢️", "GAS"),
        ):
            net_value = data.get(resource)
            burned_value = burned.get(resource, data.get(f"burned_{resource}"))
            if net_value is not None:
                resource_lines.append({
                    "emoji": emoji,
                    "label": f"{label} exchange leg",
                    "value": format_pentablock_number(net_value),
                })
            if burned_value is not None:
                resource_lines.append({
                    "emoji": emoji,
                    "label": f"{label} chain burn",
                    "value": format_pentablock_number(burned_value),
                })
            if role == "viewer" and net_value is not None and burned_value is not None:
                try:
                    preburn_total = float(net_value) + abs(float(burned_value))
                except (TypeError, ValueError):
                    continue
                summary_lines.append({
                    "emoji": emoji,
                    "label": f"{label} viewer gross (net + burn)",
                    "value": format_pentablock_number(preburn_total),
                })
            actual_preburn = calculation.get("actual_preburn")
            base_preburn = calculation.get("base_preburn")
            tier_delta = calculation.get("tier_delta_preburn")
            if isinstance(actual_preburn, dict) and actual_preburn.get(resource) is not None:
                summary_lines.append({
                    "emoji": emoji,
                    "label": f"{label} actual before burn",
                    "value": format_pentablock_number(actual_preburn[resource]),
                })
            if isinstance(base_preburn, dict) and base_preburn.get(resource) is not None:
                summary_lines.append({
                    "emoji": emoji,
                    "label": f"{label} base before burn",
                    "value": format_pentablock_number(base_preburn[resource]),
                })
            if isinstance(tier_delta, dict) and tier_delta.get(resource) is not None:
                summary_lines.append({
                    "emoji": emoji,
                    "label": f"{label} tier delta",
                    "value": format_pentablock_number(tier_delta[resource]),
                })
        if data.get("exchange_id") is not None:
            context_lines.append({
                "emoji": "🧾",
                "label": "Exchange record",
                "value": str(data["exchange_id"]),
            })
        if calculation.get("burn_ratio") is not None:
            context_lines.append({
                "emoji": "🔥",
                "label": "Chain burn rate",
                "value": f'{format_pentablock_number(float(calculation["burn_ratio"]) * 100)}%',
            })

    return {
        "tx_type": tx_type,
        "from_display": from_display,
        "to_display": to_display,
        "amount_display": amount_display,
        "context_lines": context_lines,
        "resource_lines": resource_lines,
        "summary_lines": summary_lines,
        "handled": handled,
        "block_type": block_type,
        "raw_data": data if not handled else None,
    }


def format_tx_amount_for_display(tx: Any) -> str:
    """Convenience wrapper for amount-only formatting."""
    raw = coerce_tx(tx)
    return format_pentablock_number(raw.get("amount"))
