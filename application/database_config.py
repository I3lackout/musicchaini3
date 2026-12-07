"""Database URI resolution and SQLAlchemy engine options."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict
from urllib.parse import parse_qs, quote_plus, urlencode, urlparse, urlunparse

from sqlalchemy import event

logger = logging.getLogger(__name__)

DEFAULT_MYSQL_USER = "MusicChainiThreeUser"
DEFAULT_MYSQL_HOST = "127.0.0.1"
DEFAULT_MYSQL_DATABASE = "MusicChainDatabase"


def load_project_env(env_path: str | None = None) -> None:
    """Load KEY=VALUE lines from project .env into os.environ.

    Duplicate keys in the file use the **last** value (common .env expectation).
    Existing process environment variables are never overwritten.
    """
    if env_path is None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env_path = os.path.join(root, ".env")
    if not os.path.isfile(env_path):
        return
    file_vars: Dict[str, str] = {}
    with open(env_path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            file_vars[key.strip()] = value.strip()
    for key, value in file_vars.items():
        os.environ.setdefault(key, value)


def build_mysql_uri(
    user: str | None = None,
    password: str | None = None,
    host: str | None = None,
    database: str | None = None,
) -> str:
    user = user or os.getenv("MYSQL_USER", DEFAULT_MYSQL_USER)
    password = password or os.getenv("MYSQL_PASSWORD") or os.getenv("DB_PASSWORD") or ""
    host = host or os.getenv("MYSQL_HOST", DEFAULT_MYSQL_HOST)
    database = database or os.getenv("MYSQL_DATABASE", DEFAULT_MYSQL_DATABASE)
    if not password:
        raise RuntimeError(
            "Database password missing. Set DATABASE_URL or MYSQL_PASSWORD / DB_PASSWORD in .env"
        )
    return (
        f"mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}"
        f"@{host}/{database}"
    )


def normalize_database_uri(uri: str) -> str:
    """
  Normalize DB URL for production + eventlet/pymysql.

  - ``localhost`` → ``127.0.0.1`` (TCP; avoids unix-socket ECONNRESET with green threads)
  - ensure ``charset=utf8mb4`` on MySQL URLs
    """
    if not uri:
        return uri

    normalized = uri.replace("@localhost/", "@127.0.0.1/").replace("@localhost:", "@127.0.0.1:")
    if not normalized.startswith("mysql"):
        return normalized

    parsed = urlparse(normalized)
    query = parse_qs(parsed.query, keep_blank_values=True)
    query.setdefault("charset", ["utf8mb4"])
    new_query = urlencode({k: v[0] for k, v in query.items()})
    return urlunparse(parsed._replace(query=new_query))


def resolve_database_uri() -> str:
    load_project_env()
    explicit = (
        os.getenv("DATABASE_URL")
        or os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DEFAULT_MYSQL_URI")
    )
    if explicit:
        return normalize_database_uri(explicit)
    return normalize_database_uri(build_mysql_uri())


def sqlalchemy_engine_options() -> Dict[str, Any]:
    uri = resolve_database_uri()
    use_eventlet_pool = os.getenv("MUSICCHAIN_EVENTLET_DB", "").lower() in ("1", "true", "yes")
    if not use_eventlet_pool:
        use_eventlet_pool = os.getenv("MUSICCHAIN_PROD", "").lower() in ("1", "true", "yes")
    if not use_eventlet_pool:
        try:
            from eventlet.patcher import is_monkey_patched

            use_eventlet_pool = is_monkey_patched("socket")
        except ImportError:
            use_eventlet_pool = False

    if use_eventlet_pool:
        # QueuePool uses threading locks that break under green threads unless fully
        # greened — NullPool avoids "cannot notify on un-acquired lock" at teardown.
        from sqlalchemy.pool import NullPool

        logger.info("SQLAlchemy engine: NullPool (eventlet / green-thread mode)")
        options: Dict[str, Any] = {
            "poolclass": NullPool,
            "pool_pre_ping": True,
        }
    else:
        options = {
            "pool_pre_ping": True,
            "pool_recycle": int(os.getenv("SQLALCHEMY_POOL_RECYCLE", "1800")),
            "pool_size": int(os.getenv("SQLALCHEMY_POOL_SIZE", "10")),
            "max_overflow": int(os.getenv("SQLALCHEMY_MAX_OVERFLOW", "20")),
        }
    if uri.startswith("mysql"):
        options.setdefault("connect_args", {})
        options["connect_args"].update(
            {
                "connect_timeout": int(os.getenv("MYSQL_CONNECT_TIMEOUT", "10")),
                "read_timeout": int(os.getenv("MYSQL_READ_TIMEOUT", "30")),
                "write_timeout": int(os.getenv("MYSQL_WRITE_TIMEOUT", "30")),
            }
        )
    return options


def apply_database_config(app) -> str:
    uri = resolve_database_uri()
    app.config["SQLALCHEMY_DATABASE_URI"] = uri
    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = sqlalchemy_engine_options()
    app.config.setdefault("TIMEZONE", "Europe/Berlin")
    return uri


def register_mysql_utc_session(app, db) -> None:
    """
    Keep MySQL/MariaDB session timestamps in UTC; Berlin calendar boundaries
    are applied in Python when building query filters.
    """
    uri = resolve_database_uri()
    if not uri.startswith("mysql"):
        return

    with app.app_context():
        engine = db.engine

    @event.listens_for(engine, "connect", insert=True)
    def _set_mysql_session_utc(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("SET time_zone = '+00:00'")
        finally:
            cursor.close()

    logger.debug("Registered MySQL session time_zone=UTC on connect")
