"""Live Session Blockchain Filtering Utilities.

Filters blockchain blocks and transactions for the scoreboard display sections:

- ``musicchain_stream``: live session stream, but no SIA chat messages
- ``musicchain``: only live watchtime blocks
- ``stream``: only the three SIA interactions (love, boost, tip)
- ``scoreboard``: watchtime and SIAs together, but no chat messages

The scoreboard route and the live-session viewer API both import this module,
so it deliberately depends on ``extensions.db`` instead of importing ``app``.
"""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from extensions import db
from blockchain_models import (
    BlockModel,
    LiveSessionBlock,
    LiveSessionTransaction,
)
from routes.scoreboard.daily_aggregation import (
    LIVE_SIA_BLOCK_TYPES,
    LIVE_WATCHTIME_BLOCK_TYPES,
    _accumulate_live_sia_block,
    _accumulate_session_watch_tx,
    _best_live_sia_tx,
    _best_session_watch_tx,
    _is_live_sia_viewer_tx,
    _iter_block_transactions,
    _live_sia_points_from_tx,
    _session_watch_seconds_from_tx,
)

VALID_SECTIONS = (
    'musicchain_stream',
    'musicchain',
    'stream',
    'scoreboard',
)

SIA_INTERACTIONS = ('love', 'boost', 'tip')


