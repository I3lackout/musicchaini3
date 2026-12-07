"""
MusicChain Economic Cognition System - Chunk Attribution Layer

This module implements the 5-table schema for the Tri-Origin Value System (TOVS):
1. users - Extended User model with UIS scoring
2. ix3_events - Raw interaction + bridge activity
3. ix3_blocks - Conversion layer (Subblock → I3 → Main Block)
4. chunks - Semantic compression layer
5. chunk_attribution - High Society ownership matrix
6. governance_snapshots - Anti-circular recalculation prevention
"""

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, BigInteger, JSON, Numeric, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship, validates
from sqlalchemy.ext.hybrid import hybrid_property
from extensions import db
import json
import hashlib

# Constants for the economic system
ALPHA_ACTIVIST = 0.4    # Weight for activist contribution
BETA_CREATOR = 0.35     # Weight for creator contribution  
GAMMA_CHAIN = 0.25       # Weight for chain contribution
CHUNK_WINDOW_DAYS = 13  # Time window for chunk formation
DECAY_RATE = 0.13       # Daily decay rate for historical value


class ChunkUser(db.Model):
    """
    Extended User model with Economic Cognition System fields
    """
    __tablename__ = 'chunk_users'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), unique=True, nullable=False)
    username = db.Column(db.String(20), nullable=False, index=True)
    itc_balance = db.Column(db.Float, default=0.0)
    uis_score_cached = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    uis_rank_percentile = db.Column(db.Float, default=0.0)
    total_chunks_owned = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    activist_dominance = db.Column(db.Float, default=0.0)  # % of contribution from activist role
    creator_dominance = db.Column(db.Float, default=0.0)   # % of contribution from creator role
    chain_dominance = db.Column(db.Float, default=0.0)     # % of contribution from chain role
    itc_influence_efficiency = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship to original User model
    user = relationship("User", backref="chunk_profile")
    
    # Relationships to attribution data
    ix3_events = relationship("IX3Event", back_populates="user", lazy="dynamic")
    chunk_attributions = relationship("ChunkAttribution", back_populates="user", lazy="dynamic")


class IX3Event(db.Model):
    """
    Raw interaction + bridge activity (OFF-CHAIN + BRIDGE input layer)
    Tracks all user activities that generate economic value
    """
    __tablename__ = 'ix3_events'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('chunk_users.id'), nullable=False, index=True)
    event_type = db.Column(db.String(64), nullable=False, index=True)
    # Event types: 'playtime', 'like', 'boost', 'forge', 'bridge_conversion', 'pinteraction', 'tinteraction'
    
    # Resource inputs
    mc_cc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    
    # Metadata
    track_id = db.Column(db.BigInteger, nullable=True)  # Associated track if applicable
    target_user_id = db.Column(db.BigInteger, nullable=True)  # For interactions
    weight_raw = db.Column(db.Numeric(24, 10), default=Decimal("1.0"))  # Base weight before conversion
    conversion_rate = db.Column(db.Numeric(24, 10), default=Decimal("1.0"))  # IX3 conversion snapshot
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    processed = db.Column(db.Boolean, default=False, index=True)
    chunk_id = db.Column(db.BigInteger, db.ForeignKey('chunks.id'), nullable=True)  # Associated chunk
    
    # Relationships
    user = relationship("ChunkUser", back_populates="ix3_events")
    chunk = relationship("Chunk", back_populates="events")
    
    # Indexes for performance
    __table_args__ = (
        Index('ix_event_user_timestamp', 'user_id', 'timestamp'),
        Index('ix_event_type_processed', 'event_type', 'processed'),
        {'extend_existing': True}
    )


class IX3Block(db.Model):
    """
    Conversion layer (Subblock → I3 → Main Block)
    Tracks the deterministic conversion of raw value into ITC
    """
    __tablename__ = 'ix3_blocks'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('chunk_users.id'), nullable=False, index=True)
    block_type = db.Column(db.String(20), nullable=False, index=True)  # 'subblock', 'i3', 'main'
    
    # Resource conversion
    mc_cc_in = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    fuel_cost = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    gas_cost = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    itc_out = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    
    # Conversion metadata
    conversion_rate_snapshot = db.Column(db.Numeric(24, 10), default=Decimal("103.0"))  # McCC → ITC rate
    block_hash = db.Column(db.String(64), nullable=True)  # Blockchain hash reference
    previous_block_id = db.Column(db.BigInteger, nullable=True)  # Link to previous block
    subblocks_count = db.Column(db.Integer, default=0)  # For I3 blocks (should be 30)
    i3_blocks_count = db.Column(db.Integer, default=0)  # For main blocks (should be 13)
    
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    chunk_id = db.Column(db.BigInteger, db.ForeignKey('chunks.id'), nullable=True)
    
    # Relationships
    user = relationship("ChunkUser")
    chunk = relationship("Chunk", back_populates="blocks")


