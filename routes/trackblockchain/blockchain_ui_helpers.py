"""Track-blockchain UI helpers (ported from app_monolith)."""
import hashlib
import json
import logging
import time
from collections import defaultdict
from typing import Any, Mapping
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, cast, inspect, text
from sqlalchemy.types import Date

from extensions import db
from datetime_utils import utc_now_naive, today_berlin
from blockchain_models import Track, TrackBlock, TrackSubBlock, User, UserListening, TInteraction
from routes.helpers.helpers_complete import compute_progression_json, batch_compute_progression_json
from musicchain.core.track_field_pressure_loader import (
    enrich_progression_with_field_pressure,
    batch_enrich_progressions_with_field_pressure,
    batch_compute_tfps_for_tracks,
)

logger = logging.getLogger(__name__)


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

_SUBBLOCK_HASH_CHECKED_ENGINES: set[int] = set()


def ensure_tracksubblock_block_hash_column():
    """
    Add block_hash column to tracksubblock table if missing.
    Required for TrackSubBlock model to work correctly.
    """
    try:
        engine = db.engine
        engine_key = id(engine)
        if engine_key in _SUBBLOCK_HASH_CHECKED_ENGINES:
            return
        inspector = inspect(engine)
        columns = {col["name"] for col in inspector.get_columns("tracksubblock")}
        if "block_hash" in columns:
            _SUBBLOCK_HASH_CHECKED_ENGINES.add(engine_key)
            return

        ddl = "ALTER TABLE tracksubblock ADD COLUMN block_hash VARCHAR(128)"
        if engine.dialect.name == "sqlite":
            ddl = "ALTER TABLE tracksubblock ADD COLUMN block_hash VARCHAR(128)"
        with engine.begin() as conn:
            conn.execute(text(ddl))
            # create index if supported
            if engine.dialect.name != "sqlite":
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tracksubblock_block_hash ON tracksubblock(block_hash)"))
        _SUBBLOCK_HASH_CHECKED_ENGINES.add(engine_key)
    except Exception as exc:
        # Handle missing table gracefully for fresh database
        if "doesn't exist" in str(exc).lower() or "tracksubblock" in str(exc).lower():
            logging.warning("⚠️ tracksubblock table doesn't exist (fresh database?), skipping block_hash check")
            return
        logging.exception("⚠️ Failed to ensure block_hash column on tracksubblock table")
        raise exc



def calc_resources(value, rates_dict):
    amount = float(value or 0)
    return {k: amount * float(v) for k, v in rates_dict.items()}


def sum_dicts(dicts):
    """Helper to sum multiple role-value dicts into one."""
    result = defaultdict(float)
    for d in dicts:
        for k, v in d.items():
            result[k] += float(v or 0)
    return dict(result)


_CHART_HISTORY_CACHE: dict = {}
_CHART_TODAY_CACHE: dict = {"ts": 0.0, "val": None}
_FULL_CHART_CACHE: dict = {"ts": 0.0, "val": None}
_FULL_STATS_ECONOMICS_CACHE: dict = {"ts": 0.0, "events": None}


def get_chart_data():
    """39-day series from the same ledger the scoreboard uses.

    Historical days (< today) are cached in-memory to prevent repeated heavy aggregations.
    Full chart payload is cached with a 30s TTL.
    """
    now_ts = time.time()
    if _FULL_CHART_CACHE["val"] and (now_ts - _FULL_CHART_CACHE["ts"] < 30.0):
        return _FULL_CHART_CACHE["val"]

    from routes.scoreboard.daily_aggregation import (
        aggregate_daily_data,
        bounds_for_calendar_day,
        tinteraction_breakdown,
    )

    now_berlin = today_berlin()
    NUM_DAYS = 39
    days = [now_berlin - timedelta(days=i) for i in range(NUM_DAYS)]
    days.reverse()

    global_chart_json = defaultdict(list)
    chain_chart_json = defaultdict(list)

    try:
        from musicchain.core.track_field_pressure import compute_track_field_pressure_state, TrackDayEvents
    except Exception:
        compute_track_field_pressure_state = None
        TrackDayEvents = None

    _tfps_days = []

    role_keys = {
        "mccc": ("generation_activist_mccc", "generation_passivist_mccc", "generation_chain_mccc"),
        "fuel": ("generation_activist_fuel", "generation_passivist_fuel", "generation_chain_fuel"),
        "gas": ("generation_activist_gas", "generation_passivist_gas", "generation_chain_gas"),
    }

    now_ts = time.time()
    for d in days:
        d_str = d.isoformat()
        global_chart_json['labels'].append(d_str)
        chain_chart_json['labels'].append(d_str)

        is_today = (d >= now_berlin)
        if not is_today and d_str in _CHART_HISTORY_CACHE:
            daily, tia = _CHART_HISTORY_CACHE[d_str]
        elif is_today and _CHART_TODAY_CACHE["val"] and (now_ts - _CHART_TODAY_CACHE["ts"] < 30):
            daily, tia = _CHART_TODAY_CACHE["val"]
        else:
            try:
                start, end = bounds_for_calendar_day(d)
                daily = aggregate_daily_data(start, end, silent=True) or {}
                tia = tinteraction_breakdown(start, end) or {}
            except Exception as exc:
                logger.warning("track-blockchain chart day %s skipped: %s", d_str, exc)
                daily, tia = {}, {}

            if not is_today:
                _CHART_HISTORY_CACHE[d_str] = (daily, tia)
            else:
                _CHART_TODAY_CACHE["val"] = (daily, tia)
                _CHART_TODAY_CACHE["ts"] = now_ts

        listenings = int(daily.get("listens") or 0)
        likes = int(tia.get("likes") or 0)
        boosts = int(tia.get("boosts") or 0)
        follows = int(tia.get("follows") or 0)
        downloads = int(tia.get("downloads") or 0)
        comments = int(tia.get("comments") or 0)
        playtime = float(daily.get("playtime") or 0.0)

        global_chart_json['listenings'].append(listenings)
        global_chart_json['likes'].append(likes)
        global_chart_json['boosts'].append(boosts)
        global_chart_json['track_follows'].append(follows)
        global_chart_json['downloads'].append(downloads)
        global_chart_json['comments'].append(comments)
        global_chart_json['playtime'].append(round(playtime, 6))

        if TrackDayEvents is not None:
            _tfps_days.append(
                TrackDayEvents(
                    day_label=d_str,
                    plays=listenings,
                    likes=likes,
                    boosts=boosts,
                    comments=comments,
                    follows=follows,
                    downloads=downloads,
                )
            )

        mccc_total = round(float(daily.get("mccc") or 0.0), 6)
        fuel_total = round(float(daily.get("fuel") or 0.0), 6)
        gas_total = round(float(daily.get("gas") or 0.0), 6)
        global_chart_json['mccc_all'].append(mccc_total)
        global_chart_json['fuel_all'].append(fuel_total)
        global_chart_json['gas_all'].append(gas_total)

        for name, (listener_key, creator_key, chain_key) in role_keys.items():
            listener = round(float(daily.get(listener_key) or 0.0), 6)
            creator = round(float(daily.get(creator_key) or 0.0), 6)
            chain = round(float(daily.get(chain_key) or 0.0), 6)
            total = {"mccc": mccc_total, "fuel": fuel_total, "gas": gas_total}[name]
            if not (listener or creator or chain) and total:
                chain = total
            for role, val in (("listener", listener), ("creator", creator), ("chain", chain)):
                global_chart_json[f"{name}_{role}"].append(val)
                chain_chart_json[f"{name}_{role}"].append(val)

        attraction = (
            0.0000003 * likes
            + 0.0000005 * follows
            + 0.000000003 * boosts
            + 0.0000002 * comments
            + 0.0000007 * downloads
            + 0.0000001 * playtime
            + 0.0000001 * listenings
        )
        global_chart_json['attraction_score'].append(round(attraction, 6))

        roi = round((mccc_total / fuel_total), 6) if fuel_total else 0.0
        global_chart_json['roi'].append(roi)
        chain_chart_json['roi_all'].append(roi)

    # Append global TFPS lines (pressure_current/resonance/final) aligned to labels
    if compute_track_field_pressure_state and _tfps_days:
        p_cur = []
        p_res = []
        p_fin = []
        for i in range(len(_tfps_days)):
            st = compute_track_field_pressure_state(track_id=0, day_events=_tfps_days, day_index=i)
            p_cur.append(round(float(st.pressure_current or 0.0), 6))
            p_res.append(round(float(st.pressure_resonance or 0.0), 6))
            p_fin.append(round(float(st.pressure_final or 0.0), 6))
        global_chart_json["pressure_current"] = p_cur
        global_chart_json["pressure_resonance"] = p_res
        global_chart_json["pressure_final"] = p_fin

    res = (dict(global_chart_json), dict(chain_chart_json))
    _FULL_CHART_CACHE["val"] = res
    _FULL_CHART_CACHE["ts"] = now_ts
    return res


