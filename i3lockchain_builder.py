"""Build unified I3lockchain explorer context (ported from app_monolith)."""
import json
import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func

from extensions import db
from datetime_utils import utc_now_naive
from dateutil.parser import parse as parse_dt
from i3_blockchain_pipeline import (
    I3Block,
    I3MainBlock,
    I3SubBlock,
    ITCSubBlock,
    consolidate_min_hidden_subblocks,
)
from blockchain_models import (
    ActionBlock,
    BlockModel,
    MusicChain,
    TrackBlock,
    TransactionModel,
)

logger = logging.getLogger(__name__)

GENESIS_BLOCK_TYPES = {
    "genesis",
    "genesis pentablock",
    "genesis itcblock",
    "pentablock-genesis",
    "itc-genesis",
}
GENESIS_INDICES = {0, 1, 2}


def _is_genesis_block(block):
    if block.get("index") in GENESIS_INDICES and block.get("block_type") in GENESIS_BLOCK_TYPES:
        return True
    if block.get("index") in GENESIS_INDICES and block.get("block_type") in ("genesis", "pentablock-genesis", "itc-genesis"):
        return True
    return block.get("index") in GENESIS_INDICES


def normalize_subblock_ids(raw_ids):
    if not raw_ids:
        return []
    if isinstance(raw_ids, list):
        return [int(x) for x in raw_ids if str(x).isdigit()]
    if isinstance(raw_ids, str):
        try:
            return json.loads(raw_ids)
        except Exception:
            return [int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()]
    return []


def _itc_subblocks_for_i3_block(i3_block):
    """Resolve ITC subblocks via subblock_ids JSON or i3_block_id FK."""
    subblock_ids = normalize_subblock_ids(getattr(i3_block, "subblock_ids", []))
    subblocks = []
    if subblock_ids:
        subblocks = (
            ITCSubBlock.query.filter(ITCSubBlock.id.in_(subblock_ids))
            .order_by(ITCSubBlock.id.asc())
            .all()
        )
    if not subblocks and getattr(i3_block, "id", None):
        subblocks = (
            ITCSubBlock.query.filter_by(i3_block_id=i3_block.id)
            .order_by(ITCSubBlock.id.asc())
            .all()
        )
    return subblocks


def _serialize_itc_subblocks(subblocks):
    return [{
        "id": sb.id,
        "mc_used": float(sb.mc_used or 0),
        "fuel_used": float(sb.fuel_used or 0),
        "gas_used": float(sb.gas_used or 0),
    } for sb in subblocks]