class Chunk(db.Model):
    """
    Semantic compression layer - Time-bound snapshots of system value
    Chunks are NOT cumulative tokens, they are analytical snapshots
    """
    __tablename__ = 'chunks'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    chunk_epoch_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    
    # System state at snapshot time
    total_itc_at_snapshot = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_ix3_value = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_mc_cc_generated = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_interactions = db.Column(db.BigInteger, default=0)
    
    # Time boundaries (CRITICAL for anti-inflation)
    activation_window_start = db.Column(db.DateTime, nullable=False, index=True)
    activation_window_end = db.Column(db.DateTime, nullable=False, index=True)
    chunk_duration_hours = db.Column(db.Integer, default=24)  # Typically 24-hour chunks
    
    # Value metrics
    chunk_density_factor = db.Column(db.Numeric(24, 10), default=Decimal("1.0"))  # SDF = Chunk_total / ITC_circulating
    decay_applied = db.Column(db.Boolean, default=False)
    finalization_hash = db.Column(db.String(64), nullable=True)  # Hash of chunk contents
    
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    finalized_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    events = relationship("IX3Event", back_populates="chunk", lazy="dynamic")
    blocks = relationship("IX3Block", back_populates="chunk", lazy="dynamic")
    attributions = relationship("ChunkAttribution", back_populates="chunk", lazy="dynamic")
    governance_snapshot = relationship("GovernanceSnapshot", back_populates="chunk", uselist=False)
    
    def generate_epoch_id(self):
        """Generate deterministic epoch ID based on time window"""
        window_str = f"{self.activation_window_start.isoformat()}-{self.activation_window_end.isoformat()}"
        self.chunk_epoch_id = hashlib.sha256(window_str.encode()).hexdigest()[:32]
    
    def calculate_density_factor(self):
        """Calculate System Density Factor (SDF) = Chunk_total / ITC_circulating"""
        if self.total_itc_at_snapshot > 0:
            self.chunk_density_factor = self.total_ix3_value / self.total_itc_at_snapshot
        else:
            self.chunk_density_factor = Decimal("1.0")


class ChunkAttribution(db.Model):
    """
    High Society ownership matrix - Multi-role weighted contribution tracking
    This is the core attribution system that prevents circular valuation
    """
    __tablename__ = 'chunk_attribution'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    chunk_id = db.Column(db.BigInteger, db.ForeignKey('chunks.id'), nullable=False, index=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('chunk_users.id'), nullable=False, index=True)
    
    # Role-based contribution scores
    role = db.Column(db.String(20), nullable=False, index=True)  # 'activist', 'creator', 'chain'
    contribution_score = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    
    # Attribution metrics
    share_percent = db.Column(db.Numeric(10, 6), default=Decimal("0"))  # % of chunk owned by user in this role
    itc_attributed = db.Column(db.Numeric(24, 10), default=Decimal("0"))  # ITC value attributed to this contribution
    events_count = db.Column(db.Integer, default=0)  # Number of events contributing to this attribution
    
    # Value decomposition
    activist_score = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    creator_score = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    chain_score = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    chunk = relationship("Chunk", back_populates="attributions")
    user = relationship("ChunkUser", back_populates="chunk_attributions")
    
    # Unique constraint to prevent duplicate attributions
    __table_args__ = (
        Index('ix_chunk_user_role', 'chunk_id', 'user_id', 'role'),
        {'extend_existing': True}
    )
    
    def calculate_share_percent(self, chunk_total_value):
        """Calculate user's share percentage of chunk"""
        if chunk_total_value > 0:
            self.share_percent = (self.contribution_score / chunk_total_value) * Decimal("100")
        else:
            self.share_percent = Decimal("0")


class GovernanceSnapshot(db.Model):
    """
    Prevents circular recalculation by storing system state at chunk finalization
    This table is CRITICAL for anti-circular design rules
    """
    __tablename__ = 'governance_snapshots'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True)
    chunk_id = db.Column(db.BigInteger, db.ForeignKey('chunks.id'), unique=True, nullable=False, index=True)
    
    # System-wide metrics at finalization
    total_itc_locked = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_chunks = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    system_density_factor = db.Column(db.Numeric(24, 10), default=Decimal("1.0"))
    
    # Governance metrics
    total_active_users = db.Column(db.Integer, default=0)
    total_activist_attributions = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_creator_attributions = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    total_chain_attributions = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    
    # Economic state
    avg_uis_score = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    median_itc_balance = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    gini_coefficient = db.Column(db.Numeric(10, 6), default=Decimal("0"))  # Wealth inequality metric
    
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    final_hash = db.Column(db.String(64), nullable=True)  # Hash of all snapshot data
    
    # Relationships
    chunk = relationship("Chunk", back_populates="governance_snapshot")
    
    def calculate_gini_coefficient(self, user_balances):
        """Calculate Gini coefficient for wealth distribution"""
        if not user_balances:
            self.gini_coefficient = Decimal("0")
            return
        
        n = len(user_balances)
        if n == 1:
            self.gini_coefficient = Decimal("0")
            return
        
        # Sort balances
        sorted_balances = sorted(user_balances)
        cumulative_sum = 0
        for i, balance in enumerate(sorted_balances, 1):
            cumulative_sum += i * balance
        
        sum_balances = sum(sorted_balances)
        if sum_balances == 0:
            self.gini_coefficient = Decimal("0")
        else:
            self.gini_coefficient = Decimal((2 * cumulative_sum) / (n * sum_balances) - (n + 1) / n)


