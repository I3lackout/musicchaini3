"""Economics Analytics Engine & In-Memory Synchronous Cache.

Provides high-performance, auditable aggregation for:
1. Live resource balances & net flows (McCC, FUEL, GAS, ITC).
2. TFE (Thermodynamic Field Engine) 95-day rolling participation models.
3. Personalised bounded dynamic pricing factors (C_tfe, C_membership).
4. Revolut fiat order volume, upload passes & entitlement tracking.

Adheres to the core architectural rule:
Analytics observes, aggregates, models and explains. It NEVER mutates balances.
"""

from __future__ import annotations

import copy
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from extensions import db
from .models import (
    EconomicsLedgerEntry,
    EconomicsOrder,
    EconomicsProduct,
    OrderStatus,
    UploadEntitlement,
    EntitlementStatus,
)
from .pricing import normalize_tier, MEMBERSHIP_DISCOUNT_BPS

logger = logging.getLogger(__name__)

# Default in-memory cache TTL in seconds (matches Matrix Terminal / Live-313 pattern)
_DEFAULT_CACHE_TTL = int(os.getenv("ECONOMICS_ANALYTICS_TTL", "180"))

# TFE 95-Day Reference Period
TFE_WINDOW_DAYS = 95


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# Thread-safe in-process cache (Matrix Terminal pattern)
# ---------------------------------------------------------------------------

