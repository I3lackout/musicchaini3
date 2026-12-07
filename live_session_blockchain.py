"""
Enhanced Live Session Blockchain Integration
Creates individual blockchain blocks for every live session event:
- Every single watchtime update 
- Every SIA (Live Session Interaction)
- Final host summary when session ends
"""

import json
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, Optional, List
from sqlalchemy import func

from blockchain_models import (
    LiveSession, User, LiveSessionViewerResource, 
    LiveSessionTransaction, LiveSessionBlock,
    TransactionModel, BlockchainBlock, BlockModel as _BlockModel
)
from extensions import db

# Import fee rate from economics
from live_session_economics import FEE_RATE

WATCHTIME_BLOCK_TYPES = frozenset({"LIVE_SESSION_WATCHTIME", "watchtime"})
SIA_BLOCK_TYPES = frozenset({"LIVE_SESSION_SIA", "sia_interaction"})


def _is_watchtime_block_type(block_type: Optional[str]) -> bool:
    return str(block_type or "") in WATCHTIME_BLOCK_TYPES


def _is_sia_block_type(block_type: Optional[str]) -> bool:
    return str(block_type or "") in SIA_BLOCK_TYPES

_SYSTEM_USER_ID_CACHE = None


def _resolve_system_user_id():
    """Resolve treasury/system user ID for chain reward transactions."""
    global _SYSTEM_USER_ID_CACHE
    if _SYSTEM_USER_ID_CACHE is not None:
        return _SYSTEM_USER_ID_CACHE

    for username in ("Isystem3", "MusicChain"):
        user = db.session.query(User).filter_by(username=username).first()
        if user:
            _SYSTEM_USER_ID_CACHE = user.id
            return _SYSTEM_USER_ID_CACHE

    try:
        from routes.helpers.helpers_complete import ensure_musicchain_user

        user = ensure_musicchain_user()
        if user:
            _SYSTEM_USER_ID_CACHE = user.id
            return _SYSTEM_USER_ID_CACHE
    except Exception:
        pass

    return None


def _is_system_reward_tx(tx_type: str) -> bool:
    if not tx_type:
        return False
    if "reward_" in tx_type or "burn_" in tx_type:
        return True
    if tx_type.startswith("live_session_sia_host_"):
        return True
    return tx_type == "live_session_watchtime_host"


def format_decimal(value: Decimal) -> float:
    """Format Decimal to avoid scientific notation, keeping precision"""
    if value is None:
        return 0.0
    # Convert to float but format to avoid scientific notation
    return float(value) if value != 0 else 0.0


def convert_decimals_to_floats(obj):
    """Recursively convert Decimal objects to floats for JSON serialization"""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: convert_decimals_to_floats(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimals_to_floats(item) for item in obj]
    else:
        return obj


# Custom save method for live session blocks
def save_live_session_block_to_db(block, transactions_data):
    """
    Save a live session block to both _BlockModel and TransactionModel.
    Sets transactions field on BlockchainBlock for proper blockchain display.
    """
    try:
        from flask import current_app
        from sqlalchemy import text
        
        # Use database-level locking to prevent duplicate indices
        try:
            # Get the next available index atomically with proper locking
            result = db.session.execute(text("""
                SELECT COALESCE(MAX(`index`), 0) + 1 as next_index 
                FROM blocks 
                FOR UPDATE
            """)).scalar()
            
            new_index = result if result else 1
            
            # Double-check that this index doesn't exist in both tables
            existing_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
            existing_live_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
            
            while existing_block or existing_live_block:
                new_index += 1
                existing_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
                existing_live_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
                
        except Exception as lock_error:
            current_app.logger.warning(f"⚠️ Lock failed, using fallback method: {lock_error}")
            # Fallback to original method if locking fails
            latest_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            latest_main_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            
            # Get the highest index from both tables
            live_index = latest_block.index if latest_block else 0
            main_index = latest_main_block.index if latest_main_block else 0
            new_index = max(live_index, main_index) + 1
            
            # Double-check that this index doesn't exist in both tables
            existing_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
            existing_live_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
            
            while existing_block or existing_live_block:
                new_index += 1
                existing_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()
                existing_live_block = db.session.query(_BlockModel).filter(_BlockModel.index == new_index).first()

        # Find the actual previous hash from the latest block
        actual_previous_hash = ""
        try:
            # Get the latest block from both tables to find the actual previous hash
            latest_main_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            latest_live_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            
            # Determine which block is more recent
            latest_block = None
            if latest_main_block and latest_live_block:
                if latest_main_block.index > latest_live_block.index:
                    latest_block = latest_main_block
                else:
                    latest_block = latest_live_block
            elif latest_main_block:
                latest_block = latest_main_block
            elif latest_live_block:
                latest_block = latest_live_block
            
            if latest_block:
                actual_previous_hash = latest_block.hash
                current_app.logger.info(f"Found previous hash from block #{latest_block.index}: {actual_previous_hash}")
            else:
                current_app.logger.info("No previous blocks found, using empty previous hash")
                
        except Exception as e:
            current_app.logger.warning(f"Error finding previous hash: {e}, using empty string")
            actual_previous_hash = ""
        
        # Update the block object with the correct previous hash
        block.previous_hash = actual_previous_hash
        block.hash = block.compute_hash()  # Recompute hash with correct previous hash
        
        # Set transactions field on the block object for display
        block.transactions = transactions_data
        
        # Create main _BlockModel entry with transaction data in data field
        block_model = _BlockModel(
            index=new_index,
            timestamp=block.timestamp,  # Use timestamp from BlockchainBlock object
            previous_hash=actual_previous_hash,  # Use the actual previous hash
            proof=block.proof,
            block_type=block.block_type,
            pentablock_type=block.pentablock_type,
            creator_id=block.creator_id,
            hash=block.hash,
            data=json.dumps(convert_decimals_to_floats(transactions_data))  # Store transaction data as JSON
        )
        db.session.add(block_model)
        db.session.flush()  # Get the block ID
        
        # Create TransactionModel entries for each transaction
        transaction_models = []
        for tx_data in transactions_data:
            # Handle summary blocks specially - they should have proper user_id
            if tx_data.get('tx_type') == 'live_session_host_summary':
                # For summary blocks, use host_id as both from_user and to_user
                from_user_id = tx_data.get('user_id') or tx_data.get('host_id')
                to_user_id = tx_data.get('user_id') or tx_data.get('host_id')
            elif _is_system_reward_tx(tx_data.get('tx_type', '')):
                from_user_id = _resolve_system_user_id()
                to_user_id = (
                    tx_data.get('to_user')
                    or tx_data.get('host_id')
                    or tx_data.get('user_id')
                )
            else:
                # Skip transactions with None values for from_user/to_user (but not summary blocks)
                if tx_data.get('from_user') is None and tx_data.get('to_user') is None:
                    current_app.logger.info(f"⚠️ Skipping transaction with None values: {tx_data.get('tx_type')}")
                    continue
                
                from_user_id = tx_data.get('from_user')
                to_user_id = tx_data.get('to_user')
                
            transaction = TransactionModel(
                from_user=from_user_id,
                to_user=to_user_id,
                track_id=tx_data.get('track_id'),
                amount=tx_data.get('amount', 0.0),
                tx_type=tx_data.get('tx_type'),
                timestamp=tx_data.get('timestamp', datetime.utcnow()),
                tx_id=tx_data.get('tx_id'),
                data=json.dumps(convert_decimals_to_floats(tx_data)) if tx_data else None,  # Store entire transaction data with decimals converted
                user_id=tx_data.get('user_id'),
                block_id=block_model.id  # Link to block
            )
            db.session.add(transaction)
            transaction_models.append(transaction)
        
        db.session.commit()
        
        # Refresh the block model to ensure it's bound to the current session
        db.session.refresh(block_model)

        try:
            from hybrid_bridge import record_chunks_for_block
            record_chunks_for_block(block_model)
        except Exception as chunk_exc:
            current_app.logger.exception(
                "IX3 chunk tracking failed for live session block %s: %s",
                block_model.id,
                chunk_exc,
            )
        
        current_app.logger.info(f"🔗 Saved live session block with {len(transactions_data)} transactions: index {new_index}")
        # Return both the block model and its index to prevent ObjectDeletedError
        return block_model, new_index
        
    except Exception as e:
        from flask import current_app
        # Rollback any failed transaction to clean up session state
        try:
            db.session.rollback()
        except:
            pass  # Ignore rollback errors
        
        current_app.logger.error(f"❌ Failed to save live session block: {e}")
        import traceback
        current_app.logger.error(f"❌ Traceback: {traceback.format_exc()}")
        return None


