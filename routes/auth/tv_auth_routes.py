"""TV device authorization, real MusicChain read proxy & connected-device lifecycle."""
import os
from pathlib import Path
import re
from types import SimpleNamespace
from urllib.parse import urlencode, urlparse, urlsplit

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, send_from_directory
from flask_login import current_user, login_user
from flask_wtf.csrf import generate_csrf, validate_csrf
from itsdangerous import BadSignature, URLSafeTimedSerializer
from wtforms.validators import ValidationError

from extensions import csrf
from musicchain.security.tv_device_auth import (
    TVAuthStore,
    TVPlaybackLeaseStore,
    TVRemoteStore,
    is_mariadb_target,
)


tv_auth_bp = Blueprint('tv_auth', __name__)
METHODS = {'email', 'tv', 'phone', 'google'}
READ_PATH = re.compile(
    r'^/(?:api/(?:check-auth|search|ki-index/library|recommendations|favourites|user-favourites/playable|'
    r'playlists(?:/\d+/tracks)?|media/ticket/\d+|i3ank/status|ithree/membership-xp|'
    r'membership-evolution/interactions|dashboard/(?:presence|network-terminal)|notifications|'
    r'i3lockchain/blocks|blockchain-stats|live-313/(?:matrix|track/\d+)|track/\d+/identity|'
    r'track-metrics/\d+|user/\d+/trust)|wallet/api/balance)$'
)
_PLACEHOLDER_HOST_PATTERNS = (
    re.compile(r'^placeholder\.', re.I),
    re.compile(r'\.invalid$', re.I),
    re.compile(r'^example\.(com|org|net)$', re.I),
    re.compile(r'\.example$', re.I),
    re.compile(r'^localhost$', re.I),
    re.compile(r'your-domain', re.I),
)


def _runtime_env():
    for key in ('MUSICCHAIN_ENV', 'FLASK_ENV', 'APP_ENV'):
        val = (os.environ.get(key) or current_app.config.get(key) or '').strip().lower()
        if val:
            return val
    return ''


def _is_strict_env():
    if current_app.config.get('TV_AUTH_STRICT_SECURITY'):
        return True
    if current_app.config.get('TESTING'):
        return False
    return _runtime_env() in ('production', 'prod', 'staging', 'stage') or not current_app.debug


def validate_tv_public_origin(raw_origin, *, allow_loopback_test=False):
    if not isinstance(raw_origin, str) or not raw_origin.strip():
        raise ValueError('TV_PUBLIC_ORIGIN is required.')
    trimmed = raw_origin.strip()
    if '*' in trimmed:
        raise ValueError('Wildcard TV_PUBLIC_ORIGIN rejected.')
    parsed = urlparse(trimmed)
    if parsed.scheme != 'https':
        raise ValueError('TV_PUBLIC_ORIGIN must use https.')
    if parsed.username or parsed.password:
        raise ValueError('TV_PUBLIC_ORIGIN must not contain credentials.')
    if parsed.path not in ('', '/'):
        raise ValueError('TV_PUBLIC_ORIGIN must not contain a path.')
    if parsed.query or parsed.fragment:
        raise ValueError('TV_PUBLIC_ORIGIN must not contain query strings or fragments.')
    host = parsed.hostname
    port = parsed.port
    if not host or any(c.isspace() for c in host):
        raise ValueError('TV_PUBLIC_ORIGIN missing or invalid hostname.')
    host_l = host.lower()
    if port is not None and not (1 <= port <= 65535):
        raise ValueError('TV_PUBLIC_ORIGIN port out of range.')
    if not allow_loopback_test:
        if any(pat.search(host_l) for pat in _PLACEHOLDER_HOST_PATTERNS) or host_l in ('127.0.0.1', '::1', '0.0.0.0'):
            raise ValueError(f'Unapproved TV_PUBLIC_ORIGIN host rejected: {host_l}')
    host_fmt = f'[{host_l}]' if ':' in host_l else host_l
    port_fmt = f':{port}' if port is not None and port != 443 else ''
    return f'https://{host_fmt}{port_fmt}'


def _hmac_secrets():
    primary = str(current_app.config.get('TV_AUTH_HMAC_SECRET') or os.environ.get('TV_AUTH_HMAC_SECRET') or '').strip()
    app_secret = str(current_app.config.get('SECRET_KEY') or '').strip()
    raw_prev = current_app.config.get('TV_AUTH_PREVIOUS_HMAC_SECRETS') or os.environ.get('TV_AUTH_PREVIOUS_HMAC_SECRETS') or ''
    if isinstance(raw_prev, (list, tuple, set)):
        previous = tuple(str(k).strip() for k in raw_prev if str(k).strip())
    else:
        previous = tuple(part.strip() for part in str(raw_prev).split(',') if part.strip())
    if _is_strict_env():
        if len(primary) < 16:
            raise RuntimeError('TV_AUTH_HMAC_SECRET must be set (>= 16 chars) in strict environments.')
        if app_secret and primary == app_secret:
            raise RuntimeError('TV_AUTH_HMAC_SECRET must be distinct from SECRET_KEY.')
        return primary, previous, True
    if not primary:
        if current_app.config.get('TESTING') or current_app.config.get('TV_AUTH_ALLOW_UNKEYED_TEST'):
            return None, previous, False
        raise RuntimeError('TV_AUTH_HMAC_SECRET is required.')
    return primary, previous, False


def _public_origin():
    configured = current_app.config.get('TV_PUBLIC_ORIGIN') or os.environ.get('TV_PUBLIC_ORIGIN')
    if _runtime_env() in ('staging', 'stage') and not configured:
        raise RuntimeError('TV_PUBLIC_ORIGIN must be explicitly set in staging.')
    raw = str(configured or 'https://musicchaini3.com').strip().rstrip('/')
    allow_loopback = bool(current_app.config.get('TESTING') and current_app.config.get('TV_AUTH_ALLOW_LOOPBACK_TEST'))
    return validate_tv_public_origin(raw, allow_loopback_test=allow_loopback)


