"""
Gift System Implementation - PIA Personal Interaction Actions
Handles gift sending, receiving, and redemption workflows
"""

import logging
from datetime import datetime, timedelta

from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import joinedload

from extensions import db

logger = logging.getLogger(__name__)

gift_bp = Blueprint('gift', __name__, url_prefix='/gift')


class GiftType:
    RESOURCES = "resources"
    TRACK_DOWNLOAD = "track_download"
    PLAYTIME = "playtime"
    FEATURE_SPOTLIGHT = "feature_spotlight"
    CUSTOM_BADGE = "custom_badge"
    STREAM_ACCESS = "stream_access"


class Gift(db.Model):
    __tablename__ = "gift"
    __table_args__ = {"extend_existing": True}

    id = db.Column(Integer, primary_key=True)
    sender_id = db.Column(BigInteger, ForeignKey("user.id"), nullable=False)
    recipient_id = db.Column(BigInteger, ForeignKey("user.id"), nullable=False)
    gift_type = db.Column(String(50), nullable=False)
    gift_data = db.Column(JSON, nullable=True)
    message = db.Column(Text, nullable=True)
    status = db.Column(String(20), default="pending")
    created_at = db.Column(DateTime, default=datetime.utcnow)
    expires_at = db.Column(DateTime, nullable=True)
    redeemed_at = db.Column(DateTime, nullable=True)

    sender = db.relationship(
        "User",
        foreign_keys=[sender_id],
        backref=db.backref("sent_gifts", lazy="dynamic"),
        lazy="joined",
    )
    recipient = db.relationship(
        "User",
        foreign_keys=[recipient_id],
        backref=db.backref("received_gifts", lazy="dynamic"),
        lazy="joined",
    )

    def can_redeem(self):
        if self.status != "pending":
            return False
        if self.expires_at and self.expires_at < datetime.utcnow():
            return False
        return True

    def is_expired(self):
        return self.expires_at and self.expires_at < datetime.utcnow()


class GiftRedemptionOption(db.Model):
    __tablename__ = "gift_redemption_option"
    __table_args__ = {"extend_existing": True}

    id = db.Column(Integer, primary_key=True)
    gift_id = db.Column(Integer, ForeignKey("gift.id"), nullable=False)
    option_type = db.Column(String(50), nullable=False)
    option_data = db.Column(JSON, nullable=True)
    description = db.Column(Text, nullable=False)
    is_selected = db.Column(Boolean, default=False)

    gift = db.relationship("Gift", backref=db.backref("redemption_options", lazy="joined"))


def get_db():
    return db


def get_user_model():
    from blockchain_models import User
    return User


def ensure_gift_tables():
    """Create gift tables if they are missing (first deploy / fresh DB)."""
    try:
        Gift.__table__.create(db.engine, checkfirst=True)
        GiftRedemptionOption.__table__.create(db.engine, checkfirst=True)
    except Exception as exc:
        logger.exception("Failed to ensure gift tables exist: %s", exc)
        raise


def init_gift_models():
    ensure_gift_tables()
    return Gift, GiftRedemptionOption


def get_gift_models():
    return init_gift_models()


def _gift_query():
    ensure_gift_tables()
    return Gift.query.options(
        joinedload(Gift.sender),
        joinedload(Gift.recipient),
        joinedload(Gift.redemption_options),
    )

# Gift creation functions
def calculate_tier_based_download_credit(sender_tier, recipient_tier, base_credit=0.333):
    """Calculate download credit based on sender and recipient tiers"""
    # Import tier system from app
    try:
        from app import TIER_MULTIPLIERS
    except ImportError:
        # Fallback if app import fails
        TIER_MULTIPLIERS = {
            "Iron": (1.0, 1.0, 1.0, 1.0, 1.0),
            "Bronze": (1.3, 1.5, 1.5, 1.3, 2.5),
            "Silver": (1.7, 2.0, 2.0, 1.7, 3.75),
            "Gold": (2.5, 3.0, 3.0, 2.5, 5.1),
            "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
            "Emerald": (3.9, 4.0, 4.0, 3.9, 10.3),
            "Diamond": (4.5, 5.0, 5.0, 4.5, 14.3),
            "Saphir": (5.2, 5.5, 5.5, 5.2, 19.3),
            "Pearl": (6.1, 6.5, 6.5, 6.3, 25.0),
        }
    
    # Get MCCC multipliers for sender and recipient
    sender_mult = TIER_MULTIPLIERS.get(sender_tier, TIER_MULTIPLIERS["Iron"])[0]
    recipient_mult = TIER_MULTIPLIERS.get(recipient_tier, TIER_MULTIPLIERS["Iron"])[0]
    
    # Calculate credit based on tier interaction
    # Base credit * (sender_multiplier / recipient_multiplier) for balanced economy
    calculated_credit = base_credit * (sender_mult / recipient_mult)
    
    # Round to 3 decimal places
    return round(calculated_credit, 3)

