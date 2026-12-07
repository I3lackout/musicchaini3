"""
Economy routes module
Handles token conversions, burning, and economic operations
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from decimal import Decimal
from blockchain_models import db, User, MusicChain

# Create blueprint
economy_bp = Blueprint('economy', __name__, url_prefix='/economy')

@economy_bp.route("/burn/itc", methods=["POST"])
@login_required
def burn_itc():
    """Burn ITC tokens"""
    try:
        amount = request.json.get('amount')
        if not amount:
            return jsonify({'error': 'Amount required'}), 400
        
        amount = Decimal(str(amount))
        if amount <= 0:
            return jsonify({'error': 'Amount must be positive'}), 400
        
        user = current_user
        
        # Check user balance
        if user.itc_balance < amount:
            return jsonify({'error': 'Insufficient ITC balance'}), 400
        
        # Burn tokens
        user.itc_balance -= amount
        
        # Update musicchain balance
        musicchain = MusicChain.query.get(1)
        if musicchain:
            musicchain.musicchain_balance_itc += float(amount)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Successfully burned {amount} ITC',
            'new_balance': float(user.itc_balance)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@economy_bp.route('/convert_mccc_to_itc', methods=['POST'])
@login_required
def convert_mccc_to_itc():
    """Convert MCCC to ITC"""
    try:
        amount = request.json.get('amount')
        if not amount:
            return jsonify({'error': 'Amount required'}), 400
        
        amount = Decimal(str(amount))
        if amount <= 0:
            return jsonify({'error': 'Amount must be positive'}), 400
        
        user = current_user
        
        # Check user MCCC balance
        if user.mccc_balance < amount:
            return jsonify({'error': 'Insufficient MCCC balance'}), 400
        
        # Conversion rate (example: 100 MCCC = 1 ITC)
        conversion_rate = Decimal('0.01')
        itc_amount = amount * conversion_rate
        
        # Perform conversion
        user.mccc_balance -= amount
        user.itc_balance += itc_amount
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Successfully converted {amount} MCCC to {itc_amount} ITC',
            'mccc_balance': float(user.mccc_balance),
            'itc_balance': float(user.itc_balance)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@economy_bp.route('/convert_mcc_to_itc', methods=['POST'])
@login_required
def convert_mcc_to_itc_legacy():
    """Legacy conversion endpoint"""
    return convert_mccc_to_itc()

@economy_bp.route("/exchange/mccc-to-itc/quote")
@login_required
def quote_mccc_to_itc():
    """Get quote for MCCC to ITC conversion"""
    try:
        amount = request.args.get('amount', '0')
        amount = Decimal(str(amount))
        
        if amount <= 0:
            return jsonify({'error': 'Amount must be positive'}), 400
        
        # Conversion rate
        conversion_rate = Decimal('0.01')
        itc_amount = amount * conversion_rate
        
        return jsonify({
            'mccc_amount': float(amount),
            'itc_amount': float(itc_amount),
            'conversion_rate': float(conversion_rate),
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@economy_bp.route('/balance')
@login_required
def get_balance():
    """Get current user's token balances"""
    try:
        user = current_user
        
        return jsonify({
            'success': True,
            'balances': {
                'itc': float(user.itc_balance) if user.itc_balance else 0,
                'mccc': float(user.mccc_balance) if user.mccc_balance else 0,
                'mcc': float(user.mcc_balance) if user.mcc_balance else 0
            },
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@economy_bp.route('/tokenomics')
def get_tokenomics():
    """Get tokenomics data for admin dashboard"""
    try:
        total_users = User.query.count()
        total_itc_supply = db.session.query(db.func.sum(User.itc_balance)).scalar() or 0
        total_mccc_supply = db.session.query(db.func.sum(User.mccc_balance)).scalar() or 0
        
        musicchain = MusicChain.query.get(1)
        musicchain_balance = musicchain.musicchain_balance_itc if musicchain else 0
        
        return jsonify({
            'total_users': total_users,
            'total_itc_supply': float(total_itc_supply),
            'total_mccc_supply': float(total_mccc_supply),
            'musicchain_balance': float(musicchain_balance),
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@economy_bp.route('/leaderboard')
def get_economy_leaderboard():
    """Get economy leaderboard"""
    try:
        # Top ITC holders
        top_itc = User.query.order_by(User.itc_balance.desc()).limit(10).all()
        
        # Top MCCC holders
        top_mccc = User.query.order_by(User.mccc_balance.desc()).limit(10).all()
        
        itc_leaderboard = [
            {
                'username': user.username,
                'artistname': user.artistname,
                'balance': float(user.itc_balance) if user.itc_balance else 0
            }
            for user in top_itc
        ]
        
        mccc_leaderboard = [
            {
                'username': user.username,
                'artistname': user.artistname,
                'balance': float(user.mccc_balance) if user.mccc_balance else 0
            }
            for user in top_mccc
        ]
        
        return jsonify({
            'success': True,
            'leaderboards': {
                'itc': itc_leaderboard,
                'mccc': mccc_leaderboard
            },
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
