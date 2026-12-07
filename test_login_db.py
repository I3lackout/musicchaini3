#!/usr/bin/env python3
"""Smoke-test DB + login query on production (run on VPS)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Match production boot order
os.environ.setdefault("MUSICCHAIN_EVENTLET_DB", "1")
os.environ.setdefault("MUSICCHAIN_PROD", "1")

try:
    import eventlet

    eventlet.monkey_patch(thread=True)
except ImportError:
    pass


def main() -> int:
    email = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    print("=== DB columns ===")
    try:
        import pymysql
        from application.database_config import load_project_env

        load_project_env()
        db = os.getenv("DB_NAME", os.getenv("MYSQL_DATABASE", "MusicChainDatabase"))
        conn = pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            user=os.getenv("DB_USER", os.getenv("MYSQL_USER", "MusicChainiThreeUser")),
            password=os.getenv("DB_PASSWORD", os.getenv("MYSQL_PASSWORD", "")),
            database=db,
        )
        cur = conn.cursor()
        for col in (
            "economic_node_state",
            "economic_node_state_at",
            "inactivity_warning_sent_at",
            "soft_disabled_at",
            "freebie_claimed_at",
        ):
            cur.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='user' AND COLUMN_NAME=%s",
                (db, col),
            )
            print(f"  {'OK' if cur.fetchone()[0] else 'MISSING':8} user.{col}")
        conn.close()
    except Exception as exc:
        print(f"  FAIL: {exc}")
        return 1

    print("\n=== SQLAlchemy engine ===")
    from app_clean import app
    from extensions import db

    with app.app_context():
        pool = db.engine.pool.__class__.__name__
        print(f"  pool: {pool}")
        print("\n=== User query ===")
        from blockchain_models import User
        from routes.auth.auth_routes import _find_user_by_email

        try:
            if email:
                row = _find_user_by_email(email)
                print(f"  lookup {email!r}: {'found id=' + str(row.id) if row else 'not found'}")
            else:
                row = db.session.query(User.id).limit(1).first()
                print(f"  sample user id: {row[0] if row else None}")
        except Exception as exc:
            print(f"  FAIL User query: {exc}")
            return 1

    print("\nOK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