def create_gift_redemption_options(gift):
    """Create redemption options based on gift type"""
    options = []
    
    if gift.gift_type == GiftType.RESOURCES:
        # Direct credit to account
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="direct_credit",
            option_data={"auto_credit": True},
            description="🪙 Add resources directly to your account"
        ))
        # Convert to playtime credits
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="playtime_credits",
            option_data={"conversion_rate": 0.8},
            description="🎵 Convert to playtime streaming credits"
        ))
        
    elif gift.gift_type == GiftType.TRACK_DOWNLOAD:
        # Direct download
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="direct_download",
            option_data={},
            description="⬇️ Download track directly"
        ))
        # Add to playlist
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="add_to_playlist",
            option_data={"auto_add": True},
            description="📱 Add to your personal playlist"
        ))
        
    elif gift.gift_type == GiftType.PLAYTIME:
        # Apply to streaming
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="streaming_credit",
            option_data={"apply_to_streaming": True},
            description="🎧 Apply to streaming usage"
        ))
        # Convert to resources
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="convert_resources",
            option_data={"conversion_rate": 1.2},
            description="💰 Convert to resources (20% bonus)"
        ))
        
    elif gift.gift_type == GiftType.FEATURE_SPOTLIGHT:
        # Accept spotlight
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="accept_spotlight",
            option_data={"activate_immediately": True},
            description="🌟 Activate feature spotlight immediately"
        ))
        # Schedule for later
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="schedule_spotlight",
            option_data={"schedule_later": True},
            description="📅 Schedule spotlight for optimal time"
        ))
        
    elif gift.gift_type == GiftType.CUSTOM_BADGE:
        # Apply badge
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="apply_badge",
            option_data={"permanent": True},
            description="🏅 Apply custom badge to profile"
        ))
        
    elif gift.gift_type == GiftType.STREAM_ACCESS:
        # Grant access
        options.append(GiftRedemptionOption(
            gift_id=gift.id,
            option_type="grant_access",
            option_data={"immediate": True},
            description="🎬 Grant immediate stream access"
        ))
    
    return options

def process_gift_redemption(gift, option):
    """Process the actual gift redemption based on selected option"""
    User = get_user_model()
    recipient = User.query.get(gift.recipient_id)
    if not recipient:
        logger.error("Recipient %s not found for gift %s", gift.recipient_id, gift.id)
        return False

    if gift.gift_type == GiftType.RESOURCES:
        amount = float(gift.gift_data.get('amount', 0) or 0)
        currency = str(gift.gift_data.get('currency', 'mccc')).lower()
        if currency not in ['mccc', 'fuel', 'gas']:
            currency = 'mccc'

        if option.option_type == "direct_credit":
            # Add resources to user account
            bal_field = f"{currency}_balance"
            current_bal = float(getattr(recipient, bal_field, 0.0) or 0.0)
            setattr(recipient, bal_field, current_bal + amount)
            logger.info("Credited %s %s to recipient %s (new bal: %s)", amount, currency, recipient.username, getattr(recipient, bal_field))

            try:
                from app import create_notification
                create_notification(
                    user_id=recipient.id,
                    track_id=None,
                    notif_type='gift_received',
                    message=f"🎁 You redeemed a gift from {gift.sender.username if gift.sender else 'a user'}!",
                    message2=f"🤑 +{amount:.6f} {currency.upper()} added to your balance 💎",
                )
            except Exception as e:
                logger.warning("Could not create notification for gift %s: %s", gift.id, e)

        elif option.option_type == "playtime_credits":
            conv_rate = float(option.option_data.get('conversion_rate', 0.8) if option.option_data else 0.8)
            hours_credit = amount * conv_rate
            recipient.user_total_received_playtime = float(recipient.user_total_received_playtime or 0.0) + (hours_credit * 3600)

    elif gift.gift_type == GiftType.TRACK_DOWNLOAD:
        track_id = gift.gift_data.get('track_id')
        download_credit = float(gift.gift_data.get('download_credit', 0.333) or 0.333)

        # Add McCC credit to recipient's account
        recipient.mccc_balance = float(recipient.mccc_balance or 0.0) + download_credit
        logger.info("Credited %s McCC download credit to recipient %s", download_credit, recipient.username)

        try:
            from blockchain_models import PInteraction
            pinteraction = PInteraction(
                user_id=recipient.id,
                interaction_type='track_download_gift',  # Second pinteraction type
                target_id=track_id,
                data={
                    'gift_id': gift.id,
                    'download_credit': download_credit,
                    'track_title': gift.gift_data.get('track_title', ''),
                    'gift_sender_id': gift.sender_id
                }
            )
            db.session.add(pinteraction)
        except Exception as e:
            logger.warning("Could not create PInteraction for gift %s: %s", gift.id, e)

    elif gift.gift_type == GiftType.PLAYTIME:
        hours = float(gift.gift_data.get('hours', 1) or 1)
        if option.option_type == "streaming_credit":
            recipient.user_total_received_playtime = float(recipient.user_total_received_playtime or 0.0) + (hours * 3600)
        elif option.option_type == "convert_resources":
            conv_rate = float(option.option_data.get('conversion_rate', 1.2) if option.option_data else 1.2)
            bonus_mccc = hours * conv_rate
            recipient.mccc_balance = float(recipient.mccc_balance or 0.0) + bonus_mccc

    return True


