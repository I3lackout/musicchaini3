"""
Gift System Implementation - PIA Personal Interaction Actions
Handles gift sending, receiving, and redemption workflows
"""

from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
import json

gift_bp = Blueprint('gift', __name__, url_prefix='/gift')

class GiftType:
    RESOURCES = "resources"
    TRACK_DOWNLOAD = "track_download"
    PLAYTIME = "playtime"
    FEATURE_SPOTLIGHT = "feature_spotlight"
    CUSTOM_BADGE = "custom_badge"
    STREAM_ACCESS = "stream_access"

class Gift:
    pass

class GiftRedemptionOption:
    pass

def get_db():
    from app import db
    return db

def get_user_model():
    from blockchain_models import User
    return User

def get_music_chain_model():
    from blockchain_models import MusicChain
    return MusicChain

def get_gift_model():
    from gift_system import Gift
    return Gift

def get_gift_redemption_model():
    from gift_system import GiftRedemptionOption
    return GiftRedemptionOption

@gift_bp.route('/send', methods=['GET', 'POST'])
@login_required
def send_gift():
    db = get_db()
    User = get_user_model()
    Gift = get_gift_model()
    GiftRedemptionOption = get_gift_redemption_model()
    
    if request.method == 'POST':
        recipient_username = request.form.get('recipient_username')
        gift_type = request.form.get('gift_type')
        message = request.form.get('message')
        
        # Find recipient
        recipient = User.query.filter_by(username=recipient_username).first()
        if not recipient:
            flash('❌ User not found!', 'error')
            return redirect(url_for('gift.send_gift'))
        
        if recipient.id == current_user.id:
            flash('❌ You cannot send gifts to yourself!', 'error')
            return redirect(url_for('gift.send_gift'))
        
        # Prepare gift data based on type
        gift_data = {}
        if gift_type == "resources":
            gift_data = {
                'amount': float(request.form.get('amount', 10)),
                'currency': request.form.get('currency', 'mccc')
            }
        elif gift_type == "track_download":
            gift_data = {
                'track_id': request.form.get('track_id'),
                'track_title': request.form.get('track_title', 'Selected Track')
            }
        elif gift_type == "playtime":
            gift_data = {
                'hours': int(request.form.get('hours', 2))
            }
        elif gift_type == "feature_spotlight":
            gift_data = {
                'feature_type': request.form.get('feature_type', 'general')
            }
        
        # Create gift
        gift = Gift(
            sender_id=current_user.id,
            recipient_id=recipient.id,
            gift_type=gift_type,
            gift_data=gift_data,
            message=message
        )
        
        db.session.add(gift)
        db.session.commit()
        
        # Create redemption options
        options = create_gift_redemption_options(gift)
        for option in options:
            db.session.add(option)
        
        db.session.commit()
        
        flash(f'🎁 Gift sent to {recipient.username}!', 'success')
        return redirect(url_for('gift.sent_gifts'))
    
    # GET request - show send gift form
    return render_template('gift/send_gift.html')

@gift_bp.route('/received')
@login_required
def received_gifts():
    db = get_db()
    Gift = get_gift_model()
    
    gifts = Gift.query.filter_by(recipient_id=current_user.id)\
                      .order_by(Gift.created_at.desc())\
                      .limit(50).all()
    
    return render_template('gift/received_gifts.html', gifts=gifts)

@gift_bp.route('/sent')
@login_required
def sent_gifts():
    db = get_db()
    Gift = get_gift_model()
    
    gifts = Gift.query.filter_by(sender_id=current_user.id)\
                      .order_by(Gift.created_at.desc())\
                      .limit(50).all()
    
    return render_template('gift/sent_gifts.html', gifts=gifts)

@gift_bp.route('/redeem/<int:gift_id>', methods=['POST'])
@login_required
def redeem_gift(gift_id):
    db = get_db()
    Gift = get_gift_model()
    GiftRedemptionOption = get_gift_redemption_model()
    
    gift = Gift.query.get_or_404(gift_id)
    
    # Verify ownership
    if gift.recipient_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check if can be redeemed
    if not gift.can_redeem():
        return jsonify({'error': 'Gift cannot be redeemed'}), 400
    
    option_id = request.form.get('option_id')
    option = GiftRedemptionOption.query.get_or_404(option_id)
    
    # Verify option belongs to this gift
    if option.gift_id != gift.id:
        return jsonify({'error': 'Invalid option'}), 400
    
    try:
        # Process redemption based on option type
        process_gift_redemption(gift, option)
        
        # Update gift status
        gift.status = 'accepted'
        gift.redeemed_at = datetime.utcnow()
        option.is_selected = True
        
        db.session.commit()
        
        flash(f'🎉 Gift redeemed successfully! {option.description}', 'success')
        return redirect(url_for('gift.received_gifts'))
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@gift_bp.route('/decline/<int:gift_id>', methods=['POST'])
@login_required
def decline_gift(gift_id):
    db = get_db()
    Gift = get_gift_model()
    
    gift = Gift.query.get_or_404(gift_id)
    
    # Verify ownership
    if gift.recipient_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    gift.status = 'declined'
    db.session.commit()
    
    flash('👍 Gift declined', 'info')
    return redirect(url_for('received_gifts'))

def process_gift_redemption(gift, option):
    """Process the actual gift redemption"""
    recipient = gift.recipient
    
    if option.option_type == "mccc_bonus":
        # Add MCCC to user's balance
        musicchain = MusicChain.query.first()
        if musicchain:
            recipient.musicchain_balance_mccc += option.option_data.get('amount', 0)
            musicchain.musicchain_balance_mccc -= option.option_data.get('amount', 0)
    
    elif option.option_type == "fuel_bonus":
        # Add Fuel to user's balance
        musicchain = MusicChain.query.first()
        if musicchain:
            recipient.musicchain_balance_fuel += option.option_data.get('amount', 0)
            musicchain.musicchain_balance_fuel -= option.option_data.get('amount', 0)
    
    elif option.option_type == "gas_bonus":
        # Add Gas to user's balance
        musicchain = MusicChain.query.first()
        if musicchain:
            recipient.musicchain_balance_gas += option.option_data.get('amount', 0)
            musicchain.musicchain_balance_gas -= option.option_data.get('amount', 0)
    
    elif option.option_type == "free_download":
        # Grant free download access
        track_id = option.option_data.get('track_id')
        # Implementation would depend on your download system
        pass
    
    elif option.option_type == "download_credits":
        # Add download credits
        recipient.download_credits = getattr(recipient, 'download_credits', 0) + option.option_data.get('credits', 0)
    
    elif option.option_type == "premium_day":
        # Grant premium access
        recipient.premium_until = datetime.utcnow() + timedelta(days=option.option_data.get('days', 1))
    
    # Add more redemption types as needed
    
    # Log the redemption
    print(f"🎁 Gift {gift.id} redeemed by {recipient.username}: {option.description}")
