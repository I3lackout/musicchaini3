"""
Wallet routes module
Handles user wallet management, MusicChain i3 wallet, and cash view integration
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from decimal import Decimal, InvalidOperation
from datetime import datetime
import os
import qrcode
from io import BytesIO
import base64

from blockchain_models import db, User, MusicChain

# Create blueprint
wallet_bp = Blueprint('wallet', __name__, url_prefix='/wallet')

# Constants
CRYPTO_WALLET = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4Db45"  # Example wallet address


@wallet_bp.route('/')
@login_required
def wallet():
    """User's personal wallet overview"""
    # Generate QR code for wallet
    qr_code = generate_qr_code(CRYPTO_WALLET)
    
    # Get user's current balances
    user_balances = {
        'mccc': float(current_user.mccc_balance or 0),
        'fuel': float(current_user.fuel_balance or 0),
        'gas': float(current_user.gas_balance or 0),
        'itc': float(current_user.itc_coins or 0),
        'pinteraction': int(current_user.pinteraction_balance or 0),
        'tinteraction': int(current_user.tinteraction_balance or 0),
        'money': float(current_user.money_balance or 0)
    }
    
    # Get wallet statistics
    wallet_stats = get_wallet_statistics()
    
    return render_template(
        'wallet.html',
        title="My Wallet",
        wallet_address=CRYPTO_WALLET,
        qr_code=qr_code,
        balances=user_balances,
        stats=wallet_stats
    )


@wallet_bp.route('/musicchaini3')
@login_required
def musicchaini3_wallet():
    """MusicChain i3 system wallet overview"""
    # Get MusicChain system wallet data
    musicchain = MusicChain.query.first()
    
    if not musicchain:
        # Create default MusicChain wallet if it doesn't exist
        musicchain = MusicChain(
            musicchain_balance_itc=0,
            musicchain_balance_mccc=0,
            musicchain_balance_fuel=0,
            musicchain_balance_gas=0,
            total_burned_fuel=0,
            total_burned_gas=0
        )
        db.session.add(musicchain)
        db.session.commit()
    
    # Get system-wide statistics
    system_stats = get_system_wallet_stats()
    
    # Generate QR code for system wallet
    system_wallet_address = "0xMusicChainSystemWallet1234567890ABCDEF"
    system_qr_code = generate_qr_code(system_wallet_address)
    
    return render_template(
        'musicchaini3_wallet.html',
        title="MusicChain i3 Wallet",
        musicchain=musicchain,
        system_stats=system_stats,
        system_wallet_address=system_wallet_address,
        system_qr_code=system_qr_code
    )


@wallet_bp.route('/cash-view')
@login_required
def cash_view():
    """Cash view - wallet connected to cash system"""
    # Get user's cash balances and transactions
    cash_balances = get_cash_balances(current_user.id)
    
    # Get recent cash transactions
    recent_transactions = get_recent_cash_transactions(current_user.id, limit=10)
    
    # Get cash statistics
    cash_stats = get_cash_statistics()
    
    return render_template(
        'cash_view.html',
        title="Cash View",
        cash_balances=cash_balances,
        recent_transactions=recent_transactions,
        cash_stats=cash_stats
    )


