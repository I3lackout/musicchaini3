#!/usr/bin/env python3
"""
Ensure economic history tables + optional chunk identity columns + backfill.

  python scripts/ensure_economic_history_tables.py
  python scripts/ensure_economic_history_tables.py --backfill-main-blocks
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


CHUNK_COLUMNS = (
    ("previous_chunk_hash", "VARCHAR(64) NULL"),
    ("chunk_hash", "VARCHAR(64) NULL"),
    ("state_before_json", "JSON NULL"),
    ("state_after_json", "JSON NULL"),
    ("operations_json", "JSON NULL"),
    ("interaction_hashes_json", "JSON NULL"),
)

TRACKER_COLUMNS = (
    ("interaction_hashes_json", "JSON NULL"),
)

CERT_COLUMNS = (
    ("settlement_epoch_id", "BIGINT NULL"),
    ("certificate_serial", "VARCHAR(32) NULL"),
)

SETTLEMENT_COLUMNS = (
    ("lifecycle_state", "VARCHAR(32) NOT NULL DEFAULT 'created'"),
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


def ensure_tables() -> bool:
    from app_clean import create_app
    from extensions import db
    from musicchain.models.economic_history_store import (
        EthereumSettlementEpoch,
        ITCBirthCertificate,
    )
    from sqlalchemy import inspect

    app = create_app()
    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        names = set(inspector.get_table_names())
        ok = ITCBirthCertificate.__tablename__ in names
        ok = ok and EthereumSettlementEpoch.__tablename__ in names
        print("OK  itc_birth_certificate" if ITCBirthCertificate.__tablename__ in names else "FAIL itc_birth_certificate missing")
        print("OK  ethereum_settlement_epoch" if EthereumSettlementEpoch.__tablename__ in names else "FAIL ethereum_settlement_epoch missing")
        return ok


def ensure_chunk_columns() -> bool:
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
    ok = True
    for column, ddl in CHUNK_COLUMNS:
        if _column_exists(cursor, database, "ix3_chunk_record", column):
            print(f"OK  ix3_chunk_record.{column}")
            continue
        cursor.execute(f"ALTER TABLE ix3_chunk_record ADD COLUMN {column} {ddl}")
        connection.commit()
        print(f"ADD ix3_chunk_record.{column}")
        if not _column_exists(cursor, database, "ix3_chunk_record", column):
            print(f"FAIL ix3_chunk_record.{column}")
            ok = False
    cursor.close()
    connection.close()
    return ok


def ensure_certificate_columns() -> bool:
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
    ok = True
    for column, ddl in CERT_COLUMNS:
        if _column_exists(cursor, database, "itc_birth_certificate", column):
            print(f"OK  itc_birth_certificate.{column}")
            continue
        cursor.execute(f"ALTER TABLE itc_birth_certificate ADD COLUMN {column} {ddl}")
        connection.commit()
        print(f"ADD itc_birth_certificate.{column}")
    cursor.close()
    connection.close()
    return ok


def ensure_tracker_columns() -> bool:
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
    for column, ddl in TRACKER_COLUMNS:
        if _column_exists(cursor, database, "ix3_chunk_tracker", column):
            print(f"OK  ix3_chunk_tracker.{column}")
            continue
        cursor.execute(f"ALTER TABLE ix3_chunk_tracker ADD COLUMN {column} {ddl}")
        connection.commit()
        print(f"ADD ix3_chunk_tracker.{column}")
    cursor.close()
    connection.close()
    return True


def backfill_certificate_lineage_hashes() -> int:
    from app_clean import create_app
    from extensions import db
    from i3_blockchain_pipeline import I3MainBlock
    from musicchain.economics.birth_certificate import build_main_block_manifest
    from musicchain.models.economic_history_store import ITCBirthCertificate

    app = create_app()
    updated = 0
    with app.app_context():
        for cert in db.session.query(ITCBirthCertificate).all():
            manifest = dict(cert.manifest_json or {})
            if manifest.get("lineage_hashes"):
                continue
            main_block = db.session.get(I3MainBlock, cert.main_block_id)
            if not main_block:
                continue
            block_ids = main_block.i3_block_ids or []
            from i3_blockchain_pipeline import I3Block

            i3_blocks = []
            if block_ids:
                i3_blocks = (
                    db.session.query(I3Block)
                    .filter(I3Block.id.in_([int(x) for x in block_ids]))
                    .order_by(I3Block.block_index.asc())
                    .all()
                )
            rebuilt = build_main_block_manifest(db.session, main_block, i3_blocks)
            manifest["lineage_hashes"] = rebuilt.get("lineage_hashes") or {}
            cert.manifest_json = manifest
            updated += 1
        db.session.commit()
    print(f"Backfilled lineage_hashes on {updated} certificate(s)")
    return updated


def ensure_settlement_columns() -> bool:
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
    ok = True
    for column, ddl in SETTLEMENT_COLUMNS:
        if _column_exists(cursor, database, "ethereum_settlement_epoch", column):
            print(f"OK  ethereum_settlement_epoch.{column}")
            continue
        cursor.execute(f"ALTER TABLE ethereum_settlement_epoch ADD COLUMN {column} {ddl}")
        connection.commit()
        print(f"ADD ethereum_settlement_epoch.{column}")
    cursor.close()
    connection.close()
    return ok


def backfill_certificate_serials() -> int:
    from app_clean import create_app
    from extensions import db
    from musicchain.economics.certificate_identity import format_certificate_serial
    from musicchain.models.economic_history_store import ITCBirthCertificate

    app = create_app()
    updated = 0
    with app.app_context():
        rows = (
            db.session.query(ITCBirthCertificate)
            .filter(ITCBirthCertificate.certificate_serial.is_(None))
            .order_by(ITCBirthCertificate.main_index.asc())
            .all()
        )
        for row in rows:
            serial = format_certificate_serial(row.main_index, row.created_at)
            row.certificate_serial = serial
            manifest = dict(row.manifest_json or {})
            manifest["certificate_serial"] = serial
            row.manifest_json = manifest
            updated += 1
        db.session.commit()
    print(f"Backfilled {updated} certificate serial(s)")
    return updated


def backfill_settlement_lifecycle() -> int:
    from app_clean import create_app
    from extensions import db
    from musicchain.economics.settlement_lifecycle import normalize_lifecycle_state
    from musicchain.models.economic_history_store import EthereumSettlementEpoch

    app = create_app()
    updated = 0
    with app.app_context():
        rows = db.session.query(EthereumSettlementEpoch).all()
        for row in rows:
            state = normalize_lifecycle_state(row.lifecycle_state, row.anchor_status)
            if row.lifecycle_state != state or row.anchor_status != state:
                row.lifecycle_state = state
                row.anchor_status = state
                updated += 1
        db.session.commit()
    print(f"Normalized {updated} settlement lifecycle state(s)")
    return updated


def run_settlements(anchor: bool = True) -> int:
    from app_clean import create_app
    from extensions import db
    from musicchain.economics.ethereum_settlement import run_due_settlements

    app = create_app()
    with app.app_context():
        settled = run_due_settlements(db.session, anchor=anchor)
        db.session.commit()
    print(f"Settled epochs: {settled}")
    return len(settled)


def backfill_main_blocks(limit: int = 100) -> int:
    from app_clean import create_app
    from extensions import db
    from i3_blockchain_pipeline import I3MainBlock
    from musicchain.economics.birth_certificate import issue_birth_certificate
    from musicchain.models.economic_history_store import ITCBirthCertificate

    app = create_app()
    issued = 0
    with app.app_context():
        existing = {
            row[0]
            for row in db.session.query(ITCBirthCertificate.main_block_id).all()
            if row[0]
        }
        query = db.session.query(I3MainBlock).order_by(I3MainBlock.main_index.asc())
        if existing:
            query = query.filter(~I3MainBlock.id.in_(existing))
        for main_block in query.limit(limit).all():
            cert = issue_birth_certificate(db.session, main_block)
            if cert:
                issued += 1
        db.session.commit()
    print(f"Backfilled {issued} birth certificate(s)")
    return issued


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backfill-main-blocks", action="store_true")
    parser.add_argument("--run-settlements", action="store_true")
    parser.add_argument("--no-anchor", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()

    ok = ensure_tables()
    try:
        ok = ensure_chunk_columns() and ok
    except Exception as exc:
        print(f"WARN chunk column migration skipped: {exc}")
    try:
        ok = ensure_tracker_columns() and ok
    except Exception as exc:
        print(f"WARN tracker column migration skipped: {exc}")
    try:
        ok = ensure_certificate_columns() and ok
    except Exception as exc:
        print(f"WARN certificate column migration skipped: {exc}")
    try:
        ok = ensure_settlement_columns() and ok
    except Exception as exc:
        print(f"WARN settlement column migration skipped: {exc}")

    backfill_certificate_serials()
    backfill_settlement_lifecycle()
    backfill_certificate_lineage_hashes()

    if args.backfill_main_blocks:
        backfill_main_blocks(limit=args.limit)
    if args.run_settlements:
        run_settlements(anchor=not args.no_anchor)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
