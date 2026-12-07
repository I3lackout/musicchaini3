"""Expiring, single-claim TV authorizations, device-bound remote pairing & playback leases.

Only keyed token hashes (HMAC-SHA256) are persisted; plaintext tokens and secrets
are returned once to callers and never stored. Supports both SQLite (WAL + FULL sync
for standalone/unit tests) and MariaDB/MySQL (pooled SQLAlchemy + InnoDB row locks
with ``SELECT ... FOR UPDATE`` and deadlock retries for multi-worker production).
"""
from contextlib import contextmanager
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time

import sqlalchemy as sa
from sqlalchemy.exc import OperationalError as SAOperationalError

_UNAMBIGUOUS_CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
_MAX_PENDING_CODE_ATTEMPTS = 10
_MAX_REMOTE_PAIR_ATTEMPTS = 5
_TV_ACCESS_TTL_S = 30 * 86400
_TV_INACTIVITY_TTL_S = 7 * 86400
_REMOTE_SESSION_TTL_S = 3600
_REMOTE_PAIR_TTL_S = 300
_REMOTE_INACTIVITY_TTL_S = 1800
_DEFAULT_LEASE_TTL_S = 120
_MARIADB_DEADLOCK_CODES = frozenset({1205, 1213})

_QMARK_OR_LITERAL_RE = re.compile(r"'[^']*(?:''[^']*)*'|\?")
_MARIADB_ENGINE_LOCK = threading.Lock()
_MARIADB_ENGINES: dict[str, sa.Engine] = {}


def _sanitize_device_name(raw_name):
    cleaned = re.sub(r'[\x00-\x1f\x7f<>]+', ' ', str(raw_name or '')).strip()
    return cleaned[:64] if cleaned else 'MusicChain TV'


def is_mariadb_target(target) -> bool:
    """Return True if *target* is a MariaDB/MySQL URL or SQLAlchemy Engine."""
    if hasattr(target, 'begin') and hasattr(target, 'dialect'):
        return getattr(target.dialect, 'name', '') in ('mysql', 'mariadb')
    text = str(target or '').strip().lower()
    return text.startswith(('mysql://', 'mysql+pymysql://', 'mariadb://', 'mariadb+pymysql://'))


def normalize_mariadb_url(raw_url: str) -> str:
    """Normalize mysql:// or mariadb:// connection strings to mysql+pymysql://."""
    text = str(raw_url or '').strip()
    lower = text.lower()
    if lower.startswith('mariadb+pymysql://'):
        return 'mysql+pymysql://' + text[len('mariadb+pymysql://'):]
    if lower.startswith('mariadb://'):
        return 'mysql+pymysql://' + text[len('mariadb://'):]
    if lower.startswith('mysql://'):
        return 'mysql+pymysql://' + text[len('mysql://'):]
    return text


def _get_mariadb_engine(url: str) -> sa.Engine:
    norm = normalize_mariadb_url(url)
    with _MARIADB_ENGINE_LOCK:
        engine = _MARIADB_ENGINES.get(norm)
        if engine is None:
            engine = sa.create_engine(
                norm,
                pool_pre_ping=True,
                pool_recycle=280,
                pool_size=10,
                max_overflow=20,
                isolation_level='READ COMMITTED',
                future=True,
            )
            _MARIADB_ENGINES[norm] = engine
        return engine


def _compile_qmark_sql(sql: str, params) -> tuple[str, dict]:
    """Translate ``?`` DBAPI placeholders outside SQL string literals into named binds."""
    if not params:
        return sql, {}
    idx = 0
    bind: dict[str, object] = {}

    def _replace(match):
        nonlocal idx
        token = match.group(0)
        if token != '?':
            return token
        if idx >= len(params):
            raise ValueError(f'Not enough SQL bind parameters for query: {sql}')
        key = f'p{idx}'
        bind[key] = params[idx]
        idx += 1
        return f':{key}'

    compiled = _QMARK_OR_LITERAL_RE.sub(_replace, sql)
    if idx != len(params):
        raise ValueError(f'Too many SQL bind parameters ({len(params)} vs {idx}) for query: {sql}')
    return compiled, bind


def _is_deadlock_error(exc: Exception) -> bool:
    orig = getattr(exc, 'orig', exc)
    args = getattr(orig, 'args', ()) or ()
    code = args[0] if args and isinstance(args[0], int) else None
    if code in _MARIADB_DEADLOCK_CODES:
        return True
    msg = str(orig).lower()
    return 'deadlock found' in msg or 'lock wait timeout' in msg


class _SAResultProxy:
    """Provide sqlite3-compatible ``fetchone`` / ``fetchall`` / ``rowcount`` over SQLAlchemy results."""

    def __init__(self, result):
        self._result = result
        self.rowcount = result.rowcount if result.rowcount is not None else 0

    def fetchone(self):
        if not self._result.returns_rows:
            return None
        row = self._result.mappings().fetchone()
        return dict(row) if row is not None else None

    def fetchall(self):
        if not self._result.returns_rows:
            return []
        return [dict(r) for r in self._result.mappings().fetchall()]


class _MariaConnProxy:
    """Minimal sqlite3-like execute/executescript adapter over a SQLAlchemy transaction."""

    def __init__(self, sa_conn):
        self._conn = sa_conn

    def execute(self, sql: str, params=()):
        stripped = sql.strip().upper()
        if stripped in ('BEGIN', 'BEGIN IMMEDIATE', 'BEGIN EXCLUSIVE'):
            return _SAResultProxy(self._conn.execute(sa.text('SELECT 1')))
        if stripped.startswith('PRAGMA '):
            return _SAResultProxy(self._conn.execute(sa.text('SELECT 1')))
        compiled, bind = _compile_qmark_sql(sql, params)
        res = self._conn.execute(sa.text(compiled), bind)
        return _SAResultProxy(res)

    def executescript(self, script: str):
        # Split on ';' outside single-quoted string literals.
        statements = []
        buf = []
        in_str = False
        i = 0
        while i < len(script):
            ch = script[i]
            if ch == "'":
                buf.append(ch)
                if in_str and i + 1 < len(script) and script[i + 1] == "'":
                    buf.append("'")
                    i += 1
                else:
                    in_str = not in_str
            elif ch == ';' and not in_str:
                stmt = ''.join(buf).strip()
                if stmt:
                    statements.append(stmt)
                buf = []
            else:
                buf.append(ch)
            i += 1
        tail = ''.join(buf).strip()
        if tail:
            statements.append(tail)
        for stmt in statements:
            self._conn.execute(sa.text(stmt))