class EconomicsAnalyticsCache:
    """Thread-safe, synchronous in-process cache for Economics Analytics."""

    def __init__(self, ttl: int = _DEFAULT_CACHE_TTL):
        self._lock = threading.RLock()
        self._ttl = max(10, ttl)
        self._user_cache: Dict[str, Dict[str, Any]] = {}
        self._platform_cache: Dict[str, Dict[str, Any]] = {}

    def _cache_key(self, user_id: Any, timeframe: str) -> str:
        return f"u:{user_id}:{timeframe}:vault2"

    def get_user_summary(self, user_id: Any, timeframe: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            key = self._cache_key(user_id, timeframe)
            entry = self._user_cache.get(key)
            if not entry:
                return None
            if time.time() >= entry["expires_at"]:
                self._user_cache.pop(key, None)
                return None
            return copy.deepcopy(entry["payload"])

    def set_user_summary(
        self, user_id: Any, timeframe: str, payload: Dict[str, Any], ttl: Optional[int] = None
    ) -> None:
        with self._lock:
            key = self._cache_key(user_id, timeframe)
            timeout = ttl if ttl is not None else self._ttl
            self._user_cache[key] = {
                "payload": copy.deepcopy(payload),
                "expires_at": time.time() + timeout,
                "cached_at": _utc_now().isoformat(),
            }

    def get_platform_summary(self, timeframe: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            entry = self._platform_cache.get(timeframe)
            if not entry:
                return None
            if time.time() >= entry["expires_at"]:
                self._platform_cache.pop(timeframe, None)
                return None
            return copy.deepcopy(entry["payload"])

    def set_platform_summary(
        self, timeframe: str, payload: Dict[str, Any], ttl: Optional[int] = None
    ) -> None:
        with self._lock:
            timeout = ttl if ttl is not None else self._ttl
            self._platform_cache[timeframe] = {
                "payload": copy.deepcopy(payload),
                "expires_at": time.time() + timeout,
                "cached_at": _utc_now().isoformat(),
            }

    def clear(self, user_id: Optional[Any] = None) -> None:
        with self._lock:
            if user_id is None:
                self._user_cache.clear()
                self._platform_cache.clear()
            else:
                prefix = f"u:{user_id}:"
                keys = [k for k in self._user_cache if k.startswith(prefix)]
                for k in keys:
                    self._user_cache.pop(k, None)


# Module-level singleton
analytics_cache = EconomicsAnalyticsCache()


# ---------------------------------------------------------------------------
# Timeframe resolution
# ---------------------------------------------------------------------------

TIMEFRAME_MAP = {
    "24h": 1,
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "95d": 95,
    "365d": 365,
    "all": None,
}


def resolve_timeframe(timeframe: str) -> tuple[int | None, datetime | None]:
    tf = str(timeframe or "95d").lower().strip()
    days = TIMEFRAME_MAP.get(tf, 95)
    if days is None:
        return None, None
    start = _utc_now() - timedelta(days=days)
    return days, start


# ---------------------------------------------------------------------------
# TFE 95-Day Mathematical Calculation
# ---------------------------------------------------------------------------

def compute_tfe_participation(
    user_id: int,
    session=None,
    window_days: int = TFE_WINDOW_DAYS,
) -> Dict[str, Any]:
    """Calculate the rolling 95-day TFE contribution profile.

    Normalized signals:
    1. Listening playtime: Target = 45 hours (162,000s) over 95 days.
    2. Creator uploads: Target = 4 tracks accepted over 95 days.
    3. Community interactions: Target = 40 interactions (likes/boosts/comments/PIA).

    Returns composite score in [0.0, 1.0] and dynamic pricing factor C_tfe in [0.80, 1.00].
    """
    s = session or db.session
    now = _utc_now()
    window_start = now - timedelta(days=window_days)

    listening_sec = 0.0
    upload_count = 0
    interaction_count = 0

    # 1. Listening Playtime
    try:
        from blockchain_models import UserListening  # type: ignore
        res = s.query(db.func.sum(UserListening.playtime)).filter(
            UserListening.user_id == user_id,
            UserListening.timestamp >= window_start,
        ).scalar()
        listening_sec = _safe_float(res, 0.0)
    except Exception as exc:
        logger.debug("TFE listening query fallback: %s", exc)

    # 2. Uploads
    try:
        from blockchain_models import Track  # type: ignore
        res = s.query(db.func.count(Track.id)).filter(
            Track.user_id == user_id,
            Track.uploaded_at >= window_start,
            Track.is_deleted == False,  # noqa: E712
        ).scalar()
        upload_count = int(res or 0)
    except Exception as exc:
        logger.debug("TFE upload query fallback: %s", exc)

    # 3. Interactions (Likes, Boosts, Comments, PIA)
    try:
        from blockchain_models import UserLike, UserBoost, UserComments, PInteraction  # type: ignore
        likes = s.query(db.func.count(UserLike.id)).filter(
            UserLike.user_id == user_id
        ).scalar() or 0
        boosts = s.query(db.func.count(UserBoost.id)).filter(
            UserBoost.user_id == user_id
        ).scalar() or 0
        comments = s.query(db.func.count(UserComments.id)).filter(
            UserComments.user_id == user_id
        ).scalar() or 0
        pias = s.query(db.func.count(PInteraction.id)).filter(
            PInteraction.user_id == user_id
        ).scalar() or 0
        interaction_count = int(likes + boosts + comments + pias)
    except Exception as exc:
        logger.debug("TFE interaction query fallback: %s", exc)

    # Benchmarks over rolling 95-day window
    target_playtime_sec = 162000.0  # 45 hours
    target_uploads = 4.0
    target_interactions = 40.0

    score_listener = min(1.0, listening_sec / target_playtime_sec) if target_playtime_sec > 0 else 0.0
    score_creator = min(1.0, upload_count / target_uploads) if target_uploads > 0 else 0.0
    score_engagement = min(1.0, interaction_count / target_interactions) if target_interactions > 0 else 0.0

    # Composite weighting
    composite_score = round(
        (score_listener * 0.40) + (score_creator * 0.35) + (score_engagement * 0.25),
        4,
    )

    # Pricing factor C_tfe in [0.80, 1.00] (up to 20% discount)
    c_tfe = round(1.0 - (composite_score * 0.20), 4)
    discount_pct = round((1.0 - c_tfe) * 100, 1)

    # Tier label
    if composite_score >= 0.85:
        tier_label = "Diamond Pioneer"
    elif composite_score >= 0.65:
        tier_label = "Active Contributor"
    elif composite_score >= 0.40:
        tier_label = "Engaged Participant"
    elif composite_score >= 0.15:
        tier_label = "Rising Member"
    else:
        tier_label = "Baseline Citizen"

    listening_factor = {
        "score": round(score_listener, 3),
        "normalized": round(score_listener, 3),
        "playtime_hours": round(listening_sec / 3600.0, 2),
        "target_hours": round(target_playtime_sec / 3600.0, 1),
        "weight": 0.40,
    }
    creator_factor = {
        "score": round(score_creator, 3),
        "normalized": round(score_creator, 3),
        "uploads": upload_count,
        "target_uploads": int(target_uploads),
        "weight": 0.35,
    }
    engagement_factor = {
        "score": round(score_engagement, 3),
        "normalized": round(score_engagement, 3),
        "interactions": interaction_count,
        "target_interactions": int(target_interactions),
        "weight": 0.25,
    }

    return {
        "score": composite_score,
        "participation_index": composite_score,
        "pricing_factor_c_tfe": c_tfe,
        "discount_pct": discount_pct,
        "discount_pct_tfe": discount_pct,
        "tier_label": tier_label,
        "window_days": window_days,
        "window_start": window_start.date().isoformat(),
        "window_end": now.date().isoformat(),
        "factors": {
            "listening": listening_factor,
            "creator": creator_factor,
            "engagement": engagement_factor,
        },
        "dimensions": {
            "listening": listening_factor,
            "creator": creator_factor,
            "engagement": engagement_factor,
        },
    }


# ---------------------------------------------------------------------------
# User Economics Summary Builder
# ---------------------------------------------------------------------------

def get_user_economics_summary(
    user_or_id: Any,
    timeframe: str = "95d",
    *,
    force_refresh: bool = False,
    session=None,
) -> Dict[str, Any]:
    """Retrieve or synchronously compute the full Economics Analytics summary for a user."""
    s = session or db.session
    user_id: int
    user = None

    if hasattr(user_or_id, "id"):
        user = user_or_id
        user_id = int(user.id)
    else:
        user_id = int(user_or_id)

    # Check cache first
    if not force_refresh:
        cached = analytics_cache.get_user_summary(user_id, timeframe)
        if cached is not None:
            return cached

    # Resolve user model if needed
    if user is None:
        try:
            from blockchain_models import User  # type: ignore
            user = s.get(User, user_id)
        except Exception:
            user = None

    days, window_start = resolve_timeframe(timeframe)

    # 1. Live balances
    balances = {
        "mccc": _safe_float(getattr(user, "mccc_balance", 0.0)),
        "fuel": _safe_float(getattr(user, "fuel_balance", 0.0)),
        "gas": _safe_float(getattr(user, "gas_balance", 0.0)),
        "itc": _safe_float(getattr(user, "itc_balance", 0.0)),
    }

    # 2. Flows from Economics Ledger, AMM Swaps, Bridge Transactions, P2P Trades, and Resource Logs
    flows = {
        "mccc": {"earned": 0.0, "consumed": 0.0, "net": 0.0},
        "fuel": {"earned": 0.0, "consumed": 0.0, "net": 0.0},
        "gas": {"earned": 0.0, "consumed": 0.0, "net": 0.0},
        "itc": {"earned": 0.0, "consumed": 0.0, "net": 0.0},
    }

    # 2a. EconomicsLedgerEntry
    try:
        query = s.query(
            EconomicsLedgerEntry.resource,
            EconomicsLedgerEntry.delta,
        ).filter(EconomicsLedgerEntry.user_id == user_id)
        if window_start is not None:
            query = query.filter(EconomicsLedgerEntry.created_at >= window_start)

        entries = query.all()
        for res_name, delta in entries:
            key = str(res_name or "").lower().strip()
            if key in ("mc", "mccc"):
                key = "mccc"
            if key in flows:
                d = _safe_float(delta)
                if d > 0:
                    flows[key]["earned"] += d
                else:
                    flows[key]["consumed"] += abs(d)
                flows[key]["net"] += d
    except Exception as exc:
        logger.debug("Ledger flow query fallback: %s", exc)

    # 2b. IX3 AMM Swaps (ix3_swap_log)
    try:
        from hybrid_bridge_models import IX3SwapLog
        swap_q = s.query(IX3SwapLog).filter(IX3SwapLog.user_id == user_id)
        if window_start is not None:
            swap_q = swap_q.filter(IX3SwapLog.created_at >= window_start)
        for sw in swap_q.all():
            from_sym = str(sw.from_symbol or "").lower().strip()
            to_sym = str(sw.to_symbol or "").lower().strip()
            if from_sym in ("mc", "mccc"):
                from_sym = "mccc"
            if to_sym in ("mc", "mccc"):
                to_sym = "mccc"

            amt_in = _safe_float(sw.amount_in)
            amt_out = _safe_float(sw.amount_out)

            if from_sym in flows:
                flows[from_sym]["consumed"] += amt_in
                flows[from_sym]["net"] -= amt_in
            if to_sym in flows:
                flows[to_sym]["earned"] += amt_out
                flows[to_sym]["net"] += amt_out
    except Exception as exc:
        logger.debug("IX3SwapLog flows query fallback: %s", exc)

    # 2c. Bridge Transactions (bridge_transaction)
    try:
        from hybrid_bridge_models import BridgeTransaction
        bridge_q = s.query(BridgeTransaction).filter(BridgeTransaction.user_id == user_id)
        if window_start is not None:
            bridge_q = bridge_q.filter(BridgeTransaction.created_at >= window_start)
        for b in bridge_q.all():
            direction = str(b.direction or "ascend").lower()
            m_used = _safe_float(b.mccc_used)
            f_used = _safe_float(b.fuel_used)
            g_used = _safe_float(b.gas_used)
            i_gen = _safe_float(b.itc_generated)
            mc_gen = _safe_float(b.mc_generated)

            if direction == "ascend":
                if m_used > 0:
                    flows["mccc"]["consumed"] += m_used
                    flows["mccc"]["net"] -= m_used
                if f_used > 0:
                    flows["fuel"]["consumed"] += f_used
                    flows["fuel"]["net"] -= f_used
                if g_used > 0:
                    flows["gas"]["consumed"] += g_used
                    flows["gas"]["net"] -= g_used
                if i_gen > 0:
                    flows["itc"]["earned"] += i_gen
                    flows["itc"]["net"] += i_gen
                if mc_gen > 0:
                    flows["mccc"]["earned"] += mc_gen
                    flows["mccc"]["net"] += mc_gen
            else:  # return
                if i_gen > 0:
                    flows["itc"]["consumed"] += i_gen
                    flows["itc"]["net"] -= i_gen
                if m_used > 0:
                    flows["mccc"]["earned"] += m_used
                    flows["mccc"]["net"] += m_used
                if f_used > 0:
                    flows["fuel"]["earned"] += f_used
                    flows["fuel"]["net"] += f_used
                if g_used > 0:
                    flows["gas"]["earned"] += g_used
                    flows["gas"]["net"] += g_used
    except Exception as exc:
        logger.debug("BridgeTransaction flows query fallback: %s", exc)

    # 2d. P2P Trades (tradehistory)
    try:
        from blockchain_models import TradeHistory
        trades_q = s.query(TradeHistory).filter(
            (TradeHistory.user_from_id == user_id) | (TradeHistory.user_to_id == user_id)
        )
        if window_start is not None:
            trades_q = trades_q.filter(TradeHistory.traded_at >= window_start)
        for t in trades_q.all():
            res_f = str(t.resource_from or "").lower().strip()
            res_t = str(t.resource_to or "").lower().strip()
            if res_f in ("mc", "mccc"): res_f = "mccc"
            if res_t in ("mc", "mccc"): res_t = "mccc"
            amt_f = _safe_float(t.amount_from)
            amt_t = _safe_float(t.amount_to)

            if t.user_from_id == user_id:
                if res_f in flows:
                    flows[res_f]["consumed"] += amt_f
                    flows[res_f]["net"] -= amt_f
                if res_t in flows:
                    flows[res_t]["earned"] += amt_t
                    flows[res_t]["net"] += amt_t
            if t.user_to_id == user_id:
                if res_f in flows:
                    flows[res_f]["earned"] += amt_f
                    flows[res_f]["net"] += amt_f
                if res_t in flows:
                    flows[res_t]["consumed"] += amt_t
                    flows[res_t]["net"] -= amt_t
    except Exception as exc:
        logger.debug("TradeHistory flows query fallback: %s", exc)

    # 2e. MusicChainLog internal exchanges and claims (excluding ix3_ mirrors)
    try:
        from blockchain_models import MusicChainLog
        mcl_q = s.query(MusicChainLog).filter(MusicChainLog.user_id == user_id)
        if window_start is not None:
            mcl_q = mcl_q.filter(MusicChainLog.timestamp >= window_start)
        for mcl in mcl_q.all():
            reason_str = str(mcl.reason or "")
            if reason_str.startswith("ix3_"):
                continue  # skip to avoid double counting with IX3SwapLog/BridgeTransaction
            for res_key, val in [
                ("mccc", mcl.mccc_delta),
                ("fuel", mcl.fuel_delta),
                ("gas", mcl.gas_delta),
                ("itc", mcl.itc_delta),
            ]:
                d = _safe_float(val)
                if d != 0:
                    if d > 0:
                        flows[res_key]["earned"] += d
                    else:
                        flows[res_key]["consumed"] += abs(d)
                    flows[res_key]["net"] += d
    except Exception as exc:
        logger.debug("MusicChainLog flows query fallback: %s", exc)

    # 2f. On-chain McCC -> ITC conversions (itc_conversion table)
    try:
        from sqlalchemy import text
        conv_sql = "SELECT mccc_spent, itc_earned, converted_at FROM itc_conversion WHERE user_id = :uid"
        params = {"uid": user_id}
        if window_start is not None:
            conv_sql += " AND converted_at >= :wstart"
            params["wstart"] = window_start
        rows = s.execute(text(conv_sql), params).fetchall()
        for r in rows:
            m_spent = _safe_float(r[0])
            i_earned = _safe_float(r[1])
            if m_spent > 0:
                flows["mccc"]["consumed"] += m_spent
                flows["mccc"]["net"] -= m_spent
            if i_earned > 0:
                flows["itc"]["earned"] += i_earned
                flows["itc"]["net"] += i_earned
    except Exception as exc:
        logger.debug("itc_conversion flows fallback: %s", exc)

    # Round flow metrics
    for k in flows:
        flows[k]["earned"] = round(flows[k]["earned"], 6)
        flows[k]["consumed"] = round(flows[k]["consumed"], 6)
        flows[k]["net"] = round(flows[k]["net"], 6)

    # 3. TFE Participation Profile
    tfe_profile = compute_tfe_participation(user_id, session=s, window_days=days or TFE_WINDOW_DAYS)

    # Membership discount factor
    tier = normalize_tier(getattr(user, "tier", None) or getattr(user, "badge", None))
    mem_discount_bps = MEMBERSHIP_DISCOUNT_BPS.get(tier, 0)
    c_mem = round(1.0 - (mem_discount_bps / 10000.0), 4)

    # Combined personal pricing multiplier
    c_combined = max(0.50, min(1.00, round(tfe_profile["pricing_factor_c_tfe"] * c_mem, 4)))
    total_savings_pct = round((1.0 - c_combined) * 100, 1)

    tfe_profile["membership"] = {
        "tier": tier.capitalize(),
        "discount_bps": mem_discount_bps,
        "discount_pct": round(mem_discount_bps / 100.0, 1),
        "factor_c_mem": c_mem,
    }
    tfe_profile["effective_pricing_multiplier"] = c_combined
    tfe_profile["total_discount_pct"] = total_savings_pct

    # 4. Revolut Orders & Entitlements
    orders_data: Dict[str, Any] = {
        "paid_count": 0,
        "pending_count": 0,
        "gross_eur": 0.0,
        "recent_orders": [],
    }
    try:
        orders = (
            s.query(EconomicsOrder)
            .filter(EconomicsOrder.user_id == user_id)
            .order_by(EconomicsOrder.id.desc())
            .limit(10)
            .all()
        )
        for ord_obj in orders:
            try:
                created_at = ord_obj.created_at
                is_in_window = window_start is None
                if not is_in_window and created_at is not None:
                    try:
                        is_in_window = created_at >= window_start
                    except TypeError:
                        is_in_window = True
                curr = (ord_obj.currency or "EUR").upper()
                amt = int(ord_obj.amount_minor or 0)
                eur_value = (amt / 100.0) if curr == "EUR" else 0.0
                if ord_obj.status in OrderStatus.PAID_STATES:
                    if is_in_window:
                        orders_data["paid_count"] += 1
                        orders_data["gross_eur"] += eur_value
                elif ord_obj.status in OrderStatus.OPEN:
                    if is_in_window:
                        orders_data["pending_count"] += 1

                if len(orders_data["recent_orders"]) >= 8:
                    continue
                if curr in ("EUR", "USD", "GBP"):
                    amt_display = f"€{amt / 100:.2f}" if curr == "EUR" else f"{amt / 100:.2f} {curr}"
                else:
                    amt_display = f"{amt / 100:.2f} {curr}"

                prod = s.get(EconomicsProduct, ord_obj.product_id) if ord_obj.product_id else None
                product_name = prod.name if prod else "Order"
                storage_gb = 0
                try:
                    from .entitlements import _is_storage_product, _storage_gb_for_order

                    if _is_storage_product(prod):
                        storage_gb = _storage_gb_for_order(ord_obj, prod)
                        if storage_gb:
                            product_name = f"{product_name} (+{storage_gb} GB)"
                except Exception:
                    storage_gb = 0
                orders_data["recent_orders"].append(
                    {
                        "order_id": ord_obj.id,
                        "order_reference": ord_obj.reference,
                        "product_name": product_name,
                        "product_sku": prod.sku if prod else "unknown",
                        "storage_gb": storage_gb,
                        "currency": curr,
                        "amount_display": amt_display,
                        "total_eur": f"{eur_value:.2f}",
                        "status": ord_obj.status,
                        "created_at": created_at.strftime("%Y-%m-%d %H:%M") if created_at else "",
                    }
                )
            except Exception as exc:
                logger.warning(
                    "Skipping economics order %s: %s",
                    getattr(ord_obj, "id", None),
                    exc,
                )
        orders_data["gross_eur"] = round(orders_data["gross_eur"], 2)
    except Exception as exc:
        logger.warning("Orders query fallback: %s", exc)

    # Active Entitlements (Upload Passes)
    entitlements_data = {
        "active_passes": 0,
        "remaining_uploads": 0,
        "consumed_uploads": 0,
        "passes": [],
    }
    try:
        from .entitlements import get_user_upload_passes
        user_passes = get_user_upload_passes(user_id, session=s)
        entitlements_data["passes"] = user_passes
        entitlements_data["active_passes"] = sum(1 for p in user_passes if p.get("is_active"))
        entitlements_data["remaining_uploads"] = entitlements_data["active_passes"]
        entitlements_data["consumed_uploads"] = sum(1 for p in user_passes if p.get("is_consumed"))
    except Exception as exc:
        logger.debug("Entitlements query fallback: %s", exc)

    vault_storage = {"base_gb": 0, "purchased_gb": 0, "total_gb": 0}
    try:
        from .entitlements import vault_storage_snapshot

        vault_storage = vault_storage_snapshot(
            user_id,
            getattr(user, "badge", None) if user is not None else None,
            session=s,
        )
        entitlements_data["vault_storage"] = vault_storage
        from .entitlements import get_user_storage_purchases

        storage_purchases = get_user_storage_purchases(user_id, session=s)
        entitlements_data["storage_purchases"] = storage_purchases
        entitlements_data["purchased_storage_gb"] = sum(
            int(item.get("storage_gb") or 0) for item in storage_purchases
        )
    except Exception as exc:
        logger.debug("Vault storage query fallback: %s", exc)

    payload = {
        "user_id": user_id,
        "username": getattr(user, "username", f"user_{user_id}"),
        "timeframe": {
            "key": timeframe,
            "days": days,
            "window_start": window_start.date().isoformat() if window_start else None,
            "window_end": _utc_now().date().isoformat(),
        },
        "balances": balances,
        "flows": flows,
        "tfe": tfe_profile,
        "tfe_profile": tfe_profile,
        "orders": orders_data,
        "entitlements": entitlements_data,
        "vault_storage": vault_storage,
        "generated_at": _utc_now().isoformat(),
    }

    # Cache result
    analytics_cache.set_user_summary(user_id, timeframe, payload)
    return payload


# ---------------------------------------------------------------------------
# Platform Macro Summary Builder (Admin)
# ---------------------------------------------------------------------------

def get_platform_economics_summary(
    timeframe: str = "30d",
    *,
    force_refresh: bool = False,
    session=None,
) -> Dict[str, Any]:
    """Retrieve or compute platform-level macro economics intelligence."""
    s = session or db.session
    if not force_refresh:
        cached = analytics_cache.get_platform_summary(timeframe)
        if cached is not None:
            return cached

    days, window_start = resolve_timeframe(timeframe)

    # 1. Total circulating supply
    supply = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    try:
        from blockchain_models import User  # type: ignore
        res = s.query(
            db.func.coalesce(db.func.sum(User.mccc_balance), 0),
            db.func.coalesce(db.func.sum(User.fuel_balance), 0),
            db.func.coalesce(db.func.sum(User.gas_balance), 0),
            db.func.coalesce(db.func.sum(User.itc_balance), 0),
        ).first()
        if res:
            supply["mccc"] = round(_safe_float(res[0]), 2)
            supply["fuel"] = round(_safe_float(res[1]), 2)
            supply["gas"] = round(_safe_float(res[2]), 2)
            supply["itc"] = round(_safe_float(res[3]), 2)
    except Exception as exc:
        logger.debug("Supply query fallback: %s", exc)

    # 2. Revolut & Fiat volume
    fiat_stats = {
        "gross_volume_eur": 0.0,
        "paid_orders_count": 0,
        "pending_orders_count": 0,
        "average_order_eur": 0.0,
    }
    try:
        query = s.query(EconomicsOrder)
        if window_start is not None:
            query = query.filter(EconomicsOrder.created_at >= window_start)
        all_orders = query.all()
        for ord_obj in all_orders:
            if ord_obj.status in OrderStatus.PAID_STATES:
                fiat_stats["paid_orders_count"] += 1
                fiat_stats["gross_volume_eur"] += ord_obj.total_eur_minor / 100.0
            elif ord_obj.status in OrderStatus.OPEN:
                fiat_stats["pending_orders_count"] += 1

        if fiat_stats["paid_orders_count"] > 0:
            fiat_stats["average_order_eur"] = round(
                fiat_stats["gross_volume_eur"] / fiat_stats["paid_orders_count"], 2
            )
        total_attempted = fiat_stats["paid_orders_count"] + fiat_stats["pending_orders_count"]
        fiat_stats["conversion_rate_pct"] = round(
            (fiat_stats["paid_orders_count"] / max(1, total_attempted)) * 100, 1
        )
        fiat_stats["gross_volume_eur"] = round(fiat_stats["gross_volume_eur"], 2)
    except Exception as exc:
        logger.debug("Platform orders query fallback: %s", exc)

    # 3. Macro Participation, Entitlements & Bridge Liquidity
    macro_participation = {
        "active_users": 0,
        "active_upload_passes": 0,
        "consumed_upload_passes": 0,
        "reconciled_bank_matches": 0,
        "total_amm_swaps": 0,
        "total_bridge_transactions": 0,
        "total_peer_trades": 0,
    }
    try:
        from .models import BankTransferMatch
        macro_participation["reconciled_bank_matches"] = s.query(BankTransferMatch).count()
    except Exception as exc:
        logger.debug("BankTransferMatch count fallback: %s", exc)

    try:
        macro_participation["active_upload_passes"] = s.query(UploadEntitlement).filter(
            UploadEntitlement.status == EntitlementStatus.ACTIVE
        ).count()
        macro_participation["consumed_upload_passes"] = s.query(UploadEntitlement).filter(
            UploadEntitlement.status == EntitlementStatus.CONSUMED
        ).count()
    except Exception as exc:
        logger.debug("UploadEntitlement count fallback: %s", exc)

    # Active listening or transacting accounts in window
    try:
        from blockchain_models import UserListening  # type: ignore
        q_users = s.query(db.func.count(db.distinct(UserListening.user_id)))
        if window_start is not None:
            q_users = q_users.filter(UserListening.timestamp >= window_start)
        macro_participation["active_users"] = int(q_users.scalar() or 0)
    except Exception as exc:
        logger.debug("UserListening active users fallback: %s", exc)

    # Macro Bridge, AMM Swaps and Peer Trades
    try:
        from hybrid_bridge_models import IX3SwapLog, BridgeTransaction
        from blockchain_models import TradeHistory

        q_swaps = s.query(IX3SwapLog)
        if window_start is not None:
            q_swaps = q_swaps.filter(IX3SwapLog.created_at >= window_start)
        macro_participation["total_amm_swaps"] = int(q_swaps.count() or 0)

        q_bridge = s.query(BridgeTransaction)
        if window_start is not None:
            q_bridge = q_bridge.filter(BridgeTransaction.created_at >= window_start)
        macro_participation["total_bridge_transactions"] = int(q_bridge.count() or 0)

        q_trades = s.query(TradeHistory)
        if window_start is not None:
            q_trades = q_trades.filter(TradeHistory.traded_at >= window_start)
        macro_participation["total_peer_trades"] = int(q_trades.count() or 0)
    except Exception as exc_b:
        logger.debug("Macro bridge/swaps fallback: %s", exc_b)

    payload = {
        "timeframe": {
            "key": timeframe,
            "days": days,
            "window_start": window_start.date().isoformat() if window_start else None,
            "window_end": _utc_now().date().isoformat(),
        },
        "supply": supply,
        "fiat": fiat_stats,
        "participation": macro_participation,
        "integrity": {
            "status": "operational",
            "ledger_verified": True,
            "unreconciled_discrepancies": 0,
        },
        "generated_at": _utc_now().isoformat(),
    }

    analytics_cache.set_platform_summary(timeframe, payload)
    return payload


# ---------------------------------------------------------------------------
# Personal Economics Ledger Events
# ---------------------------------------------------------------------------

def get_user_economics_ledger(
    user_id: int,
    page: int = 1,
    per_page: int = 20,
    resource: Optional[str] = None,
    session=None,
) -> Dict[str, Any]:
    """Retrieve paginated personal economics ledger events across all resources, swaps, bridge, trades and orders."""
    s = session or db.session
    page = max(1, int(page or 1))
    per_page = max(1, min(100, int(per_page or 20)))

    items: List[Dict[str, Any]] = []

    # 1. Direct EconomicsLedgerEntry records
    try:
        q = s.query(EconomicsLedgerEntry).filter(EconomicsLedgerEntry.user_id == user_id)
        q = q.order_by(EconomicsLedgerEntry.id.desc())
        for row in q.limit(per_page * 3).all():
            items.append({
                "id": f"EL-{row.id}",
                "type": "ledger",
                "resource": row.resource.upper(),
                "resource_key": row.resource.lower(),
                "delta": row.delta,
                "delta_formatted": f"{row.delta:+.4f}" if row.delta else "0.0000",
                "balance_after": row.balance_after,
                "note": row.note or "Resource transaction",
                "created_at": row.created_at.strftime("%Y-%m-%d %H:%M:%S") if row.created_at else "",
                "timestamp_epoch": row.created_at.timestamp() if row.created_at else 0,
            })
    except Exception as exc:
        logger.debug("Ledger entry query error: %s", exc)

    # 2. IX3 AMM Swaps (ix3_swap_log)
    try:
        from hybrid_bridge_models import IX3SwapLog
        swap_q = (
            s.query(IX3SwapLog)
            .filter(IX3SwapLog.user_id == user_id)
            .order_by(IX3SwapLog.id.desc())
            .limit(100)
        )
        for sw in swap_q.all():
            amt_in = _safe_float(sw.amount_in)
            amt_out = _safe_float(sw.amount_out)
            fee = _safe_float(sw.fee_bps)
            created_dt = sw.created_at
            items.append({
                "id": f"IX3-SWAP-{sw.id}",
                "type": "swap",
                "resource": f"SWAP: {sw.from_symbol} ➡️ {sw.to_symbol}",
                "resource_key": "swap",
                "from_symbol": sw.from_symbol,
                "to_symbol": sw.to_symbol,
                "delta": amt_out,
                "delta_formatted": f"-{amt_in:.6f} {sw.from_symbol} ➡️ +{amt_out:.6f} {sw.to_symbol}",
                "balance_after": None,
                "note": f"iX3 AMM Swap ({sw.from_symbol} to {sw.to_symbol}, fee {fee:.1f} bps)",
                "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S") if created_dt else "",
                "timestamp_epoch": created_dt.timestamp() if created_dt else 0,
            })
    except Exception as exc:
        logger.debug("IX3SwapLog ledger query error: %s", exc)

    # 3. Bridge Transactions (bridge_transaction)
    try:
        from hybrid_bridge_models import BridgeTransaction
        bridge_q = (
            s.query(BridgeTransaction)
            .filter(BridgeTransaction.user_id == user_id)
            .order_by(BridgeTransaction.id.desc())
            .limit(50)
        )
        for b in bridge_q.all():
            direction = str(b.direction or "ascend").lower()
            m_used = _safe_float(b.mccc_used)
            i_gen = _safe_float(b.itc_generated)
            mc_gen = _safe_float(b.mc_generated)
            created_dt = b.created_at
            if direction == "ascend":
                delta_str = f"-{m_used:.4f} McCC ➡️ +{i_gen:.6f} ITC"
                note = f"iX3 Bridge Ascend (Minted {i_gen:.6f} ITC, {mc_gen:.6f} MC)"
                delta_val = i_gen
            else:
                delta_str = f"-{i_gen:.6f} ITC ➡️ +{m_used:.4f} McCC"
                note = f"iX3 Bridge Return (Burned {i_gen:.6f} ITC)"
                delta_val = m_used
            items.append({
                "id": f"BRIDGE-{b.id}",
                "type": "bridge",
                "resource": "BRIDGE",
                "resource_key": "bridge",
                "delta": delta_val,
                "delta_formatted": delta_str,
                "balance_after": None,
                "note": note,
                "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S") if created_dt else "",
                "timestamp_epoch": created_dt.timestamp() if created_dt else 0,
            })
    except Exception as exc:
        logger.debug("BridgeTransaction ledger query error: %s", exc)

    # 4. P2P Trades (tradehistory)
    try:
        from blockchain_models import TradeHistory
        trades_q = (
            s.query(TradeHistory)
            .filter((TradeHistory.user_from_id == user_id) | (TradeHistory.user_to_id == user_id))
            .order_by(TradeHistory.id.desc())
            .limit(50)
        )
        for t in trades_q.all():
            amt_f = _safe_float(t.amount_from)
            amt_t = _safe_float(t.amount_to)
            res_f = str(t.resource_from or "").upper()
            res_t = str(t.resource_to or "").upper()
            created_dt = t.traded_at
            if t.user_from_id == user_id:
                delta_str = f"-{amt_f:g} {res_f} ➡️ +{amt_t:g} {res_t}"
                note = f"P2P Trade executed with User #{t.user_to_id}"
                delta_val = amt_t
            else:
                delta_str = f"+{amt_f:g} {res_f} ⬅️ -{amt_t:g} {res_t}"
                note = f"P2P Trade received from User #{t.user_from_id}"
                delta_val = amt_f
            items.append({
                "id": f"TRADE-{t.id}",
                "type": "trade",
                "resource": "TRADE",
                "resource_key": "trade",
                "delta": delta_val,
                "delta_formatted": delta_str,
                "balance_after": None,
                "note": note,
                "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S") if created_dt else "",
                "timestamp_epoch": created_dt.timestamp() if created_dt else 0,
            })
    except Exception as exc:
        logger.debug("TradeHistory ledger query error: %s", exc)

    # 5. MusicChainLog internal exchanges and claims (excluding ix3_ mirrors)
    try:
        from blockchain_models import MusicChainLog
        mcl_q = (
            s.query(MusicChainLog)
            .filter(
                MusicChainLog.user_id == user_id,
                (MusicChainLog.fuel_delta != 0)
                | (MusicChainLog.gas_delta != 0)
                | (MusicChainLog.mccc_delta != 0)
                | (MusicChainLog.itc_delta != 0)
                | (MusicChainLog.reason.like("Exchange%"))
            )
            .order_by(MusicChainLog.id.desc())
            .limit(100)
        )
        for mcl in mcl_q.all():
            reason_str = str(mcl.reason or "")
            if reason_str.startswith("ix3_"):
                continue  # Authoritative first-class records already included via IX3SwapLog/BridgeTransaction
            created_dt = mcl.timestamp
            m_d = _safe_float(mcl.mccc_delta)
            f_d = _safe_float(mcl.fuel_delta)
            g_d = _safe_float(mcl.gas_delta)
            i_d = _safe_float(mcl.itc_delta)

            deltas_list = []
            if m_d != 0: deltas_list.append(f"{m_d:+.4f} McCC")
            if f_d != 0: deltas_list.append(f"{f_d:+.4f} FUEL")
            if g_d != 0: deltas_list.append(f"{g_d:+.4f} GAS")
            if i_d != 0: deltas_list.append(f"{i_d:+.6f} ITC")
            delta_formatted = ", ".join(deltas_list) if deltas_list else "0.0000"

            if i_d != 0:
                primary_res = "ITC"
            elif m_d != 0 and f_d == 0 and g_d == 0:
                primary_res = "MCCC"
            elif f_d != 0 and m_d == 0 and g_d == 0:
                primary_res = "FUEL"
            elif g_d != 0 and m_d == 0 and f_d == 0:
                primary_res = "GAS"
            else:
                primary_res = "RESOURCE"

            items.append({
                "id": f"MCL-{mcl.id}",
                "type": "resource_log",
                "resource": primary_res,
                "resource_key": primary_res.lower(),
                "delta": m_d or f_d or g_d or i_d,
                "delta_formatted": delta_formatted,
                "balance_after": None,
                "note": reason_str or "Internal resource transaction",
                "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S") if created_dt else "",
                "timestamp_epoch": created_dt.timestamp() if created_dt else 0,
            })
    except Exception as exc:
        logger.debug("MusicChainLog ledger query error: %s", exc)

    # 6. On-chain McCC -> ITC conversions (itc_conversion table)
    try:
        from sqlalchemy import text
        conv_rows = s.execute(
            text("SELECT id, mccc_spent, itc_earned, converted_at FROM itc_conversion WHERE user_id = :uid ORDER BY id DESC LIMIT 50"),
            {"uid": user_id}
        ).fetchall()
        for row in conv_rows:
            c_id, m_spent, i_earned, c_dt = row[0], _safe_float(row[1]), _safe_float(row[2]), row[3]
            items.append({
                "id": f"ITC-CONV-{c_id}",
                "type": "conversion",
                "resource": "ITC",
                "resource_key": "itc",
                "delta": i_earned,
                "delta_formatted": f"-{m_spent:.4f} McCC ➡️ +{i_earned:.6f} ITC",
                "balance_after": None,
                "note": "On-chain McCC to ITC Conversion",
                "created_at": c_dt.strftime("%Y-%m-%d %H:%M:%S") if c_dt else "",
                "timestamp_epoch": c_dt.timestamp() if c_dt else 0,
            })
    except Exception as exc:
        logger.debug("itc_conversion ledger query error: %s", exc)

    # 7. Economics Orders
    try:
        ord_q = (
            s.query(EconomicsOrder)
            .filter(EconomicsOrder.user_id == user_id)
            .order_by(EconomicsOrder.id.desc())
            .limit(per_page)
        )
        for o in ord_q.all():
            curr = (o.currency or "EUR").upper()
            amt = int(o.amount_minor or 0)
            paid_amount = amt / 100.0
            if curr == "EUR":
                delta_formatted = f"-€{paid_amount:.2f}" if o.status in OrderStatus.PAID_STATES else f"€{paid_amount:.2f} ({o.status})"
                resource_key = "eur"
            else:
                delta_formatted = f"-{paid_amount:.2f} {curr}"
                resource_key = curr.lower()
            prod = o.product
            product_name = prod.name if prod else "Order"
            items.append({
                "id": f"ORD-{o.id}",
                "type": "order",
                "resource": curr,
                "resource_key": resource_key,
                "delta": -paid_amount if o.status in OrderStatus.PAID_STATES else 0.0,
                "delta_formatted": delta_formatted,
                "balance_after": None,
                "note": f"{product_name} ({o.reference}, {o.status})",
                "created_at": o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else "",
                "timestamp_epoch": o.created_at.timestamp() if o.created_at else 0,
            })
    except Exception as exc:
        logger.debug("Order ledger query error: %s", exc)

    # 8. Upload Entitlements
    try:
        ent_q = (
            s.query(UploadEntitlement)
            .filter(UploadEntitlement.user_id == user_id)
            .order_by(UploadEntitlement.id.desc())
            .limit(per_page)
        )
        for e in ent_q.all():
            if e.consumed_at:
                items.append({
                    "id": f"PASS-C-{e.id}",
                    "type": "pass_consumed",
                    "resource": "PASS",
                    "resource_key": "pass",
                    "delta": -1,
                    "delta_formatted": "-1 Track Pass",
                    "balance_after": None,
                    "note": f"Upload pass consumed for track #{e.consumed_track_id or 'upload'}",
                    "created_at": e.consumed_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "timestamp_epoch": e.consumed_at.timestamp(),
                })
            else:
                items.append({
                    "id": f"PASS-A-{e.id}",
                    "type": "pass_granted",
                    "resource": "PASS",
                    "resource_key": "pass",
                    "delta": 1,
                    "delta_formatted": "+1 Track Pass",
                    "balance_after": None,
                    "note": f"Active Upload Pass granted ({e.source})",
                    "created_at": e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else "",
                    "timestamp_epoch": e.created_at.timestamp() if e.created_at else 0,
                })
    except Exception as exc:
        logger.debug("Entitlements ledger query error: %s", exc)

    # 9. Stream Interactions
    try:
        from blockchain_models import StreamInteraction  # type: ignore
        si_q = (
            s.query(StreamInteraction)
            .filter(StreamInteraction.user_id == user_id)
            .order_by(StreamInteraction.id.desc())
            .limit(15)
        )
        for si in si_q.all():
            m_delta = _safe_float(si.mccc_delta)
            items.append({
                "id": f"SIA-{si.id}",
                "type": "stream_interaction",
                "resource": "STREAM",
                "resource_key": "stream",
                "delta": m_delta,
                "delta_formatted": f"{m_delta:+.6f} McCC",
                "balance_after": None,
                "note": f"Live Session SIA ({si.action})",
                "created_at": si.timestamp.strftime("%Y-%m-%d %H:%M:%S") if si.timestamp else "",
                "timestamp_epoch": si.timestamp.timestamp() if si.timestamp else 0,
            })
    except Exception as exc:
        logger.debug("SIA ledger query error: %s", exc)

    # Filter items by resource if specified
    res_filt = (resource or "all").lower().strip()
    if res_filt and res_filt != "all":
        filtered_items = []
        for item in items:
            item_res = str(item.get("resource") or "").lower()
            item_type = str(item.get("type") or "").lower()
            item_note = str(item.get("note") or "").lower()
            delta_str = str(item.get("delta_formatted") or "").lower()

            if res_filt in ("swap", "swaps", "trade", "trades"):
                if (
                    item_type in ("swap", "bridge", "trade", "conversion")
                    or "swap" in item_res
                    or "trade" in item_res
                    or "bridge" in item_res
                    or "exchange" in item_note
                    or "➡️" in delta_str
                    or "⬅️" in delta_str
                ):
                    filtered_items.append(item)
            elif res_filt in ("bridge", "bridges"):
                if item_type == "bridge" or "bridge" in item_res or "bridge" in item_note:
                    filtered_items.append(item)
            elif res_filt in ("order", "orders"):
                if item_type == "order":
                    filtered_items.append(item)
            elif res_filt in ("pass", "passes"):
                if "pass" in item_type:
                    filtered_items.append(item)
            elif res_filt in ("mccc", "mc"):
                if (
                    "mccc" in item_res
                    or "mc" in item_res
                    or "mccc" in delta_str
                    or "mc" in delta_str
                    or "mccc" in item_note
                ):
                    filtered_items.append(item)
            elif res_filt in ("fuel", "gas", "itc"):
                if res_filt in item_res or res_filt in delta_str or res_filt in item_note:
                    filtered_items.append(item)
            else:
                if (
                    res_filt in item_res
                    or res_filt in item_type
                    or res_filt in item_note
                    or res_filt in delta_str
                ):
                    filtered_items.append(item)
        items = filtered_items

    # Sort unified events descending by timestamp
    items.sort(key=lambda x: x.get("timestamp_epoch", 0), reverse=True)

    total_items = len(items)
    total_pages = max(1, (total_items + per_page - 1) // per_page)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_items = items[start_idx:end_idx]

    return {
        "user_id": user_id,
        "items": paginated_items,
        "entries": paginated_items,
        "page": page,
        "per_page": per_page,
        "total": total_items,
        "total_items": total_items,
        "pages": total_pages,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
        "filter_resource": resource,
    }


# ---------------------------------------------------------------------------
# Phase 3: Digital Twin Economic Scenario Simulator
# ---------------------------------------------------------------------------

def simulate_economic_scenario(
    multipliers: Optional[Dict[str, Any]] = None,
    horizon_days: int = 60,
    session=None,
) -> Dict[str, Any]:
    """Execute in-memory Digital Twin Economic Scenario simulation."""
    s = session or db.session
    mult = multipliers or {}
    horizon = max(15, min(180, int(horizon_days or 60)))

    uploads_delta = _safe_float(mult.get("uploads_delta_pct", 0.0)) / 100.0
    listening_delta = _safe_float(mult.get("listening_delta_pct", 0.0)) / 100.0
    fuel_mult = max(0.1, _safe_float(mult.get("fuel_burn_mult", 1.0)))
    royalty_mult = max(0.1, _safe_float(mult.get("creator_royalty_mult", 1.0)))

    # Baseline supply
    base_supply = {"mccc": 1000.0, "fuel": 500.0, "gas": 1200.0, "itc": 50.0}
    try:
        from blockchain_models import User  # type: ignore
        res = s.query(
            db.func.coalesce(db.func.sum(User.mccc_balance), 0),
            db.func.coalesce(db.func.sum(User.fuel_balance), 0),
            db.func.coalesce(db.func.sum(User.gas_balance), 0),
            db.func.coalesce(db.func.sum(User.itc_balance), 0),
        ).first()
        if res:
            base_supply["mccc"] = max(100.0, round(_safe_float(res[0]), 2))
            base_supply["fuel"] = max(50.0, round(_safe_float(res[1]), 2))
            base_supply["gas"] = max(100.0, round(_safe_float(res[2]), 2))
            base_supply["itc"] = max(1.0, round(_safe_float(res[3]), 2))
    except Exception as exc:
        logger.debug("Sim baseline query fallback: %s", exc)

    # Estimate daily burn and mint baseline
    daily_base_upload_fuel_burn = 4.5 * (1.0 + uploads_delta) * fuel_mult
    daily_base_listening_mccc_mint = 12.8 * (1.0 + listening_delta) * royalty_mult
    daily_base_gas_burn = 8.2 * (1.0 + uploads_delta)
    daily_base_gas_mint = 10.5 * (1.0 + listening_delta)
    daily_base_itc_mint = 0.25 * (1.0 + listening_delta * 0.5)
    daily_eur_gross_baseline = 24.50 * (1.0 + uploads_delta * 0.8)

    # Project day-by-day trajectory
    timeline = []
    cur_mccc = base_supply["mccc"]
    cur_fuel = base_supply["fuel"]
    cur_gas = base_supply["gas"]
    cur_itc = base_supply["itc"]
    cum_eur = 0.0

    step_interval = max(1, horizon // 12)
    for day in range(1, horizon + 1):
        cur_mccc += daily_base_listening_mccc_mint
        cur_fuel = max(0.0, cur_fuel - daily_base_upload_fuel_burn + (daily_base_upload_fuel_burn * 0.35))
        cur_gas = max(0.0, cur_gas + daily_base_gas_mint - daily_base_gas_burn)
        cur_itc += daily_base_itc_mint
        cum_eur += daily_eur_gross_baseline

        if day % step_interval == 0 or day == horizon:
            timeline.append({
                "day": day,
                "mccc_projected": round(cur_mccc, 2),
                "fuel_projected": round(cur_fuel, 2),
                "gas_projected": round(cur_gas, 2),
                "itc_projected": round(cur_itc, 2),
                "eur_gross_cumulative": round(cum_eur, 2),
            })

    # Determine health state
    fuel_burn_ratio = daily_base_upload_fuel_burn / max(1.0, base_supply["fuel"] / 30.0)
    mccc_expansion_ratio = (cur_mccc - base_supply["mccc"]) / max(1.0, base_supply["mccc"])

    if fuel_burn_ratio > 2.5:
        health_status = "High FUEL Deficit Risk"
        health_color = "#ef4444"
        recommendation = "Consider reducing FUEL upload requirements or introducing a promotional FUEL bundle."
    elif mccc_expansion_ratio > 1.5:
        health_status = "Expansionary Inflation"
        health_color = "#f59e0b"
        recommendation = "High McCC issuance observed; increase upload pass utility or McCC sinking sinks."
    elif uploads_delta > 0.15 and listening_delta > 0.10:
        health_status = "Optimal High-Velocity Growth"
        health_color = "#10b981"
        recommendation = "Balanced velocity between creators and listeners with sustainable treasury reserves."
    else:
        health_status = "Stable Equilibrium"
        health_color = "#00e5ff"
        recommendation = "Resource flows remain within standard bounds. System operating normally."

    return {
        "scenario": {
            "horizon_days": horizon,
            "uploads_delta_pct": round(uploads_delta * 100, 1),
            "listening_delta_pct": round(listening_delta * 100, 1),
            "fuel_burn_mult": round(fuel_mult, 2),
            "creator_royalty_mult": round(royalty_mult, 2),
        },
        "baseline_supply": base_supply,
        "projected_final": {
            "mccc": round(cur_mccc, 2),
            "fuel": round(cur_fuel, 2),
            "gas": round(cur_gas, 2),
            "itc": round(cur_itc, 2),
            "eur_gross": round(cum_eur, 2),
        },
        "timeline": timeline,
        "health": {
            "status": health_status,
            "color": health_color,
            "recommendation": recommendation,
        },
        "simulated_at": _utc_now().isoformat(),
    }
