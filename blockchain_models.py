from flask import Flask
from flask import jsonify
from sqlalchemy import JSON, Table
from sqlalchemy import desc, event as sqlalchemy_event
from sqlalchemy.orm import validates
from urllib.parse import quote, unquote
from sqlalchemy import CheckConstraint
from sqlalchemy.ext.hybrid import hybrid_property
from werkzeug.exceptions import NotFound
from werkzeug.security import check_password_hash as werkzeug_check_password_hash
import pytz
import json
import hashlib
import traceback
from flask import flash, has_request_context
from datetime import datetime, timezone
from extensions import db
from musicchain.continuity.freebie_policy import NEW_ERA_FREEBIE
try:
    from extensions import bcrypt
except ImportError:
    bcrypt = None
from flask_login import UserMixin
from sqlalchemy import DECIMAL
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, BigInteger
import decimal
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone, timedelta
from blockchain_transaction import BlockchainTransaction
from sqlalchemy import func
import pyotp

if "i3_subblock" not in db.metadata.tables:
    Table(
        "i3_subblock",
        db.metadata,
        Column("id", BigInteger, primary_key=True),
        extend_existing=True,
    )

USER_PK_TYPE = BigInteger().with_variant(Integer(), "sqlite")
@staticmethod
def create_genesis_track_block(session):
    if session.query(TrackBlock).filter_by(previous_hash=None).first():
        return  # Already created

    now = datetime.now(timezone.utc)

    aggregates = session.query(
        func.sum(Track.listenings).label('total_listenings'),
        func.sum(Track.playtime).label('total_playtime'),
        func.sum(Track.like_count).label('total_likes'),
        func.sum(Track.boost_count).label('total_reposts'),
        func.sum(Track.comment_count).label('total_comments'),
        func.sum(Track.downloads_count).label('total_downloads'),
        func.sum(Track.stored_mccc).label('total_mccc'),
        func.sum(Track.fuel).label('total_fuel_generated'),
        func.sum(Track.gas).label('total_gas_delta'),
    ).one()

    block_data = {
        "start_date": None,
        "end_date": now.isoformat(),
        "aggregates": {
            "listenings": int(aggregates.total_listenings or 0),
            "playtime": float(aggregates.total_playtime or 0.0),
            "likes": int(aggregates.total_likes or 0),
            "reposts": int(aggregates.total_reposts or 0),
            "comments": int(aggregates.total_comments or 0),
            "downloads": int(aggregates.total_downloads or 0),
            "mccc": float(aggregates.total_mccc or 0.0),
            "fuel": float(aggregates.total_fuel_generated or 0.0),
            "gas": float(aggregates.total_gas_delta or 0.0),
        }
    }

    block_data_str = json.dumps(block_data, sort_keys=True)
    nonce = 0
    hash_input = ("" + block_data_str + now.isoformat() + str(nonce)).encode('utf-8')
    block_hash = hashlib.sha256(hash_input).hexdigest()

    genesis_block = TrackBlock(
        timestamp=now,
        previous_hash=None,
        block_hash=block_hash,
        data=block_data,
        nonce=nonce
    )
    session.add(genesis_block)
    return genesis_block  # Let the route call `session.commit()`

# 404 helper
def get_object_or_404(model, **kwargs):
    obj = model.query.filter_by(**kwargs).first()
    if obj is None:
        raise NotFound(f"{model.__name__} not found")
    return obj

class MusicChain(db.Model):
    __tablename__ = 'musicchain'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    musicchain_balance_money = db.Column(db.Float, default=0.0)  # Balance in the music chain
    musicchain_balance_mccc = db.Column(db.Float, default=0.0)  # Balance in the music chain
    musicchain_balance_gas = db.Column(db.Float, default=0.0)  # Balance in the music chain
    musicchain_balance_fuel = db.Column(db.Float, default=0.0)  # Balance in the music chain
    musicchain_balance_itc = db.Column(db.Float, default=31.0)  # Balance in the music chain
    musicchain_generation = db.Column(db.Float, default=0.0)  # Amount generated from user interactions and purchases
    musicchain_generation_itc = db.Column(db.Float, default=0.0)
    musicchain_generation_mccc = db.Column(db.Float, default=0.0)
    musicchain_generation_fuel = db.Column(db.Float, default=0.0)
    musicchain_generation_pia = db.Column(db.Float, default=0.0)
    musicchain_generation_tia = db.Column(db.Float, default=0.0)
    musicchain_generation_gas = db.Column(db.Float, default=0.0)
    musicchain_interaction = db.Column(db.String(50), default=0.0)
    musicchain_activated_mccc = db.Column(db.Float, default=0.0)
    musicchain_activated_itc = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_mccc = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_itc = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_fuel = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_pia = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_tia = db.Column(db.Float, default=0.0)
    musicchain_opinion_worth_gas = db.Column(db.Float, default=0.0)
    musicchain_mccc_delivered = db.Column(db.Float, default=0.0)
    musicchain_fuel_delivered = db.Column(db.Float, default=0.0)
    musicchain_gas_delivered = db.Column(db.Float, default=0.0)
    burned_total = db.Column(db.Float, default=0.0)  # Total burned into the chain
    burned_gas = db.Column(db.Float, default=0.0)  # Total burned into the chain
    burned_fuel = db.Column(db.Float, default=0.0)  # Total burned into the chain
    burned_mccc = db.Column(db.Float, default=0.0)  # Total burned into the chain
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.String(255))  # Optional: describe source of recent burn
    types = db.Column(db.String(255))
    musicchain_genesis_rewarded = db.Column(db.Boolean, default=False)


class NodeModel(db.Model):
    """
    Legacy compatibility table describing peer nodes in the hybrid network.
    The schema is intentionally lightweight so older imports that expect
    this model continue to work even if the modern code never touches it.
    """
    __tablename__ = "node_model"
    __table_args__ = {"extend_existing": True}

    id = db.Column(db.Integer, primary_key=True)
    node_identifier = db.Column(db.String(128), unique=True, nullable=False)
    hostname = db.Column(db.String(255))
    status = db.Column(db.String(64), default="active")
    last_seen_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    meta = db.Column(JSON, default=dict)

    def touch(self):
        self.last_seen_at = datetime.utcnow()


# Temporarily commented out to fix User class conflicts
# class UserContributionModel(db.Model):
#     """
#     Legacy contribution tracker kept for backward compatibility with
#     previous API surfaces that referenced this model.
#     """
#     __tablename__ = "user_contribution"
#     __table_args__ = {"extend_existing": True}
#
#     id = db.Column(USER_PK_TYPE, primary_key=True, autoincrement=True)
#     user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
#     contribution_type = db.Column(db.String(64), nullable=False)
#     amount = db.Column(Float, default=0.0)
#     meta = db.Column(JSON, default=dict)
#     created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
#
#     user = db.relationship(
#         "User",
#         backref=db.backref("contributions_rel", lazy="dynamic"),
#         lazy=True,
#     )
#
#     def __repr__(self):
#         return (
#             f"<UserContributionModel user_id={self.user_id} "
#             f"type={self.contribution_type} amount={self.amount}>"
#         )


class MusicChainOnchainTreasury(db.Model):
    __tablename__ = "musicchain_onchain_treasury"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    balance_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    balance_fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    balance_gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    balance_itc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "mccc": str(self.balance_mccc or 0),
            "fuel": str(self.balance_fuel or 0),
            "gas": str(self.balance_gas or 0),
            "itc": str(self.balance_itc or 0),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# Stub MusicChainLog class to prevent import errors while we fix string relationship conflicts
class MusicChainLog(db.Model):
    """Temporary stub class to prevent import errors - real MusicChainLog is commented out due to string relationship conflicts"""
    __tablename__ = 'music_chain_log'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    # Minimal fields to prevent errors - this class won't actually be used
    user_id = db.Column(db.BigInteger, nullable=True)
    track_id = db.Column(db.BigInteger, nullable=True)
    timestamp = db.Column(db.DateTime, nullable=True)
    reason = db.Column(db.String(50), nullable=True)
    data = db.Column(db.Text, nullable=True)  # Use Text instead of JSON to avoid deserialization issues
    # Add the delta attributes that are being accessed in the code
    fuel_delta = db.Column(db.Numeric(20, 8), default=0)
    gas_delta = db.Column(db.Numeric(20, 8), default=0)
    mccc_delta = db.Column(db.Numeric(20, 8), default=0)
    itc_delta = db.Column(db.Numeric(20, 8), default=0)
    
    def __init__(self, *args, **kwargs):
        # Initialize the model normally
        super(MusicChainLog, self).__init__(*args, **kwargs)


class ReservoirEvent(db.Model):
    __tablename__ = "reservoir_event"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    event_type = db.Column(db.String(128), nullable=False)
    payload = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed = db.Column(db.Boolean, default=False)

# MetricSnapshotSecond and MetricSnapshotMinute models are now defined in app.py
# to avoid conflicts and maintain proper schema

DAILY_McCC_AMOUNT = 0.01
DAILY_PIA_AMOUNT = 2
DAILY_TIA_AMOUNT = 2
DAILY_FUEL_AMOUNT = 0.02
DAILY_GAS_AMOUNT = 0.0333
CLAIM_COOLDOWN = timedelta(hours=24)
GENERATION_INTERVAL = timedelta(days=3)  # Adjust the interval as needed
McCC_PER_GEN = 0.0431
PINTERACTIONS_PER_GEN = 4
TINTERACTIONS_PER_GEN = 6
FUEL_PER_GEN = 0.03
GAS_PER_GEN = 0.06
McCC_PER_ITC = 103  # 103 McCC = 1 ITC
iTHREE_COIN_CAP = 1_300_030_030_030_300_030_003  # Max ITC supply
# Value per interaction
INTERACTION_VALUE = 0.013  # Total points per interaction
BURN_RATE = 0.18

FUEL_SHARE_ACTIVE = 0.331
GAS_SHARE_ACTIVE = 0.113
GAS_SHARE_PASSIVE = 0.264
FUEL_SHARE_PASSIVE = 0.111

# Active → Passive transfer fee structure
FUEL_COST_SENDER = 0.004
GAS_GAIN_SENDER = 0.002
FUEL_GAIN_RECEIVER = 0.004
GAS_COST_RECEIVER = 0.002

# Burn rates
BURN_RATE_FUEL = 0.008
BURN_RATE_GAS = 0.005

TIER_MULTIPLIERS = {
    "Iron":      (1.0, 1.0, 1.0, 1.0, 1.0),
    "Bronze":    (1.3, 1.5, 1.5, 1.3, 2.5),
    "Silver":    (1.7, 2.0, 2.0, 1.7, 3.75),
    "Gold":      (2.5, 3.0, 3.0, 2.5, 5.1),
    "Platinum":  (3.1, 3.5, 3.5, 3.1, 7.3),
    "Emerald":   (3.9, 4.0, 4.0, 3.9, 10.3),
    "Diamond":   (4.5, 5.0, 5.0, 4.5, 14.3),
    "Saphir":    (5.2, 5.5, 5.5, 5.2, 19.3),
}

# Define the association table first
liked_tracks_table = db.Table(
    'liked_tracks_table',
    db.metadata,
    db.Column('user_id', db.BigInteger, db.ForeignKey('user.id')),
    db.Column('track_id', db.BigInteger, db.ForeignKey('track.id')),
    extend_existing=True
)

user_likes = db.Table(
    'user_likes',
    db.Column('user_id', db.BigInteger, db.ForeignKey('user.id'), primary_key=True),
    db.Column('track_id', db.BigInteger, db.ForeignKey('track.id'), primary_key=True),
    extend_existing=True
)

# Association table for user reposts
user_reposts_table = db.Table('user_reposts_table',
    db.Column('user_id', db.BigInteger, db.ForeignKey('user.id'), primary_key=True),
    db.Column('track_id', db.BigInteger, db.ForeignKey('track.id'), primary_key=True),
    extend_existing=True
)

# Association table for user downloads
user_downloads_table = db.Table('user_downloads_table',
    db.Column('user_id', db.BigInteger, db.ForeignKey('user.id'), primary_key=True),
    db.Column('track_id', db.BigInteger, db.ForeignKey('track.id'), primary_key=True),
    extend_existing=True
)