def _resolve_tv_store_target():
    """Prefer MariaDB when configured; otherwise use SQLite path for isolated tests."""
    explicit_db = current_app.config.get('TV_AUTH_DATABASE_URI') or os.environ.get('TV_AUTH_DATABASE_URI')
    if explicit_db and is_mariadb_target(explicit_db):
        return explicit_db, None, f'uri:{explicit_db}'
    sa_uri = current_app.config.get('SQLALCHEMY_DATABASE_URI') or ''
    if is_mariadb_target(sa_uri):
        try:
            from extensions import db
            eng = db.engine
            return str(eng.url), eng, f'engine:{id(eng)}:{eng.url}'
        except Exception:
            return sa_uri, None, f'uri:{sa_uri}'
    path = current_app.config.get('TV_AUTH_STORE_PATH') or str(Path(current_app.instance_path) / 'tv-auth.sqlite3')
    return path, None, f'sqlite:{path}'


def _get_or_init_store(ext_key: str, factory):
    target, engine, target_key = _resolve_tv_store_target()
    primary, previous, require_key = _hmac_secrets() if ext_key != 'tv_playback_lease_store' else (None, (), False)
    cache_key = (target_key, primary, previous, require_key)
    cached = current_app.extensions.get(ext_key)
    if cached is not None:
        tracked_key = current_app.extensions.get(f'{ext_key}__key')
        if tracked_key is None or tracked_key == cache_key:
            return cached
    inst = factory(target, engine, primary, previous, require_key)
    current_app.extensions[ext_key] = inst
    current_app.extensions[f'{ext_key}__key'] = cache_key
    return inst


def store():
    return _get_or_init_store(
        'tv_auth_store',
        lambda target, engine, primary, previous, require_key: TVAuthStore(
            target,
            hmac_key=primary,
            previous_hmac_keys=previous,
            require_hmac_key=require_key,
            engine=engine,
        ),
    )


def remote_store():
    return _get_or_init_store(
        'tv_remote_store',
        lambda target, engine, primary, previous, require_key: TVRemoteStore(
            target,
            hmac_key=primary,
            previous_hmac_keys=previous,
            require_hmac_key=require_key,
            engine=engine,
        ),
    )


def playback_lease_store():
    return _get_or_init_store(
        'tv_playback_lease_store',
        lambda target, engine, _p, _prev, _req: TVPlaybackLeaseStore(target, engine=engine),
    )


def user_lookup(uid):
    from blockchain_models import User, db
    return db.session.get(User, uid)


def version(user):
    from musicchain.security.session_security import get_user_session_version
    return get_user_session_version(user)


def bearer():
    header = request.headers.get('Authorization', '')
    return header[7:] if header.startswith('Bearer ') else ''


def _is_truthy(val) -> bool:
    return str(val or '').strip().lower() in ('1', 'true', 'yes', 'on')


def _is_falsy(val) -> bool:
    return str(val or '').strip().lower() in ('0', 'false', 'no', 'off')


def _is_pilot_restricted() -> bool:
    """Restrict I3TV+ routes to explicitly allowlisted pilot accounts unless GA is enabled.

    Any missing or invalid configuration fails closed (returns True) except under pytest TESTING.
    """
    ga_val = current_app.config.get('TV_GENERAL_AVAILABILITY')
    if ga_val is None:
        ga_val = os.environ.get('TV_GENERAL_AVAILABILITY')
    if _is_truthy(ga_val):
        return False
    explicit = current_app.config.get('TV_PILOT_RESTRICTED')
    if explicit is None:
        explicit = os.environ.get('TV_PILOT_RESTRICTED')
    if explicit is not None:
        if _is_truthy(explicit):
            return True
        if _is_falsy(explicit):
            return False
        # Invalid non-boolean configuration must fail closed.
        return True
    if current_app.config.get('TESTING'):
        return False
    return _runtime_env() in ('production', 'prod')


def _pilot_allowlists():
    raw_ids = current_app.config.get('TV_PILOT_ALLOWED_USER_IDS')
    if raw_ids is None:
        raw_ids = os.environ.get('TV_PILOT_ALLOWED_USER_IDS') or ''
    allowed_ids = set()
    invalid_ids = False
    items = raw_ids if isinstance(raw_ids, (list, tuple, set)) else str(raw_ids).split(',')
    for item in items:
        s = str(item).strip()
        if not s:
            continue
        if not s.isdigit() or int(s) <= 0:
            invalid_ids = True
            break
        allowed_ids.add(int(s))
    if invalid_ids:
        allowed_ids = set()

    raw_names = current_app.config.get('TV_PILOT_ALLOWED_USERNAMES')
    if raw_names is None:
        raw_names = os.environ.get('TV_PILOT_ALLOWED_USERNAMES') or ''
    if isinstance(raw_names, (list, tuple, set)):
        allowed_names = {str(x).strip().lower() for x in raw_names if str(x).strip()}
    else:
        allowed_names = {p.strip().lower() for p in str(raw_names).split(',') if p.strip()}
    return allowed_ids, allowed_names


def _pilot_account_allowed(user) -> bool:
    if not _is_pilot_restricted():
        return True
    if user is None:
        return False
    allowed_ids, allowed_names = _pilot_allowlists()
    if not allowed_ids and not allowed_names:
        return False
    uid = getattr(user, 'id', None)
    uname = str(getattr(user, 'username', '') or '').strip().lower()
    return (uid is not None and int(uid) in allowed_ids) or (bool(uname) and uname in allowed_names)


def _user_eligible(user):
    if (
        user is None
        or getattr(user, 'is_deleted', False)
        or not getattr(user, 'is_active', True)
        or not getattr(user, 'is_verified', True)
        or getattr(user, 'economic_node_state', '') == 'soft_disabled'
        or not _pilot_account_allowed(user)
    ):
        return False
    return True


