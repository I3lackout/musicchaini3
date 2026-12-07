"""Daily scoreboard aggregation helpers (ported from app_monolith)."""
import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta, date
from decimal import Decimal

from sqlalchemy import func, cast, Float, text
from sqlalchemy.types import Date

from extensions import db
from typing import Any, Dict, Tuple, Optional

from datetime_utils import naive_utc, utc_now_naive, start_of_day_naive, today_berlin, berlin_day_bounds_naive
from blockchain_models import (
    User,
    Track,
    UserListening,
    ScoreBoardHistory,
    AdvertisingView,
    UserPurchase,
    TradeHistory,
    StreamInteraction,
    MusicChainLog,
    UserSession,
    BlockModel as _BlockModel,
    TransactionModel,
    PInteraction,
    TInteraction,
)
from routes.constants.constants import (
    LIVE_SESSION_CREATE_REASON,
    LIVE_SESSION_WATCH_REASON,
)
from routes.trading.analytics import aggregate_signed_trade_deltas, count_consumed_trade_resources

SCOREBOARD_HISTORY_WINDOW_DAYS = 31

# Block types written by live_session_blockchain (lowercased for SQL filters).
LIVE_WATCHTIME_BLOCK_TYPES = (
    "live_session_watch",
    "live_session_watchtime",
    "watchtime",
)
LIVE_SIA_BLOCK_TYPES = (
    "live_session_interaction",
    "live_session_sia",
    "sia_interaction",
)

# IX3 bridge / swap / crypto legs — wallet transfers, not network ITC generation.
# Mirrors routes.insights.diary_builder IX3 reason sets (+ crypto/offramp cancel paths).
SCOREBOARD_ITC_TRANSFER_REASONS = frozenset({
    "ix3_bridge_convert",
    "ix3_bridge_return",
    "ix3_swap_itc_to_mc",
    "ix3_swap_mc_to_itc",
    "ix3_bridge_offramp",
    "ix3_bridge_crypto_request_itc",
    "ix3_bridge_crypto_request_mccc",
    "ix3_bridge_crypto_request_mc",
    "ix3_bridge_cancel_offramp",
    "ix3_bridge_cancel_crypto_mccc",
    "ix3_bridge_cancel_crypto_itc",
    "ix3_bridge_cancel_crypto_mc",
    "itc.exchange.convert",
    "itc.exchange.crypto",
})

# --- Canonical calendar-day stats (scoreboard + track-blockchain) ---

def _sum_musicchain_itc_delta(start, end, *, reasons=None, exclude_reasons=None) -> float:
    """Sum MusicChainLog.itc_delta for [start, end), optionally filtered by reason."""
    start, end = normalize_scoreboard_bounds(start, end)
    q = db.session.query(func.coalesce(func.sum(MusicChainLog.itc_delta), 0)).filter(
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end,
    )
    if reasons is not None:
        q = q.filter(MusicChainLog.reason.in_(tuple(reasons)))
    if exclude_reasons:
        q = q.filter(~MusicChainLog.reason.in_(tuple(exclude_reasons)))
    return float(q.scalar() or 0.0)


def bounds_for_calendar_day(day: date | None = None) -> Tuple[Any, Any]:
    """Naive UTC [start, end) window for one Europe/Berlin calendar day."""
    d = day or today_berlin()
    return berlin_day_bounds_naive(d)


def normalize_scoreboard_bounds(start, end) -> Tuple[Any, Any]:
    """Ensure UTC-naive bounds for SQL timestamp filters (legacy aware values)."""
    return naive_utc(start), naive_utc(end)


def count_tinteractions(start, end, interaction_type: str) -> int:
    start, end = normalize_scoreboard_bounds(start, end)
    return int(
        db.session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.timestamp >= start,
            TInteraction.timestamp < end,
            TInteraction.interaction_type == interaction_type,
        )
        .scalar()
        or 0
    )


def count_tinteractions_all(start, end) -> int:
    """All TInteraction rows in the calendar-day window."""
    start, end = normalize_scoreboard_bounds(start, end)
    return int(
        db.session.query(func.count(TInteraction.id))
        .filter(
            TInteraction.timestamp >= start,
            TInteraction.timestamp < end,
        )
        .scalar()
        or 0
    )


def count_pinteractions(start, end) -> int:
    """All PInteraction rows in the calendar-day window."""
    start, end = normalize_scoreboard_bounds(start, end)
    return int(
        db.session.query(func.count(PInteraction.id))
        .filter(
            PInteraction.timestamp >= start,
            PInteraction.timestamp < end,
        )
        .scalar()
        or 0
    )


def _playtime_json_expr():
    """delta_playtime (listen_summary) or playtime_seconds (listen_* txs)."""
    return cast(
        func.coalesce(
            func.json_extract(TransactionModel.data, "$.delta_playtime"),
            func.json_extract(TransactionModel.data, "$.playtime_seconds"),
        ),
        Float,
    )


def sum_listen_playtime_seconds(start, end) -> float:
    """
    Committed track playtime for [start, end).

    Primary: listen_summary.delta_playtime.
    Fallback: listen_listener.playtime_seconds when summary rows are missing/zero.
    """
    start, end = normalize_scoreboard_bounds(start, end)
    play_expr = _playtime_json_expr()

    summary_pt = (
        db.session.query(func.coalesce(func.sum(play_expr), 0.0))
        .filter(
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        )
        .scalar()
        or 0.0
    )
    if float(summary_pt) > 0:
        return float(summary_pt)

    listener_pt = (
        db.session.query(func.coalesce(func.sum(play_expr), 0.0))
        .filter(
            TransactionModel.tx_type == "listen_listener",
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        )
        .scalar()
        or 0.0
    )
    return float(listener_pt)


def sum_pending_listen_playtime_seconds(start, end) -> float:
    """Playtime recorded in UserListening but not yet minted to listen_summary."""
    from blockchain_models import UserListening

    start, end = normalize_scoreboard_bounds(start, end)
    pending = (
        db.session.query(func.coalesce(func.sum(UserListening.paused_pending_playtime), 0.0))
        .filter(
            UserListening.last_listen_at.isnot(None),
            UserListening.last_listen_at >= start,
            UserListening.last_listen_at < end,
        )
        .scalar()
        or 0.0
    )
    return float(pending)


def tinteraction_breakdown(start, end) -> Dict[str, int]:
    likes = count_tinteractions(start, end, "like")
    boosts = count_tinteractions(start, end, "boost")
    follows = count_tinteractions(start, end, "follow")
    downloads = count_tinteractions(start, end, "download")
    comments = count_tinteractions(start, end, "comment")
    return {
        "likes": likes,
        "boosts": boosts,
        "follows": follows,
        "downloads": downloads,
        "comments": comments,
        "tia_total": likes + boosts + follows + downloads + comments,
    }


def rollup_interactions(
    *,
    tia_count: int,
    pia_count: int,
    pentablock_interactions: int,
    live_interactions: int,
) -> int:
    """IA's line — TIA + PIA + pentablock interaction blocks + live SIA."""
    return int(tia_count) + int(pia_count) + int(pentablock_interactions) + int(live_interactions)




logger = logging.getLogger(__name__)


def _is_shop_payload(payload):
    if not isinstance(payload, dict):
        return False
    if payload.get("emoji") == "🛒" or payload.get("bundle_name"):
        return True
    return str(payload.get("tx_type") or "").lower() in ("shop", "shop_purchase")


def _leg_gross(payload, prefixes):
    """Sum abs(resource) across naming prefixes (activist_/listener_/etc.)."""
    mccc = fuel = gas = 0.0
    for prefix in prefixes:
        mccc += abs(float(payload.get(f"{prefix}mccc") or 0))
        fuel += abs(float(payload.get(f"{prefix}fuel") or 0))
        gas += abs(float(payload.get(f"{prefix}gas") or 0))
    return mccc, fuel, gas


def _leg_signed(payload, prefixes):
    """Sum signed resource deltas across naming prefixes (listener_/creator_/etc.)."""
    mccc = fuel = gas = 0.0
    for prefix in prefixes:
        mccc += float(payload.get(f"{prefix}mccc") or 0)
        fuel += float(payload.get(f"{prefix}fuel") or 0)
        gas += float(payload.get(f"{prefix}gas") or 0)
    return mccc, fuel, gas


def _signed_three_leg_from_payload(payload):
    """
    Decompose a tx into signed activist, passivist, and chain legs.

    Shop buys remain positive passivist mint only. Listening uses signed listener_
    (often negative FUEL) / creator_ / chain_ fields matching listen_summary txs.
    """
    zero = (0.0, 0.0, 0.0)
    if not isinstance(payload, dict):
        return zero, zero, zero

    if _is_pia_payload(payload):
        legs = _pia_signed_legs_from_payload(payload)
        if legs:
            return legs

    if _is_shop_payload(payload):
        pas = (
            abs(float(payload.get("McCC") or payload.get("mccc_balance") or 0)),
            abs(float(payload.get("FUEL") or payload.get("fuel_balance") or 0)),
            abs(float(payload.get("GAS") or payload.get("gas_balance") or 0)),
        )
        return zero, pas, zero

    activist = _leg_signed(payload, ("activist_", "listener_"))
    passivist = _leg_signed(payload, ("creator_", "passivist_"))
    chain = _leg_signed(payload, ("burned_", "chain_"))
    return activist, passivist, chain