def build_listen_chart_payload(days: int = 39) -> dict:
    """39-day chart series from listen_summary transactions.

    The monolith chart summed ``Track.playtime`` on upload day, so every
    graph sat on zero even though listen_summary rows hold the playtime.
    """
    from datetime import datetime, timedelta

    from sqlalchemy import text

    from datetime_utils import today_berlin
    from extensions import db

    window = max(1, int(days))
    end_day = today_berlin()
    start_day = end_day - timedelta(days=window - 1)
    labels = [(start_day + timedelta(days=i)).isoformat() for i in range(window)]
    index = {label: i for i, label in enumerate(labels)}

    def zeros():
        return [0.0] * window

    global_chart = {
        "labels": labels,
        "listenings": [0] * window,
        "playtime": zeros(),
        "likes": [0] * window,
        "boosts": [0] * window,
        "track_follows": [0] * window,
        "downloads": [0] * window,
        "comments": [0] * window,
        "mccc_all": zeros(),
        "fuel_all": zeros(),
        "gas_all": zeros(),
        "mccc_listener": zeros(),
        "mccc_creator": zeros(),
        "mccc_chain": zeros(),
        "fuel_listener": zeros(),
        "fuel_creator": zeros(),
        "fuel_chain": zeros(),
        "gas_listener": zeros(),
        "gas_creator": zeros(),
        "gas_chain": zeros(),
        "roi": zeros(),
        "attraction_score": zeros(),
    }
    chain_chart = {
        "labels": list(labels),
        "mccc_listener": zeros(),
        "mccc_creator": zeros(),
        "mccc_chain": zeros(),
        "fuel_listener": zeros(),
        "fuel_creator": zeros(),
        "fuel_chain": zeros(),
        "gas_listener": zeros(),
        "gas_creator": zeros(),
        "gas_chain": zeros(),
        "roi_all": zeros(),
    }

    start_dt = datetime.combine(start_day, datetime.min.time())
    rows = db.session.execute(
        text(
            """
            SELECT DATE(timestamp) AS d,
                   COUNT(*) AS listens,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.delta_playtime')) AS DECIMAL(18,6))), 0) AS playtime,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.listener_mccc')) AS DECIMAL(24,12))), 0) AS mccc_listener,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.creator_mccc')) AS DECIMAL(24,12))), 0) AS mccc_creator,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.chain_mccc')) AS DECIMAL(24,12))), 0) AS mccc_chain,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.listener_fuel')) AS DECIMAL(24,12))), 0) AS fuel_listener,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.creator_fuel')) AS DECIMAL(24,12))), 0) AS fuel_creator,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.chain_fuel')) AS DECIMAL(24,12))), 0) AS fuel_chain,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.listener_gas')) AS DECIMAL(24,12))), 0) AS gas_listener,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.creator_gas')) AS DECIMAL(24,12))), 0) AS gas_creator,
                   COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(data, '$.chain_gas')) AS DECIMAL(24,12))), 0) AS gas_chain
            FROM transactions
            WHERE tx_type = 'listen_summary'
              AND timestamp >= :start_dt
            GROUP BY DATE(timestamp)
            """
        ),
        {"start_dt": start_dt},
    ).fetchall()

    for row in rows:
        day = row[0]
        label = day.isoformat() if hasattr(day, "isoformat") else str(day)[:10]
        slot = index.get(label)
        if slot is None:
            continue
        listens = int(row[1] or 0)
        playtime = float(row[2] or 0)
        parts = {
            "mccc_listener": float(row[3] or 0),
            "mccc_creator": float(row[4] or 0),
            "mccc_chain": float(row[5] or 0),
            "fuel_listener": float(row[6] or 0),
            "fuel_creator": float(row[7] or 0),
            "fuel_chain": float(row[8] or 0),
            "gas_listener": float(row[9] or 0),
            "gas_creator": float(row[10] or 0),
            "gas_chain": float(row[11] or 0),
        }
        global_chart["listenings"][slot] = listens
        global_chart["playtime"][slot] = round(playtime, 6)
        for key, value in parts.items():
            rounded = round(value, 10)
            global_chart[key][slot] = rounded
            chain_chart[key][slot] = rounded
        mccc_total = parts["mccc_listener"] + parts["mccc_creator"] + parts["mccc_chain"]
        fuel_total = parts["fuel_listener"] + parts["fuel_creator"] + parts["fuel_chain"]
        gas_total = parts["gas_listener"] + parts["gas_creator"] + parts["gas_chain"]
        global_chart["mccc_all"][slot] = round(mccc_total, 10)
        global_chart["fuel_all"][slot] = round(fuel_total, 10)
        global_chart["gas_all"][slot] = round(gas_total, 10)
        roi = round(mccc_total / abs(fuel_total), 6) if fuel_total else 0.0
        global_chart["roi"][slot] = roi
        chain_chart["roi_all"][slot] = roi
        global_chart["attraction_score"][slot] = round(
            0.0000001 * playtime + 0.0000001 * listens, 6
        )

    return {
        "global_chart_json": global_chart,
        "chain_chart_json": chain_chart,
        "blocks": [],
    }


def _network_day_interaction_count(session, day: date, interaction_type: str) -> int:
    """TInteraction count for [day start, day end) — matches scoreboard window."""
    from routes.scoreboard.daily_aggregation import bounds_for_calendar_day, count_tinteractions

    start, end = bounds_for_calendar_day(day)
    return count_tinteractions(start, end, interaction_type)


def _network_day_listenings(session, day: date) -> int:
    """Committed listen count — same source as daily scoreboard Listens."""
    from routes.scoreboard.daily_aggregation import aggregate_daily_data
    from routes.scoreboard.daily_aggregation import bounds_for_calendar_day

    start, end = bounds_for_calendar_day(day)
    daily = aggregate_daily_data(start, end, silent=True)
    return int(daily.get("listens") or 0)


