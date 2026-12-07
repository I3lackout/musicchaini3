"""Authenticated TV -> canonical I3lockchain listening and TIA bridge helpers.

Routes TV listening leases, playtime commits, and narrow TIA interactions through
the same authoritative MusicChain backend routes, visibility checks, economic
formulas, TrackBlock/BlockModel persistence, and idempotency guards used by web
and mobile clients, without browser session synthesis or generic POST proxying.
"""
from __future__ import annotations

import io
import json
import math
import os
import re
import sys
import threading
from typing import Any

from flask import current_app, g, has_request_context, request


_ID_RE = re.compile(r'^[A-Za-z0-9._:-]{4,128}$')
_SUPPORTED_TV_ACTIONS = frozenset({'like', 'boost', 'follow', 'comment'})
_ACTION_ROUTE_MAP = {
    'like': '/like/{track_id}',
    'boost': '/boost/{track_id}',
    'follow': '/follow_track/{track_id}',
    'comment': '/track/{track_id}/comment',
}


def _flag_enabled(config_key: str) -> bool:
    raw = current_app.config.get(config_key)
    if raw is None:
        raw = os.environ.get(config_key)
    if isinstance(raw, bool):
        return raw
    return str(raw or '').strip().lower() in ('1', 'true', 'yes', 'on')


def tv_playtime_rewards_enabled() -> bool:
    """Strict default-OFF gate for TV listening playtime accounting & TrackBlocks."""
    return _flag_enabled('TV_PLAYTIME_REWARDS_ENABLED')


def tv_interaction_bridge_enabled() -> bool:
    """Strict default-OFF gate for TV TIA mutation bridge."""
    return _flag_enabled('TV_INTERACTION_BRIDGE_ENABLED')


def _safe_json_from_response(response) -> dict[str, Any]:
    if response.is_json:
        data = response.get_json(silent=True)
        if isinstance(data, dict):
            return data
    try:
        parsed = json.loads(response.get_data(as_text=True) or '{}')
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _ensure_atomic_commit_guard(db_obj: Any) -> None:
    """Defer intermediate `db.session.commit()` calls only for the current sub-request greenlet."""
    session = getattr(db_obj, 'session', None)
    if session is None or getattr(session, '_tv_commit_guard_installed', False):
        return
    orig_commit = getattr(session, 'commit', None)
    if not callable(orig_commit):
        return

    def _guarded_commit(*args, **kwargs):
        if has_request_context() and getattr(g, '_tv_defer_inner_commit', False):
            flush_fn = getattr(session, 'flush', None)
            if callable(flush_fn):
                return flush_fn(*args, **kwargs)
            return None
        return orig_commit(*args, **kwargs)

    session.commit = _guarded_commit
    session._tv_commit_guard_installed = True


_ACTIVE_LEDGERS: dict[int, list['_RollbackLedger']] = {}


class _RollbackLedger:
    """Greenlet-scoped ledger capturing exact in-memory list additions for safe rollback."""

    def __init__(self, tid: int, blockchain: Any) -> None:
        self.tid = tid
        self.blockchain = blockchain
        self.items: list[tuple[list[Any], Any]] = []
        self.released = False

    def record(self, target_list: list[Any], item: Any) -> None:
        self.items.append((target_list, item))


class _TrackedAppendList(list):
    """Transparent list subclass that tags mutations with the active greenlet ledgers."""

    def append(self, item: Any) -> None:
        super().append(item)
        stack = _ACTIVE_LEDGERS.get(threading.get_ident())
        if stack:
            for ledger in stack:
                ledger.record(self, item)

    def extend(self, iterable: Any) -> None:
        items = list(iterable)
        super().extend(items)
        stack = _ACTIVE_LEDGERS.get(threading.get_ident())
        if stack:
            for ledger in stack:
                for item in items:
                    ledger.record(self, item)

    def insert(self, index: int, item: Any) -> None:
        super().insert(index, item)
        stack = _ACTIVE_LEDGERS.get(threading.get_ident())
        if stack:
            for ledger in stack:
                ledger.record(self, item)


