"""
Blockchain processor routes module
Handles blockchain transaction processing, block creation, and chain management
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import logging

from blockchain_models import db, User, Track
from protocol_compliance import (
    protocol_compliance, blake3_hasher, canonical_cbor, integer_arithmetic,
    unicode_normalizer, transaction_orderer, replay_protector,
    conservation_enforcer, DeterministicError
)

from .. import TransitionInstance, record_transition_instance
from musicchain.core.epoch_clock import next_epoch, current_epoch, get_epoch_clock
from musicchain.core.commitment_construction import construct_commitment, get_commitment_constructor

# Create blueprint
blockchain_bp = Blueprint('blockchain', __name__, url_prefix='/blockchain')


from musicchain.core.universal_transition_observer import observe_transition

@blockchain_bp.route('/process-transaction', methods=['POST'])
@login_required
@observe_transition(transition_instance_id_param="execution_outcome", include_performance=True)
def process_transaction():
    """Process blockchain transaction through Capability Execution Gateway"""
    try:
        from musicchain.core.capability_gateway import execute_capability
        
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        # Validate required fields
        required_fields = ['tx_type', 'from_user', 'to_user', 'amount']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': f'Missing required field: {field}'
                }), 400
        
        # Execute through gateway membrane - ONLY legal mutation ingress
        execution_outcome = execute_capability(
            capability_id="consensus.transaction",
            ingress_data=data,
            user_id=str(current_user.id),
            authority="rust"
        )
        
        if execution_outcome is None:
            return jsonify({
                'success': False,
                'error': 'Execution outcome is None'
            }), 400
        
        if execution_outcome.execution_result.value == "success":
            return jsonify({
                'success': True,
                'transaction_hash': execution_outcome.transition_instance_id,
                'commitment_hash': execution_outcome.commitment_hash,
                'execution_time_ms': execution_outcome.execution_time_ms,
                'message': 'Transaction processed through gateway',
                'audit_trail': execution_outcome.audit_trail
            })
        else:
            return jsonify({
                'success': False,
                'error': execution_outcome.violation_details.get('error', 'Gateway execution failed'),
                'execution_result': execution_outcome.execution_result.value,
                'violation_details': execution_outcome.violation_details
            }), 400

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@blockchain_bp.route('/mine-block', methods=['POST'])
@login_required
def mine_block():
    """Mine a new block"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        # Get pending transactions
        pending_txs = get_pending_transactions()
        
        if not pending_txs:
            return jsonify({'error': 'No pending transactions to mine'}), 400
        
        # Order transactions canonically
        ordering_result = transaction_orderer.order_block_transactions(pending_txs)
        if not ordering_result.success:
            return jsonify({
                'success': False,
                'error': ordering_result.error.value,
                'message': 'Failed to order transactions'
            }), 500
        
        ordered_transactions = ordering_result.data
        
        # Create new block with protocol compliance
        block_data = {
            'previous_hash': get_last_block_hash(),
            'transactions': ordered_transactions,
            'miner_id': current_user.id,
            'nonce': 0,
            'block_height': 0  # Mock block height
        }
        
        # Normalize block data
        normalize_result = unicode_normalizer.normalize_data_structure(block_data)
        if not normalize_result.success:
            return jsonify({
                'success': False,
                'error': normalize_result.error.value,
                'message': 'Block data normalization failed'
            }), 500
        
        normalized_block = normalize_result.data
        
        # Compute canonical block hash
        hash_result = blake3_hasher.hash_block(normalized_block)
        if not hash_result.success:
            return jsonify({
                'success': False,
                'error': hash_result.error.value,
                'message': 'Block hashing failed'
            }), 500
        
        block_hash = hash_result.data.hex()
        
        # Create block with protocol compliance
        new_block = {
            'hash': block_hash,
            'previous_hash': block_data['previous_hash'],
            'transactions': ordered_transactions,  # Use ordered transactions
            'miner_id': block_data['miner_id'],
            'nonce': block_data['nonce'],
            'block_height': block_data['block_height']
        }
        
        # Clear pending transactions
        clear_pending_transactions()
        
        result = {
            'success': True,
            'block': new_block,
            'message': 'Block mined successfully'
        }
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/chain', methods=['GET'])
@login_required
def get_blockchain():
    """Get blockchain data"""
    try:
        # Get blockchain state
        chain_data = get_blockchain_state()
        
        return jsonify({
            'success': True,
            'chain': chain_data,
            'length': len(chain_data.get('blocks', [])),
            'last_block': chain_data.get('last_block')
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/block/<int:block_id>', methods=['GET'])
@login_required
def get_block(block_id):
    """Get specific block"""
    try:
        block = get_block_by_id(block_id)
        
        if not block:
            return jsonify({'error': 'Block not found'}), 404
        
        return jsonify({
            'success': True,
            'block': block
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/validate-chain', methods=['GET', 'POST'])
@login_required
def validate_chain():
    """Validate BlockModel chain integrity against the live `blocks` table."""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403

        limit_raw = request.args.get('limit') or (request.get_json(silent=True) or {}).get('limit')
        limit = None
        if limit_raw not in (None, ''):
            try:
                limit = max(1, min(int(limit_raw), 50000))
            except (TypeError, ValueError):
                return jsonify({'error': 'limit must be an integer'}), 400

        from musicchain.core.block_chain_verify import validate_block_model_chain

        report = validate_block_model_chain(limit=limit, include_phantoms=True)
        status = 200 if report.get('ok') else 409
        return jsonify({
            'success': True,
            'is_valid': bool(report.get('ok')),
            'message': report.get('message'),
            'validation': report,
        }), status

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/pending-transactions', methods=['GET'])
@login_required
def get_pending_transactions():
    """Get pending transactions"""
    try:
        pending_txs = get_pending_transactions_from_db()
        
        return jsonify({
            'success': True,
            'pending_transactions': pending_txs,
            'count': len(pending_txs)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/stats', methods=['GET'])
@login_required
def get_blockchain_stats():
    """Get blockchain statistics"""
    try:
        stats = get_blockchain_statistics()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@blockchain_bp.route('/sync', methods=['POST'])
@login_required
def sync_blockchain():
    """Sync blockchain with network"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get blockchain state
        chain_data = get_blockchain_state()
        
        # Sync with network nodes
        sync_result = sync_with_network(chain_data)
        
        return jsonify({
            'success': True,
            'sync_result': sync_result,
            'message': 'Blockchain synced successfully'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions
def get_pending_transactions():
    """Get pending transactions from database"""
    # This would query the database for pending transactions
    return [
        {
            'id': 1,
            'from_user': 'user1',
            'to_user': 'user2',
            'amount': 10.0,
            'tx_type': 'transfer',
            'data': {},
            'timestamp': datetime.utcnow().isoformat()
        }
    ]


def get_last_block_hash():
    """Get hash of last block"""
    # This would get the last block from database
    return None


# Helper functions
def get_blockchain_state():
    """Get current blockchain state from BlockModel (honest, not an empty stub)."""
    try:
        from blockchain_models import BlockModel

        last = BlockModel.query.order_by(BlockModel.index.desc()).first()
        count = BlockModel.query.count()
        return {
            'block_count': count,
            'last_block_hash': getattr(last, 'hash', None) if last else None,
            'last_index': getattr(last, 'index', None) if last else None,
            'difficulty': 4,
            'mining_active': False,
            'pending_transactions': [],
            'note': 'Use GET/POST /blockchain/validate-chain for full integrity report',
        }
    except Exception as exc:
        return {
            'block_count': 0,
            'last_block_hash': None,
            'error': str(exc),
            'difficulty': 4,
            'mining_active': False,
            'pending_transactions': [],
        }


def validate_blockchain_integrity(blocks):
    """Legacy helper — prefer validate_block_model_chain for live DB checks."""
    if not blocks:
        return False, "No blocks provided — refusing empty-chain success"
    
    # Check if each block is valid
    for i, block in enumerate(blocks):
        if not block.get('hash'):
            return False, f"Block {i} missing hash"
        
        # Check if previous hash matches (link continuity)
        if i > 0 and block.get('previous_hash') != blocks[i-1].get('hash'):
            return False, f"Block {i} has invalid previous hash"
    
    return True, "Blockchain integrity is valid"


def get_validation_details(blocks):
    """Get detailed validation information"""
    validation_details = []
    
    for i, block in enumerate(blocks):
        if not block.get('hash'):
            validation_details.append({
                'block_index': i,
                'issue': 'Missing hash',
                'severity': 'error'
            })
        elif i > 0 and block['hash'] != blocks[i-1]['hash']:
            validation_details.append({
                'block_index': i,
                'issue': 'Invalid previous hash',
                'severity': 'error',
                'expected_hash': blocks[i-1]['hash'],
                'actual_hash': block['hash']
            })
        else:
            validation_details.append({
                'block_index': i,
                'issue': 'Valid',
                'severity': 'success'
            })
    
    return validation_details


def sync_with_network(chain_data):
    """Sync blockchain with network nodes"""
    # This would sync with other nodes in the network
    return {
        'synced_nodes': 0,
        'network_height': len(chain_data.get('blocks', [])),
        'message': 'Sync completed'
    }


def clear_pending_transactions():
    """Clear pending transactions"""
    # This would clear pending transactions from database
    return True


def safe_timestamp(timestamp):
    """Convert timestamp to datetime object safely"""
    if isinstance(timestamp, str):
        try:
            return datetime.fromisoformat(timestamp)
        except:
            return datetime.utcnow()
    elif isinstance(timestamp, (int, float)):
        return datetime.fromtimestamp(timestamp)
    else:
        return timestamp


def get_block_by_id(block_id):
    """Get block by ID"""
    # This would query the database for the block
    return None
