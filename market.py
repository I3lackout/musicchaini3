"""
Trading Market Routes
Handles trade offers, acceptances, and market operations with fees and notifications.
"""

from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user
from sqlalchemy import case, func
from datetime import datetime, timedelta
import logging
import json
from decimal import Decimal

from extensions import db
from blockchain_models import (
    User,
    TradeOffer,
    TradeHistory,
    TransactionModel,
    Notification,
    MusicChain,
    create_notification,
)
from routes.helpers.helpers_complete import log_track_event
from routes.trading.trade_blockchain import record_trade_blockchain
from routes.trading.analytics import build_trade_analytics


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

# Create blueprint
trading_bp = Blueprint('trading', __name__)

logger = logging.getLogger(__name__)

# Trading configuration
VALID_RESOURCES = {'mccc', 'fuel', 'gas', 'money', 'pinteraction', 'tinteraction'}
TRADE_FEE_RATE = Decimal('0.065')  # 6.5% fee
CREATE_OFFER_PIA_COST = 5
CREATE_OFFER_TIA_COST = 3
ACCEPT_OFFER_PIA_COST = 5
ACCEPT_OFFER_TIA_COST = 3


def resource_emoji(resource):
    emojis = {
        "mccc": "💎",
        "fuel": "⛽",
        "gas": "🛢️",
        "money": "💶",
        "pinteraction": "💥⚡",
        "tinteraction": "💥📼",
    }
    return emojis.get(str(resource or "").lower(), "")


@trading_bp.route('/market', methods=['GET', 'POST'])
@trading_bp.route('/trading-market', methods=['GET', 'POST'])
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
            return handle_create_offer()

        elif action == 'accept_offer':
            return handle_accept_offer()

        elif action == 'cancel_offer':
            offer_id = request.form.get('offer_id')
            offer = TradeOffer.query.get(offer_id)
            
            if not offer or offer.user_from_id != current_user.id or offer.status != 'open':
                flash('Invalid offer.', 'error')
                return redirect(url_for('trading.trading_market'))

            offer.status = 'cancelled'
            offer.completed_at = datetime.utcnow()
            db.session.commit()
            
            flash('Offer cancelled.', 'info')
            return redirect(url_for('trading.trading_market'))

    return render_template(
        'trading_market.html',
        title=title,
        open_offers=open_offers,
        own_offers=own_offers,
        trade_history=trade_history,
        trade_analytics=build_trade_analytics(trade_history),
        kai_search_query=kai_search_query,
        resource_emoji=resource_emoji,
    )

