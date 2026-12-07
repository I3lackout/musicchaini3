"""Notifications table schema helpers."""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text

from extensions import db

logger = logging.getLogger(__name__)


def ensure_notification_columns() -> None:
    """Add columns required for grouped / deduped system alerts."""
    try:
        engine = db.engine
        inspector = inspect(engine)
        if "notifications" not in inspector.get_table_names():
            logger.warning("notifications table missing — skipping column ensure")
            return

        columns = {col["name"] for col in inspector.get_columns("notifications")}
        dialect = engine.dialect.name

        additions: list[tuple[str, str]] = []
        if "notif_type" not in columns:
            additions.append(
                (
                    "notif_type",
                    "ALTER TABLE notifications ADD COLUMN notif_type VARCHAR(50) NOT NULL DEFAULT 'system'",
                )
            )
        if "message2" not in columns:
            additions.append(
                ("message2", "ALTER TABLE notifications ADD COLUMN message2 VARCHAR(255)")
            )
        if "group_key" not in columns:
            additions.append(
                ("group_key", "ALTER TABLE notifications ADD COLUMN group_key VARCHAR(100)")
            )
        if "count" not in columns:
            if dialect == "sqlite":
                ddl = (
                    "ALTER TABLE notifications ADD COLUMN count INTEGER NOT NULL DEFAULT 1"
                )
            else:
                ddl = (
                    "ALTER TABLE notifications ADD COLUMN count INTEGER NOT NULL DEFAULT 1"
                )
            additions.append(("count", ddl))
        if "pentablock_hash" not in columns:
            additions.append(
                ("pentablock_hash", "ALTER TABLE notifications ADD COLUMN pentablock_hash VARCHAR(128)")
            )

        if not additions:
            return

        with engine.begin() as conn:
            for column_name, ddl in additions:
                conn.execute(text(ddl))
                logger.info("Added notifications column: %s", column_name)
    except Exception:
        logger.exception("Failed to ensure notifications columns exist")