def _gross_three_leg_from_payload(payload):
    """
    Decompose a tx into gross activist, passivist (creator), and MusicChain (chain/burn).

    Naming map:
      activist  ← activist_* or listener_* (consumer / activist role)
      passivist ← creator_* or passivist_* (receiver / creator role)
      chain     ← burned_* or chain_* (MusicChain ledger burn/mint leg)

    Shop buys are pure passivist mint (+) to the buyer; trades are excluded upstream.
    """
    zero = (0.0, 0.0, 0.0)
    if not isinstance(payload, dict):
        return zero, zero, zero

    if _is_shop_payload(payload):
        pas = (
            abs(float(payload.get("McCC") or payload.get("mccc_balance") or 0)),
            abs(float(payload.get("FUEL") or payload.get("fuel_balance") or 0)),
            abs(float(payload.get("GAS") or payload.get("gas_balance") or 0)),
        )
        return zero, pas, zero

    activist = _leg_gross(payload, ("activist_", "listener_"))
    passivist = _leg_gross(payload, ("creator_", "passivist_"))
    chain = _leg_gross(payload, ("burned_", "chain_"))

    if activist == zero and passivist == zero and chain == zero:
        if any(payload.get(k) is not None for k in ("total_mccc", "total_fuel", "total_gas")):
            pas = (
                abs(float(payload.get("total_mccc") or 0)),
                abs(float(payload.get("total_fuel") or 0)),
                abs(float(payload.get("total_gas") or 0)),
            )
            return zero, pas, zero

    return activist, passivist, chain


def _accumulate_role_resources(payload):
    """Signed net MCCC/FUEL/GAS for scoreboard totals (matches on-chain listen_summary)."""
    if not isinstance(payload, dict):
        return 0.0, 0.0, 0.0

    if _is_pia_payload(payload):
        totals = _pia_scoreboard_totals_from_payload(payload)
        if totals:
            return (
                totals["total_mccc"],
                totals["total_fuel"],
                totals["total_gas"],
            )

    if _is_tia_payload(payload):
        if any(payload.get(k) is not None for k in ("total_mccc", "total_fuel", "total_gas")):
            return (
                float(payload.get("total_mccc") or 0),
                float(payload.get("total_fuel") or 0),
                float(payload.get("total_gas") or 0),
            )
        act, pas, chn = _signed_three_leg_from_payload(payload)
        return act[0] + pas[0] + chn[0], act[1] + pas[1] + chn[1], act[2] + pas[2]

    if _is_shop_payload(payload):
        _, pas, _ = _signed_three_leg_from_payload(payload)
        return pas

    if str(payload.get("type") or "").lower() == "listen_summary":
        return (
            float(payload.get("total_mccc") or payload.get("McCC") or 0),
            float(payload.get("total_fuel") or payload.get("FUEL") or 0),
            float(payload.get("total_gas") or payload.get("GAS") or 0),
        )

    act, pas, chn = _signed_three_leg_from_payload(payload)
    mccc = act[0] + pas[0] + chn[0]
    fuel = act[1] + pas[1] + chn[1]
    gas = act[2] + pas[2] + chn[2]

    if mccc == 0.0 and fuel == 0.0 and gas == 0.0:
        if any(payload.get(k) is not None for k in ("total_mccc", "total_fuel", "total_gas")):
            return (
                float(payload.get("total_mccc") or 0),
                float(payload.get("total_fuel") or 0),
                float(payload.get("total_gas") or 0),
            )

    return mccc, fuel, gas


def _add_three_leg_buckets(target, payload):
    """Accumulate signed activist/passivist/chain buckets from one payload."""
    act, pas, chn = _signed_three_leg_from_payload(payload)
    for idx, leg in enumerate(("activist", "passivist", "chain")):
        src = (act, pas, chn)[idx]
        target[f"{leg}_mccc"] += src[0]
        target[f"{leg}_fuel"] += src[1]
        target[f"{leg}_gas"] += src[2]


def _pia_interaction_type_from_payload(payload, tx_type: str | None = None) -> str | None:
    """Resolve PIA interaction name from tx payload or tx_type (pinteraction_stalk)."""
    if not isinstance(payload, dict):
        return None
    itype = payload.get("interaction") or payload.get("interaction_type")
    if itype:
        return str(itype)
    tx_name = str(tx_type or payload.get("tx_type") or "")
    if tx_name.startswith("pinteraction_"):
        return tx_name[len("pinteraction_") :]
    return None


def _pia_scoreboard_totals_from_payload(payload, tx_type: str | None = None):
    """Signed net McCC/FUEL/GAS for one PIA tx payload."""
    itype = _pia_interaction_type_from_payload(payload, tx_type)
    if not itype:
        return None
    try:
        from routes.interactions.pia_economics import (
            compute_pinteraction_flows,
            get_pinteraction_scoreboard_totals,
        )

        return get_pinteraction_scoreboard_totals(compute_pinteraction_flows(itype))
    except Exception:
        return None


def _pia_signed_legs_from_payload(payload, tx_type: str | None = None):
    """Signed activist/creator/chain tuples for one PIA payload."""
    itype = _pia_interaction_type_from_payload(payload, tx_type)
    if not itype:
        return None
    try:
        from routes.interactions.pia_economics import (
            compute_pinteraction_flows,
            get_pinteraction_signed_legs,
        )

        legs = get_pinteraction_signed_legs(compute_pinteraction_flows(itype))
        zero = (0.0, 0.0, 0.0)
        return (
            (legs["activist"]["mccc"], legs["activist"]["fuel"], legs["activist"]["gas"]),
            (legs["creator"]["mccc"], legs["creator"]["fuel"], legs["creator"]["gas"]),
            (legs["chain"]["mccc"], legs["chain"]["fuel"], legs["chain"]["gas"]),
        )
    except Exception:
        return None


def _is_pia_payload(payload):
    if not isinstance(payload, dict):
        return False
    tx_type = str(payload.get("tx_type") or "")
    if tx_type.startswith("pinteraction_"):
        return True
    if payload.get("source") == "pinteraction":
        return True
    if payload.get("PIA") is not None and "activist_fuel" in payload:
        return True
    return False


def _is_tia_payload(payload):
    if not isinstance(payload, dict):
        return False
    tx_type = str(payload.get("tx_type") or "")
    if tx_type.startswith("tinteraction_"):
        return True
    if payload.get("source") == "tinteraction":
        return True
    if payload.get("TIA") is not None and (
        "activist_fuel" in payload or "listener_fuel" in payload
    ):
        return True
    return False


def _interaction_tx_payload(tx):
    """Normalize a block tx dict for PIA/TIA detection (handles TransactionModel.to_dict shape)."""
    if not isinstance(tx, dict):
        return {}
    if _is_pia_payload(tx) or _is_tia_payload(tx):
        return tx
    nested = tx.get("data")
    if isinstance(nested, str):
        try:
            nested = json.loads(nested)
        except Exception:
            nested = {}
    if isinstance(nested, dict):
        merged = dict(nested)
        merged.setdefault("tx_type", tx.get("tx_type"))
        return merged
    return tx


def _pentablock_interaction_count_from_blob(data_blob):
    """
    Count interaction txs from mined pentablock batches only.

    Per-PIA/TIA interaction blocks are excluded here; those roll up via
    PInteraction/TInteraction table counts in rollup_interactions().
    """
    if not data_blob:
        return 0
    try:
        payload = json.loads(data_blob)
    except Exception:
        return 0

    if isinstance(payload, list):
        return len(payload)

    if not isinstance(payload, dict):
        return 0

    transactions = payload.get("transactions")
    if isinstance(transactions, list) and transactions:
        non_pia_tia = [
            tx for tx in transactions
            if isinstance(tx, dict)
            and not _is_pia_payload(_interaction_tx_payload(tx))
            and not _is_tia_payload(_interaction_tx_payload(tx))
        ]
        return len(non_pia_tia)

    if _is_pia_payload(payload) or _is_tia_payload(payload):
        return 0
    return 1


def invalidate_scoreboard_daily_cache():
    """Drop in-process daily aggregation cache (e.g. after a new PIA/TIA)."""
    cache = getattr(aggregate_daily_data, "_cache", None)
    if isinstance(cache, dict):
        cache.clear()


def _accumulate_cash_claim_resources(start, end, generation_legs=None):
    """
    Sum McCC/FUEL/GAS from cash-claim blocks (daily/generation/combined).

    Matches monolith ``aggregate_cash_claim_data`` — rewards live under
    block.data.rewards.{daily,generation,total}, not a transactions[] list.
    """
    claims_mccc = claims_fuel = claims_gas = 0.0

    rows = db.session.query(_BlockModel.data, _BlockModel.block_type).filter(
        _BlockModel.block_type.in_(["daily", "generation", "daily_and_generation"]),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end,
    ).all()

    for data, block_type in rows:
        if not data:
            continue
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if not isinstance(payload, dict):
                continue
            rewards = payload.get("rewards") or {}
            daily = rewards.get("daily") or {}
            generation = rewards.get("generation") or {}
            total = rewards.get("total") or {}

            if block_type == "daily":
                dm, df, dg = (
                    float(daily.get("McCC") or 0),
                    float(daily.get("FUEL") or 0),
                    float(daily.get("GAS") or 0),
                )
            elif block_type == "generation":
                dm, df, dg = (
                    float(generation.get("McCC") or 0),
                    float(generation.get("FUEL") or 0),
                    float(generation.get("GAS") or 0),
                )
            else:
                dm, df, dg = (
                    float(total.get("McCC") or 0),
                    float(total.get("FUEL") or 0),
                    float(total.get("GAS") or 0),
                )

            claims_mccc += dm
            claims_fuel += df
            claims_gas += dg
            if generation_legs is not None:
                generation_legs["passivist_mccc"] += dm
                generation_legs["passivist_fuel"] += df
                generation_legs["passivist_gas"] += dg
        except Exception as exc:
            logger.warning("Cash claim block parse error: %s", exc)

    # Authoritative amounts from reward txs (block payload is primary; txs fill gaps)
    reward_rows = db.session.query(
        TransactionModel.tx_type,
        TransactionModel.amount,
    ).filter(
        TransactionModel.tx_type.like("reward_%"),
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end,
    ).all()

    tx_mccc = tx_fuel = tx_gas = 0.0
    for tx_type, amount in reward_rows:
        val = float(amount or 0)
        t = (tx_type or "").lower()
        if "mccc" in t:
            tx_mccc += val
        elif "fuel" in t:
            tx_fuel += val
        elif "gas" in t:
            tx_gas += val

    if tx_mccc or tx_fuel or tx_gas:
        if not (claims_mccc or claims_fuel or claims_gas):
            claims_mccc, claims_fuel, claims_gas = tx_mccc, tx_fuel, tx_gas
            if generation_legs is not None:
                generation_legs["passivist_mccc"] += tx_mccc
                generation_legs["passivist_fuel"] += tx_fuel
                generation_legs["passivist_gas"] += tx_gas

    return claims_mccc, claims_fuel, claims_gas