_PILOT_ALLOWLIST_FEATURES = frozenset({
    'tv_plus_remote',
    'tv_plus_personalized_visuals',
    'tv_plus_cinema_mode',
    'tv_plus_smartclick',
})


def _pilot_features_enabled() -> bool:
    """Allow non-commercial remote and visualizer features strictly inside restricted pilot mode."""
    if not _is_pilot_restricted():
        return False
    raw = current_app.config.get('TV_PILOT_FEATURES_ENABLED')
    if raw is None:
        raw = os.environ.get('TV_PILOT_FEATURES_ENABLED')
    return _is_truthy(raw)


def _has_tv_feature_access(user, db_session, feature: str) -> bool:
    from economics.subscriptions import has_entitlement
    if user is None or not _user_eligible(user):
        return False
    if has_entitlement(db_session, int(user.id), feature):
        return True
    if _pilot_features_enabled() and feature in _PILOT_ALLOWLIST_FEATURES:
        return True
    return False


def tv_user(row=None):
    row = store().lookup(bearer()) if row is None else row
    user = user_lookup(row['user_id']) if row else None
    if not _user_eligible(user) or version(user) != row['session_version']:
        return None
    return user


def _validate_same_origin_request(*, require_browser_origin=False):
    """Enforce strict Origin/Referer/Sec-Fetch-Site consistency (rejects Origin: null & cross-site)."""
    allowed = {_public_origin()}
    if request.host:
        allowed.add(f'{request.scheme}://{request.host}')
    fetch_site = (request.headers.get('Sec-Fetch-Site') or '').strip().lower()
    if fetch_site and fetch_site not in ('same-origin', 'same-site', 'none'):
        return False
    origin = request.headers.get('Origin')
    if origin is not None:
        cleaned = origin.strip()
        if not cleaned or cleaned.lower() == 'null' or cleaned not in allowed:
            return False
    referer = request.headers.get('Referer')
    if referer:
        parsed = urlsplit(referer.strip())
        ref_origin = f'{parsed.scheme}://{parsed.netloc}' if parsed.scheme and parsed.netloc else ''
        if ref_origin not in allowed:
            return False
    if require_browser_origin and origin is None and not referer:
        return False
    return True


def _validate_csrf_if_enabled():
    """Validate Flask-WTF CSRF token; fail closed outside explicit TESTING disablement."""
    csrf_ext = current_app.extensions.get('csrf')
    csrf_enabled = current_app.config.get('WTF_CSRF_ENABLED', True)
    if not csrf_ext or not csrf_enabled:
        if current_app.config.get('TESTING') and not _is_strict_env():
            return True
        return False
    token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken')
    try:
        validate_csrf(token)
    except ValidationError:
        return False
    return True


_TV_BEARER_ONLY_PREFIXES = (
    '/api/tv/auth/start',
    '/api/tv/auth/poll',
    '/api/tv/auth/me',
    '/api/tv/auth/refresh',
    '/api/tv/auth/logout',
    '/api/tv/backend/',
    '/api/tv/media/',
    '/api/tv/entitlements',
    '/api/tv/remote/session',
    '/api/tv/remote/poll',
    '/api/tv/listening/',
    '/api/tv/interactions',
    '/api/tv/billing/verify',
)


def _is_tv_bearer_endpoint(path: str) -> bool:
    return any(path == p or path.startswith(p) for p in _TV_BEARER_ONLY_PREFIXES)


@tv_auth_bp.after_request
def api_headers(response):
    if request.path.startswith('/api/tv/'):
        # TV bearer requests omit cookies. Never cache tokens or leak session cookies.
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if getattr(g, '_tv_suppress_set_cookie', False) or _is_tv_bearer_endpoint(request.path):
            session.clear()
            session.modified = False
            response.headers.pop('Set-Cookie', None)
    return response


@tv_auth_bp.route('/api/tv/<path:unused>', methods=['OPTIONS'])
def preflight(unused):
    return '', 204


@tv_auth_bp.post('/api/tv/auth/start')
@csrf.exempt
def start():
    if not store().allow('start:' + (request.remote_addr or ''), 10):
        return jsonify(error='Too many attempts. Please wait a minute.'), 429
    body = request.get_json(silent=True) or {}
    method = body.get('method', 'tv')
    if method not in METHODS:
        return jsonify(error='Unknown sign-in method.'), 400
    device_name = body.get('device_name') or 'MusicChain TV'
    data = store().issue(method, device_name=device_name)
    base_origin = _public_origin()
    data['verification_uri'] = f'{base_origin}/tv/activate?' + urlencode({'code': data['user_code'], 'method': method})
    data['verification_uri_base'] = f'{base_origin}/tv/activate'
    return jsonify(data)


@tv_auth_bp.post('/api/tv/auth/poll')
@csrf.exempt
def poll():
    secret = bearer()
    if not secret:
        return jsonify(error='Device code required.'), 401
    tv_store = store()
    rate_rules = [(f'poll:{d}', 20, 60) for d in tv_store._candidate_digests(secret, 'poll-rate')]
    if not tv_store.allow_all(rate_rules):
        return jsonify(error='Slow down.'), 429
    result = tv_store.claim(secret, user_validator=lambda uid: _user_eligible(user_lookup(uid)))
    if result.get('status') == 'ineligible':
        return jsonify({'status': 'ineligible', 'error': 'account_ineligible'}), 403
    return jsonify(result)


@tv_auth_bp.get('/api/tv/auth/me')
def me():
    token = bearer()
    row = store().lookup(token) if token else None
    user = tv_user(row)
    if user is None:
        return jsonify(authenticated=False), 401
    return jsonify(
        authenticated=True,
        user={'id': user.id, 'username': user.username},
        device={'device_id': row.get('device_id'), 'device_name': row.get('device_name')},
    )