@trading_bp.route('/api/offers', methods=['GET'])
@login_required
def get_trade_offers():
    """Get available trade offers with filtering."""
    try:
        # Get query parameters
        resource_filter = request.args.get('resource')
        min_amount = request.args.get('min_amount', type=float)
        max_amount = request.args.get('max_amount', type=float)
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        # Build query
        query = db.session.query(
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
         )
        
        # Apply filters
        if resource_filter and resource_filter in VALID_RESOURCES:
            query = query.filter(
                (TradeOffer.resource_from == resource_filter) | 
                (TradeOffer.resource_to == resource_filter)
            )
        
        if min_amount:
            query = query.filter(TradeOffer.amount_from >= min_amount)
        
        if max_amount:
            query = query.filter(TradeOffer.amount_from <= max_amount)
        
        # Order and paginate
        query = query.order_by(TradeOffer.created_at.desc())
        total_offers = query.count()
        offers_page = query.offset((page - 1) * per_page).limit(per_page).all()
        
        # Format response
        offers = []
        for offer, user, display_username in offers_page:
            offers.append({
                'id': offer.id,
                'user_from_id': offer.user_from_id,
                'username': display_username,
                'resource_from': offer.resource_from,
                'amount_from': float(offer.amount_from),
                'resource_to': offer.resource_to,
                'amount_to': float(offer.amount_to),
                'created_at': offer.created_at.isoformat(),
                'status': offer.status
            })
        
        return jsonify({
            'offers': offers,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total_offers,
                'pages': (total_offers + per_page - 1) // per_page
            },
            'filters': {
                'resource': resource_filter,
                'min_amount': min_amount,
                'max_amount': max_amount
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting trade offers: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trading_bp.route('/api/create-offer', methods=['POST'])
@login_required
def create_trade_offer():
    """Create a new trade offer."""
    try:
        data = request.get_json()
        
        resource_from = data.get('resource_from')
        amount_from = str(data.get('amount_from', '0'))
        resource_to = data.get('resource_to')
        amount_to = str(data.get('amount_to', '0'))

        try:
            amount_from_dec = Decimal(amount_from)
            amount_to_dec = Decimal(amount_to)
        except:
            return jsonify({
                'success': False,
                'error': 'Invalid amount entered.'
            }), 400

        # Validate resources
        if resource_from not in VALID_RESOURCES or resource_to not in VALID_RESOURCES:
            return jsonify({
                'success': False,
                'error': 'Invalid resource selected.'
            }), 400

        if amount_from_dec <= 0 or amount_to_dec <= 0:
            return jsonify({
                'success': False,
                'error': 'Amounts must be positive.'
            }), 400

        if resource_from == resource_to:
            return jsonify({
                'success': False,
                'error': 'Resources must be different for trading.'
            }), 400

        # Check user balance
        sender_balance = getattr(current_user, f'{resource_from}_balance', None)
        if sender_balance is None:
            return jsonify({
                'success': False,
                'error': 'Invalid resource to give.'
            }), 400

        if not isinstance(sender_balance, Decimal):
            sender_balance = Decimal(str(sender_balance))

        if sender_balance < amount_from_dec:
            return jsonify({
                'success': False,
                'error': f'Insufficient {resource_from} balance to create this offer.'
            }), 400

        # Check interaction costs
        if (current_user.pinteraction_balance or 0) < CREATE_OFFER_PIA_COST or \
           (current_user.tinteraction_balance or 0) < CREATE_OFFER_TIA_COST:
            return jsonify({
                'success': False,
                'error': f'Insufficient interaction balance. Need {CREATE_OFFER_PIA_COST} PIA and {CREATE_OFFER_TIA_COST} TIA.'
            }), 400

        # Create offer
        offer = TradeOffer(
            user_from_id=current_user.id,
            resource_from=resource_from,
            amount_from=float(amount_from_dec),
            resource_to=resource_to,
            amount_to=float(amount_to_dec)
        )

        # Deduct interaction costs
        current_user.pinteraction_balance -= CREATE_OFFER_PIA_COST
        current_user.tinteraction_balance -= CREATE_OFFER_TIA_COST

        db.session.add(offer)
        safe_commit(db.session)

        log_track_event(
            "trade.offer.create.success",
            user_id=current_user.id,
            offer_id=offer.id,
            resource_from=resource_from,
            resource_to=resource_to,
            amount_from=float(amount_from_dec),
            amount_to=float(amount_to_dec)
        )

        return jsonify({
            'success': True,
            'message': 'Trade offer created successfully, PIAs -5 & TIAs -3 reduced!',
            'offer': {
                'id': offer.id,
                'resource_from': resource_from,
                'amount_from': float(amount_from_dec),
                'resource_to': resource_to,
                'amount_to': float(amount_to_dec),
                'created_at': offer.created_at.isoformat()
            }
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating trade offer: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to create trade offer. Please try again.'
        }), 500


@trading_bp.route('/api/accept-offer', methods=['POST'])
@login_required
def accept_trade_offer():
    """Accept a trade offer."""
    try:
        data = request.get_json()
        offer_id = data.get('offer_id')
        
        offer = TradeOffer.query.get(offer_id)
        if not offer or offer.status != 'open':
            return jsonify({
                'success': False,
                'error': 'Offer not available.'
            }), 400

        # Validate resources
        if offer.resource_from not in VALID_RESOURCES or offer.resource_to not in VALID_RESOURCES:
            return jsonify({
                'success': False,
                'error': 'Invalid resource in trade offer.'
            }), 400

        amount_from_dec = Decimal(str(offer.amount_from))
        amount_to_dec = Decimal(str(offer.amount_to))

        # Calculate transaction fees
        fee_creator = (amount_to_dec * TRADE_FEE_RATE).quantize(Decimal('0.0001'))
        fee_accepter = (amount_from_dec * TRADE_FEE_RATE).quantize(Decimal('0.0001'))

        net_to_creator = amount_to_dec - fee_creator
        net_to_accepter = amount_from_dec - fee_accepter

        # Get balances
        your_balance_to = Decimal(getattr(current_user, f'{offer.resource_to}_balance', 0) or 0)
        your_balance_from = Decimal(getattr(current_user, f'{offer.resource_from}_balance', 0) or 0)
        creator_balance_to = Decimal(getattr(offer.user_from, f'{offer.resource_to}_balance', 0) or 0)
        creator_balance_from = Decimal(getattr(offer.user_from, f'{offer.resource_from}_balance', 0) or 0)

        # Check balances
        if your_balance_to < amount_to_dec:
            return jsonify({
                'success': False,
                'error': f'Insufficient {offer.resource_to} balance to accept this offer.'
            }), 400

        if creator_balance_from < amount_from_dec:
            # Cancel offer if creator no longer has enough
            offer.status = 'cancelled'
            safe_commit(db.session)
            return jsonify({
                'success': False,
                'error': f'Offer creator no longer has enough {offer.resource_from}. Offer has been cancelled.'
            }), 400

        # Check interaction costs
        if (current_user.pinteraction_balance or 0) < ACCEPT_OFFER_PIA_COST or \
           (current_user.tinteraction_balance or 0) < ACCEPT_OFFER_TIA_COST:
            return jsonify({
                'success': False,
                'error': f'Insufficient interaction balance. Need {ACCEPT_OFFER_PIA_COST} PIA and {ACCEPT_OFFER_TIA_COST} TIA.'
            }), 400

        # Transfer resources (minus fees)
        setattr(current_user, f'{offer.resource_to}_balance', your_balance_to - amount_to_dec)
        setattr(current_user, f'{offer.resource_from}_balance', your_balance_from + net_to_accepter)

        setattr(offer.user_from, f'{offer.resource_from}_balance', creator_balance_from - amount_from_dec)
        setattr(offer.user_from, f'{offer.resource_to}_balance', creator_balance_to + net_to_creator)

        # Add fees to MusicChain balances
        musicchain = MusicChain.query.first()
        if musicchain:
            # Fee from creator → always in resource_to
            if offer.resource_to in ('mccc', 'fuel', 'gas', 'money'):
                field_name = f"musicchain_balance_{offer.resource_to}"
                current_val = getattr(musicchain, field_name, Decimal('0'))
                try:
                    if current_val is None:
                        current_val = Decimal('0')
                    elif not isinstance(current_val, Decimal):
                        current_val = Decimal(str(current_val))
                    setattr(musicchain, field_name, current_val + Decimal(str(fee_creator)))
                except Exception as e:
                    logger.error(f"Error processing fee for {field_name}: {e}")
                    setattr(musicchain, field_name, Decimal(str(fee_creator)))

            # Fee from accepter → always in resource_from
            if offer.resource_from in ('mccc', 'fuel', 'gas', 'money'):
                field_name = f"musicchain_balance_{offer.resource_from}"
                current_val = getattr(musicchain, field_name, Decimal('0'))
                try:
                    if current_val is None:
                        current_val = Decimal('0')
                    elif not isinstance(current_val, Decimal):
                        current_val = Decimal(str(current_val))
                    setattr(musicchain, field_name, current_val + Decimal(str(fee_accepter)))
                except Exception as e:
                    logger.error(f"Error processing fee for {field_name}: {e}")
                    setattr(musicchain, field_name, Decimal(str(fee_accepter)))

        # Apply PIA/TIA fees
        current_user.pinteraction_balance -= ACCEPT_OFFER_PIA_COST
        current_user.tinteraction_balance -= ACCEPT_OFFER_TIA_COST

        # Create notification for offer creator
        if offer.user_from and offer.user_from.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=offer.user_from.id,
                    track_id=None,
                    notif_type='trade_accept'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=offer.user_from.id,
                        track_id=None,
                        notif_type='trade_accept',
                        message=f"⚖️ {current_user.username} accepted your Trade-Offer! ⚖️",
                        message2=f"🏦 You received {net_to_creator} {offer.resource_to} after fees 🏦"
                    )

        # Mark offer as accepted
        offer.status = 'accepted'

        # Create trade history
        trade = TradeHistory(
            user_from_id=offer.user_from_id,
            user_to_id=current_user.id,
            resource_from=offer.resource_from,
            amount_from=float(amount_from_dec),
            resource_to=offer.resource_to,
            amount_to=float(amount_to_dec),
            traded_at=datetime.utcnow()
        )
        db.session.add(trade)

        # Create blockchain transaction
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=offer.user_from_id,
            track_id=None,
            amount=float(amount_to_dec),
            tx_type='trade_accept',
            user_id=current_user.id,
            data=json.dumps({
                'resource_from': offer.resource_from,
                'amount_from': float(amount_from_dec),
                'net_amount_from': float(net_to_accepter),
                'fee_on_from': float(fee_accepter),
                'resource_to': offer.resource_to,
                'amount_to': float(amount_to_dec),
                'net_amount_to': float(net_to_creator),
                'fee_on_to': float(fee_creator),
                'offer_id': offer.id,
                'action': 'accept',
                'FUEL': 0,
                'GAS': 0,
                'McCC': 0,
                'TIA': -10,
                'PIA': -6,
                'emoji': '💱',
            }),
            timestamp=datetime.utcnow()
        )
        db.session.add(tx)
        db.session.flush()
        try:
            record_trade_blockchain(tx, current_user.id)
        except Exception as chain_exc:
            logger.exception("Trade blockchain recording failed: %s", chain_exc)

        if not safe_commit(db.session):
            return jsonify({
                'success': False,
                'error': 'Trade accepted but blockchain save failed. Please contact support.',
            }), 500

        log_track_event(
            "trade.offer.accept.success",
            user_id=current_user.id,
            offer_id=offer.id,
            resource_from=offer.resource_from,
            resource_to=offer.resource_to,
            amount_from=float(amount_from_dec),
            amount_to=float(amount_to_dec),
            fee_creator=float(fee_creator),
            fee_accepter=float(fee_accepter)
        )

        return jsonify({
            'success': True,
            'message': f'Trade accepted successfully! You received {net_to_accepter} {offer.resource_from} after fees.',
            'trade_details': {
                'you_gave': f'{amount_to_dec} {offer.resource_to}',
                'you_received': f'{net_to_accepter} {offer.resource_from}',
                'fee_paid': f'{fee_accepter} {offer.resource_from}',
                'creator_received': f'{net_to_creator} {offer.resource_to}'
            }
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error accepting trade offer: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to accept trade offer. Please try again.'
        }), 500