def _session_watch_seconds_from_tx(tx):
    """Extract watch seconds from legacy or live_session watchtime block txs."""
    if not isinstance(tx, dict):
        return 0.0
    try:
        direct = float(tx.get("seconds_delta") or tx.get("seconds") or 0.0)
    except (TypeError, ValueError):
        direct = 0.0
    if direct > 0:
        return direct

    data = tx.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            data = {}
    if isinstance(data, dict):
        try:
            return float(data.get("watch_time_seconds") or 0.0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _session_playtime_from_transaction_rows(start, end):
    """
    Sum viewer watchtime from TransactionModel when BlockModel block_type filters miss rows.
    Uses viewer txs only to avoid triple-counting host/summary legs.
    """
    rows = db.session.query(
        TransactionModel.data,
        TransactionModel.tx_type,
        TransactionModel.user_id,
    ).filter(
        TransactionModel.tx_type.like("live_session_watchtime_viewer%"),
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end,
    ).all()

    playtime = 0.0
    listens = 0
    watchers = set()
    for data, tx_type, user_id in rows:
        payload = data
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                payload = {}
        if not isinstance(payload, dict):
            continue
        payload = dict(payload)
        payload.setdefault("tx_type", tx_type)
        if payload.get("user_id") is None and user_id is not None:
            payload["user_id"] = user_id
        seconds = _session_watch_seconds_from_tx(payload)
        if seconds <= 0:
            continue
        playtime += seconds
        listens += 1
        watcher_id = payload.get("user_id") or payload.get("viewer_id")
        nested = payload.get("data")
        if isinstance(nested, dict) and watcher_id is None:
            watcher_id = nested.get("viewer_id")
        if watcher_id is not None:
            try:
                watchers.add(int(str(watcher_id)))
            except ValueError:
                pass
    return playtime, listens, watchers


def _best_session_watch_tx(transactions):
    """Pick one tx per watchtime block to avoid triple-counting viewer/host/summary."""
    for preferred in ("live_session_watchtime_summary", "live_session_watchtime_viewer"):
        for tx in transactions:
            if str(tx.get("tx_type") or "").lower() == preferred:
                return tx
    for tx in transactions:
        if _session_watch_seconds_from_tx(tx) > 0:
            return tx
    return None


def _accumulate_session_watch_tx(tx, session_playtime_chain, session_listens_chain, session_watchers_chain):
    seconds = _session_watch_seconds_from_tx(tx)
    if seconds <= 0:
        return session_playtime_chain, session_listens_chain
    session_playtime_chain += seconds
    session_listens_chain += 1
    watcher_id = tx.get("user_id") or tx.get("viewer_id")
    if watcher_id is None:
        data = tx.get("data")
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                data = {}
        if isinstance(data, dict):
            watcher_id = data.get("viewer_id")
    if watcher_id is not None:
        try:
            session_watchers_chain.add(int(str(watcher_id)))
        except ValueError:
            pass
    return session_playtime_chain, session_listens_chain


def _tx_payload_dict(tx):
    if not isinstance(tx, dict):
        return {}
    data = tx.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            data = {}
    return data if isinstance(data, dict) else {}


def _live_sia_points_from_tx(tx):
    """Extract SIA/live points from legacy or live_session sia block txs."""
    if not isinstance(tx, dict):
        return 0.0
    try:
        from live_session_economics import sia_points_from_tx_payload
    except ImportError:
        sia_points_from_tx_payload = None

    payload = _tx_payload_dict(tx)
    if sia_points_from_tx_payload and payload:
        pts = sia_points_from_tx_payload(payload)
        if pts > 0:
            return pts

    tx_type = str(tx.get("tx_type") or tx.get("type") or "").lower()
    for interaction in ("love", "boost", "tip"):
        if interaction in tx_type and sia_points_from_tx_payload:
            return sia_points_from_tx_payload(payload, interaction)

    try:
        return float(tx.get("sia_points") or tx.get("points") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _is_live_sia_viewer_tx(tx):
    if not isinstance(tx, dict):
        return False
    tx_type = str(tx.get("tx_type") or "").lower()
    if tx_type.startswith("live_session_sia_viewer"):
        return True
    if tx_type in ("love", "boost", "tip"):
        return True
    if "host" in tx_type:
        return False
    payload = _tx_payload_dict(tx)
    return payload.get("interaction") in ("love", "boost", "tip")


def _best_live_sia_tx(transactions):
    """Pick one tx per SIA block to avoid double-counting viewer/host legs."""
    for tx in transactions:
        if _is_live_sia_viewer_tx(tx):
            return tx
    for tx in transactions:
        if _live_sia_points_from_tx(tx) > 0:
            return tx
    return None


def _accumulate_live_sia_block(transactions, live_interactions_chain, live_interaction_points_chain):
    if not transactions:
        return live_interactions_chain, live_interaction_points_chain

    tx = _best_live_sia_tx(transactions)
    if tx is not None:
        points = _live_sia_points_from_tx(tx)
        live_interactions_chain += 1
        live_interaction_points_chain += points if points > 0 else 1.0
        return live_interactions_chain, live_interaction_points_chain

    for tx in transactions:
        points = _live_sia_points_from_tx(tx)
        if points > 0:
            live_interactions_chain += 1
            live_interaction_points_chain += points
    return live_interactions_chain, live_interaction_points_chain


def _iter_block_transactions(data_blob):
    if not data_blob:
        return []
    try:
        block_payload = json.loads(data_blob)
    except Exception:
        return []

    if isinstance(block_payload, dict):
        transactions = block_payload.get("transactions") or []
    elif isinstance(block_payload, list):
        transactions = block_payload
    else:
        transactions = []

    if isinstance(transactions, dict):
        transactions = [transactions]

    return transactions if isinstance(transactions, list) else []


def _shop_payload_from_tx(tx):
    """Normalize shop bundle dict from block tx or TransactionModel-shaped tx."""
    if not isinstance(tx, dict):
        return None

    data = tx.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            data = {}
    if isinstance(data, dict) and _is_shop_payload(data):
        return data
    if _is_shop_payload(tx):
        return tx
    return None


def _accumulate_shop_payload(payload, shop_mccc, shop_fuel, shop_gas, generation_legs):
    act, pas, chn = _gross_three_leg_from_payload(payload)
    shop_mccc += pas[0]
    shop_fuel += pas[1]
    shop_gas += pas[2]
    _add_three_leg_buckets(generation_legs, payload)
    return shop_mccc, shop_fuel, shop_gas


def compute_interaction_total(data):
    """Single interaction rollup (TIA + PIA + SIA + AIA + live sessions)."""
    sia = int(data.get("sia_count") or data.get("live_interactions") or 0)
    return int(
        int(data.get("tia_count") or 0)
        + int(data.get("pia_count") or 0)
        + int(data.get("aia_exchanges") or 0)
        + int(data.get("aia_views") or 0)
        + int(data.get("live_sessions") or 0)
        + sia
    )


def _daily_interaction_engagement(day: Dict[str, Any]) -> float:
    """Platform engagement input — mirrors user effectivity weights."""
    interaction_total = day.get("interaction_total")
    if interaction_total is None:
        interaction_total = compute_interaction_total(day)
    return (
        float(interaction_total or 0) * 0.82
        + float(day.get("listens") or 0) * 0.35
        + float(day.get("tracks") or 0) * 0.55
        + float(day.get("logins") or 0) * 0.12
    )


def _daily_resource_raw(day: Dict[str, Any]) -> float:
    """Platform resource output — mirrors user efficienz weights."""
    return (
        float(day.get("mccc") or 0) * 1.67
        + float(day.get("fuel") or 0) * 0.91
        + float(day.get("gas") or 0) * 0.74
        + float(day.get("itc") or 0) * 2.10
    )


def compute_daily_platform_effectificienty(day: Dict[str, Any]) -> Dict[str, float]:
    """Daily platform effectificienty (engagement × resource yield)."""
    interaction_raw = _daily_interaction_engagement(day)
    resource_raw = _daily_resource_raw(day)
    playtime_hours = max(float(day.get("playtime") or 0) / 3600.0, 0.25)
    logins = max(float(day.get("logins") or 0), 1.0)

    effectivity = interaction_raw / logins
    efficienz = resource_raw / playtime_hours
    if resource_raw <= 0 and interaction_raw <= 0:
        composite = 0.0
    else:
        composite = (max(effectivity, 0.0) ** 0.55) * (max(efficienz, 0.0) ** 0.45)

    return {
        "effectificienty": round(composite, 6),
        "effectivity": round(effectivity, 6),
        "efficienz": round(efficienz, 6),
    }


def enrich_scoreboard_progression(progression: list) -> list:
    """Attach daily effectificienty and day-over-day delta (vs prior calendar day)."""
    enriched = []
    prev_score = None
    for day in progression:
        scores = compute_daily_platform_effectificienty(day)
        entry = {**day, **scores}
        if prev_score is not None:
            delta = scores["effectificienty"] - prev_score
            if prev_score:
                delta_pct = (delta / prev_score) * 100.0
            else:
                delta_pct = 100.0 if scores["effectificienty"] > 0 else 0.0
            entry["effectificienty_delta"] = round(delta, 6)
            entry["effectificienty_delta_pct"] = round(delta_pct, 2)
        else:
            entry["effectificienty_delta"] = None
            entry["effectificienty_delta_pct"] = None
        prev_score = scores["effectificienty"]
        enriched.append(entry)
    return enriched


def effectificienty_delta_vs_prior(current_score: float, prior_score: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
    """Return (delta, delta_pct) vs prior day score."""
    if prior_score is None:
        return None, None
    delta = round(current_score - prior_score, 6)
    if prior_score:
        delta_pct = round((delta / prior_score) * 100.0, 2)
    else:
        delta_pct = 100.0 if current_score > 0 else 0.0
    return delta, delta_pct


def attach_today_effectificienty(today_data: Dict[str, Any], progression: list) -> Dict[str, Any]:
    """Compute today's platform effectificienty + delta vs yesterday (for daily summary only)."""
    scores = compute_daily_platform_effectificienty(today_data)
    prior_score = None
    if len(progression) >= 2:
        prior = progression[-2]
        if prior.get("effectificienty") is not None:
            prior_score = float(prior["effectificienty"])
        else:
            prior_score = compute_daily_platform_effectificienty(prior)["effectificienty"]
    delta, delta_pct = effectificienty_delta_vs_prior(scores["effectificienty"], prior_score)
    today_data = {
        **today_data,
        **scores,
        "effectificienty_delta": delta,
        "effectificienty_delta_pct": delta_pct,
    }
    return today_data


def persist_scoreboard_effectificienty(target_date, totals: Dict[str, Any]) -> None:
    """Store effectificienty fields on the scoreboard history row (display stays on today only)."""
    _ensure_scoreboard_history_table()
    scores = compute_daily_platform_effectificienty(totals)
    prior_row = (
        ScoreBoardHistory.query.filter_by(date=target_date - timedelta(days=1)).first()
        if target_date else None
    )
    prior_score = float(getattr(prior_row, "effectificienty", 0) or 0) if prior_row else None
    delta, _delta_pct = effectificienty_delta_vs_prior(scores["effectificienty"], prior_score)
    payload = {
        **totals,
        **scores,
        "effectificienty_delta": delta if delta is not None else 0.0,
    }
    _upsert_scoreboard_history_entry(target_date, payload)
    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("persist_scoreboard_effectificienty failed for %s: %s", target_date, exc)


_SCOREBOARD_ACCUM_INT_KEYS = (
    "tracks", "logins", "claims", "listens", "trades", "shop_purchases",
    "trade_delta_pia", "trade_delta_tia",
)
_SCOREBOARD_ACCUM_FLOAT_KEYS = (
    "playtime", "live_points", "fuel", "gas", "mccc", "itc",
    "trade_delta_mccc", "trade_delta_fuel", "trade_delta_gas", "trade_delta_itc",
)


def accumulate_scoreboard_window(progression: list) -> Dict[str, Any]:
    """Sum the rolling window and compute window-level effectificienty."""
    totals: Dict[str, Any] = {"days": len(progression)}
    for key in _SCOREBOARD_ACCUM_INT_KEYS:
        totals[key] = sum(int(d.get(key) or 0) for d in progression)
    for key in _SCOREBOARD_ACCUM_FLOAT_KEYS:
        totals[key] = sum(float(d.get(key) or 0) for d in progression)
    totals["interaction_total"] = sum(
        int(d.get("interaction_total") if d.get("interaction_total") is not None else compute_interaction_total(d))
        for d in progression
    )
    return totals


def finalize_scoreboard_progression(progression: list, today_data: Dict[str, Any], *, days: int = 31) -> list:
    """Dedupe dates, inject live today, keep exactly `days` rows (no per-day eff in UI)."""
    today_str = today_berlin().strftime("%Y-%m-%d")
    by_date: Dict[str, Dict[str, Any]] = {}
    for row in progression:
        if row.get("date"):
            by_date[str(row["date"])] = row
    by_date[today_str] = {"date": today_str, **today_data}
    ordered = [by_date[d] for d in sorted(by_date.keys())]
    if len(ordered) > days:
        ordered = ordered[-days:]
    elif len(ordered) < days:
        ordered = fill_missing_days(ordered, days=days)
        by_date = {r["date"]: r for r in ordered}
        by_date[today_str] = {"date": today_str, **today_data}
        ordered = [by_date[d] for d in sorted(by_date.keys())][-days:]
    return enrich_scoreboard_progression(ordered)


def _ensure_scoreboard_effectificienty_columns():
    """Add effectificienty columns to scoreboard history if missing (live DBs)."""
    from sqlalchemy import text

    for col, typedef in (
        ("effectificienty", "FLOAT DEFAULT 0"),
        ("effectificienty_delta", "FLOAT DEFAULT 0"),
    ):
        try:
            db.session.execute(
                text(f"ALTER TABLE scoreboard_history_new ADD COLUMN {col} {typedef}")
            )
            db.session.commit()
        except Exception:
            db.session.rollback()


def _ensure_scoreboard_history_table():
    try:
        ScoreBoardHistory.__table__.create(bind=db.engine, checkfirst=True)
        _ensure_scoreboard_effectificienty_columns()
    except Exception as exc:
        logger.warning("ScoreBoardHistory table ensure failed: %s", exc)


def _upsert_scoreboard_history_entry(target_date, totals):
    _ensure_scoreboard_history_table()
    entry = ScoreBoardHistory.query.filter_by(date=target_date).first()
    created = entry is None
    if created:
        entry = ScoreBoardHistory(date=target_date)
        db.session.add(entry)
    itc_total_value = float(totals.get("itc") or 0.0)
    entry.itc = int(round(itc_total_value))
    if hasattr(entry, "itc_total"):
        entry.itc_total = itc_total_value
    for key, value in totals.items():
        if key.startswith('_') or key == 'date' or key == 'itc':
            continue
        if hasattr(entry, key):
            setattr(entry, key, value)
    return entry, created


def scoreboard_history_row_to_dict(h):
    row = {
        "date": h.date.strftime('%Y-%m-%d'),
        "logins": h.logins,
        "interactions": h.interactions,
        "playtime": h.playtime,
        "playtime_live": getattr(h, 'playtime_live', 0.0),
        "live_watch_seconds": getattr(h, 'playtime_live', 0.0),
        "tracks": getattr(h, 'tracks', 0),
        "trades": getattr(h, 'trades', 0),
        "claims": getattr(h, 'claims', 0),
        "listens": getattr(h, 'listens', 0),
        "session_listens": getattr(h, 'session_listens', 0),
        "listens_sessions": getattr(h, 'session_listens', 0),
        "live_sessions": getattr(h, 'live_sessions', 0),
        "live_interactions": getattr(h, 'live_interactions', 0),
        "sia_count": getattr(h, 'sia_count', getattr(h, 'live_interactions', 0)),
        "live_watchers": getattr(h, 'live_watchers', 0),
        "live_watch_viewers": getattr(h, 'live_watchers', 0),
        "live_points": getattr(h, 'live_points', 0.0),
        "aia_exchanges": getattr(h, 'aia_exchanges', 0),
        "aia_views": getattr(h, 'aia_views', 0),
        "aia_mccc": getattr(h, 'aia_mccc', 0.0),
        "aia_fuel": getattr(h, 'aia_fuel', 0.0),
        "aia_gas": getattr(h, 'aia_gas', 0.0),
        "session_playtime": getattr(h, 'session_playtime', 0.0),
        "fuel": h.fuel,
        "gas": h.gas,
        "mccc": h.mccc,
        "itc": getattr(h, "itc_total", getattr(h, "itc", 0.0)),
        "tia_count": getattr(h, 'tia_count', 0),
        "shop_purchases": getattr(h, 'shop_purchases', 0),
        "claims_1day": getattr(h, 'claims_1day', 0),
        "claims_3day": getattr(h, 'claims_3day', 0),
        "listens_mccc": getattr(h, 'listens_mccc', 0.0),
        "listens_fuel": getattr(h, 'listens_fuel', 0.0),
        "listens_gas": getattr(h, 'listens_gas', 0.0),
        "listens_itc": getattr(h, 'listens_itc', 0.0),
        "interactions_mccc": getattr(h, 'interactions_mccc', 0.0),
        "interactions_fuel": getattr(h, 'interactions_fuel', 0.0),
        "interactions_gas": getattr(h, 'interactions_gas', 0.0),
        "interactions_itc": getattr(h, 'interactions_itc', 0.0),
        "tracks_mccc": getattr(h, 'tracks_mccc', 0.0),
        "tracks_fuel": getattr(h, 'tracks_fuel', 0.0),
        "tracks_gas": getattr(h, 'tracks_gas', 0.0),
        "tracks_itc": getattr(h, 'tracks_itc', 0.0),
        "live_mccc": getattr(h, 'live_mccc', 0.0),
        "live_fuel": getattr(h, 'live_fuel', 0.0),
        "live_gas": getattr(h, 'live_gas', 0.0),
        "live_itc": getattr(h, 'live_itc', 0.0),
        "claims_mccc": getattr(h, 'claims_mccc', 0.0),
        "claims_fuel": getattr(h, 'claims_fuel', 0.0),
        "claims_gas": getattr(h, 'claims_gas', 0.0),
        "claims_itc": getattr(h, 'claims_itc', 0.0),
        "tia_mccc": getattr(h, 'tia_mccc', 0.0),
        "tia_fuel": getattr(h, 'tia_fuel', 0.0),
        "tia_gas": getattr(h, 'tia_gas', 0.0),
        "tia_itc": getattr(h, 'tia_itc', 0.0),
        "playtime_tracks": getattr(h, 'playtime_tracks', 0.0),
        "playtime_ads": getattr(h, 'playtime_ads', 0.0),
        "pia_count": getattr(h, 'pia_count', 0),
        "effectificienty": float(getattr(h, "effectificienty", 0) or 0),
        "effectificienty_delta": float(getattr(h, "effectificienty_delta", 0) or 0),
    }
    row["interaction_total"] = compute_interaction_total(row)
    return row

def get_today_bounds():
    return bounds_for_calendar_day(None)


def aggregate_daily_data(start, end, active_only=False, silent=False, use_cache=True):
    """Aggregate daily MusicChain stats with caching."""
    start, end = normalize_scoreboard_bounds(start, end)

    # Simple cache key based on time range
    cache_key = f"daily_data_{start.isoformat()}_{end.isoformat()}"
    current_start, current_end = bounds_for_calendar_day()
    is_current_day = (start, end) == normalize_scoreboard_bounds(current_start, current_end)
    
    # Never serve process-local cache copies for the live calendar day.
    now = utc_now_naive()
    if use_cache and not is_current_day and hasattr(aggregate_daily_data, '_cache') and cache_key in aggregate_daily_data._cache:
        cached_data, cached_time = aggregate_daily_data._cache[cache_key]
        if (now - cached_time).total_seconds() < 300:  # 5 minutes cache
            if not silent:
                print(f"📋 Using cached daily data for {start.date()}")
            return cached_data
    
    # Initialize cache if not exists
    if not hasattr(aggregate_daily_data, '_cache'):
        aggregate_daily_data._cache = {}
    
    # Initialize variables to prevent undefined errors
    total_listens = 0
    
    # --- Active users ---
    user_query = db.session.query(User)
    if active_only:
        user_query = user_query.join(UserSession).filter(UserSession.active == True)

    logins = (
        user_query.filter(User.last_login >= start, User.last_login < end).count()
        if not active_only else user_query.count() or 0
    )

    # --- Blockchain interactions (pentablock interaction blocks only; TIA/PIA added at rollup) ---
    pentablock_interactions = 0
    interaction_blocks = db.session.query(_BlockModel.data).filter(
        _BlockModel.block_type == "interactions",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()
    for (data,) in interaction_blocks:
        pentablock_interactions += _pentablock_interaction_count_from_blob(data)

    # --- Track uploads ---
    tracks = db.session.query(func.count(Track.id)).filter(
        Track.uploaded_at >= start,
        Track.uploaded_at < end
    ).scalar() or 0

    # --- Track playtime (listen_summary delta_playtime; listen_listener fallback) ---
    track_playtime = sum_listen_playtime_seconds(start, end)
    pending_track_playtime = sum_pending_listen_playtime_seconds(start, end)

    # --- Live session interactions ---
    live_interactions = db.session.query(
        func.count(StreamInteraction.id)
    ).filter(
        StreamInteraction.timestamp >= start,
        StreamInteraction.timestamp < end
    ).scalar() or 0

    live_interaction_points = db.session.query(
        func.coalesce(func.sum(StreamInteraction.points), 0.0)
    ).filter(
        StreamInteraction.timestamp >= start,
        StreamInteraction.timestamp < end
    ).scalar() or 0.0

    # live_interactions counted separately; rolled into IA's with TIA/PIA at end

    # --- Live session logs (creation + watch) ---
    live_sessions_created = 0
    live_watch_seconds = 0.0
    live_watch_viewers = set()

    live_log_rows = db.session.query(
        MusicChainLog.reason
    ).filter(
        MusicChainLog.reason.in_([LIVE_SESSION_CREATE_REASON, LIVE_SESSION_WATCH_REASON]),
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).all()

    # Since we don't have data column, just count the reasons
    live_session_creates = 0
    live_session_watches = 0
    for reason, in live_log_rows:
        if reason == LIVE_SESSION_CREATE_REASON:
            live_session_creates += 1
        elif reason == LIVE_SESSION_WATCH_REASON:
            live_session_watches += 1

    # Set live_sessions_created from the count we gathered
    live_sessions_created = live_session_creates
    # We can't get seconds and viewers without data column, so set to 0
    live_watch_seconds = 0.0
    live_watch_viewers = set()

    session_listens_chain = 0
    session_playtime_chain = 0.0
    session_watchers_chain = set()

    live_interactions_chain = 0
    live_interaction_points_chain = 0.0

    session_blocks = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type).in_(LIVE_WATCHTIME_BLOCK_TYPES),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    interaction_blocks = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type).in_(LIVE_SIA_BLOCK_TYPES),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in session_blocks:
        transactions = _iter_block_transactions(data)
        if not transactions:
            continue

        has_watchtime_tx = any(
            str(tx.get("tx_type") or "").lower().startswith("live_session_watchtime")
            for tx in transactions
            if isinstance(tx, dict)
        )
        if has_watchtime_tx:
            tx = _best_session_watch_tx(transactions)
            if tx:
                session_playtime_chain, session_listens_chain = _accumulate_session_watch_tx(
                    tx, session_playtime_chain, session_listens_chain, session_watchers_chain
                )
                watch_pts = _live_sia_points_from_tx(tx)
                if watch_pts > 0:
                    live_interaction_points_chain += watch_pts
        else:
            for tx in transactions:
                session_playtime_chain, session_listens_chain = _accumulate_session_watch_tx(
                    tx, session_playtime_chain, session_listens_chain, session_watchers_chain
                )

    if session_playtime_chain <= 0:
        tx_playtime, tx_listens, tx_watchers = _session_playtime_from_transaction_rows(start, end)
        if tx_playtime > 0:
            session_playtime_chain = tx_playtime
            session_listens_chain = max(session_listens_chain, tx_listens)
            session_watchers_chain.update(tx_watchers)

    for (data,) in interaction_blocks:
        live_interactions_chain, live_interaction_points_chain = _accumulate_live_sia_block(
            _iter_block_transactions(data),
            live_interactions_chain,
            live_interaction_points_chain,
        )

    if live_interactions_chain == 0:
        sia_tx_rows = db.session.query(TransactionModel.data, TransactionModel.tx_type).filter(
            TransactionModel.tx_type.like("live_session_sia_viewer_%"),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        ).all()
        for data, tx_type in sia_tx_rows:
            payload = {}
            if data:
                try:
                    payload = json.loads(data) if isinstance(data, str) else data
                except Exception:
                    payload = {}
            if not isinstance(payload, dict):
                payload = {}
            tx = {"tx_type": tx_type, "data": payload}
            points = _live_sia_points_from_tx(tx)
            live_interactions_chain += 1
            live_interaction_points_chain += points if points > 0 else 1.0

    if live_interaction_points_chain == 0:
        watchtime_tx_rows = db.session.query(TransactionModel.data, TransactionModel.tx_type).filter(
            TransactionModel.tx_type.like("live_session_watchtime_viewer%"),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        ).all()
        for data, tx_type in watchtime_tx_rows:
            payload = {}
            if data:
                try:
                    payload = json.loads(data) if isinstance(data, str) else data
                except Exception:
                    payload = {}
            if not isinstance(payload, dict):
                payload = {}
            tx = {"tx_type": tx_type, "data": payload}
            points = _live_sia_points_from_tx(tx)
            if points > 0:
                live_interaction_points_chain += points

    if session_playtime_chain > 0:
        live_watch_seconds = session_playtime_chain
    if session_watchers_chain:
        live_watch_viewers.update(session_watchers_chain)

    if live_interactions_chain > 0:
        live_interactions = live_interactions_chain
    live_interaction_points = max(
        float(live_interaction_points or 0.0),
        float(live_interaction_points_chain or 0.0),
    )

    # --- AIA Exchange totals (TransactionModel + BlockModel) ---
    aia_exchanges = 0
    aia_views = 0
    aia_mccc = 0.0
    aia_fuel = 0.0
    aia_gas = 0.0

    # From TransactionModel
    aia_tx_rows = db.session.query(TransactionModel.data).filter(
        TransactionModel.tx_type.in_(["aia_exchange_viewer", "aia_exchange_creator"]),
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end
    ).all()

    for (data,) in aia_tx_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            rewards = payload.get("rewards", {})
            aia_exchanges += 1
            aia_mccc += float(rewards.get("mccc", 0.0))
            aia_fuel += float(rewards.get("fuel", 0.0))
            aia_gas += float(rewards.get("gas", 0.0))
        except Exception as e:
            print(f"[⚠️ AIA TX parse error] {e}")

    # From BlockModel (aia_exchange)
    aia_block_rows = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type).like("aia_exchange%"),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in aia_block_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            rewards = payload.get("rewards", {})
            aia_exchanges += 1
            aia_mccc += float(rewards.get("mccc", 0.0))
            aia_fuel += float(rewards.get("fuel", 0.0))
            aia_gas += float(rewards.get("gas", 0.0))
        except Exception as e:
            print(f"[⚠️ AIA Block parse error] {e}")

    # Calculate AIA views from AdvertisingView
    aia_views = db.session.query(func.count(AdvertisingView.id)).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0

    aia_exchange_pairs = aia_exchanges / 2

    # --- Track listens (blockchain commits, not UserListening rows) ---
    from routes.helpers.stats_helpers import count_listening_commits

    listens_music = count_listening_commits(start, end)
    listens = int(listens_music or 0) + int(aia_views or 0) + int(session_listens_chain or 0)

    # --- TIA / PIA table counts (canonical for IA's rollup) ---
    tia_count = count_tinteractions_all(start, end)
    pia_count = count_pinteractions(start, end)

    trade_tx_rows = db.session.query(
        TransactionModel.data,
        TransactionModel.from_user,
        TransactionModel.to_user,
    ).filter(
        TransactionModel.tx_type == "trade_accept",
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end,
    ).all()
    parsed_trade_rows = []
    for tx_data, accepter_id, creator_id in trade_tx_rows:
        if isinstance(tx_data, str):
            try:
                tx_data = json.loads(tx_data)
            except (TypeError, ValueError):
                tx_data = {}
        if isinstance(tx_data, dict):
            parsed_trade_rows.append((tx_data, accepter_id, creator_id))
    trade_delta_totals, trade_delta_per_user = aggregate_signed_trade_deltas(parsed_trade_rows)
    trade_consumed = count_consumed_trade_resources(parsed_trade_rows)
    trade_pia_count = int(trade_consumed.get("pinteraction", 0))
    trade_tia_count = int(trade_consumed.get("tinteraction", 0))
    pia_count += trade_pia_count
    tia_count += trade_tia_count

    interactions = rollup_interactions(
        tia_count=tia_count,
        pia_count=pia_count,
        pentablock_interactions=pentablock_interactions,
        live_interactions=live_interactions,
    )

    # --- Trades (zero-sum swaps; canonical source is on-chain trade blocks) ---
    trades = db.session.query(func.count(_BlockModel.id)).filter(
        func.lower(_BlockModel.block_type) == "trades",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end,
    ).scalar() or 0

    if trades == 0:
        trades = db.session.query(func.count(TransactionModel.id)).filter(
            TransactionModel.tx_type == "trade_accept",
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        ).scalar() or 0

    if trades == 0:
        trades = db.session.query(func.count(TradeHistory.id)).filter(
            TradeHistory.traded_at >= start,
            TradeHistory.traded_at < end,
        ).scalar() or 0

    # --- Cash Claims (separate 1-day, 3-day, and combined) ---
    claims_1day = db.session.query(func.count(_BlockModel.id)).filter(
        _BlockModel.block_type == "daily",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    claims_3day = db.session.query(func.count(_BlockModel.id)).filter(
        _BlockModel.block_type == "generation",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    claims_combined = db.session.query(func.count(_BlockModel.id)).filter(
        _BlockModel.block_type == "daily_and_generation",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    claims = claims_1day + claims_3day + claims_combined

    # --- Advertising Playtime (from AdvertisingView table - ad-block data) ---
    ad_playtime = db.session.query(
        func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0)
    ).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0.0

    # --- Advertising Resources (from AdvertisingView table) ---
    ad_mccc = db.session.query(
        func.coalesce(func.sum(AdvertisingView.reward_mccc), 0.0)
    ).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0.0

    ad_fuel = db.session.query(
        func.coalesce(func.sum(AdvertisingView.reward_fuel), 0.0)
    ).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0.0

    ad_gas = db.session.query(
        func.coalesce(func.sum(AdvertisingView.reward_gas), 0.0)
    ).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0.0

    # --- Resource totals per count type ---
    # Initialize resource accumulators for each count type
    listens_mccc = 0.0
    listens_fuel = 0.0
    listens_gas = 0.0
    listens_itc = 0.0

    interactions_mccc = 0.0
    interactions_fuel = 0.0
    interactions_gas = 0.0
    interactions_itc = 0.0

    tracks_mccc = 0.0
    tracks_fuel = 0.0
    tracks_gas = 0.0
    tracks_itc = 0.0

    live_mccc = 0.0
    live_fuel = 0.0
    live_gas = 0.0
    live_itc = 0.0

    tia_mccc = 0.0
    tia_fuel = 0.0
    tia_gas = 0.0
    tia_itc = 0.0

    pia_mccc = 0.0
    pia_fuel = 0.0
    pia_gas = 0.0
    pia_itc = 0.0

    shop_mccc = 0.0
    shop_fuel = 0.0
    shop_gas = 0.0

    generation_legs = {
        "activist_mccc": 0.0, "activist_fuel": 0.0, "activist_gas": 0.0,
        "passivist_mccc": 0.0, "passivist_fuel": 0.0, "passivist_gas": 0.0,
        "chain_mccc": 0.0, "chain_fuel": 0.0, "chain_gas": 0.0,
    }

    claims_mccc, claims_fuel, claims_gas = _accumulate_cash_claim_resources(
        start, end, generation_legs
    )
    claims_itc = 0.0

    # --- Shop purchases (+ passivist mint; trades intentionally excluded) ---
    # Canonical source: on-chain shop blocks (buy flow writes BlockModel, not ShopPurchase rows).
    shop_purchases = db.session.query(func.count(_BlockModel.id)).filter(
        func.lower(_BlockModel.block_type) == "shop",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end,
    ).scalar() or 0

    shop_block_rows = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type) == "shop",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end,
    ).all()

    for (data,) in shop_block_rows:
        for tx in _iter_block_transactions(data):
            payload = _shop_payload_from_tx(tx)
            if not payload:
                continue
            try:
                shop_mccc, shop_fuel, shop_gas = _accumulate_shop_payload(
                    payload, shop_mccc, shop_fuel, shop_gas, generation_legs
                )
            except Exception as exc:
                print(f"[⚠️ Shop block resource parse error] {exc}")
            break

    if shop_purchases == 0:
        shop_tx_rows = db.session.query(TransactionModel.data).filter(
            TransactionModel.tx_type == "shop",
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
        ).all()
        for (data,) in shop_tx_rows:
            if not data:
                continue
            try:
                payload = json.loads(data) if isinstance(data, str) else data
                if not isinstance(payload, dict):
                    continue
                shop_mccc, shop_fuel, shop_gas = _accumulate_shop_payload(
                    payload, shop_mccc, shop_fuel, shop_gas, generation_legs
                )
                shop_purchases += 1
            except Exception as exc:
                print(f"[⚠️ Shop resource parse error] {exc}")

    if shop_purchases == 0:
        shop_purchases = db.session.query(func.count(UserPurchase.id)).filter(
            UserPurchase.balance_type == "Purchase",
            UserPurchase.created_at >= start,
            UserPurchase.created_at < end,
        ).scalar() or 0

    # --- Resources from listens (TransactionModel listen_summary) ---
    listen_resource_rows = db.session.query(TransactionModel.data).filter(
        TransactionModel.tx_type == "listen_summary",
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end
    ).all()

    for (data,) in listen_resource_rows:
        if not data:
            continue
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if not isinstance(payload, dict):
                continue
            listens_mccc += float(payload.get("total_mccc") or payload.get("McCC") or 0)
            listens_fuel += float(payload.get("total_fuel") or payload.get("FUEL") or 0)
            listens_gas += float(payload.get("total_gas") or payload.get("GAS") or 0)
            _add_three_leg_buckets(generation_legs, payload)
        except Exception as e:
            print(f"[⚠️ Listen resource parse error] {e}")

    # --- Resources from interactions (BlockModel interactions) ---
    interaction_resource_rows = db.session.query(_BlockModel.data).filter(
        _BlockModel.block_type == "interactions",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in interaction_resource_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            if isinstance(payload, list):
                for tx in payload:
                    if not isinstance(tx, dict) or _is_pia_payload(tx) or _is_tia_payload(tx):
                        continue
                    dm, df, dg = _accumulate_role_resources(tx)
                    if dm or df or dg:
                        interactions_mccc += dm
                        interactions_fuel += df
                        interactions_gas += dg
                        _add_three_leg_buckets(generation_legs, tx)
                    else:
                        interactions_mccc += float(tx.get('mccc', 0))
                        interactions_fuel += float(tx.get('fuel', 0))
                        interactions_gas += float(tx.get('gas', 0))
            elif isinstance(payload, dict):
                transactions = payload.get('transactions', [])
                if transactions:
                    for tx in transactions:
                        if not isinstance(tx, dict) or _is_pia_payload(tx) or _is_tia_payload(tx):
                            continue
                        dm, df, dg = _accumulate_role_resources(tx)
                        if dm or df or dg:
                            interactions_mccc += dm
                            interactions_fuel += df
                            interactions_gas += dg
                            _add_three_leg_buckets(generation_legs, tx)
                        else:
                            interactions_mccc += float(tx.get('mccc', 0))
                            interactions_fuel += float(tx.get('fuel', 0))
                            interactions_gas += float(tx.get('gas', 0))
                elif not _is_pia_payload(payload) and not _is_tia_payload(payload):
                    dm, df, dg = _accumulate_role_resources(payload)
                    if dm or df or dg:
                        interactions_mccc += dm
                        interactions_fuel += df
                        interactions_gas += dg
                        _add_three_leg_buckets(generation_legs, payload)
                    else:
                        interactions_mccc += float(payload.get('mccc', 0))
                        interactions_fuel += float(payload.get('fuel', 0))
                        interactions_gas += float(payload.get('gas', 0))
        except Exception as e:
            print(f"[⚠️ Interaction resource parse error] {e}")

    # --- Resources from track uploads (TransactionModel track_upload) ---
    track_resource_rows = db.session.query(TransactionModel.data).filter(
        TransactionModel.tx_type == "track_upload",
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end
    ).all()

    for (data,) in track_resource_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            # Track uploads consume resources (negative values)
            if 'resource_deltas' in payload:
                deltas = payload['resource_deltas']
                for res_key, leg_key in (("mccc", "mccc"), ("fuel", "fuel"), ("gas", "gas")):
                    delta = float(deltas.get(res_key, 0) or 0)
                    if delta < 0:
                        generation_legs[f"activist_{leg_key}"] += abs(delta)
                tracks_fuel += float(deltas.get('fuel', 0))
                tracks_gas += float(deltas.get('gas', 0))
                tracks_mccc += float(deltas.get('mccc', 0))
        except Exception as e:
            print(f"[⚠️ Track resource parse error] {e}")

    # --- Resources from live sessions (SIA interaction blocks) ---
    live_resource_rows = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type).in_(LIVE_SIA_BLOCK_TYPES),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in live_resource_rows:
        if not data:
            continue
        try:
            for tx in _iter_block_transactions(data):
                if not isinstance(tx, dict):
                    continue
                payload = _tx_payload_dict(tx)
                if payload:
                    live_mccc += abs(float(payload.get("viewer_mccc") or payload.get("mccc") or 0))
                    live_fuel += abs(float(payload.get("viewer_fuel") or payload.get("fuel") or 0))
                    live_gas += abs(float(payload.get("viewer_gas") or payload.get("gas") or 0))
                    _add_three_leg_buckets(generation_legs, payload)
                else:
                    live_mccc += float(tx.get('mccc', 0) or 0)
                    live_fuel += float(tx.get('fuel', 0) or 0)
                    live_gas += float(tx.get('gas', 0) or 0)
        except Exception as e:
            print(f"[⚠️ Live resource parse error] {e}")

    # --- Resources from LIVE_SUMMARY_BLOCK (BlockModel LIVE_SESSION_SUMMARY) ---
    live_summary_rows = db.session.query(_BlockModel.data).filter(
        _BlockModel.block_type == "LIVE_SESSION_SUMMARY",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in live_summary_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            transactions = payload.get('transactions', []) if isinstance(payload, dict) else payload if isinstance(payload, list) else []
            for tx in transactions:
                if isinstance(tx, dict):
                    # Add rewards from summary blocks with null safety
                    mccc_val = tx.get('mccc')
                    fuel_val = tx.get('fuel')
                    gas_val = tx.get('gas')
                    live_mccc += float(mccc_val) if mccc_val is not None else 0.0
                    live_fuel += float(fuel_val) if fuel_val is not None else 0.0
                    live_gas += float(gas_val) if gas_val is not None else 0.0
                    # Also check for burned resources with null safety
                    if 'burned' in tx:
                        burned = tx['burned']
                        if isinstance(burned, dict):
                            burned_mccc = burned.get('mccc')
                            burned_fuel = burned.get('fuel')
                            burned_gas = burned.get('gas')
                            live_mccc += float(burned_mccc) if burned_mccc is not None else 0.0
                            live_fuel += float(burned_fuel) if burned_fuel is not None else 0.0
                            live_gas += float(burned_gas) if burned_gas is not None else 0.0
        except Exception as e:
            print(f"[⚠️ Live summary resource parse error] {e}")

    # --- Resources from TIA (on-chain tinteraction txs; signed net like PIA) ---
    tinteraction_resource_rows = db.session.query(
        TransactionModel.data,
        TransactionModel.tx_type,
    ).filter(
        TransactionModel.tx_type.like("tinteraction_%"),
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end,
    ).all()

    for data, tx_type in tinteraction_resource_rows:
        if not data:
            continue
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if not isinstance(payload, dict):
                continue
            payload = dict(payload)
            payload.setdefault("tx_type", tx_type)
            dm, df, dg = _accumulate_role_resources(payload)
            tia_mccc += dm
            tia_fuel += df
            tia_gas += dg
            _add_three_leg_buckets(generation_legs, payload)
        except Exception as e:
            print(f"[⚠️ TIA resource parse error] {e}")

    # --- Resources from PIA (on-chain transaction payloads) ---
    pinteraction_resource_rows = db.session.query(
        TransactionModel.data,
        TransactionModel.tx_type,
    ).filter(
        TransactionModel.tx_type.like('pinteraction_%'),
        TransactionModel.timestamp >= start,
        TransactionModel.timestamp < end
    ).all()

    for data, tx_type in pinteraction_resource_rows:
        if not data:
            continue
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if not isinstance(payload, dict):
                continue
            payload = dict(payload)
            payload.setdefault("tx_type", tx_type)
            dm, df, dg = _accumulate_role_resources(payload)
            pia_mccc += dm
            pia_fuel += df
            pia_gas += dg
            _add_three_leg_buckets(generation_legs, payload)
        except Exception as e:
            print(f"[⚠️ PIA resource parse error] {e}")

    # --- ITC per count type from MusicChainLog ---
    # ITC for listens
    listens_itc = float(db.session.query(
        func.coalesce(func.sum(MusicChainLog.itc_delta), 0)
    ).filter(
        MusicChainLog.reason == "listen",
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).scalar() or 0.0)

    # ITC for interactions
    interactions_itc = float(db.session.query(
        func.coalesce(func.sum(MusicChainLog.itc_delta), 0)
    ).filter(
        MusicChainLog.reason == "interaction",
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).scalar() or 0.0)

    # ITC for live sessions
    live_itc = float(db.session.query(
        func.coalesce(func.sum(MusicChainLog.itc_delta), 0)
    ).filter(
        MusicChainLog.reason.in_([LIVE_SESSION_CREATE_REASON, LIVE_SESSION_WATCH_REASON]),
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).scalar() or 0.0)

    # ITC for claims
    claims_itc = float(db.session.query(
        func.coalesce(func.sum(MusicChainLog.itc_delta), 0)
    ).filter(
        MusicChainLog.reason.in_([
            "daily_claim",
            "generation_claim",
            "claim_reward_daily",
            "claim_reward_generation",
            "claim_reward_both",
        ]),
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).scalar() or 0.0)

    # ITC for PIA
    pia_itc = _sum_musicchain_itc_delta(start, end, reasons=("pinteraction",))

    # Seed-a-Node & network growth (Isystem3 community mints)
    seed_node = {"itc": 0.0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0, "events": 0, "validations": 0}
    try:
        from musicchain.network.community_reward_pipeline import (
            count_seed_node_validations_between,
            sum_community_rewards_between,
        )

        seed_node = sum_community_rewards_between(db.session, start, end)
        seed_node["validations"] = count_seed_node_validations_between(db.session, start, end)
    except Exception:
        seed_node_itc = _sum_musicchain_itc_delta(
            start, end, reasons=("network.node_validated", "network.node_cascade", "network.node_rooted", "network.top313_milestone")
        )
        try:
            from musicchain.network.community_reward_pipeline import (
                _sum_community_tx_resource_between,
            )

            tx_itc = _sum_community_tx_resource_between(db.session, start, end, "itc")
            seed_node_itc = max(float(seed_node_itc), float(tx_itc))
        except Exception:
            pass
        seed_node = {
            "itc": max(0.0, float(seed_node_itc)),
            "mccc": 0.0,
            "fuel": 0.0,
            "gas": 0.0,
            "events": 0,
            "validations": 0,
        }
    seed_node_itc = float(seed_node.get("itc") or 0)
    seed_node_mccc = float(seed_node.get("mccc") or 0)
    seed_node_fuel = float(seed_node.get("fuel") or 0)
    seed_node_gas = float(seed_node.get("gas") or 0)

    # ITC for TIA (burned_TInteraction_* rows when ITC is logged)
    tia_itc = float(
        db.session.query(func.coalesce(func.sum(MusicChainLog.itc_delta), 0))
        .filter(
            MusicChainLog.reason.like("burned_TInteraction%"),
            MusicChainLog.timestamp >= start,
            MusicChainLog.timestamp < end,
        )
        .scalar()
        or 0.0
    )

    # Activity ITC — network generation buckets (excludes bridge/trade transfers).
    activity_itc = (
        float(listens_itc)
        + float(interactions_itc)
        + float(live_itc)
        + float(claims_itc)
        + float(pia_itc)
        + float(tia_itc)
        + float(seed_node_itc)
    )
    transfer_itc = _sum_musicchain_itc_delta(
        start, end, reasons=SCOREBOARD_ITC_TRANSFER_REASONS
    )
    itc_log_total = _sum_musicchain_itc_delta(start, end)
    total_fuel = (
        float(listens_fuel) + float(interactions_fuel) + float(tracks_fuel) + float(live_fuel)
        + float(claims_fuel) + float(tia_fuel) + float(pia_fuel) + float(aia_fuel) + float(ad_fuel)
        + float(shop_fuel) + float(seed_node_fuel)
    )
    total_gas = (
        float(listens_gas) + float(interactions_gas) + float(tracks_gas) + float(live_gas)
        + float(claims_gas) + float(tia_gas) + float(pia_gas) + float(aia_gas) + float(ad_gas)
        + float(shop_gas) + float(seed_node_gas)
    )
    total_mccc = (
        float(listens_mccc) + float(interactions_mccc) + float(tracks_mccc) + float(live_mccc)
        + float(claims_mccc) + float(tia_mccc) + float(pia_mccc) + float(aia_mccc) + float(ad_mccc)
        + float(shop_mccc) + float(seed_node_mccc)
    )
    # --- Total resources (sum of categories + shop; trades excluded — zero-sum swaps) ---
    generation_gross_mccc = (
        generation_legs["activist_mccc"] + generation_legs["passivist_mccc"] + generation_legs["chain_mccc"]
    )
    generation_gross_fuel = (
        generation_legs["activist_fuel"] + generation_legs["passivist_fuel"] + generation_legs["chain_fuel"]
    )
    generation_gross_gas = (
        generation_legs["activist_gas"] + generation_legs["passivist_gas"] + generation_legs["chain_gas"]
    )
    
    # --- Calculate total playtime ---
    playtime_total = track_playtime + pending_track_playtime + ad_playtime + live_watch_seconds

    # Final IA's rollup after all live/SIA adjustments
    interactions = rollup_interactions(
        tia_count=tia_count,
        pia_count=pia_count,
        pentablock_interactions=pentablock_interactions,
        live_interactions=live_interactions,
    )

    # --- Debug print (only if not in web request context) ---
    if not silent:
        try:
            # Check if we're in a request context safely
            from flask import has_request_context
            if not has_request_context():
                print(
                    f"🧱 Daily block {start}–{end} → Logins={logins}, Interactions={interactions} "
                    f"(TIA={tia_count}, PIA={pia_count}, pentablock={pentablock_interactions}, SIA={live_interactions}), "
                    f"AIA_Exchanges={aia_exchange_pairs:.0f}, "
                    f"TrackPlaytime={track_playtime:.2f} (TransactionModel), "
                    f"PendingPlaytime={pending_track_playtime:.2f} (UserListening), "
                    f"AdPlaytime={ad_playtime:.2f}, "
                    f"LivePlaytime={live_watch_seconds:.2f}, SessionPlaytime={session_playtime_chain:.2f}, TotalPlaytime={playtime_total:.2f}, "
                    f"LiveSessions={live_sessions_created}, LiveInteractions={live_interactions}, SessionListens={session_listens_chain}, "
                    f"LivePoints={live_interaction_points:.2f}, "
                    f"MCCC={total_mccc:.6f} (TransactionModel + AIA), "
                    f"Fuel={total_fuel:.6f} (TransactionModel + AIA), "
                    f"Gas={total_gas:.6f} (TransactionModel + AIA), "
                    f"ITC={activity_itc:.6f} (activity buckets + seed_node={seed_node_itc:.6f}; transfer={transfer_itc:.6f}, log_total={itc_log_total:.6f})"
                )
        except Exception:
            # Skip debug print if it causes issues
            pass

    result_data = {
        "logins": int(logins),
        "tracks": int(tracks),
        "interactions": int(interactions),
        "pentablock_interactions": int(pentablock_interactions),
        "aia_exchanges": int(aia_exchange_pairs),
        "playtime": float(playtime_total),
        "playtime_tracks": float(track_playtime),
        "playtime_tracks_pending": float(pending_track_playtime),
        "playtime_ads": float(ad_playtime),
        "playtime_live": float(live_watch_seconds),
        "session_playtime": float(session_playtime_chain),
        "aia_views": int(aia_views),
        "listens": int(listens),
        "listens_music": int(listens_music),
        "session_listens": int(session_listens_chain),
        "listens_sessions": int(session_listens_chain),
        "trades": int(trades),
        "trade_delta_mccc": float(trade_delta_totals.get("mccc", 0.0)),
        "trade_delta_fuel": float(trade_delta_totals.get("fuel", 0.0)),
        "trade_delta_gas": float(trade_delta_totals.get("gas", 0.0)),
        "trade_delta_pinteraction": float(trade_delta_totals.get("pinteraction", 0.0)),
        "trade_delta_tinteraction": float(trade_delta_totals.get("tinteraction", 0.0)),
        "trade_delta_per_user": trade_delta_per_user,
        "trade_pia_count": int(trade_pia_count),
        "trade_tia_count": int(trade_tia_count),
        "claims": int(claims),
        "tia_count": int(tia_count),
        "pia_count": int(pia_count),
        "shop_purchases": int(shop_purchases),
        "shop_mccc": float(shop_mccc),
        "shop_fuel": float(shop_fuel),
        "shop_gas": float(shop_gas),
        "generation_activist_mccc": float(generation_legs["activist_mccc"]),
        "generation_activist_fuel": float(generation_legs["activist_fuel"]),
        "generation_activist_gas": float(generation_legs["activist_gas"]),
        "generation_passivist_mccc": float(generation_legs["passivist_mccc"]),
        "generation_passivist_fuel": float(generation_legs["passivist_fuel"]),
        "generation_passivist_gas": float(generation_legs["passivist_gas"]),
        "generation_chain_mccc": float(generation_legs["chain_mccc"]),
        "generation_chain_fuel": float(generation_legs["chain_fuel"]),
        "generation_chain_gas": float(generation_legs["chain_gas"]),
        "generation_gross_mccc": float(generation_gross_mccc),
        "generation_gross_fuel": float(generation_gross_fuel),
        "generation_gross_gas": float(generation_gross_gas),
        "claims_1day": int(claims_1day),
        "claims_3day": int(claims_3day),
        "fuel": float(total_fuel),
        "gas": float(total_gas),
        "mccc": float(total_mccc),
        "aia_mccc": float(aia_mccc),
        "aia_fuel": float(aia_fuel),
        "aia_gas": float(aia_gas),
        "itc": round(float(activity_itc), 10),
        "itc_activity": round(float(activity_itc), 10),
        "itc_transfer": round(float(transfer_itc), 10),
        "itc_log_total": round(float(itc_log_total), 10),
        "seed_node_itc": round(float(seed_node.get("itc") or 0), 10),
        "seed_node_mccc": round(float(seed_node.get("mccc") or 0), 10),
        "seed_node_fuel": round(float(seed_node.get("fuel") or 0), 10),
        "seed_node_gas": round(float(seed_node.get("gas") or 0), 10),
        "seed_node_events": int(seed_node.get("events") or 0),
        "seed_node_validations": int(seed_node.get("validations") or 0),
        "network_impact_itc": round(float(seed_node.get("itc") or 0), 10),
        "live_sessions": int(live_sessions_created),
        "live_interactions": int(live_interactions),
        "sia_count": int(live_interactions),
        "live_points": float(live_interaction_points),
        "live_watch_seconds": float(live_watch_seconds),
        "live_watch_viewers": int(len(live_watch_viewers)),
        "live_watchers": int(len(live_watch_viewers)),
        # 🔵 Per-count resource values
        "listens_mccc": float(listens_mccc),
        "listens_fuel": float(listens_fuel),
        "listens_gas": float(listens_gas),
        "listens_itc": float(listens_itc),
        "interactions_mccc": float(interactions_mccc),
        "interactions_fuel": float(interactions_fuel),
        "interactions_gas": float(interactions_gas),
        "interactions_itc": float(interactions_itc),
        "tracks_mccc": float(tracks_mccc),
        "tracks_fuel": float(tracks_fuel),
        "tracks_gas": float(tracks_gas),
        "tracks_itc": float(tracks_itc),
        "live_mccc": float(live_mccc),
        "live_fuel": float(live_fuel),
        "live_gas": float(live_gas),
        "live_itc": float(live_itc),
        "claims_mccc": float(claims_mccc),
        "claims_fuel": float(claims_fuel),
        "claims_gas": float(claims_gas),
        "claims_itc": float(claims_itc),
        "tia_mccc": float(tia_mccc),
        "tia_fuel": float(tia_fuel),
        "tia_gas": float(tia_gas),
        "tia_itc": float(tia_itc),
        "pia_mccc": float(pia_mccc),
        "pia_fuel": float(pia_fuel),
        "pia_gas": float(pia_gas),
        "pia_itc": float(pia_itc),
        "aia_itc": 0.0,  # AIA doesn't have ITC yet
        "interaction_total": compute_interaction_total({
            "tia_count": int(tia_count),
            "pia_count": int(pia_count),
            "aia_exchanges": int(aia_exchange_pairs),
            "aia_views": int(aia_views),
            "live_sessions": int(live_sessions_created),
            "sia_count": int(live_interactions),
        }),
        # 🔴 Advertising resources
        "ad_mccc": float(ad_mccc),
        "ad_fuel": float(ad_fuel),
        "ad_gas": float(ad_gas),
        "ad_itc": 0.0,  # Advertising doesn't have ITC yet
    }

    try:
        from musicchain.economics.layer_ledger import split_daily_aggregate_layers

        from musicchain.economics.event_store import resolve_layer_ledgers

        result_data["layer_ledgers"] = resolve_layer_ledgers(
            db.session, start, end, result_data
        )
        runtime = result_data["layer_ledgers"]["runtime_tfps"]
        result_data["fuel_runtime"] = runtime["fuel"]
        result_data["gas_runtime"] = runtime["gas"]
        result_data["mccc_runtime"] = runtime["mccc"]
    except Exception as exc:
        logging.getLogger(__name__).warning("layer_ledgers split skipped: %s", exc)
    
    # Cache completed days only; today's totals must stay consistent across workers.
    if use_cache and not is_current_day:
        aggregate_daily_data._cache[cache_key] = (result_data, now)
    
    return result_data


def fill_missing_days(history_data, days=31):
    today = today_berlin()
    all_dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in reversed(range(days))]
    data_dict = {entry['date']: entry for entry in history_data}
    filled = []
    for d in all_dates:
        filled.append(data_dict.get(d, {
            "date": d,
            "logins": 0,
            "interactions": 0,
            "playtime": 0,
            "playtime_tracks": 0,
            "playtime_ads": 0,
            "playtime_live": 0,
            "session_playtime": 0,
            "live_watch_seconds": 0,
            "fuel": 0,
            "gas": 0,
            "mccc": 0,
            "itc": 0,
            "trades": 0,
            "trade_delta_mccc": 0.0,
            "trade_delta_fuel": 0.0,
            "trade_delta_gas": 0.0,
            "trade_delta_pinteraction": 0.0,
            "trade_delta_tinteraction": 0.0,
            "trade_delta_per_user": {},
            "trade_pia_count": 0,
            "trade_tia_count": 0,
            "tracks": 0,
            "claims": 0,
            "aia_views": 0,
            "aia_mccc": 0,
            "aia_fuel": 0,
            "aia_gas": 0,
            "aia_exchanges": 0,
            "live_sessions": 0,
            "live_interactions": 0,
            "sia_count": 0,
            "live_watchers": 0,
            "live_watch_viewers": 0,
            "live_points": 0,
            "interaction_total": 0,
            "session_listens": 0,
            "listens_sessions": 0
        }))
    return filled



def ensure_scoreboard_history_window(days=SCOREBOARD_HISTORY_WINDOW_DAYS):
    """
    Guarantee we have a continuous scoreboard history window for the last `days` days.
    Backfills missing dates if the scheduled job was down for a while.
    """
    if days <= 0:
        return {"backfilled": 0, "pruned": 0}

    _ensure_scoreboard_history_table()

    today = today_berlin()
    latest_complete_day = today - timedelta(days=1)
    window_start = latest_complete_day - timedelta(days=days - 1)

    if window_start > latest_complete_day:
        return {"backfilled": 0, "pruned": 0}

    existing_rows = ScoreBoardHistory.query.filter(
        ScoreBoardHistory.date >= window_start,
        ScoreBoardHistory.date <= latest_complete_day
    ).all()
    existing_dates = {row.date for row in existing_rows}

    backfilled = 0
    for offset in range(days):
        day = window_start + timedelta(days=offset)
        if day > latest_complete_day or day in existing_dates:
            continue
        start, end = bounds_for_calendar_day(day)
        totals = aggregate_daily_data(start, end)
        persist_scoreboard_effectificienty(day, totals)
        backfilled += 1

    pruned = ScoreBoardHistory.query.filter(
        ScoreBoardHistory.date < window_start
    ).delete(synchronize_session=False)

    if backfilled or pruned:
        try:
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logging.exception(f"❌ Failed to finalize scoreboard history window maintenance: {exc}")
            raise

    if backfilled or pruned:
        print(f"[🛠 SCOREBOARD HISTORY WINDOW] backfilled={backfilled}, pruned={pruned}")

    return {"backfilled": backfilled, "pruned": pruned}

# --- Utility functions ---