def _network_day_playtime(session, day: date) -> float:
    """Committed track playtime (listen_summary) — matches scoreboard playtime."""
    from routes.scoreboard.daily_aggregation import aggregate_daily_data
    from routes.scoreboard.daily_aggregation import bounds_for_calendar_day

    start, end = bounds_for_calendar_day(day)
    daily = aggregate_daily_data(start, end, silent=True)
    return float(daily.get("playtime") or 0.0)


_NETWORK_EVENTS_CACHE: dict = {}
_NETWORK_EVENTS_TODAY_CACHE: dict = {"ts": 0.0, "val": None}


def _network_day_track_events(session, day: date):
    from musicchain.core.track_field_pressure import TrackDayEvents

    label = day.isoformat()
    now_berlin = today_berlin()
    is_today = (day >= now_berlin)
    now_ts = time.time()

    if not is_today and label in _NETWORK_EVENTS_CACHE:
        return _NETWORK_EVENTS_CACHE[label]
    if is_today and _NETWORK_EVENTS_TODAY_CACHE["val"] and (now_ts - _NETWORK_EVENTS_TODAY_CACHE["ts"] < 30):
        return _NETWORK_EVENTS_TODAY_CACHE["val"]

    ev = TrackDayEvents(
        day_label=label,
        plays=_network_day_listenings(session, day),
        likes=_network_day_interaction_count(session, day, "like"),
        boosts=_network_day_interaction_count(session, day, "boost"),
        comments=_network_day_interaction_count(session, day, "comment"),
        follows=_network_day_interaction_count(session, day, "follow"),
        downloads=_network_day_interaction_count(session, day, "download"),
    )

    if not is_today:
        _NETWORK_EVENTS_CACHE[label] = ev
    else:
        _NETWORK_EVENTS_TODAY_CACHE["val"] = ev
        _NETWORK_EVENTS_TODAY_CACHE["ts"] = now_ts
    return ev


def attach_network_reward_economics(
    stats: Mapping[str, Any],
    *,
    window_start=None,
    window_end=None,
) -> dict:
    """Add reward_economics totals (field + settlement + attention) to network stats."""
    from datetime import datetime, timedelta, timezone

    from musicchain.analytics.role_economics import build_network_reward_totals
    from routes.helpers.triad_helpers import fetch_network_triad_events_between

    out = dict(stats)
    events = None
    try:
        if window_start is not None and window_end is not None:
            events = fetch_network_triad_events_between(window_start, window_end)
        else:
            now_ts = time.time()
            cached_events = _FULL_STATS_ECONOMICS_CACHE.get("events")
            if cached_events is not None and (now_ts - float(_FULL_STATS_ECONOMICS_CACHE.get("ts") or 0.0) < 30.0):
                events = cached_events
            else:
                events = fetch_network_triad_events_between(
                    datetime(2000, 1, 1, tzinfo=timezone.utc),
                    datetime.now(timezone.utc) + timedelta(days=1),
                )
                _FULL_STATS_ECONOMICS_CACHE["events"] = events
                _FULL_STATS_ECONOMICS_CACHE["ts"] = now_ts
    except Exception as exc:
        logger.debug("network triad events skipped: %s", exc)

    try:
        out["reward_economics"] = build_network_reward_totals(
            playtime=float(out.get("playtime") or 0.0),
            likes=int(out.get("likes") or 0),
            boosts=int(out.get("boosts") or 0),
            follows=int(out.get("follows") or 0),
            downloads=int(out.get("downloads") or 0),
            comments=int(out.get("comments") or 0),
            triad_events=events,
        )
    except Exception as exc:
        logger.warning("network reward economics skipped: %s", exc)
        from musicchain.analytics.role_economics import empty_network_reward_totals

        out["reward_economics"] = empty_network_reward_totals()
    return out


def compute_overall_network_stats_for_day(target_day: date | None = None) -> dict:
    """
    Network-wide stats for one calendar day (OverallNetworkStatsThisDay).

    Uses the same canonical sources as the daily scoreboard:
    listen_summary playtime, committed listens, TInteraction breakdown,
    and ledger-signed resource totals from aggregate_daily_data.
    """
    from routes.scoreboard.daily_aggregation import aggregate_daily_data
    from routes.scoreboard.daily_aggregation import bounds_for_calendar_day, tinteraction_breakdown
    from musicchain.core.track_field_pressure import compute_track_field_pressure_state
    from musicchain.core.track_field_pressure_loader import deterministic_day_labels

    day = target_day or today_berlin()
    start, end = bounds_for_calendar_day(day)
    daily = aggregate_daily_data(start, end, silent=True)
    tia = tinteraction_breakdown(start, end)

    listenings = int(daily.get("listens") or 0)
    playtime = float(daily.get("playtime") or 0.0)
    likes = int(tia["likes"])
    boosts = int(tia["boosts"])
    follows = int(tia["follows"])
    downloads = int(tia["downloads"])
    comments = int(tia["comments"])

    mccc_total = round(float(daily.get("mccc") or 0.0), 12)
    fuel_combined = round(float(daily.get("fuel") or 0.0), 12)
    gas_combined = round(float(daily.get("gas") or 0.0), 12)

    layer_ledgers = daily.get("layer_ledgers") or {}
    runtime_layer = layer_ledgers.get("runtime_tfps") or {}
    def first_present(*candidates):
        first_val = None
        for mapping, key in candidates:
            if mapping and key in mapping and mapping[key] is not None:
                val = float(mapping[key])
                if first_val is None:
                    first_val = val
                if val != 0.0:
                    return val
        return first_val if first_val is not None else 0.0

    fuel_total = round(first_present(
        (runtime_layer, "fuel"), (daily, "fuel_runtime"), (daily, "listens_fuel"), (daily, "fuel")
    ), 12)
    gas_total = round(first_present(
        (runtime_layer, "gas"), (daily, "gas_runtime"), (daily, "listens_gas"), (daily, "gas")
    ), 12)
    mccc_runtime = round(first_present(
        (runtime_layer, "mccc"), (daily, "mccc_runtime"), (daily, "listens_mccc"), (daily, "mccc")
    ), 12)

    session = db.session
    tfps_summary = {}
    try:
        labels = deterministic_day_labels(day)
        day_events = [
            _network_day_track_events(session, date.fromisoformat(label))
            for label in labels
        ]
        if day_events:
            st = compute_track_field_pressure_state(
                track_id=0,
                day_events=day_events,
                day_index=len(day_events) - 1,
            )
            st_dict = st.as_dict()
            active_tracks = (
                session.query(func.count(func.distinct(TInteraction.track_id)))
                .filter(
                    TInteraction.timestamp >= start,
                    TInteraction.timestamp < end,
                )
                .scalar()
                or 0
            )
            if listenings:
                active_tracks = max(int(active_tracks), int(daily.get("tracks") or 0))
            tfps_summary = {
                "avg_final": float(st.pressure_final or 0),
                "avg_current": float(st.pressure_current or 0),
                "avg_resonance": float(st.pressure_resonance or 0),
                "heat_badge": st_dict.get("heat_badge", ""),
                "field_state_label": st_dict.get("field_state_label", ""),
                "as_of": day.isoformat(),
                "track_count": int(active_tracks),
            }
    except Exception as exc:
        logger.warning("Daily TFPS skipped for %s: %s", day.isoformat(), exc)

    return attach_network_reward_economics(
        {
        "day_label": day.isoformat(),
        "listenings": listenings,
        "playtime": playtime,
        "likes": likes,
        "boosts": boosts,
        "follows": follows,
        "downloads": downloads,
        "comments": comments,
        "tia_total": int(tia["tia_total"]),
        "mccc": mccc_total,
        "mccc_runtime": mccc_runtime,
        "fuel_total": fuel_total,
        "fuel_combined": fuel_combined,
        "gas_total": gas_total,
        "gas_combined": gas_combined,
        "layer_ledgers": layer_ledgers,
        "roi_all": (mccc_runtime / fuel_total) if fuel_total else 0.0,
        "roi_combined": (mccc_total / fuel_combined) if fuel_combined else 0.0,
        "attraction_score": float(
            0.0000003 * likes
            + 0.0000005 * follows
            + 0.0000003 * boosts
            + 0.0000002 * comments
            + 0.0000007 * downloads
            + 0.0000001 * playtime
            + 0.0000001 * listenings
        ),
        "tfps": tfps_summary,
        "scoreboard_aligned": True,
        "listens_music": int(daily.get("listens_music") or 0),
        "playtime_tracks": float(daily.get("playtime_tracks") or 0.0),
        },
        window_start=start,
        window_end=end,
    )