@tv_auth_bp.post('/api/tv/auth/refresh')
@csrf.exempt
def refresh_tv_token():
    token = bearer()
    row = store().lookup(token) if token else None
    user = tv_user(row)
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    if not store().allow(f"tv_refresh:{row.get('device_id') or user.id}", 12, window=60):
        return jsonify(error='rate_limited'), 429
    rotated = store().refresh_token(token)
    if rotated is None:
        return jsonify(authenticated=False, error='TV session expired.'), 401
    return jsonify(rotated)


@tv_auth_bp.post('/api/tv/auth/logout')
@csrf.exempt
def logout():
    # Revokes just this TV, its bound remote sessions, and its playback lease if held.
    token = bearer()
    revoked = store().revoke(token)
    if revoked and revoked.get('user_id') and revoked.get('device_id'):
        uid = int(revoked['user_id'])
        dev_id = revoked['device_id']
        remote_store().revoke_for_tv_device(uid, dev_id)
        try:
            holder = playback_lease_store().current_holder(uid)
            if holder and holder.get('tv_device_id') == dev_id:
                playback_lease_store().release(uid, holder['client_id'])
        except Exception:
            pass
    return jsonify(ok=True)


@tv_auth_bp.get('/api/tv/auth/request')
def inspect_tv_request():
    """Allow an already-authenticated mobile/web account to inspect a pending TV code before approving."""
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    if not store().allow_all([
        ('req_ip:' + (request.remote_addr or 'local'), 20, 60),
        ('req_user:' + str(user.id), 15, 60),
    ]):
        return jsonify(error='rate_limited'), 429
    code = (request.args.get('code') or '').upper().replace('-', '').replace(' ', '')
    if not re.fullmatch(r'[A-Z0-9]{8}', code):
        return jsonify(valid=False, error='invalid_code_format'), 400
    row = store().code(code)
    if not row:
        return jsonify(valid=False, error='code_expired_or_unknown'), 404
    now = store().clock()
    return jsonify(
        valid=True,
        code=f"{code[:4]}-{code[4:]}",
        device_id=row.get('device_id'),
        device_name=row.get('device_name') or 'MusicChain TV',
        method=row.get('method') or 'tv',
        expires_in=max(0, int(float(row['expires']) - now)),
    )


@tv_auth_bp.post('/api/tv/auth/approve')
@csrf.exempt
def approve_tv_request():
    """Approve a pending TV pairing code using the user's authenticated mobile/web session."""
    if not _validate_same_origin_request():
        return jsonify(error='origin_rejected'), 403
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _validate_csrf_if_enabled():
        return jsonify(error='csrf_validation_failed'), 400
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    if not store().allow_all([
        ('approve_ip:' + (request.remote_addr or 'local'), 12, 60),
        ('approve:' + str(user.id), 8, 60),
    ]):
        return jsonify(error='rate_limited'), 429
    body = request.get_json(silent=True) or {}
    code = (body.get('code') or '').upper().replace('-', '').replace(' ', '')
    if not re.fullmatch(r'[A-Z0-9]{8}', code):
        return jsonify(approved=False, error='invalid_code_format'), 400
    row = store().code(code)
    if not row:
        store().record_code_failure(code)
        return jsonify(approved=False, error='code_expired_or_unknown'), 404
    device_name = body.get('device_name')
    approved = store().approve(
        code,
        int(user.id),
        version(user),
        device_name=device_name if isinstance(device_name, str) and device_name.strip() else None,
    )
    if not approved:
        return jsonify(approved=False, error='code_expired_or_unknown'), 409
    return jsonify(
        approved=True,
        device_id=row.get('device_id'),
        device_name=(device_name.strip()[:64] if isinstance(device_name, str) and device_name.strip() else (row.get('device_name') or 'MusicChain TV')),
    )


@tv_auth_bp.get('/api/tv/devices')
def list_connected_devices():
    """Return authorized TV devices and active remote sessions owned by the current account."""
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    uid = int(user.id)
    return jsonify(
        authenticated=True,
        devices=store().list_devices(uid),
        remote_sessions=remote_store().list_sessions(uid),
    )


@tv_auth_bp.post('/api/tv/devices/<device_id>/revoke')
@csrf.exempt
def revoke_connected_device(device_id):
    """Server-authoritative per-device revocation cascading to bound remote sessions."""
    if not _validate_same_origin_request():
        return jsonify(error='origin_rejected'), 403
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    if not _validate_csrf_if_enabled():
        return jsonify(error='csrf_validation_failed'), 400
    uid = int(user.id)
    revoked_tv = store().revoke_device(uid, device_id)
    revoked_remote = remote_store().revoke_for_tv_device(uid, device_id)
    try:
        holder = playback_lease_store().current_holder(uid)
        if holder and holder.get('tv_device_id') == str(device_id):
            playback_lease_store().release(uid, holder['client_id'])
    except Exception:
        pass
    if not revoked_tv:
        return jsonify(ok=False, error='device_not_found'), 404
    return jsonify(ok=True, device_id=device_id, remote_sessions_revoked=revoked_remote)


