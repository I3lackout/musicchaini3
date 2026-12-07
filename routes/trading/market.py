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
from routes.trading.analytics import build_signed_trade_deltas, build_trade_analytics


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

from routes.helpers.guardian_guard import register_guardian_write_guard

# Create blueprint
trading_bp = Blueprint('trading', __name__)
register_guardian_write_guard(trading_bp, "trading", label="Trading")

logger = logging.getLogger(__name__)

# Trading configuration
VALID_RESOURCES = {'mccc', 'fuel', 'gas', 'pinteraction', 'tinteraction'}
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

    # Lazy atomic expiry sweep for stale open trade offers (auto-refunds escrow once)
    from musicchain.trading.escrow import expire_stale_trade_offers, format_offer_expiry_countdown

    try:
        swept = expire_stale_trade_offers(db.session, limit=25)
        if swept:
            safe_commit(db.session)
    except Exception:
        db.session.rollback()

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
        offer.expiry_label = format_offer_expiry_countdown(getattr(offer, 'expires_at', None))
        open_offers.append(offer)

    # Show user's own open offers
    own_offers = TradeOffer.query.filter(
        TradeOffer.user_from_id == current_user.id,
        TradeOffer.status == 'open'
    ).order_by(TradeOffer.created_at.desc()).all()
    for offer in own_offers:
        offer.expiry_label = format_offer_expiry_countdown(getattr(offer, 'expires_at', None))

    # Show user's recently expired offers (auto-refunded)
    expired_offers = TradeOffer.query.filter(
        TradeOffer.user_from_id == current_user.id,
        TradeOffer.status == 'expired'
    ).order_by(TradeOffer.created_at.desc()).limit(10).all()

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
            from musicchain.trading.escrow import cancel_trade_offer_escrow

            offer_id = request.form.get('offer_id')
            res = cancel_trade_offer_escrow(db.session, offer_id=offer_id, user_id=current_user.id)
            if not res.ok:
                db.session.rollback()
                flash(res.error or 'Invalid offer.', 'error')
                return redirect(url_for('trading.trading_market'))

            safe_commit(db.session)
            flash(
                f'Offer cancelled. Refunded {float(res.refund_amount):.4f} {res.offer.resource_from.upper()}, '
                f'burned {float(res.burn_amount):.4f} {res.offer.resource_from.upper()}.',
                'info',
            )
            return redirect(url_for('trading.trading_market'))

    return render_template(
        'trading_market.html',
        title=title,
        open_offers=open_offers,
        own_offers=own_offers,
        expired_offers=expired_offers,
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
    """Create a new trade offer with immediate escrow reservation."""
    from musicchain.trading.escrow import create_trade_offer_escrow

    try:
        data = request.get_json() or {}
        resource_from = data.get('resource_from')
        amount_from = str(data.get('amount_from', '0'))
        resource_to = data.get('resource_to')
        amount_to = str(data.get('amount_to', '0'))

        res = create_trade_offer_escrow(
            db.session,
            user_id=current_user.id,
            resource_from=resource_from,
            amount_from=amount_from,
            resource_to=resource_to,
            amount_to=amount_to,
            pia_cost=CREATE_OFFER_PIA_COST,
            tia_cost=CREATE_OFFER_TIA_COST,
        )
        if not res.ok:
            db.session.rollback()
            return jsonify({'success': False, 'error': res.error}), res.status_code

        safe_commit(db.session)
        offer = res.offer

        try:
            from routes.helpers.system_alerts import notify_new_trade_offer

            notify_new_trade_offer(
                db.session,
                offer,
                creator_username=str(getattr(current_user, "username", "") or "Trader"),
            )
            safe_commit(db.session)
        except Exception:
            db.session.rollback()

        log_track_event(
            "trade.offer.create.success",
            user_id=current_user.id,
            offer_id=offer.id,
            resource_from=resource_from,
            resource_to=resource_to,
            amount_from=offer.amount_from,
            amount_to=offer.amount_to,
        )

        return jsonify({
            'success': True,
            'message': 'Trade offer created successfully, escrow reserved & PIAs -5 / TIAs -3 reduced!',
            'offer': {
                'id': offer.id,
                'resource_from': offer.resource_from,
                'amount_from': offer.amount_from,
                'resource_to': offer.resource_to,
                'amount_to': offer.amount_to,
                'created_at': offer.created_at.isoformat() if offer.created_at else None,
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
    """Accept a trade offer using the offerer's already-escrowed resources."""
    from musicchain.trading.escrow import accept_trade_offer_escrow

    try:
        data = request.get_json() or {}
        offer_id = data.get('offer_id')

        res = accept_trade_offer_escrow(
            db.session,
            offer_id=offer_id,
            accepter_id=current_user.id,
            fee_rate=TRADE_FEE_RATE,
            pia_cost=ACCEPT_OFFER_PIA_COST,
            tia_cost=ACCEPT_OFFER_TIA_COST,
            signed_deltas_builder=build_signed_trade_deltas,
        )
        if not res.ok:
            db.session.rollback()
            return jsonify({'success': False, 'error': res.error}), res.status_code

        offer = res.offer
        tx = res.tx
        net_to_creator = res.net_to_creator
        net_to_accepter = res.net_to_accepter

        creator_user = User.query.get(offer.user_from_id)
        if creator_user and creator_user.id != current_user.id:
            with db.session.no_autoflush:
                recent_notification = Notification.query.filter_by(
                    user_id=offer.user_from_id,
                    track_id=None,
                    notif_type='trade_accept'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=offer.user_from_id,
                        track_id=None,
                        notif_type='trade_accept',
                        message=f"⚖️ {current_user.username} accepted your Trade-Offer! ⚖️",
                        message2=f"🏦 You received {net_to_creator} {offer.resource_to} after fees 🏦"
                    )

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
            amount_from=offer.amount_from,
            amount_to=offer.amount_to,
            fee_creator=float(res.fee_creator),
            fee_accepter=float(res.fee_accepter),
        )

        return jsonify({
            'success': True,
            'message': f'Trade accepted successfully! You received {net_to_accepter} {offer.resource_from} after fees.',
            'trade_details': {
                'you_gave': f'{offer.amount_to} {offer.resource_to}',
                'you_received': f'{net_to_accepter} {offer.resource_from}',
                'fee_paid': f'{res.fee_accepter} {offer.resource_from}',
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
    """Cancel a user's own trade offer, burning a share and refunding the rest."""
    from musicchain.trading.escrow import cancel_trade_offer_escrow

    try:
        data = request.get_json() or {}
        offer_id = data.get('offer_id')

        res = cancel_trade_offer_escrow(
            db.session,
            offer_id=offer_id,
            user_id=current_user.id,
        )
        if not res.ok:
            db.session.rollback()
            return jsonify({'success': False, 'error': res.error}), res.status_code

        safe_commit(db.session)

        log_track_event(
            "trade.offer.cancel.success",
            user_id=current_user.id,
            offer_id=res.offer.id,
            refund_amount=float(res.refund_amount),
            burn_amount=float(res.burn_amount),
        )

        return jsonify({
            'success': True,
            'message': 'Trade offer cancelled successfully.',
            'refund_amount': float(res.refund_amount),
            'burn_amount': float(res.burn_amount),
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
    """Handle create offer from POST request with immediate escrow reservation."""
    from musicchain.trading.escrow import create_trade_offer_escrow

    resource_from = request.form.get('resource_from')
    amount_from = request.form.get('amount_from', '0')
    resource_to = request.form.get('resource_to')
    amount_to = request.form.get('amount_to', '0')

    res = create_trade_offer_escrow(
        db.session,
        user_id=current_user.id,
        resource_from=resource_from,
        amount_from=amount_from,
        resource_to=resource_to,
        amount_to=amount_to,
        pia_cost=CREATE_OFFER_PIA_COST,
        tia_cost=CREATE_OFFER_TIA_COST,
    )
    if not res.ok:
        db.session.rollback()
        flash(res.error, 'error')
        log_track_event(
            "trade.offer.create.error",
            user_id=current_user.id,
            reason=res.reason,
            resource_from=resource_from,
            resource_to=resource_to,
        )
        return redirect(url_for('trading.trading_market'))

    safe_commit(db.session)

    flash('Trade offer created successfully, escrow reserved & PIAs -5 / TIAs -3 reduced!', 'success')
    log_track_event(
        "trade.offer.create.success",
        user_id=current_user.id,
        offer_id=res.offer.id,
        resource_from=resource_from,
        resource_to=resource_to,
        amount_from=res.offer.amount_from,
        amount_to=res.offer.amount_to,
    )
    return redirect(url_for('trading.trading_market'))


def handle_accept_offer():
    """Handle accept offer from POST request using the offerer's already-escrowed resources."""
    from musicchain.trading.escrow import accept_trade_offer_escrow

    offer_id = request.form.get('offer_id')
    res = accept_trade_offer_escrow(
        db.session,
        offer_id=offer_id,
        accepter_id=current_user.id,
        fee_rate=TRADE_FEE_RATE,
        pia_cost=ACCEPT_OFFER_PIA_COST,
        tia_cost=ACCEPT_OFFER_TIA_COST,
        signed_deltas_builder=build_signed_trade_deltas,
    )
    if not res.ok:
        db.session.rollback()
        flash(res.error, 'error')
        log_track_event("trade.offer.accept.error", user_id=current_user.id, offer_id=offer_id, reason=res.reason)
        return redirect(url_for('trading.trading_market'))

    offer = res.offer
    tx = res.tx
    net_to_creator = res.net_to_creator
    net_to_accepter = res.net_to_accepter

    creator_user = User.query.get(offer.user_from_id)
    if creator_user and creator_user.id != current_user.id:
        with db.session.no_autoflush:
            recent_notification = Notification.query.filter_by(
                user_id=offer.user_from_id,
                track_id=None,
                notif_type='trade_accept'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=offer.user_from_id,
                    track_id=None,
                    notif_type='trade_accept',
                    message=f"⚖️ {current_user.username} accepted your Trade-Offer! ⚖️",
                    message2=f"🏦 You received {net_to_creator} {offer.resource_to} after fees 🏦"
                )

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
        amount_from=offer.amount_from,
        amount_to=offer.amount_to,
        fee_creator=float(res.fee_creator),
        fee_accepter=float(res.fee_accepter),
    )
    return redirect(url_for('trading.trading_market'))


def handle_cancel_offer():
    """Handle cancel offer from POST request."""
    from musicchain.trading.escrow import cancel_trade_offer_escrow

    offer_id = request.form.get('offer_id')
    res = cancel_trade_offer_escrow(db.session, offer_id=offer_id, user_id=current_user.id)
    if not res.ok:
        db.session.rollback()
        flash(res.error or 'Offer cannot be cancelled in its current state.', 'error')
        return redirect(url_for('trading.trading_market'))

    safe_commit(db.session)
    flash(
        f'Trade offer cancelled successfully. Refunded {float(res.refund_amount):.4f} {res.offer.resource_from.upper()}, '
        f'burned {float(res.burn_amount):.4f} {res.offer.resource_from.upper()}.',
        'success',
    )
    log_track_event(
        "trade.offer.cancel.success",
        user_id=current_user.id,
        offer_id=res.offer.id if res.offer else offer_id
    )
    return redirect(url_for('trading.trading_market'))


def register_trading_routes(app):
    """Register trading routes with the Flask app."""
    if trading_bp.name in app.blueprints:
        return
    app.register_blueprint(trading_bp, url_prefix='/trading')
