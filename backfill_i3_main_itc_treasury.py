#!/usr/bin/env python3
"""
Backfill I3 main-block ITC treasury credits, transactions_json, and pack pending I3Blocks.

Use when main blocks were created without crediting musicchain_balance_itc (+13 each)
or without the full transaction ledger (13 x i3_block_include + treasury_credit).
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from application.database_config import load_project_env

load_project_env()


def _ensure_musicchain(session):
    from blockchain_models import MusicChain

    musicchain = MusicChain.query.first()
    if not musicchain:
        musicchain = MusicChain()
        session.add(musicchain)
        session.flush()
    return musicchain


def _load_main_i3_blocks(session, main_block):
    from i3_blockchain_pipeline import I3Block, ITC_BLOCKS_PER_MAIN_BLOCK
    from routes.blockchain.i3_db_compat import normalize_json_id_list

    block_ids = normalize_json_id_list(getattr(main_block, "i3_block_ids", []))
    blocks = []
    if block_ids:
        blocks = (
            I3Block.query.filter(I3Block.id.in_(block_ids))
            .order_by(I3Block.block_index.asc())
            .all()
        )
    if len(blocks) < ITC_BLOCKS_PER_MAIN_BLOCK:
        blocks = (
            I3Block.query.filter(I3Block.i3_main_block_id == main_block.id)
            .order_by(I3Block.block_index.asc())
            .all()
        )
    return blocks


def backfill_missing_treasury_and_transactions(session, dry_run: bool) -> tuple[int, int]:
    from i3_blockchain_pipeline import (
        I3MainBlock,
        ITC_BLOCKS_PER_MAIN_BLOCK,
        build_i3_main_block_transactions,
        is_i3_main_transactions_complete,
    )

    musicchain = _ensure_musicchain(session)
    mains = I3MainBlock.query.order_by(I3MainBlock.main_index.asc()).all()
    if not mains:
        print("No I3 main blocks found.")
        return 0, 0

    treasury_credited = 0
    transactions_rebuilt = 0

    for main in mains:
        needs_treasury = main.transactions_json is None
        needs_transactions = not is_i3_main_transactions_complete(main.transactions_json)
        if not needs_treasury and not needs_transactions:
            continue

        blocks = _load_main_i3_blocks(session, main)
        if len(blocks) < ITC_BLOCKS_PER_MAIN_BLOCK:
            print(
                f"Main #{main.main_index} (id={main.id}): "
                f"only {len(blocks)}/{ITC_BLOCKS_PER_MAIN_BLOCK} I3Blocks found — skipping"
            )
            continue

        aggregated_tx = build_i3_main_block_transactions(
            blocks, main.main_index, main.created_at
        )
        before = float(musicchain.musicchain_balance_itc or 0)
        after = before + ITC_BLOCKS_PER_MAIN_BLOCK if needs_treasury else before

        actions = []
        if needs_treasury:
            actions.append(f"treasury ITC {before} -> {after}")
        if needs_transactions:
            actions.append(f"transactions_json -> {len(aggregated_tx)} entries")

        print(f"Main #{main.main_index} (id={main.id}): {', '.join(actions)}")

        if dry_run:
            if needs_treasury:
                treasury_credited += 1
            if needs_transactions:
                transactions_rebuilt += 1
            continue

        if needs_treasury:
            musicchain.musicchain_balance_itc = after
            treasury_credited += 1

        main.itc_minted = Decimal(str(ITC_BLOCKS_PER_MAIN_BLOCK))
        main.transactions_json = aggregated_tx
        if not main.hash:
            main.hash = f"i3-main-block_{main.main_index}"
        if needs_transactions:
            transactions_rebuilt += 1

    if not dry_run and (treasury_credited or transactions_rebuilt):
        session.commit()
    return treasury_credited, transactions_rebuilt


def pack_pending_main_blocks(session, dry_run: bool) -> int:
    from i3_blockchain_pipeline import I3Block, ITC_BLOCKS_PER_MAIN_BLOCK, create_main_itc_blocks

    pending = (
        I3Block.query.filter(I3Block.i3_main_block_id.is_(None))
        .order_by(I3Block.block_index.asc())
        .count()
    )
    packable = pending // ITC_BLOCKS_PER_MAIN_BLOCK
    print(f"Pending I3Blocks: {pending} ({packable} full main block(s) available)")
    if packable <= 0:
        return 0
    if dry_run:
        return packable
    create_main_itc_blocks(session)
    return packable


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report actions without writing to the database",
    )
    parser.add_argument(
        "--treasury-only",
        action="store_true",
        help="Only backfill treasury + transactions on existing main blocks",
    )
    parser.add_argument(
        "--pack-only",
        action="store_true",
        help="Only pack pending I3Blocks into new main blocks",
    )
    args = parser.parse_args()

    from app_clean import app
    from extensions import db

    with app.app_context():
        print(f"I3 main-block ITC backfill started at {datetime.utcnow().isoformat()}Z")
        if args.dry_run:
            print("DRY RUN — no database writes")

        treasury_count = 0
        transactions_count = 0
        pack_count = 0

        if not args.pack_only:
            treasury_count, transactions_count = backfill_missing_treasury_and_transactions(
                db.session, args.dry_run
            )
        if not args.treasury_only:
            pack_count = pack_pending_main_blocks(db.session, args.dry_run)

        print(
            f"Done. treasury_backfilled={treasury_count} "
            f"transactions_rebuilt={transactions_count} "
            f"main_blocks_packed={pack_count}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