def _enrich_catalogue_payload(path, payload):
    """Attach filesystem-verified media flags (has_video/has_audio/kind) across TV catalogue responses."""
    from musicchain.presentation.tv_media import describe_media

    root = upload_folder()
    if path == '/api/ki-index/library' and isinstance(payload, dict):
        changed = False
        ki_ids = []
        for item in payload.get('items', []):
            meta = item.get('meta')
            if isinstance(meta, dict) and meta.get('track_id') is not None:
                try:
                    ki_ids.append(int(meta['track_id']))
                except (TypeError, ValueError):
                    pass
        ki_by_id = {}
        if ki_ids:
            try:
                from blockchain_models import Track
                ki_rows = Track.query.filter(Track.id.in_(ki_ids)).all()
                ki_by_id = {int(t.id): t for t in ki_rows}
            except Exception:
                ki_by_id = {}
        for item in payload.get('items', []):
            meta = item.get('meta')
            if isinstance(meta, dict):
                tid_raw = meta.get('track_id')
                try:
                    track_obj = ki_by_id.get(int(tid_raw)) if tid_raw is not None else None
                except (TypeError, ValueError):
                    track_obj = None
                meta.update(describe_media(track_obj or SimpleNamespace(**meta), root))
                if track_obj is not None:
                    if not meta.get('track_image_filename') and getattr(track_obj, 'track_image_filename', None):
                        meta['track_image_filename'] = track_obj.track_image_filename
                    if not meta.get('background_image_filename') and getattr(track_obj, 'background_image_filename', None):
                        meta['background_image_filename'] = track_obj.background_image_filename
                changed = True
        return changed

    track_lists = []
    if isinstance(payload, dict):
        if isinstance(payload.get('tracks'), list):
            track_lists.append(payload['tracks'])
        if isinstance(payload.get('items'), list) and path in ('/api/recommendations', '/api/favourites'):
            track_lists.append(payload['items'])
    if not track_lists:
        return False

    ids = set()
    for tlist in track_lists:
        for entry in tlist:
            if isinstance(entry, dict) and entry.get('id') is not None:
                try:
                    ids.add(int(entry['id']))
                except (TypeError, ValueError):
                    pass
    if not ids:
        return False

    by_id = {}
    try:
        from blockchain_models import Track
        rows = Track.query.filter(Track.id.in_(list(ids))).all()
        by_id = {int(t.id): t for t in rows}
    except Exception:
        by_id = {}

    changed = False
    for tlist in track_lists:
        for entry in tlist:
            if not isinstance(entry, dict) or entry.get('id') is None:
                continue
            try:
                tid = int(entry['id'])
            except (TypeError, ValueError):
                continue
            track_obj = by_id.get(tid) or SimpleNamespace(**entry)
            info = describe_media(track_obj, root)
            entry['has_video'] = info['has_video']
            entry['has_audio'] = info['has_audio']
            entry['media_kind'] = info['kind']
            if info.get('waveform_filename'):
                entry['waveform_filename'] = info['waveform_filename']
            if not entry.get('track_image_filename'):
                img_name = getattr(track_obj, 'track_image_filename', None)
                if img_name and isinstance(img_name, str):
                    entry['track_image_filename'] = img_name
            if not entry.get('background_image_filename'):
                bg_name = getattr(track_obj, 'background_image_filename', None)
                if bg_name and isinstance(bg_name, str):
                    entry['background_image_filename'] = bg_name
            changed = True
    return changed


@tv_auth_bp.get('/api/tv/backend/<path:target>')
def backend(target):
    path = '/' + target
    if not READ_PATH.fullmatch(path):
        return jsonify(error='This endpoint is not available on TV.'), 403
    user = tv_user()
    # Search/catalogue remains available signed out ONLY after pilot restriction is lifted.
    if user is None and (_is_pilot_restricted() or path not in ('/api/search', '/api/ki-index/library')):
        return jsonify(authenticated=False, error='Please sign in.'), 401
    if user is not None:
        from musicchain.security.session_security import bind_session_identity
        login_user(user, remember=False)
        bind_session_identity(user)
        session.modified = False
        g._tv_suppress_set_cookie = True
    elif current_user.is_authenticated:
        # Browser cookies must not authenticate the TV API.
        return jsonify(error='TV token required.'), 401
    try:
        endpoint, values = current_app.url_map.bind_to_environ(request.environ).match(path, method='GET')
    except Exception:
        return jsonify(error='Endpoint unavailable.'), 404
    response = current_app.make_response(current_app.view_functions[endpoint](**values))
    if path.startswith('/api/media/ticket/') and response.status_code == 200 and response.is_json:
        data = response.get_json()
        row = store().lookup(bearer())
        if row is None or not data.get('ticket'):
            return jsonify(error='Unable to authorize TV playback.'), 401
        track_id = int(path.rsplit('/', 1)[1])
        media = track_media(track_id)
        if not media or media['kind'] == 'unavailable':
            return jsonify(error='No playable media file exists for this track.'), 404
        signer_inst = media_signer()
        base_claims = {
            'track_id': track_id,
            'access_hash': row['access_hash'],
            'ticket': data['ticket'],
        }
        ticket = signer_inst.dumps({**base_claims, 'kind': media['kind']})
        url = f'/api/tv/media/{ticket}/{track_id}'
        audio_url = (
            url if media['kind'] == 'audio'
            else (f"/api/tv/media/{signer_inst.dumps({**base_claims, 'kind': 'audio'})}/{track_id}" if media.get('has_audio') else None)
        )
        video_url = (
            url if media['kind'] == 'video'
            else (f"/api/tv/media/{signer_inst.dumps({**base_claims, 'kind': 'video'})}/{track_id}" if media.get('has_video') else None)
        )
        data.update(
            stream_url=url,
            audio_stream_url=audio_url,
            video_stream_url=video_url,
            has_audio=bool(media.get('has_audio')),
            has_video=bool(media.get('has_video')),
            ticket=ticket,
            expires_in=180,
            kind=media['kind'],
            waveform_url=url + '?waveform=1' if media.get('waveform_filename') else None,
            spectrum_url=url + '?spectrum=1' if (media.get('has_audio') or media.get('has_video')) else None,
        )
        response.set_data(current_app.json.dumps(data))
    if response.is_json:
        payload = response.get_json()
        mutated = _enrich_catalogue_payload(path, payload)
        if isinstance(payload, dict) and 'session_cookie' in payload:
            payload.pop('session_cookie', None)
            mutated = True
        if mutated:
            response.set_data(current_app.json.dumps(payload))
    return response


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='tv-activation-return-v1')


@tv_auth_bp.before_app_request
def resume_activation():
    if request.path not in ('/', '/dashboard', '/index') or not current_user.is_authenticated:
        return None
    value = request.cookies.get('tv_activation_return')
    if not value:
        return None
    try:
        code = signer().loads(value, max_age=600)
    except BadSignature:
        return None
    if store().code(code):
        return redirect('/tv/activate?' + urlencode({'code': code}))
    return None