def create_live_session_sia_block(session_id: int, user_id: int, interaction_type: str,
                                 resource_deltas: Dict[str, Decimal], 
                                 host_deltas: Optional[Dict[str, Decimal]] = None,
                                 message: Optional[str] = None,
                                 multiplier=1) -> Optional[_BlockModel]:
    """
    Create a live session SIA block with viewer and host transactions in same block.
    This creates a single block containing both viewer interaction and host reward.
    """
    print(f"🔍 PRINT: create_live_session_sia_block called with session_id={session_id}, user_id={user_id}, interaction_type={interaction_type}")
    
    try:
        from flask import current_app
        session = db.session.get(LiveSession, session_id)
        viewer_user = db.session.get(User, user_id)
        host_user = db.session.get(User, session.host_id) if session else None
        
        if not viewer_user or not host_user:
            return None
        
        from live_session_economics import sia_points_for, float_to_decimal

        mult_value = float(float_to_decimal(multiplier, Decimal('1')))
        points = sia_points_for(interaction_type, mult_value)
        
        # Interaction emojis
        interaction_emojis = {
            'love': '❤️',
            'boost': '🔥', 
            'tip': '💰',
            'hug': '🤗',
            'follow': '➕',
            'join': '🎉',
            'leave': '👋'
        }
        emoji = interaction_emojis.get(interaction_type, '💝')
        
        tx_timestamp = datetime.utcnow()
        system_user_id = _resolve_system_user_id()
        current_app.logger.info(f"🔍 Timestamp: {tx_timestamp}")
        current_app.logger.info(f"🔍 Creating viewer interaction block with deltas: {resource_deltas}")
        
        blocks_created = []
        
        # Create combined transaction data with both viewer and host transactions
        all_transactions = []
        
        current_app.logger.info(f"🔍 SIA Debug: resource_deltas={resource_deltas}")
        current_app.logger.info(f"🔍 SIA Debug: host_deltas={host_deltas}")
        
        # Viewer interaction transaction
        has_viewer_deltas = resource_deltas and any(resource_deltas.get(key, 0) != 0 for key in ['mccc', 'fuel', 'gas'])
        current_app.logger.info(f"🔍 SIA Debug: has_viewer_deltas={has_viewer_deltas}")
        
        if has_viewer_deltas:
            current_app.logger.info(f"🔍 Creating viewer interaction block with deltas: {resource_deltas}")
            
            # Determine the actual amount based on resource deltas
            actual_amount = resource_deltas.get('mccc', 0)
            if actual_amount == 0:
                actual_amount = resource_deltas.get('fuel', 0)
            if actual_amount == 0:
                actual_amount = resource_deltas.get('gas', 0)
            
            viewer_tx_data = {
                "from_user": user_id,
                "to_user": session.host_id if session else None,
                "track_id": None,
                "amount": format_decimal(actual_amount),
                "tx_type": f"live_session_sia_viewer_{interaction_type}",
                "timestamp": tx_timestamp.isoformat(),
                "tx_id": None,
                "data": {
                    "viewer_mccc": format_decimal(resource_deltas.get('mccc', 0)),
                    "viewer_fuel": format_decimal(resource_deltas.get('fuel', 0)),
                    "viewer_gas": format_decimal(resource_deltas.get('gas', 0)),
                    "host_mccc": format_decimal(host_deltas.get('mccc', 0)) if host_deltas else 0.0,
                    "host_fuel": format_decimal(host_deltas.get('fuel', 0)) if host_deltas else 0.0,
                    "host_gas": format_decimal(host_deltas.get('gas', 0)) if host_deltas else 0.0,
                    "chain_mccc": format_decimal(abs(resource_deltas.get('mccc', 0)) * Decimal(str(FEE_RATE))),
                    "chain_fuel": format_decimal(abs(resource_deltas.get('fuel', 0)) * Decimal(str(FEE_RATE))),
                    "chain_gas": format_decimal(abs(resource_deltas.get('gas', 0)) * Decimal(str(FEE_RATE))),
                    "interaction": interaction_type,
                    "SIA": -1,
                    "emoji": emoji,
                    "session_id": session_id,
                    "session_title": session.title if session else "Unknown Session",
                    "multiplier": mult_value,
                    "points": points,
                    "sia_points": points,
                    "label": f"Send {emoji}",
                    "icon": emoji
                },
                "user_id": user_id
            }
            all_transactions.append(viewer_tx_data)
        
        # Host reward transaction (if host gains resources)
        has_host_deltas = host_deltas and any(host_deltas.get(key, 0) != 0 for key in ['mccc', 'fuel', 'gas'])
        current_app.logger.info(f"🔍 SIA Debug: has_host_deltas={has_host_deltas}")
        
        if has_host_deltas:
            current_app.logger.info(f"🔍 Creating host reward block with deltas: {host_deltas}")
            
            # Determine the actual host amount based on host deltas
            host_actual_amount = host_deltas.get('mccc', 0)
            if host_actual_amount == 0:
                host_actual_amount = host_deltas.get('fuel', 0)
            if host_actual_amount == 0:
                host_actual_amount = host_deltas.get('gas', 0)
            
            host_tx_data = {
                "from_user": system_user_id,
                "to_user": session.host_id if session else None,
                "track_id": None,
                "amount": format_decimal(host_actual_amount),
                "tx_type": f"live_session_sia_host_{interaction_type}",
                "timestamp": tx_timestamp.isoformat(),
                "tx_id": None,
                "data": {
                    "viewer_mccc": format_decimal(resource_deltas.get('mccc', 0)),
                    "viewer_fuel": format_decimal(resource_deltas.get('fuel', 0)),
                    "viewer_gas": format_decimal(resource_deltas.get('gas', 0)),
                    "host_mccc": format_decimal(host_deltas.get('mccc', 0)),
                    "host_fuel": format_decimal(host_deltas.get('fuel', 0)),
                    "host_gas": format_decimal(host_deltas.get('gas', 0)),
                    # FIX: Use same chain values as viewer transaction (single source of truth)
                    # Don't recalculate chain fee based on host deltas - use viewer transaction chain values
                    "chain_mccc": format_decimal(abs(resource_deltas.get('mccc', 0)) * Decimal(str(FEE_RATE))),
                    "chain_fuel": format_decimal(abs(resource_deltas.get('fuel', 0)) * Decimal(str(FEE_RATE))),
                    "chain_gas": format_decimal(abs(resource_deltas.get('gas', 0)) * Decimal(str(FEE_RATE))),
                    "interaction": interaction_type,
                    "SIA": -1,
                    "emoji": emoji,
                    "session_id": session_id,
                    "session_title": session.title if session else "Unknown Session",
                    "multiplier": mult_value,
                    "points": points,
                    "sia_points": points,
                    "label": f"Host Reward {emoji}",
                    "icon": emoji,
                    "from_user_display": "Isystem3"  # Keep display name for UI
                },
                "user_id": session.host_id if session else None
            }
            all_transactions.append(host_tx_data)
        
        # Create single SIA block with both transactions
        current_app.logger.info(f"🔍 SIA Debug: all_transactions count={len(all_transactions)}")
        if all_transactions:
            current_app.logger.info(f"🔍 Creating BlockchainBlock object...")
            
            # Create proper BlockchainBlock with correct constructor
            sia_block = BlockchainBlock(
                index=0,  # Will be set by save_to_db
                previous_hash="",  # Will be set by save_to_db
                transactions=all_transactions,  # Include both viewer and host transactions
                subblocks=[],  # No subblocks for live session blocks
                proof="",  # Will be set by save_to_db
                block_type="LIVE_SESSION_SIA",
                pentablock_type="live_session",
                creator_id=session.host_id if session else None,
                nonce=0
            )
            sia_block.hash = sia_block.compute_hash()
            current_app.logger.info(f"🔍 BlockchainBlock created, calling custom save method...")
            saved_block_result = save_live_session_block_to_db(sia_block, all_transactions)
            if saved_block_result:
                saved_block, block_index = saved_block_result
                blocks_created.append(saved_block)
                current_app.logger.info(f"🔗 Created SIA block: {block_index}")
            else:
                current_app.logger.error(f"❌ Failed to save SIA block")
        
        current_app.logger.info(f"🔍 No blocks created, returning None")
        return blocks_created[0] if blocks_created else None
            
    except Exception as e:
        current_app.logger.error(f"❌ Failed to create live session SIA block: {e}")
        import traceback
        current_app.logger.error(f"❌ Traceback: {traceback.format_exc()}")
        return None