class _DualStoreMixin:
    """Shared SQLite (WAL) / MariaDB (InnoDB FOR UPDATE) backend & rotatable HMAC digests."""

    def _init_store(
        self,
        path_or_uri,
        clock,
        hmac_key=None,
        previous_hmac_keys=(),
        *,
        require_hmac_key=False,
        allow_legacy_unkeyed=False,
        engine=None,
    ):
        if require_hmac_key and (not hmac_key or len(str(hmac_key)) < 16):
            raise ValueError('tv_auth_hmac_key_required')
        self.clock = clock
        self._hmac_key = str(hmac_key).encode('utf-8') if hmac_key else None
        primary_str = str(hmac_key) if hmac_key else ''
        seen_prev = {primary_str} if primary_str else set()
        dedup_prev = []
        for k in (previous_hmac_keys or ()):
            ks = str(k or '').strip()
            if ks and ks not in seen_prev:
                seen_prev.add(ks)
                dedup_prev.append(ks.encode('utf-8'))
        self._previous_keys = tuple(dedup_prev)
        self._allow_legacy = bool(allow_legacy_unkeyed)

        if engine is not None:
            self.backend = 'mariadb' if getattr(engine.dialect, 'name', '') in ('mysql', 'mariadb') else 'sqlite'
            self._engine = engine
            self.path = str(engine.url)
            self._sqlite_path = None
            return

        if is_mariadb_target(path_or_uri):
            if hasattr(path_or_uri, 'begin') and hasattr(path_or_uri, 'dialect'):
                self._engine = path_or_uri
                self.path = str(path_or_uri.url)
            else:
                norm = normalize_mariadb_url(str(path_or_uri))
                self._engine = _get_mariadb_engine(norm)
                self.path = norm
            self.backend = 'mariadb'
            self._sqlite_path = None
            return

        self.backend = 'sqlite'
        self._engine = None
        self.path = str(path_or_uri)
        self._sqlite_path = self.path
        if self.path != ':memory:':
            Path(self.path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
            os.close(fd)
        with self.connect() as conn:
            if self.path != ':memory:':
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA synchronous=FULL')
            conn.execute('PRAGMA foreign_keys=ON')

    @contextmanager
    def connect(self):
        if self.backend == 'mariadb':
            with self._engine.begin() as sa_conn:
                yield _MariaConnProxy(sa_conn)
            return
        conn = sqlite3.connect(self._sqlite_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA busy_timeout=5000')
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _begin_write(self, conn):
        if self.backend == 'sqlite':
            conn.execute('BEGIN IMMEDIATE')

    def _for_update(self, sql: str) -> str:
        if self.backend == 'mariadb':
            return f'{sql} FOR UPDATE'
        return sql

    def _run_write(self, fn):
        """Run a transactional write unit, retrying transient MariaDB deadlocks."""
        attempts = 5 if self.backend == 'mariadb' else 1
        for attempt in range(attempts):
            try:
                return fn()
            except SAOperationalError as exc:
                if self.backend == 'mariadb' and attempt < attempts - 1 and _is_deadlock_error(exc):
                    time.sleep(0.01 * (attempt + 1))
                    continue
                raise

    @staticmethod
    def digest(token):
        return hashlib.sha256(str(token).encode()).hexdigest()

    @staticmethod
    def _sign_with(key_bytes, token, purpose):
        return hmac.new(key_bytes, f'{purpose}:{token}'.encode('utf-8'), hashlib.sha256).hexdigest()

    def _keyed_digest(self, token, purpose='token'):
        if self._hmac_key:
            return self._sign_with(self._hmac_key, token, purpose)
        return self.digest(token)

    def _candidate_digests(self, token, purpose='token'):
        out = []
        if self._hmac_key:
            out.append(self._sign_with(self._hmac_key, token, purpose))
            for prev in self._previous_keys:
                d = self._sign_with(prev, token, purpose)
                if d not in out:
                    out.append(d)
            if self._allow_legacy:
                leg = self.digest(token)
                if leg not in out:
                    out.append(leg)
        else:
            out.append(self.digest(token))
        return tuple(out)


class TVAuthStore(_DualStoreMixin):
    def __init__(
        self,
        path,
        clock=time.time,
        hmac_key=None,
        previous_hmac_keys=(),
        *,
        require_hmac_key=False,
        allow_legacy_unkeyed=False,
        engine=None,
    ):
        self._init_store(
            path,
            clock,
            hmac_key=hmac_key,
            previous_hmac_keys=previous_hmac_keys,
            require_hmac_key=require_hmac_key,
            allow_legacy_unkeyed=allow_legacy_unkeyed,
            engine=engine,
        )
        with self.connect() as conn:
            if self.backend == 'mariadb':
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_devices (
                        device_hash VARCHAR(128) PRIMARY KEY,
                        device_id VARCHAR(64) NULL UNIQUE,
                        device_name VARCHAR(64) NOT NULL DEFAULT 'MusicChain TV',
                        code VARCHAR(16) NOT NULL UNIQUE,
                        code_hash VARCHAR(128) NULL,
                        method VARCHAR(32) NOT NULL,
                        expires DOUBLE NOT NULL,
                        state VARCHAR(16) NOT NULL DEFAULT 'pending',
                        user_id BIGINT NULL,
                        session_version INTEGER NULL,
                        access_hash VARCHAR(128) NULL UNIQUE,
                        access_expires DOUBLE NULL,
                        created_at DOUBLE NULL,
                        approved_at DOUBLE NULL,
                        last_used_at DOUBLE NULL,
                        inactivity_expires DOUBLE NULL,
                        code_attempts INTEGER NOT NULL DEFAULT 0,
                        INDEX ix_tv_devices_user_state (user_id, state),
                        INDEX ix_tv_devices_code_hash (code_hash)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                    CREATE TABLE IF NOT EXISTS tv_rate (
                        bucket VARCHAR(191) PRIMARY KEY,
                        started DOUBLE NOT NULL,
                        count INTEGER NOT NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                ''')
            else:
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_devices (
                        device_hash TEXT PRIMARY KEY,
                        code TEXT UNIQUE NOT NULL,
                        method TEXT NOT NULL,
                        expires REAL NOT NULL,
                        state TEXT NOT NULL DEFAULT 'pending',
                        user_id INTEGER,
                        session_version INTEGER,
                        access_hash TEXT UNIQUE,
                        access_expires REAL
                    );
                    CREATE TABLE IF NOT EXISTS tv_rate (
                        bucket TEXT PRIMARY KEY,
                        started REAL NOT NULL,
                        count INTEGER NOT NULL
                    );
                ''')
                self._ensure_sqlite_columns(conn)

    @staticmethod
    def _ensure_sqlite_columns(conn):
        existing = {row['name'] for row in conn.execute('PRAGMA table_info(tv_devices)').fetchall()}
        migrations = (
            ('device_id', 'TEXT'),
            ('device_name', "TEXT NOT NULL DEFAULT 'MusicChain TV'"),
            ('code_hash', 'TEXT'),
            ('created_at', 'REAL'),
            ('approved_at', 'REAL'),
            ('last_used_at', 'REAL'),
            ('inactivity_expires', 'REAL'),
            ('code_attempts', 'INTEGER NOT NULL DEFAULT 0'),
        )
        for col, ddl in migrations:
            if col not in existing:
                conn.execute(f'ALTER TABLE tv_devices ADD COLUMN {col} {ddl}')
        conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS ix_tv_devices_device_id ON tv_devices(device_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS ix_tv_devices_user_state ON tv_devices(user_id, state)')
        conn.execute('CREATE INDEX IF NOT EXISTS ix_tv_devices_code_hash ON tv_devices(code_hash)')

    def _upsert_rate(self, conn, bucket: str, started: float):
        if self.backend == 'mariadb':
            conn.execute(
                'INSERT INTO tv_rate (bucket, started, count) VALUES (?, ?, 1) '
                'ON DUPLICATE KEY UPDATE started = VALUES(started), count = VALUES(count)',
                (bucket, started),
            )
        else:
            conn.execute('INSERT OR REPLACE INTO tv_rate VALUES (?, ?, 1)', (bucket, started))

    def allow(self, bucket, limit, window=60):
        def _op():
            now = self.clock()
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update('SELECT * FROM tv_rate WHERE bucket=?'),
                    (bucket,),
                ).fetchone()
                if not row or row['started'] + window <= now:
                    self._upsert_rate(conn, bucket, now)
                    return True
                if row['count'] >= limit:
                    return False
                conn.execute('UPDATE tv_rate SET count=count+1 WHERE bucket=?', (bucket,))
                return True

        return self._run_write(_op)

    def allow_all(self, rules):
        """Atomically evaluate multiple (bucket, limit, window) rate limits in one transaction."""
        def _op():
            now = self.clock()
            ordered_rules = sorted(rules, key=lambda r: r[0]) if self.backend == 'mariadb' else rules
            with self.connect() as conn:
                self._begin_write(conn)
                updates = []
                for bucket, limit, window in ordered_rules:
                    row = conn.execute(
                        self._for_update('SELECT * FROM tv_rate WHERE bucket=?'),
                        (bucket,),
                    ).fetchone()
                    if not row or row['started'] + window <= now:
                        updates.append(('reset', bucket, now))
                    elif row['count'] >= limit:
                        return False
                    else:
                        updates.append(('inc', bucket, now))
                for kind, bucket, ts in updates:
                    if kind == 'reset':
                        self._upsert_rate(conn, bucket, ts)
                    else:
                        conn.execute('UPDATE tv_rate SET count=count+1 WHERE bucket=?', (bucket,))
                return True

        return self._run_write(_op)

    def issue(self, method, *, device_name='MusicChain TV', ttl_s=600):
        def _op():
            now = self.clock()
            device = secrets.token_urlsafe(32)
            device_id = 'tvd_' + secrets.token_urlsafe(12)
            clean_name = _sanitize_device_name(device_name)
            code = ''.join(secrets.choice(_UNAMBIGUOUS_CODE_ALPHABET) for _ in range(8))
            ttl = max(60, min(int(ttl_s), 900))
            with self.connect() as conn:
                self._begin_write(conn)
                conn.execute(
                    'DELETE FROM tv_devices WHERE expires < ? AND (access_expires IS NULL OR access_expires < ?)',
                    (now, now),
                )
                conn.execute('DELETE FROM tv_rate WHERE started < ?', (now - 3600,))
                conn.execute(
                    '''INSERT INTO tv_devices
                       (device_hash, code, code_hash, method, expires, device_id, device_name, created_at, code_attempts)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)''',
                    (
                        self._keyed_digest(device, 'device'),
                        code,
                        self._keyed_digest(code, 'code'),
                        method,
                        now + ttl,
                        device_id,
                        clean_name,
                        now,
                    ),
                )
            return {
                'device_code': device,
                'device_id': device_id,
                'device_name': clean_name,
                'user_code': code,
                'expires_in': ttl,
                'interval': 5,
            }

        return self._run_write(_op)

    def code(self, code):
        norm = str(code or '').upper().replace('-', '').replace(' ', '')
        if not norm:
            return None
        now = self.clock()
        cands = self._candidate_digests(norm, 'code')
        placeholders = ','.join('?' for _ in cands)
        with self.connect() as conn:
            row = conn.execute(
                f'''SELECT * FROM tv_devices
                    WHERE (code_hash IN ({placeholders}) OR code=?) AND expires>? AND state='pending' AND code_attempts < ?''',
                (*cands, norm, now, _MAX_PENDING_CODE_ATTEMPTS),
            ).fetchone()
        if not row or not hmac.compare_digest(str(row['code']), norm):
            return None
        return dict(row)

    def record_code_failure(self, code):
        norm = str(code or '').upper().replace('-', '').replace(' ', '')
        if not norm:
            return
        def _op():
            now = self.clock()
            cands = self._candidate_digests(norm, 'code')
            placeholders = ','.join('?' for _ in cands)
            with self.connect() as conn:
                self._begin_write(conn)
                # Evaluate state transition BEFORE incrementing code_attempts (MySQL evaluates SET left-to-right).
                conn.execute(
                    f'''UPDATE tv_devices
                        SET state = CASE WHEN code_attempts + 1 >= ? THEN 'locked' ELSE state END,
                            code_attempts = code_attempts + 1
                        WHERE (code_hash IN ({placeholders}) OR code=?) AND state='pending' AND expires>?''',
                    (_MAX_PENDING_CODE_ATTEMPTS, *cands, norm, now),
                )

        self._run_write(_op)

    def approve(self, code, user_id, version, *, device_name=None):
        norm = str(code or '').upper().replace('-', '').replace(' ', '')
        if not norm:
            return False
        clean_name = _sanitize_device_name(device_name) if device_name is not None else None

        def _op():
            now = self.clock()
            cands = self._candidate_digests(norm, 'code')
            placeholders = ','.join('?' for _ in cands)
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update(
                        f'''SELECT device_hash FROM tv_devices
                            WHERE (code_hash IN ({placeholders}) OR code=?) AND expires>? AND state='pending' AND code_attempts < ?'''
                    ),
                    (*cands, norm, now, _MAX_PENDING_CODE_ATTEMPTS),
                ).fetchone()
                if row is not None:
                    if clean_name is not None:
                        result = conn.execute(
                            '''UPDATE tv_devices
                               SET user_id=?, session_version=?, state='approved', approved_at=?, device_name=?
                               WHERE device_hash=? AND state='pending' ''',
                            (int(user_id), int(version), now, clean_name, row['device_hash']),
                        )
                    else:
                        result = conn.execute(
                            '''UPDATE tv_devices
                               SET user_id=?, session_version=?, state='approved', approved_at=?
                               WHERE device_hash=? AND state='pending' ''',
                            (int(user_id), int(version), now, row['device_hash']),
                        )
                    if result.rowcount == 1:
                        return True
                conn.execute(
                    f'''UPDATE tv_devices
                        SET state = CASE WHEN code_attempts + 1 >= ? THEN 'locked' ELSE state END,
                            code_attempts = code_attempts + 1
                        WHERE (code_hash IN ({placeholders}) OR code=?) AND state='pending' AND expires>?''',
                    (_MAX_PENDING_CODE_ATTEMPTS, *cands, norm, now),
                )
                return False

        return self._run_write(_op)

    def claim(self, device, *, user_validator=None):
        def _op():
            now = self.clock()
            cands = self._candidate_digests(device, 'device')
            placeholders = ','.join('?' for _ in cands)
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update(f'SELECT * FROM tv_devices WHERE device_hash IN ({placeholders})'),
                    cands,
                ).fetchone()
                if not row or row['expires'] <= now:
                    return {'status': 'expired'}
                if row['state'] == 'pending':
                    return {'status': 'pending'}
                if row['state'] != 'approved':
                    return {'status': 'consumed'}
                if user_validator is not None and not user_validator(row['user_id']):
                    conn.execute(
                        "UPDATE tv_devices SET state='revoked', access_hash=NULL WHERE device_hash=?",
                        (row['device_hash'],),
                    )
                    return {'status': 'ineligible'}
                token = secrets.token_urlsafe(48)
                access_exp = now + _TV_ACCESS_TTL_S
                idle_exp = min(access_exp, now + _TV_INACTIVITY_TTL_S)
                conn.execute(
                    '''UPDATE tv_devices
                       SET state='active', access_hash=?, access_expires=?, inactivity_expires=?, last_used_at=?
                       WHERE device_hash=?''',
                    (self._keyed_digest(token, 'access'), access_exp, idle_exp, now, row['device_hash']),
                )
                return {
                    'status': 'authorized',
                    'access_token': token,
                    'expires_in': _TV_ACCESS_TTL_S,
                    'inactivity_expires_in': _TV_INACTIVITY_TTL_S,
                    'device_id': row['device_id'],
                    'device_name': row['device_name'],
                }

        return self._run_write(_op)

    def lookup(self, token):
        if not token:
            return None
        for digest in self._candidate_digests(token, 'access'):
            row = self.lookup_hash(digest)
            if row is not None:
                return row
        return None

    def lookup_hash(self, digest, *, touch=True):
        def _op():
            now = self.clock()
            with self.connect() as conn:
                row = conn.execute(
                    '''SELECT * FROM tv_devices
                       WHERE access_hash=? AND access_expires>?
                         AND (inactivity_expires IS NULL OR inactivity_expires>?)
                         AND state='active' ''',
                    (digest, now, now),
                ).fetchone()
                if not row:
                    return None
                if touch and (row['last_used_at'] is None or (now - float(row['last_used_at'])) >= 60):
                    next_idle = min(float(row['access_expires']), now + _TV_INACTIVITY_TTL_S)
                    conn.execute(
                        'UPDATE tv_devices SET last_used_at=?, inactivity_expires=? WHERE device_hash=?',
                        (now, next_idle, row['device_hash']),
                    )
            return dict(row)

        return self._run_write(_op) if touch else _op()

    def refresh_token(self, token):
        """Rotate an active TV access token and extend its inactivity window within the absolute cap."""
        if not token:
            return None

        def _op():
            now = self.clock()
            cands = self._candidate_digests(token, 'access')
            placeholders = ','.join('?' for _ in cands)
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update(
                        f'''SELECT * FROM tv_devices
                            WHERE access_hash IN ({placeholders})
                              AND state='active' AND access_expires>?
                              AND (inactivity_expires IS NULL OR inactivity_expires>?)'''
                    ),
                    (*cands, now, now),
                ).fetchone()
                if not row:
                    return None
                new_token = secrets.token_urlsafe(48)
                new_hash = self._keyed_digest(new_token, 'access')
                access_exp = float(row['access_expires'])
                next_idle = min(access_exp, now + _TV_INACTIVITY_TTL_S)
                conn.execute(
                    '''UPDATE tv_devices
                       SET access_hash=?, last_used_at=?, inactivity_expires=?
                       WHERE device_hash=? AND state='active' ''',
                    (new_hash, now, next_idle, row['device_hash']),
                )
                return {
                    'access_token': new_token,
                    'expires_in': max(1, int(access_exp - now)),
                    'inactivity_expires_in': max(1, int(next_idle - now)),
                    'device_id': row['device_id'],
                    'device_name': row['device_name'],
                }

        return self._run_write(_op)

    def list_devices(self, user_id):
        now = self.clock()
        with self.connect() as conn:
            rows = conn.execute(
                '''SELECT device_id, device_name, method, state, created_at, approved_at,
                          last_used_at, access_expires, inactivity_expires
                   FROM tv_devices
                   WHERE user_id = ?
                     AND state IN ('active', 'approved')
                     AND (access_expires IS NULL OR access_expires > ?)
                     AND (inactivity_expires IS NULL OR inactivity_expires > ?)
                   ORDER BY COALESCE(last_used_at, approved_at, created_at, 0) DESC''',
                (int(user_id), now, now),
            ).fetchall()
        return [
            {
                'device_id': r['device_id'],
                'device_name': r['device_name'] or 'MusicChain TV',
                'method': r['method'],
                'state': r['state'],
                'created_at': r['created_at'],
                'approved_at': r['approved_at'],
                'last_used_at': r['last_used_at'],
                'access_expires': r['access_expires'],
                'inactivity_expires': r['inactivity_expires'],
            }
            for r in rows
        ]

    def revoke(self, token):
        if not token:
            return None

        def _op():
            cands = self._candidate_digests(token, 'access')
            placeholders = ','.join('?' for _ in cands)
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update(f'SELECT user_id, device_id FROM tv_devices WHERE access_hash IN ({placeholders})'),
                    cands,
                ).fetchone()
                conn.execute(
                    f"UPDATE tv_devices SET state='revoked', access_hash=NULL WHERE access_hash IN ({placeholders})",
                    cands,
                )
            return dict(row) if row else None

        return self._run_write(_op)

    def revoke_device(self, user_id, device_id):
        if not device_id:
            return False

        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                res = conn.execute(
                    "UPDATE tv_devices SET state='revoked', access_hash=NULL WHERE user_id=? AND device_id=? AND state!='revoked'",
                    (int(user_id), str(device_id)),
                )
            return res.rowcount > 0

        return self._run_write(_op)

    def revoke_all_user_devices(self, user_id):
        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                res = conn.execute(
                    "UPDATE tv_devices SET state='revoked', access_hash=NULL WHERE user_id=? AND state!='revoked'",
                    (int(user_id),),
                )
            return res.rowcount

        return self._run_write(_op)