@tv_auth_bp.route('/tv/activate', methods=['GET', 'POST'])
@csrf.exempt
def activate():
    if request.method == 'POST' and not _validate_same_origin_request():
        return 'Origin check failed.', 403
    if not store().allow('activate_view:' + (request.remote_addr or 'local'), 30, 60):
        return 'Too many attempts. Please wait a minute.', 429
    code = (request.values.get('code') or '').upper().replace('-', '').replace(' ', '')
    row = store().code(code) if code else None
    error = None
    approved = False
    if request.method == 'POST':
        try:
            validate_csrf(request.form.get('csrf_token'))
        except ValidationError:
            return 'This page expired. Reload it and try again.', 400
        if not _validate_same_origin_request(require_browser_origin=_is_strict_env()):
            return 'Origin check failed.', 403
        if not current_user.is_authenticated:
            return redirect('/tv/activate?' + urlencode({'code': code}))
        if not _user_eligible(current_user):
            return 'Account not eligible for TV authorization.', 403
        if not store().allow_all([
            ('approve_ip:' + (request.remote_addr or 'local'), 12, 60),
            ('approve:' + str(current_user.id), 8, 60),
        ]):
            return 'Too many attempts. Please wait a minute.', 429
        if row:
            approved = store().approve(code, int(current_user.id), version(current_user))
        else:
            store().record_code_failure(code)
        if not approved:
            error = 'This code expired or was already used. Request a new code on your TV.'
    elif code and not row:
        store().record_code_failure(code)
        error = 'This code expired or was already used. Request a new code on your TV.'
    method = request.args.get('method') or (row['method'] if row else 'tv')
    response = current_app.make_response(render_template(
        'tv_activate.html',
        code=code,
        method=method,
        valid=bool(row),
        approved=approved,
        error=error,
        csrf_token_value=generate_csrf(),
    ))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    if row and not approved:
        response.set_cookie('tv_activation_return', signer().dumps(code), max_age=600, secure=True, httponly=True, samesite='Lax')
    if approved:
        response.delete_cookie('tv_activation_return', secure=True, httponly=True, samesite='Lax')
    return response


@tv_auth_bp.get('/app/tv', strict_slashes=False)
def tv_app_page():
    return render_template('tv_app.html')


@tv_auth_bp.get('/app/tv/download')
def tv_app_download():
    return send_from_directory(
        Path(current_app.root_path) / 'static' / 'downloads',
        'MusicChain-iThree-TV.wgt',
        as_attachment=True,
        download_name='MusicChain-iThree-TV.wgt',
        mimetype='application/octet-stream',
    )


def media_signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='tv-media-v1')


@tv_auth_bp.get('/api/tv/media/<ticket>/<int:track_id>')
def media_stream(ticket, track_id):
    # The HTML audio/video element cannot attach the TV's Authorization header.
    # This short-lived, track-specific capability rechecks the approved TV
    # session and delegates to MediaShield's original validation/Range handler.
    try:
        claims = media_signer().loads(ticket, max_age=180)
        if claims['track_id'] != track_id:
            raise ValueError('track mismatch')
        row = store().lookup_hash(claims['access_hash'])
        if row is None:
            return jsonify(error='TV session expired. Please sign in.'), 401
        user = tv_user(row)
        if user is None:
            return jsonify(error='TV session expired. Please sign in.'), 401
    except (BadSignature, ValueError, KeyError, TypeError):
        return jsonify(error='Stream link expired. Select Play to retry.'), 403
    from musicchain.security.session_security import bind_session_identity
    login_user(user, remember=False)
    bind_session_identity(user)
    session.modified = False
    g._tv_suppress_set_cookie = True

    if request.args.get('waveform') == '1':
        media = track_media(track_id)
        if not media or not media.get('waveform_filename'):
            return '', 404
        return send_from_directory(upload_folder(), media['waveform_filename'], conditional=True)

    if request.args.get('spectrum') == '1':
        payload = track_spectrum_payload(track_id)
        if not payload:
            return '', 404
        resp = current_app.make_response(current_app.json.dumps(payload))
        resp.mimetype = 'application/json'
        resp.headers['Cache-Control'] = 'private, max-age=3600'
        return resp

    path = f"/stream/media/{claims['ticket']}/{track_id}"
    try:
        endpoint, values = current_app.url_map.bind_to_environ(request.environ).match(path, method='GET')
    except Exception:
        return jsonify(error='Stream unavailable.'), 404
    return current_app.view_functions[endpoint](**values, media_kind=claims.get('kind', 'audio'))


def upload_folder():
    folder = Path(current_app.config.get('UPLOAD_FOLDER') or 'static/uploads')
    return folder if folder.is_absolute() else Path(current_app.root_path) / folder


def track_media(track_id):
    from blockchain_models import Track
    from musicchain.growth.service import user_can_play_track
    from musicchain.presentation.tv_media import describe_media
    track = Track.query.get(track_id)
    if track is None or getattr(track, 'is_deleted', False):
        return None
    if not user_can_play_track(track, current_user):
        return None
    return describe_media(track, upload_folder())


def track_spectrum_payload(track_id):
    from blockchain_models import Track
    from musicchain.growth.service import user_can_play_track
    from musicchain.presentation.tv_spectrum import (
        get_or_build_track_spectrum,
        resolve_track_media_path,
    )
    track = Track.query.get(track_id)
    if track is None or getattr(track, 'is_deleted', False):
        return None
    if not user_can_play_track(track, current_user):
        return None
    instance_dir = getattr(current_app, 'instance_path', None)
    media_path = resolve_track_media_path(track, upload_folder(), instance_dir)
    if not media_path:
        return None
    return get_or_build_track_spectrum(track_id, media_path, instance_dir)


def _tv_or_web_user():
    """Return authenticated account user ONLY (never promote a TV bearer token to phone controller)."""
    if current_user.is_authenticated:
        return current_user._get_current_object() if hasattr(current_user, '_get_current_object') else current_user
    return None