def create_live_session_watchtime_block(session_id: int, user_id: int, watch_time_seconds: int,
                                     resource_deltas: Dict[str, Decimal], 
                                     host_deltas: Optional[Dict[str, Decimal]] = None,
                                     chain_deltas: Optional[Dict[str, Decimal]] = None) -> Optional[_BlockModel]:
    """
    Create a live session watchtime block with viewer and host transactions in same block.
    This creates a single block containing both viewer resource changes and host rewards.
    """
    print(f"🔍 PRINT: create_live_session_watchtime_block called with session_id={session_id}, user_id={user_id}, watch_time_seconds={watch_time_seconds}")
    
    try:
        from flask import current_app
        session = db.session.get(LiveSession, session_id)
        viewer_user = db.session.get(User, user_id)
        host_user = db.session.get(User, session.host_id) if session else None
        
        if not viewer_user or not host_user:
            return None
        
        # FIX: Block self-watch exploit - if viewer is the host, don't give host rewards
        is_self_watch = (user_id == session.host_id) if session else False
        if is_self_watch:
            current_app.logger.warning(f"⚠️ Self-watch detected for user {user_id} on session {session_id} - disabling host rewards")
            host_deltas = None  # Disable host rewards for self-watch
        
        tx_timestamp = datetime.utcnow()
        system_user_id = _resolve_system_user_id()
        blocks_created = []

        def _chain_value(token: str, role_deltas: Dict[str, Decimal], *, use_sec_chain: bool = False) -> Decimal:
            if chain_deltas is not None:
                if use_sec_chain:
                    return Decimal(str(chain_deltas.get(token, 0) or 0))
                return Decimal("0")
            return abs(Decimal(str(role_deltas.get(token, 0) or 0))) * Decimal(str(FEE_RATE))
        
        # Create combined transaction data with both viewer and host transactions
        all_transactions = []
        
        # Viewer watchtime transaction (always record watch seconds on chain)
        if int(watch_time_seconds or 0) > 0 and resource_deltas is not None:
            viewer_tx_data = {
                "from_user": user_id,
                "to_user": session.host_id if session else None,
                "track_id": None,
                "amount": format_decimal(resource_deltas.get('mccc', 0)),
                "tx_type": "live_session_watchtime_viewer",
                "timestamp": tx_timestamp.isoformat(),
                "tx_id": None,
                "data": {
                    "viewer_mccc": format_decimal(resource_deltas.get('mccc', 0)),
                    "viewer_fuel": format_decimal(resource_deltas.get('fuel', 0)),
                    "viewer_gas": format_decimal(resource_deltas.get('gas', 0)),
                    "host_mccc": format_decimal(host_deltas.get('mccc', 0)) if host_deltas else 0.0,
                    "host_fuel": format_decimal(host_deltas.get('fuel', 0)) if host_deltas else 0.0,
                    "host_gas": format_decimal(host_deltas.get('gas', 0)) if host_deltas else 0.0,
                    "chain_mccc": format_decimal(_chain_value('mccc', resource_deltas, use_sec_chain=True)),
                    "chain_fuel": format_decimal(_chain_value('fuel', resource_deltas, use_sec_chain=True)),
                    "chain_gas": format_decimal(_chain_value('gas', resource_deltas, use_sec_chain=True)),
                    "watch_time_seconds": watch_time_seconds,
                    "emoji": "👁️",
                    "session_id": session_id,
                    "session_title": session.title if session else "Unknown Session",
                    "points": 1.0,
                    "label": "Watchtime",
                    "icon": "👁️"
                },
                "user_id": user_id
            }
            all_transactions.append(viewer_tx_data)
        
        # Host watchtime reward transaction (if host gains resources)
        if host_deltas and any(host_deltas.get(key, 0) != 0 for key in ['mccc', 'fuel', 'gas']):
            host_tx_data = {
                "from_user": system_user_id,
                "to_user": session.host_id if session else None,
                "track_id": None,
                "amount": format_decimal(host_deltas.get('mccc', 0)),
                "tx_type": "live_session_watchtime_host",
                "timestamp": tx_timestamp.isoformat(),
                "tx_id": None,
                "data": {
                    "viewer_mccc": format_decimal(resource_deltas.get('mccc', 0)),
                    "viewer_fuel": format_decimal(resource_deltas.get('fuel', 0)),
                    "viewer_gas": format_decimal(resource_deltas.get('gas', 0)),
                    "host_mccc": format_decimal(host_deltas.get('mccc', 0)),
                    "host_fuel": format_decimal(host_deltas.get('fuel', 0)),
                    "host_gas": format_decimal(host_deltas.get('gas', 0)),
                    "chain_mccc": format_decimal(_chain_value('mccc', host_deltas)),
                    "chain_fuel": format_decimal(_chain_value('fuel', host_deltas)),
                    "chain_gas": format_decimal(_chain_value('gas', host_deltas)),
                    "watch_time_seconds": watch_time_seconds,
                    "emoji": "🎥",
                    "session_id": session_id,
                    "session_title": session.title if session else "Unknown Session",
                    "points": 1.0,
                    "label": "Host Watchtime Reward",
                    "icon": "🎥",
                    "from_user_display": "Isystem3"  # Keep display name for UI
                },
                "user_id": session.host_id if session else None
            }
            all_transactions.append(host_tx_data)
            
            # Summary transaction with totals
            summary_mccc = resource_deltas.get('mccc', 0) + (host_deltas.get('mccc', 0) if host_deltas else 0)
            summary_fuel = resource_deltas.get('fuel', 0) + (host_deltas.get('fuel', 0) if host_deltas else 0)
            summary_gas = resource_deltas.get('gas', 0) + (host_deltas.get('gas', 0) if host_deltas else 0)
            
            # Calculate chain fees for summary (SEC treasury leg when provided)
            if chain_deltas is not None:
                summary_chain_mccc = Decimal(str(chain_deltas.get('mccc', 0) or 0))
                summary_chain_fuel = Decimal(str(chain_deltas.get('fuel', 0) or 0))
                summary_chain_gas = Decimal(str(chain_deltas.get('gas', 0) or 0))
            else:
                viewer_chain_mccc = abs(resource_deltas.get('mccc', 0)) * Decimal(str(FEE_RATE))
                viewer_chain_fuel = abs(resource_deltas.get('fuel', 0)) * Decimal(str(FEE_RATE))
                viewer_chain_gas = abs(resource_deltas.get('gas', 0)) * Decimal(str(FEE_RATE))
                host_chain_mccc = abs(host_deltas.get('mccc', 0)) * Decimal(str(FEE_RATE)) if host_deltas else Decimal('0')
                host_chain_fuel = abs(host_deltas.get('fuel', 0)) * Decimal(str(FEE_RATE)) if host_deltas else Decimal('0')
                host_chain_gas = abs(host_deltas.get('gas', 0)) * Decimal(str(FEE_RATE)) if host_deltas else Decimal('0')
                summary_chain_mccc = viewer_chain_mccc + host_chain_mccc
                summary_chain_fuel = viewer_chain_fuel + host_chain_fuel
                summary_chain_gas = viewer_chain_gas + host_chain_gas
            
            summary_tx = TransactionModel(
                from_user=system_user_id,
                to_user=session.host_id if session else None,  # Host receives the summary
                track_id=None,
                amount=format_decimal(summary_mccc),
                tx_type="live_session_watchtime_summary",
                user_id=user_id,
                block_id=None,
                data=json.dumps({
                    "session_id": session_id,
                    "session_title": session.title,
                    "viewer_id": user_id,
                    "viewer_username": viewer_user.username,
                    "host_id": session.host_id,
                    "host_username": host_user.username,
                    "watch_time_seconds": watch_time_seconds,
                    "total_mccc": format_decimal(summary_mccc),
                    "total_fuel": format_decimal(summary_fuel),
                    "total_gas": format_decimal(summary_gas),
                    "total_chain_mccc": format_decimal(summary_chain_mccc),
                    "total_chain_fuel": format_decimal(summary_chain_fuel),
                    "total_chain_gas": format_decimal(summary_chain_gas),
                    "viewer_deltas": {k: format_decimal(v) for k, v in resource_deltas.items()},
                    "host_deltas": {k: format_decimal(v) for k, v in host_deltas.items()} if host_deltas else {},
                    "emoji": "📊",
                    "event_type": "watchtime_summary",
                    "timestamp": tx_timestamp.isoformat() if hasattr(tx_timestamp, 'isoformat') else str(tx_timestamp),
                    "from_user_display": "Isystem3"  # Keep display name for UI
                }),
                timestamp=tx_timestamp
            )
            # Convert TransactionModel to dictionary for JSON serialization
            summary_tx_dict = {
                "from_user": summary_tx.from_user,
                "to_user": summary_tx.to_user,
                "track_id": summary_tx.track_id,
                "amount": summary_tx.amount,
                "tx_type": summary_tx.tx_type,
                "timestamp": summary_tx.timestamp.isoformat() if hasattr(summary_tx.timestamp, 'isoformat') else str(summary_tx.timestamp),
                "tx_id": None,
                "data": json.loads(summary_tx.data) if summary_tx.data else {},
                "user_id": summary_tx.user_id
            }
            all_transactions.append(summary_tx_dict)
        
        # Create single watchtime block with both transactions
        if all_transactions:
            current_app.logger.info(f"🔍 Creating watchtime block with {len(all_transactions)} transactions")
            
            # Create proper BlockchainBlock with correct constructor
            watchtime_block = BlockchainBlock(
                index=0,  # Will be set by save_to_db
                previous_hash="",  # Will be set by save_to_db
                transactions=all_transactions,  # Include both viewer and host transactions
                subblocks=[],  # No subblocks for live session blocks
                proof="",  # Will be set by save_to_db
                block_type="LIVE_SESSION_WATCHTIME",
                pentablock_type="live_session",
                creator_id=session.host_id if session else None,
                nonce=0
            )
            watchtime_block.hash = watchtime_block.compute_hash()
            saved_block_result = save_live_session_block_to_db(watchtime_block, all_transactions)
            if saved_block_result:
                saved_block, block_index = saved_block_result
                blocks_created.append(saved_block)
                current_app.logger.info(f"🔗 Created watchtime block: {block_index}")
            else:
                current_app.logger.error(f"❌ Failed to save watchtime block")
        
        return blocks_created[0] if blocks_created else None
            
    except Exception as e:
        current_app.logger.error(f"❌ Failed to create live session watchtime block: {e}")
        return None