CORE_REMOTE_COMMANDS = frozenset({'status', 'play', 'pause', 'next', 'previous', 'seek'})
SMART_REMOTE_COMMANDS = frozenset({'PLAYBACK_TOGGLE', 'VISUAL_MODE_TOGGLE', 'ECO_MODE_TOGGLE', 'UNIVERSE_MODE_TOGGLE', 'SMART_MENU_OPEN'})
EXTRA_REMOTE_COMMANDS = frozenset({'volume', 'queue', 'navigate', 'playback_mode', 'visualizer', 'cinema', 'interact'})
ALL_REMOTE_COMMANDS = CORE_REMOTE_COMMANDS | SMART_REMOTE_COMMANDS | EXTRA_REMOTE_COMMANDS


def validate_remote_command(command):
    if not isinstance(command, dict):
        raise ValueError('invalid_command')
    cmd_type = command.get('type')
    if cmd_type not in ALL_REMOTE_COMMANDS:
        raise ValueError('unsupported_command')
    allowed_fields = {
        'seek': {'position'},
        'volume': {'value'},
        'queue': {'trackIds', 'index'},
        'navigate': {'direction'},
        'playback_mode': {'mode'},
        'visualizer': {'mode'},
        'cinema': {'enabled'},
        'interact': {'action', 'trackId', 'text', 'idempotencyKey'},
    }.get(cmd_type, set())
    if any(k != 'type' and k not in allowed_fields for k in command):
        raise ValueError('invalid_command_fields')
    if cmd_type == 'seek':
        pos = command.get('position')
        if not isinstance(pos, (int, float)) or isinstance(pos, bool) or not math.isfinite(pos) or pos < 0:
            raise ValueError('invalid_seek')
    elif cmd_type == 'volume':
        val = command.get('value')
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val) or val < 0 or val > 1:
            raise ValueError('invalid_volume')
    elif cmd_type == 'queue':
        if 'index' in command:
            idx = command.get('index')
            if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx > 500:
                raise ValueError('invalid_queue')
        if 'trackIds' in command:
            ids = command.get('trackIds')
            if not isinstance(ids, list) or len(ids) > 100 or any(not isinstance(x, str) or len(x) > 96 for x in ids):
                raise ValueError('invalid_queue')
        if 'index' not in command and 'trackIds' not in command:
            raise ValueError('invalid_queue')
    elif cmd_type == 'navigate':
        if command.get('direction') not in {'up', 'down', 'left', 'right', 'select', 'back'}:
            raise ValueError('invalid_navigation')
    elif cmd_type == 'playback_mode':
        if command.get('mode') not in {'audio', 'video', 'both'}:
            raise ValueError('invalid_playback_mode')
    elif cmd_type == 'visualizer':
        if command.get('mode') not in {'WAVEFORM', 'SPECTRUM'}:
            raise ValueError('unsupported_visualizer')
    elif cmd_type == 'cinema':
        if not isinstance(command.get('enabled'), bool):
            raise ValueError('invalid_cinema_state')
    elif cmd_type == 'interact':
        act = command.get('action')
        if act not in {'like', 'boost', 'follow', 'comment'}:
            raise ValueError('invalid_interaction_action')
        tid = command.get('trackId')
        if isinstance(tid, bool) or not (isinstance(tid, int) or (isinstance(tid, str) and tid.isdigit())) or int(tid) <= 0:
            raise ValueError('invalid_interaction_track')
        if 'text' in command and (not isinstance(command.get('text'), str) or len(command['text']) > 500):
            raise ValueError('invalid_interaction_text')
        if act == 'comment' and not str(command.get('text') or '').strip():
            raise ValueError('invalid_interaction_text')
        if 'idempotencyKey' in command and (not isinstance(command.get('idempotencyKey'), str) or len(command['idempotencyKey']) > 128):
            raise ValueError('invalid_interaction_idempotency')
    return cmd_type


