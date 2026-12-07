"""Track publish / privacy columns for TrustBlock Upload Eligibility."""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

_PUBLISH_READY: Optional[bool] = None


def reset_publish_column_cache() -> None:
    global _PUBLISH_READY
    _PUBLISH_READY = None


def track_publish_columns_ready() -> bool:
    """True when track.is_published exists in the live DB (cached)."""
    global _PUBLISH_READY
    if _PUBLISH_READY is not None:
        return _PUBLISH_READY
    try:
        from blockchain_models import Track, db

        cols = {c["name"] for c in inspect(db.engine).get_columns(Track.__table__.name)}
        _PUBLISH_READY = "is_published" in cols
    except Exception as exc:
        logger.debug("publish column probe failed: %s", exc)
        _PUBLISH_READY = False
    return bool(_PUBLISH_READY)


def ensure_track_publish_columns() -> None:
    """Add is_published / is_private so TrustBlock drafts don't 500 the site."""
    global _PUBLISH_READY
    try:
        from blockchain_models import Track, db

        engine = db.engine
        inspector = inspect(engine)
        table_name = Track.__table__.name
        columns = {col["name"] for col in inspector.get_columns(table_name)}
        dialect = engine.dialect.name

        if dialect == "sqlite":
            pub_ddl = f"ALTER TABLE {table_name} ADD COLUMN is_published BOOLEAN NOT NULL DEFAULT 1"
            priv_ddl = f"ALTER TABLE {table_name} ADD COLUMN is_private BOOLEAN NOT NULL DEFAULT 0"
        else:
            # MySQL / MariaDB
            pub_ddl = f"ALTER TABLE {table_name} ADD COLUMN is_published TINYINT(1) NOT NULL DEFAULT 1"
            priv_ddl = f"ALTER TABLE {table_name} ADD COLUMN is_private TINYINT(1) NOT NULL DEFAULT 0"

        with engine.begin() as conn:
            if "is_published" not in columns:
                conn.execute(text(pub_ddl))
                logger.info("Added track column: is_published")
            if "is_private" not in columns:
                conn.execute(text(priv_ddl))
                logger.info("Added track column: is_private")

        _PUBLISH_READY = True
    except Exception as exc:
        logger.warning("ensure_track_publish_columns failed: %s", exc)
        reset_publish_column_cache()


def ensure_user_trust_block_table() -> None:
    """Create user_trust_block if missing (append-only TrustBlock protocol)."""
    try:
        from blockchain_models import UserTrustBlock, db

        engine = db.engine
        inspector = inspect(engine)
        name = UserTrustBlock.__tablename__
        if name in inspector.get_table_names():
            return
        UserTrustBlock.__table__.create(bind=engine, checkfirst=True)
        logger.info("Created table %s", name)
    except Exception as exc:
        logger.warning("ensure_user_trust_block_table failed: %s", exc)


def filter_published_only(query):
    """Apply is_published==True only when both model attribute and DB column exist."""
    from blockchain_models import Track

    if not hasattr(Track, "is_published") or not track_publish_columns_ready():
        return query

    return query.filter(Track.is_published == True)  # noqa: E712