def create_live_session_host_summary_block(session_id: int, host_id: int) -> Optional[_BlockModel]:
    """
    Create a comprehensive live session host summary blockchain block with detailed resource breakdowns.
    This function aggregates all session data and creates a single summary block with:
    - Host, viewer, and chain resource breakdowns (McCC, FUEL, GAS)
    - Session statistics (SIA points, duration, viewers, watch time)
    - Individual blocks data for detailed breakdown
    Enhanced with better error handling and validation.
    """
    print(f"🔍 PRINT: create_live_session_host_summary_block called with session_id={session_id}, host_id={host_id}")
    
    try:
        from flask import current_app
        # Explicit imports to avoid scoping issues
        from blockchain_models import LiveSession, User
        from extensions import db
        
        print(f"🔍 PRINT: Imports successful, about to start logging")
        current_app.logger.info(f"🔍 DEBUG: Starting create_live_session_host_summary_block for session {session_id}, host {host_id}")
        
        with current_app.app_context():
            current_app.logger.info(f"🔍 DEBUG: Inside app_context for session {session_id}")
            
            # Validate session ID and host ID
            if not isinstance(session_id, int) or not isinstance(host_id, int):
                current_app.logger.error(f"❌ Invalid session ID or host ID: {session_id}, {host_id}")
                return None
            
            # Get session first
            current_app.logger.info(f"🔍 DEBUG: Querying LiveSession for session {session_id}")
            live_session_obj = LiveSession.query.get(session_id)
            if not live_session_obj:
                current_app.logger.error(f"❌ Session not found: {session_id}")
                return None
                
            current_app.logger.info(f"🔍 DEBUG: Found session {session_id}, title: {live_session_obj.title}")
                
            host_user = User.query.get(host_id)
            if not host_user:
                current_app.logger.error(f"❌ Host user not found: {host_id}")
                return None
            
            current_app.logger.info(f"🔍 DEBUG: Found host user {host_id}, username: {host_user.username}")
            
            # Additional validation - check if session belongs to host
            if live_session_obj.host_id != host_id:
                current_app.logger.error(f"❌ Host ID mismatch: session.host_id={live_session_obj.host_id} != provided_host_id={host_id}")
                return None
            
            # Check if session is active (warning only, we still create summary for ended sessions)
            if not live_session_obj.is_active:
                current_app.logger.warning(f"⚠️ Session {session_id} is not active, but creating summary anyway")
            
            blockchain = getattr(current_app, "blockchain", None)
            if not blockchain:
                current_app.logger.error(f"❌ Blockchain not available")
                return None
            
            current_app.logger.info(f"🔍 DEBUG: Blockchain available, calculating session totals")
            
            # Calculate session totals from all individual blocks
            session_stats = get_session_totals_for_summary(session_id)
            
            tx_timestamp = datetime.utcnow()
            
            # Create comprehensive summary transaction
            summary_tx = TransactionModel(
                from_user=None,
                to_user=host_id,
                track_id=None,
                amount=float(session_stats.get('total_host_mccc', 0)),
                tx_type="live_session_host_summary",
                user_id=host_id,
                block_id=None,
                data=json.dumps({
                    "session_id": session_id,
                    "session_title": live_session_obj.title,
                    "host_id": host_id,
                    "host_username": host_user.username,
                    "session_start_time": live_session_obj.start_time.isoformat() if hasattr(live_session_obj.start_time, 'isoformat') else str(live_session_obj.start_time) if live_session_obj.start_time else None,
                    "session_end_time": live_session_obj.ended_at.isoformat() if hasattr(live_session_obj.ended_at, 'isoformat') else str(live_session_obj.ended_at) if live_session_obj.ended_at else tx_timestamp.isoformat(),
                    "session_duration_seconds": session_stats.get('session_duration_seconds', 0),
                    "total_viewers": session_stats.get('total_viewers', 0),
                    "peak_viewers": session_stats.get('peak_viewers', 0),
                    "total_watch_time": session_stats.get('total_watch_time', 0),
                    "total_interactions": session_stats.get('total_interactions', 0),
                    "interaction_breakdown": session_stats.get('interaction_breakdown', {}),
                    "host_totals": {
                        "mccc": float(session_stats.get('total_host_mccc', 0)),
                        "fuel": float(session_stats.get('total_host_fuel', 0)),
                        "gas": float(session_stats.get('total_host_gas', 0))
                    },
                    "emoji": "🎬",
                    "event_type": "host_summary",
                    "timestamp": tx_timestamp.isoformat() if hasattr(tx_timestamp, 'isoformat') else str(tx_timestamp)
                }),
                timestamp=tx_timestamp
            )
            
            # Get all individual session blocks to include in summary from main blockchain
            live_session_blocks = db.session.query(_BlockModel).filter(
                db.or_(
                    _BlockModel.data.like(f'%"session_id": {session_id}%'),
                    _BlockModel.data.like(f'%"session_id": "{session_id}"%')
                ),
                _BlockModel.block_type != 'LIVE_SESSION_SUMMARY'  # Exclude summary blocks
            ).all()
            
            current_app.logger.info(f"🔍 Found {len(live_session_blocks)} individual blocks for session {session_id}")
            
            # Calculate detailed breakdowns
            watchtime_blocks = []
            sia_blocks = []
            total_watchtime_seconds = 0
            
            # Create subblocks data and categorize blocks
            subblocks_data = []
            for block in live_session_blocks:
                try:
                    block_data = json.loads(block.data)
                    subblocks_data.append({
                        "index": block.index,
                        "type": block.block_type,
                        "timestamp": block.timestamp.isoformat() if hasattr(block.timestamp, 'isoformat') else str(block.timestamp),
                        "hash": block.hash,
                        "data": block_data
                    })
                    
                    # Categorize blocks for detailed breakdowns
                    if _is_watchtime_block_type(block.block_type):
                        watchtime_blocks.append(block)
                        if isinstance(block_data, list):
                            txs = block_data
                        elif isinstance(block_data, dict):
                            txs = block_data.get("transactions") or []
                        else:
                            txs = []
                        for tx in txs:
                            if not isinstance(tx, dict):
                                continue
                            tx_data = tx.get("data") or {}
                            if isinstance(tx_data, str):
                                try:
                                    tx_data = json.loads(tx_data)
                                except Exception:
                                    tx_data = {}
                            if 'watchtime_viewer' in str(tx.get("tx_type") or "") and tx_data.get("watch_time_seconds"):
                                total_watchtime_seconds += float(tx_data["watch_time_seconds"])
                    elif _is_sia_block_type(block.block_type):
                        sia_blocks.append(block)
                        
                except Exception as e:
                    current_app.logger.warning(f"⚠️ Failed to parse block {block.index} for subblocks: {e}")
            
            # Calculate accumulated resources for each category
            watchtime_resources = {'mccc': 0, 'fuel': 0, 'gas': 0}
            sia_resources = {'mccc': 0, 'fuel': 0, 'gas': 0}
            
            # Calculate watchtime resources
            for block in watchtime_blocks:
                try:
                    block_data = json.loads(block.data)
                    txs = block_data if isinstance(block_data, list) else block_data.get("transactions") or []
                    for tx in txs:
                        if not isinstance(tx, dict):
                            continue
                        tx_data = tx.get("data") or {}
                        if isinstance(tx_data, str):
                            try:
                                tx_data = json.loads(tx_data)
                            except Exception:
                                tx_data = {}
                        for key in ("viewer_mccc", "viewer_fuel", "viewer_gas"):
                            if tx_data.get(key):
                                token = key.replace("viewer_", "")
                                watchtime_resources[token] += float(tx_data[key])
                except Exception:
                    pass
            
            # Calculate SIA resources
            for block in sia_blocks:
                try:
                    block_data = json.loads(block.data)
                    if 'transactions' in block_data:
                        for tx in block_data['transactions']:
                            if tx.get('type') in ['love', 'boost', 'tip']:
                                sia_resources['mccc'] += float(tx.get('mccc', 0))
                                sia_resources['fuel'] += float(tx.get('fuel', 0))
                                sia_resources['gas'] += float(tx.get('gas', 0))
                except:
                    pass
            
            # Get previous block hash from blockchain
            latest_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            previous_hash = latest_block.hash if latest_block else ""

            # Create proper BlockchainBlock for summary with all session data
            summary_block = BlockchainBlock(
                index=0,  # Will be set by save_to_db
                previous_hash=previous_hash,
                transactions=[{
                    "type": "LIVE_SESSION_SUMMARY",
                    "user_id": host_id,
                    "timestamp": tx_timestamp.isoformat(),
                    "emoji": "📊",
                    "mccc": format_decimal(session_stats.get('total_host_mccc', 0)),
                    "fuel": format_decimal(session_stats.get('total_host_fuel', 0)),
                    "gas": format_decimal(session_stats.get('total_host_gas', 0)),
                    "burned": {
                        "mccc": format_decimal(session_stats.get('total_chain_mccc', 0)),
                        "fuel": format_decimal(session_stats.get('total_chain_fuel', 0)),
                        "gas": format_decimal(session_stats.get('total_chain_gas', 0))
                    },
                    "total_resources": {
                        "mccc": format_decimal(float(session_stats.get('total_host_mccc', 0)) + float(session_stats.get('total_viewer_mccc', 0)) + float(session_stats.get('total_chain_mccc', 0))),
                        "fuel": format_decimal(float(session_stats.get('total_host_fuel', 0)) + float(session_stats.get('total_viewer_fuel', 0)) + float(session_stats.get('total_chain_fuel', 0))),
                        "gas": format_decimal(float(session_stats.get('total_host_gas', 0)) + float(session_stats.get('total_viewer_gas', 0)) + float(session_stats.get('total_chain_gas', 0)))
                    },
                    "seconds": float(session_stats.get('session_duration_seconds', 0)),
                    "used_aia": 0.0,
                    "rewards": {
                        "viewer": {
                            "mccc": format_decimal(session_stats.get('total_viewer_mccc', 0)),
                            "fuel": format_decimal(session_stats.get('total_viewer_fuel', 0)),
                            "gas": format_decimal(session_stats.get('total_viewer_gas', 0))
                        },
                        "host": {
                            "mccc": format_decimal(session_stats.get('total_host_mccc', 0)),
                            "fuel": format_decimal(session_stats.get('total_host_fuel', 0)),
                            "gas": format_decimal(session_stats.get('total_host_gas', 0))
                        },
                        "chain": {
                            "mccc": format_decimal(session_stats.get('total_chain_mccc', 0)),
                            "fuel": format_decimal(session_stats.get('total_chain_fuel', 0)),
                            "gas": format_decimal(session_stats.get('total_chain_gas', 0))
                        }
                    },
                    "session_id": session_id,
                    "host_id": host_id,
                    "sia_points": float(session_stats.get('total_sia_points', 0) or 0),
                    "total_viewers": session_stats.get('total_viewers', 0),
                    "peak_viewers": session_stats.get('peak_viewers', 0),
                    "total_watch_time": session_stats.get('total_watch_time', 0),
                    "interaction_breakdown": session_stats.get('interaction_breakdown', {}),
                    "session_title": live_session_obj.title,
                    "session_start_time": live_session_obj.start_time.isoformat() if hasattr(live_session_obj.start_time, 'isoformat') else str(live_session_obj.start_time) if live_session_obj.start_time else None,
                    "session_end_time": live_session_obj.ended_at.isoformat() if hasattr(live_session_obj.ended_at, 'isoformat') else str(live_session_obj.ended_at) if live_session_obj.ended_at else tx_timestamp.isoformat(),
                    "individual_blocks": subblocks_data,  # Include all individual blocks
                    "block_count": len(subblocks_data),  # Number of individual blocks
                    # Enhanced detailed breakdowns
                    "watchtime_breakdown": {
                        "blocks_count": len(watchtime_blocks),
                        "total_seconds": total_watchtime_seconds,
                        "accumulated_resources": {
                            "mccc": round(watchtime_resources['mccc'], 8),
                            "fuel": round(watchtime_resources['fuel'], 8),
                            "gas": round(watchtime_resources['gas'], 8)
                        }
                    },
                    "sia_breakdown": {
                        "blocks_count": len(sia_blocks),
                        "total_interactions": session_stats.get('total_interactions', 0),
                        "interaction_types": session_stats.get('interaction_breakdown', {}),
                        "accumulated_resources": {
                            "mccc": round(sia_resources['mccc'], 8),
                            "fuel": round(sia_resources['fuel'], 8),
                            "gas": round(sia_resources['gas'], 8)
                        }
                    },
                    "full_totals": {
                        "total_blocks": len(subblocks_data),
                        "total_resources": {
                            "host": {
                                "mccc": round(float(session_stats.get('total_host_mccc', 0)), 8),
                                "fuel": round(float(session_stats.get('total_host_fuel', 0)), 8),
                                "gas": round(float(session_stats.get('total_host_gas', 0)), 8)
                            },
                            "viewer": {
                                "mccc": round(float(session_stats.get('total_viewer_mccc', 0)), 8),
                                "fuel": round(float(session_stats.get('total_viewer_fuel', 0)), 8),
                                "gas": round(float(session_stats.get('total_viewer_gas', 0)), 8)
                            },
                            "chain": {
                                "mccc": round(float(session_stats.get('total_chain_mccc', 0)), 8),
                                "fuel": round(float(session_stats.get('total_chain_fuel', 0)), 8),
                                "gas": round(float(session_stats.get('total_chain_gas', 0)), 8)
                            },
                            "grand_total": {
                                "mccc": round(float(session_stats.get('total_host_mccc', 0)) + float(session_stats.get('total_viewer_mccc', 0)) + float(session_stats.get('total_chain_mccc', 0)), 8),
                                "fuel": round(float(session_stats.get('total_host_fuel', 0)) + float(session_stats.get('total_viewer_fuel', 0)) + float(session_stats.get('total_chain_fuel', 0)), 8),
                                "gas": round(float(session_stats.get('total_host_gas', 0)) + float(session_stats.get('total_viewer_gas', 0)) + float(session_stats.get('total_chain_gas', 0)), 8)
                            }
                        }
                    }
                }],
                subblocks=subblocks_data,  # Include all individual blocks as subblocks
                proof="",  # Will be set by save_to_db
                block_type="LIVE_SESSION_SUMMARY",
                pentablock_type="live_session",
                creator_id=host_id,
                nonce=0
            )
            summary_block.hash = summary_block.compute_hash()
            
            # Create separate transactions for each resource category like daily rewards
            summary_transactions = []
            
            # Debug log session stats
            current_app.logger.info(f"ð Session Stats: {session_stats}")
            
            # Host rewards transaction (create even if 0, like daily rewards)
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "reward_host_mccc",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_host_mccc', 0))),
                "emoji": "ð",
                "source": "live_session",
                "resource": "McCC",
                "tier": "Host",
                "from_user_display": "Isystem3"
            })
            
            # Host fuel transaction
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY", 
                "tx_type": "reward_host_fuel",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_host_fuel', 0))),
                "emoji": "â½",
                "source": "live_session",
                "resource": "FUEL",
                "tier": "Host",
                "from_user_display": "Isystem3"
            })
                
            # Host gas transaction
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "reward_host_gas", 
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_host_gas', 0))),
                "emoji": "â¼",
                "source": "live_session",
                "resource": "GAS",
                "tier": "Host",
                "from_user_display": "Isystem3"
            })
            
            # Viewer rewards transaction
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "reward_viewer_mccc",
                "user_id": host_id,  # Host receives on behalf of viewers
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_viewer_mccc', 0))),
                "emoji": "ð",
                "source": "live_session",
                "resource": "McCC",
                "tier": "Viewer",
                "from_user_display": "Isystem3"
            })
                
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "reward_viewer_fuel",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_viewer_fuel', 0))),
                "emoji": "â½",
                "source": "live_session", 
                "resource": "FUEL",
                "tier": "Viewer",
                "from_user_display": "Isystem3"
            })
                
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "reward_viewer_gas",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_viewer_gas', 0))),
                "emoji": "â¼",
                "source": "live_session",
                "resource": "GAS", 
                "tier": "Viewer",
                "from_user_display": "Isystem3"
            })
            
            # Chain burn transaction (positive values burned into chain)
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "burn_chain_mccc",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_chain_mccc', 0))),
                "emoji": "ð",
                "source": "live_session",
                "resource": "McCC",
                "tier": "Chain",
                "from_user_display": "Isystem3"
            })
                
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "burn_chain_fuel",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_chain_fuel', 0))),
                "emoji": "â½",
                "source": "live_session",
                "resource": "FUEL",
                "tier": "Chain",
                "from_user_display": "Isystem3"
            })
                
            summary_transactions.append({
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "burn_chain_gas",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "amount": float(format_decimal(session_stats.get('total_chain_gas', 0))),
                "emoji": "â¼",
                "source": "live_session",
                "resource": "GAS",
                "tier": "Chain",
                "from_user_display": "Isystem3"
            })
            
            current_app.logger.info(f"ð Created {len(summary_transactions)} summary transactions")
            
            # Create master summary transaction with session details
            summary_tx_data = {
                "type": "LIVE_SESSION_SUMMARY",
                "tx_type": "live_session_host_summary",
                "user_id": host_id,
                "timestamp": tx_timestamp.isoformat(),
                "mccc": format_decimal(session_stats.get('total_host_mccc', 0)),
                "fuel": format_decimal(session_stats.get('total_host_fuel', 0)),
                "gas": format_decimal(session_stats.get('total_host_gas', 0)),
                "emoji": "ð",
                "seconds": float(session_stats.get('session_duration_seconds', 0)),
                "used_aia": 0.0,
                "rewards": {
                    "viewer": {
                        "mccc": format_decimal(session_stats.get('total_viewer_mccc', 0)),
                        "fuel": format_decimal(session_stats.get('total_viewer_fuel', 0)),
                        "gas": format_decimal(session_stats.get('total_viewer_gas', 0))
                    },
                    "host": {
                        "mccc": format_decimal(session_stats.get('total_host_mccc', 0)),
                        "fuel": format_decimal(session_stats.get('total_host_fuel', 0)),
                        "gas": format_decimal(session_stats.get('total_host_gas', 0))
                    },
                    "chain": {
                        "mccc": format_decimal(session_stats.get('total_chain_mccc', 0)),
                        "fuel": format_decimal(session_stats.get('total_chain_fuel', 0)),
                        "gas": format_decimal(session_stats.get('total_chain_gas', 0))
                    }
                },
                # Individual resource totals for easy access at top level
                "total_mccc": float(format_decimal(
                    session_stats.get('total_host_mccc', 0) + 
                    session_stats.get('total_viewer_mccc', 0) + 
                    session_stats.get('total_chain_mccc', 0)
                )),
                "total_fuel": float(format_decimal(
                    session_stats.get('total_host_fuel', 0) + 
                    session_stats.get('total_viewer_fuel', 0) + 
                    session_stats.get('total_chain_fuel', 0)
                )),
                "total_gas": float(format_decimal(
                    session_stats.get('total_host_gas', 0) + 
                    session_stats.get('total_viewer_gas', 0) + 
                    session_stats.get('total_chain_gas', 0)
                )),
                "session_id": session_id,
                "host_id": host_id,
                "host_username": host_user.username,
                "sia_points": float(session_stats.get('total_sia_points', 0) or 0),
                "total_viewers": session_stats.get('total_viewers', 0),
                "peak_viewers": session_stats.get('peak_viewers', 0),
                "total_watch_time": session_stats.get('total_watch_time', 0),
                "interaction_breakdown": session_stats.get('interaction_breakdown', {}),
                "session_title": live_session_obj.title,
                "session_start_time": live_session_obj.start_time.isoformat() if hasattr(live_session_obj.start_time, 'isoformat') else str(live_session_obj.start_time) if live_session_obj.start_time else None,
                "session_end_time": live_session_obj.ended_at.isoformat() if hasattr(live_session_obj.ended_at, 'isoformat') else str(live_session_obj.ended_at) if live_session_obj.ended_at else tx_timestamp.isoformat(),
                "session_duration_seconds": session_stats.get('session_duration_seconds', 0),
                "individual_blocks": subblocks_data,  # Include all individual blocks
                "block_count": len(subblocks_data),  # Number of individual blocks
                "watchtime_blocks": len(watchtime_blocks),
                "sia_blocks": len(sia_blocks),
                # Enhanced detailed breakdowns
                "sia_breakdown": {
                    "blocks_count": len(sia_blocks),
                    "total_interactions": session_stats.get('total_interactions', 0),
                    "interaction_types": {
                        "love": session_stats.get('interaction_breakdown', {}).get('love', 0),
                        "boost": session_stats.get('interaction_breakdown', {}).get('boost', 0),
                        "tip": session_stats.get('interaction_breakdown', {}).get('tip', 0)
                    },
                    "interaction_counts": {
                        "love_count": session_stats.get('interaction_points_breakdown', {}).get('love', 0),
                        "boost_count": session_stats.get('interaction_points_breakdown', {}).get('boost', 0),
                        "tip_count": session_stats.get('interaction_points_breakdown', {}).get('tip', 0),
                    },
                    "accumulated_resources": {
                        "mccc": round(sia_resources['mccc'], 8),
                        "fuel": round(sia_resources['fuel'], 8),
                        "gas": round(sia_resources['gas'], 8)
                    }
                },
                "watchtime_breakdown": {
                    "blocks_count": len(watchtime_blocks),
                    "total_seconds": total_watchtime_seconds,
                    "accumulated_resources": {
                        "mccc": round(watchtime_resources['mccc'], 8),
                        "fuel": round(watchtime_resources['fuel'], 8),
                        "gas": round(watchtime_resources['gas'], 8)
                    }
                },
                "total_accumulated": {
                    "by_category": {
                        "host": {
                            "mccc": float(format_decimal(session_stats.get('total_host_mccc', 0))),
                            "fuel": float(format_decimal(session_stats.get('total_host_fuel', 0))),
                            "gas": float(format_decimal(session_stats.get('total_host_gas', 0)))
                        },
                        "viewer": {
                            "mccc": float(format_decimal(session_stats.get('total_viewer_mccc', 0))),
                            "fuel": float(format_decimal(session_stats.get('total_viewer_fuel', 0))),
                            "gas": float(format_decimal(session_stats.get('total_viewer_gas', 0)))
                        },
                        "chain": {
                            "mccc": float(format_decimal(session_stats.get('total_chain_mccc', 0))),
                            "fuel": float(format_decimal(session_stats.get('total_chain_fuel', 0))),
                            "gas": float(format_decimal(session_stats.get('total_chain_gas', 0)))
                        }
                    },
                    "by_resource_type": {
                        "total_mccc": {
                            "host": float(format_decimal(session_stats.get('total_host_mccc', 0))),
                            "viewer": float(format_decimal(session_stats.get('total_viewer_mccc', 0))),
                            "chain": float(format_decimal(session_stats.get('total_chain_mccc', 0))),
                            "grand_total": float(format_decimal(
                                session_stats.get('total_host_mccc', 0) + 
                                session_stats.get('total_viewer_mccc', 0) + 
                                session_stats.get('total_chain_mccc', 0)
                            ))
                        },
                        "total_fuel": {
                            "host": float(format_decimal(session_stats.get('total_host_fuel', 0))),
                            "viewer": float(format_decimal(session_stats.get('total_viewer_fuel', 0))),
                            "chain": float(format_decimal(session_stats.get('total_chain_fuel', 0))),
                            "grand_total": float(format_decimal(
                                session_stats.get('total_host_fuel', 0) + 
                                session_stats.get('total_viewer_fuel', 0) + 
                                session_stats.get('total_chain_fuel', 0)
                            ))
                        },
                        "total_gas": {
                            "host": float(format_decimal(session_stats.get('total_host_gas', 0))),
                            "viewer": float(format_decimal(session_stats.get('total_viewer_gas', 0))),
                            "chain": float(format_decimal(session_stats.get('total_chain_gas', 0))),
                            "grand_total": float(format_decimal(
                                session_stats.get('total_host_gas', 0) + 
                                session_stats.get('total_viewer_gas', 0) + 
                                session_stats.get('total_chain_gas', 0)
                            ))
                        }
                    },
                    "grand_totals": {
                        "total_mccc": float(format_decimal(
                            session_stats.get('total_host_mccc', 0) + 
                            session_stats.get('total_viewer_mccc', 0) + 
                            session_stats.get('total_chain_mccc', 0)
                        )),
                        "total_fuel": float(format_decimal(
                            session_stats.get('total_host_fuel', 0) + 
                            session_stats.get('total_viewer_fuel', 0) + 
                            session_stats.get('total_chain_fuel', 0)
                        )),
                        "total_gas": float(format_decimal(
                            session_stats.get('total_host_gas', 0) + 
                            session_stats.get('total_viewer_gas', 0) + 
                            session_stats.get('total_chain_gas', 0)
                        ))
                    }
                },
                "session_metrics": {
                    "total_interactions": session_stats.get('total_interactions', 0),
                    "interaction_breakdown": session_stats.get('interaction_breakdown', {}),
                    "average_watchtime_per_viewer": round(session_stats.get('total_watch_time', 0) / max(session_stats.get('total_viewers', 1), 2) if session_stats.get('total_viewers', 0) > 0 else 0),
                    "peak_viewers": session_stats.get('peak_viewers', 0),
                    "session_efficiency": round(session_stats.get('total_interactions', 0) / max(session_stats.get('session_duration_seconds', 1), 2) if session_stats.get('session_duration_seconds', 0) > 0 else 0),
                    "resource_burn_rate": {
                        "mccc_burn_percentage": round(float(session_stats.get('total_chain_mccc', 0)) / max(float(session_stats.get('total_host_mccc', 0)) + float(session_stats.get('total_viewer_mccc', 0)), 2) * 100, 2) if (float(session_stats.get('total_host_mccc', 0)) + float(session_stats.get('total_viewer_mccc', 0))) > 0 else 0,
                        "fuel_burn_percentage": round(float(session_stats.get('total_chain_fuel', 0)) / max(float(session_stats.get('total_host_fuel', 0)) + float(session_stats.get('total_viewer_fuel', 0)), 2) * 100, 2) if (float(session_stats.get('total_host_fuel', 0)) + float(session_stats.get('total_viewer_fuel', 0))) > 0 else 0,
                        "gas_burn_percentage": round(float(session_stats.get('total_chain_gas', 0)) / max(float(session_stats.get('total_host_gas', 0)) + float(session_stats.get('total_viewer_gas', 0)), 2) * 100, 2) if (float(session_stats.get('total_host_gas', 0)) + float(session_stats.get('total_viewer_gas', 0))) > 0 else 0
                    },
                    "performance_indicators": {
                        "engagement_score": min(100, max(0, round(session_stats.get('total_interactions', 0) / max(session_stats.get('total_viewers', 1), 2) * 100)) if session_stats.get('total_viewers', 0) > 0 else 0),
                        "viewer_satisfaction": round((session_stats.get('total_watch_time', 0) / max(session_stats.get('total_viewers', 1), 2) * 100) if session_stats.get('total_viewers', 0) > 0 else 0),
                        "host_performance": round((session_stats.get('total_interactions', 0) / max(session_stats.get('session_duration_seconds', 1), 2) * 100) if session_stats.get('session_duration_seconds', 0) > 0 else 0),
                        "resource_efficiency": 0,  # Simplified to avoid syntax errors
                        "retention_rate": round(session_stats.get('total_watch_time', 0) / max(session_stats.get('session_duration_seconds', 1), 2) * 100, 2) if session_stats.get('session_duration_seconds', 0) > 0 else 0,
                    },
                    "host_analytics": {
                        "total_mccc": float(format_decimal(session_stats.get('total_host_mccc', 0))),
                        "total_fuel": float(format_decimal(session_stats.get('total_host_fuel', 0))),
                        "total_gas": float(format_decimal(session_stats.get('total_host_gas', 0))),
                        "efficiency_score": 0,  # Simplified
                        "resource_utilization": {
                            "mccc_efficiency": 0,  # Simplified
                            "fuel_efficiency": 0,  # Simplified
                            "gas_efficiency": 0   # Simplified
                        }
                    },
                    "chain_analytics": {
                        "total_mccc_burned": float(format_decimal(session_stats.get('total_chain_mccc', 0))),
                        "total_fuel_burned": float(format_decimal(session_stats.get('total_chain_fuel', 0))),
                        "total_gas_burned": float(format_decimal(session_stats.get('total_chain_gas', 0))),
                        "burn_efficiency": {
                            "mccc_per_second": round(session_stats.get('total_chain_mccc', 0) / max(session_stats.get('session_duration_seconds', 1), 2), 2),
                            "fuel_per_second": round(session_stats.get('total_chain_fuel', 0) / max(session_stats.get('session_duration_seconds', 1), 2), 2),
                            "gas_per_second": round(session_stats.get('total_chain_gas', 0) / max(session_stats.get('session_duration_seconds', 1), 2), 2)
                        }
                    },
                    "timing_analytics": {
                        "start_time": live_session_obj.start_time.isoformat() if hasattr(live_session_obj.start_time, 'isoformat') else str(live_session_obj.start_time) if live_session_obj.start_time else None,
                        "end_time": live_session_obj.ended_at.isoformat() if hasattr(live_session_obj.ended_at, 'isoformat') else str(live_session_obj.ended_at) if live_session_obj.ended_at else None,
                        "duration_formatted": "0h 0m",  # Simplified to avoid syntax errors
                        "peak_activity_time": None,  # Could be calculated from interactions
                        "average_interaction_interval": round(session_stats.get('session_duration_seconds', 0) / max(session_stats.get('total_interactions', 1), 2) if session_stats.get('total_interactions', 0) > 0 else 0),
                        "interaction_frequency": "0 interactions/minute",  # Simplified to avoid syntax errors
                        "session_quality_score": min(100, max(0, round(session_stats.get('total_interactions', 0) / max(session_stats.get('session_duration_seconds', 1), 2) * 100)) if session_stats.get('session_duration_seconds', 0) > 0 else 0),
                        "engagement_distribution": {
                            "interaction_density": round(session_stats.get('total_interactions', 0) / max(session_stats.get('session_duration_seconds', 1), 2) if session_stats.get('session_duration_seconds', 0) > 0 else 0),
                            "viewer_retention": round((session_stats.get('total_viewers', 0) / max(session_stats.get('total_viewers', 1), 2) * 100) if session_stats.get('total_viewers', 0) > 0 else 0),
                            "session_momentum": round(session_stats.get('total_interactions', 0) / (session_stats.get('session_duration_seconds', 0) / 60), 2) if session_stats.get('session_duration_seconds', 0) > 0 else 0
                        },
                    },
                    "predictive_analytics": {
                        "viewer_engagement_trend": "increasing" if session_stats.get('total_viewers', 0) > 1 else "stable",
                        "interaction_velocity_trend": "accelerating" if session_stats.get('total_interactions', 0) > 10 else "normal",
                        "content_consumption_rate": "0 interactions/minute",  # Simplified
                        "audience_retention_prediction": "0% likely to return",  # Simplified
                        "stream_quality_score": 0,  # Simplified
                        "monetization_potential": "$0.00 potential revenue",  # Simplified
                    },
                    "real_time_insights": {
                        "optimal_streaming_duration": "5 minutes for peak engagement",  # Simplified
                        "peak_engagement_time": None,  # Could track when interactions peak
                        "viewer_lifecycle_analysis": {
                            "new_viewers": len([v for v in session_stats.get('unique_viewers', []) if v not in session_stats.get('returning_viewers', [])]),
                            "returning_viewers": len([v for v in session_stats.get('returning_viewers', []) if v not in session_stats.get('unique_viewers', [])]),
                            "conversion_rate": "0%"  # Simplified to avoid syntax errors
                        }
                    }
                },
                "blockchain_integrated": True,
                "emoji": "📊",
                "event_type": "host_summary"
            }
            
            # Log the complete data structure for debugging
            current_app.logger.info(f"📊 Summary data structure: {summary_tx_data.keys()}")
            current_app.logger.info(f"📊 Block counts: watchtime={summary_tx_data.get('watchtime_blocks', 'N/A')}, sia={summary_tx_data.get('sia_blocks', 'N/A')}, total={summary_tx_data.get('block_count', 'N/A')}")
            current_app.logger.info(f"📊 Total resources: McCC={summary_tx_data.get('total_accumulated', {}).get('mccc', 'N/A')}, FUEL={summary_tx_data.get('total_accumulated', {}).get('fuel', 'N/A')}, GAS={summary_tx_data.get('total_accumulated', {}).get('gas', 'N/A')}")
            
            # Only include summary transactions + master summary (no individual transactions)
            current_app.logger.info(f"🔍 Creating accumulated summary for session {session_id}")
            
            # Combine only summary transactions + master summary
            all_transactions = summary_transactions + [summary_tx_data]
            
            current_app.logger.info(f"🔍 DEBUG: Attempting to save summary block to database")
            saved_block_result = save_live_session_block_to_db(summary_block, all_transactions)
            if saved_block_result:
                saved_block, block_index = saved_block_result
                current_app.logger.info(f"🔗 Created host summary block: {block_index}")
                current_app.logger.info(f"✅ DEBUG: Summary creation completed successfully for session {session_id}")
                return saved_block
            else:
                current_app.logger.error(f"❌ Failed to save summary block")
                current_app.logger.error(f"❌ DEBUG: Summary creation failed for session {session_id}")
                return None
            
    except Exception as e:
        print(f"🔍 PRINT: Exception in summary creation: {e}")
        current_app.logger.error(f"❌ Failed to create live session host summary block: {e}")
        import traceback
        traceback.print_exc()
        current_app.logger.error(f"❌ DEBUG: Exception in summary creation for session {session_id}: {e}")
        return None