def _install_chain_tracking(blockchain: Any) -> None:
    chain = getattr(blockchain, 'chain', None)
    if isinstance(chain, list) and not isinstance(chain, _TrackedAppendList):
        blockchain.chain = _TrackedAppendList(chain)
    pentapool = getattr(blockchain, 'pentapool', None)
    if isinstance(pentapool, dict):
        for k, v in list(pentapool.items()):
            if isinstance(v, list) and not isinstance(v, _TrackedAppendList):
                pentapool[k] = _TrackedAppendList(v)


def _snapshot_blockchain_state():
    """Begin greenlet-scoped tracking of chain & pentapool additions for concurrency-safe rollback."""
    blockchain = getattr(current_app, 'blockchain', None)
    if blockchain is None:
        return None
    _install_chain_tracking(blockchain)
    tid = threading.get_ident()
    ledger = _RollbackLedger(tid, blockchain)
    _ACTIVE_LEDGERS.setdefault(tid, []).append(ledger)
    return ledger


def _release_blockchain_snapshot(snapshot: _RollbackLedger | None) -> None:
    if snapshot is None or snapshot.released:
        return
    snapshot.released = True
    stack = _ACTIVE_LEDGERS.get(snapshot.tid)
    if not stack:
        return
    for i in range(len(stack) - 1, -1, -1):
        if stack[i] is snapshot:
            stack.pop(i)
            break
    if not stack:
        _ACTIVE_LEDGERS.pop(snapshot.tid, None)


def _restore_blockchain_state(snapshot: _RollbackLedger | None) -> None:
    """Remove only the exact items added inside this greenlet's snapshot, preserving concurrent commits."""
    if snapshot is None:
        return
    for target_list, recorded_item in reversed(snapshot.items):
        for idx in range(len(target_list) - 1, -1, -1):
            if target_list[idx] is recorded_item:
                target_list.pop(idx)
                break
    snapshot.items.clear()
    _release_blockchain_snapshot(snapshot)


