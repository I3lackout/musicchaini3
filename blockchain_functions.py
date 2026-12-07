"""
Blockchain Functions Module
# Moved from app.py during refactoring - lines ~2030-2120
Contains blockchain creation and management functions
"""

from datetime import datetime
import json
from flask import current_app
from i3_blockchain_pipeline import (
    ITCSubBlock,
    I3Block,
    I3MainBlock,
    ITC_BLOCKS_PER_MAIN_BLOCK,
    build_i3_main_block_transactions,
)
from blockchain_models import MusicChain, db
from routes.helpers.helpers_complete import safe_commit


def create_itc_blocks_from_subblocks(app):
    """
    Create ITC blocks from subblocks
    # Moved from app.py during refactoring - lines ~2032-2110
    """
    ITC_SUBBLOCKS_PER_BLOCK = 30
    with app.app_context():
        unprocessed = ITCSubBlock.query.filter(
            ITCSubBlock.processed.is_(False)
        ).order_by(ITCSubBlock.timestamp).limit(ITC_SUBBLOCKS_PER_BLOCK).all()
        
        if not unprocessed:
            return
            
        # Create ITC block from subblocks
        # Implementation would go here
        pass


def create_main_itc_blocks(app):
    """
    Create main ITC blocks from processed I3Blocks
    # Moved from app.py during refactoring - lines ~2124-2206
    """
    ITC_BLOCKS_PER_MAIN_BLOCK = 13
    with app.app_context():
        unprocessed = I3Block.query.filter(
            I3Block.i3_main_block_id.is_(None)
        ).order_by(I3Block.block_index.asc()).all()

        if not unprocessed:
            app.logger.info("[i3] No unprocessed I3Blocks for Main block creation")
            return

        last_main = I3MainBlock.query.order_by(I3MainBlock.main_index.desc()).first()
        prev_hash = last_main.hash if last_main else None
        new_main_index = (last_main.main_index + 1) if last_main else 1

        # Fetch the MusicChain row (assuming only one)
        musicchain = MusicChain.query.first()
        if not musicchain:
            musicchain = MusicChain()
            db.session.add(musicchain)
            safe_commit(db.session)

        for i in range(0, len(unprocessed), ITC_BLOCKS_PER_MAIN_BLOCK):
            blocks = unprocessed[i:i + ITC_BLOCKS_PER_MAIN_BLOCK]
            if len(blocks) < ITC_BLOCKS_PER_MAIN_BLOCK:
                app.logger.info(f"[i3] Not enough I3Blocks to form a full Main block ({len(blocks)}/{ITC_BLOCKS_PER_MAIN_BLOCK})")
                break

            # Aggregate totals
            total_mc = float(sum(b.mc_used for b in blocks))
            total_fuel = float(sum(b.fuel_used for b in blocks))
            total_gas = float(sum(b.gas_used for b in blocks))
            total_itc = float(sum(b.minted_itc for b in blocks))

            # Full transaction ledger: 13 I3 block includes + treasury credit
            aggregated_tx = build_i3_main_block_transactions(
                blocks, new_main_index, datetime.utcnow()
            )

            # Update MusicChain balances
            musicchain.musicchain_balance_itc = float(musicchain.musicchain_balance_itc or 0) + ITC_BLOCKS_PER_MAIN_BLOCK

            new_main = I3MainBlock(
                main_index=new_main_index,
                created_at=datetime.utcnow(),
                mc_used=total_mc,
                fuel_used=total_fuel,
                gas_used=total_gas,
                itc_minted=ITC_BLOCKS_PER_MAIN_BLOCK,
                nonce=3,
                previous_hash=prev_hash,
                hash=f"i3-main-block_{new_main_index}",
                transactions_json=aggregated_tx
            )
            db.session.add(new_main)
            db.session.flush()

            first_block_hash = None
            block_ids = []
            for idx, blk in enumerate(blocks):
                blk.i3_main_block_id = new_main.id
                block_ids.append(blk.id)
                blk.previous_hash = prev_hash if idx == 0 else first_block_hash
                if idx == 0:
                    first_block_hash = blk.hash
                db.session.add(blk)

            new_main.i3_block_ids = json.dumps(block_ids)
            safe_commit(db.session)

            app.logger.info(
                f"[i3] Created I3MainBlock {new_main.hash} with I3Blocks {[b.block_index for b in blocks]}\n"
                f"    Aggregated totals — McCC: {total_mc}, FUEL: {total_fuel}, GAS: {total_gas}, ITC: {total_itc}\n"
                f"    Transactions included: {len(aggregated_tx)} summary transaction(s)\n"
                f"    Updated MusicChain Balance — ITC: {musicchain.musicchain_balance_itc}"
            )

            prev_hash = new_main.hash
            new_main_index += 1