def empty_overall_network_stats_for_day(day: date) -> dict:
    """Zeroed stats payload for a calendar day."""
    from musicchain.analytics.role_economics import empty_network_reward_totals
    from musicchain.economics.layer_ledger import empty_layer_totals

    return {
        "day_label": day.isoformat(),
        "listenings": 0,
        "playtime": 0.0,
        "likes": 0,
        "boosts": 0,
        "follows": 0,
        "downloads": 0,
        "comments": 0,
        "mccc": 0.0,
        "mccc_runtime": 0.0,
        "fuel_total": 0.0,
        "fuel_combined": 0.0,
        "gas_total": 0.0,
        "gas_combined": 0.0,
        "layer_ledgers": empty_layer_totals(),
        "roi_all": 0.0,
        "roi_combined": 0.0,
        "attraction_score": 0.0,
        "tfps": {},
        "reward_economics": empty_network_reward_totals(),
    }


_NETWORK_STATS_DAY_CACHE: dict = {}
_NETWORK_STATS_TODAY_CACHE: dict = {"ts": 0.0, "val": None}


def clear_network_stats_cache():
    _NETWORK_STATS_DAY_CACHE.clear()
    _NETWORK_STATS_TODAY_CACHE["val"] = None
    _NETWORK_STATS_TODAY_CACHE["ts"] = 0.0


def safe_overall_network_stats_for_day(target_day: date) -> dict:
    label = target_day.isoformat()
    now_berlin = today_berlin()
    is_today = (target_day >= now_berlin)
    now_ts = time.time()

    if not is_today and label in _NETWORK_STATS_DAY_CACHE:
        cached_entry = _NETWORK_STATS_DAY_CACHE[label]
        if isinstance(cached_entry, tuple):
            return cached_entry[0]
        elif isinstance(cached_entry, dict):
            return cached_entry
    if is_today and _NETWORK_STATS_TODAY_CACHE["val"] and (now_ts - _NETWORK_STATS_TODAY_CACHE["ts"] < 30):
        return _NETWORK_STATS_TODAY_CACHE["val"]

    try:
        res = compute_overall_network_stats_for_day(target_day)
    except Exception as exc:
        logger.exception("Failed stats for %s: %s", label, exc)
        res = empty_overall_network_stats_for_day(target_day)

    if not is_today:
        _NETWORK_STATS_DAY_CACHE[label] = (res, now_ts)
    else:
        _NETWORK_STATS_TODAY_CACHE["val"] = res
        _NETWORK_STATS_TODAY_CACHE["ts"] = now_ts
    return res


NETWORK_STATS_HISTORY_PER_PAGE = 13
NETWORK_STATS_HISTORY_LOOKBACK = 39


def compute_overall_network_stats_history_page(
    page: int,
    *,
    per_page: int = NETWORK_STATS_HISTORY_PER_PAGE,
    skip_recent: int = 2,
) -> tuple[list[dict], int, int]:
    """
    Paginated daily network stats for /trackblockchain/history.

    skip_recent=2 leaves today + yesterday on the main track-blockchain page.
    Returns (day_stats_list, total_pages, page).
    """
    from math import ceil

    page = max(1, int(page or 1))
    available = max(0, NETWORK_STATS_HISTORY_LOOKBACK - skip_recent)
    total_pages = max(1, ceil(available / per_page)) if available else 1
    page = min(page, total_pages)

    start_offset = skip_recent + (page - 1) * per_page
    day_stats: list[dict] = []
    for i in range(per_page):
        offset = start_offset + i
        if offset >= NETWORK_STATS_HISTORY_LOOKBACK:
            break
        target = today_berlin() - timedelta(days=offset)
        day_stats.append(safe_overall_network_stats_for_day(target))

    return day_stats, total_pages, page


def serialize_subblock(subblock):
    return {
        'id': subblock.id,
        'track_id': subblock.track_id,
        'title': subblock.title,
        'artistname': subblock.artistname,
        'mccc': float(subblock.mccc) if subblock.mccc is not None else 0,
        'fuel': float(subblock.fuel) if subblock.fuel is not None else 0,
        'gas': float(subblock.gas) if subblock.gas is not None else 0,
        'subblocks': [],
    }


def serialize_trackblock(block):
    try:
        # --- Load data dict ---
        data = {}
        if hasattr(block, "data") and block.data:
            if isinstance(block.data, str):
                try:
                    data = json.loads(block.data)
                except json.JSONDecodeError:
                    data = {}
            elif isinstance(block.data, dict):
                data = block.data

        # --- Format timestamp safely ---
        ts = getattr(block, "timestamp", None)
        iso_timestamp = ts.isoformat() if ts else None
        upload_date = ts.strftime("%Y-%m-%d") if ts else None

        # --- Ensure progression_json exists ---
        if "progression_json" not in data:
            data["progression_json"] = {
                "listenings": getattr(block, "listenings", 0) or 0,
                "playtime": getattr(block, "playtime", 0) or 0,
                "likes": getattr(block, "like_count", 0) or 0,
                "boosts": getattr(block, "boost_count", 0) or 0,
                "follows": getattr(block, "track_followers_count", 0) or 0,
                "downloads": getattr(block, "downloads_count", 0) or 0,
                "comments": getattr(block, "comment_count", 0) or 0,
                "mccc": float(getattr(block, "mccc", 0) or 0),
                "fuel": float(getattr(block, "fuel", 0) or 0),
                "gas": float(getattr(block, "gas", 0) or 0),
                "roi": (
                    float(getattr(block, "mccc", 0) or 0)
                    / float(getattr(block, "fuel", 1) or 1)
                ),
                "attraction_score": getattr(block, "attraction_score", 0) or 0,
                "timestamp": iso_timestamp,
            }

        # --- Final dict ---
        return {
            "id": block.id,
            "track_id": getattr(block, "track_id", None),
            "title": getattr(block, "title", ""),
            "artistname": getattr(block, "artistname", "Unknown Creator"),
            "genre": getattr(block, "genre", None),
            "attraction_score": float(getattr(block, "attraction_score", 0) or 0),
            "is_genesis": getattr(block, "is_genesis", False),
            "total_mccc": float(getattr(block, "mccc", 0) or 0),
            "total_fuel": float(getattr(block, "fuel", 0) or 0),
            "total_gas": float(getattr(block, "gas", 0) or 0),
            "listenings": getattr(block, "listenings", 0),
            "playtime": getattr(block, "playtime", 0),
            "previous_hash": getattr(block, "previous_hash", None),
            "block_hash": getattr(block, "block_hash", None),
            "nonce": getattr(block, "nonce", None),
            "timestamp": iso_timestamp,
            "upload_date": upload_date,
            "progression_json": data["progression_json"],
            "subblocks": [serialize_subblock(sb) for sb in getattr(block, "subblocks", [])],
        }
    except Exception as e:
        print(f"[serialize_trackblock] Error: {e}")
        return None


