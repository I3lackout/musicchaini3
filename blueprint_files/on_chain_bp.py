# musicchaini3/blueprint_files/on_chain_bp.py
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from flask import Blueprint, render_template, session, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, case, inspect

from i3_blockchain_pipeline import get_main_block_progress, i3_resource_pool
from hybrid_bridge_models import (
    IX3SmartContract,
    IX3ChunkRecord,
    IX3TunnelExchange,
    IX3SwapLog,
    IX3ChunkAuditLog,
    MusicChainLevelIdea,
    IX3ConsensusNode,
    GovernanceProposal,
    GovernanceVote,
)
from blockchain_models_onchain import (
    UserActiveChainBlock,
    UserPassiveChainBlock,
    MusicChainGlobalBlock,
)
from blockchain_models import (
    User,
    MusicChain,
    MusicChainOnchainTreasury,
    BlockModel,
    TradeHistory,
    UserFollower,
    UserListening,
    TInteraction,
    Track,
)
from extensions import db

# Create the Blueprint
on_chain_bp = Blueprint('on_chain_bp', __name__, url_prefix='/on_chain')


def _build_chunk_status(chunk_progress):
    mapping = {
        "activist": "Activist",
        "artist": "Creator Passive",
        "musicchain": "MusicChain Passive",
    }
    status_rows = []
    for key, label in mapping.items():
        data = chunk_progress.get(key) or {}
        current = float(data.get("current") or 0)
        target = float(data.get("target") or 0)
        percent = 0.0 if target == 0 else round((current / target) * 100, 2)
        status_rows.append({
            "key": key,
            "label": label,
            "current": current,
            "target": target,
            "percent": percent,
            "buffer": float(data.get("buffer") or 0),
            "chunks_completed": int(data.get("chunks_completed") or 0),
        })
    return status_rows


def _ensure_swap_log_table():
    inspector = inspect(db.engine)
    if not inspector.has_table("ix3_swap_log"):
        IX3SwapLog.__table__.create(bind=db.engine, checkfirst=True)


LEVEL_INCREMENTS = [3, 7, 12, 20]  # can extend later
UPGRADE_CATALOG = [
    {
        "slug": "flow_boost_i",
        "title": "Flow Boost I",
        "description": "Amplify tunnel throughput with a calibrated pressure valve.",
        "cost": {"mc": Decimal("25"), "itc": Decimal("0.5")},
        "bonus": "+1.5% resource routing efficiency",
    },
    {
        "slug": "relay_overdrive",
        "title": "Relay Overdrive",
        "description": "Stabilize live-session relays for longer passive payouts.",
        "cost": {"mc": Decimal("60"), "itc": Decimal("1.5"), "fuel": Decimal("5")},
        "bonus": "+3% passive chunk accumulation",
    },
    {
        "slug": "council_key",
        "title": "Council Key",
        "description": "Unlock high-society governance hooks and richer swap spreads.",
        "cost": {"mc": Decimal("120"), "itc": Decimal("3"), "gas": Decimal("8")},
        "bonus": "+5% governance sway & +2% swap rebate",
    },
]


def _safe_decimal(value):
    if value in (None, "", "NaN"):
        return Decimal("0")
    try:
        return Decimal(str(value))
    except (ArithmeticError, ValueError):
        return Decimal("0")


def _sqrt_decimal(value):
    value = _safe_decimal(value)
    if value <= 0:
        return Decimal("0")
    try:
        return value.sqrt()
    except (ArithmeticError, ValueError):
        return Decimal("0")


def _format_decimal(value, places=6):
    val = _safe_decimal(value)
    formatted = f"{val:.{places}f}"
    return formatted.rstrip("0").rstrip(".") or "0"


def _collect_musicchain_trade_data(limit=30):
    trades = (
        TradeHistory.query.order_by(TradeHistory.traded_at.desc()).limit(limit).all()
    )
    trade_rows = []
    for trade in trades:
        user_from = User.query.get(trade.user_from_id) if trade.user_from_id else None
        user_to = User.query.get(trade.user_to_id) if trade.user_to_id else None
        trade_rows.append({
            "id": trade.id,
            "from_user": user_from.username if user_from else f"#{trade.user_from_id}",
            "to_user": user_to.username if user_to else f"#{trade.user_to_id}",
            "resource_from": trade.resource_from.upper(),
            "amount_from": _format_decimal(trade.amount_from, 4),
            "resource_to": trade.resource_to.upper(),
            "amount_to": _format_decimal(trade.amount_to, 4),
            "timestamp": trade.traded_at.isoformat() if trade.traded_at else None,
        })

    summary_rows = []
    summary_query = (
        db.session.query(
            TradeHistory.resource_to.label("resource"),
            func.count(TradeHistory.id).label("count"),
            func.coalesce(func.sum(TradeHistory.amount_to), 0).label("total"),
        )
        .group_by(TradeHistory.resource_to)
        .order_by(func.count(TradeHistory.id).desc())
        .limit(6)
        .all()
    )
    for row in summary_query:
        summary_rows.append({
            "resource": (row.resource or "—").upper(),
            "count": int(row.count or 0),
            "total": _format_decimal(row.total, 4),
        })

    return {
        "musicchain_trades": trade_rows,
        "musicchain_trade_summary": summary_rows,
    }


def _aggregate_token_supply():
    try:
        MusicChainOnchainTreasury.__table__.create(bind=db.engine, checkfirst=True)
    except Exception:
        pass
    mc_supply = _safe_decimal(
        db.session.query(func.coalesce(func.sum(User.mc_balance), 0)).scalar() or 0
    )
    onchain_row = MusicChainOnchainTreasury.query.order_by(MusicChainOnchainTreasury.id.asc()).first()
    if not onchain_row:
        onchain_row = MusicChainOnchainTreasury()
        db.session.add(onchain_row)
        db.session.flush()
    treasury_itc = _safe_decimal(onchain_row.balance_itc or 0)
    return mc_supply, treasury_itc


def _build_upgrade_rows(user_wallet):
    rows = []
    for upgrade in UPGRADE_CATALOG:
        affordable = True
        for token, cost in upgrade["cost"].items():
            if user_wallet.get(token, Decimal("0")) < cost:
                affordable = False
                break
        rows.append(
            {
                "slug": upgrade["slug"],
                "title": upgrade["title"],
                "description": upgrade["description"],
                "bonus": upgrade["bonus"],
                "cost": {token: _format_decimal(amount) for token, amount in upgrade["cost"].items()},
                "affordable": affordable,
            }
        )
    return rows