def sanitize_remote_status(status):
    if not isinstance(status, dict):
        raise ValueError('invalid_remote_status')

    def number(key):
        value = status.get(key, 0)
        return max(0, float(value)) if isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) else 0

    caps = status.get('capabilities') if isinstance(status.get('capabilities'), dict) else {}
    track = status.get('track') if isinstance(status.get('track'), dict) else {}
    result = status.get('lastResult') if isinstance(status.get('lastResult'), dict) else None
    track_clean = {key: str(track.get(key, ''))[:200] for key in ('id', 'title', 'artist')} if track else None
    if track_clean is not None and isinstance(track.get('tia'), dict):
        track_clean['tia'] = {
            k: max(0, int(track['tia'].get(k, 0) or 0))
            for k in ('likes', 'boosts', 'follows', 'downloads', 'comments')
            if isinstance(track['tia'].get(k, 0), (int, float)) and not isinstance(track['tia'].get(k, 0), bool)
        }
    clean = {
        'track': track_clean,
        'paused': status.get('paused') is True, 'position': number('position'), 'duration': number('duration'),
        'visualizer': status.get('visualizer') if status.get('visualizer') in ('WAVEFORM', 'SPECTRUM') else 'WAVEFORM',
        'presentation': status.get('presentation') if status.get('presentation') in ('auto', 'audio', 'video') else 'auto',
        'screen': str(status.get('screen', ''))[:40],
        'cinema': status.get('cinema') is True, 'reducedEffects': status.get('reducedEffects') is True,
        'analysisAvailable': status.get('analysisAvailable') if isinstance(status.get('analysisAvailable'), bool) else None,
        'capabilities': {key: caps.get(key) is True for key in ('navigation', 'seek', 'volume', 'cinema', 'presentation', 'smartclick')},
    }
    if isinstance(status.get('queueIndex'), int) and not isinstance(status.get('queueIndex'), bool):
        clean['queueIndex'] = max(-1, min(500, status['queueIndex']))
    if isinstance(status.get('queueLength'), int) and not isinstance(status.get('queueLength'), bool):
        clean['queueLength'] = max(0, min(500, status['queueLength']))
    clean['capabilities']['economy'] = False
    clean['capabilities']['visualizers'] = [mode for mode in ('WAVEFORM', 'SPECTRUM') if mode in caps.get('visualizers', [])] if isinstance(caps.get('visualizers'), list) else []
    if result:
        clean['lastResult'] = {
            'id': str(result.get('id', ''))[:64],
            'ok': result.get('ok') is True,
            'reason': str(result.get('reason') or '')[:96],
        }
    return clean