_REFRESH_TRACK_BLOCKCHAIN_CACHE: dict = {"ts": 0.0, "val": None}


def refresh_track_blockchain_state(include_serialized: bool = True):
    """
    Recompute TrackBlock snapshots via the ME3R progression logic.
    Optimized with batch queries to eliminate lazy N+1 loading.
    Cached for 30s to provide instant responses on GET explorer views.
    """
    now_ts = time.time()
    if include_serialized and _REFRESH_TRACK_BLOCKCHAIN_CACHE["val"] and (now_ts - _REFRESH_TRACK_BLOCKCHAIN_CACHE["ts"] < 30.0):
        return _REFRESH_TRACK_BLOCKCHAIN_CACHE["val"]

    ensure_tracksubblock_block_hash_column()
    now = utc_now_naive()
    tracks = db.session.query(Track).order_by(Track.id).all()
    if not tracks:
        return {
            "now": now,
            "tracks": [],
            "track_meta": {},
            "per_track_totals": {},
            "aggregated_totals": {
                "listenings": 0, "playtime": 0.0, "likes": 0, "boosts": 0,
                "follows": 0, "downloads": 0, "comments": 0, "mccc": 0.0,
                "fuel": 0.0, "gas": 0.0, "base_fuel": 0.0, "base_gas": 0.0,
                "attraction_score": 0.0,
            },
            **({"blocks_serialized": []} if include_serialized else {}),
        }

    # 1. Batch load user metadata in 1 single query instead of N queries
    user_ids = {t.user_id for t in tracks if t.user_id}
    users = {
        u.id: u.username
        for u in db.session.query(User.id, User.username).filter(User.id.in_(user_ids)).all()
    } if user_ids else {}

    track_meta = {
        t.id: {
            "title": t.title,
            "username": users.get(t.user_id),
            "genre": t.genre,
        }
        for t in tracks
    }

    # 2. Batch compute progressions for all tracks in 1 grouped query
    raw_progressions = batch_compute_progression_json(db.session, tracks)

    # 3. Batch enrich with TFPS field pressure in 6 grouped queries total
    try:
        progressions = batch_enrich_progressions_with_field_pressure(
            db.session,
            raw_progressions,
            window_end=today_berlin(),
        )
    except Exception as exc:
        logger.warning("Batch field pressure skipped: %s", exc)
        progressions = raw_progressions

    track_blocks = TrackBlock.query.order_by(TrackBlock.id).all()
    track_block_map = {b.track_id: b for b in track_blocks if b.track_id is not None}
    all_known_block_hashes = {b.block_hash for b in track_blocks if b.block_hash}
    needs_commit = False

    last_block = track_blocks[-1] if track_blocks else None
    previous_hash = last_block.block_hash if last_block else None
    latest_conf_hash = getattr(last_block, "confirmation_hash", None) if last_block else None

    blocks_serialized = [] if include_serialized else []
    snapshot_count = 0

    per_track_totals_dict = {}
    aggregated_totals = {
        "listenings": 0,
        "playtime": 0.0,
        "likes": 0,
        "boosts": 0,
        "follows": 0,
        "downloads": 0,
        "comments": 0,
        "mccc": 0.0,
        "fuel": 0.0,
        "gas": 0.0,
        "base_fuel": 0.0,
        "base_gas": 0.0,
        "attraction_score": 0.0,
    }

    def normalize_progression(raw_prog):
        return {
            "listenings": int(raw_prog.get("listenings", 0) or 0),
            "playtime": float(raw_prog.get("playtime", 0) or 0.0),
            "likes": int(raw_prog.get("likes", 0) or 0),
            "boosts": int(raw_prog.get("boosts", 0) or 0),
            "follows": int(raw_prog.get("follows", 0) or 0),
            "downloads": int(raw_prog.get("downloads", 0) or 0),
            "comments": int(raw_prog.get("comments", 0) or 0),
            "mccc": float(raw_prog.get("mccc", 0) or 0.0),
            "fuel": float(raw_prog.get("fuel", 0) or 0.0),
            "gas": float(raw_prog.get("gas", 0) or 0.0),
            "roi": float(raw_prog.get("roi", 0) or 0.0),
            "attraction_score": float(raw_prog.get("attraction_score", 0) or 0.0),
            "field_pressure": raw_prog.get("field_pressure"),
            "base_mccc": float(raw_prog.get("base_mccc", raw_prog.get("mccc", 0)) or 0.0),
            "base_fuel": float(raw_prog.get("base_fuel", raw_prog.get("fuel", 0)) or 0.0),
            "base_gas": float(raw_prog.get("base_gas", raw_prog.get("gas", 0)) or 0.0),
        }

    for track in tracks:
        raw_p = progressions.get(track.id, {})
        progression = normalize_progression(raw_p)
        progression_payload = dict(progression)
        progression_payload["timestamp"] = (
            raw_p.get("timestamp")
            or (track.uploaded_at.isoformat() if track.uploaded_at else utc_now_naive().isoformat())
        )

        for key in aggregated_totals:
            if key in ("base_fuel", "base_gas"):
                continue
            aggregated_totals[key] += progression[key]

        aggregated_totals["base_fuel"] += progression["base_fuel"]
        aggregated_totals["base_gas"] += progression["base_gas"]

        per_track_totals_dict[track.id] = {
            **progression,
            "track_follows": progression["follows"],
        }

        block_payload = {
            "track_id": track.id,
            "listenings": progression["listenings"],
            "playtime": progression["playtime"],
            "likes": progression["likes"],
            "boosts": progression["boosts"],
            "follows": progression["follows"],
            "downloads": progression["downloads"],
            "comments": progression["comments"],
            "mccc": progression["mccc"],
            "fuel": progression["fuel"],
            "gas": progression["gas"],
            "roi": progression["roi"],
            "attraction_score": progression["attraction_score"],
        }

        current_hash = hashlib.sha256(json.dumps(block_payload, sort_keys=True, default=str).encode()).hexdigest()
        existing_block = track_block_map.get(track.id)
        artist_name = users.get(track.user_id) or track.artistname or "Unknown Creator"
        clean_title = (track.title or "")[:255]
        clean_artist = artist_name[:255]
        clean_genre = (track.genre or "")[:50] if track.genre else track.genre
        target_block = None

        if existing_block:
            meta_changed = (
                (existing_block.title or "") != clean_title
                or (existing_block.artistname or "") != clean_artist
                or (existing_block.genre or None) != (clean_genre or None)
            )
            stats_changed = existing_block.block_hash != current_hash
            if meta_changed:
                existing_block.title = clean_title
                existing_block.artistname = clean_artist
                existing_block.genre = clean_genre
                needs_commit = True
            if stats_changed or not existing_block.progression_json:
                existing_block.listenings = progression["listenings"]
                existing_block.playtime = progression["playtime"]
                existing_block.like_count = progression["likes"]
                existing_block.boost_count = progression["boosts"]
                existing_block.track_followers_count = progression["follows"]
                existing_block.downloads_count = progression["downloads"]
                existing_block.comment_count = progression["comments"]
                existing_block.mccc = progression["mccc"]
                existing_block.fuel = progression["fuel"]
                existing_block.gas = progression["gas"]
                existing_block.roi = progression["roi"]
                existing_block.attraction_score = progression["attraction_score"]
                existing_block.genre = clean_genre
                existing_block.progression_json = progression_payload
                existing_data = dict(existing_block.data or {})
                existing_data["progression_json"] = progression_payload
                existing_block.data = existing_data
                if stats_changed and current_hash not in all_known_block_hashes:
                    all_known_block_hashes.discard(existing_block.block_hash)
                    existing_block.block_hash = current_hash
                    all_known_block_hashes.add(current_hash)
                needs_commit = True
            target_block = existing_block
        else:
            new_hash = current_hash
            if new_hash in all_known_block_hashes:
                new_hash = hashlib.sha256(f"{current_hash}:{track.id}:{now.isoformat()}".encode()).hexdigest()
            new_block = TrackBlock(
                track_id=track.id,
                title=clean_title,
                artistname=clean_artist,
                genre=clean_genre,
                previous_hash=previous_hash,
                block_hash=new_hash,
                nonce=track.id,
                timestamp=track.uploaded_at or now,
                mccc=progression["mccc"],
                fuel=progression["fuel"],
                gas=progression["gas"],
                roi=progression["roi"],
                attraction_score=progression["attraction_score"],
                listenings=progression["listenings"],
                playtime=progression["playtime"],
                like_count=progression["likes"],
                boost_count=progression["boosts"],
                track_followers_count=progression["follows"],
                downloads_count=progression["downloads"],
                comment_count=progression["comments"],
                is_genesis=(snapshot_count == 0 and not track_blocks),
                type="snapshot",
                progression_json=progression_payload,
                data={"progression_json": progression_payload},
                previous_confirmation_hash=latest_conf_hash,
            )
            db.session.add(new_block)
            db.session.flush()
            all_known_block_hashes.add(new_hash)
            track_block_map[track.id] = new_block
            target_block = new_block
            previous_hash = new_block.block_hash
            latest_conf_hash = getattr(new_block, "confirmation_hash", None)
            snapshot_count += 1
            needs_commit = True

        if target_block and target_block.block_hash:
            previous_hash = target_block.block_hash

        if include_serialized and target_block:
            serialized = serialize_trackblock(target_block)
            if serialized:
                serialized.update(block_payload)
                serialized["title"] = clean_title
                serialized["artistname"] = clean_artist
                serialized["progression_json"] = dict(progression_payload)
                serialized["total_mccc"] = progression["mccc"]
                serialized["total_fuel"] = progression["fuel"]
                serialized["total_gas"] = progression["gas"]
                serialized["attraction_score"] = progression["attraction_score"]
                serialized["genre"] = track.genre
                blocks_serialized.append(serialized)

    if needs_commit:
        safe_commit(db.session)

    result = {
        "now": now,
        "tracks": tracks,
        "track_meta": track_meta,
        "per_track_totals": per_track_totals_dict,
        "aggregated_totals": aggregated_totals,
    }
    if include_serialized:
        result["blocks_serialized"] = blocks_serialized
        _REFRESH_TRACK_BLOCKCHAIN_CACHE["val"] = result
        _REFRESH_TRACK_BLOCKCHAIN_CACHE["ts"] = now_ts
    return result