@tv_auth_bp.get('/api/tv/entitlements')
def tv_entitlements():
    user = tv_user()
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    from extensions import db
    from economics.subscriptions import SUBSCRIPTION_PLANS, entitlement_snapshot, get_i3tv_premium_policy_snapshot
    from musicchain.core.tv_blockchain_bridge import tv_interaction_bridge_enabled, tv_playtime_rewards_enabled

    snap = entitlement_snapshot(db.session, int(user.id))
    pilot_active = _pilot_features_enabled() and _user_eligible(user)
    if pilot_active:
        features = dict(snap.get('features') or {})
        for feat in _PILOT_ALLOWLIST_FEATURES:
            features[feat] = True
        snap['features'] = features
    snap['pilot_features_enabled'] = bool(pilot_active)
    snap['listening_bridge_enabled'] = bool(tv_playtime_rewards_enabled() and _user_eligible(user))
    snap['interaction_bridge_enabled'] = bool(tv_interaction_bridge_enabled() and _user_eligible(user))
    snap['supported_interactions'] = ['like', 'boost', 'follow', 'comment']
    snap['unsupported_interactions'] = ['download']
    plan = SUBSCRIPTION_PLANS['ithree_tv_plus']
    policy = get_i3tv_premium_policy_snapshot(user=user, db_session=db.session)
    snap['commercial_activation'] = bool(plan.commercially_active and policy['commercial_activation'])
    snap['proposed_benefits_inactive'] = bool(policy['proposed_benefits_inactive'])
    snap['premium_policy'] = policy
    snap['plan_preview'] = {
        'plan_id': plan.plan_id,
        'price_minor': plan.price_minor,
        'currency': plan.currency,
        'xp_bonus_bps': plan.xp_bonus_bps,
        'commercially_active': bool(plan.commercially_active),
    }
    return jsonify(snap)


@tv_auth_bp.post('/api/tv/remote/session')
@csrf.exempt
def tv_remote_session():
    row = store().lookup(bearer())
    user = tv_user(row)
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    from extensions import db
    if not _has_tv_feature_access(user, db.session, 'tv_plus_remote'):
        return jsonify(error='entitlement_required', feature='tv_plus_remote'), 403
    if not store().allow(f'remote_create:{user.id}', 10):
        return jsonify(error='rate_limited'), 429
    return jsonify(remote_store().create_session(int(user.id), tv_device_id=(row.get('device_id') if row else None))), 201


@tv_auth_bp.post('/api/tv/remote/pair')
@csrf.exempt
def tv_remote_pair():
    if not _validate_same_origin_request():
        return jsonify(error='origin_rejected'), 403
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    if not _validate_csrf_if_enabled():
        return jsonify(error='csrf_validation_failed'), 400
    if not store().allow_all([
        ('remote_pair_ip:' + (request.remote_addr or 'local'), 12, 60),
        ('remote_pair:' + str(user.id), 10, 60),
    ]):
        return jsonify(error='rate_limited'), 429
    from extensions import db
    if not _has_tv_feature_access(user, db.session, 'tv_plus_remote'):
        return jsonify(error='entitlement_required', feature='tv_plus_remote'), 403
    body = request.get_json(silent=True) or {}
    try:
        data = remote_store().pair(int(user.id), body.get('pairing_value') or body.get('code') or '')
        return jsonify(data)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@tv_auth_bp.post('/api/tv/remote/command')
@csrf.exempt
def tv_remote_command():
    if not _validate_same_origin_request():
        return jsonify(error='origin_rejected'), 403
    user = _tv_or_web_user()
    if user is None:
        return jsonify(authenticated=False, error='authentication_required'), 401
    if not _user_eligible(user):
        return jsonify(error='account_ineligible'), 403
    if not _validate_csrf_if_enabled():
        return jsonify(error='csrf_validation_failed'), 400
    from extensions import db
    from musicchain.security.tv_device_auth import SMART_REMOTE_COMMANDS
    if not _has_tv_feature_access(user, db.session, 'tv_plus_remote'):
        return jsonify(error='entitlement_required', feature='tv_plus_remote'), 403
    body = request.get_json(silent=True) or {}
    cmd_type = (body.get('command') or {}).get('type') if isinstance(body.get('command'), dict) else None
    if cmd_type in SMART_REMOTE_COMMANDS and not _has_tv_feature_access(user, db.session, 'tv_plus_smartclick'):
        return jsonify(error='entitlement_required', feature='tv_plus_smartclick'), 403
    feature = {'visualizer': 'tv_plus_personalized_visuals', 'cinema': 'tv_plus_cinema_mode'}.get(cmd_type)
    if feature and not _has_tv_feature_access(user, db.session, feature):
        return jsonify(error='entitlement_required', feature=feature), 403
    controller_token = body.get('controller_token') or bearer()
    if not controller_token:
        return jsonify(error='controller_token_required'), 401
    try:
        if cmd_type == 'status' and body.get('read_only') is True:
            return jsonify(ok=True, status=remote_store().controller_status(int(user.id), controller_token))
        if cmd_type == 'interact':
            from musicchain.core.tv_blockchain_bridge import (
                execute_tv_interaction_action,
                tv_interaction_bridge_enabled,
            )
            if not tv_interaction_bridge_enabled():
                return jsonify(ok=False, error='tv_interactions_disabled', message='TV interaction mutations are disabled.'), 403
            result = remote_store().enqueue_command(int(user.id), controller_token, body)
            cmd_obj = body.get('command') or {}
            sess_id = result.get('session_id') or 'remote'
            idem = str(cmd_obj.get('idempotencyKey') or f"remote:{sess_id}:{result.get('id')}").strip()
            inter_data, inter_status = execute_tv_interaction_action(
                user,
                {
                    'action': cmd_obj.get('action'),
                    'track_id': cmd_obj.get('trackId'),
                    'text': cmd_obj.get('text', ''),
                    'idempotency_key': idem,
                },
                source='phone_remote',
            )
            if inter_status >= 400 or not inter_data.get('ok'):
                return jsonify({**result, 'ok': False, 'executed': False, 'error': inter_data.get('error', 'interaction_failed'), 'interaction': inter_data}), inter_status
            return jsonify({**result, 'executed': True, 'interaction': inter_data}), 200
        result = remote_store().enqueue_command(int(user.id), controller_token, body)
        return jsonify(result)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@tv_auth_bp.post('/api/tv/remote/poll')