class TVRemoteStore(_DualStoreMixin):
    """Durable SQLite/MariaDB-backed pairing & replay-safe command queue for TV+ Remote."""

    def __init__(
        self,
        path,
        clock=time.time,
        hmac_key=None,
        previous_hmac_keys=(),
        *,
        require_hmac_key=False,
        allow_legacy_unkeyed=False,
        engine=None,
    ):
        self._init_store(
            path,
            clock,
            hmac_key=hmac_key,
            previous_hmac_keys=previous_hmac_keys,
            require_hmac_key=require_hmac_key,
            allow_legacy_unkeyed=allow_legacy_unkeyed,
            engine=engine,
        )
        with self.connect() as conn:
            if self.backend == 'mariadb':
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_remote_sessions (
                        session_id VARCHAR(64) PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        tv_device_id VARCHAR(64) NULL,
                        tv_secret_hash VARCHAR(128) NOT NULL,
                        short_code VARCHAR(16) NULL UNIQUE,
                        short_code_hash VARCHAR(128) NULL,
                        pairing_hash VARCHAR(128) NULL UNIQUE,
                        controller_hash VARCHAR(128) NULL UNIQUE,
                        pair_expires DOUBLE NOT NULL,
                        expires_at DOUBLE NOT NULL,
                        last_sequence INTEGER NOT NULL DEFAULT 0,
                        revoked TINYINT(1) NOT NULL DEFAULT 0,
                        pair_attempts INTEGER NOT NULL DEFAULT 0,
                        created_at DOUBLE NOT NULL,
                        last_activity DOUBLE NULL,
                        INDEX ix_tv_remote_user_revoked (user_id, revoked),
                        INDEX ix_tv_remote_device (tv_device_id),
                        INDEX ix_tv_remote_short_hash (short_code_hash)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                    CREATE TABLE IF NOT EXISTS tv_remote_commands (
                        session_id VARCHAR(64) NOT NULL,
                        command_id VARCHAR(64) NOT NULL,
                        sequence INTEGER NOT NULL,
                        command_digest VARCHAR(128) NOT NULL,
                        payload_json TEXT NOT NULL,
                        delivered TINYINT(1) NOT NULL DEFAULT 0,
                        created_at DOUBLE NOT NULL,
                        PRIMARY KEY (session_id, command_id),
                        INDEX ix_tv_remote_cmd_pending (session_id, delivered, sequence)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                ''')
            else:
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_remote_sessions (
                        session_id TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL,
                        tv_secret_hash TEXT NOT NULL,
                        short_code TEXT UNIQUE,
                        pairing_hash TEXT UNIQUE,
                        controller_hash TEXT UNIQUE,
                        pair_expires REAL NOT NULL,
                        expires_at REAL NOT NULL,
                        last_sequence INTEGER NOT NULL DEFAULT 0,
                        revoked INTEGER NOT NULL DEFAULT 0,
                        created_at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS tv_remote_commands (
                        session_id TEXT NOT NULL,
                        command_id TEXT NOT NULL,
                        sequence INTEGER NOT NULL,
                        command_digest TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        delivered INTEGER NOT NULL DEFAULT 0,
                        created_at REAL NOT NULL,
                        PRIMARY KEY (session_id, command_id)
                    );
                ''')
                self._ensure_sqlite_columns(conn)

    @staticmethod
    def _ensure_sqlite_columns(conn):
        existing = {row['name'] for row in conn.execute('PRAGMA table_info(tv_remote_sessions)').fetchall()}
        migrations = (
            ('tv_device_id', 'TEXT'),
            ('short_code_hash', 'TEXT'),
            ('pair_attempts', 'INTEGER NOT NULL DEFAULT 0'),
            ('last_activity', 'REAL'),
        )
        for col, ddl in migrations:
            if col not in existing:
                conn.execute(f'ALTER TABLE tv_remote_sessions ADD COLUMN {col} {ddl}')
        conn.execute('CREATE INDEX IF NOT EXISTS ix_tv_remote_user_revoked ON tv_remote_sessions(user_id, revoked)')
        conn.execute('CREATE INDEX IF NOT EXISTS ix_tv_remote_device ON tv_remote_sessions(tv_device_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS ix_tv_remote_short_hash ON tv_remote_sessions(short_code_hash)')

    def _has_tv_devices_table(self, conn):
        if self.backend == 'mariadb':
            return conn.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = 'tv_devices' LIMIT 1"
            ).fetchone() is not None
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tv_devices'"
        ).fetchone() is not None

    def _tv_device_active(self, conn, user_id, tv_device_id, now):
        if not tv_device_id or not self._has_tv_devices_table(conn):
            return True
        row = conn.execute(
            '''SELECT 1 FROM tv_devices
               WHERE device_id = ? AND user_id = ? AND state = 'active'
                 AND access_expires > ?
                 AND (inactivity_expires IS NULL OR inactivity_expires > ?)''',
            (str(tv_device_id), int(user_id), now, now),
        ).fetchone()
        return row is not None

    def create_session(self, user_id, *, tv_device_id=None):
        def _op():
            now = self.clock()
            session_id = secrets.token_urlsafe(24)
            tv_secret = secrets.token_urlsafe(32)
            pairing_token = secrets.token_urlsafe(24)
            short_code = ''.join(secrets.choice('0123456789') for _ in range(8))
            pair_expires = now + _REMOTE_PAIR_TTL_S
            expires_at = now + _REMOTE_SESSION_TTL_S
            with self.connect() as conn:
                self._begin_write(conn)
                conn.execute(
                    'DELETE FROM tv_remote_commands WHERE session_id IN (SELECT session_id FROM tv_remote_sessions WHERE expires_at <= ? OR revoked = 1)',
                    (now,),
                )
                conn.execute('DELETE FROM tv_remote_sessions WHERE expires_at <= ? OR revoked = 1', (now,))
                conn.execute(
                    '''INSERT INTO tv_remote_sessions
                       (session_id, user_id, tv_device_id, tv_secret_hash, short_code, short_code_hash,
                        pairing_hash, pair_expires, expires_at, created_at, last_activity, pair_attempts)
                       VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 0)''',
                    (
                        session_id,
                        int(user_id),
                        str(tv_device_id) if tv_device_id else None,
                        self._keyed_digest(tv_secret, 'tv_secret'),
                        self._keyed_digest(short_code, 'pair'),
                        self._keyed_digest(pairing_token, 'pair'),
                        pair_expires,
                        expires_at,
                        now,
                        now,
                    ),
                )
            return {
                'session_id': session_id,
                'tv_device_id': str(tv_device_id) if tv_device_id else None,
                'tv_secret': tv_secret,
                'short_code': short_code,
                'pairing_token': pairing_token,
                'pair_expires_at': pair_expires,
                'expires_at': expires_at,
            }

        return self._run_write(_op)

    def pair(self, user_id, pairing_value):
        raw = str(pairing_value or '').strip()
        normalized = re.sub(r'[\s-]+', '', raw)
        if not raw or not normalized:
            raise ValueError('pairing_unavailable')

        def _op():
            now = self.clock()
            cands = tuple(dict.fromkeys(self._candidate_digests(raw, 'pair') + self._candidate_digests(normalized, 'pair')))
            placeholders = ','.join('?' for _ in cands)
            failed = False
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update(
                        f'''SELECT * FROM tv_remote_sessions
                            WHERE (short_code = ? OR short_code_hash IN ({placeholders}) OR pairing_hash IN ({placeholders}))
                              AND user_id = ? AND revoked = 0 AND controller_hash IS NULL
                              AND pair_expires > ? AND expires_at > ? AND pair_attempts < ?'''
                    ),
                    (normalized, *cands, *cands, int(user_id), now, now, _MAX_REMOTE_PAIR_ATTEMPTS),
                ).fetchone()
                if row is not None and not self._tv_device_active(conn, user_id, row['tv_device_id'], now):
                    conn.execute('UPDATE tv_remote_sessions SET revoked = 1 WHERE session_id = ?', (row['session_id'],))
                    row = None
                if row is None:
                    # Commit failed-attempt tracking before raising; evaluate checks BEFORE incrementing pair_attempts.
                    conn.execute(
                        '''UPDATE tv_remote_sessions
                           SET short_code = CASE WHEN pair_attempts + 1 >= ? THEN NULL ELSE short_code END,
                               short_code_hash = CASE WHEN pair_attempts + 1 >= ? THEN NULL ELSE short_code_hash END,
                               pairing_hash = CASE WHEN pair_attempts + 1 >= ? THEN NULL ELSE pairing_hash END,
                               pair_expires = CASE WHEN pair_attempts + 1 >= ? THEN 0 ELSE pair_expires END,
                               pair_attempts = pair_attempts + 1
                           WHERE user_id = ? AND revoked = 0 AND controller_hash IS NULL AND pair_expires > ?''',
                        (
                            _MAX_REMOTE_PAIR_ATTEMPTS,
                            _MAX_REMOTE_PAIR_ATTEMPTS,
                            _MAX_REMOTE_PAIR_ATTEMPTS,
                            _MAX_REMOTE_PAIR_ATTEMPTS,
                            int(user_id),
                            now,
                        ),
                    )
                    failed = True
                else:
                    controller_token = secrets.token_urlsafe(32)
                    conn.execute(
                        '''UPDATE tv_remote_sessions
                           SET controller_hash = ?, short_code = NULL, short_code_hash = NULL,
                               pairing_hash = NULL, last_activity = ?
                           WHERE session_id = ?''',
                        (self._keyed_digest(controller_token, 'controller'), now, row['session_id']),
                    )
            if failed:
                raise ValueError('pairing_unavailable')
            return {
                'session_id': row['session_id'],
                'tv_device_id': row['tv_device_id'],
                'controller_token': controller_token,
                'expires_at': row['expires_at'],
            }

        return self._run_write(_op)

    def _lookup_controller_session(self, conn, user_id, controller_token, now, *, lock=False):
        cands = self._candidate_digests(controller_token, 'controller')
        placeholders = ','.join('?' for _ in cands)
        sql = f'''SELECT * FROM tv_remote_sessions
                  WHERE controller_hash IN ({placeholders})
                    AND user_id = ? AND revoked = 0 AND expires_at > ?
                    AND (last_activity IS NULL OR last_activity + ? > ?)'''
        if lock:
            sql = self._for_update(sql)
        sess = conn.execute(sql, (*cands, int(user_id), now, _REMOTE_INACTIVITY_TTL_S, now)).fetchone()
        if sess is not None and not self._tv_device_active(conn, user_id, sess['tv_device_id'], now):
            conn.execute('UPDATE tv_remote_sessions SET revoked = 1 WHERE session_id = ?', (sess['session_id'],))
            return None
        return sess

    def enqueue_command(self, user_id, controller_token, envelope):
        if not isinstance(envelope, dict):
            raise ValueError('invalid_command_identity')
        cmd_id = str(envelope.get('id') or '')
        seq = envelope.get('sequence')
        issued_at = envelope.get('issuedAt')
        command = envelope.get('command')
        if cmd_id == '#tv-status#' or not cmd_id or len(cmd_id) > 64 or not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise ValueError('invalid_command_identity')
        validate_remote_command(command)
        canonical = json.dumps({'sequence': seq, 'issuedAt': issued_at, 'command': command}, sort_keys=True, separators=(',', ':'))
        cmd_digest = self.digest(canonical)

        def _op():
            now = self.clock()
            with self.connect() as conn:
                self._begin_write(conn)
                sess = self._lookup_controller_session(conn, user_id, controller_token, now, lock=True)
                if sess is None:
                    raise ValueError('session_unavailable')
                existing = conn.execute(
                    'SELECT * FROM tv_remote_commands WHERE session_id = ? AND command_id = ?',
                    (sess['session_id'], cmd_id),
                ).fetchone()
                if existing is not None:
                    if existing['command_digest'] != cmd_digest:
                        raise ValueError('command_identity_conflict')
                    return {'ok': True, 'id': cmd_id, 'sequence': existing['sequence'], 'replayed': True, 'session_id': sess['session_id']}
                if not isinstance(issued_at, (int, float)) or isinstance(issued_at, bool) or abs(now * 1000 - issued_at) > 30000:
                    raise ValueError('command_expired')
                if seq != sess['last_sequence'] + 1:
                    raise ValueError('replayed_or_out_of_order_command')
                conn.execute(
                    'UPDATE tv_remote_sessions SET last_sequence = ?, last_activity = ? WHERE session_id = ?',
                    (seq, now, sess['session_id']),
                )
                conn.execute(
                    '''INSERT INTO tv_remote_commands
                       (session_id, command_id, sequence, command_digest, payload_json, delivered, created_at)
                       VALUES (?, ?, ?, ?, ?, 0, ?)''',
                    (sess['session_id'], cmd_id, seq, cmd_digest, json.dumps(command), now),
                )
            return {'ok': True, 'id': cmd_id, 'sequence': seq, 'replayed': False, 'session_id': sess['session_id']}

        return self._run_write(_op)

    def _upsert_tv_status(self, conn, session_id: str, payload_json: str, now: float):
        if self.backend == 'mariadb':
            conn.execute(
                '''INSERT INTO tv_remote_commands
                   (session_id, command_id, sequence, command_digest, payload_json, delivered, created_at)
                   VALUES (?, '#tv-status#', 0, 'tv-status', ?, 1, ?)
                   ON DUPLICATE KEY UPDATE
                     sequence = VALUES(sequence),
                     command_digest = VALUES(command_digest),
                     payload_json = VALUES(payload_json),
                     delivered = VALUES(delivered),
                     created_at = VALUES(created_at)''',
                (session_id, payload_json, now),
            )
        else:
            conn.execute(
                '''INSERT OR REPLACE INTO tv_remote_commands
                   (session_id, command_id, sequence, command_digest, payload_json, delivered, created_at)
                   VALUES (?, '#tv-status#', 0, 'tv-status', ?, 1, ?)''',
                (session_id, payload_json, now),
            )

    def poll_commands(self, user_id, session_id, tv_secret, status=None):
        def _op():
            now = self.clock()
            cands = self._candidate_digests(tv_secret, 'tv_secret')
            placeholders = ','.join('?' for _ in cands)
            rejected = False
            rows = []
            with self.connect() as conn:
                self._begin_write(conn)
                sess = conn.execute(
                    self._for_update(
                        f'''SELECT * FROM tv_remote_sessions
                            WHERE session_id = ? AND user_id = ?
                              AND tv_secret_hash IN ({placeholders})
                              AND revoked = 0 AND expires_at > ?'''
                    ),
                    (str(session_id), int(user_id), *cands, now),
                ).fetchone()
                if sess is not None and not self._tv_device_active(conn, user_id, sess['tv_device_id'], now):
                    conn.execute('UPDATE tv_remote_sessions SET revoked = 1 WHERE session_id = ?', (sess['session_id'],))
                    sess = None
                if sess is None:
                    rejected = True
                else:
                    if status is not None:
                        clean = sanitize_remote_status(status)
                        self._upsert_tv_status(conn, sess['session_id'], json.dumps(clean), now)
                    conn.execute(
                        'UPDATE tv_remote_sessions SET last_activity = ? WHERE session_id = ?',
                        (now, sess['session_id']),
                    )
                    rows = conn.execute(
                        self._for_update(
                            '''SELECT command_id, sequence, payload_json FROM tv_remote_commands
                               WHERE session_id = ? AND delivered = 0 ORDER BY sequence ASC'''
                        ),
                        (sess['session_id'],),
                    ).fetchall()
                    if rows:
                        conn.execute(
                            'UPDATE tv_remote_commands SET delivered = 1 WHERE session_id = ? AND delivered = 0',
                            (sess['session_id'],),
                        )
            if rejected:
                raise ValueError('session_unavailable')
            return [
                {'id': r['command_id'], 'sequence': r['sequence'], 'command': json.loads(r['payload_json'])}
                for r in rows
            ]

        return self._run_write(_op)

    def controller_status(self, user_id, controller_token):
        now = self.clock()
        cands = self._candidate_digests(controller_token, 'controller')
        placeholders = ','.join('?' for _ in cands)
        rejected = False
        with self.connect() as conn:
            row = conn.execute(
                f'''SELECT s.payload_json AS status_json, s.created_at AS updated_at,
                           r.expires_at, r.session_id, r.tv_device_id
                    FROM tv_remote_sessions r
                    LEFT JOIN tv_remote_commands s ON s.session_id = r.session_id
                        AND s.command_id = '#tv-status#' AND s.sequence = 0 AND s.delivered = 1
                    WHERE r.user_id = ? AND r.controller_hash IN ({placeholders})
                      AND r.revoked = 0 AND r.expires_at > ?
                      AND (r.last_activity IS NULL OR r.last_activity + ? > ?)''',
                (int(user_id), *cands, now, _REMOTE_INACTIVITY_TTL_S, now),
            ).fetchone()
            if row is not None and not self._tv_device_active(conn, user_id, row['tv_device_id'], now):
                conn.execute('UPDATE tv_remote_sessions SET revoked = 1 WHERE session_id = ?', (row['session_id'],))
                row = None
            if row is None:
                rejected = True
        if rejected:
            raise ValueError('session_unavailable')
        if row['updated_at'] is None or now - row['updated_at'] > 6:
            return {'available': False}
        return {'available': True, **json.loads(row['status_json'])}

    def list_sessions(self, user_id):
        now = self.clock()
        with self.connect() as conn:
            has_devices = self._has_tv_devices_table(conn)
            rows = conn.execute(
                '''SELECT session_id, tv_device_id, controller_hash IS NOT NULL AS paired,
                          created_at, expires_at, last_sequence, last_activity
                   FROM tv_remote_sessions
                   WHERE user_id = ? AND revoked = 0 AND expires_at > ?
                     AND (last_activity IS NULL OR last_activity + ? > ?)
                   ORDER BY created_at DESC''',
                (int(user_id), now, _REMOTE_INACTIVITY_TTL_S, now),
            ).fetchall()
            out = []
            for r in rows:
                if has_devices and not self._tv_device_active(conn, user_id, r['tv_device_id'], now):
                    continue
                out.append({
                    'session_id': r['session_id'],
                    'tv_device_id': r['tv_device_id'],
                    'paired': bool(r['paired']),
                    'created_at': r['created_at'],
                    'expires_at': r['expires_at'],
                    'last_sequence': int(r['last_sequence'] or 0),
                    'last_activity': r['last_activity'],
                })
        return out

    def revoke(self, user_id, session_id):
        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                res = conn.execute(
                    'UPDATE tv_remote_sessions SET revoked = 1 WHERE session_id = ? AND user_id = ?',
                    (str(session_id), int(user_id)),
                )
                return res.rowcount > 0

        return self._run_write(_op)

    def revoke_for_tv_device(self, user_id, tv_device_id):
        if not tv_device_id:
            return 0

        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                res = conn.execute(
                    'UPDATE tv_remote_sessions SET revoked = 1 WHERE user_id = ? AND tv_device_id = ? AND revoked = 0',
                    (int(user_id), str(tv_device_id)),
                )
                return res.rowcount

        return self._run_write(_op)

    def revoke_all_user_sessions(self, user_id):
        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                res = conn.execute(
                    'UPDATE tv_remote_sessions SET revoked = 1 WHERE user_id = ? AND revoked = 0',
                    (int(user_id),),
                )
                return res.rowcount

        return self._run_write(_op)