def _normalize_track_progression(raw_progression):
    """Normalize compute_progression_json output for profile/blockchain UIs."""
    return {
        "listenings": int(raw_progression.get("listenings", 0) or 0),
        "playtime": float(raw_progression.get("playtime", 0) or 0.0),
        "likes": int(raw_progression.get("likes", 0) or 0),
        "boosts": int(raw_progression.get("boosts", 0) or 0),
        "follows": int(raw_progression.get("follows", 0) or 0),
        "downloads": int(raw_progression.get("downloads", 0) or 0),
        "comments": int(raw_progression.get("comments", 0) or 0),
        "mccc": float(raw_progression.get("mccc", 0) or 0.0),
        "fuel": float(raw_progression.get("fuel", 0) or 0.0),
        "gas": float(raw_progression.get("gas", 0) or 0.0),
        "roi": float(raw_progression.get("roi", 0) or 0.0),
        "attraction_score": float(raw_progression.get("attraction_score", 0) or 0.0),
    }


def _resolve_track_genres(session, track_ids: list[int]) -> dict[int, str]:
    """Batch-load canonical genre labels for snapshot rows."""
    if not track_ids:
        return {}
    from blockchain_models import Track

    rows = (
        session.query(Track.id, Track.genre, Track.mood_tag, Track.type)
        .filter(Track.id.in_(track_ids))
        .all()
    )
    out: dict[int, str] = {}
    for tid, genre, mood_tag, track_type in rows:
        label = (genre or mood_tag or track_type or "").strip()
        if label:
            out[int(tid)] = label
    return out


def _enrich_top13_genres(session, rows: list[dict]) -> None:
    """Fill genre on Top-13 snapshot rows from live Track records."""
    track_ids = [
        int(r["track_id"])
        for r in rows
        if r.get("track_id") is not None
    ]
    if not track_ids:
        return
    genres = _resolve_track_genres(session, track_ids)
    for row in rows:
        tid = int(row.get("track_id") or 0)
        if not tid:
            continue
        if tid in genres:
            row["genre"] = genres[tid]
        elif not (row.get("genre") or "").strip():
            row["genre"] = "Unclassified"


def _subblock_to_snapshot_row(sub, *, rank=None) -> dict:
    """Normalize TrackSubBlock OR dict into Top-13 display row."""
    if isinstance(sub, dict):
        return sub
    return {
        "id": sub.id,
        "track_id": sub.track_id,
        "title": sub.title,
        "artistname": sub.artistname,
        "genre": sub.genre,
        "attraction_score": float(sub.attraction_score or 0),
        "timestamp": sub.timestamp,
        "rank": rank if rank is not None else sub.rank,
        "mccc": float(sub.mccc or 0),
        "fuel": float(sub.fuel or 0),
        "gas": float(sub.gas or 0),
        "roi": float(sub.roi or 0),
        "listenings": int(sub.listenings or 0),
        "playtime": int(sub.playtime or 0),
        "likes": int(sub.likes or 0),
        "boosts": int(sub.boosts or 0),
        "follows": int(sub.track_follows or 0),
        "track_follows": int(sub.track_follows or 0),
        "downloads": int(sub.downloads or 0),
        "comments": int(sub.comments or 0),
    }