class User(UserMixin, db.Model):
    __tablename__ = 'user'
    __table_args__ = {'extend_existing': True} 

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    username = db.Column(db.String(20), unique=True, nullable=False, index=True)
    badge = db.Column(db.String(50), default='Iron')
    tier = db.Column(db.String(50), nullable=True, default='Iron')
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    itc_score = db.Column(db.Integer, default=0)
    membership_iron = db.Column(db.Boolean, default=True)
    membership_bronze = db.Column(db.Boolean, default=False)
    membership_silver = db.Column(db.Boolean, default=False)
    membership_gold = db.Column(db.Boolean, default=False)
    membership_platinum = db.Column(db.Boolean, default=False)
    membership_emerald = db.Column(db.Boolean, default=False)
    membership_diamond = db.Column(db.Boolean, default=False)
    membership_saphir = db.Column(db.Boolean, default=False)
    membership_pearl = db.Column(db.Boolean, default=False)
    tier_history = db.Column(JSON, nullable=True, default=dict)
    is_admin = db.Column(db.Boolean, default=False)
    total_sent_interactions = db.Column(db.Integer, default=0)
    available_interactions = db.Column(db.Integer, default=0)
    money_balance = db.Column(DECIMAL(precision=10, scale=2), default=0.00)
    money_usd_balance = db.Column(DECIMAL(precision=10, scale=2), default=0.00)
    email = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    # JSON‑encoded list of linked Telegram chat IDs (max 3 devices)
    tg_chat_ids = db.Column(db.Text, nullable=True)
    telegram_user_id = db.Column(db.String(64), nullable=True)
    telegram_username = db.Column(db.String(255), nullable=True)
    telegram_verified = db.Column(db.Boolean, default=False)
    telegram_link_token_hash = db.Column(db.String(128), nullable=True)
    telegram_link_expires_at = db.Column(db.DateTime, nullable=True)
    telegram_pending_user_id = db.Column(db.String(64), nullable=True)
    telegram_verified_at = db.Column(db.DateTime, nullable=True)
    signed_up_at = db.Column(db.DateTime, default=db.func.now())
    is_active = db.Column(db.Boolean, default=True)
    is_deleted = db.Column(db.Boolean, default=False)  # Added missing column
    economic_node_state = db.Column(db.String(32), nullable=False, default="ghost")
    economic_node_state_at = db.Column(db.DateTime, nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)  # Added missing column
    deleted_by_user_id = db.Column(db.BigInteger, nullable=True)  # Added missing column
    deletion_info = db.Column(JSON, nullable=True)  # Added missing column
    email_verified = db.Column(db.Boolean, default=False)  # Added missing column
    session_token = db.Column(db.String(255), nullable=True)  # Added missing column
    remember_token = db.Column(db.String(255), nullable=True)  # Added missing column
    profile_picture_path = db.Column(db.String(255))
    background_picture_path = db.Column(db.String(255))
    biography = db.Column(db.Text)  # New field for biography
    website = db.Column(db.String(255), nullable=True)
    soundcloud = db.Column(db.String(255), nullable=True)
    youtube = db.Column(db.String(255), nullable=True)
    spotify = db.Column(db.String(255), nullable=True)
    apple_music = db.Column(db.String(255), nullable=True)
    bandcamp = db.Column(db.String(255), nullable=True)
    vimeo = db.Column(db.String(255), nullable=True)
    instagram = db.Column(db.String(255), nullable=True)
    twitter = db.Column(db.String(255), nullable=True)
    facebook = db.Column(db.String(255), nullable=True)
    mixcloud = db.Column(db.String(255), nullable=True)
    tiktok = db.Column(db.String(255), nullable=True)
    other_link = db.Column(db.String(255), nullable=True)
    country = db.Column(db.String(50), unique=False, nullable=True, default=None)
    town = db.Column(db.String(50), unique=False, nullable=True, default=None)
    name = db.Column(db.String(50), unique=False, nullable=True, default=None)
    label = db.Column(db.String(50), unique=False, nullable=True, default=None)
    role_in_music_industry = db.Column(JSON, nullable=True, default=[])
    total_uploads = db.Column(db.Integer, default=0, nullable=False)
    user_total_received_listenings = db.Column(db.BigInteger, default=0)
    user_total_given_listenings = db.Column(db.BigInteger, default=0)
    user_total_received_playtime = db.Column(db.Float, default=0.0)
    user_total_given_playtime = db.Column(db.Float, default=0.0)
    total_playtime_given = db.Column(db.Float, default=0.0)
    total_playtime_combined = db.Column(db.Float, default=0.0)
    fairplay_ratio = db.Column(db.Float, default=1.0)
    # membership relationship temporarily removed to avoid SQLAlchemy conflicts
    twofa_secret = db.Column(db.String(64), nullable=True)  # was 32
    twofa_enabled = db.Column(db.Boolean, default=False)
    otp_secret = db.Column(db.String(16), nullable=True)  # für 2FA
    is_verified = db.Column(db.Boolean, default=False)
    verification_token = db.Column(db.String(256), nullable=True)
    verification_sent_at = db.Column(db.DateTime, nullable=True)
    
    # Mobile phone authentication fields
    phone_number = db.Column(db.String(20), nullable=True, unique=True, index=True)
    phone_verified = db.Column(db.Boolean, default=False)
    phone_verification_code = db.Column(db.String(6), nullable=True)
    phone_verification_sent_at = db.Column(db.DateTime, nullable=True)
    phone_verification_expires_at = db.Column(db.DateTime, nullable=True)
    
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)

    session_version = db.Column(db.Integer, default=0)

    cookie_preferences = db.Column(JSON, nullable=True)  # stores {"functional": true, "analytics": false, "social": true}

    # # listenings_given = db.relationship('blockchain_models.UserListening', back_populates='user', lazy=True)  # Temporarily disabled  # Temporarily disabled

    #McCC and iTC
    wallet_address = db.Column(db.String(255), nullable=True)  # <-- your column
    mccc_balance = db.Column(db.Float, default=0.0)
    _mccc_balance = db.Column(db.Float, default=0.0)
    itc_balance = db.Column(db.Float, default=0.0)
    mc_balance = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    _itc_balance = db.Column(db.Float, default=0.0)

    #McCC and iTC counters
    free_mccc = db.Column(db.Float, default=float(NEW_ERA_FREEBIE["mccc"]))
    free_itc = db.Column(db.Float, default=0.0)
    purchased_mccc = db.Column(db.Float, default=0.0)
    purchased_itc = db.Column(db.Float, default=0.0)
    generated_mccc = db.Column(db.Float, default=0.0)
    generated_itc = db.Column(db.Float, default=0.0)
    activated_mccc = db.Column(db.Float, default=0.0)
    activated_itc = db.Column(db.Float, default=0.0)
    daily_claimed_mccc = db.Column(db.Float, default=0.0)
    last_claim_time = db.Column(db.DateTime, default=None, nullable=True)
    next_claim_time = db.Column(db.DateTime, nullable=True)
    ad_seconds_viewed = db.Column(db.Float, default=0.0)
    ad_reward_mccc = db.Column(db.Float, default=0.0)
    ad_reward_fuel = db.Column(db.Float, default=0.0)
    ad_reward_gas = db.Column(db.Float, default=0.0)
    
    # --- Advertising Interaction Points ---
    ad_interaction_points = db.Column(db.Float, default=0.0)           # Viewer AIA
    ad_creator_interaction_points = db.Column(db.Float, default=0.0)
    


    # Timestamps (claiming / generating / drops)
    last_daily_claim_mccc = db.Column(db.DateTime, default=datetime.utcnow)
    last_daily_claim_itc = db.Column(db.DateTime, default=datetime.utcnow)
    last_pinteraction_mccc = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_tinteraction_ditc = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_mccc_gen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_itc_gen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_mccc_generated = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_itc_generated = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_mcc_claim = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_mcc_drop = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    base_mccc_regen = db.Column(db.Float, default=McCC_PER_GEN)

    #Time
    claim_time = db.Column(db.DateTime, default=datetime(2025, 7, 3))  # Default to a far past date

    #Fuel and Gas
    fuel_balance = db.Column(db.Float, default=0)
    gas_balance = db.Column(db.Float, default=0)
    free_fuel = db.Column(db.Float, default=float(NEW_ERA_FREEBIE["fuel"]))
    free_gas = db.Column(db.Float, default=float(NEW_ERA_FREEBIE["gas"]))
    generated_fuel = db.Column(db.Float, default=13.0)
    generated_gas = db.Column(db.Float, default=13.0) 
    last_fuel_generation = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_gas_generation = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_fuel_update = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_gas_update = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    aactions_fuel = db.Column(db.Float, default=0)  # Active actions fuel
    pactions_gas = db.Column(db.Float, default=0)  # Passive actions gas

    # Interaction counters
    free_pinteractions = db.Column(db.Integer, default=int(NEW_ERA_FREEBIE["pinteractions"]))
    free_tinteractions = db.Column(db.Integer, default=int(NEW_ERA_FREEBIE["tinteractions"]))
    freebie_claimed_at = db.Column(db.DateTime, nullable=True)
    purchased_pinteractions = db.Column(db.Integer, default=0)
    purchased_tinteractions = db.Column(db.Integer, default=0)
    generated_pinteractions = db.Column(db.Integer, default=0)
    generated_tinteractions = db.Column(db.Integer, default=0)

    # Track/Profile interaction metrics
    profile_interactions = db.Column(db.Integer, default=0)
    track_interactions = db.Column(db.Integer, default=0)
    _pinteraction_balance = db.Column(db.Integer, default=0)
    _tinteraction_balance = db.Column(db.Integer, default=0)
    pinteraction_balance = db.Column(db.Integer, default=0)  # Make sure this exists
    tinteraction_balance = db.Column(db.Integer, default=0)  # And this too
    max_pinteraction_balance = db.Column(db.Integer, default=0)  # Make sure this exists
    max_tinteraction_balance = db.Column(db.Integer, default=0)  # And this too
    total_available_interaction_balance = db.Column(db.Integer, default=0)

    # Timestamps (claiming / generating / drops)
    last_daily_claim_pia = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_daily_claim_tia = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_pinteraction_drop = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_tinteraction_drop = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_pinteraction_gen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_tinteraction_gen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_pia_generated = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_tia_generated = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_daily_claim = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_interaction_drop = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_claim_time = db.Column(DateTime, default=datetime.utcnow)
    last_generation_time = db.Column(DateTime, default=datetime.utcnow)

    #can
    can_claim_mccc = db.Column(db.DateTime, default=datetime.utcnow)
    can_claim_daily_pia = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    can_claim_daily_tia = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # 👇 new field here
    last_mccc_generation = db.Column(db.DateTime, default=datetime.utcnow)
    last_pinteraction_generation = db.Column(db.DateTime, default=datetime.utcnow)
    last_tinteraction_generation = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    #promt
    prompt_user_to_trade_mccc = db.Column(db.Boolean, default=False)
    mccc_delivered = db.Column(db.Float, default=0)
    fuel_delivered = db.Column(db.Float, default=0)
    gas_delivered = db.Column(db.Float, default=0)
    money_delivered = db.Column(db.Float, default=0.0)
    # Track/Profile interaction metrics
    profile_interactions = db.Column(db.Integer, default=0)
    track_interactions = db.Column(db.Integer, default=0)

    musicchain_balance_mccc = db.Column(db.Float, default=0)
    musicchain_balance_fuel = db.Column(db.Float, default=0)
    musicchain_balance_gas = db.Column(db.Float, default=0)
    
    musicchain_mccc_delivered = db.Column(db.Float, default=0)
    musicchain_fuel_delivered = db.Column(db.Float, default=0)
    musicchain_gas_delivered = db.Column(db.Float, default=0)

    amount_mccc_day = db.Column(db.Float, nullable=False, default=0.0)
    amount_fuel_day = db.Column(db.Float, nullable=False, default=0.0)
    amount_gas_day = db.Column(db.Float, nullable=False, default=0.0)

    amount_mccc_3_days = db.Column(db.Float, nullable=False, default=0.0)
    amount_fuel_3_days = db.Column(db.Float, nullable=False, default=0.0)
    amount_gas_3_days = db.Column(db.Float, nullable=False, default=0.0)

    amount_mccc_total = db.Column(db.Float, nullable=False, default=0.0)
    amount_fuel_total = db.Column(db.Float, nullable=False, default=0.0)
    amount_gas_total = db.Column(db.Float, nullable=False, default=0.0)

    count_one_day = db.Column(db.Integer, default=0)
    count_three_days = db.Column(db.Integer, default=0)
    count_total = db.Column(db.Integer, default=0)
    claimed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    claimed_at_two = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    last_3day_generation = db.Column(db.DateTime, default=None)

    #iThree-Guard
    is_admin = db.Column(db.Boolean, default=False)

    # # boosts = db.relationship('UserBoost', back_populates='user', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # likes = db.relationship('UserLike', back_populates='user', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # user_comments = db.relationship('UserComments', back_populates='user', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # listening_tracks = db.relationship('blockchain_models.UserListening', back_populates="user", overlaps="listenings_given", cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # listened_tracks = db.relationship('UserListened', back_populates="user", overlaps="listenings_given,user_listened_tracks", cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # listenings_given = db.relationship('blockchain_models.UserListening', back_populates="user", overlaps="listening_tracks", cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled

    # liked_tracks = db.relationship('Track', secondary='user_likes', back_populates='likers')  # Temporarily disabled
    # downloads = db.relationship('Track', secondary=user_downloads_table, backref=db.backref('user_reference', lazy='dynamic'))  # Temporarily disabled

    # following_users = db.relationship('TrackFollower', foreign_keys='TrackFollower.follower_id', back_populates='follower_user', overlaps="followed_users,track_followers,tracks_following", cascade='all, delete-orphan')  # Temporarily disabled
    # followed_users = db.relationship('TrackFollower', foreign_keys='TrackFollower.followed_id', back_populates='followed_user', overlaps="following_users,track_followers,tracks_followed", cascade='all, delete-orphan')  # Temporarily disabled
    # # profile_followed_users = db.relationship('UserFollower', back_populates='followed_user', foreign_keys='UserFollower.profile_followed_id', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # profile_following_users = db.relationship('UserFollower', back_populates='follower_user', foreign_keys='UserFollower.profile_follower_id', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # followed_tracks = db.relationship('TrackFollowing', foreign_keys='TrackFollowing.follower_id', back_populates='follower_user', overlaps="following_users")  # Temporarily disabled
    # following_tracks = db.relationship('TrackFollowing', foreign_keys='TrackFollowing.following_id', back_populates='following_user', overlaps="followed_users")  # Temporarily disabled
    # followed_by_tracks = db.relationship('TrackFollowing', foreign_keys='TrackFollowing.followed_id', back_populates='followed_user', overlaps="followed_users")  # Temporarily disabled

    # membership relationship temporarily removed to avoid SQLAlchemy conflicts
    # 🎧 Listenings
    # # listenings_given = db.relationship('blockchain_models.UserListening', back_populates='user')  # Temporarily disabled  # Temporarily disabled
    # Profile Interactions
    # In User model
    # In User# PInteractions (sent and received)
    # PInteractions (sent and received)
    # pinteractions_sent = db.relationship(
    #     "PInteraction",
    #     foreign_keys="PInteraction.user_id",
    #     back_populates="sender_user",
    #     lazy="dynamic"
    # )  # Temporarily disabled

    # pinteractions_received = db.relationship(
    #     "PInteraction",
    #     foreign_keys="PInteraction.target_user_id",
    #     back_populates="receiver_user",
    #     lazy="dynamic"
    # )  # Temporarily disabled
    # TInteractions (sent and received)
    # tinteractions_sent = db.relationship(
    #     "TInteraction",
    #     foreign_keys="TInteraction.user_id",
    #     back_populates="sender_user",
    #     lazy="dynamic"
    # )  # Temporarily disabled

    # tinteractions_received = db.relationship(
    #     "TInteraction",
    #     foreign_keys="TInteraction.track_owner_id",
    #     back_populates="receiver_user",
    #     lazy="dynamic"
    # )  # Temporarily disabled

    @property
    def aia_points(self):
        return self.ad_interaction_points

    @aia_points.setter
    def aia_points(self, value):
        self.ad_interaction_points = value

    @property
    def creator_aia_points(self):
        return self.ad_creator_interaction_points

    @creator_aia_points.setter
    def creator_aia_points(self, value):
        self.ad_creator_interaction_points = value

    # tracks relationship will be defined after Track class is defined

     # Relationship to Shop Purchases
    # shop_purchases = db.relationship('ShopPurchase', back_populates='user', lazy=True)  # Temporarily disabled

    # Relationship to Generations
    # generations = db.relationship('Generation', back_populates='user', lazy=True)  # Temporarily disabled

    # Relationships to Trades (as sender and receiver)
    # sent_trades = db.relationship('Trade', foreign_keys='Trade.from_user_id', back_populates='from_user', lazy=True)  # Temporarily disabled
    # received_trades = db.relationship('Trade', foreign_keys='Trade.to_user_id', back_populates='to_user', lazy=True)  # Temporarily disabled

    # coin_purchases = db.relationship('CoinPurchase', back_populates='user', lazy=True)  # Temporarily disabled

    # musicchain_logs = db.relationship('MusicChainLog', back_populates='user', lazy=True, cascade='all, delete-orphan')  # Temporarily commented out
    
    # Account deletion tracking fields
    is_deleted = db.Column(db.Boolean, default=False)
    deleted_at = db.Column(db.DateTime, nullable=True)
    deleted_by_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True)
    deletion_info = db.Column(JSON, nullable=True)  # Store original info for reference
    
    # Email verification fields
    email_verified = db.Column(db.Boolean, default=False)
    verification_token = db.Column(db.String(256), nullable=True)
    verification_sent_at = db.Column(db.DateTime, nullable=True)
    
    # Session management fields
    session_token = db.Column(db.String(255), nullable=True)
    remember_token = db.Column(db.String(255), nullable=True)
    
    # --- required by flask-login ---
    def get_id(self):
        from flask import current_app, has_app_context
        from musicchain.security.session_security import format_session_user_id

        require_versioned = bool(
            has_app_context() and current_app.config.get("SESSION_VERSION_AUTH", False)
        )
        return format_session_user_id(self, require_versioned=require_versioned)

    def enable_2fa(self):
        if not self.twofa_secret:
            self.twofa_secret = pyotp.random_base32()
        self.twofa_enabled = True
        db.session.commit()

    def disable_2fa(self):
        self.twofa_enabled = False
        db.session.commit()

    def get_totp_uri(self):
        return pyotp.totp.TOTP(self.twofa_secret).provisioning_uri(
            name=self.email, issuer_name="MusicChain"
        )

    def verify_otp(self, otp_code, require_enabled: bool = True):
        if require_enabled and not self.twofa_enabled:
            return True  # no OTP required if disabled
        if not self.twofa_secret:
            return False
        totp = pyotp.TOTP(self.twofa_secret)
        return bool(totp.verify(str(otp_code or "").strip(), valid_window=1))

    def set_password(self, password):
        hashed = bcrypt.generate_password_hash(password)
        if isinstance(hashed, (bytes, bytearray)):
            hashed = hashed.decode("utf-8")
        self.password_hash = hashed

    def check_password(self, password):
        if not self.password_hash:
            return False
        pw_hash = self.password_hash
        pw_bytes = pw_hash.encode("utf-8") if isinstance(pw_hash, str) else pw_hash
        pwd_bytes = password.encode("utf-8") if isinstance(password, str) else password
        try:
            return bcrypt.check_password_hash(pw_bytes, pwd_bytes)
        except ValueError:
            hash_text = pw_hash if isinstance(pw_hash, str) else pw_bytes.decode("utf-8", "ignore")
            pwd_text = password if isinstance(password, str) else pwd_bytes.decode("utf-8", "ignore")
            try:
                return werkzeug_check_password_hash(hash_text, pwd_text)
            except ValueError:
                return False

    def get_last_generation_transactions(self):
        return (
            TransactionModel.query
            .filter_by(user_id=self.id, tx_type='generation')
            .order_by(desc(TransactionModel.timestamp))
            .limit(10)
            .all()
        )

    def get_tier_multipliers(self):
        multipliers = {
            "Iron":     (1.0, 1.0, 1.0, 1.0, 1.0),
            "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
            "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
            "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
            "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
            "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
            "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
            "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
            "Pearl":    (6.1, 6.5, 6.5, 6.3, 25.0),
        }
        tier_name = self.badge.replace("-User", "")
        return multipliers.get(tier_name, (1.0, 1.0, 1.0, 1.0, 1.0))

    @property
    def total_listening_time(self):
        """Backward compatibility alias for total given playtime."""
        return self.user_total_given_playtime or 0

    @property
    def total_received_playtime(self):
        """Total received playtime."""
        return self.user_total_received_playtime or 0
      
    @property
    def fairplay_ratio(self):
        """Measures balance between given and received playtime."""
        given = self.user_total_given_playtime or 0
        received = self.user_total_received_playtime or 0

        # Avoid division by zero
        if received == 0 and given == 0:
            return 1.0  # perfectly balanced (no data yet)
        if received == 0:
            return 0.0  # only taking, no giving

        ratio = given / received
        return min(round(ratio, 3), 5.0)  # cap at 5.0 for sanity

    @property
    def total_playtime_combined(self):
        """Sum of received + given playtime in seconds."""
        return (self.user_total_given_playtime or 0) + (self.user_total_received_playtime or 0)


    VALID_TIERS = {'Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir'}

    TIER_MULTIPLIERS = {
        "Iron":     (1.0, 1.0, 1.0, 1.0, 1.0),
        "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
        "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
        "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
        "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
        "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
        "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
        "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
    }

    TIER_ORDER = {
        "Iron-User": 1,
        "Bronze-User": 2,
        "Silver-User": 3,
        "Gold-User": 4,
        "Platinum-User": 5,
        "Emerald-User": 6,
        "Diamond-User": 7,
        "Saphir-User": 8
    }

    def calculate_interaction_rewards(pia_count, tia_count):
        total_interactions = pia_count + tia_count
        total_value = total_interactions * INTERACTION_VALUE

        burned = total_value * BURN_RATE
        remaining_value = total_value - burned

        return {
            "burned": round(burned, 6),
            "active_sender": {
                "fuel": round(remaining_value * FUEL_SHARE_ACTIVE, 6),
                "gas": round(remaining_value * GAS_SHARE_ACTIVE, 6),
            },
            "passive_receiver": {
                "gas": round(remaining_value * GAS_SHARE_PASSIVE, 6),
                "fuel": round(remaining_value * FUEL_SHARE_PASSIVE, 6),
            }
        }

    @property
    def badge_icon(self):
        if not self.badge:
            return None
        return self.badge.icon  # assuming single badge object

    def apply_holding_stacks(self, base=None):
        """Calculate McCC regen including tier bonuses and dynamic holding stacks."""
        base = base if base is not None else self.base_mccc_regen
        
        tier_data = {
            "Iron": (0.0, 0.1000),
            "Bronze": (0.2, 0.1200),
            "Silver": (0.3, 0.1300),
            "Gold": (0.5, 0.1500),
            "Platinum": (0.7, 0.1700),
            "Emerald": (1.0, 0.2000),
            "Diamond": (1.3, 0.2300),
            "Saphir": (1.7, 0.2700),
            "Pearl": (2.1, 0.3000),
        }

        # Use user badge instead of membership tier
        bonus_percent, base_stack_multiplier = tier_data.get(self.badge or "Iron", (0, 0.0))
        boosted_base = base * (1 + bonus_percent)

        stacks = int(self.mccc_balance // 80)
        if stacks <= 0:
            return boosted_base

        stack_multiplier = sum(base_stack_multiplier + 0.0003 * i for i in range(stacks))
        total_multiplier = 1 + stack_multiplier

        return boosted_base * total_multiplier
            
    def transfer_freebies(self):
        """Transfer free interaction and resource bonuses to user balances."""
        try:
            db.session.refresh(self, with_for_update=True)
        except Exception:
            pass
        changes_made = False
        freebie_transfers = {}

        def _flash_success(msg: str) -> None:
            if has_request_context():
                flash(msg, "success")

        def _num_display(val: float):
            return int(val) if float(val).is_integer() else round(float(val), 6)

        free_pia = int(getattr(self, "free_pinteractions", 0) or 0)
        free_tia = int(getattr(self, "free_tinteractions", 0) or 0)
        if free_pia > 0 or free_tia > 0:
            if free_pia > 0:
                self.pinteraction_balance = int(getattr(self, "pinteraction_balance", 0) or 0) + free_pia
                self.free_pinteractions = 0
                freebie_transfers["pinteractions"] = free_pia
            if free_tia > 0:
                self.tinteraction_balance = int(getattr(self, "tinteraction_balance", 0) or 0) + free_tia
                self.free_tinteractions = 0
                freebie_transfers["tinteractions"] = free_tia
            _flash_success(
                f"🎁 {free_pia} Free PInteractions and {free_tia} TInteractions transferred to your balances. 🎁"
            )
            changes_made = True

        free_fuel = float(getattr(self, "free_fuel", 0) or 0)
        if free_fuel > 0:
            self.fuel_balance = float(getattr(self, "fuel_balance", 0) or 0) + free_fuel
            self.free_fuel = 0.0
            fuel_disp = _num_display(free_fuel)
            freebie_transfers["fuel"] = fuel_disp
            _flash_success(f"⛽ {fuel_disp} Free Fuel transferred to your balance! ⛽")
            changes_made = True

        free_gas = float(getattr(self, "free_gas", 0) or 0)
        if free_gas > 0:
            self.gas_balance = float(getattr(self, "gas_balance", 0) or 0) + free_gas
            self.free_gas = 0.0
            gas_disp = _num_display(free_gas)
            freebie_transfers["gas"] = gas_disp
            _flash_success(f"🛢️ {gas_disp} Free Gas transferred to your balance! 🛢️")
            changes_made = True

        free_mccc = float(getattr(self, "free_mccc", 0) or 0)
        if free_mccc > 0:
            self.mccc_balance = float(getattr(self, "mccc_balance", 0) or 0) + free_mccc
            self.free_mccc = 0.0
            freebie_transfers["mccc"] = free_mccc
            _flash_success(f"🎉 {_num_display(free_mccc)} Free McCC's transferred to your balance! 🎉")
            changes_made = True

        if changes_made:
            if getattr(self, "freebie_claimed_at", None) is None:
                self.freebie_claimed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            try:
                from musicchain.users.economic_node import promote_to_active_node

                promote_to_active_node(self, reason="freebie_claim")
            except Exception:
                pass
            db.session.commit()

            # Create ActionBlock for freebie transfer
            try:
                from action_block_factory import create_freebie_transfer
                action_block = create_freebie_transfer(self.id, freebie_transfers)
                db.session.add(action_block)
                db.session.commit()
            except Exception as e:
                print(f"⚠️ Error creating freebie transfer ActionBlock: {e}")
                # Still commit the balance changes even if ActionBlock creation fails

        return changes_made

    def reduce_tinteraction_balance(self, amount: int):
        """Reduces the tinteraction_balance if enough balance is available."""
        if self.tinteraction_balance >= amount:
            self.tinteraction_balance -= amount
            db.session.commit()  # Commit the change to the database
            return True
        else:
            return False  # Not enough balance to reduce

    def reduce_pinteraction_balance(self, amount: int):
        """Reduces the pinteraction_balance if enough balance is available."""
        if self.pinteraction_balance >= amount:
            self.pinteraction_balance -= amount
            db.session.commit()  # Commit the change to the database
            return True
        else:
            return False  # Not enough balance to reduce

    def apply_generation(self, apply_gen_bonus=False):
        """Apply Daily Reward and optional GEN bonus based on user's tier."""
        if not self.badge:
            print(f"🚫 No badge found for User ID {self.id}. Cannot claim daily rewards.")
            return

        # Define tier-based multipliers
        multipliers = {
            "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
            "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
            "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
            "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
            "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
            "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
            "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
            "Pearl":    (6.1, 6.5, 6.5, 6.3, 25.0),
        }

        badge = user_tier.badge
        if badge not in multipliers:
            return

        mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = multipliers[tier]

        # Apply daily generation
        mccc_daily = DAILY_McCC_AMOUNT * mccc_mult
        pia_daily = DAILY_PIA_AMOUNT * pia_mult
        tia_daily = DAILY_TIA_AMOUNT * tia_mult
        fuel_daily = DAILY_FUEL_AMOUNT * fuel_mult
        gas_daily = DAILY_GAS_AMOUNT * gas_mult

        self.generated_mccc += mccc_daily
        self.generated_pinteractions += pia_daily
        self.generated_tinteractions += tia_daily
        self.generated_fuel += fuel_daily
        self.generated_gas += gas_daily

        # Apply GEN bonus if applicable
        if apply_gen_bonus:
            self.generated_mccc += McCC_PER_GEN * mccc_mult
            self.generated_pinteractions += PINTERACTIONS_PER_GEN * pia_mult
            self.generated_tinteractions += TINTERACTIONS_PER_GEN * tia_mult
            self.generated_fuel += FUEL_PER_GEN * fuel_mult
            self.generated_gas += GAS_PER_GEN * gas_mult

        # Logging
        print(f"[MusicChain Generation] {tier} Tier - User ID {self.id}")
        print(f"  ➔ Daily McCC: +{round(mccc_daily, 4)}")
        print(f"  ➔ Daily PIAs: +{round(pia_daily, 4)}")
        print(f"  ➔ Daily TIAs: +{round(tia_daily, 4)}")
        print(f"  ➔ Daily Fuel: +{round(fuel_daily, 4)}")
        print(f"  ➔ Daily Gas: +{round(gas_daily, 4)}")
        if apply_gen_bonus:
            print(f"  ➔ GEN McCC: +{round(McCC_PER_GEN * mccc_mult, 4)}")
            print(f"  ➔ GEN PIAs: +{round(PINTERACTIONS_PER_GEN * pia_mult, 4)}")
            print(f"  ➔ GEN TIAs: +{round(TINTERACTIONS_PER_GEN * tia_mult, 4)}")
            print(f"  ➔ GEN Fuel: +{round(FUEL_PER_GEN * fuel_mult, 4)}")
            print(f"  ➔ GEN Gas: +{round(GAS_PER_GEN * gas_mult, 4)}")
        print("-------------------------------------------")

        db.session.commit()

    # Validation logic for MCCC
    @validates('amount_mccc_day', 'amount_mccc_3_days')
    def calculate_total(self, key, value):
        if key in ('amount_mccc_day', 'amount_mccc_3_days'):
            self.amount_mccc_total = self.amount_mccc_day + self.amount_mccc_3_days
        return value
    def calculate_total_uploads(user_id):
        return db.session.query(Track).filter_by(user_id=user_id).count()

    # TIER REQUIREMENTS
TIER_REQUIREMENTS = {
    "Iron": [
        {"uploads": 0, "interactions": 0, "playtime": 0, "mccc": 0, "fuel": 0, "gas": 0, "money": 0}
    ],
    "Bronze": [
        {"uploads": 3, "interactions": 301, "playtime": 259200, "mccc": 0.0, "fuel": 1, "gas": 1, "money": 0},   # 3 days
        {"uploads": 5, "interactions": 103, "playtime": 259200, "mccc": 0.0, "fuel": 0, "gas": 0, "money": 0},
        {"uploads": 0, "interactions": 413, "playtime": 259200, "mccc": 0.0, "fuel": 0, "gas": 0, "money": 0}
    ],
    "Silver": [
        {"uploads": 7, "interactions": 800, "playtime": 864000, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0},   # 10 days (3d + 7d)
        {"uploads": 9, "interactions": 600, "playtime": 864000, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0},
        {"uploads": 0, "interactions": 913, "playtime": 864000, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0}
    ],
    "Gold": [
        {"uploads": 15, "interactions": 1800, "playtime": 2073600, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0}, # 24 days (10d + 14d)
        {"uploads": 18, "interactions": 1500, "playtime": 2073600, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0},
        {"uploads": 0, "interactions": 2013, "playtime": 2073600, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0}
    ],
    "Platinum": [
        {"uploads": 31, "interactions": 3700, "playtime": 4665600, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5}, # 54 days (24d + 30d)
        {"uploads": 35, "interactions": 3300, "playtime": 4665600, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5},
        {"uploads": 0, "interactions": 4031, "playtime": 4665600, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5}
    ],
    "Emerald": [
        {"uploads": 66, "interactions": 7800, "playtime": 9849600, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7}, # 114 days (54d + 60d)
        {"uploads": 71, "interactions": 7300, "playtime": 9849600, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7},
        {"uploads": 0, "interactions": 8113, "playtime": 9849600, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7}
    ],
    "Diamond": [
        {"uploads": 103, "interactions": 16000, "playtime": 20217600, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10}, # 234 days (114d + 120d)
        {"uploads": 109, "interactions": 15300, "playtime": 20217600, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10},
        {"uploads": 0, "interactions": 16431, "playtime": 20217600, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10}
    ],
    "Saphir": [
        {"uploads": 152, "interactions": 33100, "playtime": 35769600, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13}, # 414 days (234d + 180d)
        {"uploads": 159, "interactions": 32400, "playtime": 35769600, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13},
        {"uploads": 0, "interactions": 33531, "playtime": 35769600, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13}
    ],
    "Pearl": [
        {"uploads": 210, "interactions": 50400, "playtime": 67353193, "mccc": 33.13, "fuel": 16, "gas": 16, "money": 31},  # 779d 13h 13m 13s (414d + 365d 13h 13m 13s)
        {"uploads": 220, "interactions": 47600, "playtime": 67353193, "mccc": 33.13, "fuel": 16, "gas": 16, "money": 31},
        {"uploads": 0,   "interactions": 51531, "playtime": 67353193, "mccc": 33.13, "fuel": 16, "gas": 16, "money": 31}
    ]
}

# Example tier upload limits
UPLOAD_LIMITS = {
    "iron": 5,
    "bronze": 9,
    "silver": 18,
    "gold": 35,
    "platinum": 71,
    "emerald": 109,
    "Diamond": 159,
    "Saphir": 231,
    "pearl": 320,
}

TIER_UPLOAD_RULES = {
    "Iron": {"fuel_cost": 0.50, "gas_gain": 2.25, "pinteraction_balance": -3, "tinteraction_balance": -3},
    "Bronze": {"fuel_cost": 0.75, "gas_gain": 3.375, "pinteraction_balance": -4, "tinteraction_balance": -4},
    "Silver": {"fuel_cost": 1.05, "gas_gain": 4.725, "pinteraction_balance": -5, "tinteraction_balance": -5},
    "Gold": {"fuel_cost": 1.40, "gas_gain": 6.30, "pinteraction_balance": -6, "tinteraction_balance": -6},
    "Platinum": {"fuel_cost": 1.80, "gas_gain": 8.10, "pinteraction_balance": -7, "tinteraction_balance": -7},
    "Emerald": {"fuel_cost": 2.25, "gas_gain": 10.125, "pinteraction_balance": -8, "tinteraction_balance": -8},
    "Diamond": {"fuel_cost": 2.75, "gas_gain": 12.375, "pinteraction_balance": -9, "tinteraction_balance": -9},
    "Saphir": {"fuel_cost": 3.30, "gas_gain": 14.85, "pinteraction_balance": -10, "tinteraction_balance": -10},
    "Pearl": {"fuel_cost": 3.90, "gas_gain": 18.75, "pinteraction_balance": -11, "tinteraction_balance": -11}
}

# ORDER OF TIERS
TIER_ORDER = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"]

TIER_ICONS = {
    "Iron": "🛠️",
    "Bronze": "🥉",
    "Silver": "🥈",
    "Gold": "🥇",
    "Platinum": "🔹",
    "Emerald": "💚",
    "Diamond": "💎",
    "Saphir": "♦️",
    "Pearl": "🦪"
}

def _tier_name_for_membership(badge):
    if not badge:
        return "Iron"
    raw = str(badge).strip().replace("-User", "")
    name = raw.replace("tier_", "").replace("_tier", "").title()
    return name if name in TIER_ORDER else "Iron"


def update_user_tier(user, costs=None):
    tier = _tier_name_for_membership(user.badge)
    current_index = TIER_ORDER.index(tier) if tier in TIER_ORDER else 0
    if current_index + 1 < len(TIER_ORDER):
        new_tier = TIER_ORDER[current_index + 1]
        user.badge = new_tier
        if hasattr(user, "tier"):
            user.tier = new_tier
        from routes.tier.tier_functions import set_membership_flags, record_tier_upgrade
        set_membership_flags(user, new_tier)
        record_tier_upgrade(user, new_tier, datetime.now(timezone.utc), previous_tier=tier, costs=costs)


UPGRADE_CONDITION_FIELDS = (
    ("uploads", "uploads", "Uploads"),
    ("interactions", "interactions", "Interactions"),
    ("playtime", "playtime", "Playtime"),
    ("mccc", "mccc_delivered", "MCCC delivered"),
    ("fuel", "fuel_delivered", "Fuel delivered"),
    ("gas", "gas_delivered", "Gas delivered"),
    ("money", "money_delivered", "Money delivered"),
)

UPGRADE_BALANCE_FIELDS = (
    ("mccc", "mccc_balance", "MCCC balance"),
    ("fuel", "fuel_balance", "Fuel balance"),
    ("gas", "gas_balance", "Gas balance"),
    ("money", "money_balance", "Money balance"),
)


def _count_active_uploads(user_id):
    """Active tracks owned by user (Track.user_id, not Artist.id)."""
    try:
        return (
            db.session.query(Track)
            .filter(Track.user_id == user_id, Track.is_deleted == False)
            .count()
        )
    except Exception:
        return 0


def _count_sent_interactions(user_id):
    """Profile + track interactions sent by the user."""
    try:
        profile = db.session.query(PInteraction).filter_by(user_id=user_id).count()
        track = db.session.query(TInteraction).filter_by(user_id=user_id).count()
        return int(profile + track)
    except Exception:
        return 0


def _sum_user_playtime(user_id):
    """Given (UserListening) + received (Track.playtime on owned tracks)."""
    try:
        given = (
            db.session.query(func.sum(UserListening.playtime))
            .filter(UserListening.user_id == user_id)
            .scalar()
            or 0.0
        )
    except Exception:
        given = 0.0
    try:
        received = (
            db.session.query(func.sum(Track.playtime))
            .filter(Track.user_id == user_id, Track.is_deleted == False)
            .scalar()
            or 0.0
        )
    except Exception:
        received = 0.0
    given_f = float(given or 0.0)
    received_f = float(received or 0.0)
    return given_f, received_f, given_f + received_f


def collect_membership_stats(user_id):
    """Live counters for tier upgrade checks (shared by sync + evaluate)."""
    given, received, combined = _sum_user_playtime(user_id)
    return {
        "uploads": _count_active_uploads(user_id),
        "interactions": _count_sent_interactions(user_id),
        "playtime": combined,
        "playtime_given": given,
        "playtime_received": received,
    }


def _get_user_upgrade_stats(user):
    """Collect live stats used for tier upgrade checks."""
    live = collect_membership_stats(user.id)

    try:
        mccc_balance = float(user.mccc_balance or 0)
    except (TypeError, ValueError):
        mccc_balance = float(
            (getattr(user, "free_mccc", 0) or 0)
            + (getattr(user, "generated_mccc", 0) or 0)
            + (getattr(user, "purchased_mccc", 0) or 0)
        )

    return {
        "uploads": int(live["uploads"]),
        "interactions": int(live["interactions"]),
        "playtime": float(live["playtime"] or 0),
        "mccc_delivered": float(user.mccc_delivered or 0),
        "fuel_delivered": float(user.fuel_delivered or 0),
        "gas_delivered": float(user.gas_delivered or 0),
        "money_delivered": float(user.money_delivered or 0),
        "mccc_balance": mccc_balance,
        "fuel_balance": float(user.fuel_balance or 0),
        "gas_balance": float(user.gas_balance or 0),
        "money_balance": float(user.money_balance or 0),
    }


def _evaluate_upgrade_requirement(current, required, base_required=None):
    required_val = float(required or 0)
    current_val = float(current or 0)
    if required_val <= 0:
        return {
            "required": required_val,
            "current": current_val,
            "met": True,
            "skipped": True,
        }
    result = {
        "required": required_val,
        "current": current_val,
        "met": current_val >= required_val,
        "skipped": False,
    }
    if base_required is not None and float(base_required) != required_val:
        result["base_required"] = float(base_required)
        result["remaining"] = max(0, required_val - current_val)
    return result


def _upload_weighted_paths(tier_paths):
    """Upload-based paths sorted ascending (excludes interaction-only path 3)."""
    return sorted(
        (p for p in tier_paths if int(p.get("uploads", 0) or 0) > 0),
        key=lambda p: int(p.get("uploads", 0) or 0),
    )


def _effective_interaction_requirement(path, tier_paths, user_uploads):
    """
    Scale interaction requirement down when the user exceeds a path's upload minimum.

    Excess uploads credit toward the next upload-heavy path (linear interpolation).
    Example Bronze path 1 (3 uploads / 301 ix): at 5 uploads the effective target is 103.
    """
    base_uploads = int(path.get("uploads", 0) or 0)
    base_interactions = int(path.get("interactions", 0) or 0)
    user_uploads = int(user_uploads or 0)

    if base_interactions <= 0 or base_uploads <= 0 or user_uploads <= base_uploads:
        return base_interactions

    upload_paths = _upload_weighted_paths(tier_paths)
    try:
        idx = next(
            i for i, candidate in enumerate(upload_paths)
            if int(candidate.get("uploads", 0) or 0) == base_uploads
        )
    except StopIteration:
        return base_interactions

    if idx + 1 >= len(upload_paths):
        return base_interactions

    next_path = upload_paths[idx + 1]
    next_uploads = int(next_path.get("uploads", 0) or 0)
    next_interactions = int(next_path.get("interactions", 0) or 0)

    if user_uploads >= next_uploads:
        return _effective_interaction_requirement(next_path, tier_paths, user_uploads)

    span = next_uploads - base_uploads
    if span <= 0:
        return base_interactions

    excess = user_uploads - base_uploads
    reduction = (base_interactions - next_interactions) * (excess / span)
    return max(next_interactions, int(round(base_interactions - reduction)))


def _pick_recommended_path(tier_paths, stats, path_results):
    """
    Path the user should focus on: highest upload threshold they meet,
    with the lowest effective interaction requirement among those paths.
    """
    user_uploads = int(stats.get("uploads", 0) or 0)
    candidates = []
    for path_def, path_result in zip(tier_paths, path_results):
        req_uploads = int(path_def.get("uploads", 0) or 0)
        if req_uploads > user_uploads:
            continue
        eff_ix = _effective_interaction_requirement(path_def, tier_paths, user_uploads)
        candidates.append((eff_ix, req_uploads, path_result))

    if candidates:
        candidates.sort(key=lambda item: (item[0], -item[1]))
        return candidates[0][2]

    return max(path_results, key=lambda path: path.get("completion", 0)) if path_results else None


def _evaluate_upgrade_path(path, stats, tier_paths=None):
    """Return per-requirement pass/fail for one upgrade path."""
    conditions = []
    path_met = True
    user_uploads = int(stats.get("uploads", 0) or 0)

    for path_key, stat_key, label in UPGRADE_CONDITION_FIELDS:
        required = path.get(path_key, 0)
        base_required = required
        if path_key == "interactions" and tier_paths is not None:
            required = _effective_interaction_requirement(path, tier_paths, user_uploads)
        current = stats[stat_key]
        result = _evaluate_upgrade_requirement(current, required, base_required=base_required)
        result.update({"key": path_key, "label": label, "stat_key": stat_key, "kind": "condition"})
        if not result["skipped"]:
            conditions.append(result)
            if not result["met"]:
                path_met = False

    balance_conditions = []
    balances_met = True
    if path_met:
        for path_key, stat_key, label in UPGRADE_BALANCE_FIELDS:
            required = path.get(path_key, 0)
            current = stats[stat_key]
            result = _evaluate_upgrade_requirement(current, required)
            result.update({"key": path_key, "label": label, "stat_key": stat_key, "kind": "balance"})
            if not result["skipped"]:
                balance_conditions.append(result)
                if not result["met"]:
                    balances_met = False

    all_checks = conditions + balance_conditions
    met_count = sum(1 for item in all_checks if item["met"])
    completion = (met_count / len(all_checks)) if all_checks else 1.0

    return {
        "conditions": conditions,
        "balance_conditions": balance_conditions,
        "path_conditions_met": path_met,
        "balances_met": balances_met if path_met else None,
        "fully_eligible": path_met and balances_met,
        "unmet": [item for item in all_checks if not item["met"]],
        "completion": completion,
    }


def evaluate_normal_membership_upgrade(user, next_tier=None):
    """
    Evaluate tier upgrade eligibility and return per-requirement pass/fail status.
    Each tier offers multiple OR paths; any single fully satisfied path is enough.
    """
    tier = _tier_name_for_membership(user.badge)
    current_index = TIER_ORDER.index(tier) if tier in TIER_ORDER else 0

    if current_index + 1 >= len(TIER_ORDER):
        return {
            "eligible": False,
            "reason": "max_tier",
            "current_tier": tier,
            "next_tier": None,
            "message": "You already have the highest tier.",
            "paths": [],
            "best_path": None,
            "stats": _get_user_upgrade_stats(user),
        }

    if next_tier is None:
        next_tier = TIER_ORDER[current_index + 1]

    if next_tier not in TIER_REQUIREMENTS:
        return {
            "eligible": False,
            "reason": "undefined",
            "current_tier": tier,
            "next_tier": next_tier,
            "message": f"Tier requirements for {next_tier} not defined.",
            "paths": [],
            "best_path": None,
            "stats": _get_user_upgrade_stats(user),
        }

    stats = _get_user_upgrade_stats(user)
    tier_paths = TIER_REQUIREMENTS[next_tier]
    paths = []
    for path_index, path in enumerate(tier_paths):
        path_result = _evaluate_upgrade_path(path, stats, tier_paths=tier_paths)
        path_result["index"] = path_index + 1
        paths.append(path_result)

    recommended_path = _pick_recommended_path(tier_paths, stats, paths)

    eligible_path = next((path for path in paths if path["fully_eligible"]), None)
    if eligible_path:
        return {
            "eligible": True,
            "reason": "ready",
            "current_tier": tier,
            "next_tier": next_tier,
            "message": f"Ready to upgrade to {next_tier}.",
            "paths": paths,
            "best_path": eligible_path,
            "recommended_path": recommended_path,
            "eligible_path": eligible_path,
            "stats": stats,
        }

    blocked_by_balance = [
        path for path in paths
        if path["path_conditions_met"] and path["balances_met"] is False
    ]
    if blocked_by_balance:
        reason = "insufficient_balance"
        message = (
            f"Not enough MusicChain resources (MCCC, Fuel, Gas or Money) "
            f"to upgrade to {next_tier}."
        )
        best_path = blocked_by_balance[0]
    else:
        reason = "requirements"
        message = f"You haven't yet met the requirements to upgrade to {next_tier}."
        best_path = max(paths, key=lambda path: path["completion"]) if paths else None

    return {
        "eligible": False,
        "reason": reason,
        "current_tier": tier,
        "next_tier": next_tier,
        "message": message,
        "paths": paths,
        "best_path": best_path,
        "recommended_path": recommended_path,
        "stats": stats,
    }


def evaluate_membership_upgrade(user, next_tier=None):
    """Require a normal membership path and the current stage's XP."""
    from musicchain.economics.ithree_engine import build_membership_progress_preview
    from musicchain.economics.membership_xp import apply_membership_xp_requirement

    evaluation = evaluate_normal_membership_upgrade(user, next_tier)
    progress = build_membership_progress_preview(
        db.session, user, datetime.now(timezone.utc), evaluation=evaluation,
    )
    return apply_membership_xp_requirement(evaluation, progress)


def attempt_membership_upgrade(user):
    tier = _tier_name_for_membership(user.badge)
    with db.session.no_autoflush:
        db.session.refresh(user, with_for_update=True)
    if _tier_name_for_membership(user.badge) != tier:
        return "Your membership tier has changed. Review your current stage before upgrading."
    evaluation = evaluate_membership_upgrade(user)

    if evaluation["reason"] == "max_tier":
        return evaluation["message"]
    if evaluation["reason"] == "undefined":
        return evaluation["message"]
    if not evaluation["eligible"]:
        return evaluation["message"]

    previous_tier = tier
    next_tier = evaluation["next_tier"]
    eligible_path = evaluation["eligible_path"]
    path = TIER_REQUIREMENTS[next_tier][eligible_path["index"] - 1]

    stats = evaluation["stats"]
    user.mccc_balance = stats["mccc_balance"] - path["mccc"]
    user.fuel_balance = stats["fuel_balance"] - path["fuel"]
    user.gas_balance = stats["gas_balance"] - path["gas"]
    user.money_balance = stats["money_balance"] - path["money"]

    deliver_resources(user, path["mccc"], path["fuel"], path["gas"], path["money"], commit=False)
    update_user_tier(user, costs={
        "mccc": path["mccc"],
        "fuel": path["fuel"],
        "gas": path["gas"],
        "money": path["money"],
    })
    new_tier = _tier_name_for_membership(user.badge)
    # Persist the balance movement, membership change and transition snapshot together.
    db.session.commit()
    try:
        from routes.helpers.creator_alerts import notify_followers_membership_upgraded

        notify_followers_membership_upgraded(
            user,
            previous_tier=previous_tier,
            new_tier=new_tier,
        )
    except Exception:
        pass
    return f"🎉 Upgrade successful! You are now in the {user.badge} tier."

def deliver_resources(user, mccc, fuel, gas, money, commit=True):
    user.mccc_delivered = (user.mccc_delivered or 0) + mccc
    user.fuel_delivered = (user.fuel_delivered or 0) + fuel
    user.gas_delivered = (user.gas_delivered or 0) + gas
    user.money_delivered = (user.money_delivered or 0) + money
    if commit:
        db.session.commit()

def get_remaining_uploads(user):
    """Remaining track uploads including purchased Batch Upload Pass credits."""
    badge = str(getattr(user, 'badge', None) or 'iron').strip().lower()
    max_uploads = UPLOAD_LIMITS.get(badge, 5)
    try:
        from economics.entitlements import upload_quota_snapshot

        return upload_quota_snapshot(user, session=db.session)["remaining"]
    except Exception:
        # Keep legacy callers working when the economics tables are unavailable.
        pass
    try:
        if hasattr(user, 'tracks') and user.tracks is not None:
            current_uploads = len(list(user.tracks))
        else:
            current_uploads = Track.query.filter_by(user_id=user.id, is_deleted=False).count()
    except Exception:
        current_uploads = 0
    return max_uploads - current_uploads

# ---- ITC

# ---- TOTAL McCC Balance
@property
def total_mccc_balance(self):
    # Calculate the sum of the McCC balances for this user
    return self.mccc_balance + self.free_mccc + self.generated_mccc + self.purchased_mccc

# ---- McCC Balance Update ----
def update_mccc_balance(self):
    """Recalculate and update the user's total McCC balance."""
    self._mccc_balance = self.free_mccc + self.generated_mccc + self.purchased_mccc

# ---- McCC Property Getter/Setter ----
@property
def mccc_balance(self):
    """Get total McCC balance (free + generated + purchased)."""
    return self.free_mccc + self.generated_mccc + self.purchased_mccc

@mccc_balance.setter
def mccc_balance(self, value):
    """Set total McCC balance manually."""
    self._mccc_balance = value

# ---- Prompt the user (placeholder) ----
def prompt_user_to_trade_mccc(self):
    """Ask user if they want to trade McCC for iTC (placeholder for UI)."""
    user_response = input("Do you want to trade McCC for iTC? (yes/no): ")  # Placeholder, replace with frontend logic
    return user_response.lower() == 'yes'

# ---- Free McCC Claiming ----
def can_claim_free_mccc(self):
    """Check if user can claim free McCC (daily)."""
    if not self.last_daily_claim_mccc:
        return True
    return (datetime.now(timezone.utc) - self.last_daily_claim_mccc) >= timedelta(days=1)

def claim_free_mccc(self):
    """Claim free McCC based on user's current free_mccc value."""
    if self.can_claim_free_mccc():
        self.free_mccc += self.free_mccc  # Add user's own free_mccc amount
        self.last_daily_claim_mccc = datetime.now(timezone.utc)
        self.update_mccc_balance()
        db.session.commit()
        flash(f"🎁 You claimed {self.free_mccc:.2f} free McCC! 🎁", "success")
        return True
    return False

# ---- Using McCC ----
def use_mccc(self, amount):
    """Use McCC, prioritizing free McCC first, then generated."""
    if amount <= 0:
        return False

    if self.free_mccc >= amount:
        self.free_mccc -= amount
    else:
        remaining = amount - self.free_mccc
        self.free_mccc = 0

        if self.generated_mccc >= remaining:
            self.generated_mccc -= remaining
        else:
            return False  # Not enough McCC

    self.update_mccc_balance()
    db.session.commit()
    return True

# ---- Utility Methods ----
def has_boosted_track(self, track_id):
    return db.session.query(UserBoost).filter_by(user_id=self.id, track_id=track_id).first() is not None

@property
def is_creator(self):
    """Check if user is a creator (has uploaded tracks)"""
    from . import Track  # Import here to avoid circular imports
    return db.session.query(Track).filter_by(user_id=self.id, is_deleted=False).count() > 0

def get_id(self):
    return self.id

def __repr__(self):
    return f'<User {self.username}>'

def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.free_interactions = kwargs.get('free_interactions', 130)
    self.purchased_interactions = kwargs.get('purchased_interactions', 0)
    self.generated_interactions = kwargs.get('generated_interactions', 0)
    self.interaction_balance = (
        self.free_interactions + self.purchased_interactions + self.generated_interactions
    )
    self.mccc_balance = kwargs.get('mccc_balance', 31.0)
   
def __repr__(self):
    return f'<User {self.username}>'

def get_id(self):
    return self.id

def has_boosted_track(self, track_id):
    return db.session.query(UserBoost).filter_by(user_id=self.id, track_id=track_id).first() is not None

def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.free_interactions = kwargs.get('free_interactions', 130)
    self.purchased_interactions = kwargs.get('purchased_interactions', 0)
    self.generated_interactions = kwargs.get('generated_interactions', 0)
    
    # Correct way to access variables + fix typo
    self.interaction_balance = (
        self.free_interactions + self.purchased_interactions + self.generated_interactions
    )

    self.mccc_balance = kwargs.get('mccc_balance', 31.0)

# Define the relationship to liked_tracks
    # liked_tracks = db.relationship('Track', secondary='liked_tracks_table', back_populates='likers')  # Temporarily disabled

class UserSession(db.Model):
    __tablename__ = 'user_sessions'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    session_id = db.Column(db.String(128), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_active = db.Column(db.DateTime, default=datetime.utcnow)
    active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime, nullable=True)
    
    # # user = db.relationship('User', backref=db.backref('sessions', lazy='dynamic', cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

    def touch(self):
        """Update last active timestamp to keep session alive"""
        self.last_active = datetime.utcnow()
        db.session.commit()

    def expire(self, timeout_minutes=30):
        """Mark session as inactive if timeout passed"""
        if self.last_active + timedelta(minutes=timeout_minutes) < datetime.utcnow():
            self.active = False
            db.session.commit()

class Resource(db.Model):
    __tablename__ = 'resource'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True)
    
    # Resource type (MCCC, Fuel, Gas)
    resource_type = db.Column(db.String(16), nullable=False)
    
    # Balances and flow
    balance = db.Column(db.Float, default=0.0)
    total_generated = db.Column(db.Float, default=0.0)
    total_spent = db.Column(db.Float, default=0.0)

    # Optional metadata
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    # # user = db.relationship('User', backref=db.backref('resources', lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