def _estimate_user_chunk_level(stats):
    total = int(stats.get("total", 0) or 0)
    return max(0, total // 3)


def _compute_voting_power(user, contributions):
    stats = contributions.get(
        user.id,
        {"activist": 0, "artist": 0, "musicchain": 0, "total": 0},
    )
    base_itc = _safe_decimal(getattr(user, "itc_balance", 0))
    level_multiplier = Decimal("1") + Decimal("0.05") * Decimal(_estimate_user_chunk_level(stats))
    itc_component = base_itc * level_multiplier

    engagement_playtime = _sqrt_decimal(getattr(user, "user_total_received_playtime", 0))
    engagement_listens = _sqrt_decimal(getattr(user, "user_total_received_listenings", 0))
    engagement_component = (engagement_playtime + engagement_listens) * Decimal("0.01")

    chunk_component = (
        _safe_decimal(stats.get("activist")) * Decimal("0.03")
        + _safe_decimal(stats.get("artist")) * Decimal("0.04")
        + _safe_decimal(stats.get("musicchain")) * Decimal("0.05")
    )

    total = itc_component + engagement_component + chunk_component
    return total if total > 0 else Decimal("0")


def _build_musicchain_levels(total_passive_chunks):
    """Return structured level data."""
    thresholds = []
    running = 0
    for inc in LEVEL_INCREMENTS:
        running += inc
        thresholds.append(running)
    # ensure at least 3 levels defined
    level_defs = [
        {
            "level": 1,
            "title": "Level 1 • Passive Sparks",
            "description": "MusicChain awakens and can spend treasury on basic governance missions.",
            "unlocks": [
                "Access to MusicChain Council voting",
                "Ability to seed single bridge expansions",
                "Advertiser onboarding missions",
            ],
        },
        {
            "level": 2,
            "title": "Level 2 • Collab Constellations",
            "description": "Opens collaborative drops, multi-node deployments, and curated advertising lanes.",
            "unlocks": [
                "Launch collaborative sample packs",
                "Deploy paired IX3 nodes",
                "Vote on treasury exchange routes",
            ],
        },
        {
            "level": 3,
            "title": "Level 3 • High Society Nexus",
            "description": "Enables trans-bridge tunnels, large treasury spends, and public missions.",
            "unlocks": [
                "Fund cross-chain bridge missions",
                "Activate High Society perks",
                "Community-designed level goals",
            ],
        },
        {
            "level": 4,
            "title": "Level 4 • MusicChainG+",
            "description": "Future tier reserved for user-designed missions and high-value governance plays.",
            "unlocks": [
                "Community-authored level paths",
                "Automated treasury strategies",
                "Partner vault activations",
            ],
        },
    ]
    # pad level_defs to match thresholds
    while len(level_defs) < len(thresholds):
        lvl = len(level_defs) + 1
        level_defs.append(
            {
                "level": lvl,
                "title": f"Level {lvl}",
                "description": "Reserved for future missions.",
                "unlocks": [],
            }
        )

    for idx, lvl in enumerate(level_defs):
        lvl["threshold_total"] = thresholds[idx] if idx < len(thresholds) else thresholds[-1] + 10 * (idx - len(thresholds) + 1)

    current_level = 0
    for lvl in level_defs:
        if total_passive_chunks >= lvl["threshold_total"]:
            current_level = lvl["level"]
        lvl["achieved"] = total_passive_chunks >= lvl["threshold_total"]
        prev_threshold = 0 if lvl["level"] == 1 else level_defs[lvl["level"] - 2]["threshold_total"]
        pct = 0
        if not lvl["achieved"]:
            span = max(lvl["threshold_total"] - prev_threshold, 1)
            pct = max(0, min(100, int(((total_passive_chunks - prev_threshold) / span) * 100)))
        lvl["progress_percent"] = 100 if lvl["achieved"] else pct
        lvl["remaining"] = max(0, lvl["threshold_total"] - total_passive_chunks)
    next_level = next((lvl for lvl in level_defs if not lvl["achieved"]), None)
    return {
        "levels": level_defs,
        "current_level": current_level,
        "next_level": next_level,
        "total_chunks": total_passive_chunks,
    }


def _aggregate_chunk_contributions(records):
    """Aggregate chunk counts per user for activist/artist/musicchain roles."""
    contributions = {}
    for record in records:
        user_id = record.get("user_id")
        if not user_id:
            continue
        role = (record.get("role") or "").lower()
        entry = contributions.setdefault(
            user_id,
            {
                "username": record.get("username"),
                "activist": 0,
                "artist": 0,
                "musicchain": 0,
                "total": 0,
            },
        )
        if role in ("activist", "artist", "musicchain"):
            entry[role] += 1
            entry["total"] += 1
    return contributions


def _classify_contributor(stats):
    a = stats.get("activist", 0)
    c = stats.get("artist", 0)
    m = stats.get("musicchain", 0)
    if a > 0 and c == 0:
        return "Activist"
    if c > 0 and a == 0:
        return "Creator"
    if a > 0 and c > 0:
        return "Contributor"
    if m > 0 and a == 0 and c == 0:
        return "MusicChain Passive"
    return "Explorer"


def _load_onchain_payload():
    from hybrid_bridge import (
        get_chunk_progress_snapshot,
        get_stacking_dashboard,
        MCCC_PER_ITC,
        FUEL_PER_ITC,
        GAS_PER_ITC,
        IX3_ITC_EUR_VALUE,
        serialize_chunk_record,
    )
    
    chunk_progress = get_chunk_progress_snapshot()
    main_block_progress = get_main_block_progress()
    chunk_status = _build_chunk_status(chunk_progress or {})

    raw_chunk_contracts = (
        IX3SmartContract.query
        .filter(IX3SmartContract.contract_type.like("chunk_%"))
        .order_by(IX3SmartContract.created_at.desc())
        .limit(120)
        .all()
    )
    chunk_contracts = []
    for contract in raw_chunk_contracts:
        owner = User.query.get(contract.owner_id) if contract.owner_id else None
        payload = contract.to_dict()
        payload["owner_username"] = owner.username if owner else None
        payload["meta"] = contract.contract_meta or getattr(contract, 'meta', None) or {}
        chunk_contracts.append(payload)

    raw_all_contracts = (
        IX3SmartContract.query
        .order_by(IX3SmartContract.created_at.desc())
        .limit(130)
        .all()
    )
    all_contracts = []
    for contract in raw_all_contracts:
        owner = User.query.get(contract.owner_id) if contract.owner_id else None
        payload = contract.to_dict()
        payload["owner_username"] = owner.username if owner else None
        payload["meta"] = contract.contract_meta or getattr(contract, 'meta', None) or {}
        all_contracts.append(payload)

    related_creator_ids = set()
    if current_user.is_authenticated:
        # 1) Direct follows (profile follow)
        follow_rows = (
            UserFollower.query
            .filter(UserFollower.profile_follower_id == current_user.id)
            .all()
        )
        related_creator_ids.update(
            row.profile_followed_id for row in follow_rows if row.profile_followed_id
        )

        # 2) Creators of tracks the user listened to
        listened_track_ids = (
            db.session.query(UserListening.track_id)
            .filter(UserListening.user_id == current_user.id)
            .distinct()
            .limit(2000)
            .all()
        )
        listened_track_ids = [row[0] for row in listened_track_ids if row and row[0]]
        if listened_track_ids:
            creator_rows = (
                db.session.query(Track.user_id)
                .filter(Track.id.in_(listened_track_ids))
                .distinct()
                .all()
            )
            related_creator_ids.update(row[0] for row in creator_rows if row and row[0])

        # 3) Track owners the user interacted with
        interacted_owner_ids = (
            db.session.query(TInteraction.track_owner_id)
            .filter(TInteraction.user_id == current_user.id)
            .distinct()
            .limit(2000)
            .all()
        )
        related_creator_ids.update(row[0] for row in interacted_owner_ids if row and row[0])

        # Never include yourself as an "artist passive" target.
        related_creator_ids.discard(current_user.id)

    chunk_query = IX3ChunkRecord.query

    # Scope non-admin users to relevant chunk records only.
    # Admins get the global ledger view.
    if current_user.is_authenticated and not getattr(current_user, "is_admin", False):
        chunk_query = chunk_query.filter(
            db.or_(
                # Always show MusicChain passive (global)
                IX3ChunkRecord.role == "musicchain",
                # Activist = current user only
                db.and_(IX3ChunkRecord.role == "activist", IX3ChunkRecord.user_id == current_user.id),
                # Artist passive = only creators relevant to current user
                db.and_(IX3ChunkRecord.role == "artist", IX3ChunkRecord.user_id.in_(related_creator_ids or {0})),
            )
        )

    raw_records = (
        chunk_query
        .order_by(IX3ChunkRecord.created_at.desc())
        .limit(310)
        .all()
    )
    chunk_records = []
    for record in raw_records:
        user = User.query.get(record.user_id) if record.user_id else None
        payload = serialize_chunk_record(record)
        payload["username"] = user.username if user else None
        chunk_records.append(payload)

    swap_logs = []
    try:
        _ensure_swap_log_table()
        raw_swap_logs = (
            IX3SwapLog.query
            .order_by(IX3SwapLog.created_at.desc())
            .limit(80)
            .all()
        )
        for swap in raw_swap_logs:
            user = User.query.get(swap.user_id) if swap.user_id else None
            swap_logs.append({
                "id": swap.id,
                "user": user.username if user else swap.user_id,
                "from": swap.from_symbol,
                "to": swap.to_symbol,
                "amount_in": str(swap.amount_in),
                "amount_out": str(swap.amount_out),
                "pool_itc": str(swap.pool_itc_reserve),
                "pool_mc": str(swap.pool_mc_reserve),
                "created_at": swap.created_at.isoformat() if swap.created_at else None,
            })
    except Exception:
        swap_logs = []

    if chunk_records:
        max_worth = max((entry.get("worth_value") or 0) for entry in chunk_records)
        max_worth = max_worth if max_worth > 0 else 1
        for idx, entry in enumerate(chunk_records, start=1):
            entry["worth_percent"] = round((entry.get("worth_value") or 0) / max_worth * 100, 2)
            entry["sequence"] = idx

    chunk_contributions = _aggregate_chunk_contributions(chunk_records)
    stacking_dashboard = get_stacking_dashboard(current_user.id if current_user.is_authenticated else None)
    mc_supply_total, treasury_itc_total = _aggregate_token_supply()
    musicchain_row = MusicChain.query.order_by(MusicChain.id.asc()).first()
    musicchain_user = User.query.filter_by(username="MusicChain").first()
    protocol_reserve_itc = max(
        _safe_decimal(getattr(musicchain_row, "musicchain_balance_itc", 0) if musicchain_row else 0),
        _safe_decimal(getattr(musicchain_user, "itc_balance", 0) if musicchain_user else 0),
    )
    offchain_balances = {
        "mccc": _format_decimal(getattr(musicchain_row, "musicchain_balance_mccc", 0) if musicchain_row else 0),
        "fuel": _format_decimal(getattr(musicchain_row, "musicchain_balance_fuel", 0) if musicchain_row else 0),
        "gas": _format_decimal(getattr(musicchain_row, "musicchain_balance_gas", 0) if musicchain_row else 0),
        "itc": _format_decimal(getattr(musicchain_row, "musicchain_balance_itc", 0) if musicchain_row else 0),
    }
    onchain_row = MusicChainOnchainTreasury.query.order_by(MusicChainOnchainTreasury.id.asc()).first()
    onchain_balances = {
        "mccc": _format_decimal(getattr(onchain_row, "balance_mccc", 0) if onchain_row else 0),
        "fuel": _format_decimal(getattr(onchain_row, "balance_fuel", 0) if onchain_row else 0),
        "gas": _format_decimal(getattr(onchain_row, "balance_gas", 0) if onchain_row else 0),
        "itc": _format_decimal(getattr(onchain_row, "balance_itc", 0) if onchain_row else 0),
        "updated_at": onchain_row.updated_at.isoformat() if onchain_row and onchain_row.updated_at else None,
    }
    user_wallet = {
        "mc": _safe_decimal(getattr(current_user, "mc_balance", 0)) if current_user.is_authenticated else Decimal("0"),
        "itc": _safe_decimal(getattr(current_user, "itc_balance", 0)) if current_user.is_authenticated else Decimal("0"),
        "fuel": _safe_decimal(getattr(current_user, "fuel_balance", 0)) if current_user.is_authenticated else Decimal("0"),
        "gas": _safe_decimal(getattr(current_user, "gas_balance", 0)) if current_user.is_authenticated else Decimal("0"),
    }
    upgrade_rows = _build_upgrade_rows(user_wallet)
    upgrade_wallet_display = {token: _format_decimal(amount) for token, amount in user_wallet.items()}
    upgrade_wallet_deficits = {
        token: _format_decimal(amount)
        for token, amount in user_wallet.items()
        if amount < 0
    }

    macro_thermo = None
    try:
        from musicchain.core.macro_thermo import (
            enrich_stack_tiers_with_macro_thermo,
            enrich_upgrade_rows_with_macro_thermo,
            evaluate_user_macro_thermo,
        )

        macro_thermo = evaluate_user_macro_thermo(
            current_user.id if current_user.is_authenticated else None,
            session=db.session,
        )
        upgrade_rows = enrich_upgrade_rows_with_macro_thermo(upgrade_rows, macro_thermo)
        if isinstance(stacking_dashboard, dict) and stacking_dashboard.get("tiers"):
            stacking_dashboard["tiers"] = enrich_stack_tiers_with_macro_thermo(
                stacking_dashboard["tiers"],
                macro_thermo,
            )
    except Exception as macro_exc:
        logging.getLogger(__name__).debug("Macro-Thermo upgrade enrichment skipped: %s", macro_exc)

    raw_exchanges = (
        IX3TunnelExchange.query
        .order_by(IX3TunnelExchange.created_at.desc())
        .limit(130)
        .all()
    )
    tunnel_exchanges = []
    for exchange in raw_exchanges:
        user = User.query.get(exchange.user_id) if exchange.user_id else None
        payload = exchange.to_dict()
        payload["username"] = user.username if user else None
        tunnel_exchanges.append(payload)

    active_blocks = [
        dict(block.to_dict(), username=User.query.get(block.user_id).username if block.user_id else None)
        for block in UserActiveChainBlock.query.order_by(UserActiveChainBlock.created_at.desc()).limit(30).all()
    ]
    passive_blocks = [
        dict(block.to_dict(), username=User.query.get(block.user_id).username if block.user_id else None)
        for block in UserPassiveChainBlock.query.order_by(UserPassiveChainBlock.created_at.desc()).limit(30).all()
    ]
    global_blocks = [
        dict(block.to_dict(), username=User.query.get(block.user_id).username if block.user_id else None)
        for block in MusicChainGlobalBlock.query.order_by(MusicChainGlobalBlock.created_at.desc()).limit(40).all()
    ]

    latest_blocks = []
    for block in global_blocks[:15]:
        latest_blocks.append({
            "title": f"Main Block #{block.get('block_index')}",
            "timestamp": block.get("created_at"),
            "hash": block.get("block_hash"),
            "role_source": block.get("role_source"),
            "totals": {
                "mccc": block.get("totals_mccc"),
                "fuel": block.get("totals_fuel"),
                "gas": block.get("totals_gas"),
            },
        })

    pool_snapshot = {
        "mccc": f"{i3_resource_pool.get('McCC', 0)}",
        "fuel": f"{i3_resource_pool.get('FUEL', 0)}",
        "gas": f"{i3_resource_pool.get('GAS', 0)}",
        "itc": f"{i3_resource_pool.get('ITC', 0)}",
    }
    valuations = {
        "mccc_per_itc": str(MCCC_PER_ITC),
        "fuel_per_itc": str(FUEL_PER_ITC),
        "gas_per_itc": str(GAS_PER_ITC),
    }

    try:
        IX3ChunkAuditLog.__table__.create(bind=db.engine, checkfirst=True)
    except Exception:
        pass

    trade_context = _collect_musicchain_trade_data(limit=12)

    return {
        "chain_status": "Active",
        "latest_blocks": latest_blocks,
        "chunk_progress": chunk_progress,
        "chunk_status": chunk_status,
        "chunk_contracts": chunk_contracts,
        "all_contracts": all_contracts,
        "chunk_records": chunk_records,
        "chunk_contributions": chunk_contributions,
        "tunnel_exchanges": tunnel_exchanges,
        "main_block_progress": main_block_progress,
        "active_blocks": active_blocks,
        "passive_blocks": passive_blocks,
        "global_blocks": global_blocks,
        "pool_snapshot": pool_snapshot,
        "valuations": valuations,
        "swap_logs": swap_logs,
        "stacking_dashboard": stacking_dashboard,
        "token_supply": {
            "mc_supply": _format_decimal(mc_supply_total),
            "treasury_itc": _format_decimal(treasury_itc_total),
            "protocol_reserve_itc": _format_decimal(protocol_reserve_itc),
            "offchain_itc": offchain_balances["itc"],
            "onchain_balances": onchain_balances,
            "offchain_balances": offchain_balances,
        },
        "upgrade_catalog": upgrade_rows,
        "upgrade_wallet": upgrade_wallet_display,
        "upgrade_wallet_deficits": upgrade_wallet_deficits,
        "macro_thermo": macro_thermo,
        "chunk_audit_pending": (
            db.session.query(func.count(BlockModel.id))
            .outerjoin(IX3ChunkAuditLog, IX3ChunkAuditLog.block_id == BlockModel.id)
            .filter(IX3ChunkAuditLog.block_id.is_(None))
            .scalar()
            or 0
        ),
        **trade_context,
    }


@on_chain_bp.route('')
@on_chain_bp.route('/')
@login_required
def on_chain():
    """
    Blocks dashboard
    """
    context = _load_onchain_payload()
    return render_template("onchain_blocks.html", **context)


@on_chain_bp.route('/chunks')
@login_required
def on_chain_chunks():
    """
    Recent chunk ledger view
    """
    context = _load_onchain_payload()
    return render_template("onchain_chunks.html", **context)


@on_chain_bp.route('/contracts')
@login_required
def on_chain_contracts():
    """
    Contract activity view
    """
    context = _load_onchain_payload()
    return render_template("onchain_contracts.html", **context)


@on_chain_bp.route('/exchanges')
@login_required
def on_chain_exchanges():
    """
    Tunnel / exchange ledger
    """
    context = _load_onchain_payload()
    return render_template("onchain_exchanges.html", **context)


@on_chain_bp.route('/exchanges/musicchain')
@on_chain_bp.route('/musicchain-trades')
@login_required
def on_chain_musicchain_trades():
    """
    Detailed MusicChain trade ledger for tunnel settlements
    """
    trade_context = _collect_musicchain_trade_data(limit=80)
    musicchain_row = MusicChain.query.order_by(MusicChain.id.asc()).first()
    return render_template(
        "onchain_musicchain_trades.html",
        musicchain=musicchain_row,
        trades=trade_context["musicchain_trades"],
        trade_summary=trade_context["musicchain_trade_summary"],
    )


@on_chain_bp.route('/itc-impact')
@login_required
def on_chain_itc_impact():
    """
    ITC impact + explanation view
    """
    context = _load_onchain_payload()
    return render_template("onchain_itc_impact.html", **context)


@on_chain_bp.route('/upgrades')
@login_required
def on_chain_upgrades():
    """
    Upgrade playground for swap boosts and stacking perks.
    """
    context = _load_onchain_payload()
    return render_template("onchain_upgrades.html", **context)


@on_chain_bp.route('/api/thermo-simulator')
@login_required
def on_chain_thermo_simulator():
    """Interactive JSON simulator for Micro Temporal ThermoBoost & Macro-Thermo Upgrades."""
    from musicchain.core.macro_thermo import simulate_macro_thermo
    from musicchain.core.temporal_thermo import simulate_temporal_thermo

    days = request.args.get("days", default=1132, type=int)
    consistency = request.args.get("consistency", default=100.0, type=float)
    daily_pct = request.args.get("daily_thermo", default=100.0, type=float)
    gen_pct = request.args.get("gen_thermo", default=100.0, type=float)
    mode = request.args.get("mode", default="linear", type=str)

    return jsonify({
        "ok": True,
        "temporal_thermo": simulate_temporal_thermo(daily_pct, gen_pct, mode="linear"),
        "macro_thermo": simulate_macro_thermo(days, consistency, mode=mode),
    })


def _enforce_governance_guardian(user_id: int):
    """Fail-closed I3 Guardian sanction check for governance voting and idea submission."""
    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    return enforce_guardian_or_fail_closed(db.session, user_id=int(user_id), scope="governance")


def _build_guardian_connection_status(viewer_id: Optional[int]) -> Dict[str, Any]:
    """Summarize the connected local I3 Guardian + Council Idea Integrity + Cloud protocol state."""
    from musicchain.security.guardian_cloud_bridge import get_guardian_cloud_status
    from musicchain.security.guardian_idea_integrity import (
        GUARDIAN_IDEA_ENGINE_VERSION,
        CouncilIdeaMetadata,
    )
    from musicchain.security.i3_guardian import (
        GuardianAuditLog,
        GuardianSanction,
        enforce_guardian_or_fail_closed,
    )

    viewer_standing = {"allowed": True, "reason": "unauthenticated", "sanction_id": None}
    if viewer_id:
        dec = enforce_guardian_or_fail_closed(db.session, user_id=int(viewer_id), scope="governance")
        viewer_standing = {
            "allowed": bool(dec.allowed),
            "reason": dec.reason or "clear",
            "sanction_id": dec.sanction_id,
            "severity": dec.severity,
        }

    active_gov_sanctions = 0
    governance_audits = 0
    flagged_ideas = 0
    try:
        active_gov_sanctions = (
            db.session.query(GuardianSanction)
            .filter(GuardianSanction.scope == "governance", GuardianSanction.status == "active")
            .count()
        )
    except Exception:
        active_gov_sanctions = 0
    try:
        governance_audits = (
            db.session.query(GuardianAuditLog)
            .filter(GuardianAuditLog.action.like("council.%"))
            .count()
        )
    except Exception:
        governance_audits = 0
    try:
        flagged_ideas = (
            db.session.query(CouncilIdeaMetadata)
            .filter(CouncilIdeaMetadata.primary_classification == "ABUSIVE_OR_INJECTION")
            .count()
        )
    except Exception:
        flagged_ideas = 0

    audit_timeline = []
    try:
        from musicchain.security.guardian_idea_integrity import GuardianDecisionAudit

        recent_audits = (
            db.session.query(GuardianDecisionAudit)
            .order_by(GuardianDecisionAudit.created_at.desc())
            .limit(10)
            .all()
        )
        for row in recent_audits:
            d = row.to_dict()
            prev_st = d.get("previous_state") or {}
            new_st = d.get("new_state") or {}
            audit_timeline.append(
                {
                    "id": d.get("id"),
                    "idea_id": d.get("target_id") or d.get("idea_id"),
                    "decision_type": d.get("action") or d.get("decision_type") or "guardian_review",
                    "previous_status": (
                        prev_st.get("workflow_status")
                        if isinstance(prev_st, dict) and prev_st.get("workflow_status")
                        else (d.get("previous_status") or "Submitted")
                    ),
                    "new_status": (
                        new_st.get("workflow_status")
                        if isinstance(new_st, dict) and new_st.get("workflow_status")
                        else (d.get("new_status") or "Evaluated")
                    ),
                    "reason": d.get("reason") or "Automated Guardian Idea Integrity check",
                    "created_at": d.get("created_at") or "",
                }
            )
    except Exception:
        audit_timeline = []

    cloud_status = get_guardian_cloud_status()
    return {
        "connected": True,
        "local_enforcement_scope": "governance",
        "viewer_governance_standing": viewer_standing,
        "idea_integrity_engine": GUARDIAN_IDEA_ENGINE_VERSION,
        "active_governance_sanctions": int(active_gov_sanctions),
        "council_guardian_audit_count": int(governance_audits),
        "security_flagged_ideas": int(flagged_ideas),
        "cloud_guardian": cloud_status,
        "release_gates": {
            "execution_hold": "ROA-39 / CLI-V3-STOP Active (Read-Only Monitoring)",
            "treasury_release_state": "Safeguard Locked • Quorum Approval Required",
            "guardian_gate_state": "Fail-Closed Governance Scope Active",
            "cloud_bridge_state": "Zero-PII Read-Only Telemetry • No Auto-Enforcement",
        },
        "audit_timeline": audit_timeline,
    }


def _build_council_v02_bundle(context, viewer_user):
    """Assemble Council V0.2 progression, Penta Nexus 5x5, ObjectXMotor Thermo, and Guardian Idea Integrity."""
    from musicchain.core.council_progression import (
        compute_community_maturity,
        compute_council_governance_level,
        compute_nexus_progression,
        evaluate_council_thermodynamic_indicators,
    )
    from musicchain.core.object_x_motor import (
        aggregate_musicchain_thermo,
        ensure_objectxmotor_tables,
        evaluate_track_thermo,
        evaluate_user_thermo,
    )
    from musicchain.core.penta_nexus import PentaNexusEngine
    from musicchain.security.guardian_idea_integrity import (
        GuardianDecisionAudit,
        count_mission_qualified_ideas,
        query_visible_council_ideas,
    )

    ensure_objectxmotor_tables(db.session)
    chunk_progress = context.get("chunk_progress") or {}
    passive_data = chunk_progress.get("musicchain") or {}
    total_passive_chunks = int(passive_data.get("chunks_completed") or 0)
    main_block_progress = context.get("main_block_progress") or {}

    viewer_id = getattr(viewer_user, "id", None) if getattr(viewer_user, "is_authenticated", False) else None
    is_admin = bool(getattr(viewer_user, "is_admin", False)) if viewer_id else False

    visible_ideas = query_visible_council_ideas(
        db.session,
        viewer_user_id=viewer_id,
        viewer_is_admin=is_admin,
        limit=50,
    )
    qualified_ideas_count = count_mission_qualified_ideas(db.session)

    nexus_prog = compute_nexus_progression(
        total_passive_chunks,
        itc_queue_available=int(main_block_progress.get("available") or 0),
        itc_queue_required=int(main_block_progress.get("required") or 13),
        community_ideas_count=qualified_ideas_count,
        community_ideas_target=5,
    )
    maturity = compute_community_maturity(db.session)
    penta = PentaNexusEngine().evaluate_all(db.session, persist=False)
    field_evals = penta.get("field_thermo_evaluations") or []

    gov_idea_eval = next(
        (ev for ev in field_evals if ev.object_key == "field:governance.ideas"),
        None,
    )
    council_gov = compute_council_governance_level(
        db.session,
        nexus_progression=nexus_prog,
        community_maturity=maturity,
        governance_thermal_level=gov_idea_eval.thermal_level if gov_idea_eval else 0,
    )
    council_thermo_indicators = evaluate_council_thermodynamic_indicators(field_evals)

    user_evals = []
    if viewer_id:
        u_cur = float(getattr(viewer_user, "user_total_given_playtime", 0) or 0) / 60.0 + float(
            getattr(viewer_user, "total_sent_interactions", 0) or 0
        )
        u_creator = float(getattr(viewer_user, "total_uploads", 0) or 0) * 5.0
        user_evals.append(
            evaluate_user_thermo(
                int(viewer_id),
                current_window_activity=u_cur,
                previous_window_activity=u_cur * 0.9,
                creator_activity_component=u_creator,
            )
        )

    track_evals = []
    try:
        from datetime import date as _date, timedelta as _td
        active_tracks = (
            Track.query.filter(Track.is_deleted.is_not(True))
            .order_by(Track.id.desc())
            .limit(20)
            .all()
        )
        if active_tracks:
            today_d = datetime.utcnow().date()
            t_ids = [int(t.id) for t in active_tracks if t.id is not None]
            listens_by_track = {tid: [] for tid in t_ids}
            feedback_by_track = {tid: [] for tid in t_ids}
            cutoff_dt = datetime.utcnow() - _td(days=21)
            for b_tid, b_ts, b_uid in (
                db.session.query(BlockModel.track_id, BlockModel.timestamp, BlockModel.user_id)
                .filter(
                    BlockModel.track_id.in_(t_ids),
                    BlockModel.block_type == "listenings",
                    BlockModel.is_mined.is_(True),
                    BlockModel.committed_playtime >= 31,
                    BlockModel.timestamp >= cutoff_dt,
                )
                .all()
            ):
                if b_tid in listens_by_track and b_ts and b_uid:
                    listens_by_track[int(b_tid)].append((b_ts.date(), int(b_uid)))
            for f_tid, f_ts, f_uid in (
                db.session.query(TInteraction.track_id, TInteraction.timestamp, TInteraction.user_id)
                .filter(
                    TInteraction.track_id.in_(t_ids),
                    TInteraction.timestamp >= cutoff_dt,
                )
                .all()
            ):
                if f_tid in feedback_by_track and f_ts and f_uid:
                    feedback_by_track[int(f_tid)].append((f_ts.date(), int(f_uid)))
            for tr in active_tracks:
                tid = int(tr.id)
                up_d = tr.uploaded_at.date() if getattr(tr, "uploaded_at", None) else (today_d - _td(days=14))
                track_evals.append(
                    evaluate_track_thermo(
                        tid,
                        uploaded_at=up_d,
                        today=today_d,
                        listening_events=listens_by_track.get(tid, []),
                        feedback_events=feedback_by_track.get(tid, []),
                    )
                )
    except Exception:
        track_evals = []

    global_thermo = aggregate_musicchain_thermo(
        track_evaluations=track_evals,
        user_evaluations=user_evals,
        field_evaluations=field_evals,
    )

    guardian_audits = []
    if is_admin:
        try:
            guardian_audits = [
                a.to_dict()
                for a in db.session.query(GuardianDecisionAudit)
                .order_by(GuardianDecisionAudit.created_at.desc())
                .limit(20)
                .all()
            ]
        except Exception:
            guardian_audits = []

    return {
        "nexus_progression": nexus_prog,
        "community_maturity": maturity,
        "council_governance": council_gov,
        "penta_nexus": {k: v for k, v in penta.items() if k != "field_thermo_evaluations"},
        "thermo_overview": {
            "global_musicchain_thermo": global_thermo,
            "council_indicators": council_thermo_indicators,
        },
        "visible_ideas": visible_ideas,
        "qualified_ideas_count": qualified_ideas_count,
        "guardian_audits": guardian_audits,
        "guardian_connection": _build_guardian_connection_status(viewer_id),
    }


@on_chain_bp.route('/governance', methods=["GET", "POST"])
@login_required
def on_chain_governance():
    """
    Governance terminal: chain levels, Community Maturity, Council Levels,
    Penta Nexus 5x5, I3 ObjectXMotor Thermodynamics, and Guardian Idea Integrity.
    """
    from musicchain.security.guardian_idea_integrity import (
        GuardianIdeaIntegrityEngine,
        approve_idea_revision,
        correct_idea_classification,
        submit_idea_appeal,
    )

    context = _load_onchain_payload()
    chunk_contributions = context.get("chunk_contributions") or {}
    chunk_progress = context.get("chunk_progress") or {}
    passive_data = chunk_progress.get("musicchain") or {}
    total_passive_chunks = int(passive_data.get("chunks_completed") or 0)
    level_context = _build_musicchain_levels(total_passive_chunks)
    musicchain_row = MusicChain.query.order_by(MusicChain.id.asc()).first()
    treasury = {
        "mccc": _safe_decimal(getattr(musicchain_row, "musicchain_balance_mccc", 0)) if musicchain_row else Decimal("0"),
        "fuel": _safe_decimal(getattr(musicchain_row, "musicchain_balance_fuel", 0)) if musicchain_row else Decimal("0"),
        "gas": _safe_decimal(getattr(musicchain_row, "musicchain_balance_gas", 0)) if musicchain_row else Decimal("0"),
        "itc": _safe_decimal(getattr(musicchain_row, "musicchain_balance_itc", 0)) if musicchain_row else Decimal("0"),
    }

    if request.method == "POST":
        form_type = request.form.get("form_type") or ("vote" if request.form.get("proposal_id") else "idea")
        if form_type == "vote":
            g_decision = _enforce_governance_guardian(current_user.id)
            if not g_decision.allowed:
                flash(g_decision.reason or "Action blocked by I3 Guardian.", "warning")
                return redirect(url_for("on_chain_bp.on_chain_governance"))
            try:
                proposal_id = int(request.form.get("proposal_id") or 0)
            except (TypeError, ValueError):
                proposal_id = 0
            choice = (request.form.get("choice") or "").lower()
            if proposal_id <= 0 or choice not in {"for", "against", "abstain"}:
                flash("Invalid vote submission.", "warning")
                return redirect(url_for("on_chain_bp.on_chain_governance"))

            proposal = GovernanceProposal.query.get(proposal_id)
            if not proposal:
                flash("Proposal not found.", "warning")
                return redirect(url_for("on_chain_bp.on_chain_governance"))

            now = datetime.utcnow()
            if proposal.status != "active":
                flash("Voting is closed for this proposal.", "info")
                return redirect(url_for("on_chain_bp.on_chain_governance"))
            if proposal.voting_starts_at and now < proposal.voting_starts_at:
                flash("Voting has not opened yet.", "info")
                return redirect(url_for("on_chain_bp.on_chain_governance"))
            if proposal.voting_ends_at and now > proposal.voting_ends_at:
                flash("Voting window ended.", "info")
                return redirect(url_for("on_chain_bp.on_chain_governance"))

            weight = _compute_voting_power(current_user, chunk_contributions)
            if weight <= 0:
                flash("Earn some ITC or chunk progress to gain voting power.", "warning")
                return redirect(url_for("on_chain_bp.on_chain_governance"))

            vote = GovernanceVote.query.filter_by(
                proposal_id=proposal_id,
                user_id=current_user.id,
            ).first()
            if vote:
                vote.choice = choice
                vote.weight = weight
                vote.created_at = datetime.utcnow()
            else:
                vote = GovernanceVote(
                    proposal_id=proposal_id,
                    user_id=current_user.id,
                    choice=choice,
                    weight=weight,
                )
                db.session.add(vote)

            tallies = (
                db.session.query(
                    func.coalesce(func.sum(case((GovernanceVote.choice == "for", GovernanceVote.weight), else_=0)), 0),
                    func.coalesce(func.sum(case((GovernanceVote.choice == "against", GovernanceVote.weight), else_=0)), 0),
                    func.coalesce(func.sum(case((GovernanceVote.choice == "abstain", GovernanceVote.weight), else_=0)), 0),
                )
                .filter(GovernanceVote.proposal_id == proposal_id)
                .one()
            )
            proposal.for_votes = tallies[0]
            proposal.against_votes = tallies[1]
            proposal.abstain_votes = tallies[2]

            db.session.commit()
            flash("Your vote has been recorded.", "success")
            return redirect(url_for("on_chain_bp.on_chain_governance"))
        elif form_type == "appeal_idea":
            idea_id = int(request.form.get("idea_id") or 0)
            appeal_reason = (request.form.get("appeal_reason") or "").strip()
            ok, res = submit_idea_appeal(
                db.session,
                idea_id=idea_id,
                user_id=current_user.id,
                appeal_reason=appeal_reason,
            )
            if ok:
                db.session.commit()
                flash("Your idea review appeal has been submitted to I3 Guardian moderators.", "info")
            else:
                flash(res.get("error", "Could not submit appeal."), "warning")
            return redirect(url_for("on_chain_bp.on_chain_governance"))
        elif form_type == "moderate_idea" and getattr(current_user, "is_admin", False):
            idea_id = int(request.form.get("idea_id") or 0)
            new_wf = (request.form.get("workflow_status") or "").strip()
            new_pub = (request.form.get("publication_status") or "").strip()
            new_cls = (request.form.get("primary_classification") or "").strip()
            reason = (request.form.get("reason") or "").strip()
            ok, res = correct_idea_classification(
                db.session,
                idea_id=idea_id,
                moderator_id=current_user.id,
                new_workflow_status=new_wf,
                new_publication_status=new_pub,
                new_primary_classification=new_cls,
                reason=reason,
            )
            if ok:
                db.session.commit()
                flash(f"Idea #{idea_id} classification updated ({new_wf} / {new_pub}).", "success")
            else:
                flash(res.get("error", "Failed to update classification."), "warning")
            return redirect(url_for("on_chain_bp.on_chain_governance"))
        else:
            g_decision = _enforce_governance_guardian(current_user.id)
            if not g_decision.allowed:
                flash(g_decision.reason or "Action blocked by I3 Guardian.", "warning")
                return redirect(url_for("on_chain_bp.on_chain_governance"))
            idea_text = (request.form.get("idea_text") or "").strip()
            penta_dim = (request.form.get("penta_dimension") or "").strip() or None
            penta_fld = (request.form.get("penta_field") or "").strip() or None
            try:
                idea_level = int(request.form.get("idea_level") or (level_context["current_level"] + 1))
            except (TypeError, ValueError):
                idea_level = level_context["current_level"] + 1

            if not idea_text:
                flash("Share an idea before submitting.", "warning")
            else:
                engine = GuardianIdeaIntegrityEngine()
                sub_res = engine.submit_and_analyze_idea(
                    db.session,
                    user_id=current_user.id,
                    idea_text=idea_text,
                    level_target=max(1, idea_level),
                    penta_dimension=penta_dim,
                    penta_field=penta_fld,
                )
                db.session.commit()
                if sub_res.primary_classification == "DUPLICATE_OF":
                    flash(
                        f"Your submission was preserved (#{sub_res.idea_id}), but I3 Guardian detected semantic overlap with an existing idea ({sub_res.explanation}). You can request a review from your submissions panel.",
                        "info",
                    )
                elif sub_res.primary_classification in ("CONFLICTS_WITH", "ABUSIVE_OR_INJECTION"):
                    flash(
                        f"Your submission was preserved (#{sub_res.idea_id}) and routed to Council review: {sub_res.explanation}",
                        "warning",
                    )
                elif sub_res.primary_classification in ("REFINES", "EXTENDS"):
                    flash(
                        f"Thanks! I3 Guardian classified your idea as {sub_res.primary_classification} and created a versioned revision proposal.",
                        "success",
                    )
                else:
                    flash("Thanks! Your mission idea has been verified by I3 Guardian and recorded.", "success")
                return redirect(url_for("on_chain_bp.on_chain_governance"))

    council_bundle = _build_council_v02_bundle(context, current_user)
    public_ideas = council_bundle["visible_ideas"]["public_ideas"]
    missions = council_bundle["nexus_progression"]["missions"]

    proposals = (
        GovernanceProposal.query
        .order_by(GovernanceProposal.status.desc(), GovernanceProposal.created_at.desc())
        .limit(130)
        .all()
    )
    proposal_ids = [p.id for p in proposals]
    proposal_vote_totals = {}
    user_vote_choices = {}
    if proposal_ids:
        vote_totals = (
            db.session.query(
                GovernanceVote.proposal_id,
                func.coalesce(func.sum(case((GovernanceVote.choice == "for", GovernanceVote.weight), else_=0)), 0).label("for_votes"),
                func.coalesce(func.sum(case((GovernanceVote.choice == "against", GovernanceVote.weight), else_=0)), 0).label("against_votes"),
                func.coalesce(func.sum(case((GovernanceVote.choice == "abstain", GovernanceVote.weight), else_=0)), 0).label("abstain_votes"),
            )
            .filter(GovernanceVote.proposal_id.in_(proposal_ids))
            .group_by(GovernanceVote.proposal_id)
            .all()
        )
        for row in vote_totals:
            proposal_vote_totals[row.proposal_id] = {
                "for": row.for_votes,
                "against": row.against_votes,
                "abstain": row.abstain_votes,
            }

        user_votes = (
            GovernanceVote.query
            .filter(
                GovernanceVote.user_id == current_user.id,
                GovernanceVote.proposal_id.in_(proposal_ids),
            )
            .all()
        )
        for vote in user_votes:
            user_vote_choices[vote.proposal_id] = vote.choice

    user_voting_power = _compute_voting_power(current_user, chunk_contributions)
    governance_stats = {
        "active": sum(1 for p in proposals if p.status == "active"),
        "total": len(proposals),
        "ideas": len(public_ideas),
        "votes_cast": db.session.query(func.count(GovernanceVote.id)).scalar() or 0,
    }

    context.update(
        {
            "level_context": level_context,
            "level_ideas": public_ideas,
            "author_hidden_ideas": council_bundle["visible_ideas"]["author_hidden_ideas"],
            "moderator_review_queue": council_bundle["visible_ideas"]["moderator_review_queue"],
            "guardian_audits": council_bundle["guardian_audits"],
            "guardian_connection": council_bundle["guardian_connection"],
            "nexus_progression": council_bundle["nexus_progression"],
            "community_maturity": council_bundle["community_maturity"],
            "council_governance": council_bundle["council_governance"],
            "penta_nexus": council_bundle["penta_nexus"],
            "thermo_overview": council_bundle["thermo_overview"],
            "missions": missions,
            "treasury": treasury,
            "governance_proposals": proposals,
            "proposal_vote_totals": proposal_vote_totals,
            "user_vote_choices": user_vote_choices,
            "user_voting_power": user_voting_power,
            "governance_stats": governance_stats,
        }
    )
    return render_template("onchain_governance.html", **context)


@on_chain_bp.route('/nodes')
@login_required
def on_chain_nodes():
    """
    NodeX view – show IX3 consensus nodes and owner chunk roles.
    """
    context = _load_onchain_payload()
    contributions = context.get("chunk_contributions") or {}
    nodes = (
        IX3ConsensusNode.query
        .order_by(IX3ConsensusNode.last_heartbeat.desc())
        .limit(150)
        .all()
    )
    node_rows = []
    for node in nodes:
        owner = User.query.get(node.user_id) if node.user_id else None
        contract = IX3SmartContract.query.get(node.contract_id) if node.contract_id else None
        stats = contributions.get(node.user_id, {"activist": 0, "artist": 0, "musicchain": 0, "total": 0})
        classification = _classify_contributor(stats)
        node_rows.append({
            "id": node.id,
            "mode": node.mode,
            "work_submitted": int(node.work_submitted or 0),
            "stake_amount": node.stake_amount or 0,
            "last_heartbeat": node.last_heartbeat,
            "reward_share": node.reward_share or 0,
            "owner_username": owner.username if owner else "—",
            "owner_id": node.user_id,
            "contract_type": contract.contract_type if contract else "—",
            "contract_id": node.contract_id,
            "classification": classification,
            "chunk_stats": stats,
        })

    pow_nodes = [n for n in node_rows if n["mode"] == "pow"]
    pos_nodes = [n for n in node_rows if n["mode"] == "pos"]
    unique_owners = len({n["owner_id"] for n in node_rows if n["owner_id"]})

    classification_counts = {}
    for node in node_rows:
        label = node["classification"]
        classification_counts[label] = classification_counts.get(label, 0) + 1

    context.update(
        {
            "nodes": node_rows,
            "pow_nodes": len(pow_nodes),
            "pos_nodes": len(pos_nodes),
            "unique_node_owners": unique_owners,
            "classification_counts": classification_counts,
        }
    )
    return render_template("onchain_nodes.html", **context)


@on_chain_bp.route('/toggle')
@login_required
def toggle_onchain():
    """
    Toggles the user's On-Chain mode session flag.
    """
    session['onchain_mode'] = not session.get('onchain_mode', False)
    return redirect(url_for('on_chain_bp.on_chain'))


def _json_safe(value):
    """Recursively coerce on-chain payload values for JSON responses."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _governance_api_payload(context):
    chunk_contributions = context.get("chunk_contributions") or {}
    chunk_progress = context.get("chunk_progress") or {}
    passive_data = chunk_progress.get("musicchain") or {}
    total_passive_chunks = int(passive_data.get("chunks_completed") or 0)
    level_context = _build_musicchain_levels(total_passive_chunks)

    musicchain_row = MusicChain.query.order_by(MusicChain.id.asc()).first()
    treasury = {
        "mccc": _format_decimal(_safe_decimal(getattr(musicchain_row, "musicchain_balance_mccc", 0)) if musicchain_row else Decimal("0")),
        "fuel": _format_decimal(_safe_decimal(getattr(musicchain_row, "musicchain_balance_fuel", 0)) if musicchain_row else Decimal("0")),
        "gas": _format_decimal(_safe_decimal(getattr(musicchain_row, "musicchain_balance_gas", 0)) if musicchain_row else Decimal("0")),
        "itc": _format_decimal(_safe_decimal(getattr(musicchain_row, "musicchain_balance_itc", 0)) if musicchain_row else Decimal("0")),
    }

    council_bundle = _build_council_v02_bundle(context, current_user)
    public_ideas = council_bundle["visible_ideas"]["public_ideas"]
    user_map = {}
    idea_user_ids = list({idea["user_id"] for idea in public_ideas if idea.get("user_id")})
    if idea_user_ids:
        for u in User.query.filter(User.id.in_(idea_user_ids)).all():
            user_map[u.id] = u.username

    missions = council_bundle["nexus_progression"]["missions"]

    proposals = (
        GovernanceProposal.query
        .order_by(GovernanceProposal.status.desc(), GovernanceProposal.created_at.desc())
        .limit(50)
        .all()
    )
    proposal_ids = [p.id for p in proposals]
    proposal_vote_totals = {}
    user_vote_choices = {}
    if proposal_ids:
        vote_totals = (
            db.session.query(
                GovernanceVote.proposal_id,
                func.coalesce(func.sum(case((GovernanceVote.choice == "for", GovernanceVote.weight), else_=0)), 0).label("for_votes"),
                func.coalesce(func.sum(case((GovernanceVote.choice == "against", GovernanceVote.weight), else_=0)), 0).label("against_votes"),
                func.coalesce(func.sum(case((GovernanceVote.choice == "abstain", GovernanceVote.weight), else_=0)), 0).label("abstain_votes"),
            )
            .filter(GovernanceVote.proposal_id.in_(proposal_ids))
            .group_by(GovernanceVote.proposal_id)
            .all()
        )
        for row in vote_totals:
            proposal_vote_totals[row.proposal_id] = {
                "for": float(row.for_votes or 0),
                "against": float(row.against_votes or 0),
                "abstain": float(row.abstain_votes or 0),
            }

        user_votes = (
            GovernanceVote.query
            .filter(
                GovernanceVote.user_id == current_user.id,
                GovernanceVote.proposal_id.in_(proposal_ids),
            )
            .all()
        )
        for vote in user_votes:
            user_vote_choices[vote.proposal_id] = vote.choice

    voting_power = _compute_voting_power(current_user, chunk_contributions)
    serialized_proposals = []
    for p in proposals:
        row = p.to_dict() if hasattr(p, "to_dict") else {
            "id": p.id,
            "title": getattr(p, "title", ""),
            "description": getattr(p, "description", ""),
            "status": getattr(p, "status", "active"),
            "for_votes": float(getattr(p, "for_votes", 0) or 0),
            "against_votes": float(getattr(p, "against_votes", 0) or 0),
            "abstain_votes": float(getattr(p, "abstain_votes", 0) or 0),
            "voting_ends_at": p.voting_ends_at.isoformat() if getattr(p, "voting_ends_at", None) else None,
        }
        totals = proposal_vote_totals.get(p.id)
        if totals:
            row["for_votes"] = totals["for"]
            row["against_votes"] = totals["against"]
            row["abstain_votes"] = totals["abstain"]
        row["user_vote"] = user_vote_choices.get(p.id)
        serialized_proposals.append(row)

    return {
        "level_context": level_context,
        "nexus_progression": council_bundle["nexus_progression"],
        "community_maturity": council_bundle["community_maturity"],
        "council_governance": council_bundle["council_governance"],
        "penta_nexus": council_bundle["penta_nexus"],
        "thermo_overview": council_bundle["thermo_overview"],
        "guardian_connection": council_bundle["guardian_connection"],
        "missions": missions,
        "treasury": treasury,
        "proposals": serialized_proposals,
        "ideas": [
            {
                "id": idea["id"],
                "user_id": idea["user_id"],
                "username": user_map.get(idea["user_id"]) or f"User #{idea['user_id']}",
                "level_target": idea["level_target"],
                "idea_text": idea["idea_text"],
                "workflow_status": idea.get("workflow_status", "Published"),
                "primary_classification": idea.get("primary_classification", "ORIGINAL"),
                "current_version": idea.get("current_version", 1),
                "relationships": idea.get("relationships", []),
                "created_at": idea["created_at"].isoformat() if hasattr(idea.get("created_at"), "isoformat") else idea.get("created_at"),
            }
            for idea in public_ideas
        ],
        "author_hidden_ideas": _json_safe(council_bundle["visible_ideas"]["author_hidden_ideas"]),
        "voting_power": _format_decimal(voting_power),
        "governance_stats": {
            "active": sum(1 for p in proposals if p.status == "active"),
            "total": len(proposals),
            "ideas": len(public_ideas),
            "votes_cast": db.session.query(func.count(GovernanceVote.id)).scalar() or 0,
        },
    }


def _nodes_api_payload(context):
    contributions = context.get("chunk_contributions") or {}
    try:
        from hybrid_bridge import sync_consensus_nodes_from_infrastructure, _ensure_ix3_chunk_tables
        _ensure_ix3_chunk_tables()
        sync_consensus_nodes_from_infrastructure(force=False)
    except Exception:
        pass

    try:
        nodes = (
            IX3ConsensusNode.query
            .order_by(IX3ConsensusNode.last_heartbeat.desc())
            .limit(150)
            .all()
        )
    except Exception:
        nodes = []

    node_rows = []
    for node in nodes:
        owner = User.query.get(node.user_id) if node.user_id else None
        contract = IX3SmartContract.query.get(node.contract_id) if node.contract_id else None
        stats = contributions.get(node.user_id, {"activist": 0, "artist": 0, "musicchain": 0, "total": 0})
        classification = _classify_contributor(stats)
        node_rows.append({
            "id": node.id,
            "mode": node.mode,
            "work_submitted": int(node.work_submitted or 0),
            "stake_amount": float(node.stake_amount or 0),
            "last_heartbeat": node.last_heartbeat.isoformat() if node.last_heartbeat else None,
            "reward_share": float(node.reward_share or 0),
            "owner_username": owner.username if owner else "—",
            "owner_id": node.user_id,
            "contract_type": contract.contract_type if contract else "—",
            "contract_id": node.contract_id,
            "classification": classification,
            "chunk_stats": stats,
        })

    pow_count = sum(1 for n in node_rows if (n["mode"] or "").lower() == "pow")
    pos_count = sum(1 for n in node_rows if (n["mode"] or "").lower() == "pos")
    unique_owners = len({n["owner_id"] for n in node_rows if n["owner_id"]})
    classification_counts = {}
    for n in node_rows:
        lbl = n["classification"]
        classification_counts[lbl] = classification_counts.get(lbl, 0) + 1

    return {
        "nodes": node_rows,
        "pow_nodes": pow_count,
        "pos_nodes": pos_count,
        "unique_node_owners": unique_owners,
        "classification_counts": classification_counts,
    }


@on_chain_bp.route('/api/snapshot')
@login_required
def on_chain_api_snapshot():
    """JSON snapshot for mobile on-chain screens, aligned with desktop on_chain views."""
    try:
        context = _load_onchain_payload()
        context["governance"] = _governance_api_payload(context)
        context["nodes_data"] = _nodes_api_payload(context)
        return jsonify({"success": True, "data": _json_safe(context)})
    except Exception as exc:
        logging.getLogger(__name__).exception("on_chain_api_snapshot failed")
        return jsonify({"success": False, "error": str(exc)}), 500


@on_chain_bp.route('/api/governance/vote', methods=['POST'])
@login_required
def on_chain_api_governance_vote():
    """Mobile JSON API to vote on an active governance proposal."""
    g_decision = _enforce_governance_guardian(current_user.id)
    if not g_decision.allowed:
        return jsonify({
            "success": False,
            "error": g_decision.reason or "Action blocked by I3 Guardian.",
            "guardian_scope": "governance",
        }), 403
    data = request.get_json(silent=True) or {}
    try:
        proposal_id = int(data.get("proposal_id") or 0)
    except (TypeError, ValueError):
        proposal_id = 0
    choice = (data.get("choice") or "").strip().lower()
    if proposal_id <= 0 or choice not in {"for", "against", "abstain"}:
        return jsonify({"success": False, "error": "Invalid proposal or vote choice."}), 400

    proposal = GovernanceProposal.query.get(proposal_id)
    if not proposal:
        return jsonify({"success": False, "error": "Proposal not found."}), 404

    now = datetime.utcnow()
    if proposal.status != "active":
        return jsonify({"success": False, "error": "Voting is closed for this proposal."}), 400
    if proposal.voting_starts_at and now < proposal.voting_starts_at:
        return jsonify({"success": False, "error": "Voting has not opened yet."}), 400
    if proposal.voting_ends_at and now > proposal.voting_ends_at:
        return jsonify({"success": False, "error": "Voting window ended."}), 400

    context = _load_onchain_payload()
    chunk_contributions = context.get("chunk_contributions") or {}
    weight = _compute_voting_power(current_user, chunk_contributions)
    if weight <= 0:
        return jsonify({"success": False, "error": "Earn some ITC or chunk progress to gain voting power."}), 400

    vote = GovernanceVote.query.filter_by(
        proposal_id=proposal_id,
        user_id=current_user.id,
    ).first()
    if vote:
        vote.choice = choice
        vote.weight = weight
        vote.created_at = datetime.utcnow()
    else:
        vote = GovernanceVote(
            proposal_id=proposal_id,
            user_id=current_user.id,
            choice=choice,
            weight=weight,
        )
        db.session.add(vote)

    tallies = (
        db.session.query(
            func.coalesce(func.sum(case((GovernanceVote.choice == "for", GovernanceVote.weight), else_=0)), 0),
            func.coalesce(func.sum(case((GovernanceVote.choice == "against", GovernanceVote.weight), else_=0)), 0),
            func.coalesce(func.sum(case((GovernanceVote.choice == "abstain", GovernanceVote.weight), else_=0)), 0),
        )
        .filter(GovernanceVote.proposal_id == proposal_id)
        .one()
    )
    proposal.for_votes = tallies[0]
    proposal.against_votes = tallies[1]
    proposal.abstain_votes = tallies[2]
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Your vote has been recorded.",
        "proposal_id": proposal_id,
        "choice": choice,
        "weight": _format_decimal(weight),
        "totals": {
            "for": float(tallies[0] or 0),
            "against": float(tallies[1] or 0),
            "abstain": float(tallies[2] or 0),
        },
    })


@on_chain_bp.route('/api/governance/idea', methods=['POST'])
@login_required
def on_chain_api_governance_idea():
    """Mobile & desktop JSON API to submit a MusicChain Council idea through I3 Guardian Idea Integrity."""
    from musicchain.security.guardian_idea_integrity import GuardianIdeaIntegrityEngine

    g_decision = _enforce_governance_guardian(current_user.id)
    if not g_decision.allowed:
        return jsonify({
            "success": False,
            "error": g_decision.reason or "Action blocked by I3 Guardian.",
            "guardian_scope": "governance",
        }), 403

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    idea_text = (data.get("idea_text") or "").strip()
    if not idea_text and (title or description):
        idea_text = f"{title}: {description}" if title and description else (title or description)

    if not idea_text:
        return jsonify({"success": False, "error": "Please enter a mission idea before submitting."}), 400

    raw_level = str(data.get("idea_level") or data.get("target_level") or "").upper().replace("L", "").strip()
    try:
        idea_level = max(1, int(raw_level))
    except (TypeError, ValueError):
        idea_level = 1

    engine = GuardianIdeaIntegrityEngine()
    sub_res = engine.submit_and_analyze_idea(
        db.session,
        user_id=current_user.id,
        idea_text=idea_text[:1500],
        level_target=idea_level,
        title=title,
        penta_dimension=data.get("penta_dimension"),
        penta_field=data.get("penta_field"),
    )
    db.session.commit()
    idea = db.session.get(MusicChainLevelIdea, sub_res.idea_id)
    return jsonify({
        "success": True,
        "message": sub_res.explanation,
        "idea": {
            "id": sub_res.idea_id,
            "user_id": current_user.id,
            "username": getattr(current_user, "username", None) or f"User #{current_user.id}",
            "level_target": idea_level,
            "idea_text": idea.idea_text if idea else idea_text[:1500],
            "workflow_status": sub_res.workflow_status,
            "publication_status": sub_res.publication_status,
            "primary_classification": sub_res.primary_classification,
            "confidence": sub_res.confidence,
            "relationships": sub_res.relationships,
            "invariant_conflicts": sub_res.invariant_conflicts,
            "mission_eligible": sub_res.mission_eligible,
            "created_at": idea.created_at.isoformat() if (idea and idea.created_at) else None,
        },
    }), 201


@on_chain_bp.route('/api/council/overview', methods=['GET'])
@login_required
def on_chain_api_council_overview():
    """JSON overview of MusicChain Council V0.2, Penta Nexus 5x5, ObjectXMotor, and Guardian Idea Integrity."""
    try:
        context = _load_onchain_payload()
        bundle = _build_council_v02_bundle(context, current_user)
        return jsonify({"success": True, "data": _json_safe(bundle)})
    except Exception as exc:
        logging.getLogger(__name__).exception("on_chain_api_council_overview failed")
        return jsonify({"success": False, "error": str(exc)}), 500


@on_chain_bp.route('/api/governance/idea/<int:idea_id>/appeal', methods=['POST'])
@login_required
def on_chain_api_governance_idea_appeal(idea_id: int):
    """Allow an idea author to request review/appeal of a duplicate or hidden classification."""
    from musicchain.security.guardian_idea_integrity import submit_idea_appeal

    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "").strip()
    ok, res = submit_idea_appeal(
        db.session,
        idea_id=int(idea_id),
        user_id=current_user.id,
        appeal_reason=reason,
    )
    if not ok:
        return jsonify({"success": False, "error": res.get("error", "Appeal rejected.")}), 400
    db.session.commit()
    return jsonify({"success": True, "data": res})


@on_chain_bp.route('/api/governance/idea/<int:idea_id>/history', methods=['GET'])
@login_required
def on_chain_api_governance_idea_history(idea_id: int):
    """Administrator-only preserved versions and latest 100 decision records."""
    if not getattr(current_user, "is_admin", False):
        return jsonify({"success": False, "error": "Moderator authorization required."}), 403
    from musicchain.security.guardian_idea_integrity import (
        CouncilIdeaMetadata, CouncilIdeaVersion, GuardianDecisionAudit, idea_decision_actions,
    )
    meta = db.session.query(CouncilIdeaMetadata).filter_by(idea_id=idea_id).first()
    if meta is None:
        return jsonify({"success": False, "error": "Idea metadata not found."}), 404
    versions = db.session.query(CouncilIdeaVersion).filter_by(idea_id=idea_id).order_by(CouncilIdeaVersion.version_number).all()
    audits = db.session.query(GuardianDecisionAudit).filter(
        GuardianDecisionAudit.target_id == idea_id,
        GuardianDecisionAudit.domain.in_(("council_idea", "council_idea_version")),
    ).order_by(GuardianDecisionAudit.id.desc()).limit(100).all()
    return jsonify({"success": True, "workflow_status": meta.workflow_status,
                    "allowed_transitions": idea_decision_actions(meta.workflow_status),
                    "versions": [v.to_dict() for v in versions],
                    "decisions": [{"action": a.action, "reason": a.reason,
                                   "previous": a.previous_state_json, "new": a.new_state_json,
                                   "actor_user_id": a.actor_user_id,
                                   "created_at": a.created_at.isoformat() if a.created_at else None}
                                  for a in reversed(audits)], "decision_limit": 100})


@on_chain_bp.route('/api/governance/idea/<int:idea_id>/moderate', methods=['POST'])
@login_required
def on_chain_api_governance_idea_moderate(idea_id: int):
    """Admin/moderator endpoint to correct AI classification without deleting original submissions."""
    from musicchain.security.guardian_idea_integrity import correct_idea_classification

    if not getattr(current_user, "is_admin", False):
        return jsonify({"success": False, "error": "Moderator authorization required."}), 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "A JSON object is required."}), 400
    ok, res = correct_idea_classification(
        db.session,
        idea_id=int(idea_id),
        moderator_id=current_user.id,
        new_workflow_status=data.get("workflow_status"),
        new_publication_status=data.get("publication_status"),
        new_primary_classification=data.get("primary_classification"),
        reason=data.get("reason"),
        expected_workflow_status=data.get("expected_workflow_status"),
    )
    if not ok:
        return jsonify({"success": False, "error": res.get("error", "Classification update failed.")}), (409 if res.get("conflict") else 400)
    db.session.commit()
    return jsonify({"success": True, "data": res})


@on_chain_bp.route('/api/governance/guardian-cloud-probe', methods=['POST'])
@login_required
def on_chain_api_governance_cloud_probe():
    """Admin-only explicit zero-PII readiness/simulation check against Cloud I3 Guardian."""
    if not getattr(current_user, "is_admin", False):
        return jsonify({"success": False, "error": "Administrator authorization required."}), 403

    from musicchain.security.guardian_cloud_bridge import probe_cloud_guardian_from_env
    from musicchain.security.security_engine_bridge import _append_guardian_audit

    data = request.get_json(silent=True) or {}
    mode = (data.get("mode") or "readiness").strip().lower()
    signal = "anomaly" if (data.get("signal") or "").strip().lower() == "anomaly" else "normal"
    readiness_only = mode != "simulate"

    result = probe_cloud_guardian_from_env(
        readiness=readiness_only,
        scope="governance",
        signal=signal,
        scenario_tag="council-admin-probe",
    )
    _append_guardian_audit(
        db.session,
        user_id=current_user.id,
        action="council.cloud_guardian_probe",
        actor_id=current_user.id,
        details={
            "mode": "readiness" if readiness_only else "simulate",
            "verified": bool(result.verified),
            "outcome": result.outcome,
            "reason": result.reason,
            "pii_exported": False,
        },
    )
    db.session.commit()
    return jsonify({
        "success": bool(result.verified),
        "verified": bool(result.verified),
        "authorized": False,
        "enforcement": False,
        "outcome": result.outcome,
        "reason": result.reason,
        "pii_exported": False,
    }), (200 if result.verified else 503)