def _coherent_roi(mccc, fuel, fallback=0.0) -> float:
    """ROI on the snapshot line is McCC divided by the Fuel shown beside it."""
    try:
        fuel_val = float(fuel or 0.0)
        mccc_val = float(mccc or 0.0)
    except (TypeError, ValueError):
        return float(fallback or 0.0)
    if fuel_val:
        return mccc_val / fuel_val
    try:
        return float(fallback or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _live_top13_rows(blocks_serialized, per_track_totals=None) -> list[dict]:
    """Rank the current track blocks. Do not reuse an old subblock batch."""
    totals_map = per_track_totals or {}
    ranked = sorted(
        [b for b in (blocks_serialized or []) if b and b.get("track_id") is not None],
        key=lambda b: float(
            (totals_map.get(int(b.get("track_id") or 0)) or {}).get("attraction_score")
            or b.get("attraction_score")
            or 0
        ),
        reverse=True,
    )[:13]
    rows = []
    for rank, block in enumerate(ranked, start=1):
        tid = int(block.get("track_id") or 0)
        totals = totals_map.get(tid, {})
        mccc = float(totals.get("mccc", block.get("total_mccc", block.get("mccc", 0))) or 0)
        fuel = float(totals.get("fuel", block.get("total_fuel", block.get("fuel", 0))) or 0)
        gas = float(totals.get("gas", block.get("total_gas", block.get("gas", 0))) or 0)
        rows.append({
            "track_id": tid,
            "title": block.get("title") or f"Track #{tid}",
            "artistname": block.get("artistname") or "Unknown",
            "genre": block.get("genre"),
            "rank": rank,
            "attraction_score": float(
                totals.get("attraction_score", block.get("attraction_score", 0)) or 0
            ),
            "listenings": totals.get("listenings", block.get("listenings", 0)),
            "playtime": totals.get("playtime", block.get("playtime", 0)),
            "likes": totals.get("likes", block.get("likes", 0)),
            "boosts": totals.get("boosts", block.get("boosts", 0)),
            "follows": totals.get("track_follows", totals.get("follows", 0)),
            "track_follows": totals.get("track_follows", totals.get("follows", 0)),
            "downloads": totals.get("downloads", block.get("downloads", 0)),
            "comments": totals.get("comments", block.get("comments", 0)),
            "mccc": mccc,
            "fuel": fuel,
            "gas": gas,
            "roi": _coherent_roi(mccc, fuel, totals.get("roi", block.get("roi", 0))),
            "field_pressure": totals.get("field_pressure"),
            "timestamp": block.get("timestamp"),
            "live_ranked": True,
        })
    return rows


def build_top13_snapshot_rows(
    session,
    *,
    blocks_serialized=None,
    per_track_totals=None,
) -> tuple[list[dict], object | None]:
    """
    Top-13 rankings for the Snapshot Block panel.

    Live track blocks win. A stored TrackSubBlock batch is only the fallback
    when the page has no current blocks — that batch can be months old.
    """
    from sqlalchemy import func

    anchor_block = None
    rows: list[dict] = _live_top13_rows(blocks_serialized, per_track_totals)

    if not rows:
        batch = (
            session.query(
                TrackSubBlock.block_id,
                func.max(TrackSubBlock.timestamp).label("latest_ts"),
            )
            .group_by(TrackSubBlock.block_id)
            .order_by(func.max(TrackSubBlock.timestamp).desc())
            .first()
        )
        if batch:
            anchor_block = session.get(TrackBlock, int(batch.block_id))
            subblocks = (
                session.query(TrackSubBlock)
                .filter_by(block_id=int(batch.block_id))
                .order_by(TrackSubBlock.rank.asc())
                .limit(13)
                .all()
            )
            for index, sub in enumerate(subblocks, start=1):
                row = _subblock_to_snapshot_row(sub, rank=sub.rank or index)
                totals = (per_track_totals or {}).get(int(sub.track_id or 0), {})
                row["field_pressure"] = totals.get("field_pressure")
                row["roi"] = _coherent_roi(row.get("mccc"), row.get("fuel"), row.get("roi"))
                if row.get("rank") is None:
                    row["rank"] = index
                rows.append(row)

    _enrich_top13_genres(session, rows)
    return rows, anchor_block


def build_network_snapshot_meta(
    session,
    *,
    anchor_block=None,
    top13_rows=None,
    aggregated_totals=None,
    now=None,
) -> dict:
    """Snapshot Block header — network aggregate, not a single track row."""
    now = now or utc_now_naive()
    totals = aggregated_totals or {}

    if top13_rows:
        payload = {
            "top13": [
                {"track_id": r.get("track_id"), "rank": r.get("rank")}
                for r in top13_rows
            ],
            "timestamp": now.isoformat(),
            "totals": totals,
        }
        block_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode()
        ).hexdigest()
        previous = None
        if anchor_block is not None:
            previous = anchor_block.block_hash
        return {
            "id": None,
            "timestamp": now,
            "block_hash": block_hash,
            "previous_hash": previous,
            "nonce": len(top13_rows),
            "title": "MusicChain Network Snapshot",
            "artistname": "MusicChain Collective",
            "genre": "Live Top 13",
            "is_aggregate": True,
            "live": True,
            "listenings": totals.get("listenings", 0),
            "playtime": totals.get("playtime", 0),
            "likes": totals.get("likes", 0),
            "boosts": totals.get("boosts", 0),
            "follows": totals.get("follows", 0),
            "downloads": totals.get("downloads", 0),
            "comments": totals.get("comments", 0),
            "mccc": totals.get("mccc", 0),
            "fuel": totals.get("fuel", 0),
            "gas": totals.get("gas", 0),
            "roi": _coherent_roi(
                totals.get("mccc", 0),
                totals.get("base_fuel", totals.get("fuel", 0)),
                totals.get("roi_all", totals.get("roi", 0)),
            ),
        }

    if anchor_block is not None:
        return {
            "id": anchor_block.id,
            "timestamp": anchor_block.timestamp,
            "block_hash": anchor_block.block_hash,
            "previous_hash": anchor_block.previous_hash,
            "nonce": anchor_block.nonce,
            "title": "MusicChain Network Snapshot",
            "artistname": "MusicChain Collective",
            "genre": "Aggregate Top 13",
            "is_aggregate": True,
            "listenings": totals.get("listenings", 0),
            "playtime": totals.get("playtime", 0),
            "likes": totals.get("likes", 0),
            "boosts": totals.get("boosts", 0),
            "follows": totals.get("follows", 0),
            "downloads": totals.get("downloads", 0),
            "comments": totals.get("comments", 0),
            "mccc": totals.get("mccc", 0),
            "fuel": totals.get("fuel", 0),
            "gas": totals.get("gas", 0),
            "roi": totals.get("roi_all", totals.get("roi", 0)),
        }

    genesis = (
        session.query(TrackBlock)
        .filter(TrackBlock.track_id.is_(None))
        .order_by(TrackBlock.id.asc())
        .first()
    )
    if genesis is not None:
        return {
            "id": genesis.id,
            "timestamp": genesis.timestamp or now,
            "block_hash": genesis.block_hash,
            "previous_hash": genesis.previous_hash,
            "nonce": genesis.nonce,
            "title": "MusicChain Genesis Snapshot",
            "artistname": "MusicChain Collective",
            "genre": "Genesis",
            "is_aggregate": True,
            "listenings": totals.get("listenings", 0),
            "playtime": totals.get("playtime", 0),
            "likes": totals.get("likes", 0),
            "boosts": totals.get("boosts", 0),
            "follows": totals.get("follows", 0),
            "downloads": totals.get("downloads", 0),
            "comments": totals.get("comments", 0),
            "mccc": totals.get("mccc", 0),
            "fuel": totals.get("fuel", 0),
            "gas": totals.get("gas", 0),
            "roi": totals.get("roi_all", totals.get("roi", 0)),
        }

    payload = {
        "top13": [
            {"track_id": r.get("track_id"), "rank": r.get("rank")}
            for r in (top13_rows or [])
        ],
        "timestamp": now.isoformat(),
        "totals": totals,
    }
    block_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode()
    ).hexdigest()

    return {
        "id": None,
        "timestamp": now,
        "block_hash": block_hash,
        "previous_hash": None,
        "nonce": len(top13_rows or []),
        "title": "MusicChain Live Snapshot",
        "artistname": "MusicChain Collective",
        "genre": "Live Top 13",
        "is_aggregate": True,
        "listenings": totals.get("listenings", 0),
        "playtime": totals.get("playtime", 0),
        "likes": totals.get("likes", 0),
        "boosts": totals.get("boosts", 0),
        "follows": totals.get("follows", 0),
        "downloads": totals.get("downloads", 0),
        "comments": totals.get("comments", 0),
        "mccc": totals.get("mccc", 0),
        "fuel": totals.get("fuel", 0),
        "gas": totals.get("gas", 0),
        "roi": totals.get("roi_all", totals.get("roi", 0)),
    }