class ResourceSnapshot(db.Model):
    __tablename__ = 'resource_snapshot'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    date = db.Column(db.Date, index=True)
    resource_type = db.Column(db.String(16), nullable=False)
    total_balance = db.Column(db.Float, default=0.0)
    total_generated = db.Column(db.Float, default=0.0)
    total_spent = db.Column(db.Float, default=0.0)

class ScoreBoardHistory(db.Model):
    __tablename__ = 'scoreboard_history_new'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger, primary_key=True)
    date = db.Column(db.Date, unique=True, nullable=False)

    # Activity
    logins = db.Column(db.Integer, default=0)
    interactions = db.Column(db.Integer, default=0)
    tracks = db.Column(db.Integer, default=0)
    trades = db.Column(db.Integer, default=0)
    claims = db.Column(db.Integer, default=0)
    listens = db.Column(db.Integer, default=0)
    session_listens = db.Column(db.Integer, default=0)
    live_sessions = db.Column(db.Integer, default=0)
    live_interactions = db.Column(db.Integer, default=0)
    live_watchers = db.Column(db.Integer, default=0)
    tia_count = db.Column(db.Integer, default=0)  # Track Interactions
    shop_purchases = db.Column(db.Integer, default=0)  # Shop purchases
    claims_1day = db.Column(db.Integer, default=0)  # 1-day cash claims
    claims_3day = db.Column(db.Integer, default=0)  # 3-day cash claims

    # Resources
    playtime = db.Column(db.Float, default=0.0)
    playtime_live = db.Column(db.Float, default=0.0)
    session_playtime = db.Column(db.Float, default=0.0)
    fuel = db.Column(db.Float, default=0.0)
    gas = db.Column(db.Float, default=0.0)
    mccc = db.Column(db.Float, default=0.0)
    itc = db.Column(db.Integer, default=0)  # legacy integer snapshot
    itc_total = db.Column(db.Float, default=0.0)  # precise daily ITC delta
    live_points = db.Column(db.Float, default=0.0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class TransactionModel(db.Model):
    __tablename__ = 'transactions'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    from_user = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    to_user = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id', ondelete='SET NULL'), nullable=True)

    amount = db.Column(db.Float, default=0.0)
    tx_type = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    tx_id = db.Column(db.String(64), unique=True)
    data = db.Column(db.Text)
    user_id = db.Column(db.BigInteger, nullable=True)

    block_id = db.Column(db.BigInteger, db.ForeignKey('blocks.id', ondelete='CASCADE'))
    block = db.relationship('BlockModel', back_populates='transactions_rel', lazy=True)

    def __repr__(self):
        return f"<Transaction id={self.id} type={self.tx_type} user={self.user_id}>"

    def to_dict(self):
        try:
            data_parsed = json.loads(self.data) if self.data else {}
        except Exception:
            data_parsed = self.data
        
        # Check if transaction data contains from_user_display for system transactions
        from_user_display = None
        if isinstance(data_parsed, dict):
            from_user_display = data_parsed.get("from_user_display")
        
        return {
            'id': self.id,
            'from_user': from_user_display if from_user_display else self.from_user,
            'to_user': self.to_user,
            'track_id': self.track_id,
            'amount': float(self.amount or 0.0),
            'tx_type': self.tx_type,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'tx_id': self.tx_id,
            'data': data_parsed,
            'block_id': self.block_id,
            'user_id': self.user_id
        }

    def log_to_db(self):
        tx_model = TransactionModel(
            from_user=self.from_user,
            to_user=self.to_user,
            track_id=self.track_id,
            amount=float(self.amount or 0.0),
            tx_type=self.tx_type,
            user_id=self.user_id,
            data=json.dumps(self.data) if isinstance(self.data, dict) else self.data,
            timestamp=self.timestamp or datetime.utcnow(),
            tx_id=self.tx_id,
            block_id=self.block_id
        )
        db.session.add(tx_model)
        db.session.commit()

    # -------------------------------------------------------------------
    # ✅ Genesis block builder (for first chain bootstrap)
    # -------------------------------------------------------------------
    @staticmethod
    def add_genesis_transactions(db_session, system_user_id=None, burn_user_id=None):
        if not system_user_id:
            sys_user = db_session.query(User).filter_by(username="MusicChain").first()
            if not sys_user:
                raise ValueError("System user 'MusicChain' not found; cannot seed genesis transactions")
            system_user_id = sys_user.id
        if not burn_user_id or not db_session.get(User, burn_user_id):
            burn_user = db_session.query(User).filter_by(is_deleted=True).order_by(User.id.asc()).first()
            burn_user_id = burn_user.id if burn_user else system_user_id

        existing_tx = db_session.query(TransactionModel).filter(
            TransactionModel.tx_type.like('%genesis%')
        ).first()
        if existing_tx:
            print('✅ Genesis transactions already exist. Skipping...')
            return

        musicchain = db_session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain()
            db_session.add(musicchain)
            db_session.commit()

        musicchain.musicchain_balance_money = 0.0
        musicchain.musicchain_balance_mccc = 0.0
        musicchain.musicchain_balance_gas = 0.0
        musicchain.musicchain_balance_fuel = 0.0
        musicchain.musicchain_balance_itc = 31.0
        musicchain.last_updated = datetime.utcnow()
        db_session.commit()

        genesis_blocks = [
            {
                'block_index': 0,
                'transactions': [
                    {'from_user': None, 'to_user': system_user_id, 'track_id': 1, 'amount': 31, 'tx_type': 'genesis_reward', 'user_id': system_user_id, 'data': {'note': 'Genesis ITC reward'}},
                    {'from_user': None, 'to_user': system_user_id, 'track_id': None, 'amount': 213, 'tx_type': 'genesis_reward', 'user_id': system_user_id, 'data': {'note': 'Genesis McCC reward'}},
                    {'from_user': system_user_id, 'to_user': burn_user_id, 'track_id': None, 'amount': 103, 'tx_type': 'genesis_cost', 'user_id': system_user_id, 'data': {'note': 'Setup cost: FUEL'}},
                    {'from_user': system_user_id, 'to_user': burn_user_id, 'track_id': None, 'amount': 301, 'tx_type': 'genesis_cost', 'user_id': system_user_id, 'data': {'note': 'Setup cost: GAS'}},
                ],
            },
            {
                'block_index': 1,
                'transactions': [
                    {'from_user': None, 'to_user': system_user_id, 'track_id': None, 'amount': 31, 'tx_type': 'penta_seed_fuel', 'user_id': system_user_id, 'data': {'note': 'Pentablock seed: FUEL'}},
                    {'from_user': None, 'to_user': system_user_id, 'track_id': None, 'amount': 93, 'tx_type': 'penta_seed_gas', 'user_id': system_user_id, 'data': {'note': 'Pentablock seed: GAS'}},
                    {'from_user': None, 'to_user': system_user_id, 'track_id': None, 'amount': 52, 'tx_type': 'penta_seed_mccc', 'user_id': system_user_id, 'data': {'note': 'Pentablock seed: McCC'}},
                ],
            },
            {'block_index': 2, 'transactions': []},
        ]

        balance_delta = {'itc': 0, 'mccc': 0, 'gas': 0, 'fuel': 0, 'money': 0}

        for gb in genesis_blocks:
            block = db_session.query(BlockModel).filter_by(index=gb['block_index']).first()
            if not block:
                block = BlockModel(
                    index=gb['block_index'],
                    timestamp=datetime.utcnow(),
                    previous_hash='0',
                    proof='genesis',
                    hash='0',
                    block_type='genesis',
                    creator_id=None,
                    data="{}"
                )
                db_session.add(block)
                db_session.commit()

            for tx_data in gb['transactions']:
                tx = TransactionModel(
                    from_user=tx_data['from_user'],
                    to_user=tx_data['to_user'],
                    track_id=tx_data['track_id'],
                    amount=float(tx_data['amount']),
                    tx_type=tx_data['tx_type'],
                    user_id=tx_data['user_id'],
                    data=json.dumps(tx_data.get('data', {})),
                    timestamp=datetime.utcnow(),
                    tx_id=f"genesis-{block.index}-{tx_data['tx_type']}",
                    block_id=block.id
                )
                db_session.add(tx)

                if tx.tx_type == 'genesis_reward':
                    if tx_data['amount'] == 31 and tx_data['track_id'] == 1:
                        balance_delta['itc'] += tx.amount
                    elif tx_data['amount'] == 213:
                        balance_delta['mccc'] += tx.amount
                elif tx.tx_type == 'genesis_cost':
                    if tx_data['amount'] == 103:
                        balance_delta['fuel'] -= tx.amount
                    elif tx_data['amount'] == 301:
                        balance_delta['gas'] -= tx.amount
                elif tx.tx_type.startswith('penta_seed'):
                    if 'fuel' in tx.tx_type:
                        balance_delta['fuel'] += tx.amount
                    elif 'gas' in tx.tx_type:
                        balance_delta['gas'] += tx.amount
                    elif 'mccc' in tx.tx_type:
                        balance_delta['mccc'] += tx.amount

            db_session.commit()

        musicchain.musicchain_balance_itc = float(musicchain.musicchain_balance_itc or 0.0) + float(balance_delta['itc'] or 0.0)
        musicchain.musicchain_balance_mccc = float(musicchain.musicchain_balance_mccc or 0.0) + float(balance_delta['mccc'] or 0.0)
        musicchain.musicchain_balance_gas = float(musicchain.musicchain_balance_gas or 0.0) + float(balance_delta['gas'] or 0.0)
        musicchain.musicchain_balance_fuel = float(musicchain.musicchain_balance_fuel or 0.0) + float(balance_delta['fuel'] or 0.0)
        musicchain.last_updated = datetime.utcnow()
        db_session.commit()

class BlockModel(db.Model):
    __tablename__ = 'blocks'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, unique=True, autoincrement=True)
    index = db.Column('index', db.Integer, nullable=False, unique=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    data = db.Column(db.Text)  # safer than JSON
    previous_hash = db.Column(db.String(64))
    proof = db.Column(db.String(128))
    hash = db.Column(db.String(128))
    nonce = db.Column(db.Integer, default=0)

    block_type = db.Column(db.String(50))
    pentablock_type = db.Column(db.String(50))

    is_mined = db.Column(db.Boolean, default=False)
    is_pentablock = db.Column(db.Boolean, default=False)
    miner_address = db.Column(db.String(255))
    sub_blocks = db.Column(db.Text)

    session_id = db.Column(db.String(64))
    committed_playtime = db.Column(db.Float, default=0.0)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id', ondelete='SET NULL'))
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'))
    playtime_contributed = db.Column(db.Float, default=0.0)
    playtime_rounded = db.Column(db.Integer)

    is_phantom = db.Column(db.Boolean, default=False)
    repaired = db.Column(db.Boolean, default=False)

    creator_id = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'))

    # --- Relationships ---
    # # creator = db.relationship('User', foreign_keys=[creator_id], backref='created_blocks')  # Temporarily disabled  # Temporarily disabled
    # # listener = db.relationship('User', foreign_keys=[user_id], backref='listened_blocks')  # Temporarily disabled  # Temporarily disabled

    transactions_rel = db.relationship(
        'TransactionModel',
        back_populates='block',
        order_by='TransactionModel.id',
        cascade='all, delete-orphan',
        lazy='dynamic'
    )
    #     lazy='joined'  # ← this forces loading immediately
    # )  # Temporarily disabled due to mapper conflicts

    # subblocks = db.relationship(
    #     'I3SubBlock',
    #     back_populates='pentablock',
    #     cascade='all, delete-orphan'
    # )  # Temporarily disabled

    def __repr__(self):
        return f"<BlockModel index={self.index} hash={self.hash[:8]}...>"

    def to_dict(self):
        # Get transactions explicitly since relationship is disabled
        transactions = TransactionModel.query.filter_by(block_id=self.id).all()
        return {
            'id': self.id,
            'index': self.index,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'transactions': [tx.to_dict() for tx in transactions],
            'previous_hash': self.previous_hash,
            'nonce': self.nonce,
            'hash': self.hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'pentablock_type': self.pentablock_type,
            'is_pentablock': self.is_pentablock,
            'track_id': self.track_id,
            'user_id': self.user_id,
            'playtime_contributed': self.playtime_contributed
        }

    @staticmethod
    def safe_get_with_tx(block_id, session):
        """
        Fetch a block and ensure transactions are loaded and session-bound.
        """
        block = session.query(BlockModel).filter_by(id=block_id).first()
        if not block:
            return None
        # preload transactions explicitly since relationship is disabled
        _ = TransactionModel.query.filter_by(block_id=block_id).all()
        return block

    def ensure_session_bound(self, session):
        """
        Ensure this block is attached to the given session.
        """
        if object_session(self) is None:
            refreshed = session.query(BlockModel).filter_by(id=self.id).first()
            if refreshed:
                return refreshed
        return self

class BlockchainTransaction:
    __tablename__ = 'blockchain_transaction'
    id = db.Column(db.Integer, primary_key=True)
    from_user = db.Column(db.String(255))
    to_user = db.Column(db.String(255))
    amount = db.Column(db.Float)
    tx_type = db.Column(db.String(64))
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    data = db.Column(db.JSON)
    
    def __init__(self, from_user=None, to_user=None, track_id=None, amount=0, tx_type=None, user_id=None, data=None, timestamp=None, **kwargs):
        self.from_user = from_user or kwargs.get('from_user')
        self.to_user = to_user or kwargs.get('to_user')
        self.track_id = track_id if track_id is not None else kwargs.get('track_id')
        self.amount = amount if amount is not None else kwargs.get('amount', 0)
        self.tx_type = tx_type or kwargs.get('tx_type')
        self.user_id = user_id or kwargs.get('user_id')
        self.data = data if data is not None else kwargs.get('data')
        self.timestamp = timestamp or kwargs.get('timestamp') or datetime.utcnow()
        self.tx_id = kwargs.get('tx_id') or self.compute_tx_id()

    def compute_tx_id(self):
        import uuid
        ts = self.timestamp.isoformat() if hasattr(self.timestamp, 'isoformat') else str(self.timestamp)
        return f"{self.from_user}-{self.to_user}-{self.tx_type or 'tx'}-{ts}-{uuid.uuid4().hex[:8]}"

    def to_dict(self):
        return {
            "from_user": self.from_user,
            "to_user": self.to_user,
            "track_id": self.track_id,
            "amount": self.amount,
            "tx_type": self.tx_type,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": self.timestamp,
            "tx_id": self.tx_id
        }

    def compute_hash(index, transactions, previous_hash, nonce=0, timestamp=None):
        import hashlib, json
        block_string = json.dumps({
            "index": index,
            "transactions": transactions,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "timestamp": str(timestamp) if timestamp else "",
        }, sort_keys=True).encode()

        return hashlib.sha256(block_string).hexdigest(), timestamp or datetime.utcnow()

    def initialize_genesis_blocks(db_session):
        genesis_blocks = [
            {
                "index": 0,
                "block_type": "genesis",
                "timestamp": datetime(2025, 7, 18),
                "transactions": [],
                "previous_hash": "0",
                "nonce": 1
            },
            {
                "index": 1,
                "block_type": "pentablock_genesis",
                "timestamp": datetime(2025, 7, 18),
                "transactions": [],
                "previous_hash": "0",  # you can update this if you link block 1 to block 0
                "nonce": 3,
            },
            {
                "index": 2,
                "block_type": "itc_genesis",
                "timestamp": datetime(2025, 7, 18),
                "transactions": [],
                "previous_hash": "0",  # you can update this too
                "nonce": 31,
            },
        ]

        for block_data in genesis_blocks:
            existing = db_session.query(BlockModel).filter_by(index=block_data["index"]).first()
            if existing:
                print(f"Block {block_data['index']} already exists.")
                continue

            block = BlockModel(
                index=block_data["index"],
                timestamp=block_data["timestamp"],
                previous_hash=block_data["previous_hash"],
                nonce=block_data["nonce"],
                transactions=[],  # Empty for genesis blocks
                block_type=block_data["block_type"],
            )

            def compute_hash(index, transactions, previous_hash, nonce=0, timestamp=None):
                import hashlib, json
                block_string = json.dumps({
                    "index": index,
                    "transactions": transactions,
                    "previous_hash": previous_hash,
                    "nonce": nonce,
                    "timestamp": str(timestamp) if timestamp else "",
                }, sort_keys=True).encode()

                return hashlib.sha256(block_string).hexdigest(), timestamp or datetime.utcnow()

            txs_data = []
            block.hash, _ = compute_hash(
                block.index, txs_data, block.previous_hash, block.nonce, block.timestamp
            )

            db_session.add(block)
            print(f"✅ Genesis Block {block.index} ({block.block_type}) created.")

        db_session.commit()

from datetime import datetime
from sqlalchemy import Column, BigInteger, Integer, String, Boolean, DateTime, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship

class PlaySessionModel(db.Model):
    __tablename__ = "play_sessions"
    __table_args__ = {'extend_existing': True}
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("user.id"), nullable=False)
    track_id = Column(BigInteger, ForeignKey("track.id"), nullable=False)

    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_update = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    playtime_accumulated = Column(Float, default=0.0)  # in seconds
    is_active = Column(Boolean, default=True)
    is_locked = Column(Boolean, default=False)  # lock pause button after 1:30
    finished = Column(Boolean, default=False)  # true if track ended

    # Relationships
    # user = relationship("User", backref=db.backref("play_sessions", cascade='all, delete-orphan'))  # Temporarily disabled
    # track = relationship("Track", backref="play_sessions")  # Temporarily disabled

    def __repr__(self):
        return f"<PlaySession id={self.id} user={self.user_id} track={self.track_id} time={self.playtime_accumulated:.2f}s>"


