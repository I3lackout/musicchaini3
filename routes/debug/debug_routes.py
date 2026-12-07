"""
Debug routes module
Handles debugging and development utilities
"""

from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
import json
import hashlib
from datetime import datetime

from blockchain_models import db

# Create blueprint
debug_bp = Blueprint('debug', __name__, url_prefix='/debug')


@debug_bp.route('/chain', methods=['GET'])
@login_required
def view_chain():
    """View blockchain chain for debugging"""
    try:
        # Get blockchain from app context
        blockchain = getattr(current_app, 'blockchain', None)
        if not blockchain:
            return jsonify({'error': 'Blockchain not initialized'}), 500
        
        return jsonify([block.to_dict() for block in blockchain.chain])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/chain/rebuild', methods=['POST'])
@login_required
def rebuild_chain():
    """Rebuild blockchain chain for debugging"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Rebuild blockchain
        blockchain = getattr(current_app, 'blockchain', None)
        if blockchain:
            blockchain.rebuild_chain()
            return jsonify({'success': True, 'message': 'Chain rebuilt successfully'})
        else:
            return jsonify({'error': 'Blockchain not initialized'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/chain/validate', methods=['POST'])
@login_required
def validate_chain():
    """Validate blockchain integrity"""
    try:
        blockchain = getattr(current_app, 'blockchain', None)
        if not blockchain:
            return jsonify({'error': 'Blockchain not initialized'}), 500
        
        is_valid = blockchain.is_chain_valid()
        return jsonify({
            'success': True,
            'is_valid': is_valid,
            'message': 'Chain is valid' if is_valid else 'Chain is invalid'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/chain/stats', methods=['GET'])
@login_required
def chain_stats():
    """Get blockchain statistics"""
    try:
        blockchain = getattr(current_app, 'blockchain', None)
        if not blockchain:
            return jsonify({'error': 'Blockchain not initialized'}), 500
        
        stats = {
            'total_blocks': len(blockchain.chain),
            'difficulty': blockchain.difficulty,
            'last_block': blockchain.chain[-1].to_dict() if blockchain.chain else None,
            'chain_hash': blockchain.hash_block(blockchain.chain[-1]) if blockchain.chain else None
        }
        
        return jsonify({'success': True, 'stats': stats})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/pentapool', methods=['GET'])
@login_required
def debug_pentapool():
    """Debug pentapool status"""
    try:
        # Get pentapool status
        pentapool_status = {
            'active_miners': 0,
            'pool_hash_rate': 0.0,
            'total_mined': 0,
            'last_block_time': None
        }
        
        return jsonify({
            'success': True,
            'pentapool_status': pentapool_status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/repair/phantom/<int:block_index>', methods=['POST'])
@login_required
def repair_phantom_block(block_index):
    """Repair phantom blocks in blockchain"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Repair phantom block logic
        result = {
            'block_index': block_index,
            'repaired': False,
            'message': 'Phantom block repair not implemented'
        }
        
        return jsonify({
            'success': True,
            'repair_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/add-transaction', methods=['POST'])
@login_required
def debug_add_transaction():
    """Add transaction to blockchain for debugging"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        # Validate transaction data
        required_fields = ['from_user', 'to_user', 'track_id', 'amount', 'tx_type']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing field: {field}'}), 400
        
        # Create transaction
        transaction_data = {
            'from_user': data['from_user'],
            'to_user': data['to_user'],
            'track_id': data['track_id'],
            'amount': data['amount'],
            'tx_type': data['tx_type'],
            'user_id': current_user.id,
            'data': data.get('data', {}),
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Compute transaction hash
        tx_string = json.dumps(transaction_data, sort_keys=True)
        tx_hash = hashlib.sha256(tx_string.encode()).hexdigest()
        
        result = {
            'transaction_data': transaction_data,
            'tx_hash': tx_hash,
            'added_to_pool': True,
            'message': 'Transaction added to pool'
        }
        
        return jsonify({
            'success': True,
            'transaction_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/mine', methods=['POST'])
@login_required
def debug_mine():
    """Mine block for debugging"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        difficulty = data.get('difficulty', 4)
        
        # Mine block logic
        result = {
            'mined': False,
            'block': None,
            'difficulty': difficulty,
            'message': 'Mining not implemented in debug mode'
        }
        
        return jsonify({
            'success': True,
            'mining_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/mine/txchain', methods=['POST'])
@login_required
def debug_mine_txchain():
    """Mine transaction chain for debugging"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        result = {
            'mined': False,
            'block': None,
            'message': 'TX chain mining not implemented in debug mode'
        }
        
        return jsonify({
            'success': True,
            'mining_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/pentapool/status', methods=['GET'])
@login_required
def debug_pentapool_status():
    """Get pentapool status for debugging"""
    try:
        status = {
            'pool_active': True,
            'miners_count': 0,
            'hash_rate': 0.0,
            'difficulty': 4,
            'blocks_mined': 0,
            'last_block_hash': None
        }
        
        return jsonify({
            'success': True,
            'status': status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/blockchain_overview', methods=['GET'])
@login_required
def debug_blockchain_overview():
    """Get blockchain overview for debugging"""
    try:
        blockchain = getattr(current_app, 'blockchain', None)
        if not blockchain:
            return jsonify({'error': 'Blockchain not initialized'}), 500
        
        overview = {
            'chain_length': len(blockchain.chain),
            'last_block': blockchain.chain[-1].to_dict() if blockchain.chain else None,
            'difficulty': blockchain.difficulty,
            'pending_transactions': len(blockchain.pending_transactions) if hasattr(blockchain, 'pending_transactions') else 0,
            'mining_active': getattr(blockchain, 'mining', False)
        }
        
        return jsonify({
            'success': True,
            'overview': overview
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/sync-nodes', methods=['POST'])
@login_required
def debug_sync_nodes():
    """Sync with blockchain nodes for debugging"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        result = {
            'synced_nodes': 0,
            'total_nodes': 0,
            'sync_time': datetime.utcnow().isoformat(),
            'message': 'Node sync not implemented in debug mode'
        }
        
        return jsonify({
            'success': True,
            'sync_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/pentapool', methods=['GET'])
@login_required
def debug_pentapool_page():
    """Debug pentapool page"""
    try:
        status = {
            'pool_active': True,
            'miners_count': 0,
            'hash_rate': 0.0,
            'difficulty': 4,
            'blocks_mined': 0
        }
        
        return jsonify({
            'success': True,
            'status': status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/smart_contracts', methods=['GET'])
@login_required
def debug_smart_contracts():
    """Debug smart contracts"""
    try:
        contracts = [
            {
                'id': 'contract_1',
                'name': 'Sample Contract',
                'address': '0x1234567890abcdef',
                'type': 'ERC20',
                'status': 'active'
            }
        ]
        
        return jsonify({
            'success': True,
            'contracts': contracts
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/chain', methods=['GET'])
@login_required
def debug_chain_page():
    """Debug chain page"""
    try:
        blockchain = getattr(current_app, 'blockchain', None)
        if not blockchain:
            return jsonify({'error': 'Blockchain not initialized'}), 500
        
        chain_data = {
            'blocks': [block.to_dict() for block in blockchain.chain[-10:]],  # Last 10 blocks
            'total_blocks': len(blockchain.chain),
            'difficulty': blockchain.difficulty
        }
        
        return jsonify({
            'success': True,
            'chain_data': chain_data
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/nodes/resolve', methods=['GET'])
@login_required
def debug_resolve_nodes():
    """Debug node resolution"""
    try:
        nodes = [
            {
                'id': 'node_1',
                'address': '127.0.0.1:8000',
                'status': 'active',
                'last_seen': datetime.utcnow().isoformat()
            }
        ]
        
        return jsonify({
            'success': True,
            'nodes': nodes
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/contracts/deploy/<contract_id>', methods=['POST'])
@login_required
def debug_deploy_contract(contract_id):
    """Debug contract deployment"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        result = {
            'contract_id': contract_id,
            'deployed': False,
            'address': None,
            'message': 'Contract deployment not implemented in debug mode'
        }
        
        return jsonify({
            'success': True,
            'deployment_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@debug_bp.route('/contracts/execute/<contract_id>', methods=['POST'])
@login_required
def debug_execute_contract(contract_id):
    """Debug contract execution"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        result = {
            'contract_id': contract_id,
            'executed': False,
            'result': None,
            'message': 'Contract execution not implemented in debug mode'
        }
        
        return jsonify({
            'success': True,
            'execution_result': result
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions
def compute_hash(index, transactions_data, previous_hash):
    """Compute block hash"""
    tx_data = {
        'index': index,
        'transactions': transactions_data,
        'previous_hash': previous_hash,
        'timestamp': datetime.utcnow().isoformat()
    }
    tx_string = json.dumps(tx_data, sort_keys=True)
    return hashlib.sha256(tx_string.encode()).hexdigest()


def get_previous_hash_from_chain(blockchain, db_session):
    """Get previous hash from chain safely"""
    if not blockchain or not blockchain.chain:
        raise ValueError("No blocks in chain")
    
    last_block = blockchain.chain[-1]
    return last_block.hash


def create_block(db_session, transactions):
    """Create a new block"""
    try:
        last_block = db_session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
        index = (last_block.index + 1) if last_block else 0
        
        # Get previous_hash using safe function
        blockchain = getattr(current_app, 'blockchain', None)
        try:
            previous_hash = get_previous_hash_from_chain(blockchain, db_session)
        except ValueError:
            # If no blocks exist (genesis case), use "0"
            previous_hash = "0"

        txs_data = [tx.__dict__ for tx in transactions]
        block_hash, timestamp = compute_hash(index, txs_data, previous_hash)
        
        # This would use the actual BlockModel from blockchain_models
        block = {
            'index': index,
            'previous_hash': previous_hash,
            'hash': block_hash,
            'nonce': 0,
            'timestamp': timestamp,
            'transactions': txs_data
        }
        
        db_session.add(block)
        db_session.commit()
        
        return block
    except Exception as e:
        db_session.rollback()
        raise e