def build_soul_projections_for_trackblocks(
    blocks,
    per_track_totals,
    *,
    replay_soul=False,
    soul_theme="emoji",
    extra_track_ids=None,
    soul_states_out=None,
):
    """
    Batch soul / energy / analytics projections for track-block panels.

    Mutates ``blocks`` and ``per_track_totals`` when soul state exists.
    Returns (soul_by_track, soul_present_by_track, energy_proof_by_track).
    """
    soul_by_track = {}
    soul_present_by_track = {}
    energy_proof_by_track = {}

    try:
        from musicchain.identity.track_registry import get_track_registry
        from musicchain.presentation.soul_style import present_soul
        from routes.helpers.triad_helpers import (
            _recent_triad_messages,
            batch_get_track_soul_states,
            fetch_latest_listen_triad_events_batch,
            resolve_listener_names,
        )
        from musicchain.core.track_state import TrackState
        from musicchain.presentation.energy_bundle import build_energy_visual_proof_from_state
        from routes.trackblockchain.soul_projection_views import (
            apply_soul_state_to_block,
            apply_soul_state_to_per_track_totals,
            soul_view,
        )

        projection_track_ids = {
            int(b["track_id"])
            for b in blocks
            if b.get("track_id") is not None
        }
        if extra_track_ids:
            projection_track_ids.update(
                int(tid) for tid in extra_track_ids if tid is not None
            )
        if not projection_track_ids:
            return soul_by_track, soul_present_by_track, energy_proof_by_track

        id_list = list(projection_track_ids)
        soul_states = batch_get_track_soul_states(
            id_list,
            replay=replay_soul,
        )
        if isinstance(soul_states_out, dict):
            soul_states_out.update(soul_states)

        identities = get_track_registry().get_many(db.session, id_list)
        events_by_track = fetch_latest_listen_triad_events_batch(id_list, per_track_limit=1)
        listener_ids = [
            ev["listener_id"]
            for evs in events_by_track.values()
            for ev in evs[:1]
            if ev.get("listener_id")
        ]
        listener_names = resolve_listener_names(listener_ids) if listener_ids else {}

        blocks_by_tid = defaultdict(list)
        for block in blocks:
            btid = block.get("track_id")
            if btid is not None:
                blocks_by_tid[int(btid)].append(block)

        for tid, state in soul_states.items():
            totals = per_track_totals.setdefault(tid, {})
            apply_soul_state_to_per_track_totals(totals, state)
            identity = identities.get(tid)
            for block in blocks_by_tid.get(tid, ()):
                apply_soul_state_to_block(block, state)
                if identity:
                    block["title"] = identity.code
                    block["artistname"] = identity.creator
            events = events_by_track.get(tid) or []
            recent = _recent_triad_messages(
                events,
                identity=identity,
                listener_names=listener_names,
                limit=1,
            )
            soul_by_track[tid] = soul_view(
                state,
                identity=identity,
                recent_triads=recent,
            )
            soul_present_by_track[tid] = present_soul(
                soul_by_track[tid],
                theme=soul_theme,
            )
            energy_proof_by_track[tid] = build_energy_visual_proof_from_state(
                TrackState.from_track_soul_state(state),
            )
    except Exception as exc:
        logger.exception("Failed to build track soul projections: %s", exc)

    return soul_by_track, soul_present_by_track, energy_proof_by_track


def build_per_track_totals_for_track_ids(track_ids):
    """Progression + TFPS overlay for a page of tracks (library, etc.)."""
    per_track_totals = {}
    if not track_ids:
        return per_track_totals

    unique_ids = sorted({int(tid) for tid in track_ids if tid is not None})
    try:
        raw_progressions = batch_compute_progression_json(db.session, unique_ids)
    except Exception as exc:
        logger.exception("Failed batch progression for tracks: %s", exc)
        raw_progressions = {}

    progressions = {
        tid: _normalize_track_progression(raw_progressions.get(tid, {}))
        for tid in unique_ids
    }
    try:
        progressions = batch_enrich_progressions_with_field_pressure(
            db.session,
            progressions,
            window_end=today_berlin(),
        )
    except Exception as exc:
        logger.warning("Batch field pressure skipped: %s", exc)

    for tid in unique_ids:
        prog = progressions.get(tid) or _normalize_track_progression({})
        per_track_totals[tid] = {
            **prog,
            "track_follows": prog.get("follows", 0),
        }
    return per_track_totals


def get_user_profile_trackblocks(profile_user_id):
    """
    Read-only TrackBlock payload for user.html (no DB writes).
    Returns (user_trackblocks, per_track_totals).
    """
    user_trackblocks = []
    per_track_totals = {}
    try:
        track_blocks = TrackBlock.query.order_by(TrackBlock.id).all()
        track_block_map = {
            block.track_id: block
            for block in track_blocks
            if block.track_id is not None
        }

        all_tracks_ordered = db.session.query(Track).order_by(Track.id).all()
        all_track_ids = [t.id for t in all_tracks_ordered]

        try:
            raw_progressions = batch_compute_progression_json(db.session, all_track_ids)
        except Exception as exc:
            logger.exception("Failed batch progression for profile trackblocks: %s", exc)
            raw_progressions = {}

        progressions = {
            tid: _normalize_track_progression(raw_progressions.get(tid, {}))
            for tid in all_track_ids
        }
        try:
            progressions = batch_enrich_progressions_with_field_pressure(
                db.session,
                progressions,
                window_end=today_berlin(),
            )
        except Exception as exc:
            logger.warning("Batch field pressure skipped for profile: %s", exc)

        blocks_serialized = []
        for track in all_tracks_ordered:
            progression = progressions.get(track.id) or _normalize_track_progression({})
            per_track_totals[track.id] = {
                **progression,
                "track_follows": progression.get("follows", 0),
            }

            if track.user_id != profile_user_id:
                continue

            target_block = track_block_map.get(track.id)
            if not target_block:
                logger.warning(
                    "No TrackBlock found for profile user track %s (%s)",
                    track.id,
                    track.title,
                )
                continue

            blocks_serialized.append({
                "id": target_block.id,
                "track_id": target_block.track_id,
                "title": target_block.title,
                "artistname": target_block.artistname,
                "block_hash": target_block.block_hash,
                "previous_hash": target_block.previous_hash,
                "nonce": target_block.nonce,
                "timestamp": target_block.timestamp,
                "total_mccc": progression["mccc"],
                "total_fuel": progression["fuel"],
                "total_gas": progression["gas"],
            })

        for idx, block in enumerate(blocks_serialized, start=1):
            block["blockchain_sequence"] = idx

        user_trackblocks = blocks_serialized
        logger.info(
            "Loaded %s user trackblocks for profile user_id=%s",
            len(user_trackblocks),
            profile_user_id,
        )
    except Exception as exc:
        logger.error(
            "Error getting user trackblocks for user_id=%s: %s",
            profile_user_id,
            exc,
        )
        user_trackblocks = []

    return user_trackblocks, per_track_totals