def record_gift_pinteraction(sender, recipient, gift):
    """
    Creates a PIA (PInteraction) and registers it into the blockchain pentapool
    and notification systems when a gift is sent via the Personalized Hub.
    """
    try:
        from blockchain_models import PInteraction, TransactionModel, _BlockModel, BlockchainBlock
        from flask import current_app
        import json
        from uuid import uuid4

        db = get_db()

        # 1. Record the PInteraction entry
        p_int = PInteraction(
            user_id=sender.id,
            target_user_id=recipient.id,
            interaction_type="send_gift",
            timestamp=datetime.utcnow()
        )
        db.session.add(p_int)

        # 2. Deduct 1 PIA from sender balance if available
        if getattr(sender, "pinteraction_balance", 0) and sender.pinteraction_balance > 0:
            sender.pinteraction_balance -= 1

        # 3. Create blockchain TransactionModel
        tx = TransactionModel(
            from_user=sender.id,
            to_user=recipient.id,
            track_id=None,
            amount=1.0,
            tx_type="pinteraction_send_gift",
            user_id=sender.id,
            data=json.dumps({
                "interaction": "send_gift",
                "gift_id": gift.id,
                "gift_type": gift.gift_type,
                "emoji": "🎁",
                "PIA": -1,
                "source": "personalized_gift_center"
            }),
            timestamp=datetime.utcnow()
        )
        db.session.add(tx)
        db.session.flush()

        # 4. Attach to Blockchain Pentapool / Block if available
        blockchain = getattr(current_app, "blockchain", None)
        if blockchain:
            try:
                try:
                    from app import get_previous_hash_from_chain, safe_get_hash
                    previous_hash = get_previous_hash_from_chain(blockchain, db.session)
                except Exception:
                    previous_hash = "0"
                last_block = blockchain.get_last_block()
                last_proof = getattr(last_block, "proof", 0) if last_block else 0

                latest_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
                new_index = latest_block.index + 1 if latest_block else 1

                new_block = BlockchainBlock(
                    index=new_index,
                    timestamp=datetime.utcnow(),
                    transactions=[tx.to_dict() if hasattr(tx, "to_dict") else json.loads(tx.data)],
                    previous_hash=previous_hash,
                    proof=blockchain.proof_of_work(last_proof) if hasattr(blockchain, "proof_of_work") else 0,
                    block_type="interactions",
                    creator_id=sender.id
                )
                new_block.hash = new_block.compute_hash() if hasattr(new_block, "compute_hash") else str(uuid4())
                if hasattr(blockchain, "add_block"):
                    blockchain.add_block(new_block)

                block_model = _BlockModel(
                    index=new_index,
                    timestamp=new_block.timestamp,
                    previous_hash=new_block.previous_hash,
                    proof=new_block.proof,
                    block_type=new_block.block_type,
                    creator_id=new_block.creator_id,
                    hash=getattr(new_block, "hash", str(uuid4())),
                    data=json.dumps(new_block.to_dict() if hasattr(new_block, "to_dict") else {"transactions": [tx.data]})
                )
                db.session.add(block_model)
                db.session.flush()
                tx.block_id = block_model.id

                if hasattr(blockchain, "pentapool") and isinstance(blockchain.pentapool, dict):
                    blockchain.pentapool.setdefault("interactions", []).append(new_block.to_dict() if hasattr(new_block, "to_dict") else {})

                if hasattr(blockchain, "try_auto_mine"):
                    mined_block = blockchain.try_auto_mine()
                    if mined_block:
                        from app import process_mined_pentablock
                        process_mined_pentablock(mined_block)
            except Exception as chain_err:
                logger.warning(f"Gift PIA blockchain pipeline note: {chain_err}")

        # 5. Create Notification for Recipient
        try:
            from app import create_notification
            create_notification(
                user_id=recipient.id,
                track_id=None,
                notif_type="send_gift",
                message=f"🎁 {sender.username} sent you a {gift.gift_type.replace('_', ' ').title()} gift!"
            )
        except Exception as notif_err:
            logger.warning(f"Gift PIA notification note: {notif_err}")

        db.session.commit()
        logger.info(f"✅ Gift PIA created and saved for Gift #{gift.id}")
    except Exception as e:
        logger.exception(f"❌ Error recording gift PIA: {e}")