class PauseLockModel(db.Model):
    __tablename__ = "pause_locks"
    __table_args__ = {'extend_existing': True}
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    play_session_id = Column(BigInteger, ForeignKey("play_sessions.id"), nullable=False)
    locked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    unlocked_at = Column(DateTime, nullable=True)

    # play_session = relationship("PlaySessionModel", backref="pause_locks")  # Temporarily disabled


class PlayValidationModel(db.Model):
    __tablename__ = "play_validations"
    __table_args__ = {'extend_existing': True}
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    play_session_id = Column(BigInteger, ForeignKey("play_sessions.id"), nullable=False)
    validated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    threshold = Column(String(10), nullable=False)  # e.g. "3min", "5min", "13min"
    valid = Column(Boolean, default=False)
    reason = Column(String(255), nullable=True)

    # play_session = relationship("PlaySessionModel", backref="validations")  # Temporarily disabled

class StreamInteraction(db.Model):
    __tablename__ = "stream_interaction"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("live_session.id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mccc_delta = db.Column(db.Numeric(20, 8), default=0)
    fuel_delta = db.Column(db.Numeric(20, 8), default=0)
    gas_delta = db.Column(db.Numeric(20, 8), default=0)
    points = db.Column(db.Float, default=0.0)
    metadata_json = db.Column(db.JSON, nullable=True)

    # session = db.relationship("LiveSession", backref=db.backref("interactions", lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled
    # # user = db.relationship("User", backref=db.backref("stream_interactions", lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled


class LiveSession(db.Model):
    __tablename__ = "live_session"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    host_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)  # Alias for host_id
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    viewers_count = db.Column(db.Integer, default=0)
    stream_url = db.Column(db.String(512), nullable=True)
    preview_image_url = db.Column(db.String(512), nullable=True)
    is_video = db.Column(db.Boolean, default=True)
    advertising_campaign_id = db.Column(db.BigInteger, db.ForeignKey("advertising_campaign.id"), nullable=True)
    session_type = db.Column(db.String(32), default="public")
    ended_at = db.Column(db.DateTime, nullable=True)
    media_filename = db.Column(db.String(255), nullable=True)
    media_mime = db.Column(db.String(120), nullable=True)
    media_kind = db.Column(db.String(16), default="video")
    host_stream_enabled = db.Column(db.Boolean, default=False)
    ingest_url = db.Column(db.String(512), nullable=True)
    ingest_key = db.Column(db.String(64), nullable=True)
    is_live = db.Column(db.Boolean, default=False)  # Indicates if session is currently live/streaming
    pipeline_status = db.Column(db.String(32), default="inactive")  # Pipeline status: inactive, activating, active, deactivated

    # # host = db.relationship("User", backref=db.backref("live_sessions", lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled
    # advertising_campaign = db.relationship(
    #     "AdvertisingCampaign",
    #     backref=db.backref("live_sessions", lazy=True)
    # )  # Temporarily disabled


class LiveSessionView(db.Model):
    __tablename__ = "live_session_view"
    __table_args__ = (
        db.UniqueConstraint("session_id", "user_id", name="uq_live_session_view_user"),
    )
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("live_session.id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    seconds_viewed = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_watched_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # session = db.relationship("LiveSession", backref=db.backref("watch_entries", lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled
    # # viewer = db.relationship("User", backref=db.backref("live_session_watch_entries", lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled


class LiveSessionBlock(db.Model):
    """Micro-blocks for live session viewer capacity and resource tracking"""
    __tablename__ = "live_session_block"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger, primary_key=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("live_session.id"), nullable=False)
    block_index = db.Column(db.Integer, nullable=False)  # 1, 2, 3, etc.
    
    # Viewer range for this block
    viewer_start = db.Column(db.Integer, nullable=False)  # e.g., 1, 101, 201
    viewer_end = db.Column(db.Integer, nullable=False)    # e.g., 100, 200, 300
    current_viewers = db.Column(db.Integer, default=0)
    
    # Resource economics
    mccc_cost = db.Column(DECIMAL(10, 8), default=Decimal('0.02'))  # Cost to unlock this block
    fuel_generated = db.Column(DECIMAL(10, 8), default=Decimal('0.0'))
    gas_generated = db.Column(DECIMAL(10, 8), default=Decimal('0.0'))
    
    # Timing
    unlocked_at = db.Column(db.DateTime, nullable=True)  # When this block was unlocked
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Block hash for blockchain integrity
    block_hash = db.Column(db.String(64), nullable=True)
    previous_hash = db.Column(db.String(64), nullable=True)
    nonce = db.Column(db.Integer, default=0)
    
    # Status
    is_active = db.Column(db.Boolean, default=False)  # Whether this block is currently active
    is_paid = db.Column(db.Boolean, default=False)    # Whether the host has paid for this block


class LiveSessionTransaction(db.Model):
    """Micro-transactions within live session blocks"""
    __tablename__ = "live_session_transaction"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger, primary_key=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("live_session.id"), nullable=False)
    block_id = db.Column(db.BigInteger, db.ForeignKey("live_session_block.id"), nullable=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    
    # Transaction details
    interaction_type = db.Column(db.String(50), nullable=False)  # 'love', 'boost', 'tip', 'join', 'leave'
    resource_type = db.Column(db.String(20), nullable=False)     # 'MCCC', 'FUEL', 'GAS'
    
    # Resource deltas
    mccc_delta = db.Column(DECIMAL(10, 8), default=Decimal('0.0'))
    fuel_delta = db.Column(DECIMAL(10, 8), default=Decimal('0.0'))
    gas_delta = db.Column(DECIMAL(10, 8), default=Decimal('0.0'))
    
    # Additional data
    amount = db.Column(DECIMAL(10, 8), nullable=True)  # For tips/boosts with multipliers
    message = db.Column(db.Text, nullable=True)         # Optional message with tips
    interaction_metadata = db.Column(db.JSON, nullable=True)        # Additional interaction data
    
    # Timing
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    session_time = db.Column(db.Float, default=0.0)      # Seconds since session start
    
    # Blockchain
    transaction_hash = db.Column(db.String(64), nullable=True)
    block_position = db.Column(db.Integer, default=0)   # Position within block


class LiveSessionViewerResource(db.Model):
    """Track viewer resource gains/losses based on watch time"""
    __tablename__ = "live_session_viewer_resource"
    __table_args__ = (
        db.UniqueConstraint("session_id", "user_id", name="uq_session_viewer_resource"),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("live_session.id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    
    # Time tracking
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_active_at = db.Column(db.DateTime, default=datetime.utcnow)
    left_at = db.Column(db.DateTime, nullable=True)
    total_watch_time = db.Column(db.Float, default=0.0)  # Total seconds watched
    session_duration_seconds = db.Column(db.Float, default=0.0)  # Total session duration
    current_session_start = db.Column(db.DateTime, nullable=True)  # Current watch session start
    last_resource_update = db.Column(db.DateTime, default=datetime.utcnow)
    total_viewers_at_join = db.Column(db.Integer, default=0)  # Viewer count when joined
    
    # Resource tracking (per viewer rates)
    mccc_rate = db.Column(DECIMAL(10, 8), default=Decimal('0.0000002'))  # per second
    fuel_rate = db.Column(DECIMAL(10, 8), default=Decimal('0.0000006'))   # per second  
    gas_rate = db.Column(DECIMAL(10, 8), default=Decimal('-0.0000001'))  # per second (negative = burn)
    
    # Accumulated resources
    mccc_earned = db.Column(DECIMAL(10, 8), default=0.0)
    fuel_earned = db.Column(DECIMAL(10, 8), default=0.0)
    gas_burned = db.Column(DECIMAL(10, 8), default=0.0)
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    is_paused = db.Column(db.Boolean, default=False)
    disconnect_count = db.Column(db.Integer, default=0)
    
    # Settlement
    last_settled_at = db.Column(db.DateTime, nullable=True)
    total_settled_mccc = db.Column(DECIMAL(10, 8), default=0.0)
    total_settled_fuel = db.Column(DECIMAL(10, 8), default=0.0)
    total_settled_gas = db.Column(DECIMAL(10, 8), default=0.0)


class Fuel(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Gas(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PInteraction(db.Model):
    __tablename__ = 'p_interaction'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))  # sender
    target_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))  # receiver
    interaction_type = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    pinteraction_count = db.Column(db.Integer, default=0)
    mined = db.Column(db.Boolean, default=False)

    # sender_user = db.relationship(
    #     "User",
    #     foreign_keys=[user_id],
    #     back_populates="pinteractions_sent"
    # )  # Temporarily disabled

    # receiver_user = db.relationship(
    #     "User",
    #     foreign_keys=[target_user_id],
    #     back_populates="pinteractions_received"
    # )  # Temporarily disabled

class UserBoosts(db.Model):
    __tablename__ = 'user_boosts'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_user_boost'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'))


class UserBoosting(db.Model):
    __tablename__ = 'user_boosting'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'boost_id', name='unique_user_boosting'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    boost_id = db.Column(db.BigInteger, db.ForeignKey('user_boost.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='like')


class TrackLikenings(db.Model):
    __tablename__ = 'track_likenings'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_track_likenings'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='like')
    
    # Relationships
    # # user = db.relationship('User', backref=db.backref('track_likenings', lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

class LikedTracks(db.Model):
    __tablename__ = 'liked_tracks'
    __table_args__ = (
        db.UniqueConstraint('track_id', 'user_id', name='unique_liked_track'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)

def get_current_user_id():
    if current_user.is_authenticated:
        return current_user.id
    else:
        # Handle the case when the user is not logged in
        # For example, redirect the user to the login page
        return redirect(url_for('login'))

def is_anonymous():
    if current_user.is_authenticated:
        return False  # User is not anonymous
    else:
        return True  # User is anonymous

def add_user(username, email, password_hash):
    user = User(username=username, email=email, password_hash=password_hash)
    session.add(user)
    session.commit()
    return user.id

def add_track(user_id, artistname, title, audio_filename, track_image_filename):
    track = Track(user_id=user_id, artistname=artistname, title=title, audio_filename=audio_filename, track_image_filename=track_image_filename)
    session.add(track)
    session.commit()
    return track.id

def follow_user(follower_id, followed_id):
    if follower_id == followed_id:
        raise ValueError("User cannot follow themselves")

    existing_follow = UserFollower.query.filter_by(follower_id=follower_id, followed_id=followed_id).first()
    
    if existing_follow:
        print("Already following.")
        return False  # Already following

    new_following = UserFollower(follower_id=follower_id, followed_id=followed_id)
    db.session.add(new_following)
    db.session.commit()
    return True  # Successfully followed

def unfollow_user(follower_id, followed_id):
    existing_follow = UserFollower.query.filter_by(follower_id=follower_id, followed_id=followed_id).first()
    
    if existing_follow:
        db.session.delete(existing_follow)
        db.session.commit()
        return True  # Successfully unfollowed
    return False  # Not following

class Artist(db.Model):
    __tablename__ = "artist"
    __table_args__ = {'extend_existing': True}  # <- important for rebuilds / reloads

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(100), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    profile_picture_path = db.Column(db.String(255), nullable=True)
    signed_up_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    genre = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    name = db.Column(db.String(100), nullable=False)

    def __repr__(self):
        return f"<Artist {self.name}>"



class UserPurchase(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    bundle_name = db.Column(db.String(120), nullable=True)  # Null if it's just a top-up
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    balance_type = db.Column(db.String(20), nullable=False)  # "deposit" or "purchase"
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # # user = db.relationship('User', backref=db.backref('purchases', lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

class TopUp(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), default="pending")
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class ShopPurchase(db.Model):
    __tablename__ = 'shop_purchases' 
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    bundle_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    mccc_balance = db.Column(db.Integer, default=0)
    fuel_balance = db.Column(db.Integer, default=0)
    gas_balance = db.Column(db.Integer, default=0)
    tinteractions = db.Column(db.Integer, default=0)
    pinteractions = db.Column(db.Integer, default=0)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mined = db.Column(db.Boolean, default=False)

    # # user = db.relationship('User', back_populates='shop_purchases')  # Temporarily disabled  # Temporarily disabled

class CoinPurchase(db.Model):
    __tablename__ = 'coin_purchases'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    mccc_balance = db.Column(db.Float, nullable=False, default=0.0)
    price = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # # user = db.relationship('User', back_populates='coin_purchases')  # Temporarily disabled  # Temporarily disabled

class Generation(db.Model):
    __tablename__ = 'generations'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mined = db.Column(db.Boolean, default=False)  # Used to check if already included in pentablock

    # Optional metadata
    mccc_amount = db.Column(db.Float)
    tia_amount = db.Column(db.Float)
    pia_amount = db.Column(db.Float)
    fuel_amount = db.Column(db.Float)
    gas_amount = db.Column(db.Float)

    # # user = db.relationship('User', back_populates='generations')  # Temporarily disabled  # Temporarily disabled

class Trade(db.Model):
    __tablename__ = 'trades'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    from_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    to_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))  # Compatibility field
    trade_type = db.Column(db.String(50))  # e.g., "fuel", "gas", "money"
    amount = db.Column(db.Float)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mined = db.Column(db.Boolean, default=False)  # Used to check if already included in pentablock

    # # from_user = db.relationship('User', foreign_keys=[from_user_id], back_populates='sent_trades')  # Temporarily disabled  # Temporarily disabled
    # # to_user = db.relationship('User', foreign_keys=[to_user_id], back_populates='received_trades')  # Temporarily disabled  # Temporarily disabled


class UserEffectificienty(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    score = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # # user = db.relationship('User', backref=db.backref('effectificienty_scores', cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

    @classmethod
    def record_daily_effectificienty(cls):
        today = datetime.utcnow().date()
        cls.query.filter(func.date(cls.timestamp) == today).delete(synchronize_session=False)
        db.session.commit()

        users = User.query.all()
        for user in users:
            score = cls.calculate_effectificienty(user)
            entry = cls(user_id=user.id, score=score)
            db.session.add(entry)
        db.session.commit()

    @classmethod
    def calculate_and_store_effectificienty(cls, user):
        score = cls.calculate_effectificienty(user)
        entry = cls(user_id=user.id, score=score, timestamp=datetime.utcnow())
        db.session.add(entry)
        db.session.commit()
        return score

    @staticmethod
    def calculate_effectificienty(user):
        try:
            # Time now in UTC
            now = datetime.now(timezone.utc)

            # Ensure signed_up_at is valid
            if not user.signed_up_at:
                print("User has no signup date.")
                return 0

            signed_up_at_aware = user.signed_up_at.replace(tzinfo=timezone.utc)
            account_age_days = max((now - signed_up_at_aware).days, 1)

            # Interaction counts
            received_pias = db.session.query(func.count(PInteraction.id)).filter_by(target_user_id=user.id).scalar() or 0
            sent_pias = db.session.query(func.count(PInteraction.id)).filter_by(user_id=user.id).scalar() or 0
            received_tias = db.session.query(func.count(TInteraction.id))\
            .join(Track, Track.id == TInteraction.track_id)\
            .filter(Track.user_id == user.id).scalar() or 0
            sent_tias = db.session.query(func.count(TInteraction.id)).filter_by(user_id=user.id).scalar() or 0
            total_interactions = received_pias + sent_pias + received_tias + sent_tias

            # Upload count
            try:
                upload_count = len(user.track)
            except Exception:
                upload_count = 0

            # Fetch balances and playtimes
            mccc_balance = user.mccc_balance or 0
            given_playtime = user.user_total_given_playtime or 0
            received_playtime = db.session.query(func.sum(Track.playtime)).filter_by(user_id=user.id).scalar() or 0

            # Compute raw score
            raw_score = (
                (mccc_balance * 1.67) +
                ((given_playtime / 3600) * 1.43) +
                ((received_playtime / 3600) * 1.13) +
                (total_interactions * 0.613) +
                (upload_count * 0.31)
            )

            normalized_score = raw_score / account_age_days

            return normalized_score

        except Exception as e:
            print(f"Error calculating efficiency: {e}")
            return 0

    @classmethod
    def history_payload(cls, user, mode="composite", days=31):
        """Last *days* days of composite scores for chart rendering."""
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        rows = (cls.query
                .filter(cls.user_id == user.id, cls.timestamp >= cutoff)
                .order_by(cls.timestamp.asc()).all())
        if not rows:
            any_row = cls.query.filter(cls.user_id == user.id).first()
            if not any_row:
                try:
                    cls.calculate_and_store_effectificienty(user)
                    rows = (cls.query
                            .filter(cls.user_id == user.id)
                            .order_by(cls.timestamp.asc()).all())
                except Exception:
                    pass
        multiplier = 1.5 if mode == "effectivity" else (0.8 if mode == "efficienz" else 1.0)
        return [{"timestamp": r.timestamp.strftime("%Y-%m-%d"),
                 "score": round((r.score or 0) * multiplier, 6)} for r in rows]

    @classmethod
    def _history_from_effectificienty(cls, user, mode="effectivity", days=31):
        """Alias of history_payload for sub-score modes (effectivity / efficienz)."""
        return cls.history_payload(user, mode=mode, days=days)

    @classmethod
    def full_history_payload(cls, user, mode="composite"):
        """All-time history for the expand-to-full-graph option."""
        rows = (cls.query
                .filter(cls.user_id == user.id)
                .order_by(cls.timestamp.asc()).all())
        if not rows:
            try:
                cls.calculate_and_store_effectificienty(user)
                rows = (cls.query
                        .filter(cls.user_id == user.id)
                        .order_by(cls.timestamp.asc()).all())
            except Exception:
                pass
        multiplier = 1.5 if mode == "effectivity" else (0.8 if mode == "efficienz" else 1.0)
        return [{"timestamp": r.timestamp.strftime("%Y-%m-%d"),
                 "score": round((r.score or 0) * multiplier, 6)} for r in rows]

class TradeOffer(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_from_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    resource_from = db.Column(db.String(20), nullable=False)  # e.g. 'mccc'
    amount_from = db.Column(db.Float, nullable=False)
    resource_to = db.Column(db.String(20), nullable=False)    # e.g. 'money'
    amount_to = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='open')  # 'open', 'accepted', 'cancelled', 'expired'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)

    # # user_from = db.relationship('User', backref=db.backref('trade_offers', cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

class TradeHistory(db.Model):
    __tablename__ = 'tradehistory'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_from_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    user_to_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    resource_from = db.Column(db.String(20), nullable=False)  # e.g. 'mccc', 'fuel', 'gas', 'money', 'pia', 'tia'
    amount_from = db.Column(db.Float, nullable=False)
    resource_to = db.Column(db.String(20), nullable=False)
    amount_to = db.Column(db.Float, nullable=False)
    traded_at = db.Column(db.DateTime, default=datetime.utcnow)

    # # user_from = db.relationship('User', foreign_keys=[user_from_id], backref=db.backref('trades_sent', cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled
    # # user_to = db.relationship('User', foreign_keys=[user_to_id], backref=db.backref('trades_received', cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled

    def __repr__(self):
        return (f"<TradeHistory(id={self.id}, from={self.user_from_id}, to={self.user_to_id}, "
                f"{self.amount_from} {self.resource_from} => {self.amount_to} {self.resource_to}, "
                f"at={self.traded_at})>")

# Temporarily commented out to fix SQLAlchemy conflict
# class MusicChainMembership(db.Model):
#     __tablename__ = 'membership'
#     __table_args__ = {'extend_existing': True}
#     id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
#     user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
#     tier = db.Column(db.String(50), nullable=False, default='Iron')  # Default to 'Iron'
#     badge = db.Column(db.String(50), nullable=True, default='Iron')  # Default badge is 'Iron'
#     title = db.Column(db.String(50), nullable=True, default='No Title')  # Default title
#     progress = db.Column(db.Float, default=0.0)  # Percentage of completion for the current tier
#     interaction_count = db.Column(db.JSON, default={})  # Track the count of likes, reposts, etc.
#     next_tier_criteria = db.Column(db.JSON, nullable=False, default={'likes': 930, 'reposts': 930, 'track_followings': 930, 'downloads': 930, 'comments': 930})

    # Relationships
    # # user = db.relationship('User', back_populates='membership')  # Temporarily disabled  # Temporarily disabled


class CreatorsFastTrackContract(db.Model):
    __tablename__ = "creators_fast_track_contract"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    target_tier = db.Column(db.String(32), nullable=False)
    itc_cost = db.Column(db.Numeric(20, 8), nullable=False)
    fiat_amount_eur = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("250.00"))
    status = db.Column(
        db.Enum(
            "pending",
            "completed",
            "failed",
            "refunded",
            name="creators_fast_track_status"
        ),
        default="pending",
        nullable=False
    )
    reason = db.Column(db.String(255), nullable=True)
    offchain_followers = db.Column(db.Integer, default=0)
    offchain_platforms = db.Column(db.JSON, nullable=True)
    onchain_listenings_required = db.Column(db.Integer, default=13000)
    onchain_interactions_required = db.Column(db.Integer, default=13000)
    onchain_playtime_required = db.Column(db.BigInteger, default=0)  # seconds
    onchain_fulfilled_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    details = db.Column(db.JSON, nullable=True)

    # # user = db.relationship('User', backref=db.backref('upgrade_instant_membership_contracts', lazy="dynamic"))  # Temporarily disabled  # Temporarily disabled

    def set_user_role(self):
        """Set the role based on user's activity (Fan, Creator, Contributor)."""
        # Set the user to 'Iron' by default (this is the starting role)
        self.role = 'Iron'

        # If the user uploads a track, they are at least a Creator or Contributor (depending on interaction)
        if self.tracks:
            # If the user has uploaded a track and also has interactions (e.g., received playtime, listens, etc.)
            if self.total_likes > 0 or self.total_reposts > 0 or self.total_comments > 0 :
                self.role = 'Contributor'  # Has both track and interactions
            else:
                self.role = 'Creator'  # Only uploaded a track, no interactions
        else:
            # If the user hasn't uploaded a track, they're a Fan if they make interactions
            if self.total_likes > 0 or self.total_reposts > 0 or self.total_comments > 0:
                self.role = 'Fan'  # Only made interactions

        # Now, determine membership and badge based on activity:
        self.update_membership_and_badge()

        # Set the title based on highest interactions
        highest_interaction = None
        if self.total_likes >= 310:
            highest_interaction = 'Hugger'
        if self.total_reposts >= 310:
            highest_interaction = 'Promoter'
        if self.total_track_followings >= 310:
            highest_interaction = 'Stalker'
        if self.total_downloads >= 310:
            highest_interaction = 'Holder'
        if self.total_comments >= 310:
            highest_interaction = 'Interacteur'

        if highest_interaction:
            self.title = f"{self.badge} {highest_interaction}"
        else:
            self.title = f"{self.badge} No Title"

        # Commit changes to the database
        db.session.commit()

class UserFavourite(db.Model):
    __tablename__ = 'user_favourite'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='uix_user_track_fav'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # user = db.relationship('User', backref=db.backref('user_favourites', cascade='all, delete-orphan')))  # Temporarily disabled
    # track = db.relationship('Track', backref='track_favourites')  # Temporarily disabled

class UserFollower(db.Model):
    __tablename__ = 'user_follower'
    __table_args__ = {'extend_existing': True}  # This allows extending the existing table definition

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    profile_follower_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    profile_followed_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now, nullable=False)

    # follower_user = db.relationship('User', foreign_keys=[profile_follower_id], back_populates='profile_followed_users', overlaps="following_users,profile_following_users"))  # Temporarily disabled
    # followed_user = db.relationship('User', foreign_keys=[profile_followed_id], back_populates='profile_following_users', overlaps="followed_users,profile_following_users"))  # Temporarily disabled

    def __repr__(self):
        return f'<UserFollower follower_id={self.profile_follower_id} followed_id={self.profile_followed_id}>'

class UserStalk(db.Model):
    __tablename__ = "user_stalk"
    __table_args__ = (
        db.UniqueConstraint("user_id", "target_user_id", name="uix_user_target_stalk"),
        {"extend_existing": True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    target_user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # user = db.relationship(
    #     "User",
    #     foreign_keys=[user_id],
    #     backref=db.backref("stalks_outgoing", lazy="dynamic"),
    # )  # Temporarily disabled
    # target = db.relationship(
    #     "User",
    #     foreign_keys=[target_user_id],
    #     backref=db.backref("stalks_incoming", lazy="dynamic"),
    # )  # Temporarily disabled

class UserListened(db.Model):
    __tablename__ = 'user_listened'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger, primary_key=True)
    listenings = db.Column(db.Integer, nullable=False)
    playtime = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)

    # # user = db.relationship('User', backref=db.backref('user_listened_tracks', lazy=True, overlaps="listened_tracks", cascade='all, delete-orphan'))  # Temporarily disabled  # Temporarily disabled
    # track = db.relationship('Track', backref=db.backref('track_listened_by_users', lazy=True), overlaps="listened_by_users,listening_users")  # Temporarily disabled

    def __repr__(self):
        return f'<UserListened user_id={self.user_id} track_id={self.track_id}>'


class Commentings(db.Model):
    __tablename__ = 'commentings'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_commentings'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    comment = db.Column(db.Text)
    # track = db.relationship('Track', backref='commentings')  # Temporarily disabled
    # user = db.relationship('User', backref=db.backref('commentings', cascade='all, delete-orphan')))  # Temporarily disabled
    action = db.Column(db.String(50), nullable=False, default='like')
    count = db.Column(db.Integer, default=1, nullable=False)
    recent_comment = db.Column(db.DateTime)
    comment_count = db.Column(db.Integer, default=0)


