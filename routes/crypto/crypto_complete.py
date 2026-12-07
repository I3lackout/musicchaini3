"""
Complete cryptocurrency routes module
Handles crypto exchanges, trading, and blockchain operations
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from decimal import Decimal, InvalidOperation
import json
from datetime import datetime

from blockchain_models import db, User, MusicChainLog
from routes.constants.constants import MCCC_ITC_MIN_LOT, ITC_FUEL_REQUIRED, ITC_GAS_REQUIRED, ITC_EUR_VALUE, MCCC_PER_ITC as McCC_PER_ITC

# Create blueprint
crypto_bp = Blueprint('crypto', __name__, url_prefix='/crypto')

# Constants
CRYPTO_WALLET = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4Db45"


@crypto_bp.route("/itc_exchange", methods=["GET", "POST"])
@login_required
def itc_exchange():
    """ITC cryptocurrency exchange"""
    conversion_preview = compute_itc_from_mccc(MCCC_ITC_MIN_LOT)
    preview_itc = conversion_preview["itc"]
    preview_fuel = (preview_itc * ITC_FUEL_REQUIRED).quantize(Decimal("0.0000000001"))
    preview_gas = (preview_itc * ITC_GAS_REQUIRED).quantize(Decimal("0.0000000001"))

    conversion_preview_payload = {
        "gross_mccc": str(conversion_preview["gross_mccc"].quantize(Decimal("0.0001"))),
        "burned_mccc": str(conversion_preview["burned_mccc"].quantize(Decimal("0.0001"))),
        "net_mccc": str(conversion_preview["net_mccc"].quantize(Decimal("0.0001"))),
        "itc": str(preview_itc.quantize(Decimal("0.0000001"))),
        "fuel": str(preview_fuel.quantize(Decimal("0.0001"))),
        "gas": str(preview_gas.quantize(Decimal("0.0001"))),
    }

    valuations = {
        "mccc": str(int(McCC_PER_ITC)),
        "fuel": str(int(ITC_FUEL_REQUIRED)),
        "gas": str(int(ITC_GAS_REQUIRED)),
        "eur": str(ITC_EUR_VALUE.quantize(Decimal("0.01"))),
    }

    if request.method == 'POST':
        form_type = request.form.get("form_type")

        if form_type == "convert":
            mc_raw = request.form.get("mc_amount", "").strip()
            try:
                mc_to_convert = Decimal(str(mc_raw))
            except (InvalidOperation, TypeError, ValueError):
                flash("Invalid McCC amount.", "error")
                return redirect(url_for("crypto.itc_exchange"))

            success, payload = perform_mccc_to_itc_conversion(current_user, mc_to_convert)
            if not success:
                flash(payload, "error")
                return redirect(url_for("crypto.itc_exchange"))

            db.session.commit()
            breakdown = payload["breakdown"]

            # Serialize payload safely
            safe_payload = json.dumps(payload, default=lambda x: float(x) if isinstance(x, Decimal) else x)

            log_entry = MusicChainLog(
                user_id=current_user.id,
                track_id=None,
                mccc_delta=float(-breakdown["gross_mccc"]),
                fuel_delta=float(-payload["fuel_needed"]),
                gas_delta=float(-payload["gas_needed"]),
                itc_delta=float(payload["itc_received"]),
                timestamp=datetime.utcnow(),
                reason="itc.exchange.convert",
                data=safe_payload,
            )
            db.session.add(log_entry)
            db.session.commit()

            flash(f"Successfully converted {mc_to_convert} McCC to {payload['itc_received']} ITC!", "success")
            return redirect(url_for("crypto.itc_exchange"))

    return render_template(
        "itc_exchange.html",
        conversion_preview_payload=conversion_preview_payload,
        valuations=valuations
    )


@crypto_bp.route("/trading-market", methods=["GET", "POST"])
@login_required
def trading_market():
    """Trading market for resource exchanges between users"""
    from blockchain_models import TradeOffer, TradeHistory
    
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
        db.case(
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

    # Show recent trade history
    trade_history = TradeHistory.query.order_by(TradeHistory.traded_at.desc()).limit(313).all()
    
    # Add display usernames for trade history
    for trade in trade_history:
        user_from = User.query.get(trade.user_from_id)
        if user_from and not user_from.is_deleted:
            trade.from_display_username = user_from.username
        else:
            trade.from_display_username = "Deleted User"
        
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
                return redirect(url_for("crypto.trading_market"))

            valid_resources = {'mccc', 'fuel', 'gas', 'pinteraction', 'tinteraction'}

            if amount_from_dec <= 0 or amount_to_dec <= 0:
                flash('Amounts must be positive.', 'error')
                return redirect(url_for("crypto.trading_market"))

            if resource_from == resource_to:
                flash('Resources must be different for trading.', 'error')
                return redirect(url_for("crypto.trading_market"))

            if resource_from not in valid_resources or resource_to not in valid_resources:
                flash('Invalid resource type.', 'error')
                return redirect(url_for("crypto.trading_market"))

            # Check if user has enough of the resource they're offering
            user_balance = getattr(current_user, f"{resource_from}_balance", 0)
            if user_balance < amount_from_dec:
                flash(f'Insufficient {resource_from.upper()} balance.', 'error')
                return redirect(url_for("crypto.trading_market"))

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
            return redirect(url_for("crypto.trading_market"))

    return render_template(
        'trading_market.html',
        title="MusicChain - ⚖️🏦 Trading-Market 🏦⚖️",
        open_offers=open_offers,
        own_offers=own_offers,
        trade_history=trade_history,
        kai_search_query=kai_search_query
    )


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
    
    return render_template('wallet.html', title="My Wallet", wallet=CRYPTO_WALLET, qr_code=qr_code, balances=user_balances)


# Helper functions
def compute_itc_from_mccc(mccc_amount):
    """Calculate ITC conversion from MCCC"""
    itc_amount = mccc_amount / McCC_PER_ITC
    fuel_needed = itc_amount * ITC_FUEL_REQUIRED
    gas_needed = itc_amount * ITC_GAS_REQUIRED
    
    return {
        "itc": itc_amount,
        "fuel_needed": fuel_needed,
        "gas_needed": gas_needed,
        "gross_mccc": mccc_amount,
        "burned_mccc": mccc_amount * 0.1,  # 10% burn
        "net_mccc": mccc_amount * 0.9
    }


def perform_mccc_to_itc_conversion(user, mccc_amount):
    """Perform MCCC to ITC conversion"""
    if mccc_amount < MCCC_ITC_MIN_LOT:
        return False, f"Minimum amount is {MCCC_ITC_MIN_LOT} McCC"
    
    if user.mccc_balance < mccc_amount:
        return False, "Insufficient McCC balance"
    
    conversion = compute_itc_from_mccc(mccc_amount)
    
    # Check if user has enough fuel and gas
    if user.fuel_balance < conversion["fuel_needed"]:
        return False, "Insufficient fuel balance"
    
    if user.gas_balance < conversion["gas_needed"]:
        return False, "Insufficient gas balance"
    
    # Perform conversion
    user.mccc_balance -= conversion["gross_mccc"]
    user.fuel_balance -= conversion["fuel_needed"]
    user.gas_balance -= conversion["gas_needed"]
    user.itc_coins += conversion["itc"]
    
    return True, conversion


def safe_commit(session):
    """Safe database commit with error handling"""
    try:
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        print(f"Database commit error: {e}")
        return False