# Routes
@gift_bp.route('/send', methods=['GET', 'POST'])
@login_required
def send_gift():
    User = get_user_model()
    ensure_gift_tables()
    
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
            try:
                amount = float(request.form.get('amount', 10))
            except (ValueError, TypeError):
                flash('❌ Invalid amount entered!', 'error')
                return redirect(url_for('gift.send_gift'))

            currency = str(request.form.get('currency', 'mccc')).lower()
            if currency not in ['mccc', 'fuel', 'gas']:
                currency = 'mccc'

            if amount <= 0:
                flash('❌ Gift amount must be positive!', 'error')
                return redirect(url_for('gift.send_gift'))

            bal_field = f"{currency}_balance"
            sender_bal = float(getattr(current_user, bal_field, 0.0) or 0.0)
            if sender_bal < amount:
                flash(f'❌ Not enough {currency.upper()}! Available: {sender_bal:.4f}', 'error')
                return redirect(url_for('gift.send_gift'))

            # Deduct resource amount from sender
            setattr(current_user, bal_field, sender_bal - amount)

            gift_data = {
                'amount': amount,
                'currency': currency
            }
        elif gift_type == "track_download":
            # Get user tiers for calculation
            try:
                from app import resolve_tier
                sender_tier = resolve_tier(current_user)
                recipient_tier = resolve_tier(recipient)
            except ImportError:
                # Fallback if app import fails
                sender_tier = "Iron"
                recipient_tier = "Iron"

            # Calculate tier-based download credit
            calculated_credit = calculate_tier_based_download_credit(sender_tier, recipient_tier)

            sender_mccc = float(getattr(current_user, 'mccc_balance', 0.0) or 0.0)
            if sender_mccc < calculated_credit:
                flash(f'❌ Not enough McCC for this gift! Available: {sender_mccc:.4f}, Required: {calculated_credit:.4f}', 'error')
                return redirect(url_for('gift.send_gift'))

            current_user.mccc_balance = sender_mccc - calculated_credit

            gift_data = {
                'track_id': int(request.form.get('track_id', 0) or 0),
                'track_title': request.form.get('track_title', ''),
                'download_credit': calculated_credit,
                'download_membership_tier': request.form.get('download_membership_tier', 'basic'),
                'sender_tier': sender_tier,
                'recipient_tier': recipient_tier
            }
        elif gift_type == "playtime":
            gift_data = {
                'hours': float(request.form.get('hours', 1)),
                'membership_tier': request.form.get('membership_tier', 'basic'),
                'playtime_type': request.form.get('playtime_type', 'streaming')
            }
        elif gift_type == "feature_spotlight":
            gift_data = {
                'feature_type': request.form.get('feature_type', 'profile'),
                'duration_days': int(request.form.get('duration_days', 7))
            }
        elif gift_type == "custom_badge":
            gift_data = {
                'badge_name': request.form.get('badge_name', ''),
                'badge_icon': request.form.get('badge_icon', '🎁'),
                'badge_color': request.form.get('badge_color', '#FFD700')
            }
        elif gift_type == "stream_access":
            gift_data = {
                'stream_id': int(request.form.get('stream_id', 0)),
                'access_type': request.form.get('access_type', 'premium')
            }
        
        # Set expiration (7 days from now)
        expires_at = datetime.utcnow() + timedelta(days=7)
        
        # Create gift
        gift = Gift(
            sender_id=current_user.id,
            recipient_id=recipient.id,
            gift_type=gift_type,
            gift_data=gift_data,
            message=message,
            expires_at=expires_at
        )
        
        db = get_db()
        db.session.add(gift)
        db.session.commit()
        
        # Create redemption options
        options = create_gift_redemption_options(gift)
        for option in options:
            db.session.add(option)
        
        db.session.commit()
        
        # Log PIA interaction in database and blockchain
        record_gift_pinteraction(current_user, recipient, gift)

        flash(f'🎁 Gift sent to {recipient.username}! (PIA recorded into Blockchain ⚡)', 'success')
        return redirect(url_for('gift.sent_gifts'))
    
    # GET request - show send gift form
    return render_template('gift/send_gift.html')

