#!/usr/bin/env python3
"""Database migration script to add K-DJ metadata columns to track table."""

import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db


def _add_column(sql: str, exists_hints: tuple[str, ...]) -> None:
    try:
        with db.engine.connect() as conn:
            conn.execute(db.text(sql))
        print(f"✅ {sql.strip()}")
    except Exception as e:
        msg = str(e)
        if any(hint in msg for hint in exists_hints):
            print(f"⚠️  Column already exists: {sql.split('ADD COLUMN', 1)[-1].strip()}")
        else:
            print(f"❌ Error running: {sql.strip()}\n   -> {e}")


def add_track_kdj_columns() -> None:
    with app.app_context():
        print("🔧 Adding K-DJ columns to track table...")

        _add_column(
            "ALTER TABLE track ADD COLUMN bpm INTEGER DEFAULT NULL",
            ("Duplicate column name", "duplicate column name", "already exists"),
        )
        _add_column(
            "ALTER TABLE track ADD COLUMN energy INTEGER DEFAULT NULL",
            ("Duplicate column name", "duplicate column name", "already exists"),
        )
        _add_column(
            "ALTER TABLE track ADD COLUMN mood_tag VARCHAR(64) DEFAULT NULL",
            ("Duplicate column name", "duplicate column name", "already exists"),
        )

        db.session.commit()
        print("🎉 K-DJ track migration completed")


if __name__ == "__main__":
    add_track_kdj_columns()
