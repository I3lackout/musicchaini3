"""
Crypto and trading routes module
Handles cryptocurrency exchanges, trading markets, and financial operations
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, case
from decimal import Decimal
from datetime import datetime
from blockchain_models import db, User, TradeOffer, TradeHistory

# Create blueprint
crypto_bp = Blueprint('crypto', __name__, url_prefix='/crypto')


@crypto_bp.route('/trading-market', methods=['GET', 'POST'])
@login_required
def trading_market():
    """Trading market for resource exchanges between users"""
    title = "MusicChain - ⚖️🏦 Trading-Market 🏦⚖️"
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param

    # Show all open trade offers except user's own
    open_offers_query = db.session.query(
        TradeOffer,
        User,
        case(
            (User.is_deleted == True, "Deleted User"),
            else_=User.username
        ).label('display_username')
    ).join(User, TradeOffer.user_from_id == User.id) \
     .filter(
        TradeOffer.status == 'open',
        TradeOffer.user_from_id != current_user.id,
        User.is_deleted == False
     ).order_by(TradeOffer.created_at.desc())
    
    open_offers = []
    for offer, user, display_username in open_offers_query:
        offer.user_from = user
        offer.display_username = display_username
        open_offers.append(offer)

    # Show user's own open offers
    own_offers = TradeOffer.query.filter(
        TradeOffer.user_from_id == current_user.id,
        TradeOffer.status == 'open'
    ).order_by(TradeOffer.created_at.desc()).all()

    # Show recent trade history (limit 50)
    trade_history = TradeHistory.query.order_by(TradeHistory.traded_at.desc()).limit(313).all()
    
    # Add display usernames for trade history
    for trade in trade_history:
        # Get user_from info
        user_from = User.query.get(trade.user_from_id)
        if user_from and not user_from.is_deleted:
            trade.from_display_username = user_from.username
        else:
            trade.from_display_username = "Deleted User"
        
        # Get user_to info  
        user_to = User.query.get(trade.user_to_id)
        if user_to and not user_to.is_deleted:
            trade.to_display_username = user_to.username
        else:
            trade.to_display_username = "Deleted User"

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_offer':
            resource_from = request.form.get('resource_from')
            amount_from = request.form.get('amount_from', '0')
            resource_to = request.form.get('resource_to')
            amount_to = request.form.get('amount_to', '0')

            try:
                amount_from_dec = Decimal(amount_from)
                amount_to_dec = Decimal(amount_to)
            except:
                flash('Invalid amount entered.', 'error')
                return redirect(url_for('crypto.trading_market'))

            valid_resources = {'mccc', 'fuel', 'gas', 'pinteraction', 'tinteraction'}

            if amount_from_dec <= 0 or amount_to_dec <= 0:
                flash('Amounts must be positive.', 'error')
                return redirect(url_for('crypto.trading_market'))

            if resource_from == resource_to:
                flash('Resources must be different for trading.', 'error')
                return redirect(url_for('crypto.trading_market'))

            if resource_from not in valid_resources or resource_to not in valid_resources:
                flash('Invalid resource type.', 'error')
                return redirect(url_for('crypto.trading_market'))

            # Check if user has enough of the resource they're offering
            user_balance = getattr(current_user, f"{resource_from}_balance", 0)
            if user_balance < amount_from_dec:
                flash(f'Insufficient {resource_from.upper()} balance.', 'error')
                return redirect(url_for('crypto.trading_market'))

            # Create new trade offer
            new_offer = TradeOffer(
                user_from_id=current_user.id,
                resource_from=resource_from,
                amount_from=amount_from_dec,
                resource_to=resource_to,
                amount_to=amount_to_dec,
                status='open',
                created_at=datetime.utcnow()
            )
            
            db.session.add(new_offer)
            db.session.commit()
            
            flash('Trade offer created successfully!', 'success')
            return redirect(url_for('crypto.trading_market'))

        elif action == 'accept_offer':
            offer_id = request.form.get('offer_id')
            offer = TradeOffer.query.get(offer_id)
            
            if not offer or offer.status != 'open':
                flash('Invalid offer.', 'error')
                return redirect(url_for('crypto.trading_market'))

            if offer.user_from_id == current_user.id:
                flash('Cannot accept your own offer.', 'error')
                return redirect(url_for('crypto.trading_market'))

            # Check if current user has enough of the resource they need to provide
            user_balance = getattr(current_user, f"{offer.resource_to}_balance", 0)
            if user_balance < offer.amount_to:
                flash(f'Insufficient {offer.resource_to.upper()} balance.', 'error')
                return redirect(url_for('crypto.trading_market'))

            # Check if offer creator still has enough of their resource
            offer_creator = User.query.get(offer.user_from_id)
            creator_balance = getattr(offer_creator, f"{offer.resource_from}_balance", 0)
            if creator_balance < offer.amount_from:
                flash('Offer creator no longer has sufficient resources.', 'error')
                return redirect(url_for('crypto.trading_market'))

            # Execute the trade
            # Deduct from both users
            setattr(current_user, f"{offer.resource_to}_balance", 
                   getattr(current_user, f"{offer.resource_to}_balance", 0) - offer.amount_to)
            setattr(offer_creator, f"{offer.resource_from}_balance", 
                   getattr(offer_creator, f"{offer.resource_from}_balance", 0) - offer.amount_from)

            # Add to both users
            setattr(current_user, f"{offer.resource_from}_balance", 
                   getattr(current_user, f"{offer.resource_from}_balance", 0) + offer.amount_from)
            setattr(offer_creator, f"{offer.resource_to}_balance", 
                   getattr(offer_creator, f"{offer.resource_to}_balance", 0) + offer.amount_to)

            # Update offer status
            offer.status = 'completed'
            offer.completed_at = datetime.utcnow()

            # Create trade history record
            trade_record = TradeHistory(
                user_from_id=offer.user_from_id,
                user_to_id=current_user.id,
                resource_from=offer.resource_from,
                amount_from=offer.amount_from,
                resource_to=offer.resource_to,
                amount_to=offer.amount_to,
                traded_at=datetime.utcnow()
            )
            
            db.session.add(trade_record)
            db.session.commit()
            
            flash('Trade completed successfully!', 'success')
            return redirect(url_for('crypto.trading_market'))

        elif action == 'cancel_offer':
            offer_id = request.form.get('offer_id')
            offer = TradeOffer.query.get(offer_id)
            
            if not offer or offer.user_from_id != current_user.id or offer.status != 'open':
                flash('Invalid offer.', 'error')
                return redirect(url_for('crypto.trading_market'))

            offer.status = 'cancelled'
            offer.completed_at = datetime.utcnow()
            db.session.commit()
            
            flash('Offer cancelled.', 'info')
            return redirect(url_for('crypto.trading_market'))

    return render_template(
        'trading_market.html',
        title=title,
        open_offers=open_offers,
        own_offers=own_offers,
        trade_history=trade_history,
        kai_search_query=kai_search_query
    )


@crypto_bp.route('/itc-exchange', methods=['GET', 'POST'])
@login_required
def itc_exchange():
    """ITC cryptocurrency exchange"""
    # This would contain the ITC exchange logic from the original crypto.py
    # For now, render a basic template
    return render_template('itc_exchange.html', title="ITC Exchange")


@crypto_bp.route('/topup/crypto/verify', methods=["POST"])
@login_required
def verify_crypto_payment():
    """Verify crypto payment and update user balance (disabled)"""
    return jsonify({"success": False, "error": "Crypto top-up is disabled."}), 403


@crypto_bp.route('/topup/crypto', methods=["POST"])
@login_required
def topup_crypto():
    """Generate QR code for crypto top-up (disabled)"""
    return jsonify({"error": "Crypto top-up is disabled."}), 403


@crypto_bp.route('/wallet')
@login_required
def wallet():
    """User's crypto wallet overview"""
    # Generate QR code for wallet
    qr_code = f"QR_CODE_FOR_WALLET_ADDRESS"
    
    user_balances = {
        'mccc': float(current_user.mccc_balance or 0),
        'fuel': float(current_user.fuel_balance or 0),
        'gas': float(current_user.gas_balance or 0),
        'itc': float(current_user.itc_coins or 0),
        'pinteraction': int(current_user.pinteraction_balance or 0),
        'tinteraction': int(current_user.tinteraction_balance or 0),
        'money': float(current_user.money_balance or 0)
    }
    
    return render_template('wallet.html', title="My Wallet", wallet="CRYPTO_WALLET_ADDRESS", qr_code=qr_code, balances=user_balances)