@gift_bp.route('/received')
@login_required
def received_gifts():
    try:
        gifts = (
            _gift_query()
            .filter_by(recipient_id=current_user.id)
            .order_by(Gift.created_at.desc())
            .limit(50)
            .all()
        )
    except Exception as exc:
        logger.exception("Failed loading received gifts: %s", exc)
        flash("Could not load received gifts right now.", "error")
        gifts = []

    return render_template('gift/received_gifts.html', gifts=gifts)

@gift_bp.route('/sent')
@login_required
def sent_gifts():
    try:
        gifts = (
            _gift_query()
            .filter_by(sender_id=current_user.id)
            .order_by(Gift.created_at.desc())
            .limit(50)
            .all()
        )
    except Exception as exc:
        logger.exception("Failed loading sent gifts: %s", exc)
        flash("Could not load sent gifts right now.", "error")
        gifts = []

    return render_template('gift/sent_gifts.html', gifts=gifts)

@gift_bp.route('/redeem/<int:gift_id>', methods=['POST'])
@login_required
def redeem_gift(gift_id):
    ensure_gift_tables()
    
    gift = Gift.query.get_or_404(gift_id)
    
    # Verify ownership
    if gift.recipient_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check if can be redeemed
    if not gift.can_redeem():
        return jsonify({'error': 'Gift cannot be redeemed'}), 400
    
    option_id = request.form.get('option_id')
    if not option_id:
        return jsonify({'error': 'Redemption option required'}), 400
    
    option = GiftRedemptionOption.query.get_or_404(option_id)
    
    # Verify option belongs to this gift
    if option.gift_id != gift.id:
        return jsonify({'error': 'Invalid redemption option'}), 400
    
    try:
        db = get_db()
        
        # Process the redemption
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
    ensure_gift_tables()
    
    gift = Gift.query.get_or_404(gift_id)
    
    # Verify ownership
    if gift.recipient_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403

    if gift.status != 'pending':
        return jsonify({'error': 'Gift already processed'}), 400
    
    gift.status = 'declined'

    # Refund sender if balance was deducted
    User = get_user_model()
    sender = User.query.get(gift.sender_id)
    if sender:
        if gift.gift_type == GiftType.RESOURCES:
            amount = float(gift.gift_data.get('amount', 0) or 0)
            currency = str(gift.gift_data.get('currency', 'mccc')).lower()
            bal_field = f"{currency}_balance"
            setattr(sender, bal_field, float(getattr(sender, bal_field, 0.0) or 0.0) + amount)
            logger.info("Refunded %s %s to sender %s after gift decline", amount, currency, sender.username)
        elif gift.gift_type == GiftType.TRACK_DOWNLOAD:
            credit = float(gift.gift_data.get('download_credit', 0) or 0)
            if credit > 0:
                sender.mccc_balance = float(sender.mccc_balance or 0.0) + credit
                logger.info("Refunded %s McCC to sender %s after gift decline", credit, sender.username)

    db = get_db()
    db.session.commit()
    
    flash('👍 Gift declined and resources returned to sender', 'info')
    return redirect(url_for('gift.received_gifts'))

