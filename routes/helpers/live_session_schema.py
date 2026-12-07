"""Live session table schema helpers (monolith-compatible)."""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text

from blockchain_models import LiveSession, db

logger = logging.getLogger(__name__)


def ensure_live_session_columns() -> None:
    """Add live streaming helper columns to live_session if missing."""
    try:
        engine = db.engine
        inspector = inspect(engine)
        table_name = LiveSession.__table__.name
        columns = {col["name"] for col in inspector.get_columns(table_name)}

        required = {
            "media_filename": "ALTER TABLE {table} ADD COLUMN media_filename VARCHAR(255)",
            "media_mime": "ALTER TABLE {table} ADD COLUMN media_mime VARCHAR(120)",
            "media_kind": "ALTER TABLE {table} ADD COLUMN media_kind VARCHAR(16) DEFAULT 'video'",
            "host_stream_enabled": "ALTER TABLE {table} ADD COLUMN host_stream_enabled BOOLEAN DEFAULT 0",
            "ingest_url": "ALTER TABLE {table} ADD COLUMN ingest_url VARCHAR(512)",
            "ingest_key": "ALTER TABLE {table} ADD COLUMN ingest_key VARCHAR(64)",
            "user_id": "ALTER TABLE {table} ADD COLUMN user_id BIGINT",
            "ended_at": "ALTER TABLE {table} ADD COLUMN ended_at DATETIME",
            "is_live": "ALTER TABLE {table} ADD COLUMN is_live BOOLEAN DEFAULT 0",
            "pipeline_status": "ALTER TABLE {table} ADD COLUMN pipeline_status VARCHAR(32) DEFAULT 'inactive'",
            "record_session": "ALTER TABLE {table} ADD COLUMN record_session BOOLEAN DEFAULT 1",
        }

        with engine.begin() as conn:
            for column_name, ddl in required.items():
                if column_name not in columns:
                    conn.execute(text(ddl.format(table=table_name)))
                    logger.info("Added live_session column: %s", column_name)
    except Exception:
        logger.exception("Failed to ensure live_session columns exist")
