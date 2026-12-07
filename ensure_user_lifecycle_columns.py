#!/usr/bin/env python3
"""Add economic-node lifecycle columns + backfill states."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

USER_COLUMNS = (
    ("economic_node_state", "VARCHAR(32) NOT NULL DEFAULT 'ghost'"),
    ("economic_node_state_at", "DATETIME NULL"),
    ("inactivity_warning_sent_at", "DATETIME NULL"),
    ("soft_disabled_at", "DATETIME NULL"),
    ("freebie_claimed_at", "DATETIME NULL"),
)


def _column_exists(cursor, database: str, table: str, column: str) -> bool:
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
        """,
        (database, table, column),
    )
    return bool(cursor.fetchone()[0])


def ensure_columns() -> bool:
    import os

    import pymysql

    from application.database_config import load_project_env

    load_project_env()
    database = os.getenv("DB_NAME", os.getenv("MYSQL_DATABASE", "MusicChainDatabase"))
    config = {
        "host": os.getenv("DB_HOST", os.getenv("MYSQL_HOST", "127.0.0.1")),
        "user": os.getenv("DB_USER", os.getenv("MYSQL_USER", "MusicChainiThreeUser")),
        "password": os.getenv("DB_PASSWORD", os.getenv("MYSQL_PASSWORD", "")),
        "database": database,
    }
    connection = pymysql.connect(**config)
    cursor = connection.cursor()
    for column, ddl in USER_COLUMNS:
        if _column_exists(cursor, database, "user", column):
            print(f"OK  user.{column}")
            continue
        cursor.execute(f"ALTER TABLE user ADD COLUMN {column} {ddl}")
        connection.commit()
        print(f"ADD user.{column}")
    cursor.close()
    connection.close()
    return True


def backfill_states(batch: int = 500) -> int:
    from datetime import datetime

    from app_clean import create_app
    from blockchain_models import User
    from extensions import db
    from musicchain.users.economic_node import ACTIVE, GHOST, classify_economic_node, has_economic_participation

    app = create_app()
    updated = 0
    with app.app_context():
        rows = (
            db.session.query(User)
            .filter((User.economic_node_state.is_(None)) | (User.economic_node_state == ""))
            .limit(batch)
            .all()
        )
        if not rows:
            rows = db.session.query(User).limit(batch).all()
        for user in rows:
            state = classify_economic_node(user)
            if not getattr(user, "economic_node_state", None):
                user.economic_node_state = state
                user.economic_node_state_at = datetime.utcnow()
                updated += 1
            if has_economic_participation(user) and not getattr(user, "freebie_claimed_at", None):
                from musicchain.users.economic_node import has_claimed_freebies
                if has_claimed_freebies(user):
                    user.freebie_claimed_at = user.signed_up_at or datetime.utcnow()
            if state == ACTIVE and user.economic_node_state == GHOST:
                user.economic_node_state = ACTIVE
                updated += 1
        db.session.commit()
    print(f"Backfilled {updated} user economic-node state(s)")
    return updated


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backfill", action="store_true")
    parser.add_argument("--limit", type=int, default=2000)
    args = parser.parse_args()
    ensure_columns()
    if args.backfill:
        backfill_states(batch=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