def dispatch_canonical_post(path: str, user: Any, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Invoke an allowlisted internal POST view using request-scoped user identity only.

    Never reads or synthesizes browser Flask session cookies (`session` stays empty
    and `Set-Cookie` is suppressed). Defers intermediate inner `safe_commit()` /
    `db.session.commit()` calls to `flush()` so callers own one single atomic commit
    across idempotency key, user/treasury/creator balances, and BlockModel/TransactionModel.
    """
    from extensions import db

    _ensure_atomic_commit_guard(db)
    chain_snapshot = _snapshot_blockchain_state()
    body_bytes = json.dumps(payload).encode('utf-8')
    base_env = dict(request.environ)
    sub_env = {
        'REQUEST_METHOD': 'POST',
        'PATH_INFO': path,
        'QUERY_STRING': '',
        'SERVER_NAME': base_env.get('SERVER_NAME', 'musicchaini3.com'),
        'SERVER_PORT': base_env.get('SERVER_PORT', '443'),
        'wsgi.url_scheme': base_env.get('wsgi.url_scheme', 'https'),
        'wsgi.version': base_env.get('wsgi.version', (1, 0)),
        'wsgi.errors': base_env.get('wsgi.errors', sys.stderr),
        'wsgi.multithread': base_env.get('wsgi.multithread', True),
        'wsgi.multiprocess': base_env.get('wsgi.multiprocess', False),
        'wsgi.run_once': False,
        'wsgi.input': io.BytesIO(body_bytes),
        'CONTENT_TYPE': 'application/json',
        'CONTENT_LENGTH': str(len(body_bytes)),
        'REMOTE_ADDR': request.remote_addr or '127.0.0.1',
    }
    if 'HTTP_HOST' in base_env:
        sub_env['HTTP_HOST'] = base_env['HTTP_HOST']

    with current_app.request_context(sub_env):
        real_user = user._get_current_object() if hasattr(user, '_get_current_object') else user
        g._login_user = real_user
        g._tv_suppress_set_cookie = True
        g._tv_defer_inner_commit = True
        try:
            try:
                endpoint, values = current_app.url_map.bind_to_environ(sub_env).match(path, method='POST')
            except Exception:
                return {'error': 'canonical_route_unavailable'}, 404
            raw_resp = current_app.view_functions[endpoint](**values)
            response = current_app.make_response(raw_resp)
            data = _safe_json_from_response(response)
            status = int(response.status_code)
            if status >= 400 or data.get('error'):
                _restore_blockchain_state(chain_snapshot)
                session = getattr(db, 'session', None)
                if session is not None and callable(getattr(session, 'rollback', None)):
                    session.rollback()
            return data, status
        except Exception:
            _restore_blockchain_state(chain_snapshot)
            session = getattr(db, 'session', None)
            if session is not None and callable(getattr(session, 'rollback', None)):
                session.rollback()
            raise
        finally:
            _release_blockchain_snapshot(chain_snapshot)
            g._tv_defer_inner_commit = False


def _check_track_visible(track_id: int, user: Any):
    from blockchain_models import Track
    from extensions import db
    from musicchain.growth.service import user_can_play_track

    track = db.session.get(Track, int(track_id))
    if not track or getattr(track, 'is_deleted', False):
        return None, ({'error': 'track_not_found'}, 404)
    if not user_can_play_track(track, user):
        return None, ({'error': 'track_not_found'}, 404)
    return track, None


def validate_tv_lease_payload(body: Any) -> tuple[dict[str, Any] | None, tuple[dict[str, Any], int] | None]:
    if not isinstance(body, dict):
        return None, ({'ok': False, 'error': 'invalid_payload'}, 400)
    action = str(body.get('action') or 'claim').strip().lower()
    if action not in ('claim', 'heartbeat', 'release'):
        return None, ({'ok': False, 'error': 'invalid_lease_action'}, 400)
    psid = str(body.get('playback_session_id') or '').strip()
    if not _ID_RE.fullmatch(psid):
        return None, ({'ok': False, 'error': 'playback_session_id_required'}, 400)
    raw_tid = body.get('track_id')
    track_id = None
    if raw_tid is not None:
        if isinstance(raw_tid, bool):
            return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)
        try:
            track_id = int(raw_tid)
        except (TypeError, ValueError):
            return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)
        if track_id <= 0:
            return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)
    return {'action': action, 'playback_session_id': psid, 'track_id': track_id}, None


def execute_tv_playback_lease(
    user: Any,
    tv_row: dict[str, Any],
    lease_store: Any,
    body: Any,
) -> tuple[dict[str, Any], int]:
    """Acquire, heartbeat, or release the exclusive playback lease for this TV session."""
    if not tv_playtime_rewards_enabled():
        return {'ok': False, 'leader': False, 'reason': 'tv_rewards_disabled'}, 403

    parsed, err = validate_tv_lease_payload(body)
    if err:
        return err

    if parsed['track_id'] is not None:
        _track, vis_err = _check_track_visible(parsed['track_id'], user)
        if vis_err:
            return vis_err

    uid = int(user.id)
    dev_id = str(tv_row.get('device_id') or '').strip()
    if not dev_id:
        return {'ok': False, 'leader': False, 'reason': 'tv_device_required'}, 401

    client_id = f"tv:{dev_id}:{parsed['playback_session_id']}"
    action = parsed['action']
    if action == 'release':
        lease_store.release(uid, client_id)
        return {'ok': True, 'leader': False, 'released': True, 'client_id': client_id}, 200

    res = lease_store.acquire_or_renew(
        uid,
        client_id,
        device_kind='tv',
        tv_device_id=dev_id,
        track_id=parsed['track_id'],
        allow_takeover=(action == 'claim'),
        role='listener',
    )
    return {
        'ok': bool(res.get('allowed')),
        'leader': bool(res.get('allowed')),
        'reason': res.get('reason'),
        'client_id': client_id,
        'lease_expires': res.get('lease_expires'),
    }, 200


def validate_tv_playtime_payload(body: Any) -> tuple[dict[str, Any] | None, tuple[dict[str, Any], int] | None]:
    if not isinstance(body, dict):
        return None, ({'committed': False, 'error': 'invalid_payload'}, 400)
    raw_tid = body.get('track_id')
    if isinstance(raw_tid, bool):
        return None, ({'committed': False, 'error': 'invalid_track_id'}, 400)
    try:
        track_id = int(raw_tid)
    except (TypeError, ValueError):
        return None, ({'committed': False, 'error': 'invalid_track_id'}, 400)
    if track_id <= 0:
        return None, ({'committed': False, 'error': 'invalid_track_id'}, 400)

    psid = str(body.get('playback_session_id') or '').strip()
    cid = str(body.get('commit_id') or '').strip()
    if not _ID_RE.fullmatch(psid) or not _ID_RE.fullmatch(cid):
        return None, ({'committed': False, 'error': 'session_and_commit_id_required'}, 400)

    raw_delta = body.get('delta_seconds', body.get('current_playtime'))
    if isinstance(raw_delta, bool) or raw_delta is None:
        return None, ({'committed': False, 'error': 'invalid_delta_seconds'}, 400)
    try:
        delta_seconds = float(raw_delta)
    except (TypeError, ValueError):
        return None, ({'committed': False, 'error': 'invalid_delta_seconds'}, 400)
    if not math.isfinite(delta_seconds) or delta_seconds <= 0.0 or delta_seconds > 300.0:
        return None, ({'committed': False, 'error': 'delta_seconds_out_of_range'}, 400)

    end_track = bool(body.get('end_track', False))
    mode = str(body.get('active_playback') or body.get('playback_mode') or '').strip().lower()
    if mode not in ('audio', 'video', 'both'):
        mode = None

    raw_playlist = body.get('playlist_id')
    playlist_id = None
    if raw_playlist is not None and str(raw_playlist).strip() != '':
        if isinstance(raw_playlist, bool):
            return None, ({'committed': False, 'error': 'invalid_playlist_id'}, 400)
        try:
            playlist_id = int(raw_playlist)
        except (TypeError, ValueError):
            return None, ({'committed': False, 'error': 'invalid_playlist_id'}, 400)
        if playlist_id <= 0:
            playlist_id = None

    return {
        'track_id': track_id,
        'playback_session_id': psid,
        'commit_id': cid,
        'delta_seconds': delta_seconds,
        'end_track': end_track,
        'active_playback': mode,
        'playlist_id': playlist_id,
    }, None


def execute_tv_playtime_commit(
    user: Any,
    tv_row: dict[str, Any],
    lease_store: Any,
    body: Any,
) -> tuple[dict[str, Any], int]:
    """Commit qualified TV listening time through the canonical playtime engine."""
    if not tv_playtime_rewards_enabled():
        return {
            'message': 'TV playtime reward mutations are disabled.',
            'committed': False,
            'tv_rewards_disabled': True,
            'delta_seconds': 0.0,
        }, 403

    parsed, err = validate_tv_playtime_payload(body)
    if err:
        return err

    track, vis_err = _check_track_visible(parsed['track_id'], user)
    if vis_err:
        return vis_err

    uid = int(user.id)
    dev_id = str(tv_row.get('device_id') or '').strip()
    if not dev_id:
        return {'committed': False, 'error': 'tv_device_required'}, 401

    from extensions import db
    from musicchain.security.reward_guard import RewardIdempotencyKey, acquire_reward_idempotency_key

    idem_key = f"{uid}:{int(track.id)}:{parsed['playback_session_id']}:{parsed['commit_id']}"
    query_fn = getattr(db.session, 'query', None)
    if callable(query_fn):
        prev_idem = (
            query_fn(RewardIdempotencyKey)
            .filter_by(scope='tv_playtime', idempotency_key=idem_key, user_id=uid)
            .first()
        )
        if prev_idem is not None and prev_idem.status in ('committed', 'buffered'):
            cached = dict(prev_idem.payload_json or {}) if isinstance(prev_idem.payload_json, dict) else {}
            return {
                **cached,
                'message': 'Duplicate TV playtime commit skipped.',
                'committed': False,
                'idempotent_replay': True,
                'duplicate': True,
                'original_committed': bool(cached.get('committed')),
                'delta_seconds': 0.0,
            }, 200

    client_id = f"tv:{dev_id}:{parsed['playback_session_id']}"
    holder = lease_store.current_holder(uid)
    if (
        not holder
        or str(holder.get('client_id') or '') != client_id
        or str(holder.get('tv_device_id') or '') != dev_id
    ):
        return {
            'message': 'Playtime commit skipped — TV playback lease is not active for this session.',
            'committed': False,
            'lease_rejected': True,
            'duplicate': False,
            'track_id': int(track.id),
            'delta_seconds': 0.0,
        }, 200

    holder_track = holder.get('track_id')
    if holder_track is not None and int(holder_track) != int(track.id):
        return {
            'message': 'Playtime commit skipped — playback lease bound to another track.',
            'committed': False,
            'lease_rejected': True,
            'duplicate': False,
            'track_id': int(track.id),
            'delta_seconds': 0.0,
        }, 200

    lease_res = lease_store.acquire_or_renew(
        uid,
        client_id,
        device_kind='tv',
        tv_device_id=dev_id,
        track_id=int(track.id),
        allow_takeover=False,
        role='listener',
    )
    if not lease_res.get('allowed'):
        return {
            'message': 'Playtime commit skipped — playback active on another client.',
            'committed': False,
            'lease_rejected': True,
            'duplicate': False,
            'track_id': int(track.id),
            'delta_seconds': 0.0,
        }, 200

    acquired, existing = acquire_reward_idempotency_key(
        db.session,
        scope='tv_playtime',
        idempotency_key=idem_key,
        user_id=uid,
        event_type='playtime_commit',
        payload={'track_id': int(track.id), 'device_id': dev_id},
    )
    if not acquired:
        cached = dict(existing.payload_json or {}) if existing and isinstance(existing.payload_json, dict) else {}
        return {
            **cached,
            'message': 'Duplicate TV playtime commit skipped.',
            'committed': False,
            'idempotent_replay': True,
            'duplicate': True,
            'original_committed': bool(cached.get('committed')),
            'delta_seconds': 0.0,
        }, 200

    canonical_payload = {
        'current_playtime': parsed['delta_seconds'],
        'end_track': parsed['end_track'],
        'browser_id': client_id,
        'device_kind': 'tv',
        'tv_device_id': dev_id,
    }
    if parsed['active_playback']:
        canonical_payload['active_playback'] = parsed['active_playback']
        canonical_payload['playback_mode'] = parsed['active_playback']
    if parsed['playlist_id'] is not None:
        canonical_payload['playlist_id'] = parsed['playlist_id']

    outer_chain_snapshot = _snapshot_blockchain_state()
    try:
        data, status = dispatch_canonical_post(f"/track/{int(track.id)}/playtime", user, canonical_payload)
        if status >= 400 or data.get('error'):
            _restore_blockchain_state(outer_chain_snapshot)
            db.session.rollback()
            return data, status

        if existing is not None:
            existing.status = 'committed' if data.get('committed') else 'buffered'
            existing.payload_json = {
                'track_id': int(track.id),
                'committed': bool(data.get('committed')),
                'block': data.get('block'),
                'rewards': data.get('rewards'),
                'pending_seconds': data.get('pending_seconds'),
            }
            db.session.add(existing)
        db.session.commit()
    except Exception:
        _restore_blockchain_state(outer_chain_snapshot)
        db.session.rollback()
        raise
    finally:
        _release_blockchain_snapshot(outer_chain_snapshot)

    if parsed['end_track']:
        lease_store.release(uid, client_id)

    return {**data, 'commit_id': parsed['commit_id']}, 200


def validate_tv_interaction_payload(body: Any) -> tuple[dict[str, Any] | None, tuple[dict[str, Any], int] | None]:
    if not isinstance(body, dict):
        return None, ({'ok': False, 'error': 'invalid_payload'}, 400)
    action = str(body.get('action') or '').strip().lower()
    if action == 'download':
        return None, ({
            'ok': False,
            'error': 'unsupported_on_tv',
            'message': 'Downloads are not supported on Samsung TV. Use the website or mobile app.',
        }, 400)
    if action not in _SUPPORTED_TV_ACTIONS:
        return None, ({'ok': False, 'error': 'unsupported_interaction'}, 400)

    raw_tid = body.get('track_id', body.get('trackId'))
    if isinstance(raw_tid, bool):
        return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)
    try:
        track_id = int(raw_tid)
    except (TypeError, ValueError):
        return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)
    if track_id <= 0:
        return None, ({'ok': False, 'error': 'invalid_track_id'}, 400)

    idem = str(body.get('idempotency_key') or body.get('idempotencyKey') or '').strip()
    if not _ID_RE.fullmatch(idem):
        return None, ({'ok': False, 'error': 'idempotency_key_required'}, 400)

    text = ''
    if action == 'comment':
        raw_text = body.get('text')
        if raw_text is None:
            raw_text = body.get('comment')
        text = str(raw_text or '').strip()
        if not text or len(text) > 500:
            return None, ({'ok': False, 'error': 'invalid_comment_text'}, 400)

    return {'action': action, 'track_id': track_id, 'idempotency_key': idem, 'text': text}, None


def _authoritative_track_tia(track_id: int) -> dict[str, int]:
    from blockchain_models import Track, UserLike, UserBoost, TrackFollower, Downloadings, UserComments
    from extensions import db

    track = db.session.get(Track, int(track_id))
    def _cnt(model):
        try:
            return int(db.session.query(model).filter_by(track_id=int(track_id)).count())
        except Exception:
            return 0

    return {
        'likes': max(int(getattr(track, 'like_count', 0) or 0) if track else 0, _cnt(UserLike)),
        'boosts': max(int(getattr(track, 'boost_count', 0) or 0) if track else 0, _cnt(UserBoost)),
        'follows': max(int(getattr(track, 'track_followers_count', 0) or 0) if track else 0, _cnt(TrackFollower)),
        'downloads': max(int(getattr(track, 'download_count', 0) or 0) if track else 0, _cnt(Downloadings)),
        'comments': max(int(getattr(track, 'comment_count', 0) or 0) if track else 0, _cnt(UserComments)),
    }


def execute_tv_interaction_action(
    user: Any,
    body: Any,
    *,
    source: str = 'tv',
) -> tuple[dict[str, Any], int]:
    """Execute one canonical TIA interaction (`like|boost|follow|comment`) idempotently."""
    if not tv_interaction_bridge_enabled():
        return {
            'ok': False,
            'error': 'tv_interactions_disabled',
            'message': 'TV interaction mutations are disabled.',
        }, 403

    parsed, err = validate_tv_interaction_payload(body)
    if err:
        return err

    track, vis_err = _check_track_visible(parsed['track_id'], user)
    if vis_err:
        return vis_err

    uid = int(user.id)
    if int(track.user_id) == uid:
        return {'ok': False, 'error': f"cannot_{parsed['action']}_own_track", 'message': f"Cannot {parsed['action']} your own Track."}, 400

    from extensions import db
    from musicchain.security.reward_guard import acquire_reward_idempotency_key

    idem_key = f"{uid}:{parsed['action']}:{int(track.id)}:{parsed['idempotency_key']}"
    acquired, existing = acquire_reward_idempotency_key(
        db.session,
        scope='tv_interaction',
        idempotency_key=idem_key,
        user_id=uid,
        event_type=parsed['action'],
        payload={'track_id': int(track.id), 'source': source},
    )
    if not acquired:
        cached = dict(existing.payload_json or {}) if existing and isinstance(existing.payload_json, dict) else {}
        return {
            **cached,
            'ok': True,
            'duplicate': True,
            'idempotent_replay': True,
            'tia': _authoritative_track_tia(int(track.id)),
        }, 200

    route = _ACTION_ROUTE_MAP[parsed['action']].format(track_id=int(track.id))
    canonical_body = {'text': parsed['text']} if parsed['action'] == 'comment' else {}

    outer_chain_snapshot = _snapshot_blockchain_state()
    try:
        data, status = dispatch_canonical_post(route, user, canonical_body)
        if status >= 400 or data.get('error'):
            _restore_blockchain_state(outer_chain_snapshot)
            db.session.rollback()
            return {'ok': False, **data}, status

        tia_counts = _authoritative_track_tia(int(track.id))
        result = {
            'ok': True,
            'action': parsed['action'],
            'track_id': int(track.id),
            'source': source,
            'tia': tia_counts,
            'message': data.get('message') or f"TIA {parsed['action'].upper()} recorded.",
            **({k: data[k] for k in ('block', 'rewards') if k in data}),
        }
        if existing is not None:
            existing.status = 'committed'
            existing.payload_json = result
            db.session.add(existing)
        db.session.commit()
    except Exception:
        _restore_blockchain_state(outer_chain_snapshot)
        db.session.rollback()
        raise
    finally:
        _release_blockchain_snapshot(outer_chain_snapshot)
    return result, 200