@csrf.exempt
def tv_remote_poll():
    user = tv_user()
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    from extensions import db
    if not _has_tv_feature_access(user, db.session, 'tv_plus_remote'):
        return jsonify(error='entitlement_required', feature='tv_plus_remote'), 403
    body = request.get_json(silent=True) or {}
    session_id = body.get('session_id') or ''
    tv_secret = body.get('tv_secret') or request.headers.get('X-TV-Remote-Secret', '')
    try:
        commands = remote_store().poll_commands(int(user.id), session_id, tv_secret, status=body.get('status'))
        return jsonify(commands=commands)
    except ValueError as exc:
        return jsonify(error=str(exc)), 403


@tv_auth_bp.post('/api/tv/remote/revoke')
@csrf.exempt
def tv_remote_revoke():
    if not _validate_same_origin_request():
        return jsonify(error='origin_rejected'), 403
    tv_tok = bearer()
    if tv_tok and not request.cookies:
        user = tv_user()
        if user is None:
            return jsonify(authenticated=False, error='authentication_required'), 401
    else:
        user = _tv_or_web_user()
        if user is None:
            return jsonify(authenticated=False, error='authentication_required'), 401
        if not _user_eligible(user):
            return jsonify(error='account_ineligible'), 403
        if not _validate_csrf_if_enabled():
            return jsonify(error='csrf_validation_failed'), 400
    body = request.get_json(silent=True) or {}
    revoked = remote_store().revoke(int(user.id), body.get('session_id') or '')
    return jsonify(ok=revoked)


@tv_auth_bp.post('/api/tv/billing/verify')
@csrf.exempt
def tv_billing_verify():
    """Fail-closed Samsung TV Checkout receipt verification endpoint."""
    user = tv_user()
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    body = request.get_json(silent=True) or {}
    from economics.subscriptions import SUBSCRIPTION_PLANS, activate_subscription, verify_samsung_checkout_receipt
    plan = SUBSCRIPTION_PLANS['ithree_tv_plus']
    verification = verify_samsung_checkout_receipt(
        app_id=body.get('app_id', ''),
        purchase_id=body.get('purchase_id', ''),
        invoice_id=body.get('invoice_id', ''),
        product_id=body.get('product_id', ''),
        signature=body.get('signature', ''),
    )
    if not verification.get('verified'):
        return jsonify(verified=False, reason=verification.get('reason', 'rejected')), 403
    if not plan.commercially_active:
        return jsonify(verified=True, activated=False, reason='commercial_activation_disabled'), 403
    from extensions import db
    sub = activate_subscription(
        db.session,
        user_id=int(user.id),
        plan_id='ithree_tv_plus',
        platform='tizen_tv',
        provider='samsung_checkout',
        external_subscription_id=str(body.get('purchase_id')),
        actor='samsung_checkout',
    )
    db.session.commit()
    return jsonify(verified=True, activated=True, subscription=sub.to_dict())


@tv_auth_bp.post('/api/tv/listening/playback-lease')
@csrf.exempt
def tv_listening_playback_lease():
    """Acquire, heartbeat, or release the exclusive playback lease for the TV device."""
    row = store().lookup(bearer())
    user = tv_user(row)
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    if not _user_eligible(user):
        return jsonify(ok=False, error='account_ineligible'), 403
    if not store().allow(f"tv_lease:{row.get('device_id') or user.id}", 90, window=60):
        return jsonify(ok=False, error='rate_limited'), 429
    from musicchain.core.tv_blockchain_bridge import execute_tv_playback_lease

    payload, status = execute_tv_playback_lease(
        user,
        row,
        playback_lease_store(),
        request.get_json(silent=True) or {},
    )
    return jsonify(payload), status


@tv_auth_bp.post('/api/tv/listening/playtime')
@csrf.exempt
def tv_listening_playtime():
    """Commit qualified TV listening seconds through the canonical I3lockchain engine."""
    row = store().lookup(bearer())
    user = tv_user(row)
    if user is None:
        return jsonify(authenticated=False, committed=False, error='TV token required.'), 401
    if not _user_eligible(user):
        return jsonify(committed=False, error='account_ineligible'), 403
    if not store().allow(f"tv_playtime:{row.get('device_id') or user.id}", 90, window=60):
        return jsonify(committed=False, error='rate_limited'), 429
    from musicchain.core.tv_blockchain_bridge import execute_tv_playtime_commit

    payload, status = execute_tv_playtime_commit(
        user,
        row,
        playback_lease_store(),
        request.get_json(silent=True) or {},
    )
    return jsonify(payload), status


@tv_auth_bp.post('/api/tv/interactions')
@csrf.exempt
def tv_interactions_commit():
    """Execute one narrowly scoped canonical TIA interaction for an eligible TV device."""
    row = store().lookup(bearer())
    user = tv_user(row)
    if user is None:
        return jsonify(ok=False, authenticated=False, error='TV token required.'), 401
    if not _user_eligible(user):
        return jsonify(ok=False, error='account_ineligible'), 403
    if not store().allow_all([
        (f"tv_interact_dev:{row.get('device_id') or user.id}", 30, 60),
        (f"tv_interact_usr:{user.id}", 30, 60),
    ]):
        return jsonify(ok=False, error='rate_limited'), 429
    from musicchain.core.tv_blockchain_bridge import execute_tv_interaction_action

    payload, status = execute_tv_interaction_action(
        user,
        request.get_json(silent=True) or {},
        source='tv',
    )
    return jsonify(payload), status