@wallet_bp.route('/transactions')
@login_required
def wallet_transactions():
    """Wallet transaction history"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    transaction_type = request.args.get('type', 'all')
    
    # Get transactions with pagination
    transactions = get_wallet_transactions(
        current_user.id, 
        page=page, 
        per_page=per_page, 
        transaction_type=transaction_type
    )
    
    return render_template(
        'wallet_transactions.html',
        title="Wallet Transactions",
        transactions=transactions,
        current_type=transaction_type
    )


@wallet_bp.route('/deposit')
@login_required
def deposit():
    """Deposit funds to wallet"""
    deposit_methods = get_deposit_methods()
    
    return render_template(
        'wallet_deposit.html',
        title="Deposit Funds",
        methods=deposit_methods
    )


@wallet_bp.route('/withdraw')
@login_required
def withdraw():
    """Withdraw funds from wallet"""
    withdraw_methods = get_withdraw_methods()
    user_balances = get_user_balances(current_user.id)
    
    return render_template(
        'wallet_withdraw.html',
        title="Withdraw Funds",
        methods=withdraw_methods,
        balances=user_balances
    )


@wallet_bp.route('/exchange')
@login_required
def exchange():
    """Exchange between different currencies"""
    exchange_rates = get_exchange_rates()
    user_balances = get_user_balances(current_user.id)
    
    return render_template(
        'wallet_exchange.html',
        title="Currency Exchange",
        rates=exchange_rates,
        balances=user_balances
    )


@wallet_bp.route('/api/balance')
@login_required
def api_balance():
    """API endpoint to get current wallet balance"""
    from routes.utils.mobile_api import json_with_session

    balances = get_user_balances(current_user.id)
    return json_with_session({
        'success': True,
        'balances': balances
    })


@wallet_bp.route('/api/transactions')
@login_required
def api_transactions():
    """Recent wallet transactions for mobile activity tab."""
    from blockchain_models import TransactionModel, User

    limit = min(request.args.get('limit', 30, type=int), 100)
    rows = (
        TransactionModel.query.filter(
            (TransactionModel.user_id == current_user.id)
            | (TransactionModel.to_user == current_user.id)
            | (TransactionModel.from_user == current_user.id)
        )
        .order_by(TransactionModel.timestamp.desc())
        .limit(limit)
        .all()
    )
    transactions = []
    for tx in rows:
        from_user = User.query.get(tx.from_user) if tx.from_user else None
        to_user = User.query.get(tx.to_user) if tx.to_user else None
        amount = float(tx.amount or 0)
        is_incoming = tx.to_user == current_user.id
        tx_type = 'receive' if is_incoming else 'send'
        if tx.tx_type and 'reward' in str(tx.tx_type):
            tx_type = 'receive'
        transactions.append({
            'id': str(tx.id),
            'type': tx_type,
            'amount': f'{amount:.6f}'.rstrip('0').rstrip('.'),
            'token': (tx.tx_type or 'McCC').replace('reward_daily_', '').replace('reward_generation_', '').upper(),
            'timestamp': tx.timestamp.isoformat() if tx.timestamp else '',
            'status': 'completed',
            'from': from_user.username if from_user else None,
            'to': to_user.username if to_user else None,
        })
    return jsonify({'success': True, 'transactions': transactions, 'nfts': []})


@wallet_bp.route('/api/transaction', methods=['POST'])
@login_required
def api_create_transaction():
    """API endpoint to create a new transaction"""
    data = request.get_json()
    
    try:
        transaction = create_wallet_transaction(
            user_id=current_user.id,
            transaction_type=data.get('type'),
            amount=Decimal(str(data.get('amount', 0))),
            currency=data.get('currency'),
            recipient=data.get('recipient')
        )
        
        return jsonify({
            'success': True,
            'transaction_id': transaction.id,
            'message': 'Transaction created successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# Helper functions
def generate_qr_code(wallet_address, amount=None):
    """Generate QR code for wallet address"""
    try:
        qr_data = wallet_address
        if amount:
            qr_data += f"?amount={amount}"
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
    
        # Convert to base64 for HTML display
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return f"data:image/png;base64,{img_str}"
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return ""


def get_wallet_statistics():
    """Get wallet statistics for the current user"""
    return {
        'total_transactions': 0,  # Would query actual transactions
        'total_deposits': 0,
        'total_withdrawals': 0,
        'pending_transactions': 0,
        'last_transaction': None
    }


def get_system_wallet_stats():
    """Get MusicChain i3 system wallet statistics"""
    musicchain = MusicChain.query.first()
    
    if musicchain:
        return {
            'total_itc': float(musicchain.musicchain_balance_itc or 0),
            'total_mccc': float(musicchain.musicchain_balance_mccc or 0),
            'total_fuel': float(musicchain.musicchain_balance_fuel or 0),
            'total_gas': float(musicchain.musicchain_balance_gas or 0),
            'total_burned_fuel': float(musicchain.total_burned_fuel or 0),
            'total_burned_gas': float(musicchain.total_burned_gas or 0)
        }
    
    return {
        'total_itc': 0,
        'total_mccc': 0,
        'total_fuel': 0,
        'total_gas': 0,
        'total_burned_fuel': 0,
        'total_burned_gas': 0
    }


def get_cash_balances(user_id):
    """Get cash-related balances for user"""
    user = User.query.get(user_id)
    if not user:
        return {}
    
    return {
        'mccc': float(user.mccc_balance or 0),
        'fuel': float(user.fuel_balance or 0),
        'gas': float(user.gas_balance or 0),
        'itc': float(user.itc_coins or 0),
        'money': float(user.money_balance or 0)
    }


def get_recent_cash_transactions(user_id, limit=10):
    """Get recent cash transactions for user"""
    # This would query actual transaction records
    # For now, return empty list
    return []


def get_cash_statistics():
    """Get cash system statistics"""
    return {
        'total_volume': 0,
        'active_users': 0,
        'daily_volume': 0,
        'total_transactions': 0
    }


def get_user_balances(user_id):
    """Get all balances for a user"""
    user = User.query.get(user_id)
    if not user:
        return {}
    
    return {
        'mccc': float(user.mccc_balance or 0),
        'fuel': float(user.fuel_balance or 0),
        'gas': float(user.gas_balance or 0),
        'itc': float(user.itc_coins or 0),
        'money': float(user.money_balance or 0),
        'pinteraction': int(user.pinteraction_balance or 0),
        'tinteraction': int(user.tinteraction_balance or 0)
    }


def get_wallet_transactions(user_id, page=1, per_page=20, transaction_type='all'):
    """Get wallet transactions with pagination"""
    # This would query actual transaction records
    # For now, return empty pagination object
    return {
        'transactions': [],
        'page': page,
        'per_page': per_page,
        'total': 0,
        'pages': 0
    }


def get_deposit_methods():
    """Get available deposit methods"""
    return [
        {
            'id': 'crypto',
            'name': 'Cryptocurrency',
            'description': 'Deposit using Bitcoin, Ethereum, or other cryptocurrencies',
            'icon': '₿',
            'fee': 0.001
        },
        {
            'id': 'bank',
            'name': 'Bank Transfer',
            'description': 'Direct bank transfer to your wallet',
            'icon': '🏦',
            'fee': 0.005
        },
        {
            'id': 'card',
            'name': 'Credit/Debit Card',
            'description': 'Instant deposit using your card',
            'icon': '💳',
            'fee': 0.02
        }
    ]


def get_withdraw_methods():
    """Get available withdraw methods"""
    return [
        {
            'id': 'crypto',
            'name': 'Cryptocurrency',
            'description': 'Withdraw to Bitcoin, Ethereum, or other cryptocurrencies',
            'icon': '₿',
            'fee': 0.001
        },
        {
            'id': 'bank',
            'name': 'Bank Transfer',
            'description': 'Direct bank transfer from your wallet',
            'icon': '🏦',
            'fee': 0.005
        }
    ]


def get_exchange_rates():
    """Get current exchange rates"""
    return {
        'mccc_to_itc': 0.0097,
        'fuel_to_itc': 0.0156,
        'gas_to_itc': 0.0123,
        'itc_to_eur': 1862.03,
        'mccc_to_eur': 18.06,
        'fuel_to_eur': 29.05,
        'gas_to_eur': 22.91
    }


def create_wallet_transaction(user_id, transaction_type, amount, currency, recipient=None):
    """Create a new wallet transaction"""
    # This would create actual transaction records
    # For now, return a mock transaction object
    return {
        'id': 1,
        'user_id': user_id,
        'type': transaction_type,
        'amount': float(amount),
        'currency': currency,
        'recipient': recipient,
        'status': 'pending',
        'created_at': datetime.utcnow()
    }