class Commented(db.Model):
    __tablename__ = 'commented'
    __table_args__ = (
        db.UniqueConstraint('track_id', 'user_id', name='unique_commented'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)

    # track = db.relationship('Track', backref='commented')  # Temporarily disabled
    # user = db.relationship('User', backref=db.backref('commented', cascade='all, delete-orphan')))  # Temporarily disabled


class UserListening(db.Model):
    __tablename__ = 'user_listening'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    listened_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_total_given_listenings_l = db.Column(db.BigInteger, default=0)
    user_total_given_playtime_l = db.Column(db.Float, default=0.0)
    user_total_given_listenings = db.Column(db.Integer, default=0)
    user_total_given_playtime = db.Column(db.Float, default=0.0)

    listenings = db.Column(db.Integer, default=0)
    playtime = db.Column(db.Float, default=0.0)

    user_given_listening_specific_track = db.Column(db.Integer, default=1)
    user_given_playtime_specific_track = db.Column(db.Float, default=0.0)
    time_difference = db.Column(db.Float, default=0.0)

    # # user = db.relationship('User', back_populates='listenings_given')  # Temporarily disabled  # Temporarily disabled
    # track = db.relationship('Track', back_populates='listenings_received')  # Temporarily disabled

    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    mined = db.Column(db.Boolean, default=False)

    pending_playtimes = db.Column(db.JSON, nullable=True)
    committed_playtime = db.Column(db.Float, default=0.0)
    last_committed_playtime = db.Column(db.Float, default=0.0)
    last_committed_at = db.Column(db.DateTime, nullable=True)
    play_started_at = db.Column(db.DateTime, nullable=True)
    last_listened_at_flag = db.Column(db.DateTime, nullable=True)
    paused_pending_playtime = db.Column(db.Float, default=0.0)
    last_listen_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f'<UserListening user_id={self.user_id} track_id={self.track_id}>'
    
    def __init__(self, user_id, track_id, **kwargs):
        super().__init__(user_id=user_id, track_id=track_id, **kwargs)

    # Check if a commit can happen for this track + user + time window
    def can_commit(self, commit_time, now, window_seconds=60):
        last_playtime = getattr(self, "last_committed_playtime", 0.0) or 0.0
        last_at = getattr(self, "last_committed_at", None)

        # Already committed this chunk
        if last_playtime >= commit_time - 1e-6:
            return False

        # Time window deduplication
        if last_at and (now - last_at).total_seconds() < window_seconds:
            return False

        return True
    
    def __init__(self, user_id, track_id, *args, **kwargs):
        # Ensure you're passing valid arguments
        super().__init__(user_id=user_id, track_id=track_id, **kwargs)

    def insert_user_listening(user_id, track_id, playtime):
        # Debugging output to verify playtime value
        print(f"Received playtime: {playtime}")

        # Ensure playtime is not None and set a default value if needed
        if playtime is None:
            print("Playtime was None. Setting playtime to 0.")
            playtime = 0.0  # Default value

        # Prepare the insert statement with the playtime value
        db.session.execute(
            """INSERT INTO user_listening (
                user_id, track_id, listened_at, playtime,
                user_total_given_listenings_l, user_total_given_playtime_l,
                user_total_given_listenings, user_total_given_playtime, listenings
            ) VALUES (
                :user_id, :track_id, :listened_at, :playtime,
                :user_total_given_listenings_l, :user_total_given_playtime_l,
                :user_total_given_listenings, :user_total_given_playtime, :listenings
            )""",
            {
                'user_id': user_id,
                'track_id': track_id,
                'listened_at': datetime.utcnow(),
                'playtime': playtime,
                'user_total_given_listenings_l': 0,
                'user_total_given_playtime_l': 0.0,
                'user_total_given_listenings': 0,
                'user_total_given_playtime': 0.0,
                'listenings': 1
            }
        )
        
        # Commit the transaction to the database
        try:
            db.session.commit()
            print("Successfully inserted listening data.")
        except Exception as e:
            print(f"Error inserting data: {e}")
            db.session.rollback()  # Rollback in case of error
        
class TrackFollower(db.Model):
    __tablename__ = 'track_follower'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    track_follower_count = db.Column(db.Integer, default=0)
    last_track_follower = db.Column(db.DateTime)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    follower_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    followed_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)  # Timestamp when the follow occurred
    action = db.Column(db.String(50), nullable=False, default='follow')
    count = db.Column(db.Integer, default=1, nullable=False)

    # follower_user = db.relationship('User', foreign_keys=[follower_id], backref=db.backref('tracks_following', lazy=True), overlaps="track_followers"))  # Temporarily disabled
    # followed = db.relationship('User', foreign_keys=[followed_id], backref=db.backref('tracks_followed', lazy=True), overlaps="followed_users"))  # Temporarily disabled
    # followed_user = db.relationship('User', foreign_keys=[followed_id], back_populates='followed_users', overlaps="following_users,followed,tracks_followed"))  # Temporarily disabled
    # track = db.relationship('Track', back_populates='followers', lazy=True)  # Temporarily disabled

    def __repr__(self):
        return f'<TrackFollower {self.id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'follower_id': self.follower_id,
            'followed_id': self.followed_id,
            'track_id': self.track_id
        }


class TrackFollowing(db.Model):
    __tablename__ = 'track_following'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)  # <--- this!
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    follower_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    following_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    followed_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='like')

    # track = db.relationship('Track', back_populates='followings')  # Temporarily disabled
    # follower_user = db.relationship(
    #     'User',
    #     foreign_keys=[follower_id],
    #     back_populates='followed_tracks'
    # )  # Temporarily disabled
    # following_user = db.relationship(
    #     'User',
    #     foreign_keys=[following_id],
    #     back_populates='following_tracks'
    # )  # Temporarily disabled
    # followed_user = db.relationship(
    #     'User',
    #     foreign_keys=[followed_id],
    #     back_populates='followed_tracks'  # This should match the User model relationship for followed tracks
    # )  # Temporarily disabled

    def add_track_following(track_id, follower_id, following_id, followed_id):
    # Ensure all IDs are provided
        if None in [track_id, follower_id, following_id, followed_id]:
            raise ValueError("All IDs must be provided")
    
        new_following = TrackFollowing(
            track_id=track_id,
            follower_id=follower_id,
            following_id=following_id,
            followed_id=followed_id
        )
        
        db.session.add(new_following)
        db.session.commit()

    def follow_track(track_id, follower_id, following_id, followed_id):
        print(f"track_id: {track_id}, follower_id: {follower_id}, following_id: {following_id}, followed_id: {followed_id}")
    
        if None in [track_id, follower_id, following_id, followed_id]:
            raise ValueError("All IDs must be provided")

        new_following = TrackFollowing(
            track_id=track_id,
            follower_id=follower_id,
            following_id=following_id,
            followed_id=followed_id
        )

        db.session.add(new_following)
        db.session.commit()


class UserComments(db.Model):
    __tablename__ = 'user_comments'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    comment_count = db.Column(db.Integer, default=0)
    last_commented = db.Column(db.DateTime)
    text= db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())
    action = db.Column(db.String(50), nullable=False, default='comment')
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    
    # track = db.relationship('Track', back_populates='comments')  # Temporarily disabled
    # user = db.relationship('User', back_populates='user_comments'))  # Temporarily disabled

    def __repr__(self):
        return f'<UserComments {self.id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'text': self.text,
            'timestamp': self.timestamp,
            'user_id': self.user_id,
            'track_id': self.track_id,
            'commented_by': self.user.username # Make sure this corresponds to the correct field
        }


class UserLike(db.Model):
    __tablename__ = 'user_like'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_user_like'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    like_count = db.Column(db.Integer, default=0)
    last_liked = db.Column(db.DateTime)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # user = db.relationship('User', back_populates='likes'))  # Temporarily disabled
    # track = db.relationship('Track', back_populates='likes')  # Temporarily disabled

class UserBoost(db.Model):
    __tablename__ = 'user_boost'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_user_boost'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    boost_count = db.Column(db.Integer, default=0)
    last_boost = db.Column(db.DateTime)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='boost')
    promotion_level = db.Column(db.String(20), default='basic')  # Restored promotion_level

    # user = db.relationship('User', back_populates='boosts', foreign_keys=[user_id]))  # Temporarily disabled
    # track = db.relationship('Track', back_populates='boosts', foreign_keys=[track_id])  # Temporarily disabled

    def __init__(self, user_id=None, track_id=None, timestamp=None, **kwargs):
        if user_id is not None:
            self.user_id = user_id
        if track_id is not None:
            self.track_id = track_id
        self.timestamp = timestamp or datetime.utcnow()
        for k, v in kwargs.items():
            setattr(self, k, v)


class UserInspiration(db.Model):
    __tablename__ = 'user_inspiration'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    inspiration_level = db.Column(db.String(20), default='casual')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # user = db.relationship('User', backref=db.backref('inspirations', cascade='all, delete-orphan')))  # Temporarily disabled
    # track = db.relationship('Track', backref=db.backref('inspirations', cascade='all, delete-orphan'))  # Temporarily disabled


class UserPromotion(db.Model):
    __tablename__ = 'user_promotion'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    promotion_level = db.Column(db.String(20), default='basic')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # user = db.relationship('User', backref=db.backref('promotions', cascade='all, delete-orphan')))  # Temporarily disabled
    # track = db.relationship('Track', backref=db.backref('promotions', cascade='all, delete-orphan'))  # Temporarily disabled


class Notification(db.Model):
    __tablename__ = 'notifications'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=True)
    message = db.Column(db.String(255), nullable=False)
    message2 = db.Column(db.String(255), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    notif_type = db.Column(db.String(50), nullable=False)
    group_key = db.Column(db.String(100), nullable=True)  # ✅ for grouping similar notifications
    count = db.Column(db.Integer, default=1, nullable=False)  # ✅ for batching
    pentablock_hash = db.Column(db.String(128), nullable=True)  # 🧱 Pentablock hash for I3lockchain link

    # user = db.relationship('User', backref=db.backref('notifications', cascade='all, delete-orphan')))  # Temporarily disabled
    # track = db.relationship('Track', back_populates='notifications')  # Temporarily disabled

    def __repr__(self):
        return f'<Notification {self.id} for User {self.user_id} - {self.message}>'

    @property
    def resolved_pentablock_hash(self):
        """Return the pentablock hash stored or inferred from message, transaction or block."""
        if self.pentablock_hash:
            return self.pentablock_hash
        if "_resolved_pentablock_hash" in self.__dict__:
            return self.__dict__["_resolved_pentablock_hash"]
        # Try to parse pentablock hash embedded in message, message2, or group_key
        import re
        for text_val in (self.message2, self.message, self.group_key):
            if text_val:
                m = re.search(r'\b(?:pentablock_hash|hash)[:=]\s*([a-fA-F0-9]{32,128}|[a-fA-F0-9\-]{36})\b', str(text_val))
                if m:
                    return m.group(1)
        # Check matching TransactionModel / BlockModel
        try:
            from datetime import timedelta
            if self.track_id:
                window = timedelta(minutes=10)
                ts = self.timestamp or datetime.utcnow()
                tx = TransactionModel.query.filter(
                    TransactionModel.track_id == self.track_id,
                    TransactionModel.timestamp >= (ts - window),
                    TransactionModel.timestamp <= (ts + window),
                    TransactionModel.block_id.isnot(None)
                ).first()
                if tx and tx.block_id:
                    blk = BlockModel.query.get(tx.block_id)
                    if blk and blk.hash:
                        return blk.hash
                blk = BlockModel.query.filter(
                    BlockModel.track_id == self.track_id,
                    BlockModel.timestamp >= (ts - window),
                    BlockModel.timestamp <= (ts + window)
                ).first()
                if blk and blk.hash:
                    return blk.hash
            elif self.user_id:
                window = timedelta(minutes=10)
                ts = self.timestamp or datetime.utcnow()
                tx = TransactionModel.query.filter(
                    (TransactionModel.from_user == self.user_id) | (TransactionModel.to_user == self.user_id),
                    TransactionModel.timestamp >= (ts - window),
                    TransactionModel.timestamp <= (ts + window),
                    TransactionModel.block_id.isnot(None)
                ).first()
                if tx and tx.block_id:
                    blk = BlockModel.query.get(tx.block_id)
                    if blk and blk.hash:
                        return blk.hash
        except Exception:
            pass
        return None


def prefetch_resolved_pentablock_hashes(notifications):
    """Resolve pentablock hashes for many notifications without per-row queries."""
    pending = [
        n for n in notifications
        if not getattr(n, "pentablock_hash", None)
        and "_resolved_pentablock_hash" not in n.__dict__
    ]
    if not pending:
        return

    import re

    parse_re = re.compile(
        r"\b(?:pentablock_hash|hash)[:=]\s*([a-fA-F0-9]{32,128}|[a-fA-F0-9\-]{36})\b"
    )
    with_db = []
    for notif in pending:
        parsed = None
        for text_val in (notif.message2, notif.message, notif.group_key):
            if text_val:
                match = parse_re.search(str(text_val))
                if match:
                    parsed = match.group(1)
                    break
        if parsed:
            notif.__dict__["_resolved_pentablock_hash"] = parsed
        else:
            with_db.append(notif)

    window = timedelta(minutes=10)

    track_rows = [n for n in with_db if getattr(n, "track_id", None)]
    if track_rows:
        track_ids = {n.track_id for n in track_rows}
        stamps = [n.timestamp for n in track_rows if n.timestamp]
        start = min(stamps) - window if stamps else None
        end = max(stamps) + window if stamps else None

        tx_query = db.session.query(
            TransactionModel.track_id,
            TransactionModel.timestamp,
            TransactionModel.block_id,
        ).filter(
            TransactionModel.track_id.in_(track_ids),
            TransactionModel.block_id.isnot(None),
        )
        block_query = db.session.query(
            BlockModel.track_id,
            BlockModel.timestamp,
            BlockModel.hash,
        ).filter(BlockModel.track_id.in_(track_ids))
        if start is not None:
            tx_query = tx_query.filter(
                TransactionModel.timestamp >= start,
                TransactionModel.timestamp <= end,
            )
            block_query = block_query.filter(
                BlockModel.timestamp >= start,
                BlockModel.timestamp <= end,
            )

        txs_by_track = {}
        tx_block_ids = set()
        for tx_track_id, tx_timestamp, tx_block_id in tx_query.order_by(
            TransactionModel.id.asc()
        ).all():
            txs_by_track.setdefault(tx_track_id, []).append((tx_timestamp, tx_block_id))
            if tx_block_id:
                tx_block_ids.add(tx_block_id)

        blocks_by_id = {}
        if tx_block_ids:
            blocks_by_id = {
                blk_id: blk_hash
                for blk_id, blk_hash in db.session.query(
                    BlockModel.id, BlockModel.hash
                ).filter(BlockModel.id.in_(tx_block_ids)).all()
            }
        blocks_by_track = {}
        for blk_track_id, blk_timestamp, blk_hash in block_query.order_by(
            BlockModel.id.asc()
        ).all():
            blocks_by_track.setdefault(blk_track_id, []).append((blk_timestamp, blk_hash))

        for notif in track_rows:
            ts = notif.timestamp or datetime.utcnow()
            low = ts - window
            high = ts + window
            resolved = None
            for tx_timestamp, tx_block_id in txs_by_track.get(notif.track_id, ()):
                if low <= tx_timestamp <= high:
                    resolved = blocks_by_id.get(tx_block_id)
                    break
            if not resolved:
                for blk_timestamp, blk_hash in blocks_by_track.get(notif.track_id, ()):
                    if low <= blk_timestamp <= high:
                        resolved = blk_hash
                        break
            notif.__dict__["_resolved_pentablock_hash"] = resolved or None

    orphan_rows = [n for n in with_db if not getattr(n, "track_id", None)]
    if orphan_rows:
        user_ids = {n.user_id for n in orphan_rows if n.user_id}
        stamps = [n.timestamp for n in orphan_rows if n.timestamp]
        start = min(stamps) - window if stamps else None
        end = max(stamps) + window if stamps else None

        tx_query = db.session.query(
            TransactionModel.from_user,
            TransactionModel.to_user,
            TransactionModel.timestamp,
            TransactionModel.block_id,
        ).filter(
            TransactionModel.from_user.in_(user_ids)
            | TransactionModel.to_user.in_(user_ids),
            TransactionModel.block_id.isnot(None),
        )
        if start is not None:
            tx_query = tx_query.filter(
                TransactionModel.timestamp >= start,
                TransactionModel.timestamp <= end,
            )
        txs = tx_query.order_by(TransactionModel.id.asc()).all()
        block_ids = {tx[3] for tx in txs if tx[3]}
        blocks_by_id = {}
        if block_ids:
            blocks_by_id = {
                blk_id: blk_hash
                for blk_id, blk_hash in db.session.query(
                    BlockModel.id, BlockModel.hash
                ).filter(BlockModel.id.in_(block_ids)).all()
            }

        for notif in orphan_rows:
            ts = notif.timestamp or datetime.utcnow()
            low = ts - window
            high = ts + window
            resolved = None
            for tx_from, tx_to, tx_timestamp, tx_block_id in txs:
                if notif.user_id not in (tx_from, tx_to):
                    continue
                if low <= tx_timestamp <= high:
                    resolved = blocks_by_id.get(tx_block_id)
                    break
            notif.__dict__["_resolved_pentablock_hash"] = resolved or None


def create_notification(user_id, track_id, notif_type, message, message2=None, pentablock_hash=None):
    notification = Notification(
        user_id=user_id,
        track_id=track_id,
        notif_type=notif_type,
        message=message,
        pentablock_hash=pentablock_hash
    )
    if message2:
        notification.message2 = message2  # or set as JSON in `.data`
    db.session.add(notification)
    db.session.commit()
    return notification

class SecurityEvent(db.Model):
    __tablename__ = "security_events"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(64), index=True, nullable=False)
    path = db.Column(db.String(512), index=True, nullable=False)
    method = db.Column(db.String(8), nullable=False)
    status_code = db.Column(db.Integer)
    severity = db.Column(db.String(16), index=True)
    reason = db.Column(db.String(255), nullable=False)
    user_agent = db.Column(db.String(512))
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    is_read = db.Column(db.Boolean, default=False, index=True)

    # user = db.relationship("User"))  # Temporarily disabled

    def __repr__(self):
        return f"<SecurityEvent {self.ip} {self.reason}>"


class BannedIP(db.Model):
    __tablename__ = "banned_ips"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(64), unique=True, index=True, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)

    def is_active(self):
        return self.expires_at is None or self.expires_at > datetime.utcnow()

    def __repr__(self):
        return f"<BannedIP {self.ip}>"


def get_creator_watchers(creator_id):
    return (
        db.session.query(UserFavourite.user_id)
        .join(Track, Track.id == UserFavourite.track_id)
        .filter(Track.user_id == creator_id)
        .distinct()
        .all()
    )


def notify_creator_watchers(creator_id, track_obj, event_label="new_track"):
    watchers = get_creator_watchers(creator_id)
    title = getattr(track_obj, "title", "new content")
    message = f"{track_obj.artistname or 'Creator'} released {title}"
    notif_type = f"creator.{event_label}"
    for (user_id,) in watchers:
        if not user_id or user_id == creator_id:
            continue
        create_notification(user_id=user_id, track_id=track_obj.id, notif_type=notif_type, message=message)

def get_notifications_for_user(user_id):
    return Notification.query.filter_by(user_id=user_id).order_by(Notification.timestamp.desc()).all()

def mark_notification_as_read(notification_id):
    notification = Notification.query.get(notification_id)
    if notification:
        notification.is_read = True
        db.session.commit()
    return notification

def get_unread_notification_count(user_id):
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()

class Downloadings(db.Model):
    __tablename__ = 'downloadings'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_downloadings'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    download_count = db.Column(db.Integer, default=0, nullable=False)
    last_downloaded = db.Column(db.DateTime)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='download')

    # Relationships (unique backrefs to avoid overlap)
    # track = db.relationship('Track', backref='user_downloads')  # Temporarily disabled
    # user = db.relationship('User', backref=db.backref('downloaded_users', cascade='all, delete-orphan')))  # Temporarily disabled

class Downloaded(db.Model):
    __tablename__ = 'downloaded'
    __table_args__ = (
        db.UniqueConstraint('track_id', 'user_id', name='unique_downloaded'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # Unique backrefs
    # track = db.relationship('Track', backref='downloaded_tracks')  # Temporarily disabled
    # user = db.relationship('User', backref=db.backref('user_downloaded_tracks', cascade='all, delete-orphan')))  # Temporarily disabled

class Download(db.Model):
    __tablename__ = 'download'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='unique_downloads'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(50), nullable=False, default='download')

    # Unique backrefs
    # track = db.relationship('Track', backref='downloads_history', overlaps="downloads")  # Temporarily disabled
    # user = db.relationship('User', backref=db.backref('user_downloads', overlaps="downloaded_tracks", cascade='all, delete-orphan')))  # Temporarily disabled

class TInteraction(db.Model):
    __tablename__ = 't_interaction'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))  # sender
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'))
    track_owner_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))  # receiver

    interaction_type = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mined = db.Column(db.Boolean, default=False)
    data = db.Column(db.JSON, nullable=True, default=dict)  # Store interaction data (resource deltas, etc.)

    # sender_user = db.relationship(
    #     "User",
    #     foreign_keys=[user_id],
    #     back_populates="tinteractions_sent"
    # )  # Temporarily disabled

    # receiver_user = db.relationship(
    #     "User",
    #     foreign_keys=[track_owner_id],  # ✅ CORRECTED
    #     back_populates="tinteractions_received"
    # )  # Temporarily disabled

    # track = db.relationship('Track', backref="t_interaction")  # Temporarily disabled

    def __repr__(self):
        return f'<TInteraction {self.interaction_type} by User {self.user_id} on Track {self.track_id}>'

from sqlalchemy.dialects.mysql import JSON as MySQLJSON

class Track(db.Model):
    __tablename__ = 'track'
    __table_args__ = (
        CheckConstraint('track_type IN ("song", "mix")', name='check_track_type'),
        {'extend_existing': True}
    )
 
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    artist_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    artistname = db.Column(db.String(100), nullable=False)
    trackname = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    audio_filename = db.Column(db.String(255), nullable=False)
    track_image_filename = db.Column(db.String(255), nullable=False)
    waveform_image_filename = db.Column(db.String(255))
    background_image_filename = db.Column(db.String(255), nullable=True)
    video_filename = db.Column(db.String(255), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=db.func.now())
    file_hash = db.Column(db.String(255))
    upload_count = db.Column(db.Integer, default=0)
    genre = db.Column(db.String(100))
    bpm = db.Column(db.Integer, nullable=True)
    energy = db.Column(db.Integer, nullable=True)
    mood_tag = db.Column(db.String(64), nullable=True)
    listenings = db.Column(db.Integer, default=0)
    total_given_playtime = db.Column(db.Float, default=0.0)  # Total playtime in seconds or minutes
    total_received_playtime = db.Column(db.Float, default=0)  # Total playtime received from others
    total_given_listenings = db.Column(db.Integer, default=0)  # Total number of times user tracks have been listened to
    total_received_listenings = db.Column(db.Integer, default=0)  # Total number of times this user has listened to others' tracks
    playtime = db.Column(db.Float, default=0.0)
    length = db.Column(db.Float, nullable=True)
    duration = db.Column(db.Float)
    description = db.Column(db.Text)
    downloads_count = db.Column(db.Integer, default=0)
    like_count = db.Column(db.Integer, default=0)
    boost_count = db.Column(db.Integer, default=0)
    track_followers_count = db.Column(db.Integer, default=0)
    comment_count = db.Column(db.Integer, default=0)
    start_time = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    current_playtime = db.Column(db.Float, default=0.0)  # Current playtime during the session
    last_saved_playtime = db.Column(db.Float, default=0.0)
    pending_playtimes = db.Column(JSON, nullable=False, default=list)
    general_playtime = db.Column(db.Float, default=0.0)
    end_time = db.Column(db.DateTime, nullable=True)  # When the track stops playing
    is_playing = db.Column(db.Boolean, default=False)  # Indicates if the track is currently playing
    time_difference = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(255), default='stopped')  # Adjust length to 255 or any appropriate length 
    listened_by = db.Column(db.String(50), nullable=True)
    user_given_total_listenings = db.Column(db.BigInteger, default=0)
    timestamp = db.Column(db.DateTime, default=datetime.now, nullable=False)
    type = db.Column(db.String(10))
    stored_mccc = db.Column(db.Float, default=0.0)
    track_coin_cap = db.Column(db.Float, default=1.86)
    last_coin_gen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_generated = db.Column(db.DateTime, default=datetime.utcnow)
    days_since_last_claim = db.Column(db.Integer, default=0)
    mccc = db.Column(db.Float, default=0.0)
    fuel = db.Column(db.Float, default=0.0)
    gas = db.Column(db.Float, default=0.0)
    progression_json = db.Column(MySQLJSON, nullable=True)      
    
    VERSION_BADGES = ("Original", "Extended", "Remix", "Short", "Bootleg", "Radio Edit", "Live", "Remaster")

    @property
    def classification(self):
        data = self.progression_json if isinstance(self.progression_json, dict) else {}
        classification = data.get("classification")
        return classification if isinstance(classification, dict) else {}

    def set_classification(self, values):
        fields = ("subgenre", "third_subgenre", "version_badges")
        if not any(field in values for field in fields):
            return
        classification = dict(self.classification)
        for field in fields[:2]:
            if field in values:
                classification[field] = str(values.get(field) or "").strip()[:100]
        if "version_badges" in values:
            supplied = values.get("version_badges") or []
            if not isinstance(supplied, (list, tuple)):
                supplied = [supplied]
            classification["version_badges"] = [badge for badge in self.VERSION_BADGES if badge in supplied]
        data = self.progression_json if isinstance(self.progression_json, dict) else {}
        self.progression_json = {**data, "classification": classification}

    @classmethod
    def classification_matches(cls, pattern):
        from sqlalchemy import String, cast, or_

        details = cls.progression_json["classification"]
        return or_(
            cls.genre.ilike(pattern),
            details["subgenre"].as_string().ilike(pattern),
            details["third_subgenre"].as_string().ilike(pattern),
            cast(details["version_badges"], String).ilike(pattern),
        )
    attraction_score = db.Column(db.Float, default=0.0)
    roi = db.Column(db.Float, nullable=True)
    fuel_cost = db.Column(db.Float, default=0)
    gas_cost = db.Column(db.Float, default=0)
    track_type = db.Column(db.String(10)) 
    # membership_id = db.Column(db.BigInteger, db.ForeignKey('membership.id'))  # Temporarily disabled
    # Relationships
    # membership relationship temporarily removed to avoid SQLAlchemy conflicts
    # artist relationship removed to avoid conflicts - use direct query instead
    # # boosts = db.relationship('UserBoost', back_populates='track', cascade='all, delete-orphan', foreign_keys='UserBoost.track_id')  # Temporarily disabled  # Temporarily disabled
    # # likes = db.relationship('UserLike', back_populates='track', cascade='all, delete-orphan', foreign_keys='UserLike.track_id')  # Temporarily disabled  # Temporarily disabled
    #A track can be liked by many users
    # # comments = db.relationship('UserComments', back_populates='track')  # Temporarily disabled  # Temporarily disabled
    # followers = db.relationship('TrackFollower', back_populates='track', overlaps="following_users")  # Temporarily disabled
    # followings = db.relationship('TrackFollowing', back_populates='track', overlaps="followed_users")  # Temporarily disabled
    # # listening_users = db.relationship('blockchain_models.UserListening', back_populates='track', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # listened_by_users = db.relationship('UserListened', back_populates='track', cascade='all, delete-orphan')  # Temporarily disabled  # Temporarily disabled
    # # listenings_received = db.relationship('blockchain_models.UserListening', back_populates='track', overlaps="listening_users")  # Temporarily disabled  # Temporarily disabled
    # downloads = db.relationship('Download', backref='track_downloads', lazy=True, cascade='all, delete-orphan')  # Temporarily disabled
    # tinteractions = db.relationship('TInteraction', back_populates='track')  # Temporarily disabled
    # notifications = db.relationship('Notification', back_populates='track')  # Temporarily disabled
    
    # Account deletion tracking fields
    is_deleted = db.Column(db.Boolean, default=False)
    deleted_at = db.Column(db.DateTime, nullable=True)
    deleted_by_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True)
    original_artist = db.Column(db.String(100), nullable=True)
    # Relationship to TrackChain entries (normal forward chain links)
    # track_chain_entries = db.relationship("TrackChain", back_populates="track", foreign_keys="[TrackChain.track_id]", cascade="all, delete-orphan")  # Temporarily disabled

    # Head of chain relationship (points to the first chain entry)
    chain_head_id = db.Column(
        db.BigInteger,
        db.ForeignKey('trackchain.id', use_alter=True, name='fk_track_chain_head_id'),
        nullable=True,
        index=True,
    )
    chain_head = db.relationship('TrackChain', foreign_keys=[chain_head_id], post_update=True, uselist=False)
    @property
    def duration(self):
        return self.length

    def update_counts(self):
        self.like_count = db.session.query(db.func.count(UserLike.id)).filter_by(track_id=self.id).scalar()
        self.boost_count = db.session.query(db.func.count(UserBoost.id)).filter_by(track_id=self.id).scalar()
        self.comment_count = db.session.query(db.func.count(UserComments.id)).filter_by(track_id=self.id).scalar()
        db.session.commit()

     # Relationship to Artist
    # # artist = db.relationship("User", back_populates="tracks", foreign_keys=[artist_id])  # Temporarily disabled  # Temporarily disabled
     # Change backref to a unique name to avoid collision
    # # user_listenings = db.relationship('blockchain_models.UserListening', backref='user_track', lazy=True)  # Temporarily disabled  # Temporarily disabled
    # # listened_by_users = db.relationship('blockchain_models.UserListening', back_populates='track')  # Temporarily disabled  # Temporarily disabled

    # Define the relationship to TrackFollowing (reverse relationship)
    # followings = db.relationship('TrackFollowing', foreign_keys='TrackFollowing.track_id', back_populates='track')  # Temporarily disabled

    # Define the reverse relationship for liked_tracks
    # likers = db.relationship('User', secondary='liked_tracks_table', back_populates='liked_tracks')  # Temporarily disabled

    # downloaders = db.relationship('User', secondary='download', backref=db.backref('downloaded_tracks', lazy='dynamic'))  # Temporarily disabled

    @hybrid_property
    def total_mccc(self):
        # replicate your calculation here or store it in DB
        MCCC_PER_SEC_LISTENER = 0.0000003521316
        MCCC_PER_SEC_CREATOR = 0.00000000361
        MCCC_PER_SEC_CHAIN = 0.00000000301

        playtime = float(self.playtime or self.total_received_playtime or self.general_playtime or 0.0)
        if playtime <= 0.0 and (self.listenings or 0) > 0:
            playtime = float(self.listenings or 0) * float(self.length or 180.0)
        listener_mccc = playtime * MCCC_PER_SEC_LISTENER
        creator_mccc = playtime * MCCC_PER_SEC_CREATOR
        chain_mccc = playtime * MCCC_PER_SEC_CHAIN
        likes_mccc = (self.like_count or 0) * 0.00039
        boosts_mccc = (self.boost_count or 0) * 0.00039
        followers_mccc = (self.track_followers_count or 0) * 0.02477
        downloads_mccc = (self.downloads_count or 0) * 0.33277
        comments_mccc = (self.comment_count or 0) * 0.00039

        return round(listener_mccc + creator_mccc + chain_mccc +
                     likes_mccc + boosts_mccc + followers_mccc +
                     downloads_mccc + comments_mccc, 10)

    # Add a property to make the timestamp always aware
    @property
    def timestamp_aware(self):
        if self.timestamp and self.timestamp.tzinfo is None:
            # Assuming UTC, change to your desired timezone
            timezone = pytz.timezone('UTC')
            return timezone.localize(self.timestamp)
        return self.timestamp  # If it's already aware, just return it

    # Method to calculate time difference with a given datetime (e.g., current time)
    def get_time_difference(self, other_datetime):
        # Ensure other_datetime is timezone-aware
        if other_datetime.tzinfo is None:
            timezone = pytz.timezone('UTC')  # or your desired timezone
            other_datetime = timezone.localize(other_datetime)
        
        # Get the time difference between the two aware datetimes
        return other_datetime - self.timestamp_aware

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.trackname,
            'title': self.title or self.trackname or 'Untitled',
            'genre': self.genre or 'all',
            'duration': self.duration,
            'artist_id': self.artist_id,
            # Add other relevant fields here
        }

    def accumulate_passive(self):
        now = datetime.utcnow()
        base_time = self.last_generated or self.last_coin_gen or self.uploaded_at or self.timestamp
        if base_time is None:
            self.last_generated = now
            if self.stored_mccc is None:
                self.stored_mccc = 0.0
            if self.days_since_last_claim is None:
                self.days_since_last_claim = 0
            return

        if getattr(base_time, "tzinfo", None) is not None:
            base_time = base_time.astimezone(timezone.utc).replace(tzinfo=None)

        current_stored = float(self.stored_mccc or 0.0)
        cap = float(self.track_coin_cap or 1.86)
        days_passed = (now - base_time).days

        if days_passed <= 0 or current_stored >= cap:
            if self.stored_mccc is None:
                self.stored_mccc = current_stored
            return  # Nothing to do

        # Only generate up to the cap
        potential = min(0.06 * days_passed, cap - current_stored)

        self.stored_mccc = current_stored + potential
        self.last_generated = now
        self.days_since_last_claim = int(self.days_since_last_claim or 0) + days_passed

    def calculate_claim_percentage(self):
        """Estimate how much of the stored McCC is claimable based on engagement"""
        score = (
            self.play_count * 0.01 +
            self.like_count * 0.03 +
            self.boost_count * 0.05 +
            self.comment_count * 0.04 +
            self.download_count * 0.02
        )
        # Normalize to a cap of 69% claimable
        return min(score, 0.69)

    def claim_mccc(self):
        if self.days_since_last_claim >= 31:
            percentage = self.calculate_claim_percentage()
            claim_amount = self.stored_mccc * percentage
            self.stored_mccc -= claim_amount
            self.days_since_last_claim = 0
            return claim_amount
        return 0.0
    
