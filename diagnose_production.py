#!/usr/bin/env python3
"""Quick production diagnostics — blueprints, DB columns, economic history imports."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    print("=== User lifecycle columns ===")
    try:
        import os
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
        print(f"  DB check failed: {exc}")

    print("\n=== Economic history imports ===")
    modules = [
        "musicchain.economics.birth_certificate",
        "musicchain.economics.inclusion_proof",
        "musicchain.economics.protocol_twin",
        "musicchain.models.economic_history_store",
        "routes.blockchain.economic_history_routes",
    ]
    for mod in modules:
        try:
            __import__(mod)
            print(f"  OK  {mod}")
        except Exception as exc:
            print(f"  FAIL {mod}: {exc}")

    print("\n=== Flask routes (economic-history) ===")
    try:
        from app_clean import create_app

        app = create_app()
        routes = sorted(
            r.rule for r in app.url_map.iter_rules() if "economic-history" in r.rule
        )
        if routes:
            for r in routes[:20]:
                print(f"  {r}")
            if len(routes) > 20:
                print(f"  ... +{len(routes) - 20} more")
        else:
            print("  NO economic-history routes registered (blueprint import failed)")
    except Exception as exc:
        print(f"  App load failed: {exc}")

    print("\n=== User query smoke test ===")
    try:
        from app_clean import create_app
        from blockchain_models import User
        from extensions import db

        app = create_app()
        with app.app_context():
            row = db.session.query(User.id).limit(1).first()
            print(f"  OK  User query works (sample id={row[0] if row else None})")
    except Exception as exc:
        print(f"  FAIL User query: {exc}")
        print("  → Run: venv3/bin/python scripts/ensure_user_lifecycle_columns.py")
        print("  → Or:  mysql ... < scripts/add_user_lifecycle_columns.sql")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
