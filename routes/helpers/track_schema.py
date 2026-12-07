"""Track table schema helpers — playback_mode columns for upload/library."""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text

from blockchain_models import Track, db

logger = logging.getLogger(__name__)

_PLAYBACK_COLUMNS = {
    "playback_mode": "ALTER TABLE {table} ADD COLUMN playback_mode VARCHAR(10) NULL",
    "video_resolution": "ALTER TABLE {table} ADD COLUMN video_resolution VARCHAR(16) NULL",
}


def ensure_track_playback_mode_columns() -> None:
    """Add playback_mode / video_resolution to track if missing (MySQL + SQLite)."""
    try:
        engine = db.engine
        inspector = inspect(engine)
        table_name = Track.__table__.name
        columns = {col["name"] for col in inspector.get_columns(table_name)}

        added = []
        with engine.begin() as conn:
            for column_name, ddl in _PLAYBACK_COLUMNS.items():
                if column_name in columns:
                    continue
                conn.execute(text(ddl.format(table=table_name)))
                added.append(column_name)
                logger.info("Added track column: %s", column_name)

        if not added:
            return

        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE {table}
                    SET playback_mode = 'video'
                    WHERE playback_mode IS NULL
                      AND video_filename IS NOT NULL
                      AND video_filename != ''
                      AND (audio_filename IS NULL OR audio_filename = '')
                    """.format(table=table_name)
                )
            )
            conn.execute(
                text(
                    """
                    UPDATE {table}
                    SET playback_mode = 'both'
                    WHERE playback_mode IS NULL
                      AND video_filename IS NOT NULL
                      AND video_filename != ''
                      AND audio_filename IS NOT NULL
                      AND audio_filename != ''
                    """.format(table=table_name)
                )
            )
            conn.execute(
                text(
                    """
                    UPDATE {table}
                    SET playback_mode = 'audio'
                    WHERE playback_mode IS NULL
                    """.format(table=table_name)
                )
            )
        logger.info("Backfilled playback_mode on track (%s)", ", ".join(added))
    except Exception:
        logger.exception("Failed to ensure track playback_mode columns")