# Method to get the total number of listenings for the track
    def total_listenings(self):
        return len(self.listened_by_users)

    # Method to get the total playtime for the track
    def total_playtime(self):
        return sum([listening.playtime for listening in self.listened_by_users])

    def __repr__(self):
        artist_name = self.artist.name if self.artist else 'Unknown Artist'
        return f'<Track {self.title} by {artist_name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'artist_id': self.artist_id,
            'artistname': self.artistname,
            'trackname': self.trackname,
            'title': self.title,
            'audio_filename': self.audio_filename,
            'track_image_filename': self.track_image_filename,
            'waveform_image_filename': self.waveform_image_filename,
            'uploaded_at': self.uploaded_at.isoformat() if self.uploaded_at else None,
            'genre': self.genre,
            'listenings': self.listenings,
            'playtime': self.playtime,
            'duration': self.duration,
            'description': self.description,
            'downloads_count': self.downloads_count,
            'like_count': self.like_count,
            'boost_count': self.boost_count,
            'track_followers_count': self.track_followers_count,
            'comment_count': self.comment_count,
            'start_time': self.start_time,
            'current_playtime': self.current_playtime,
            'end_time': self.end_time,
            'is_playing': self.is_playing   
        }

    def __repr__(self):
        return f'<Track {self.title} by {self.artistname}>'

        # Method to update playtime when pausing
    def pause(self):
        if self.is_playing:
            now = datetime.utcnow()
            if self.start_time:
                elapsed_time = (now - self.start_time).total_seconds()
                self.current_playtime += elapsed_time  # Increment current playtime by elapsed time
            self.is_playing = False
            self.end_time = now
            self.status = 'paused'
            db.session.commit()

    def stop(self):
        """Stops the track and properly updates total playtime."""
        if self.is_playing:
            now = datetime.utcnow()
            elapsed_time = (now - self.start_time).total_seconds() if self.start_time else 0
            self.current_playtime += elapsed_time  # Add elapsed time to current playtime
            
            # Update the total playtime for the track and the user who is listening
            self.playtime += self.current_playtime  # Track total playtime increment
            self.is_playing = False
            self.status = 'stopped'
            self.start_time = None
            self.end_time = now
            db.session.commit()

            # Now, update listenings count for the track
            self.listenings += 1
            db.session.commit()

    def end_track(request, track_id):
        track = get_object_or_404(Track, track_id)
    
        if track.start_time:  # Ensure start time was recorded
            end_time = datetime.utcnow()
            playtime = (end_time - track.start_time).total_seconds()
            track.total_playtime += playtime  # Add to total playtime
            track.start_time = None  # Reset start time
            track.save()
            
            return jsonify({"message": "Track stopped", "final_playtime": playtime, "end_time": end_time.isoformat()})
        
        return jsonify({"error": "No start time recorded"}, status=400)

    # Method to update playtime
    def update_playtime(self, elapsed_time):
        if self.is_playing:
            self.current_playtime += elapsed_time
            db.session.commit()

    def start_playing(self):
        self.start_time = datetime.utcnow()
        self.is_playing = True
        self.status = 'playing'
        db.session.commit()

    def pause(self):
        """Pauses the track and updates playtime."""
        if self.is_playing:
            now = datetime.utcnow()
            elapsed_time = (now - self.start_time).total_seconds()
            
            # Update current playtime
            self.current_playtime += elapsed_time
            self.is_playing = False
            self.status = 'paused'
            self.end_time = now
            db.session.commit()

    def resume(self):
        """Resumes the track from the paused state."""
        if not self.is_playing:
            self.start_time = datetime.utcnow()  # Restart the playtime
            self.is_playing = True
            self.status = 'playing'
            db.session.commit()

    def set_waveform_image_filename(self, filename):
        self.waveform_image_filename = quote(filename)
    
    def get_waveform_image_filename(self):
        return unquote(self.waveform_image_filename)

    def update_followers_count(self):
        self.track_followers_count = len(self.followers)  # Adjust this logic as necessary
        db.session.commit()

from datetime import datetime
from sqlalchemy import Column, Integer, Float, BigInteger, String, Date, DateTime, JSON

class TrackBlock(db.Model):
    __tablename__ = "trackblock"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    is_genesis = db.Column(db.Boolean, default=False)
    genesis_index = db.Column(db.Integer, nullable=True)

    track_id = db.Column(db.BigInteger, db.ForeignKey("track.id"), nullable=True)
    title = db.Column(db.String(255))
    genre = db.Column(db.String(50))
    artistname = db.Column(db.String(255))

    listenings = db.Column(db.Integer, default=0)
    playtime = db.Column(db.BigInteger, default=0)
    like_count = db.Column(db.Integer, default=0)
    boost_count = db.Column(db.Integer, default=0)
    track_followers_count = db.Column(db.Integer, default=0)
    downloads_count = db.Column(db.Integer, default=0)
    comment_count = db.Column(db.Integer, default=0)

    likes = db.Column(db.Integer, default=0)
    boosts = db.Column(db.Integer, default=0)
    track_follows = db.Column(db.Integer, default=0)
    downloads = db.Column(db.Integer, default=0)
    comments = db.Column(db.Integer, default=0)
    playtime = db.Column(db.Float, default=0.0)
    listenings = db.Column(db.Integer, default=0)

    mccc = db.Column(db.Float, default=0.0)
    fuel = db.Column(db.Float, default=0.0)
    gas = db.Column(db.Float, default=0.0)
    roi = db.Column(db.Float, default=0.0)
    progression_json = db.Column(db.JSON)
    attraction_score = db.Column(db.Float, default=0.0)

    total_mccc = db.Column(db.Float, default=0.0)
    total_fuel = db.Column(db.Float, default=0.0)
    total_gas = db.Column(db.Float, default=0.0)

    timestamp = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    previous_hash = db.Column(db.String(64), nullable=True, index=True)
    block_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    nonce = db.Column(db.BigInteger, nullable=False, default=0, index=True)
    confirmation_hash = db.Column(db.String(64), nullable=True)  # Hash for linking to next action/upload block
    previous_confirmation_hash = db.Column(db.String(64), nullable=True)  # Previous block's confirmation_hash

    # Minimal payload (optional for convenience)
    data = db.Column(db.JSON, nullable=True, default=dict)
    type = db.Column(db.String(10))           # "genesis", "daily", etc.
    block_type = db.Column(db.String(10))      # Alias for type field for compatibility

    @property
    def track_count(self):
        if self.data and isinstance(self.data, dict) and "track_count" in self.data:
            return self.data["track_count"]
        return getattr(self, "_track_count", 0)

    @track_count.setter
    def track_count(self, value):
        self._track_count = value
        if self.data is None:
            self.data = {}
        if isinstance(self.data, dict):
            self.data["track_count"] = value

    # Relationship: one block → many track chains
    # chains = db.relationship("TrackChain", back_populates="block", cascade="all, delete-orphan")  # Temporarily disabled

    def __init__(self, **kwargs):
        # Set previous_hash if not provided
        if 'previous_hash' not in kwargs or kwargs['previous_hash'] is None:
            kwargs['previous_hash'] = self._get_previous_hash()
        
        # Set timestamp if not provided
        if 'timestamp' not in kwargs:
            kwargs['timestamp'] = datetime.now(timezone.utc)
        
        # Filter kwargs to only known column names, storing extras in data dict
        columns = set(self.__table__.columns.keys())
        extra_kwargs = {k: v for k, v in kwargs.items() if k not in columns}
        if extra_kwargs:
            data = dict(kwargs.get('data') or {})
            data.update(extra_kwargs)
            kwargs['data'] = data
            for k in extra_kwargs:
                del kwargs[k]

        # Initialize the model
        super(TrackBlock, self).__init__(**kwargs)
        
        # Generate block_hash after all fields are set
        if not self.block_hash:
            self.block_hash = self._generate_block_hash()
        
        # Set previous_confirmation_hash from kwargs or previous block's confirmation_hash
        if 'previous_confirmation_hash' in kwargs and kwargs['previous_confirmation_hash'] is not None:
            self.previous_confirmation_hash = kwargs['previous_confirmation_hash']
        elif not getattr(self, 'previous_confirmation_hash', None):
            self.previous_confirmation_hash = self._get_previous_confirmation_hash()

    def _get_previous_hash(self):
        """Get previous hash for TrackBlock - ensures proper sequential linking"""
        # For TrackBlocks, we need to find the immediate predecessor in the chain
        
        # Get the highest TrackBlock ID to determine what this should be
        last_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
        
        if not last_trackblock:
            # This is the first TrackBlock - check for ActionBlocks first
            prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
            if prev_actionblock and prev_actionblock.confirmation_hash:
                return prev_actionblock.confirmation_hash
            
            # No ActionBlocks, fall back to BlockModel
            last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
            if last_blockmodel:
                return last_blockmodel.hash
            else:
                # Final fallback to genesis block
                genesis_block = BlockModel.query.filter_by(index=2).first()
                return genesis_block.hash if genesis_block else None
        else:
            # This is not the first TrackBlock - link to previous TrackBlock's confirmation_hash
            if last_trackblock.confirmation_hash:
                return last_trackblock.confirmation_hash
            else:
                # Fallback: try ActionBlocks
                prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
                if prev_actionblock and prev_actionblock.confirmation_hash:
                    return prev_actionblock.confirmation_hash
                
                # Final fallback to BlockModel
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                return last_blockmodel.hash if last_blockmodel else None
    
    def _get_previous_confirmation_hash(self):
        """Get previous confirmation hash from the last trackblock"""
        prev_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
        if prev_trackblock and prev_trackblock.confirmation_hash:
            return prev_trackblock.confirmation_hash
        return None

    def _generate_block_hash(self):
        """Generate unique block hash"""
        import hashlib
        import json
        
        # Use current time if timestamp is None
        timestamp_str = self.timestamp.isoformat() if self.timestamp else datetime.now(timezone.utc).isoformat()
        
        block_data = {
            "track_id": self.track_id,
            "title": self.title,
            "artistname": self.artistname,
            "genre": self.genre,
            "listenings": self.listenings,
            "playtime": self.playtime,
            "like_count": self.like_count,
            "boost_count": self.boost_count,
            "mccc": self.mccc,
            "fuel": self.fuel,
            "gas": self.gas,
            "timestamp": timestamp_str,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "type": self.type,
            "data": self.data
        }
        block_string = json.dumps(block_data, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def generate_confirmation_hash(self):
        """Generate confirmation hash for linking to next action/upload block"""
        import hashlib
        confirmation_string = f"{self.id}{self.block_hash}{self.timestamp.isoformat() if self.timestamp else ''}"
        self.confirmation_hash = hashlib.sha256(confirmation_string.encode()).hexdigest()
        return self.confirmation_hash

    def __repr__(self):
        return f"<TrackBlock {self.id} hash={self.block_hash[:10]}...>"

    @classmethod
    def create_genesis_block(cls, session):
        now = datetime.now(timezone.utc)

        # Aggregate all current track stats
        agg = session.query(
            func.sum(Track.listenings).label('listenings'),
            func.sum(Track.playtime).label('playtime'),
            func.sum(Track.like_count).label('likes'),
            func.sum(Track.boost_count).label('reposts'),
            func.sum(Track.comment_count).label('comments'),
            func.sum(Track.downloads_count).label('downloads'),
            func.sum(Track.mccc).label('mccc'),
            func.sum(Track.fuel).label('fuel'),
            func.sum(Track.gas).label('gas'),
        ).one()

        genesis_data = {
            "listenings": track.listenings,
            "playtime": track.playtime,
            "likes": track.like_count,
            "reposts": track.boost_count,
            "comments": track.comment_count,
            "downloads": track.downloads_count,
            "mccc": track.mccc,
            "fuel": track.fuel,
            "gas": track.gas,
            "roi": track.roi,
            "attraction_score": track.attraction_score
        }

        genesis_block = TrackBlock(
            track_id=track.id,
            title=track.title,
            artistname=track.artistname,
            genre=track.genre,
            timestamp=datetime.now(timezone.utc),
            previous_hash=None,
            block_hash=block_hash,
            nonce=0,
            is_genesis=True,
            data=genesis_data,
            type="genesis"
        )


        data_str = json.dumps(genesis_data, sort_keys=True)
        block_hash = hashlib.sha256((data_str + now.isoformat() + "0").encode()).hexdigest()

        # Create the genesis block
        genesis_block = cls(
            timestamp=now,
            previous_hash=None,
            block_hash=block_hash,
            nonce=0,
            is_genesis=True,
            genesis_index=1,
            data=genesis_data
        )
        session.add(genesis_block)
        session.flush()  # assign ID

        # Create TrackChain rows for all tracks
        for track in session.query(Track).all():
            chain_row = TrackChain(
                block=genesis_block,
                track_id=track.id,
                title=track.title,
                artistname=track.artistname,
                genre=track.genre,
                listenings=track.listenings,
                playtime=track.playtime,
                like_count=track.like_count,
                boost_count=track.boost_count,
                track_followers_count=track.track_followers_count,
                comment_count=track.comment_count,
                downloads_count=track.downloads_count,
                mccc=track.mccc,
                fuel=track.fuel,
                gas=track.gas,
                roi=track.roi,
                attraction_score=track.attraction_score
            )
            session.add(chain_row)

        session.commit()
        return genesis_block

    @classmethod
    def generate_new_block(cls, session):
        now = datetime.now(timezone.utc)
        latest_block = session.query(cls).order_by(cls.id.desc()).first()
        if not latest_block:
            raise Exception("No genesis block exists. Create one first.")

        # Aggregate metrics for this block (only active tracks, not deleted)
        agg = session.query(
            func.sum(Track.listenings).label('listenings'),
            func.sum(Track.playtime).label('playtime'),
            func.sum(Track.like_count).label('likes'),
            func.sum(Track.boost_count).label('reposts'),
            func.sum(Track.comment_count).label('comments'),
            func.sum(Track.downloads_count).label('downloads'),
            func.sum(Track.mccc).label('mccc'),
            func.sum(Track.fuel).label('fuel'),
            func.sum(Track.gas).label('gas'),
        ).filter(Track.is_deleted == False).one()  # ✅ Only active tracks

        # Also get deleted track metrics for transparency
        deleted_agg = session.query(
            func.sum(Track.listenings).label('listenings'),
            func.sum(Track.playtime).label('playtime'),
            func.sum(Track.like_count).label('likes'),
            func.sum(Track.boost_count).label('reposts'),
            func.sum(Track.comment_count).label('comments'),
            func.sum(Track.downloads_count).label('downloads'),
            func.sum(Track.mccc).label('mccc'),
            func.sum(Track.fuel).label('fuel'),
            func.sum(Track.gas).label('gas'),
        ).filter(Track.is_deleted == True).one()

        deleted_count = session.query(Track).filter(Track.is_deleted == True).count()

        block_data = {
            "listenings": int(agg.listenings or 0),
            "playtime": float(agg.playtime or 0),
            "likes": int(agg.likes or 0),
            "reposts": int(agg.reposts or 0),
            "comments": int(agg.comments or 0),
            "downloads": int(agg.downloads or 0),
            "mccc": float(agg.mccc or 0),
            "fuel": float(agg.fuel or 0),
            "gas": float(agg.gas or 0),
            # Deleted track metrics for transparency
            "deleted_tracks": {
                "count": deleted_count,
                "listenings": int(deleted_agg.listenings or 0),
                "playtime": float(deleted_agg.playtime or 0),
                "likes": int(deleted_agg.likes or 0),
                "reposts": int(deleted_agg.reposts or 0),
                "comments": int(deleted_agg.comments or 0),
                "downloads": int(deleted_agg.downloads or 0),
                "mccc": float(deleted_agg.mccc or 0),
                "fuel": float(deleted_agg.fuel or 0),
                "gas": float(deleted_agg.gas or 0),
            }
        }

        data_str = json.dumps(block_data, sort_keys=True)
        block_hash = hashlib.sha256((latest_block.block_hash + data_str + now.isoformat()).encode()).hexdigest()

        # Create new block
        new_block = cls(
            timestamp=now,
            previous_hash=latest_block.block_hash,
            block_hash=block_hash,
            nonce=int(now.timestamp()),
            data=block_data
        )
        session.add(new_block)
        session.flush()

        # Create TrackChain rows for all tracks
        for track in session.query(Track).all():
            chain_row = TrackChain(
                block=new_block,
                track_id=track.id,
                title=track.title,
                artistname=track.artistname,
                genre=track.genre,
                listenings=track.listenings,
                playtime=track.playtime,
                like_count=track.like_count,
                boost_count=track.boost_count,
                track_followers_count=track.track_followers_count,
                comment_count=track.comment_count,
                downloads_count=track.downloads_count,
                mccc=track.mccc,
                fuel=track.fuel,
                gas=track.gas,
                roi=track.roi,
                attraction_score=track.attraction_score
            )
            session.add(chain_row)

        session.commit()
        return new_block


class TrackChain(db.Model):
    __tablename__ = "trackchain"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)

    # Link to parent block
    block_id = db.Column(db.BigInteger, db.ForeignKey("trackblock.id", ondelete="CASCADE"), nullable=False)
    # block = db.relationship("TrackBlock", back_populates="chains")  # Temporarily disabled

    # Track reference
    track_id = db.Column(db.BigInteger, db.ForeignKey("track.id"), nullable=False)
    # track = db.relationship(
    #     "Track",
    #     back_populates="track_chain_entries",
    #     foreign_keys=[track_id]
    # )  # Temporarily disabled

    # Reason for entry (cron, manual, etc.)
    reason = db.Column(db.String(255), nullable=True)

    # Net deltas
    mccc = db.Column(db.Float, default=0.0)
    fuel = db.Column(db.Float, default=0.0)
    gas = db.Column(db.Float, default=0.0)

    # Burned
    mccc_burn = db.Column(db.Float, default=0.0)
    fuel_burn = db.Column(db.Float, default=0.0)
    gas_burn = db.Column(db.Float, default=0.0)

    # Listener-earned
    mccc_listener = db.Column(db.Float, default=0.0)
    fuel_listener = db.Column(db.Float, default=0.0)
    gas_listener = db.Column(db.Float, default=0.0)

    # Creator-earned
    mccc_creator = db.Column(db.Float, default=0.0)
    fuel_creator = db.Column(db.Float, default=0.0)
    gas_creator = db.Column(db.Float, default=0.0)

    # Activity metrics
    listenings = db.Column(db.Integer, default=0)
    playtime = db.Column(db.BigInteger, default=0)
    likes = db.Column(db.Integer, default=0)
    boosts = db.Column(db.Integer, default=0)
    track_follows = db.Column(db.Integer, default=0)
    downloads = db.Column(db.Integer, default=0)
    comments = db.Column(db.Integer, default=0)

    # Metadata snapshot
    track_metadata_snapshot = db.Column(db.JSON, nullable=True)

    # Totals
    total_mccc = db.Column(db.Float)
    total_fuel = db.Column(db.Float)
    total_gas = db.Column(db.Float)
    roi = db.Column(db.Float)
    attraction_score = db.Column(db.Float)
    progression_json = db.Column(db.JSON)

    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    breakdown_json = db.Column(db.JSON)

    # --- Blockchain metadata ---
    block_hash = db.Column(db.String(256), nullable=True)
    previous_hash = db.Column(db.String(256), nullable=True)
    nonce = db.Column(db.String(64), nullable=True)  # we’ll store track.id as nonce

    def compute_hash(self):
        """Compute a SHA256 hash based on this block’s relevant data."""
        block_content = {
            "track_id": self.track_id,
            "mccc": self.mccc,
            "fuel": self.fuel,
            "gas": self.gas,
            "listenings": self.listenings,
            "likes": self.likes,
            "playtime": self.playtime,
            "roi": self.roi,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
        }
        return hashlib.sha256(json.dumps(block_content, sort_keys=True, default=str).encode()).hexdigest()

    def to_dict(self):
        return {
            "id": self.id,
            "track_id": self.track_id,
            "mccc": self.mccc,
            "fuel": self.fuel,
            "gas": self.gas,
            "mccc_burn": self.mccc_burn,
            "fuel_burn": self.fuel_burn,
            "gas_burn": self.gas_burn,
            "mccc_listener": self.mccc_listener,
            "fuel_listener": self.fuel_listener,
            "gas_listener": self.gas_listener,
            "mccc_creator": self.mccc_creator,
            "fuel_creator": self.fuel_creator,
            "gas_creator": self.gas_creator,
            "listenings": self.listenings,
            "playtime": self.playtime,
            "likes": self.likes,
            "boosts": self.boosts,
            "track_follows": self.track_follows,
            "downloads": self.downloads,
            "comments": self.comments,
            "metadata": self.track_metadata_snapshot,
            "total_mccc": self.total_mccc,
            "total_fuel": self.total_fuel,
            "total_gas": self.total_gas,
            "roi": self.roi,
            "attraction_score": self.attraction_score,
            "progression_json": self.progression_json,
            "breakdown": self.breakdown_json or {},
            # blockchain metadata
            "block_hash": self.block_hash,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
        }