@trading_bp.route('/api/cancel-offer', methods=['POST'])
@login_required
def cancel_trade_offer():
    """Cancel a user's own trade offer."""
    try:
        data = request.get_json()
        offer_id = data.get('offer_id')
        
        offer = TradeOffer.query.get(offer_id)
        if not offer or offer.user_from_id != current_user.id:
            return jsonify({
                'success': False,
                'error': 'Offer not found or you do not have permission to cancel it.'
            }), 400

        if offer.status != 'open':
            return jsonify({
                'success': False,
                'error': 'Offer cannot be cancelled in its current state.'
            }), 400

        offer.status = 'cancelled'
        safe_commit(db.session)

        log_track_event(
            "trade.offer.cancel.success",
            user_id=current_user.id,
            offer_id=offer.id
        )

        return jsonify({
            'success': True,
            'message': 'Trade offer cancelled successfully.'
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error cancelling trade offer: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to cancel trade offer. Please try again.'
        }), 500


@trading_bp.route('/api/trade-history', methods=['GET'])
@login_required
def get_trade_history():
    """Get user's trade history."""
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        # Query user's trade history
        trades_query = TradeHistory.query.filter(
            (TradeHistory.user_from_id == current_user.id) |
            (TradeHistory.user_to_id == current_user.id)
        ).order_by(TradeHistory.traded_at.desc())
        
        total_trades = trades_query.count()
        trades_page = trades_query.offset((page - 1) * per_page).limit(per_page).all()
        
        # Format trades with display usernames
        trades = []
        for trade in trades_page:
            # Get user info
            user_from = User.query.get(trade.user_from_id)
            user_to = User.query.get(trade.user_to_id)
            
            trade_data = {
                'id': trade.id,
                'user_from_id': trade.user_from_id,
                'user_to_id': trade.user_to_id,
                'resource_from': trade.resource_from,
                'amount_from': float(trade.amount_from),
                'resource_to': trade.resource_to,
                'amount_to': float(trade.amount_to),
                'traded_at': trade.traded_at.isoformat(),
                'is_user_from': trade.user_from_id == current_user.id,
                'is_user_to': trade.user_to_id == current_user.id
            }
            
            # Add display usernames
            if user_from and not user_from.is_deleted:
                trade_data['from_username'] = user_from.username
            else:
                trade_data['from_username'] = "Deleted User"
            
            if user_to and not user_to.is_deleted:
                trade_data['to_username'] = user_to.username
            else:
                trade_data['to_username'] = "Deleted User"
            
            trades.append(trade_data)
        
        return jsonify({
            'trades': trades,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total_trades,
                'pages': (total_trades + per_page - 1) // per_page
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting trade history: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trading_bp.route('/api/market-stats', methods=['GET'])
@login_required
def get_market_stats():
    """Get trading market statistics."""
    try:
        # Get total open offers
        total_open_offers = db.session.query(func.count(TradeOffer.id)).filter(
            TradeOffer.status == 'open'
        ).scalar() or 0
        
        # Get user's offers
        user_open_offers = db.session.query(func.count(TradeOffer.id)).filter(
            TradeOffer.user_from_id == current_user.id,
            TradeOffer.status == 'open'
        ).scalar() or 0
        
        # Get recent trades count
        recent_trades = db.session.query(func.count(TradeHistory.id)).filter(
            TradeHistory.traded_at >= datetime.utcnow() - timedelta(days=7)
        ).scalar() or 0
        
        # Get user's recent trades
        user_recent_trades = db.session.query(func.count(TradeHistory.id)).filter(
            (TradeHistory.user_from_id == current_user.id) |
            (TradeHistory.user_to_id == current_user.id),
            TradeHistory.traded_at >= datetime.utcnow() - timedelta(days=7)
        ).scalar() or 0
        
        # Get resource distribution in offers
        resource_stats = {}
        for resource in VALID_RESOURCES:
            count = db.session.query(func.count(TradeOffer.id)).filter(
                TradeOffer.status == 'open',
                (TradeOffer.resource_from == resource) | (TradeOffer.resource_to == resource)
            ).scalar() or 0
            resource_stats[resource] = count
        
        return jsonify({
            'market_stats': {
                'total_open_offers': total_open_offers,
                'user_open_offers': user_open_offers,
                'recent_trades_7_days': recent_trades,
                'user_recent_trades_7_days': user_recent_trades,
                'resource_distribution': resource_stats
            },
            'user_balances': {
                resource: float(getattr(current_user, f'{resource}_balance', 0) or 0)
                for resource in VALID_RESOURCES
            },
            'interaction_costs': {
                'create_offer': {'pia': CREATE_OFFER_PIA_COST, 'tia': CREATE_OFFER_TIA_COST},
                'accept_offer': {'pia': ACCEPT_OFFER_PIA_COST, 'tia': ACCEPT_OFFER_TIA_COST}
            },
            'fee_rate': float(TRADE_FEE_RATE * 100)  # Convert to percentage
        })
        
    except Exception as e:
        logger.error(f"Error getting market stats: {str(e)}")
        return jsonify({"error": str(e)}), 500


# Helper functions
def handle_create_offer():
    """Handle create offer from POST request."""
    resource_from = request.form.get('resource_from')
    amount_from = request.form.get('amount_from', '0')
    resource_to = request.form.get('resource_to')
    amount_to = request.form.get('amount_to', '0')

    try:
        amount_from_dec = Decimal(amount_from)
        amount_to_dec = Decimal(amount_to)
    except:
        flash('Invalid amount entered.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="invalid_amount", amount_from=amount_from, amount_to=amount_to)
        return redirect(url_for('trading.trading_market'))

    if amount_from_dec <= 0 or amount_to_dec <= 0:
        flash('Amounts must be positive.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="non_positive_amount", amount_from=str(amount_from_dec), amount_to=str(amount_to_dec))
        return redirect(url_for('trading.trading_market'))

    if resource_from == resource_to:
        flash('Resources must be different for trading.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="same_resource", resource=resource_from)
        return redirect(url_for('trading.trading_market'))

    if resource_from not in VALID_RESOURCES or resource_to not in VALID_RESOURCES:
        flash('Invalid resource selected.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="invalid_resource", resource_from=resource_from, resource_to=resource_to)
        return redirect(url_for('trading.trading_market'))

    sender_balance = getattr(current_user, f'{resource_from}_balance', None)
    if sender_balance is None:
        flash('Invalid resource to give.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="missing_balance_field", resource_from=resource_from)
        return redirect(url_for('trading.trading_market'))

    if not isinstance(sender_balance, Decimal):
        sender_balance = Decimal(str(sender_balance))

    if sender_balance < amount_from_dec:
        flash(f'Insufficient {resource_from} balance to create this offer.', 'error')
        log_track_event("trade.offer.create.error", user_id=current_user.id, reason="insufficient_balance", resource_from=resource_from, balance=str(sender_balance), amount=str(amount_from_dec))
        return redirect(url_for('trading.trading_market'))

    offer = TradeOffer(
        user_from_id=current_user.id,
        resource_from=resource_from,
        amount_from=float(amount_from_dec),
        resource_to=resource_to,
        amount_to=float(amount_to_dec)
    )

    current_user.pinteraction_balance -= CREATE_OFFER_PIA_COST
    current_user.tinteraction_balance -= CREATE_OFFER_TIA_COST

    db.session.add(offer)
    safe_commit(db.session)

    flash('Trade offer created successfully, PIAs -5 & TIAs -3 reduced!', 'success')
    log_track_event(
        "trade.offer.create.success",
        user_id=current_user.id,
        offer_id=offer.id,
        resource_from=resource_from,
        resource_to=resource_to,
        amount_from=float(amount_from_dec),
        amount_to=float(amount_to_dec)
    )
    return redirect(url_for('trading.trading_market'))


def handle_accept_offer():
    """Handle accept offer from POST request."""
    offer_id = request.form.get('offer_id')
    offer = TradeOffer.query.get(offer_id)
    if not offer or offer.status != 'open':
        flash('Offer not available.', 'error')
        log_track_event("trade.offer.accept.error", user_id=current_user.id, offer_id=offer_id, reason="not_available")
        return redirect(url_for('trading.trading_market'))

    valid_resources = {'mccc', 'fuel', 'gas', 'money', 'pinteraction', 'tinteraction'}
    if offer.resource_from not in valid_resources or offer.resource_to not in valid_resources:
        flash('Invalid resource in trade offer.', 'error')
        log_track_event("trade.offer.accept.error", user_id=current_user.id, offer_id=offer_id, reason="invalid_resource")
        return redirect(url_for('trading.trading_market'))

    amount_from_dec = Decimal(str(offer.amount_from))
    amount_to_dec = Decimal(str(offer.amount_to))

    # Calculate transaction fees
    fee_creator = (amount_to_dec * TRADE_FEE_RATE).quantize(Decimal('0.0001'))
    fee_accepter = (amount_from_dec * TRADE_FEE_RATE).quantize(Decimal('0.0001'))

    net_to_creator = amount_to_dec - fee_creator
    net_to_accepter = amount_from_dec - fee_accepter

    # Get balances
    your_balance_to = Decimal(getattr(current_user, f'{offer.resource_to}_balance', 0) or 0)
    your_balance_from = Decimal(getattr(current_user, f'{offer.resource_from}_balance', 0) or 0)
    creator_balance_to = Decimal(getattr(offer.user_from, f'{offer.resource_to}_balance', 0) or 0)
    creator_balance_from = Decimal(getattr(offer.user_from, f'{offer.resource_from}_balance', 0) or 0)

    # Check if they have enough
    if your_balance_to < amount_to_dec:
        flash(f'Insufficient {offer.resource_to} balance to accept this offer.', 'error')
        log_track_event("trade.offer.accept.error", user_id=current_user.id, offer_id=offer_id, reason="insufficient_acceptor_balance", balance=str(your_balance_to), required=str(amount_to_dec))
        return redirect(url_for('trading.trading_market'))

    if creator_balance_from < amount_from_dec:
        flash(f'Offer creator no longer has enough {offer.resource_from}.', 'error')
        offer.status = 'cancelled'
        safe_commit(db.session)
        log_track_event("trade.offer.accept.error", user_id=current_user.id, offer_id=offer_id, reason="creator_balance_insufficient")
        return redirect(url_for('trading.trading_market'))

    # Transfer resources (minus fees)
    setattr(current_user, f'{offer.resource_to}_balance', your_balance_to - amount_to_dec)
    setattr(current_user, f'{offer.resource_from}_balance', your_balance_from + net_to_accepter)

    setattr(offer.user_from, f'{offer.resource_from}_balance', creator_balance_from - amount_from_dec)
    setattr(offer.user_from, f'{offer.resource_to}_balance', creator_balance_to + net_to_creator)

    # Add fees to MusicChain balances
    musicchain = MusicChain.query.first()
    if musicchain:
        # Fee from creator → always in resource_to
        if offer.resource_to in ('mccc', 'fuel', 'gas', 'money'):
            field_name = f"musicchain_balance_{offer.resource_to}"
            current_val = getattr(musicchain, field_name, Decimal('0'))
            try:
                if current_val is None:
                    current_val = Decimal('0')
                elif not isinstance(current_val, Decimal):
                    current_val = Decimal(str(current_val))
                setattr(musicchain, field_name, current_val + Decimal(str(fee_creator)))
            except Exception as e:
                logger.error(f"Error processing fee for {field_name}: {e}")
                setattr(musicchain, field_name, Decimal(str(fee_creator)))

        # Fee from accepter → always in resource_from
        if offer.resource_from in ('mccc', 'fuel', 'gas', 'money'):
            field_name = f"musicchain_balance_{offer.resource_from}"
            current_val = getattr(musicchain, field_name, Decimal('0'))
            try:
                if current_val is None:
                    current_val = Decimal('0')
                elif not isinstance(current_val, Decimal):
                    current_val = Decimal(str(current_val))
                setattr(musicchain, field_name, current_val + Decimal(str(fee_accepter)))
            except Exception as e:
                logger.error(f"Error processing fee for {field_name}: {e}")
                setattr(musicchain, field_name, Decimal(str(fee_accepter)))

    # Apply PIA/TIA fees
    current_user.pinteraction_balance -= ACCEPT_OFFER_PIA_COST
    current_user.tinteraction_balance -= ACCEPT_OFFER_TIA_COST

    # Notification
    if offer.user_from and offer.user_from.id != current_user.id:
        with db.session.no_autoflush:
            recent_notification = Notification.query.filter_by(
                user_id=offer.user_from.id,
                track_id=None,
                notif_type='trade_accept'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=offer.user_from.id,
                    track_id=None,
                    notif_type='trade_accept',
                    message=f"⚖️ {current_user.username} accepted your Trade-Offer! ⚖️",
                    message2=f"🏦 You received {net_to_creator} {offer.resource_to} after fees 🏦"
                )

    # Mark offer as accepted
    offer.status = 'accepted'

    # Trade history
    trade = TradeHistory(
        user_from_id=offer.user_from_id,
        user_to_id=current_user.id,
        resource_from=offer.resource_from,
        amount_from=float(amount_from_dec),
        resource_to=offer.resource_to,
        amount_to=float(amount_to_dec),
        traded_at=datetime.utcnow()
    )
    db.session.add(trade)

    # Blockchain transaction
    tx = TransactionModel(
        from_user=current_user.id,
        to_user=offer.user_from_id,
        track_id=None,
        amount=float(amount_to_dec),
        tx_type='trade_accept',
        user_id=current_user.id,
        data=json.dumps({
            'resource_from': offer.resource_from,
            'amount_from': float(amount_from_dec),
            'net_amount_from': float(net_to_accepter),
            'fee_on_from': float(fee_accepter),
            'resource_to': offer.resource_to,
            'amount_to': float(amount_to_dec),
            'net_amount_to': float(net_to_creator),
            'fee_on_to': float(fee_creator),
            'offer_id': offer.id,
            'action': 'accept',
            'FUEL': 0,
            'GAS': 0,
            'McCC': 0,
            'TIA': -10,
            'PIA': -6,
            'emoji': '💱',
        }),
        timestamp=datetime.utcnow()
    )
    db.session.add(tx)
    db.session.flush()

    try:
        record_trade_blockchain(tx, current_user.id)
    except Exception as chain_exc:
        logger.exception("Trade blockchain recording failed: %s", chain_exc)

    if not safe_commit(db.session):
        flash('Trade accepted but failed to save — please contact support.', 'error')
        return redirect(url_for('trading.trading_market'))

    flash(f'Trade accepted successfully! You received {net_to_accepter} {offer.resource_from} after fees.', 'success')
    log_track_event(
        "trade.offer.accept.success",
        user_id=current_user.id,
        offer_id=offer.id,
        resource_from=offer.resource_from,
        resource_to=offer.resource_to,
        amount_from=float(amount_from_dec),
        amount_to=float(amount_to_dec),
        fee_creator=float(fee_creator),
        fee_accepter=float(fee_accepter)
    )
    return redirect(url_for('trading.trading_market'))


def handle_cancel_offer():
    """Handle cancel offer from POST request."""
    offer_id = request.form.get('offer_id')
    offer = TradeOffer.query.get(offer_id)
    
    if not offer or offer.user_from_id != current_user.id:
        flash('Offer not found or you do not have permission to cancel it.', 'error')
        return redirect(url_for('trading.trading_market'))

    if offer.status != 'open':
        flash('Offer cannot be cancelled in its current state.', 'error')
        return redirect(url_for('trading.trading_market'))

    offer.status = 'cancelled'
    safe_commit(db.session)

    flash('Trade offer cancelled successfully.', 'success')
    log_track_event(
        "trade.offer.cancel.success",
        user_id=current_user.id,
        offer_id=offer.id
    )
    return redirect(url_for('trading.trading_market'))


def register_trading_routes(app):
    """Register trading routes with the Flask app."""
    if trading_bp.name in app.blueprints:
        return
    app.register_blueprint(trading_bp, url_prefix='/trading')