def get_session_totals_for_summary(session_id: int) -> Dict[str, Any]:
    """
    Calculate totals for a live session by aggregating all individual blocks.
    This function reads all individual SIA and watchtime blocks from the main blockchain and aggregates their data.
    """
    try:
        from flask import current_app
        from blockchain_models import BlockModel as _BlockModel
        with current_app.app_context():
            # Initialize totals before any early return
            totals = {
                'session_duration_seconds': 0,
                'total_viewers': 0,
                'peak_viewers': 0,
                'total_watch_time': 0,
                'total_interactions': 0,
                'total_sia_points': 0.0,
                'interaction_breakdown': {'love': 0, 'boost': 0, 'tip': 0},
                'interaction_points_breakdown': {'love': 0.0, 'boost': 0.0, 'tip': 0.0},
                'total_viewer_mccc': Decimal('0'),
                'total_viewer_fuel': Decimal('0'),
                'total_viewer_gas': Decimal('0'),
                'total_host_mccc': Decimal('0'),
                'total_host_fuel': Decimal('0'),
                'total_host_gas': Decimal('0'),
                'total_chain_mccc': Decimal('0'),
                'total_chain_fuel': Decimal('0'),
                'total_chain_gas': Decimal('0'),
            }
            
            # FIX: Query main blockchain blocks instead of _BlockModel
            # The actual SIA and watchtime blocks are stored in the main blockchain
            live_session_blocks = db.session.query(_BlockModel).filter(
                db.or_(
                    _BlockModel.data.like(f'%"session_id": {session_id}%'),
                    _BlockModel.data.like(f'%"session_id": "{session_id}"%')
                ),
                _BlockModel.block_type != 'LIVE_SESSION_SUMMARY'  # Exclude summary blocks
            ).all()
            
            current_app.logger.info(f"🔍 Found {len(live_session_blocks)} blockchain blocks for session {session_id}")
            
            if len(live_session_blocks) == 0:
                current_app.logger.warning(f"⚠️ No blocks found for session {session_id} - summary will be all zeros")
                return totals
            
            from live_session_economics import sia_points_from_tx_payload

            # Track unique viewers
            unique_viewers = set()
            
            current_app.logger.info(f"🔍 Starting aggregation for session {session_id}")
            
            # Aggregate data from all blocks
            for block in live_session_blocks:
                try:
                    block_data = json.loads(block.data)
                    current_app.logger.info(f"🔍 Processing block {block.index}: {block.block_type}")
                    
                    # Our blocks store transaction data directly, not nested under 'transactions'
                    if isinstance(block_data, list):
                        transactions = block_data
                    elif isinstance(block_data, dict) and 'transactions' in block_data:
                        transactions = block_data['transactions']
                    else:
                        current_app.logger.warning(f"⚠️ Block {block.index} has unexpected data structure")
                        continue
                        
                    for tx in transactions:
                        if isinstance(tx, dict):
                            tx_data = tx.get('data', {})
                            tx_type = tx.get('tx_type', '')
                            
                            if tx.get('from_user') and (
                                'watchtime_viewer' in tx_type or 'sia_viewer' in tx_type
                            ):
                                unique_viewers.add(tx['from_user'])
                                
                            # Count SIA viewer interactions (one block leg per send)
                            if 'sia_viewer' in tx_type:
                                interaction_type = tx_data.get('interaction', 'unknown')
                                sia_pts = sia_points_from_tx_payload(tx_data, interaction_type)
                                if interaction_type in totals['interaction_breakdown']:
                                    totals['interaction_breakdown'][interaction_type] += 1
                                if interaction_type in totals['interaction_points_breakdown']:
                                    totals['interaction_points_breakdown'][interaction_type] += sia_pts
                                totals['total_interactions'] += 1
                                totals['total_sia_points'] += sia_pts
                            
                            # FIX: Aggregate rewards from all transaction types, avoiding double-counting
                            # SIA blocks have both viewer and host transactions with duplicate reward data
                            # Watchtime blocks have viewer, host, and summary transactions
                            # We only count from viewer/summary transactions to avoid duplication
                            
                            # SIA viewer transactions (avoid host transactions which duplicate data)
                            if 'sia_viewer' in tx_type:
                                # Aggregate host rewards (from viewer transaction)
                                if tx_data.get('host_mccc'):
                                    totals['total_host_mccc'] += Decimal(str(tx_data['host_mccc']))
                                if tx_data.get('host_fuel'):
                                    totals['total_host_fuel'] += Decimal(str(tx_data['host_fuel']))
                                if tx_data.get('host_gas'):
                                    totals['total_host_gas'] += Decimal(str(tx_data['host_gas']))
                                    
                                # Aggregate viewer costs
                                if tx_data.get('viewer_mccc'):
                                    totals['total_viewer_mccc'] += abs(Decimal(str(tx_data['viewer_mccc'])))
                                if tx_data.get('viewer_fuel'):
                                    totals['total_viewer_fuel'] += abs(Decimal(str(tx_data['viewer_fuel'])))
                                if tx_data.get('viewer_gas'):
                                    totals['total_viewer_gas'] += abs(Decimal(str(tx_data['viewer_gas'])))
                                
                                # Aggregate chain fees (from viewer transaction - use viewer-side chain value)
                                if tx_data.get('chain_mccc'):
                                    totals['total_chain_mccc'] += Decimal(str(tx_data['chain_mccc']))
                                if tx_data.get('chain_fuel'):
                                    totals['total_chain_fuel'] += Decimal(str(tx_data['chain_fuel']))
                                if tx_data.get('chain_gas'):
                                    totals['total_chain_gas'] += Decimal(str(tx_data['chain_gas']))
                            
                            # Watchtime viewer transactions
                            elif 'watchtime_viewer' in tx_type:
                                # Aggregate host rewards
                                if tx_data.get('host_mccc'):
                                    totals['total_host_mccc'] += Decimal(str(tx_data['host_mccc']))
                                if tx_data.get('host_fuel'):
                                    totals['total_host_fuel'] += Decimal(str(tx_data['host_fuel']))
                                if tx_data.get('host_gas'):
                                    totals['total_host_gas'] += Decimal(str(tx_data['host_gas']))
                                    
                                # Aggregate viewer costs
                                if tx_data.get('viewer_mccc'):
                                    totals['total_viewer_mccc'] += abs(Decimal(str(tx_data['viewer_mccc'])))
                                if tx_data.get('viewer_fuel'):
                                    totals['total_viewer_fuel'] += abs(Decimal(str(tx_data['viewer_fuel'])))
                                if tx_data.get('viewer_gas'):
                                    totals['total_viewer_gas'] += abs(Decimal(str(tx_data['viewer_gas'])))
                                
                                # Aggregate chain fees
                                if tx_data.get('chain_mccc'):
                                    totals['total_chain_mccc'] += Decimal(str(tx_data['chain_mccc']))
                                if tx_data.get('chain_fuel'):
                                    totals['total_chain_fuel'] += Decimal(str(tx_data['chain_fuel']))
                                if tx_data.get('chain_gas'):
                                    totals['total_chain_gas'] += Decimal(str(tx_data['chain_gas']))
                                
                                # Aggregate watch time
                                if tx_data.get('watch_time_seconds'):
                                    totals['total_watch_time'] += tx_data['watch_time_seconds']
                            
                            # Watchtime summary transactions (aggregate totals directly)
                            elif 'watchtime_summary' in tx_type:
                                # Aggregate total rewards from summary
                                if tx_data.get('total_mccc'):
                                    totals['total_host_mccc'] += Decimal(str(tx_data['total_mccc']))
                                if tx_data.get('total_fuel'):
                                    totals['total_host_fuel'] += Decimal(str(tx_data['total_fuel']))
                                if tx_data.get('total_gas'):
                                    totals['total_host_gas'] += Decimal(str(tx_data['total_gas']))
                                
                                # Aggregate chain totals from summary
                                if tx_data.get('total_chain_mccc'):
                                    totals['total_chain_mccc'] += Decimal(str(tx_data['total_chain_mccc']))
                                if tx_data.get('total_chain_fuel'):
                                    totals['total_chain_fuel'] += Decimal(str(tx_data['total_chain_fuel']))
                                if tx_data.get('total_chain_gas'):
                                    totals['total_chain_gas'] += Decimal(str(tx_data['total_chain_gas']))
                                
                            # Also aggregate from all other transaction types to ensure complete data
                            else:
                                # Aggregate any other resource transactions
                                if tx.get('amount') and tx.get('resource'):
                                    resource = tx.get('resource').lower()
                                    amount = Decimal(str(tx.get('amount')))
                                    
                                    # Categorize by transaction type
                                    if 'burn' in tx_type.lower() or 'chain' in tx_type.lower():
                                        if 'mccc' in resource:
                                            totals['total_chain_mccc'] += amount
                                        elif 'fuel' in resource:
                                            totals['total_chain_fuel'] += amount
                                        elif 'gas' in resource:
                                            totals['total_chain_gas'] += amount
                                    elif 'host' in tx_type.lower():
                                        if 'mccc' in resource:
                                            totals['total_host_mccc'] += amount
                                        elif 'fuel' in resource:
                                            totals['total_host_fuel'] += amount
                                        elif 'gas' in resource:
                                            totals['total_host_gas'] += amount
                                    elif 'viewer' in tx_type.lower():
                                        if 'mccc' in resource:
                                            totals['total_viewer_mccc'] += abs(amount)
                                        elif 'fuel' in resource:
                                            totals['total_viewer_fuel'] += abs(amount)
                                        elif 'gas' in resource:
                                            totals['total_viewer_gas'] += abs(amount)
                
                except (json.JSONDecodeError, KeyError, TypeError) as e:
                    current_app.logger.warning(f"Failed to parse block {block.index}: {e}")
                    continue
            
            # Calculate derived values
            totals['total_viewers'] = len(unique_viewers)
            
            # Calculate explicit burn: viewer_spent - (host_received + chain_received)
            # This tracks the value that disappears from the system
            totals['burned_mccc'] = totals['total_viewer_mccc'] - (totals['total_host_mccc'] + totals['total_chain_mccc'])
            totals['burned_fuel'] = totals['total_viewer_fuel'] - (totals['total_host_fuel'] + totals['total_chain_fuel'])
            totals['burned_gas'] = totals['total_viewer_gas'] - (totals['total_host_gas'] + totals['total_chain_gas'])
            
            # Ensure burn values are not negative (in case of calculation errors)
            totals['burned_mccc'] = max(totals['burned_mccc'], Decimal('0'))
            totals['burned_fuel'] = max(totals['burned_fuel'], Decimal('0'))
            totals['burned_gas'] = max(totals['burned_gas'], Decimal('0'))
            
            # Log final totals
            current_app.logger.info(f"📊 Final totals for session {session_id}:")
            current_app.logger.info(f"  - Host: MCCC={totals['total_host_mccc']}, FUEL={totals['total_host_fuel']}, GAS={totals['total_host_gas']}")
            current_app.logger.info(f"  - Viewer: MCCC={totals['total_viewer_mccc']}, FUEL={totals['total_viewer_fuel']}, GAS={totals['total_viewer_gas']}")
            current_app.logger.info(f"  - Chain: MCCC={totals['total_chain_mccc']}, FUEL={totals['total_chain_fuel']}, GAS={totals['total_chain_gas']}")
            current_app.logger.info(f"  - Interactions: {totals['total_interactions']}, Viewers: {totals['total_viewers']}")
            
            # Get session duration from session data
            session = LiveSession.query.get(session_id)
            if session and session.start_time:
                end_time = session.ended_at or datetime.utcnow()
                start_time = session.start_time if hasattr(session.start_time, 'total_seconds') else datetime.fromisoformat(session.start_time) if isinstance(session.start_time, str) else session.start_time
                end_time = end_time if hasattr(end_time, 'total_seconds') else datetime.fromisoformat(end_time) if isinstance(end_time, str) else end_time
                totals['session_duration_seconds'] = int((end_time - start_time).total_seconds())
            
            return totals
            
    except Exception as e:
        current_app.logger.error(f"Error calculating session totals: {e}")
        return {
            'session_duration_seconds': 0,
            'total_viewers': 0,
            'peak_viewers': 0,
            'total_watch_time': 0,
            'total_interactions': 0,
            'interaction_breakdown': {'love': 0, 'boost': 0, 'tip': 0},
            'total_host_mccc': 0.0,
            'total_host_fuel': 0.0,
            'total_host_gas': 0.0,
            'total_viewer_mccc': 0.0,
            'total_viewer_fuel': 0.0,
            'total_viewer_gas': 0.0,
            'total_chain_mccc': 0.0,
            'total_chain_fuel': 0.0,
            'total_chain_gas': 0.0
        }
        
        # Calculate chain fees (using FEE_RATE from economics)
        fee_rate = float(FEE_RATE)
        total_mccc = totals['total_host_mccc'] + totals['total_viewer_mccc']
        total_fuel = totals['total_host_fuel'] + totals['total_viewer_fuel']
        total_gas = totals['total_host_gas'] + totals['total_viewer_gas']
        
        totals['total_chain_mccc'] = total_mccc * fee_rate
        totals['total_chain_fuel'] = total_fuel * fee_rate
        totals['total_chain_gas'] = total_gas * fee_rate
        
        # Get session duration from session data
        session = LiveSession.query.get(session_id)
        if session and session.start_time:
            # Convert to datetime if needed
            start_time = session.start_time if hasattr(session.start_time, 'total_seconds') else datetime.fromisoformat(session.start_time) if isinstance(session.start_time, str) else session.start_time
            end_time = session.ended_at or datetime.utcnow()
            end_time = end_time if hasattr(end_time, 'total_seconds') else datetime.fromisoformat(end_time) if isinstance(end_time, str) else end_time
            totals['session_duration_seconds'] = int((end_time - start_time).total_seconds())
            
            return {
                'session_duration_seconds': session_duration,
                'total_viewers': total_viewers,
                'peak_viewers': peak_viewers,
                'total_watch_time': total_watch_time,
                'total_interactions': total_interactions,
                'interaction_breakdown': interaction_counts,
                'total_host_mccc': total_host_mccc * (1 - fee_rate),  # Host gets 87%
                'total_host_fuel': total_host_fuel * (1 - fee_rate),
                'total_host_gas': total_host_gas * (1 - fee_rate),
                'total_viewer_mccc': total_viewer_mccc * (1 - fee_rate),  # Viewers get 87%
                'total_viewer_fuel': total_viewer_fuel * (1 - fee_rate),
                'total_viewer_gas': total_viewer_gas * (1 - fee_rate),
                'total_chain_mccc': total_chain_mccc,  # Chain gets 13%
                'total_chain_fuel': total_chain_fuel,
                'total_chain_gas': total_chain_gas
            }
            
    except Exception as e:
        current_app.logger.error(f"❌ Failed to calculate session totals: {e}")
        return {}