class ActionBlock(db.Model):
    """
    Blue Action Blocks - System-level, user-initiated irreversible events
    
    Color semantics:
    🔵 Blue = "the system listened to a human decision"
    
    Examples: ACCOUNT_DELETE, SESSION_TERMINATE, ACCEPT_TOS_CHANGE, 
             BURN_ASSETS, MIGRATE_IDENTITY, LOCK_WALLET
    """
    __tablename__ = 'actionblock'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    block_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    prev_hash = db.Column(db.String(64), nullable=True, index=True)  # Links to previous ActionBlock or Genesis
    block_number = db.Column(db.BigInteger, unique=True, nullable=False, index=True)
    
    # Action Identification
    action_type = db.Column(db.String(50), nullable=False, index=True)  # 'ACCOUNT_DELETE', 'SESSION_TERMINATE', etc
    actor_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True, index=True)
    target_user_id = db.Column(db.BigInteger, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True, index=True)  # Future-proofing
    
    # Action Payload (what happened)
    payload_json = db.Column(db.JSON, nullable=False, default=dict)
    
    # Chain Effects (how the chain responded)
    chain_effects_json = db.Column(db.JSON, nullable=False, default=dict)
    
    # Metadata
    confirmation_hash = db.Column(db.String(64), nullable=True)  # Hash of confirmation data
    previous_confirmation_hash = db.Column(db.String(64), nullable=True)  # Previous block's confirmation_hash
    ip_address = db.Column(db.String(45), nullable=True)  # For audit
    user_agent = db.Column(db.Text, nullable=True)
    
    # Block Properties
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    is_irreversible = db.Column(db.Boolean, default=True)
    color = db.Column(db.String(20), default='blue')
    
    # Relationships
    # # actor = db.relationship('User', foreign_keys=[actor_user_id], backref='initiated_actions')  # Temporarily disabled
    # # target = db.relationship('User', foreign_keys=[target_user_id], backref='targeted_actions')  # Temporarily disabled
    
    def __init__(self, action_type=None, actor_user_id=None, payload=None, target_user_id=None, prev_hash=None, **kwargs):
        self.action_type = action_type or kwargs.get('action_type')
        self.actor_user_id = actor_user_id or kwargs.get('actor_user_id')
        self.target_user_id = target_user_id or kwargs.get('target_user_id') or self.actor_user_id
        payload_val = payload if payload is not None else kwargs.get('payload_json', kwargs.get('payload', {}))
        self.payload_json = payload_val or {}
        self.prev_hash = prev_hash or kwargs.get('prev_hash') or self._get_previous_hash()
        self.block_number = kwargs.get('block_number') or self._generate_block_number()
        # Set created_at before generating hash to avoid NoneType error
        self.created_at = kwargs.get('created_at') or datetime.now(timezone.utc)
        self.block_hash = kwargs.get('block_hash') or self._generate_block_hash()
        # Set previous_confirmation_hash from kwargs or previous block's confirmation_hash
        if 'previous_confirmation_hash' in kwargs and kwargs['previous_confirmation_hash'] is not None:
            self.previous_confirmation_hash = kwargs['previous_confirmation_hash']
        elif not getattr(self, 'previous_confirmation_hash', None):
            self.previous_confirmation_hash = self._get_previous_confirmation_hash()
        if 'confirmation_hash' in kwargs:
            self.confirmation_hash = kwargs['confirmation_hash']
        if 'chain_effects_json' in kwargs:
            self.chain_effects_json = kwargs['chain_effects_json'] or {}
        if 'ip_address' in kwargs:
            self.ip_address = kwargs['ip_address']
        if 'user_agent' in kwargs:
            self.user_agent = kwargs['user_agent']
        if 'is_irreversible' in kwargs:
            self.is_irreversible = kwargs['is_irreversible']
        if 'color' in kwargs:
            self.color = kwargs['color']
        
    def _get_previous_hash(self):
        """Get previous hash for ActionBlock - ensures proper sequential linking"""
        # For ActionBlocks, we need sequential linking based on block_number
        
        # Get the highest block_number to determine what this should be
        last_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        
        if not last_actionblock:
            # This is the first ActionBlock - link to the most recent BlockModel
            last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
            if last_blockmodel:
                return last_blockmodel.hash
            else:
                # Fallback to genesis block
                genesis_block = BlockModel.query.filter_by(index=2).first()
                return genesis_block.hash if genesis_block else None
        else:
            # This is not the first ActionBlock - link to previous ActionBlock's confirmation_hash
            if last_actionblock.confirmation_hash:
                return last_actionblock.confirmation_hash
            else:
                # Fallback: try to get confirmation hash from trackblocks
                prev_trackblock = TrackBlock.query.order_by(TrackBlock.id.desc()).first()
                if prev_trackblock and prev_trackblock.confirmation_hash:
                    return prev_trackblock.confirmation_hash
                
                # Final fallback to BlockModel
                last_blockmodel = BlockModel.query.order_by(BlockModel.index.desc()).first()
                return last_blockmodel.hash if last_blockmodel else None
    
    def _get_previous_confirmation_hash(self):
        """Get previous confirmation hash from the last actionblock"""
        prev_actionblock = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        if prev_actionblock and prev_actionblock.confirmation_hash:
            return prev_actionblock.confirmation_hash
        return None
    
    def _generate_block_number(self):
        """Generate sequential block number"""
        last_block = ActionBlock.query.order_by(ActionBlock.block_number.desc()).first()
        return (last_block.block_number + 1) if last_block else 1
    
    def _generate_block_hash(self):
        """Generate unique block hash"""
        import hashlib
        from datetime import datetime, timezone
        import json
        
        # Use current time if created_at is None
        created_at_str = self.created_at.isoformat() if self.created_at else datetime.now(timezone.utc).isoformat()
        # Include chain_effects_json in hash computation for complete block representation
        block_data = {
            "action_type": self.action_type,
            "actor_user_id": self.actor_user_id,
            "block_number": self.block_number,
            "created_at": created_at_str,
            "payload_json": self.payload_json,
            "chain_effects_json": self.chain_effects_json,
            "prev_hash": self.prev_hash
        }
        block_string = json.dumps(block_data, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()
    
    def add_chain_effect(self, effect_type, details):
        """Add a chain effect (transaction IDs, burns, etc)"""
        if self.chain_effects_json is None:
            self.chain_effects_json = {'effects': []}
        elif 'effects' not in self.chain_effects_json:
            self.chain_effects_json['effects'] = []
        self.chain_effects_json['effects'].append({
            'type': effect_type,
            'details': details,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })

    def generate_confirmation_hash(self):
        """Generate confirmation hash for linking to next action/upload block"""
        import hashlib
        confirmation_string = f"{self.id}{self.block_hash}{self.created_at.isoformat() if self.created_at else ''}"
        self.confirmation_hash = hashlib.sha256(confirmation_string.encode()).hexdigest()
        return self.confirmation_hash

# Database event listener to automatically create BlockModel entries for ActionBlocks
@sqlalchemy_event.listens_for(ActionBlock, 'after_insert')
def create_block_model_for_actionblock(mapper, connection, target):
    """Automatically create BlockModel entry when ActionBlock is inserted"""
    try:
        from sqlalchemy import text
        
        # Get the next index for BlockModel
        result = connection.execute(
            text("SELECT MAX(`index`) FROM blocks")
        )
        last_index = result.scalar()
        next_index = (last_index + 1) if last_index else 1
        
        # Create BlockModel entry with action block data
        block_data = json.dumps({
            'action_type': target.action_type,
            'actor_user_id': target.actor_user_id,
            'target_user_id': target.target_user_id,
            'payload': target.payload_json,
            'chain_effects': target.chain_effects_json,
            'actionblock_id': target.id,
            'actionblock_hash': target.block_hash,
            'confirmation_hash': target.confirmation_hash,
            'previous_confirmation_hash': target.previous_confirmation_hash
        })
        
        connection.execute(
            text("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, hash, nonce, block_type, user_id)
                VALUES (:index, :timestamp, :data, :previous_hash, :hash, :nonce, :block_type, :user_id)
            """),
            {
                'index': next_index,
                'timestamp': target.created_at,
                'data': block_data,
                'previous_hash': target.prev_hash,
                'hash': target.block_hash,
                'nonce': target.block_number,
                'block_type': f'action_{target.action_type.lower()}',
                'user_id': target.actor_user_id
            }
        )
        
    except Exception as e:
        print(f"Warning: Failed to create BlockModel entry for ActionBlock {target.id}: {e}")

# Database event listener to automatically create BlockModel entries for TrackBlocks
@sqlalchemy_event.listens_for(TrackBlock, 'after_insert')
def create_block_model_for_trackblock(mapper, connection, target):
    """Automatically create BlockModel entry when TrackBlock is inserted"""
    try:
        from sqlalchemy import text
        
        # Get the next index for BlockModel
        result = connection.execute(
            text("SELECT MAX(`index`) FROM blocks")
        )
        last_index = result.scalar()
        next_index = (last_index + 1) if last_index else 1
        
        # Create BlockModel entry with track block data
        block_data = json.dumps({
            'track_id': target.track_id,
            'title': target.title,
            'genre': target.genre,
            'artistname': target.artistname,
            'listenings': target.listenings,
            'playtime': target.playtime,
            'like_count': target.like_count,
            'boost_count': target.boost_count,
            'track_followers_count': target.track_followers_count,
            'downloads_count': target.downloads_count,
            'comment_count': target.comment_count,
            'mccc': target.mccc,
            'fuel': target.fuel,
            'gas': target.gas,
            'roi': target.roi,
            'progression_json': target.progression_json,
            'attraction_score': target.attraction_score,
            'total_mccc': target.total_mccc,
            'total_fuel': target.total_fuel,
            'total_gas': target.total_gas,
            'trackblock_id': target.id,
            'trackblock_hash': target.block_hash,
            'confirmation_hash': target.confirmation_hash,
            'previous_confirmation_hash': target.previous_confirmation_hash,
            'type': target.type
        })
        
        connection.execute(
            text("""
                INSERT INTO blocks (`index`, timestamp, data, previous_hash, hash, nonce, block_type, user_id, track_id)
                VALUES (:index, :timestamp, :data, :previous_hash, :hash, :nonce, :block_type, :user_id, :track_id)
            """),
            {
                'index': next_index,
                'timestamp': target.timestamp,
                'data': block_data,
                'previous_hash': target.previous_hash,
                'hash': target.block_hash,
                'nonce': target.nonce,
                'block_type': f'track_{target.type.lower()}' if target.type else 'track_upload',
                'user_id': None,  # TrackBlocks don't have a direct user_id
                'track_id': target.track_id
            }
        )
        
    except Exception as e:
        print(f"Warning: Failed to create BlockModel entry for TrackBlock {target.id}: {e}")

    def to_dict(self):
        """Serialize block for API responses"""
        return {
            'id': self.id,
            'block_hash': self.block_hash,
            'prev_hash': self.prev_hash,
            'block_number': self.block_number,
            'action_type': self.action_type,
            'actor_user_id': self.actor_user_id,
            'target_user_id': self.target_user_id,
            'payload': self.payload_json,
            'chain_effects': self.chain_effects_json,
            'confirmation_hash': self.confirmation_hash,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_irreversible': self.is_irreversible,
            'color': self.color
        }
    
    def __repr__(self):
        return f'<ActionBlock {self.block_number}: {self.action_type} by user {self.actor_user_id}>'

# tracks relationship removed to avoid conflicts - use direct query instead

class TrackSubBlock(db.Model):
    __tablename__ = 'tracksubblock'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    block_id = db.Column(db.BigInteger, db.ForeignKey('trackblock.id'), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    genre = db.Column(db.String(100))
    artistname = db.Column(db.String(100), nullable=False)

    rank = db.Column(db.Integer, nullable=False)  # 1 to 13, based on activity
    attraction_score = db.Column(db.Float, nullable=True)

    # Snapshotted at block creation
    listenings = db.Column(db.Integer, default=0)
    playtime = db.Column(db.BigInteger, default=0)
    likes = db.Column(db.Integer, default=0)
    boosts = db.Column(db.Integer, default=0)
    track_follows = db.Column(db.Integer, default=0)
    downloads = db.Column(db.Integer, default=0)
    comments = db.Column(db.Integer, default=0)

    mccc = db.Column(db.Float, default=0.0)
    fuel = db.Column(db.Float, default=0.0)
    gas = db.Column(db.Float, default=0.0)
    roi = db.Column(db.Float, default=0.0)

    total_mccc = db.Column(db.Float, default=0.0)
    total_fuel = db.Column(db.Float, default=0.0)
    total_gas = db.Column(db.Float, default=0.0)
    roi = db.Column(db.Float, default=0.0)

    progression_json = db.Column(db.JSON, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    previous_hash = db.Column(db.String(256), nullable=True)
    block_hash = db.Column(db.String(256), nullable=True)

    # Relationships
    # block = db.relationship('TrackBlock', backref=db.backref('subblocks', lazy=True, cascade='all, delete-orphan'))  # Temporarily disabled
    # track = db.relationship('Track', backref=db.backref('subblocks', lazy=True))  # Temporarily disabled

    def to_dict(self):
        return {
            'id': self.id,
            'block_id': self.block_id,
            'track_id': self.track_id,
            'attraction_score': float(self.attraction_score or 0),
            'listenings': self.listenings,
            'playtime': self.playtime,
            'likes': self.likes,
            'boosts': self.boosts,
            'track_follows': self.track_follows,
            'downloads': self.downloads,
            'comments': self.comments,
            'mccc': float(self.mccc or 0),
            'fuel': float(self.fuel or 0),
            'gas': float(self.gas or 0),
            'roi': float(self.roi or 0),
            'progression_json': self.progression_json,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'title': self.title,
            'genre': self.genre,
            'artistname': self.artistname,
            'progression_json': self.progression_json or {},
            'rank': self.rank,
        }


class FeatureRequest(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    submitted_by = db.Column(db.String(100), nullable=True)  # Optional user identifier
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

class BugReport(db.Model):
    __tablename__ = "bug_reports"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(
        db.Enum("open", "in_progress", "resolved", "closed", name="bug_status"),
        default="open"
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # user = db.relationship("User", backref=db.backref("bug_reports", cascade='all, delete-orphan')))  # Temporarily disabled

class McCC(db.Model):
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=0.0)  # how much McCC this record represents
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    total_mccc_balance = db.Column(db.Float, default=0.0)


class Advertiser(db.Model):
    __tablename__ = 'advertiser'
    __table_args__ = (
        db.UniqueConstraint('user_id', name='uq_advertiser_user'),
        {'extend_existing': True}
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    brand_name = db.Column(db.String(120), nullable=False)
    website = db.Column(db.String(255))
    description = db.Column(db.Text)
    contact_email = db.Column(db.String(120))
    verified = db.Column(db.Boolean, default=False)

    mccc_spent = db.Column(db.Float, default=0.0)
    fuel_spent = db.Column(db.Float, default=0.0)
    gas_spent = db.Column(db.Float, default=0.0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # user = db.relationship('User', backref=db.backref('advertiser_profile', uselist=False, cascade='all, delete-orphan')))  # Temporarily disabled


class AdvertisingCampaign(db.Model):
    __tablename__ = 'advertising_campaign'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    advertiser_id = db.Column(db.BigInteger, db.ForeignKey('advertiser.id'), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    campaign_name = db.Column(db.String(120), nullable=False)  # Alias for title field
    ad_type = db.Column(db.String(50), default="video")
    content_url = db.Column(db.String(255))
    description = db.Column(db.Text)
    reward_mccc = db.Column(db.Float, default=0.000001)
    reward_fuel = db.Column(db.Float, default=0.0)
    reward_gas = db.Column(db.Float, default=0.0)
    budget_mccc = db.Column(db.Float, default=0.0)
    budget_fuel = db.Column(db.Float, default=0.0)
    budget_gas = db.Column(db.Float, default=0.0)
    total_views = db.Column(db.Integer, default=0)
    max_views = db.Column(db.Integer, default=10000)
    entry_ticket = db.Column(db.String(120), unique=True)
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    region_target = db.Column(db.String(50))
    genre_target = db.Column(db.String(50))
    emoji = db.Column(db.String(10), default="📢")
    reward_mode = db.Column(db.String(32), default="mccc")
    total_seconds_viewed = db.Column(db.Float, default=0.0)
    total_reward_mccc = db.Column(db.Float, default=0.0)
    total_reward_fuel = db.Column(db.Float, default=0.0)
    total_reward_gas = db.Column(db.Float, default=0.0)
    total_aia_points = db.Column(db.Float, default=0.0)
    poster_image_url = db.Column(db.String(255))
    audio_background_url = db.Column(db.String(255))
    ad_genre = db.Column(db.String(80))
    ad_subgenre = db.Column(db.String(120))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # advertiser = db.relationship('Advertiser', backref=db.backref('campaigns', lazy=True, cascade="all, delete-orphan"))  # Temporarily disabled


class AdvertisingView(db.Model):
    __tablename__ = 'advertising_view'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    campaign_id = db.Column(db.BigInteger, db.ForeignKey('advertising_campaign.id'), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    seconds_viewed = db.Column(db.Float, default=0.0)
    reward_mccc = db.Column(db.Float, default=0.0)
    reward_fuel = db.Column(db.Float, default=0.0)
    reward_gas = db.Column(db.Float, default=0.0)
    reward_mode = db.Column(db.String(32), default="mccc")
    tx_id = db.Column(db.BigInteger, db.ForeignKey('transactions.id'), nullable=True)
    subblock_id = db.Column(db.BigInteger, db.ForeignKey('i3_subblock.id'), nullable=True)
    entry_ticket = db.Column(db.String(120))
    verified = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    aia_points = db.Column(db.Float, default=0.0)
    aia_status = db.Column(db.String(20), default="pending")

    # user = db.relationship('User', backref=db.backref('advertising_views', lazy=True, cascade='all, delete-orphan')))  # Temporarily disabled
    # campaign = db.relationship('AdvertisingCampaign', backref=db.backref('views', lazy=True, cascade="all, delete-orphan"))  # Temporarily disabled

class AIAExchange(db.Model):
    __tablename__ = "aia_exchange"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)

    # "viewer" or "creator"
    role = db.Column(db.String(16), nullable=False)

    # "ad_viewer" (watching others) or "ad_creator" (others watching you)
    aia_type = db.Column(db.String(16), nullable=False)

    used_aia = db.Column(db.Float, nullable=False)
    mccc_gain = db.Column(db.Float, nullable=False)
    fuel_gain = db.Column(db.Float, nullable=False)
    gas_gain = db.Column(db.Float, nullable=False)
    burned_mccc = db.Column(db.Float, nullable=False)
    burned_fuel = db.Column(db.Float, nullable=False)
    burned_gas = db.Column(db.Float, nullable=False)

    pentablock_id = db.Column(db.BigInteger, db.ForeignKey("blocks.id"), nullable=True)
    # pentablock = db.relationship("BlockModel", backref="aia_exchanges", foreign_keys=[pentablock_id])  # Temporarily disabled

    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class BlockchainBlock:
    def __init__(
        self,
        index,
        previous_hash,
        transactions,
        subblocks,
        proof,
        block_type='pentablock',
        pentablock_type=None,
        nonce=0,
        creator_id=None
    ):
        self.index = index
        self.timestamp = datetime.utcnow()
        self.transactions = [tx.to_dict() if hasattr(tx, 'to_dict') else tx for tx in transactions]
        self.subblocks = subblocks  # 🎯 contains listening, interactions, etc.
        self.previous_hash = previous_hash
        self.proof = proof  # Typically your PoW nonce or custom consensus value
        self.block_type = block_type
        self.pentablock_type = pentablock_type or block_type
        self.nonce = nonce
        self.creator_id = creator_id or 0  # SYSTEM or real user
        self.hash = self.compute_hash()

    def compute_hash(self):
        block_string = json.dumps({
            'index': self.index,
            'timestamp': self.timestamp.isoformat(),
            'transactions': self.transactions,
            'subblocks': self.subblocks,
            'previous_hash': self.previous_hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'pentablock_type': self.pentablock_type,
            'nonce': self.nonce,
            'creator_id': self.creator_id,
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def to_dict(self):
        return {
            'index': self.index,
            'timestamp': self.timestamp.isoformat(),
            'transactions': self.transactions,
            'subblocks': self.subblocks,
            'previous_hash': self.previous_hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'pentablock_type': self.pentablock_type,
            'nonce': self.nonce,
            'creator_id': self.creator_id,
            'hash': self.hash
        }

    def save_to_db(self):
        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = (latest_block.index + 1) if latest_block else 1

        block_model = BlockModel(
            index=new_index,
            timestamp=self.timestamp,
            previous_hash=self.previous_hash,
            proof=self.proof,
            block_type=self.block_type,
            pentablock_type=self.pentablock_type,
            creator_id=self.creator_id,
            hash=self.hash,
            data=self.to_dict()
        )
        db.session.add(block_model)
        db.session.flush()

        for tx in self.transactions:
            tx_entry = TransactionModel(
                from_user=tx.get('from_user'),
                to_user=tx.get('to_user'),
                track_id=tx.get('track_id'),
                amount=tx.get('amount'),
                tx_type=tx.get('tx_type'),
                timestamp=datetime.fromisoformat(tx.get('timestamp')) if tx.get('timestamp') else None,
                tx_id=tx.get('tx_id'),
                data=json.dumps(tx.get('data')) if isinstance(tx.get('data'), dict) else tx.get('data'),
                user_id=tx.get('user_id'),
            )
            db.session.add(tx_entry)
        db.session.commit()

def save_block_to_db(blockchain_block):
    latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
    new_index = (latest_block.index + 1) if latest_block else 1

    block_model = BlockModel(
        index=new_index,
        timestamp=blockchain_block.timestamp,
        previous_hash=blockchain_block.previous_hash,
        proof=blockchain_block.proof,
        block_type=blockchain_block.block_type,
        pentablock_type=blockchain_block.pentablock_type,
        creator_id=blockchain_block.creator_id,
        hash=blockchain_block.hash,
        data=blockchain_block.to_dict()
    )
    db.session.add(block_model)
    db.session.flush()

    for tx in blockchain_block.transactions:
        tx_entry = TransactionModel(
            from_user=tx.get('from_user'),
            to_user=tx.get('to_user'),
            track_id=tx.get('track_id'),
            amount=tx.get('amount'),
            tx_type=tx.get('tx_type'),
            timestamp=datetime.fromisoformat(tx.get('timestamp')) if tx.get('timestamp') else None,
            tx_id=tx.get('tx_id'),
            data=json.dumps(tx.get('data')) if isinstance(tx.get('data'), dict) else tx.get('data'),
            user_id=tx.get('user_id'),
            block_id=block_model.id
        )
        db.session.add(tx_entry)

    db.session.commit()
    return block_model

PENTABLOCK_THRESHOLDS = {
        "listenings": 13001,
        "interactions": 693,
        "generations": 1131,
        "trades": 313,
        "shop": 103,
    }


def get_pentapool_activity_progress():
    def count_pending(model, filter_by=None):
        query = model.query
        if filter_by:
            query = query.filter_by(**filter_by)
        return query.count()

    progress = {
        "listenings": {
            "count": count_pending(UserListening, {"mined": False}),
            "threshold": PENTABLOCK_THRESHOLDS["listenings"]
        },
        "interactions": {
            "count": count_pending(PInteraction, {"mined": False}) + count_pending(TInteraction, {"mined": False}),
            "threshold": PENTABLOCK_THRESHOLDS["interactions"]
        },
        "generations": {
            "count": count_pending(Generation, {"mined": False}),
            "threshold": PENTABLOCK_THRESHOLDS["generations"]
        },
        "trades": {
            "count": count_pending(Trade, {"mined": False}),
            "threshold": PENTABLOCK_THRESHOLDS["trades"]
        },
        "shop": {
            "count": count_pending(ShopPurchase, {"mined": False}),
            "threshold": PENTABLOCK_THRESHOLDS["shop"]
        },
    }

    for key, data in progress.items():
        threshold = data["threshold"]
        current = data["count"]
        percentage = round((current / threshold) * 100, 2) if threshold else 0.0
        status = "✅ Ready" if current >= threshold else "⏳ Waiting"
        data.update({
            "percentage": percentage,
            "status": status
        })

    return progress


class LiveSessionChat(db.Model):
    """Chat messages for live sessions including SIA interactions"""
    __tablename__ = 'live_session_chat'
    __table_args__ = (
        {'extend_existing': True}
    )
    
    id = Column(BigInteger, primary_key=True)
    session_id = Column(BigInteger, nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    message_type = Column(String(20), nullable=False, default='text')  # 'text', 'sia', 'system'
    interaction_type = Column(String(20), nullable=True)  # 'love', 'boost', 'tip'
    resource_type = Column(String(10), nullable=True)  # 'MCCC', 'FUEL', 'GAS'
    amount = Column(DECIMAL(20, 8), nullable=True)
    message = Column(Text, nullable=True)
    username = Column(String(100), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    # Note: Relationships commented out to avoid User model conflicts
    # user = db.relationship('User', backref=db.backref('chat_messages', lazy='dynamic'))
    # session = db.relationship('LiveSession', backref=db.backref('chat_messages', lazy='dynamic'))
    
    def to_dict(self):
        """Convert chat message to dictionary for JSON response"""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'user_id': self.user_id,
            'username': self.username,
            'message_type': self.message_type,
            'interaction_type': self.interaction_type,
            'resource_type': self.resource_type,
            'amount': float(self.amount) if self.amount else None,
            'message': self.message,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'is_deleted': self.is_deleted
        }
    
    @classmethod
    def create_sia_message(cls, session_id, user_id, username, interaction_type, resource_type, amount, message=None):
        """Create a SIA chat message"""
        sia_message = cls(
            session_id=session_id,
            user_id=user_id,
            username=username,
            message_type='sia',
            interaction_type=interaction_type,
            resource_type=resource_type,
            amount=amount,
            message=message or f"Sent {interaction_type} with {resource_type}"
        )
        db.session.add(sia_message)
        return sia_message
    
    @classmethod
    def get_session_messages(cls, session_id, limit=50, offset=0):
        """Get chat messages for a session"""
        return cls.query.filter_by(
            session_id=session_id,
            is_deleted=False
        ).order_by(cls.timestamp.desc()).offset(offset).limit(limit).all()
    
    @classmethod
    def get_session_messages_since(cls, session_id, since_timestamp):
        """Get chat messages since a specific timestamp"""
        return cls.query.filter(
            cls.session_id == session_id,
            cls.timestamp >= since_timestamp,
            cls.is_deleted == False
        ).order_by(cls.timestamp.asc()).all()


class CampaignRating(db.Model):
    __tablename__ = 'campaign_rating'
    __table_args__ = (
        {'extend_existing': True}
    )
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    campaign_id = db.Column(db.BigInteger, nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Useri3Lockchain Models
class UserI3Profile(db.Model):
    __tablename__ = 'user_i3_profile'
    __table_args__ = {'extend_existing': True}
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), primary_key=True)
    primary_role = db.Column(db.String(50), nullable=False, default='Fan')
    i3_code = db.Column(db.Integer, nullable=False, default=13)
    state = db.Column(db.String(50), nullable=False, default='active')  # active, blackout, probation, verified
    trust_score = db.Column(db.Float, nullable=False, default=1.0)
    permissions = db.Column(db.JSON, nullable=True)  # Permission flags
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship to User
    user = db.relationship('User', backref=db.backref('i3_profile', uselist=False, cascade='all, delete-orphan'))
    
    def to_dict(self):
        return {
            'user_id': self.user_id,
            'primary_role': self.primary_role,
            'i3_code': self.i3_code,
            'state': self.state,
            'trust_score': self.trust_score,
            'permissions': self.permissions,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class UserI3Block(db.Model):
    __tablename__ = 'user_i3_block'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    event_type = db.Column(db.String(50), nullable=False)  # role_change, state_change, trust_update, permission_update
    old_value = db.Column(db.JSON, nullable=True)
    new_value = db.Column(db.JSON, nullable=True)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    previous_hash = db.Column(db.String(255), nullable=True)
    hash = db.Column(db.String(255), nullable=True)
    
    # Relationship to User
    user = db.relationship('User', backref=db.backref('i3_blocks', lazy='dynamic', cascade='all, delete-orphan'))
    
    def compute_hash(self):
        """Compute block hash based on content"""
        import hashlib
        block_string = f"{self.user_id}{self.event_type}{str(self.old_value)}{str(self.new_value)}{self.reason}{self.created_at}{self.previous_hash}"
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'event_type': self.event_type,
            'old_value': self.old_value,
            'new_value': self.new_value,
            'reason': self.reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'previous_hash': self.previous_hash,
            'hash': self.hash
        }


class UserNotificationPreference(db.Model):
    """Per-user I³ Radio inbox + delivery channel preferences."""

    __tablename__ = "user_notification_preferences"
    __table_args__ = {"extend_existing": True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("user.id"), nullable=False, unique=True, index=True
    )
    category_prefs = db.Column(JSON, nullable=False, default=dict)
    browser_notifications = db.Column(db.Boolean, default=False, nullable=False)
    push_notifications = db.Column(db.Boolean, default=False, nullable=False)
    email_newsletter = db.Column(db.Boolean, default=False, nullable=False)
    onboarding_completed = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def __repr__(self):
        return f"<UserNotificationPreference user_id={self.user_id}>"


class UserProfileVisibilityPreference(db.Model):
    """Per-user profile membership & non-private economics visibility per audience role."""

    __tablename__ = "user_profile_visibility_preferences"
    __table_args__ = {"extend_existing": True}

    id = db.Column(
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("user.id"), nullable=False, unique=True, index=True
    )
    general_mode = db.Column(db.String(32), nullable=False, default="public_all")
    audience_prefs = db.Column(JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def __repr__(self):
        return f"<UserProfileVisibilityPreference user_id={self.user_id} mode={self.general_mode}>"


class UserPushToken(db.Model):
    """Expo push token for MusicChaini3Mobile."""

    __tablename__ = "user_push_tokens"
    __table_args__ = {"extend_existing": True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True
    )
    expo_push_token = db.Column(db.String(255), nullable=False, unique=True, index=True)
    platform = db.Column(db.String(16), nullable=False, default="unknown")
    device_label = db.Column(db.String(128), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def __repr__(self):
        return f"<UserPushToken user_id={self.user_id} active={self.is_active}>"


class UserRoleMixture(db.Model):
    """
    Dynamic role composition r_u = (r_c, r_k, r_f)
    
    Stores the evolving role mixture for each user.
    """
    __tablename__ = 'user_role_mixture'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    creator_weight = db.Column(db.Float, nullable=False, default=0.33)  # r_c
    contributor_weight = db.Column(db.Float, nullable=False, default=0.34)  # r_k
    fan_weight = db.Column(db.Float, nullable=False, default=0.33)  # r_f
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Relationship to User
    user = db.relationship('User', backref=db.backref('role_mixtures', lazy='dynamic', cascade='all, delete-orphan'))
    
    @validates('creator_weight', 'contributor_weight', 'fan_weight')
    def validate_weights(self, key, value):
        """Ensure weights are non-negative"""
        if value < 0:
            raise ValueError(f"{key} must be non-negative")
        return value
    
    def normalize_weights(self):
        """Normalize weights to sum to 1"""
        total = self.creator_weight + self.contributor_weight + self.fan_weight
        if total > 0:
            self.creator_weight /= total
            self.contributor_weight /= total
            self.fan_weight /= total
    
    def get_dominant_role(self) -> str:
        """Get the dominant role"""
        weights = {
            'creator': self.creator_weight,
            'contributor': self.contributor_weight,
            'fan': self.fan_weight
        }
        return max(weights, key=weights.get)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'creator_weight': self.creator_weight,
            'contributor_weight': self.contributor_weight,
            'fan_weight': self.fan_weight,
            'dominant_role': self.get_dominant_role(),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class UserResourceProjection(db.Model):
    """
    Resource tensor R(u,t) = (M_u, F_u, G_u)
    
    Stores thermodynamic resource projections for each user.
    """
    __tablename__ = 'user_resource_projection'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    mccc = db.Column(db.Float, nullable=False, default=0.0)  # Structural value density
    fuel = db.Column(db.Float, nullable=False, default=0.0)  # Exploratory propagation energy
    gas = db.Column(db.Float, nullable=False, default=0.0)  # Local perturbation capacity
    
    # Projection coefficients
    creator_projection = db.Column(db.Float, nullable=False, default=0.0)
    contributor_projection = db.Column(db.Float, nullable=False, default=0.0)
    fan_projection = db.Column(db.Float, nullable=False, default=0.0)
    
    # Efficiency metrics
    influence_efficiency = db.Column(db.Float, nullable=False, default=1.0)  # η(u)
    entropy_penalty = db.Column(db.Float, nullable=False, default=0.0)  # Ξ(u)
    
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Relationship to User
    user = db.relationship('User', backref=db.backref('resource_projections', lazy='dynamic', cascade='all, delete-orphan'))
    
    def get_total_resources(self) -> float:
        """Get total resource magnitude"""
        return self.mccc + self.fuel + self.gas
    
    def get_resource_ratio(self) -> tuple:
        """Get normalized resource ratios"""
        total = self.get_total_resources()
        if total == 0:
            return (0.0, 0.0, 0.0)
        return (self.mccc / total, self.fuel / total, self.gas / total)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'mccc': self.mccc,
            'fuel': self.fuel,
            'gas': self.gas,
            'total_resources': self.get_total_resources(),
            'resource_ratio': self.get_resource_ratio(),
            'creator_projection': self.creator_projection,
            'contributor_projection': self.contributor_projection,
            'fan_projection': self.fan_projection,
            'influence_efficiency': self.influence_efficiency,
            'entropy_penalty': self.entropy_penalty,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class UserInfluenceGeometry(db.Model):
    """
    Influence geometry metrics from latent field analysis.
    
    Stores physical contributions: C(u), T(u), R(u), H(u), Ψ(u)
    """
    __tablename__ = 'user_influence_geometry'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    creation = db.Column(db.Float, nullable=False, default=0.0)  # C(u) - novelty generation
    persistence = db.Column(db.Float, nullable=False, default=0.0)  # T(u) - trajectory stability
    resonance = db.Column(db.Float, nullable=False, default=0.0)  # R(u) - connectivity, coherence
    exploration_entropy = db.Column(db.Float, nullable=False, default=0.0)  # H(u) - exploration diversity
    coherence = db.Column(db.Float, nullable=False, default=0.0)  # Ψ(u) - traversal quality
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Relationship to User
    user = db.relationship('User', backref=db.backref('influence_geometries', lazy='dynamic', cascade='all, delete-orphan'))
    
    def to_vector(self) -> list:
        """Convert to vector for computation"""
        return [self.creation, self.persistence, self.resonance, 
                self.exploration_entropy, self.coherence]
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'creation': self.creation,
            'persistence': self.persistence,
            'resonance': self.resonance,
            'exploration_entropy': self.exploration_entropy,
            'coherence': self.coherence,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class SystemExchangeRates(db.Model):
    """
    Dynamic exchange rates between resources.
    
    Stores emergent exchange rates based on scarcity pressure.
    """
    __tablename__ = 'system_exchange_rates'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    mccc_to_fuel = db.Column(db.Float, nullable=False, default=1.0)  # P_M/F
    fuel_to_gas = db.Column(db.Float, nullable=False, default=1.0)  # P_F/G
    mccc_to_gas = db.Column(db.Float, nullable=False, default=1.0)  # P_M/G
    
    # Supply tensors
    mccc_supply = db.Column(db.Float, nullable=False, default=0.0)  # Σ_M
    fuel_supply = db.Column(db.Float, nullable=False, default=0.0)  # Σ_F
    gas_supply = db.Column(db.Float, nullable=False, default=0.0)  # Σ_G
    
    # Demand tensors
    mccc_demand = db.Column(db.Float, nullable=False, default=0.0)  # D_M
    fuel_demand = db.Column(db.Float, nullable=False, default=0.0)  # D_F
    gas_demand = db.Column(db.Float, nullable=False, default=0.0)  # D_G
    
    # System phase
    system_phase = db.Column(db.String(50), nullable=False, default='transition')  # stable_attractor, exploration, chaotic_bifurcation, transition
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'mccc_to_fuel': self.mccc_to_fuel,
            'fuel_to_gas': self.fuel_to_gas,
            'mccc_to_gas': self.mccc_to_gas,
            'mccc_supply': self.mccc_supply,
            'fuel_supply': self.fuel_supply,
            'gas_supply': self.gas_supply,
            'mccc_demand': self.mccc_demand,
            'fuel_demand': self.fuel_demand,
            'gas_demand': self.gas_demand,
            'system_phase': self.system_phase,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class FieldTopologyMetrics(db.Model):
    """
    Global field topology metrics.
    
    Stores S(Z), B(Z), E(Z), ΔZ_u for system-wide analysis.
    """
    __tablename__ = 'field_topology_metrics'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    stability_landscape = db.Column(db.Float, nullable=False, default=0.0)  # S(Z)
    bifurcation_pressure = db.Column(db.Float, nullable=False, default=0.0)  # B(Z)
    global_entropy = db.Column(db.Float, nullable=False, default=0.0)  # E(Z)
    user_deformation = db.Column(db.Float, nullable=False, default=0.0)  # ΔZ_u
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def get_system_phase(self) -> str:
        """Determine current system phase"""
        if self.stability_landscape > 0.7 and self.bifurcation_pressure < 0.3:
            return 'stable_attractor'
        elif self.global_entropy > 0.6 and self.stability_landscape < 0.5:
            return 'exploration'
        elif self.bifurcation_pressure > 0.6:
            return 'chaotic_bifurcation'
        else:
            return 'transition'
    
    def to_dict(self):
        return {
            'id': self.id,
            'stability_landscape': self.stability_landscape,
            'bifurcation_pressure': self.bifurcation_pressure,
            'global_entropy': self.global_entropy,
            'user_deformation': self.user_deformation,
            'system_phase': self.get_system_phase(),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class PredictedResourceState(db.Model):
    """
    Predictive Thermodynamic Credit Assignment Model
    
    Implements R^(u,t+τ) = E[R_{t+τ} | Φ_t]
    
    3-State Resource System:
    1. Potential: Predicted but unrealized (latent)
    2. Active: Usable but reversible (confidence-weighted)
    3. Settled: Topology-confirmed (permanent)
    
    Core Equation:
    R_effective = R_settled + Γ · R_future
    
    Where Γ = P(future topology persistence)
    """
    __tablename__ = 'predicted_resource_state'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=True, index=True)
    
    # Resource States
    potential_mccc = db.Column(db.Float, nullable=False, default=0.0)  # Predicted MCCC
    potential_fuel = db.Column(db.Float, nullable=False, default=0.0)  # Predicted Fuel
    potential_gas = db.Column(db.Float, nullable=False, default=0.0)  # Predicted Gas
    
    active_mccc = db.Column(db.Float, nullable=False, default=0.0)  # Usable MCCC
    active_fuel = db.Column(db.Float, nullable=False, default=0.0)  # Usable Fuel
    active_gas = db.Column(db.Float, nullable=False, default=0.0)  # Usable Gas
    
    settled_mccc = db.Column(db.Float, nullable=False, default=0.0)  # Confirmed MCCC
    settled_fuel = db.Column(db.Float, nullable=False, default=0.0)  # Confirmed Fuel
    settled_gas = db.Column(db.Float, nullable=False, default=0.0)  # Confirmed Gas
    
    # Confidence Dynamics
    confidence = db.Column(db.Float, nullable=False, default=0.0)  # Γ = P(future topology persistence)
    confidence_history = db.Column(db.Text, nullable=True)  # JSON array of confidence values
    
    # Prediction Metadata
    realization_horizon = db.Column(db.Integer, nullable=False, default=3600)  # Seconds until settlement
    structural_probability = db.Column(db.Float, nullable=False, default=0.0)  # P(topology stabilization)
    
    # Field Predictions
    predicted_attractor_formation = db.Column(db.Float, nullable=False, default=0.0)
    predicted_replay_persistence = db.Column(db.Float, nullable=False, default=0.0)
    predicted_routing_dependence = db.Column(db.Float, nullable=False, default=0.0)
    predicted_coherence_stabilization = db.Column(db.Float, nullable=False, default=0.0)
    
    # State Management
    state = db.Column(db.String(20), nullable=False, default='potential')  # potential, active, settled, decayed
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    activated_at = db.Column(db.DateTime, nullable=True)
    settled_at = db.Column(db.DateTime, nullable=True)
    decayed_at = db.Column(db.DateTime, nullable=True)
    
    # Decay Tracking
    decay_rate = db.Column(db.Float, nullable=False, default=0.0)
    decay_reason = db.Column(db.String(100), nullable=True)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('predicted_resources', lazy='dynamic', cascade='all, delete-orphan'))
    track = db.relationship('Track', backref=db.backref('predicted_resources', lazy='dynamic', cascade='all, delete-orphan'))
    
    def get_effective_resources(self) -> dict:
        """
        Compute effective resources: R_effective = R_settled + Γ · R_active
        
        This is the actual usable resource balance.
        """
        effective_mccc = self.settled_mccc + self.confidence * self.active_mccc
        effective_fuel = self.settled_fuel + self.confidence * self.active_fuel
        effective_gas = self.settled_gas + self.confidence * self.active_gas
        
        return {
            'mccc': effective_mccc,
            'fuel': effective_fuel,
            'gas': effective_gas,
            'total': effective_mccc + effective_fuel + effective_gas
        }
    
    def get_total_potential(self) -> float:
        """Get total potential resources"""
        return self.potential_mccc + self.potential_fuel + self.potential_gas
    
    def get_total_active(self) -> float:
        """Get total active resources"""
        return self.active_mccc + self.active_fuel + self.active_gas
    
    def get_total_settled(self) -> float:
        """Get total settled resources"""
        return self.settled_mccc + self.settled_fuel + self.settled_gas
    
    def activate(self, confidence_threshold: float = 0.5) -> bool:
        """
        Activate potential resources if confidence exceeds threshold.
        
        Returns True if activation occurred.
        """
        if self.state == 'potential' and self.confidence >= confidence_threshold:
            self.state = 'active'
            self.active_mccc = self.potential_mccc
            self.active_fuel = self.potential_fuel
            self.active_gas = self.potential_gas
            self.activated_at = datetime.utcnow()
            return True
        return False
    
    def settle(self, stability_threshold: float = 0.7) -> bool:
        """
        Settle active resources if topology stabilizes.
        
        Returns True if settlement occurred.
        """
        if self.state == 'active' and self.structural_probability >= stability_threshold:
            self.state = 'settled'
            self.settled_mccc = self.active_mccc
            self.settled_fuel = self.active_fuel
            self.settled_gas = self.active_gas
            self.active_mccc = 0.0
            self.active_fuel = 0.0
            self.active_gas = 0.0
            self.settled_at = datetime.utcnow()
            return True
        return False
    
    def decay(self, reason: str = 'low_confidence') -> None:
        """
        Decay resources when prediction fails.
        
        Resources evaporate based on confidence and decay rate.
        """
        if self.state in ['potential', 'active']:
            self.state = 'decayed'
            self.decayed_at = datetime.utcnow()
            self.decay_reason = reason
            
            # Evaporate resources
            decay_factor = 1.0 - self.decay_rate
            self.potential_mccc *= decay_factor
            self.potential_fuel *= decay_factor
            self.potential_gas *= decay_factor
            self.active_mccc *= decay_factor
            self.active_fuel *= decay_factor
            self.active_gas *= decay_factor
    
    def update_confidence(self, new_confidence: float) -> None:
        """
        Update confidence with history tracking.
        
        Confidence evolves based on observed topology stability.
        """
        # Update history
        import json
        history = json.loads(self.confidence_history) if self.confidence_history else []
        history.append({
            'confidence': new_confidence,
            'timestamp': datetime.utcnow().isoformat()
        })
        self.confidence_history = json.dumps(history[-100:])  # Keep last 100
        
        # Update current confidence
        self.confidence = new_confidence
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'track_id': self.track_id,
            'potential': {
                'mccc': self.potential_mccc,
                'fuel': self.potential_fuel,
                'gas': self.potential_gas,
                'total': self.get_total_potential()
            },
            'active': {
                'mccc': self.active_mccc,
                'fuel': self.active_fuel,
                'gas': self.active_gas,
                'total': self.get_total_active()
            },
            'settled': {
                'mccc': self.settled_mccc,
                'fuel': self.settled_fuel,
                'gas': self.settled_gas,
                'total': self.get_total_settled()
            },
            'effective': self.get_effective_resources(),
            'confidence': self.confidence,
            'structural_probability': self.structural_probability,
            'realization_horizon': self.realization_horizon,
            'state': self.state,
            'predictions': {
                'attractor_formation': self.predicted_attractor_formation,
                'replay_persistence': self.predicted_replay_persistence,
                'routing_dependence': self.predicted_routing_dependence,
                'coherence_stabilization': self.predicted_coherence_stabilization
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'activated_at': self.activated_at.isoformat() if self.activated_at else None,
            'settled_at': self.settled_at.isoformat() if self.settled_at else None,
            'decayed_at': self.decayed_at.isoformat() if self.decayed_at else None
        }


class TrackFollowResonance(db.Model):
    """Accumulated follow resonance → activatable crystals (103 points = 1 charge)."""
    __tablename__ = 'track_follow_resonance'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, unique=True, index=True)
    creator_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    resonance_points = db.Column(db.BigInteger, default=0, nullable=False)
    charges_available = db.Column(db.Integer, default=0, nullable=False)
    charges_activated_total = db.Column(db.Integer, default=0, nullable=False)
    last_activation = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'track_id': self.track_id,
            'creator_id': self.creator_id,
            'resonance_points': int(self.resonance_points or 0),
            'charges_available': int(self.charges_available or 0),
            'charges_activated_total': int(self.charges_activated_total or 0),
            'progress_to_next': int(self.resonance_points or 0) % 103,
            'threshold': 103,
            'last_activation': self.last_activation.isoformat() if self.last_activation else None,
        }


class TrackHunterPosition(db.Model):
    """Early-follow discovery position for rank-gain hunter rewards."""
    __tablename__ = 'track_hunter_position'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'track_id', name='uq_hunter_user_track'),
        {'extend_existing': True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    entered_rank = db.Column(db.Integer, nullable=False)
    entered_weight = db.Column(db.Float, default=0.0, nullable=False)
    best_rank_seen = db.Column(db.Integer, nullable=True)
    reward_mccc_claimed = db.Column(db.Numeric(24, 12), default=Decimal('0'))
    reward_pending_mccc = db.Column(db.Numeric(24, 12), default=Decimal('0'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_evaluated_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'user_id': self.user_id,
            'track_id': self.track_id,
            'entered_rank': self.entered_rank,
            'entered_weight': float(self.entered_weight or 0),
            'best_rank_seen': self.best_rank_seen,
            'reward_pending_mccc': float(self.reward_pending_mccc or 0),
            'reward_mccc_claimed': float(self.reward_mccc_claimed or 0),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }


class TrackPressureState(db.Model):
    """Boom pressure field — attention physics per track."""
    __tablename__ = 'track_pressure_state'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, unique=True, index=True)
    pressure = db.Column(db.Float, default=0.0, nullable=False)
    momentum = db.Column(db.Float, default=0.0, nullable=False)
    heat_state = db.Column(db.String(32), default='dormant', nullable=False)
    glow_intensity = db.Column(db.Float, default=0.0, nullable=False)
    pressure_mccc_emitted = db.Column(db.Float, default=0.0, nullable=False)
    last_update = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_api_dict(self) -> dict:
        return {
            'track_id': self.track_id,
            'pressure': round(float(self.pressure or 0), 6),
            'momentum': round(float(self.momentum or 0), 8),
            'heat': self.heat_state or 'dormant',
            'heat_state': self.heat_state or 'dormant',
            'glow': round(float(self.glow_intensity or 0), 6),
            'glow_intensity': round(float(self.glow_intensity or 0), 6),
            'pressure_mccc_emitted': round(float(self.pressure_mccc_emitted or 0), 12),
            'last_update': self.last_update.isoformat() if self.last_update else None,
        }


class NeuralTrackNode(db.Model):
    """NEL L1/L2 — per-track activation + regime."""
    __tablename__ = 'neural_track_node'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, unique=True, index=True)
    activation = db.Column(db.Float, default=0.0, nullable=False)
    latent_pressure = db.Column(db.Float, default=0.0, nullable=False)
    ghost_echo = db.Column(db.Float, default=0.0, nullable=False)
    decay_sigma = db.Column(db.Float, default=0.008, nullable=False)
    influence_in = db.Column(db.Float, default=0.0, nullable=False)
    influence_out = db.Column(db.Float, default=0.0, nullable=False)
    regime = db.Column(db.String(32), default='dormant', nullable=False)
    neural_mccc_emitted = db.Column(db.Float, default=0.0, nullable=False)
    last_event_at = db.Column(db.DateTime, nullable=True)
    last_decay_at = db.Column(db.DateTime, nullable=True)


class NeuralInfluenceEdge(db.Model):
    """NEL L3 — cross-track propagation edge."""
    __tablename__ = 'neural_influence_edge'
    __table_args__ = (
        db.UniqueConstraint('source_track_id', 'target_track_id', name='uq_neural_influence_edge'),
        {'extend_existing': True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    source_track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    target_track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    weight = db.Column(db.Float, default=0.5, nullable=False)
    propagation_count = db.Column(db.Integer, default=0, nullable=False)
    last_pulse = db.Column(db.Float, default=0.0, nullable=False)
    last_pulse_at = db.Column(db.DateTime, nullable=True)


class NeuralGhostSignal(db.Model):
    """NEL L4 — phantom listener / ghost attention field."""
    __tablename__ = 'neural_ghost_signal'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, unique=True, index=True)
    ghost_listeners = db.Column(db.Float, default=0.0, nullable=False)
    phantom_pressure = db.Column(db.Float, default=0.0, nullable=False)
    validated_listeners = db.Column(db.Integer, default=0, nullable=False)
    last_pulse_at = db.Column(db.DateTime, nullable=True)


class UserTrustLedgerBlock(db.Model):
    """Derived TrustLedger layer over UserChain — daily trust state per user."""
    __tablename__ = 'user_trust_ledger_block'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'block_index', name='uq_trust_ledger_user_index'),
        {'extend_existing': True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False, index=True)
    block_index = db.Column(db.Integer, nullable=False)
    window_days = db.Column(db.Integer, nullable=False, default=13)
    timestamp_start = db.Column(db.DateTime, nullable=False)
    timestamp_end = db.Column(db.DateTime, nullable=False)

    listens = db.Column(db.Integer, default=0, nullable=False)
    likes = db.Column(db.Integer, default=0, nullable=False)
    boosts = db.Column(db.Integer, default=0, nullable=False)
    uploads = db.Column(db.Integer, default=0, nullable=False)
    interactions = db.Column(db.Integer, default=0, nullable=False)

    delta_mccc = db.Column(db.Float, default=0.0, nullable=False)
    delta_fuel = db.Column(db.Float, default=0.0, nullable=False)
    delta_gas = db.Column(db.Float, default=0.0, nullable=False)

    engagement_stability = db.Column(db.Float, default=0.0, nullable=False)
    economic_coherence = db.Column(db.Float, default=0.0, nullable=False)
    chain_alignment = db.Column(db.Float, default=0.0, nullable=False)
    interaction_reciprocity = db.Column(db.Float, default=0.0, nullable=False)
    verification_score = db.Column(db.Float, default=0.0, nullable=False)

    trust_score = db.Column(db.Float, default=0.0, nullable=False)
    trust_momentum = db.Column(db.Float, default=0.0, nullable=False)
    trust_tier = db.Column(db.Integer, default=4, nullable=False)
    trust_tier_label = db.Column(db.String(64), nullable=True)
    triad_roles = db.Column(db.JSON, nullable=True)
    anomaly_flags = db.Column(db.JSON, nullable=True)

    block_hash = db.Column(db.String(64), nullable=True)
    previous_hash = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'block_index': self.block_index,
            'window_days': self.window_days,
            'timestamp_start': self.timestamp_start.isoformat() if self.timestamp_start else None,
            'timestamp_end': self.timestamp_end.isoformat() if self.timestamp_end else None,
            'listens': int(self.listens or 0),
            'likes': int(self.likes or 0),
            'boosts': int(self.boosts or 0),
            'uploads': int(self.uploads or 0),
            'interactions': int(self.interactions or 0),
            'delta_mccc': float(self.delta_mccc or 0),
            'delta_fuel': float(self.delta_fuel or 0),
            'delta_gas': float(self.delta_gas or 0),
            'engagement_stability': round(float(self.engagement_stability or 0), 4),
            'economic_coherence': round(float(self.economic_coherence or 0), 4),
            'chain_alignment': round(float(self.chain_alignment or 0), 4),
            'interaction_reciprocity': round(float(self.interaction_reciprocity or 0), 4),
            'verification_score': round(float(self.verification_score or 0), 4),
            'trust_score': round(float(self.trust_score or 0), 4),
            'trust_momentum': round(float(self.trust_momentum or 0), 4),
            'trust_tier': int(self.trust_tier or 4),
            'trust_tier_label': self.trust_tier_label,
            'triad_roles': self.triad_roles or [],
            'anomaly_flags': self.anomaly_flags or [],
            'block_hash': self.block_hash,
            'previous_hash': self.previous_hash,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class MatrixChroniclePage(db.Model):
    """Layer 2 — immutable Top-313 snapshot (one Chronicle page)."""
    __tablename__ = 'matrix_chronicle_page'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    page_number = db.Column(db.Integer, nullable=False, unique=True, index=True)
    captured_at = db.Column(db.DateTime, nullable=False, index=True)
    built_at_iso = db.Column(db.String(64), nullable=True)
    entry_count = db.Column(db.Integer, default=313, nullable=False)
    snapshot_hash = db.Column(db.String(64), nullable=True)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'page_number': self.page_number,
            'captured_at': self.captured_at.isoformat() if self.captured_at else None,
            'built_at_iso': self.built_at_iso,
            'entry_count': int(self.entry_count or 0),
            'snapshot_hash': self.snapshot_hash,
        }


class MatrixChronicleEntry(db.Model):
    """One track row on a Chronicle page."""
    __tablename__ = 'matrix_chronicle_entry'
    __table_args__ = (
        db.UniqueConstraint('page_id', 'track_id', name='uq_chronicle_page_track'),
        db.Index('ix_chronicle_entry_track_page', 'track_id', 'page_id'),
        {'extend_existing': True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    page_id = db.Column(db.BigInteger, db.ForeignKey('matrix_chronicle_page.id'), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    rank = db.Column(db.Integer, nullable=False)
    weight_score = db.Column(db.Float, default=0.0, nullable=False)
    thermo_combo_score = db.Column(db.Float, default=0.0, nullable=False)
    listenings = db.Column(db.BigInteger, default=0, nullable=False)
    listeners = db.Column(db.Integer, default=0, nullable=False)
    likes = db.Column(db.Integer, default=0, nullable=False)
    boosts = db.Column(db.Integer, default=0, nullable=False)

    def to_dict(self) -> dict:
        return {
            'page_id': self.page_id,
            'track_id': self.track_id,
            'rank': self.rank,
            'weight_score': float(self.weight_score or 0),
            'thermo_combo_score': float(self.thermo_combo_score or 0),
            'listenings': int(self.listenings or 0),
            'listeners': int(self.listeners or 0),
            'likes': int(self.likes or 0),
            'boosts': int(self.boosts or 0),
        }


class MatrixChronicleEvent(db.Model):
    """Layer 1 — enter / leave / rank_change event log."""
    __tablename__ = 'matrix_chronicle_event'
    __table_args__ = (
        db.Index('ix_chronicle_event_track_at', 'track_id', 'event_at'),
        {'extend_existing': True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    event_at = db.Column(db.DateTime, nullable=False, index=True)
    event_type = db.Column(db.String(32), nullable=False, index=True)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=False, index=True)
    page_id = db.Column(db.BigInteger, db.ForeignKey('matrix_chronicle_page.id'), nullable=True, index=True)
    rank = db.Column(db.Integer, nullable=True)
    prev_rank = db.Column(db.Integer, nullable=True)
    rank_delta = db.Column(db.Integer, nullable=True)
    payload = db.Column(JSON, nullable=True)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'event_at': self.event_at.isoformat() if self.event_at else None,
            'event_type': self.event_type,
            'track_id': self.track_id,
            'page_id': self.page_id,
            'rank': self.rank,
            'prev_rank': self.prev_rank,
            'rank_delta': self.rank_delta,
            'payload': self.payload or {},
        }


class MatrixTrackPassport(db.Model):
    """Per-track Chronicle aggregate — the track's Matrix identity."""
    __tablename__ = 'matrix_track_passport'
    __table_args__ = {'extend_existing': True}

    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), primary_key=True)
    highest_rank = db.Column(db.Integer, nullable=True)
    lowest_rank = db.Column(db.Integer, nullable=True)
    days_in_matrix = db.Column(db.Integer, default=0, nullable=False)
    entry_count = db.Column(db.Integer, default=0, nullable=False)
    current_streak_days = db.Column(db.Integer, default=0, nullable=False)
    longest_streak_days = db.Column(db.Integer, default=0, nullable=False)
    fastest_climb = db.Column(db.Integer, default=0, nullable=False)
    largest_drop = db.Column(db.Integer, default=0, nullable=False)
    current_rank = db.Column(db.Integer, nullable=True)
    in_matrix = db.Column(db.Boolean, default=False, nullable=False)
    current_trend = db.Column(db.String(8), default='flat', nullable=False)
    first_entered_at = db.Column(db.DateTime, nullable=True)
    last_seen_at = db.Column(db.DateTime, nullable=True)
    last_page_id = db.Column(db.BigInteger, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        trend_arrow = {'up': '↗', 'down': '↘', 'flat': '→'}.get(self.current_trend or 'flat', '→')
        return {
            'track_id': self.track_id,
            'highest_rank': self.highest_rank,
            'lowest_rank': self.lowest_rank,
            'days_in_matrix': int(self.days_in_matrix or 0),
            'entry_count': int(self.entry_count or 0),
            'current_streak_days': int(self.current_streak_days or 0),
            'longest_streak_days': int(self.longest_streak_days or 0),
            'fastest_climb': int(self.fastest_climb or 0),
            'largest_drop': int(self.largest_drop or 0),
            'current_rank': self.current_rank,
            'in_matrix': bool(self.in_matrix),
            'current_trend': self.current_trend or 'flat',
            'trend_arrow': trend_arrow,
            'first_entered_at': self.first_entered_at.isoformat() if self.first_entered_at else None,
            'last_seen_at': self.last_seen_at.isoformat() if self.last_seen_at else None,
            'last_page_id': self.last_page_id,
        }


# ----- I3 pipeline models (canonical definitions live in i3_blockchain_pipeline) -----
try:
    from i3_blockchain_pipeline import (
        I3SubBlock,
        ITCSubBlock,
        I3Block,
        I3MainBlock,
    )
except ImportError:
    I3SubBlock = None
    ITCSubBlock = None
    I3Block = None
    I3MainBlock = None




class UserTrustBlock(db.Model):
    """Append-only per-user trust ledger block."""
    __tablename__ = "user_trust_block"
    __table_args__ = (
        db.UniqueConstraint("user_id", "block_index", name="uq_user_trust_block_index"),
        {"extend_existing": True},
    )

    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    block_index = db.Column(db.Integer, nullable=False)
    event_type = db.Column(db.String(64), nullable=False)
    category = db.Column(db.String(32), nullable=False)
    score_delta = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(512), nullable=True)
    group_key = db.Column(db.String(128), nullable=True)
    event_metadata = db.Column(db.JSON, nullable=True)
    previous_hash = db.Column(db.String(64), nullable=True)
    block_hash = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "block_index": self.block_index,
            "event_type": self.event_type,
            "category": self.category,
            "score_delta": float(self.score_delta or 0),
            "reason": self.reason,
            "group_key": self.group_key,
            "event_metadata": self.event_metadata or {},
            "previous_hash": self.previous_hash,
            "block_hash": self.block_hash,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
