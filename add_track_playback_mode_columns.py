#!/usr/bin/env python3
"""
Migration: add playback_mode and video_resolution columns to track table.

playback_mode: 'audio' | 'video' | 'both'
video_resolution: '480p' | '720p' | '1080p' | '2k' | '4k' (nullable)
"""
import os
import sys
from datetime import datetime

import pymysql

from application.database_config import load_project_env

load_project_env()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", os.getenv("MYSQL_HOST", "127.0.0.1")),
    "user": os.getenv("DB_USER", os.getenv("MYSQL_USER", "MusicChainiThreeUser")),
    "password": os.getenv("DB_PASSWORD", os.getenv("MYSQL_PASSWORD", "")),
    "database": os.getenv("DB_NAME", os.getenv("MYSQL_DATABASE", "MusicChainDatabase")),
}

COLUMNS = (
    ("playback_mode", "VARCHAR(10) NULL"),
    ("video_resolution", "VARCHAR(16) NULL"),
)


def _column_exists(cursor, column_name: str) -> bool:
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = 'track'
          AND COLUMN_NAME = %s
        """,
        (DB_CONFIG["database"], column_name),
    )
    return cursor.fetchone()[0] > 0


def add_playback_columns() -> bool:
    try:
        connection = pymysql.connect(**DB_CONFIG)
        cursor = connection.cursor()
        ok = True

        for col_name, col_def in COLUMNS:
            if _column_exists(cursor, col_name):
                print(f"✅ Column '{col_name}' already exists on track")
                continue
            cursor.execute(f"ALTER TABLE track ADD COLUMN {col_name} {col_def}")
            connection.commit()
            print(f"✅ Added '{col_name}' to track at {datetime.now()}")
            if not _column_exists(cursor, col_name):
                print(f"❌ Verification failed for track.{col_name}")
                ok = False

        # Backfill legacy rows
        cursor.execute(
            """
            UPDATE track
            SET playback_mode = 'video'
            WHERE playback_mode IS NULL
              AND video_filename IS NOT NULL
              AND video_filename != ''
              AND (audio_filename IS NULL OR audio_filename = '')
            """
        )
        cursor.execute(
            """
            UPDATE track
            SET playback_mode = 'both'
            WHERE playback_mode IS NULL
              AND video_filename IS NOT NULL
              AND video_filename != ''
              AND audio_filename IS NOT NULL
              AND audio_filename != ''
            """
        )
        cursor.execute(
            """
            UPDATE track
            SET playback_mode = 'audio'
            WHERE playback_mode IS NULL
            """
        )
        connection.commit()
        print("✅ Backfilled playback_mode for existing tracks")

        cursor.close()
        connection.close()
        return ok
    except Exception as exc:
        print(f"❌ Error adding playback columns: {exc}")
        if "connection" in locals():
            connection.rollback()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Migration: add playback_mode columns to track")
    print("=" * 60)
    sys.exit(0 if add_playback_columns() else 1)
