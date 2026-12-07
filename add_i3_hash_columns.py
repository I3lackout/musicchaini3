#!/usr/bin/env python3
"""
Migration: add hash column to I3 pipeline tables (i3_subblock, itc_subblock, i3_block, i3_main_block).

Models in i3_blockchain_pipeline.py expect these columns; production may only have previous_hash.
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

TABLES = ("i3_subblock", "itc_subblock", "i3_block", "i3_main_block")


def _column_exists(cursor, table_name: str, column_name: str) -> bool:
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
        """,
        (DB_CONFIG["database"], table_name, column_name),
    )
    return cursor.fetchone()[0] > 0


def add_hash_columns() -> bool:
    try:
        connection = pymysql.connect(**DB_CONFIG)
        cursor = connection.cursor()
        ok = True

        for table in TABLES:
            if _column_exists(cursor, table, "hash"):
                print(f"✅ Column 'hash' already exists on {table}")
                continue
            cursor.execute(
                f"ALTER TABLE {table} ADD COLUMN hash VARCHAR(255) NULL"
            )
            connection.commit()
            print(f"✅ Added 'hash' column to {table} at {datetime.now()}")

            if not _column_exists(cursor, table, "hash"):
                print(f"❌ Verification failed for {table}.hash")
                ok = False

        cursor.close()
        connection.close()
        return ok
    except Exception as exc:
        print(f"❌ Error adding hash columns: {exc}")
        if "connection" in locals():
            connection.rollback()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Migration: add hash columns to I3 pipeline tables")
    print("=" * 60)
    sys.exit(0 if add_hash_columns() else 1)