# Utility functions for the Economic Cognition System

def create_chunk_from_window(start_time, end_time):
    """Create a new chunk from a time window of events"""
    chunk = Chunk(
        activation_window_start=start_time,
        activation_window_end=end_time,
        chunk_duration_hours=int((end_time - start_time).total_seconds() / 3600)
    )
    chunk.generate_epoch_id()
    
    # Calculate totals from events in window
    events = IX3Event.query.filter(
        IX3Event.timestamp >= start_time,
        IX3Event.timestamp < end_time,
        IX3Event.processed == False
    ).all()
    
    total_mc_cc = sum(event.mc_cc for event in events)
    total_fuel = sum(event.fuel for event in events)
    total_gas = sum(event.gas for event in events)
    
    # Apply IX3 conversion rates
    chunk.total_mc_cc_generated = total_mc_cc
    chunk.total_ix3_value = total_mc_cc / Decimal("103.0")  # McCC → ITC conversion
    chunk.total_interactions = len(events)
    
    # Get current ITC supply
    from blockchain_models import User
    total_itc = db.session.query(func.sum(User.itc_balance)).scalar() or Decimal("0")
    chunk.total_itc_at_snapshot = total_itc
    
    chunk.calculate_density_factor()
    
    return chunk


def calculate_user_uis_score(user_id):
    """Calculate Unified Influence Score for a user across all chunks"""
    attributions = ChunkAttribution.query.filter_by(user_id=user_id).all()
    
    if not attributions:
        return Decimal("0")
    
    # Sum all chunk contributions with decay
    total_uis = Decimal("0")
    current_time = datetime.now(timezone.utc)
    
    for attr in attributions:
        # Apply time decay
        days_since_chunk = (current_time - attr.chunk.created_at).days
        decay_factor = max(Decimal("0"), Decimal("1") - (Decimal(str(DECAY_RATE)) * days_since_chunk))
        
        # Apply role weights
        weighted_score = (
            attr.activist_score * Decimal(str(ALPHA_ACTIVIST)) +
            attr.creator_score * Decimal(str(BETA_CREATOR)) +
            attr.chain_score * Decimal(str(GAMMA_CHAIN))
        )
        
        total_uis += weighted_score * decay_factor
    
    return total_uis


def update_user_uis_cache(user_id):
    """Update cached UIS score and rankings for a user"""
    user = ChunkUser.query.get(user_id)
    if not user:
        return
    
    # Calculate new UIS score
    uis_score = calculate_user_uis_score(user_id)
    user.uis_score_cached = uis_score
    
    # Calculate rank percentile
    all_users = ChunkUser.query.all()
    if all_users:
        scores = [u.uis_score_cached for u in all_users]
        user_count = len(scores)
        users_below = sum(1 for score in scores if score < uis_score)
        user.uis_rank_percentile = (users_below / user_count) * 100 if user_count > 0 else 0
    
    # Calculate ITC Influence Efficiency
    if user.itc_balance > 0:
        user.itc_influence_efficiency = uis_score / Decimal(str(user.itc_balance))
    else:
        user.itc_influence_efficiency = Decimal("0")
    
    db.session.commit()


def create_governance_snapshot(chunk_id):
    """Create governance snapshot to prevent circular recalculation"""
    chunk = Chunk.query.get(chunk_id)
    if not chunk:
        return None
    
    # Get system-wide metrics
    total_users = ChunkUser.query.count()
    total_itc = db.session.query(func.sum(ChunkUser.itc_balance)).scalar() or Decimal("0")
    total_chunks = db.session.query(func.count(Chunk.id)).scalar() or Decimal("0")
    
    # Calculate attribution totals
    activist_total = db.session.query(func.sum(ChunkAttribution.activist_score)).filter_by(chunk_id=chunk_id).scalar() or Decimal("0")
    creator_total = db.session.query(func.sum(ChunkAttribution.creator_score)).filter_by(chunk_id=chunk_id).scalar() or Decimal("0")
    chain_total = db.session.query(func.sum(ChunkAttribution.chain_score)).filter_by(chunk_id=chunk_id).scalar() or Decimal("0")
    
    # Get user balances for Gini calculation
    user_balances = [u.itc_balance for u in ChunkUser.query.all()]
    
    snapshot = GovernanceSnapshot(
        chunk_id=chunk_id,
        total_itc_locked=total_itc,
        total_chunks=total_chunks,
        system_density_factor=chunk.chunk_density_factor,
        total_active_users=total_users,
        total_activist_attributions=activist_total,
        total_creator_attributions=creator_total,
        total_chain_attributions=chain_total
    )
    
    snapshot.calculate_gini_coefficient(user_balances)
    
    return snapshot