def _parse_json(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return {}
    return value


def _normalize_block_data(block: Any) -> Dict[str, Any]:
    """Return a dict view of a block's payload (JSON text or mapping)."""
    data = _parse_json(getattr(block, 'data', None))
    return data if isinstance(data, dict) else {}


def _all_tx_dicts(block: Any) -> List[Dict[str, Any]]:
    """Collect transaction dicts from a block relationship or its payload."""
    transactions: List[Dict[str, Any]] = []

    rel = getattr(block, 'transactions_rel', None)
    if rel is not None:
        try:
            rows = rel.all() if hasattr(rel, 'all') else list(rel)
        except Exception:
            rows = []
        for tx in rows:
            if hasattr(tx, 'to_dict'):
                transactions.append(tx.to_dict())
            elif isinstance(tx, dict):
                transactions.append(tx)

    if not transactions:
        payload = getattr(block, 'data', None)
        if isinstance(payload, dict):
            payload = json.dumps(payload)
        transactions = [
            tx for tx in _iter_block_transactions(payload)
            if isinstance(tx, dict)
        ]

    return transactions


def _block_type(block: Any, data: Dict[str, Any]) -> str:
    return str(
        getattr(block, 'block_type', None)
        or data.get('block_type')
        or getattr(block, 'pentablock_type', None)
        or data.get('pentablock_type')
        or data.get('type')
        or ''
    ).lower()


def is_sia_chat_message(data: Dict[str, Any], block_type: str = '') -> bool:
    """True for live-session SIA chat messages (never shown in scoreboard)."""
    if block_type == 'live_session_sia' and _interaction(data) == 'chat':
        return True
    return (
        str(data.get('pentablock_type') or '').upper() == 'LIVE_SESSION_SIA'
        and _interaction(data) == 'chat'
    )


def is_watchtime_block(data: Dict[str, Any], block_type: str = '') -> bool:
    """True for live watchtime blocks (legacy and current block layouts)."""
    if any(kind in block_type for kind in LIVE_WATCHTIME_BLOCK_TYPES):
        return True
    return any(
        key in data
        for key in ('watch_time', 'watch_time_seconds', 'watchtime', 'watch_seconds')
    ) or data.get('type') == 'live_session_watch'


def is_sia_interaction_type(data: Dict[str, Any], block_type: str = '') -> bool:
    """True for the three scored SIA interactions: love, boost and tip."""
    if is_sia_chat_message(data, block_type):
        return False
    if any(kind in block_type for kind in LIVE_SIA_BLOCK_TYPES):
        return True
    if 'sia' in block_type and _interaction(data) in SIA_INTERACTIONS:
        return True
    return _interaction(data) in SIA_INTERACTIONS or any(
        str(tx.get('tx_type') or tx.get('type') or '').strip().lower() in SIA_INTERACTIONS
        for tx in _iter_block_transactions(data)
        if isinstance(tx, dict)
    )


def _interaction(payload: Dict[str, Any]) -> str:
    return str(
        payload.get('interaction_type')
        or payload.get('interaction')
        or payload.get('sia_type')
        or ''
    ).strip().lower()


def should_include_block(section: str, block_data: Dict[str, Any], block: Any = None) -> bool:
    """Decide whether a block belongs in ``section``."""
    if not isinstance(block_data, dict):
        return False

    kind = _block_type(block, block_data)
    is_chat = is_sia_chat_message(block_data, kind)
    is_watch = is_watchtime_block(block_data, kind)
    is_sia = is_sia_interaction_type(block_data, kind)

    if section == 'musicchain_stream':
        return not is_chat
    if section == 'musicchain':
        return is_watch
    if section == 'stream':
        return is_sia and not is_chat
    if section == 'scoreboard':
        return (is_watch or is_sia) and not is_chat
    return True


def should_include_transaction(section: str, tx_data: Dict[str, Any]) -> bool:
    """Decide whether a transaction belongs in ``section``."""
    if not isinstance(tx_data, dict):
        return False

    payload = _parse_json(tx_data.get('data'))
    if not isinstance(payload, dict):
        payload = {}

    tx_type = str(
        tx_data.get('tx_type')
        or tx_data.get('transaction_type')
        or tx_data.get('type')
        or ''
    ).strip().lower()

    is_chat = (
        tx_type in ('sia', 'sia_chat', 'chat')
        and _interaction(payload) == 'chat'
    ) or tx_type == 'sia_chat'
    is_watch = (
        tx_type.startswith('live_session_watchtime')
        or tx_type in ('watchtime', 'live_session_watch')
        or 'watch_time' in payload
        or 'watch_time_seconds' in payload
    )
    is_sia = (
        tx_type in SIA_INTERACTIONS
        or (tx_type.startswith('live_session_sia') and _is_live_sia_viewer_tx(tx_data))
        or (tx_type in ('sia', 'sia_interaction') and _interaction(payload) in SIA_INTERACTIONS)
    )

    if section == 'musicchain_stream':
        return not is_chat
    if section == 'musicchain':
        return is_watch
    if section == 'stream':
        return is_sia and not is_chat
    if section == 'scoreboard':
        return (is_watch or is_sia) and not is_chat
    return True


def filter_blocks_for_section(section: str, blocks: List[Any]) -> List[Any]:
    """Filter a list of block objects for a display section."""
    filtered: List[Any] = []
    for block in blocks or []:
        data = _normalize_block_data(block)
        if should_include_block(section, data, block):
            filtered.append(block)
    return filtered


def filter_transactions_for_section(
    section: str, transactions: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Filter a list of transaction dicts for a display section."""
    return [
        tx for tx in (transactions or [])
        if should_include_transaction(section, tx)
    ]


def filter_live_session_blocks(section: str, session_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Return filtered live-session blocks with their qualifying transactions."""
    query = db.session.query(LiveSessionBlock).order_by(LiveSessionBlock.block_index.asc())
    if session_id is not None:
        query = query.filter(LiveSessionBlock.session_id == session_id)

    filtered: List[Dict[str, Any]] = []
    for block in query.all():
        tx_query = db.session.query(LiveSessionTransaction).filter(
            LiveSessionTransaction.block_id == block.id
        )
        if session_id is not None:
            tx_query = tx_query.filter(LiveSessionTransaction.session_id == session_id)

        transactions = []
        for tx in tx_query.order_by(LiveSessionTransaction.id.asc()).all():
            tx_data = {
                'id': tx.id,
                'session_id': tx.session_id,
                'block_id': tx.block_id,
                'user_id': tx.user_id,
                'transaction_type': tx.interaction_type,
                'interaction_type': tx.interaction_type,
                'resource_type': tx.resource_type,
                'amount': float(tx.amount or 0),
                'mccc_delta': float(tx.mccc_delta or 0),
                'fuel_delta': float(tx.fuel_delta or 0),
                'gas_delta': float(tx.gas_delta or 0),
                'data': _parse_json(tx.interaction_metadata) or {},
                'timestamp': tx.timestamp.isoformat() if tx.timestamp else None,
            }
            if should_include_transaction(section, tx_data):
                transactions.append(tx_data)

        if not transactions:
            continue

        filtered.append({
            'id': block.id,
            'session_id': block.session_id,
            'block_index': block.block_index,
            'viewer_start': block.viewer_start,
            'viewer_end': block.viewer_end,
            'current_viewers': block.current_viewers,
            'unlocked_at': block.unlocked_at.isoformat() if block.unlocked_at else None,
            'created_at': block.created_at.isoformat() if block.created_at else None,
            'transactions': transactions,
        })

    return filtered


def _empty_totals() -> Dict[str, Any]:
    return {
        'logins': 0,
        'tracks': 0,
        'interactions': 0,
        'playtime': 0.0,
        'playtime_tracks': 0.0,
        'playtime_ads': 0.0,
        'playtime_live': 0.0,
        'session_playtime': 0.0,
        'listens': 0,
        'listens_music': 0,
        'session_listens': 0,
        'listens_sessions': 0,
        'trades': 0,
        'claims': 0,
        'claims_daily': 0,
        'claims_generation': 0,
        'claims_combined': 0,
        'fuel': 0.0,
        'gas': 0.0,
        'mccc': 0.0,
        'itc': 0.0,
        'live_sessions': 0,
        'live_interactions': 0,
        'live_points': 0.0,
        'live_watch_seconds': 0.0,
        'live_watch_viewers': 0,
        'live_watchers': 0,
        'tips': [],
        'boosts': [],
        'loves': [],
        'watchtime': [],
    }


def _as_naive_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _query_blocks(start_block_id, end_block_id, start_time, end_time):
    query = db.session.query(BlockModel)
    if start_block_id is not None and end_block_id is not None:
        query = query.filter(BlockModel.id.between(start_block_id, end_block_id))
    elif start_time is not None and end_time is not None:
        query = query.filter(
            BlockModel.timestamp >= _as_naive_utc(start_time),
            BlockModel.timestamp < _as_naive_utc(end_time),
        )
    else:
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        query = query.filter(
            BlockModel.timestamp >= today_start,
            BlockModel.timestamp < today_start + timedelta(days=1),
        )
    return query.order_by(BlockModel.id.asc()).all()


def _resource_values(payload: Dict[str, Any]) -> tuple:
    def value(*keys):
        for key in keys:
            try:
                return float(payload.get(key) or 0.0)
            except (TypeError, ValueError):
                continue
        return 0.0
    return (
        value('McCC', 'mccc', 'total_mccc'),
        value('FUEL', 'fuel', 'total_fuel'),
        value('GAS', 'gas', 'total_gas'),
    )


def get_blockchain_scoreboard_data_filtered(
    start_block_id=None,
    end_block_id=None,
    start_time=None,
    end_time=None,
    section='scoreboard',
):
    """Aggregate scoreboard totals from blocks filtered for ``section``.

    Live watchtime contributes playtime and unique watchers; SIAs (love, boost,
    tip) contribute interaction counts and scored points. SIA chat messages are
    excluded from every section.
    """
    totals = _empty_totals()
    watchers = set()
    blocks = _query_blocks(start_block_id, end_block_id, start_time, end_time)

    for block in blocks:
        data = _normalize_block_data(block)
        if not should_include_block(section, data, block):
            continue

        kind = _block_type(block, data)
        summary = data.get('listen_summary') if isinstance(data.get('listen_summary'), dict) else None
        if summary is None and data.get('type') == 'listen_summary':
            summary = data
        if summary is not None:
            mccc, fuel, gas = _resource_values(summary)
            totals['mccc'] += mccc
            totals['fuel'] += fuel
            totals['gas'] += gas
            try:
                playtime = float(
                    summary.get('delta_playtime')
                    or summary.get('playtime')
                    or summary.get('playtime_seconds')
                    or 0.0
                )
            except (TypeError, ValueError):
                playtime = 0.0
            totals['playtime'] += playtime
            totals['playtime_tracks'] += playtime
            totals['listens'] += int(summary.get('listen_count') or summary.get('count') or 1)
            totals['listens_music'] += int(summary.get('listen_count') or summary.get('count') or 1)
            continue

        rewards = data.get('rewards') if isinstance(data.get('rewards'), dict) else None
        if rewards is not None:
            total_rewards = rewards.get('total') if isinstance(rewards.get('total'), dict) else rewards
            mccc, fuel, gas = _resource_values(total_rewards if isinstance(total_rewards, dict) else {})
            totals['mccc'] += mccc
            totals['fuel'] += fuel
            totals['gas'] += gas
            try:
                totals['itc'] += float(rewards.get('itc') or 0.0)
            except (TypeError, ValueError):
                pass
            if kind in ('daily', 'generation', 'daily_and_generation'):
                totals['claims'] += 1
            continue

        transactions = _all_tx_dicts(block)
        eligible_tx = [
            tx for tx in transactions
            if should_include_transaction(section, tx)
        ]

        if any(kind in watch_kind for watch_kind in LIVE_WATCHTIME_BLOCK_TYPES):
            totals['live_sessions'] += 1
            watch_tx = _best_session_watch_tx(transactions) or _best_session_watch_tx(data)
            if watch_tx is not None:
                totals['playtime_live'], totals['session_listens'] = _accumulate_session_watch_tx(
                    watch_tx, totals['playtime_live'], totals['session_listens'], watchers
                )
                totals['live_watch_seconds'] = totals['playtime_live']
            continue

        if any(kind in sia_kind for sia_kind in LIVE_SIA_BLOCK_TYPES):
            totals['live_interactions'], totals['live_points'] = _accumulate_live_sia_block(
                transactions or [data], totals['live_interactions'], totals['live_points']
            )
            continue

        for tx in eligible_tx:
            tx_type = str(tx.get('tx_type') or tx.get('type') or '').strip().lower()
            try:
                amount = float(tx.get('amount') or 0.0)
            except (TypeError, ValueError):
                amount = 0.0

            if tx_type == 'tip':
                totals['tips'].append(tx)
                totals['mccc'] += amount
            elif tx_type == 'boost':
                totals['boosts'].append(tx)
                totals['fuel'] += amount
            elif tx_type == 'love':
                totals['loves'].append(tx)
                totals['gas'] += amount
            elif tx_type == 'watchtime':
                totals['watchtime'].append(tx)
                totals['mccc'] += amount
                totals['fuel'] += amount
                totals['gas'] += amount
            elif 'listen' in tx_type:
                totals['listens'] += 1
                totals['listens_music'] += 1
            elif 'interaction' in tx_type:
                totals['interactions'] += 1

        if kind == 'tracks':
            totals['tracks'] += 1
        elif kind == 'trades':
            totals['trades'] += 1
        elif kind == 'interactions':
            totals['interactions'] += 1

    totals['live_watchers'] = len(watchers)
    totals['live_watch_viewers'] = len(watchers)
    totals['session_playtime'] = totals['playtime_live']
    totals['listens_sessions'] = totals['session_listens']
    totals['section'] = section
    return totals