class TVPlaybackLeaseStore(_DualStoreMixin):
    """Multi-worker durable exclusive playback lease to prevent TV + mobile double playtime."""

    VALID_DEVICE_KINDS = frozenset({'web', 'mobile', 'tv'})

    def __init__(self, path, clock=time.time, *, engine=None):
        self._init_store(path, clock, engine=engine)
        with self.connect() as conn:
            if self.backend == 'mariadb':
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_playback_leases (
                        user_id BIGINT PRIMARY KEY,
                        client_id VARCHAR(128) NOT NULL,
                        device_kind VARCHAR(24) NOT NULL DEFAULT 'web',
                        tv_device_id VARCHAR(64) NULL,
                        track_id BIGINT NULL,
                        updated_at DOUBLE NOT NULL,
                        lease_expires DOUBLE NOT NULL,
                        INDEX ix_tv_lease_expires (lease_expires)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                ''')
            else:
                conn.executescript('''
                    CREATE TABLE IF NOT EXISTS tv_playback_leases (
                        user_id INTEGER PRIMARY KEY,
                        client_id TEXT NOT NULL,
                        device_kind TEXT NOT NULL DEFAULT 'web',
                        tv_device_id TEXT,
                        track_id INTEGER,
                        updated_at REAL NOT NULL,
                        lease_expires REAL NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS ix_tv_lease_expires ON tv_playback_leases(lease_expires);
                ''')

    def acquire_or_renew(
        self,
        user_id: int,
        client_id: str,
        *,
        device_kind: str = 'web',
        tv_device_id: str | None = None,
        track_id: int | None = None,
        ttl_s: float = _DEFAULT_LEASE_TTL_S,
        allow_takeover: bool = False,
        role: str = 'listener',
    ) -> dict:
        uid = int(user_id)
        cid = str(client_id or '').strip()[:128]
        kind = device_kind if device_kind in self.VALID_DEVICE_KINDS else 'web'
        # A phone/web client acting as TV Remote controller must never accrue or hold a reward listener lease.
        if role == 'remote_controller':
            return {
                'allowed': False,
                'reason': 'remote_controller_non_rewarded',
                'holder_client_id': cid or None,
                'device_kind': kind,
            }

        def _op():
            now = self.clock()
            exp = now + max(15.0, float(ttl_s))
            with self.connect() as conn:
                self._begin_write(conn)
                row = conn.execute(
                    self._for_update('SELECT * FROM tv_playback_leases WHERE user_id = ?'),
                    (uid,),
                ).fetchone()
                active = row is not None and float(row['lease_expires']) > now
                if active:
                    holder = str(row['client_id'] or '').strip()
                    if not cid:
                        return {
                            'allowed': False,
                            'reason': 'client_id_required',
                            'holder_client_id': holder,
                            'device_kind': row['device_kind'],
                        }
                    if holder != cid and not allow_takeover:
                        return {
                            'allowed': False,
                            'reason': 'lease_held_by_other_device',
                            'holder_client_id': holder,
                            'device_kind': row['device_kind'],
                        }
                elif not cid:
                    if row is not None:
                        conn.execute('DELETE FROM tv_playback_leases WHERE user_id = ?', (uid,))
                    return {
                        'allowed': True,
                        'reason': 'ephemeral_unleased',
                        'holder_client_id': None,
                        'device_kind': kind,
                    }

                if self.backend == 'mariadb':
                    conn.execute(
                        '''INSERT INTO tv_playback_leases
                           (user_id, client_id, device_kind, tv_device_id, track_id, updated_at, lease_expires)
                           VALUES (?, ?, ?, ?, ?, ?, ?)
                           ON DUPLICATE KEY UPDATE
                             client_id = VALUES(client_id),
                             device_kind = VALUES(device_kind),
                             tv_device_id = VALUES(tv_device_id),
                             track_id = VALUES(track_id),
                             updated_at = VALUES(updated_at),
                             lease_expires = VALUES(lease_expires)''',
                        (uid, cid, kind, tv_device_id, track_id, now, exp),
                    )
                else:
                    conn.execute(
                        '''INSERT OR REPLACE INTO tv_playback_leases
                           (user_id, client_id, device_kind, tv_device_id, track_id, updated_at, lease_expires)
                           VALUES (?, ?, ?, ?, ?, ?, ?)''',
                        (uid, cid, kind, tv_device_id, track_id, now, exp),
                    )
                return {
                    'allowed': True,
                    'reason': 'renewed' if active else 'acquired',
                    'holder_client_id': cid,
                    'device_kind': kind,
                    'lease_expires': exp,
                }

        return self._run_write(_op)

    def current_holder(self, user_id: int) -> dict | None:
        now = self.clock()
        with self.connect() as conn:
            row = conn.execute(
                'SELECT * FROM tv_playback_leases WHERE user_id = ? AND lease_expires > ?',
                (int(user_id), now),
            ).fetchone()
        return dict(row) if row else None

    def release(self, user_id: int, client_id: str | None = None) -> bool:
        def _op():
            with self.connect() as conn:
                self._begin_write(conn)
                if client_id:
                    res = conn.execute(
                        'DELETE FROM tv_playback_leases WHERE user_id = ? AND client_id = ?',
                        (int(user_id), str(client_id).strip()),
                    )
                else:
                    res = conn.execute(
                        'DELETE FROM tv_playback_leases WHERE user_id = ?',
                        (int(user_id),),
                    )
                return res.rowcount > 0

        return self._run_write(_op)