def build_i3lockchain_context(page=1):
    title = "MusicChain - 🧱📎 I3lockchain 📎🧱"

    logging.info("=== I3lockchain_view START ===")
    
    # Pagination settings
    BLOCKS_PER_PAGE = 503

    # ----- Step 0: Consolidate hidden I3SubBlocks -----
    hidden_subblocks = (
        I3SubBlock.query
        .filter(
            (I3SubBlock.mc_used > 0)
            | (I3SubBlock.fuel_used > 0)
            | (I3SubBlock.gas_used > 0)
        )
        .order_by(I3SubBlock.id.asc())
        .all()
    )
    logging.debug(f"Hidden I3SubBlocks found: {len(hidden_subblocks)}")
    hidden_subblock_ids = [s.id for s in hidden_subblocks]
    if hidden_subblock_ids:
        logging.info(f"Consolidating hidden subblocks: {hidden_subblock_ids}")
        consolidate_min_hidden_subblocks(hidden_subblock_ids)

    # Pack ITC subblocks into I3 / main blocks when thresholds are met
    try:
        from i3_blockchain_pipeline import create_itc_blocks_from_subblocks, create_main_itc_blocks
        create_itc_blocks_from_subblocks()
        create_main_itc_blocks()
    except Exception as exc:
        logging.warning("ITC block packing skipped during I3lockchain build: %s", exc)

    # ----- Step 1: Fetch all blocks -----
    with db.session.no_autoflush:
        blocks = BlockModel.query.order_by(BlockModel.index.asc()).all()
        itc_subblocks = ITCSubBlock.query.order_by(ITCSubBlock.created_at.asc()).all()
        i3_blocks = I3Block.query.order_by(I3Block.created_at.asc()).all()
        main_i3_blocks = I3MainBlock.query.order_by(I3MainBlock.created_at.asc()).all()
        action_blocks = ActionBlock.query.order_by(ActionBlock.created_at.asc()).all()
        track_blocks = TrackBlock.query.order_by(TrackBlock.timestamp.asc()).all()

    logging.debug(f"BlockModel count: {len(blocks)}, ITCSubBlock count: {len(itc_subblocks)}, I3Block count: {len(i3_blocks)}, I3MainBlock count: {len(main_i3_blocks)}, ActionBlock count: {len(action_blocks)}, TrackBlock count: {len(track_blocks)}")

    # ----- Step 1b: Pending subblocks -----
    used_ids = set()
    for b in i3_blocks:
        for sb in _itc_subblocks_for_i3_block(b):
            used_ids.add(int(sb.id))
    pending_subblocks = [sb for sb in itc_subblocks if sb.id not in used_ids]
    logging.debug(f"Pending ITCSubBlocks: {[sb.id for sb in pending_subblocks]}")

    # ----- Step 2: Helper functions -----
    def safe_timestamp(ts):
        if isinstance(ts, datetime):
            return ts
        try:
            return parse_dt(ts)
        except Exception:
            logging.warning(f"Failed to parse timestamp: {ts}, using UTC now")
            return utc_now_naive()

    def wrap_block(b, block_type="standard", txs=None, extra=None):
        # Get the hash properly - for genesis blocks, use the actual hash from database
        block_hash = getattr(b, "hash", None)
        if not block_hash or block_hash == f"{block_type}_{getattr(b, 'id', '-')}":
            # Fallback to block_hash if hash is not available or is the fallback value
            block_hash = getattr(b, "block_hash", f"{block_type}_{getattr(b, 'id', '-')}")
        
        # Special handling for genesis blocks to ensure they get proper hash
        if block_type in ['genesis', 'pentablock-genesis', 'itc-genesis']:
            # For genesis blocks, prioritize the database hash
            db_hash = getattr(b, "hash", None)
            if db_hash and len(db_hash) > 20:  # Valid hash should be longer than 20 chars
                block_hash = db_hash
        
        # Get transactions explicitly if not provided
        if txs is None:
            from blockchain_models import TransactionModel
            block_id = getattr(b, "id", None)
            if block_id:
                txs = TransactionModel.query.filter_by(block_id=block_id).all()
            else:
                txs = []

            # Live session / pentablock blocks may store tx payloads in data JSON
            if not txs:
                raw_data = getattr(b, "data", None)
                if raw_data:
                    try:
                        parsed = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
                        if isinstance(parsed, list):
                            txs = parsed
                        elif isinstance(parsed, dict):
                            nested = parsed.get("transactions")
                            if isinstance(nested, list):
                                txs = nested
                    except Exception as parse_exc:
                        logging.debug("Could not parse block.data for txs: %s", parse_exc)
        
        d = {
            "index": getattr(b, "index", getattr(b, "block_index", getattr(b, "main_index", getattr(b, "id", "-")))),
            "block_type": block_type,
            "hash": block_hash,
            "timestamp": getattr(b, "timestamp", getattr(b, "created_at", utc_now_naive())),
            "nonce": getattr(b, "nonce", "-"),
            "previous_hash": getattr(b, "previous_hash", "-"),
            "transactions_rel": txs
        }
        
        # Add ActionBlock-specific fields if this is an ActionBlock
        if block_type in ['action-block', 'upload-block', 'governance-block']:
            d.update({
                "action_type": getattr(b, "action_type", None),
                "actor_user_id": getattr(b, "actor_user_id", None),
                "target_user_id": getattr(b, "target_user_id", None),
                "block_number": getattr(b, "block_number", None),
                "prev_hash": getattr(b, "prev_hash", None),
                "confirmation_hash": getattr(b, "confirmation_hash", None),
                "payload_json": getattr(b, "payload_json", None),
                "chain_effects_json": getattr(b, "chain_effects_json", None),
                "block_hash": getattr(b, "block_hash", None),
                "is_irreversible": getattr(b, "is_irreversible", True),
                "color": getattr(b, "color", "blue"),
                "ip_address": getattr(b, "ip_address", None),
                "user_agent": getattr(b, "user_agent", None)
            })
        
        d.update(extra or {})
        d.setdefault("subblocks", [])
        d.setdefault("source_i3_block_ids", [])
        d["is_phantom"] = getattr(b, "is_phantom", False)
        logging.debug(f"Wrapped block: {d['block_type']} #{d['index']} (phantom={d['is_phantom']})")
        return d

    unified_blocks = []

    # ----- Step 3: Wrap BlockModel blocks -----
    for b in blocks:
        wrapped = wrap_block(b, block_type=b.block_type)
        unified_blocks.append(wrapped)
        # Debug: Log genesis blocks
        if b.index in [0, 1, 2]:
            print(f"DEBUG: Wrapped genesis block {b.index}: type={wrapped.get('block_type')}, hash={wrapped.get('hash')[:20]}..., index={wrapped.get('index')}")

    # ----- Step 3b: Orphan trade_accept transactions (historical, no block_id) -----
    orphan_trades = (
        TransactionModel.query
        .filter(
            TransactionModel.tx_type.in_(("trade_accept",)),
            TransactionModel.block_id.is_(None),
        )
        .order_by(TransactionModel.timestamp.asc())
        .all()
    )
    if orphan_trades:
        logging.info("Wrapping %s orphan trade_accept transactions as synthetic trades blocks", len(orphan_trades))

    for tx in orphan_trades:
        class _OrphanTradeWrapper:
            def __init__(self, transaction):
                self.id = transaction.id
                self.index = transaction.id
                self.timestamp = transaction.timestamp
                self.previous_hash = "-"
                self.proof = "0"
                self.block_type = "trades"
                self.creator_id = transaction.user_id or transaction.from_user
                self.hash = f"trade_orphan_{transaction.id}"
                self.data = transaction.data

        unified_blocks.append(wrap_block(_OrphanTradeWrapper(tx), block_type="trades", txs=[tx]))

    # ----- Step 3c: Orphan listen_summary transactions (historical, no block_id) -----
    orphan_listenings = (
        TransactionModel.query
        .filter(
            TransactionModel.tx_type.in_(("listen_summary",)),
            TransactionModel.block_id.is_(None),
        )
        .order_by(TransactionModel.timestamp.asc())
        .all()
    )
    if orphan_listenings:
        logging.info(
            "Wrapping %s orphan listen_summary transactions as synthetic listenings blocks",
            len(orphan_listenings),
        )

    for tx in orphan_listenings:
        related_txs = TransactionModel.query.filter(
            TransactionModel.track_id == tx.track_id,
            TransactionModel.tx_type.in_(
                ("listen_listener", "listen_creator", "listen_chain", "listen_summary")
            ),
            TransactionModel.timestamp == tx.timestamp,
        ).all()
        block_txs = related_txs or [tx]

        class _OrphanListeningWrapper:
            def __init__(self, transaction, related):
                self.id = transaction.id
                self.index = transaction.id
                self.timestamp = transaction.timestamp
                self.previous_hash = "-"
                self.proof = "0"
                self.block_type = "listenings"
                self.creator_id = transaction.user_id
                self.hash = f"listening_orphan_{transaction.id}"
                self.data = transaction.data
                self._related = related

        unified_blocks.append(
            wrap_block(_OrphanListeningWrapper(tx, block_txs), block_type="listenings", txs=block_txs)
        )

    # ----- Step 4: Wrap ITCSubBlocks -----
    for sb in itc_subblocks:
        try:
            meta_dict = sb.meta if isinstance(sb.meta, dict) else json.loads(sb.meta)
        except Exception as e:
            logging.warning(f"Failed to parse meta for ITCSubBlock {sb.id}: {e}")
            meta_dict = {}
        txs = [{
            "tx_type": "i3-subblock",
            "from_user": meta_dict.get("user_id", "system"),
            "to_user": "i3-chain",
            "amount": float(sb.mc_used or 0),
            "data": meta_dict
        }]
        unified_blocks.append(wrap_block(sb, block_type="itc-subblock", txs=txs))

    # ----- Step 5: All I3Blocks -----
    i3_blocks = I3Block.query.order_by(I3Block.created_at.asc()).all()
    for b in i3_blocks:
        subblocks = _itc_subblocks_for_i3_block(b)
        subblocks_data = _serialize_itc_subblocks(subblocks)
        extra = {
            "mc_used": float(sum(sb.mc_used or 0 for sb in subblocks) or (b.mc_used or 0)),
            "fuel_used": float(sum(sb.fuel_used or 0 for sb in subblocks) or (b.fuel_used or 0)),
            "gas_used": float(sum(sb.gas_used or 0 for sb in subblocks) or (b.gas_used or 0)),
            "subblocks": subblocks_data,
        }
        unified_blocks.append(wrap_block(b, block_type="i3-block", extra=extra))
        logging.debug(
            "Processed I3Block #%s with %s subblocks",
            getattr(b, "index", getattr(b, "id", "-")),
            len(subblocks),
        )

    # ----- Step 6: Wrap I3MainBlocks -----
    for b in main_i3_blocks:
        try:
            raw_ids = b.i3_block_ids
            if isinstance(raw_ids, str):
                i3_block_ids = json.loads(raw_ids)
            else:
                i3_block_ids = list(raw_ids or [])
            i3_block_ids = [int(x) for x in i3_block_ids]
        except Exception as e:
            logging.warning(f"Failed to parse i3_block_ids for MainBlock {b.id}: {e}")
            i3_block_ids = []

        child_blocks = []
        if i3_block_ids:
            child_blocks = (
                I3Block.query.filter(I3Block.id.in_(i3_block_ids))
                .order_by(I3Block.block_index.asc())
                .all()
            )
        elif getattr(b, "id", None):
            child_blocks = (
                I3Block.query.filter_by(i3_main_block_id=b.id)
                .order_by(I3Block.block_index.asc())
                .all()
            )

        child_data = [{
            "id": child.id,
            "mc_used": float(child.mc_used or 0),
            "fuel_used": float(child.fuel_used or 0),
            "gas_used": float(child.gas_used or 0),
        } for child in child_blocks]

        extra = {
            "mc_used": float(b.mc_used or 0),
            "fuel_used": float(b.fuel_used or 0),
            "gas_used": float(b.gas_used or 0),
            "source_i3_block_ids": i3_block_ids or [c.id for c in child_blocks],
            "subblocks": child_data,
        }
        unified_blocks.append(wrap_block(b, block_type="main-itc-block", extra=extra))
        logging.debug(f"Processed I3MainBlock #{b.id} with {len(child_blocks)} child I3 blocks")

    # ----- Step 6a: Wrap ActionBlocks -----
    for ab in action_blocks:
        # Create a wrapper object that matches the expected structure
        class ActionBlockWrapper:
            def __init__(self, action_block):
                self.id = action_block.id
                self.block_number = action_block.block_number
                self.action_type = action_block.action_type
                self.actor_user_id = action_block.actor_user_id
                self.target_user_id = action_block.target_user_id
                self.payload_json = action_block.payload_json
                self.chain_effects_json = action_block.chain_effects_json
                self.confirmation_hash = action_block.confirmation_hash
                self.ip_address = action_block.ip_address
                self.user_agent = action_block.user_agent
                self.created_at = action_block.created_at
                self.is_irreversible = action_block.is_irreversible
                self.color = action_block.color
                self.block_hash = action_block.block_hash
                self.prev_hash = action_block.prev_hash
                
                # Count transactions and chain effects
                self.transaction_count = 0
                self.chain_effects_count = 0
                
                # Parse chain_effects_json if it's a string
                chain_effects = self.chain_effects_json
                if isinstance(chain_effects, str):
                    try:
                        chain_effects = json.loads(chain_effects)
                    except Exception as e:
                        logging.warning(f"Failed to parse chain_effects_json for ActionBlock {action_block.id}: {e}")
                        chain_effects = None
                
                # Count chain effects
                if chain_effects:
                    if isinstance(chain_effects, dict):
                        if 'effects' in chain_effects:
                            self.chain_effects_count = len(chain_effects['effects'])
                        else:
                            # No effects key found, count as 0
                            self.chain_effects_count = 0
                    elif isinstance(chain_effects, list):
                        self.chain_effects_count = len(chain_effects)
                    else:
                        self.chain_effects_count = 1  # At least one effect exists
                else:
                    self.chain_effects_count = 0
                
                # Ensure chain_effects_json is properly parsed for template
                if isinstance(self.chain_effects_json, str):
                    try:
                        self.chain_effects_json = json.loads(self.chain_effects_json)
                    except Exception as e:
                        logging.warning(f"Failed to parse chain_effects_json for template: {e}")
                        self.chain_effects_json = {}
                
                # Count actual transactions from blockchain_transaction table
                try:
                    from blockchain_transaction import BlockchainTransaction
                    txs = BlockchainTransaction.query.filter(
                        BlockchainTransaction.data.like(f'"action_block_id": {action_block.id}%')
                    ).all()
                    self.transaction_count = len(txs)
                    
                    # Store transactions for display
                    self.transactions_rel = txs
                except Exception as e:
                    print(f"⚠️ Error fetching transactions for ActionBlock {action_block.id}: {e}")
                    self.transactions_rel = []
                
                # Map action types to block types for display
                if action_block.action_type in ['UPLOAD_TRACK', 'UPDATE_TRACK', 'LIVE_SESSION_SAVE', 'BOOST_TRACK']:
                    self.block_type = 'upload-block'
                elif action_block.action_type in ['ACCOUNT_DELETE', 'CANCEL_TRADING_OFFER', 'SESSION_TERMINATE']:
                    self.block_type = 'action-block'
                elif action_block.action_type in ['STAKE_ITC', 'UNSTAKE_ITC', 'VERIFICATION_EVENT', 'MEMBERSHIP_UPGRADE']:
                    self.block_type = 'governance-block'
                else:
                    self.block_type = 'action-block'
        
        action_wrapper = ActionBlockWrapper(ab)
        unified_blocks.append(wrap_block(action_wrapper, block_type=action_wrapper.block_type))
        logging.debug(f"Processed ActionBlock #{ab.id} ({ab.action_type})")

    # ----- Step 6b: Wrap TrackBlocks -----
    for tb in track_blocks:
        try:
            # Create transactions for trackblock
            txs = []
            
            # Add track creation transaction if track_id exists
            if tb.track_id:
                # Get track user_id safely
                track_user_id = "unknown"
                if tb.track_id:
                    try:
                        from blockchain_models import Track
                        track = Track.query.get(tb.track_id)
                        if track and track.user_id:
                            track_user_id = str(track.user_id)
                    except Exception:
                        track_user_id = "unknown"
                
                # Track creation is from the user to themselves (minting), not from system
                txs.append({
                    "tx_type": "track_creation",
                    "from_user": track_user_id,
                    "to_user": track_user_id,
                    "amount": 0,
                    "data": {
                        "track_id": tb.track_id,
                        "track_title": tb.title,
                        "artistname": tb.artistname,
                        "genre": tb.genre
                    }
                })
            
            # Add resource transactions if available
            if tb.mccc and tb.mccc > 0:
                txs.append({
                    "tx_type": "mccc_reward",
                    "from_user": "system",
                    "to_user": track_user_id,
                    "amount": float(tb.mccc),
                    "data": {
                        "track_id": tb.track_id,
                        "listenings": tb.listenings,
                        "playtime": tb.playtime
                    }
                })
            
            # Create trackblock data
            extra = {
                "track_id": tb.track_id,
                "title": tb.title,
                "artistname": tb.artistname,
                "genre": tb.genre,
                "listenings": tb.listenings,
                "playtime": tb.playtime,
                "like_count": tb.like_count,
                "boost_count": tb.boost_count,
                "mccc": float(tb.mccc or 0),
                "fuel": float(tb.fuel or 0),
                "gas": float(tb.gas or 0)
            }
            
            unified_blocks.append(wrap_block(tb, block_type="trackblock", txs=txs, extra=extra))
            logging.debug(f"Processed TrackBlock #{tb.id} for track {tb.track_id}")
            
        except Exception as e:
            logging.warning(f"Failed to process TrackBlock {tb.id}: {e}")
            continue

    # ----- Step 7: Create truly unified blockchain sequence -----
    # Combine all blocks from all three chains into one unified timeline
    all_blocks = []
    
    # Add all blocks with their original timestamps
    for b in unified_blocks:
        if "timestamp" not in b or not b["timestamp"]:
            b["timestamp"] = getattr(b, "created_at", utc_now_naive())
        all_blocks.append(b)
    
    # ----- Step 7a: Deduplicate by hash -----
    # If a BlockModel entry has the same hash as an ActionBlock/TrackBlock,
    # keep only the specialized block (more detail) and hide the canonical entry.
    hashes_seen = {}
    deduped_blocks = []
    for b in all_blocks:
        block_hash = b.get("hash")
        if not block_hash:
            deduped_blocks.append(b)
            continue
        
        block_type = b.get("block_type")
        # Prefer specialized blocks over canonical BlockModel entries
        if block_hash in hashes_seen:
            existing = hashes_seen[block_hash]
            existing_type = existing.get("block_type")
            # If existing is canonical (block_type from BlockModel.block_type) and new is specialized
            if existing_type not in ['action-block', 'upload-block', 'governance-block', 'trackblock'] and block_type in ['action-block', 'upload-block', 'governance-block', 'trackblock']:
                # Replace canonical with specialized
                hashes_seen[block_hash] = b
                # Remove the canonical from deduped_blocks (it was already added)
                deduped_blocks = [blk for blk in deduped_blocks if blk.get("hash") != block_hash]
                deduped_blocks.append(b)
            # Otherwise keep the first one (canonical wins if specialized already present)
            continue
        else:
            hashes_seen[block_hash] = b
            deduped_blocks.append(b)
    
    all_blocks = deduped_blocks
    logging.debug(f"After deduplication: {len(all_blocks)} blocks (removed {len(unified_blocks) - len(all_blocks)} duplicates)")
    
    # Sort by timestamp to get true chronological order
    all_blocks.sort(key=lambda b: safe_timestamp(b["timestamp"]))
    
    # Renumber ALL blocks in true sequential order (I3lockchain concept)
    # BUT preserve genesis block indices (0, 1, 2) as they are special
    unified_index = 0
    for b in all_blocks:
        # Check if this is a genesis block that should keep its original index
        if b.get("block_type") in ['genesis', 'genesis pentablock', 'genesis itcblock', 'pentablock-genesis', 'itc-genesis']:
            original_index = b.get("index")
            if original_index in [0, 1, 2]:
                # Keep original genesis index
                b["index"] = original_index
                b["unified_index"] = original_index
                continue
        
        # For all other blocks, assign sequential numbers starting after genesis blocks
        unified_index += 1
        if unified_index <= 2:  # Skip indices 0, 1, 2 as they're used by genesis
            unified_index = 3
        
        b["index"] = unified_index
        b["unified_index"] = unified_index
        
        # Update block_number for special blocks to maintain consistency
        if b.get("block_type") in ['action-block', 'upload-block', 'governance-block']:
            b["block_number"] = unified_index
    
    unified_blocks = all_blocks
    logging.debug(f"Created unified I3lockchain with {len(unified_blocks)} blocks, highest index: {unified_index}")

    # ----- Step 7a: Identify genesis blocks for header sections -----
    genesis_block = next((b for b in unified_blocks if b["index"] == 0), None)
    genesis_pentablock = next((b for b in unified_blocks if b["index"] == 1), None)
    genesis_itcblock = next((b for b in unified_blocks if b["index"] == 2), None)
    logging.debug(f"Genesis blocks detected: 0:{genesis_block}, 1:{genesis_pentablock}, 2:{genesis_itcblock}")

    # ----- Step 7b: Pagination queue (non-genesis only, newest first) -----
    # Genesis blocks stay in the header sections only — not duplicated in the unified queue.
    queue_blocks = [b for b in unified_blocks if not _is_genesis_block(b)]
    queue_blocks.sort(key=lambda b: safe_timestamp(b["timestamp"]), reverse=True)

    total_blocks = len(queue_blocks)
    total_pages = max(1, (total_blocks + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE)

    if page < 1:
        page = 1
    elif page > total_pages:
        page = total_pages

    start_idx = (page - 1) * BLOCKS_PER_PAGE
    end_idx = start_idx + BLOCKS_PER_PAGE
    paginated_blocks = queue_blocks[start_idx:end_idx]

    logging.info(
        "Pagination: page %s/%s, queue blocks %s-%s of %s (genesis excluded)",
        page,
        total_pages,
        start_idx + 1 if total_blocks else 0,
        min(end_idx, total_blocks),
        total_blocks,
    )

    # ----- Step 7b: Enrich unified_blocks with searchable metadata -----
    for b in paginated_blocks:
        b.setdefault("interaction_type", "")
        b.setdefault("username", "")
        b.setdefault("user_id", "")
        b.setdefault("track_id", "")

        txs = b.get("transactions_rel", [])
        if not txs:
            continue

        usernames = set()
        user_ids = set()
        track_ids = set()
        interaction_types = set()

        for tx in txs:
            if isinstance(tx, dict):
                interaction_types.add(tx.get("tx_type", ""))
                from_user = tx.get("from_user")
                if hasattr(from_user, "username"):
                    usernames.add(from_user.username)
                    user_ids.add(str(from_user.id))
                elif isinstance(from_user, (int, str)):
                    user_ids.add(str(from_user))
                elif isinstance(from_user, dict):
                    usernames.add(from_user.get("username", ""))
                    user_ids.add(str(from_user.get("id", "")))

                data = tx.get("data", {})
                if isinstance(data, dict):
                    track_ids.add(str(data.get("track_id", "")))
                else:
                    try:
                        data_dict = json.loads(data)
                        track_ids.add(str(data_dict.get("track_id", "")))
                    except Exception:
                        pass

            else:  # ORM TransactionModel
                interaction_types.add(getattr(tx, "tx_type", ""))
                from_user = getattr(tx, "from_user", None)
                if from_user is not None:
                    # Check if transaction data contains from_user_display for system transactions
                    tx_data = getattr(tx, "data", None)
                    display_name = None
                    if isinstance(tx_data, str):
                        try:
                            data_dict = json.loads(tx_data)
                            display_name = data_dict.get("from_user_display")
                        except Exception:
                            pass
                    elif isinstance(tx_data, dict):
                        display_name = tx_data.get("from_user_display")
                    
                    if display_name:
                        usernames.add(display_name)
                        user_ids.add(str(from_user))
                    else:
                        usernames.add(getattr(from_user, "username", str(from_user)))
                        user_ids.add(str(getattr(from_user, "id", str(from_user))))
                data = getattr(tx, "data", None)
                if isinstance(data, dict):
                    track_ids.add(str(data.get("track_id", "")))
                elif isinstance(data, str):
                    try:
                        data_dict = json.loads(data)
                        track_ids.add(str(data_dict.get("track_id", "")))
                    except Exception:
                        pass

        # merge all found values into string fields
        b["interaction_type"] = ", ".join(filter(None, interaction_types))
        b["username"] = ", ".join(filter(None, usernames))
        b["user_id"] = ", ".join(filter(None, user_ids))
        b["track_id"] = ", ".join(filter(None, track_ids))

    # ----- Step 7c: Build flat searchable text for each block -----
    for b in queue_blocks:
        search_chunks = [
            str(b.get("block_type", "")),
            str(b.get("index", "")),
            str(b.get("interaction_type", "")),
            str(b.get("username", "")),
            str(b.get("user_id", "")),
            str(b.get("track_id", "")),
        ]

        # Flatten transaction info
        txs = b.get("transactions_rel", [])
        for tx in txs:
            try:
                if isinstance(tx, dict):
                    search_chunks += [
                        str(tx.get("tx_type", "")),
                        str(tx.get("from_user", "")),
                        str(tx.get("to_user", "")),
                        str(tx.get("amount", "")),
                        str(tx.get("note", "")),
                        json.dumps(tx.get("data", ""), ensure_ascii=False)
                    ]
                else:  # ORM TransactionModel
                    search_chunks += [
                        str(getattr(tx, "tx_type", "")),
                        str(getattr(tx, "from_user", "")),
                        str(getattr(tx, "to_user", "")),
                        str(getattr(tx, "amount", "")),
                        str(getattr(tx, "note", "")),
                        json.dumps(getattr(tx, "data", ""), ensure_ascii=False)
                    ]
            except Exception as e:
                logging.warning(f"Failed to include tx in search index: {e}")

        # Attach combined search string
        b["search_index"] = " ".join([s for s in search_chunks if s])

    # ----- Step 8: Compute balances -----
    musicchain = MusicChain.query.get(1)
    musicchain_balance_itc = musicchain.musicchain_balance_itc if musicchain else 0
    total_itcs = db.session.query(func.coalesce(func.sum(I3MainBlock.itc_minted), 0)).scalar()
    total_itcs = Decimal(total_itcs) if total_itcs else Decimal("0.0")
    total_itcs_display = f"{int(total_itcs + 31)} ITC [With 31-GenesisITC's]" if total_itcs > 31 else str(total_itcs)

    logging.info("=== I3lockchain_view END ===")
    return {
        "title": title,
        "genesis_block": genesis_block,
        "genesis_pentablock": genesis_pentablock,
        "genesis_itcblock": genesis_itcblock,
        "unified_blocks": paginated_blocks,
        "musicchain_balance_itc": musicchain_balance_itc,
        "total_itcs": total_itcs,
        "total_itcs_display": total_itcs_display,
        "current_page": page,
        "total_pages": total_pages,
        "total_blocks": total_blocks,
        "blocks_per_page": BLOCKS_PER_PAGE,
        "has_prev": page > 1,
        "has_next": page < total_pages,
    }
