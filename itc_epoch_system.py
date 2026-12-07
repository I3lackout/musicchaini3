"""
ITC Epoch Block System - Dual-Sided Architecture

Implements the clean separation between:
- Left Side (Source/Inflow): ITC generation from Pentablock actions
- Right Side (Governance/Outflow): Treasury allocations and decisions

Data Model:
┌─────────────────────────────────────────────────────────────┐
│                    ITCEpochBlock                             │
│  epoch_id | time_start | time_end | itc_in_total | itc_out_total │
└─────────────────────────────────────────────────────────────┘
           ↕                           ↕
┌─────────────────┐         ┌─────────────────────────┐
│ ITCSourceEntry  │         │ ITCAllocationEntry      │
│ (Inflow Ledger) │         │ (Governance Ledger)     │
└─────────────────┘         └─────────────────────────┘
"""

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from sqlalchemy import Column, Integer, String, DateTime, Numeric, Text, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from blockchain_models import db, User, MusicChain
from blockchain_transaction import BlockchainTransaction
import json
import hashlib


class ITCEpochBlock(db.Model):
    """
    Represents a time window for ITC accumulation and governance allocation
    """
    __tablename__ = 'itc_epoch_block'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    time_start = db.Column(db.DateTime, nullable=False)
    time_end = db.Column(db.DateTime, nullable=False)
    
    # ITC Totals
    itc_in_total = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    itc_out_total = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    itc_net_change = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    
    # Treasury balances
    treasury_balance_before = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    treasury_balance_after = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    
    # Status and governance
    status = db.Column(db.String(20), default='open', nullable=False)  # open, closed, proposed, approved, executed, finalized
    created_by = db.Column(db.BigInteger, ForeignKey('user.id'), nullable=False)
    proof_hash = db.Column(db.String(64), nullable=True)  # Hash of both ledgers for immutability
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    finalized_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    
    # Relationships
    # created_by_user = relationship('User', foreign_keys=[created_by], primaryjoin='ITCEpochBlock.created_by == User.id')  # Temporarily disabled
    source_entries = relationship('ITCSourceEntry', backref='epoch_block', cascade='all, delete-orphan')
    allocation_entries = relationship('ITCAllocationEntry', backref='epoch_block', cascade='all, delete-orphan')
    
    def __init__(self, epoch_id, time_start, time_end, created_by):
        self.epoch_id = epoch_id
        self.time_start = time_start
        self.time_end = time_end
        self.created_by = created_by
        self.status = 'open'
        
        # Get current treasury balance
        musicchain = MusicChain.query.first()
        if musicchain:
            self.treasury_balance_before = Decimal(str(musicchain.musicchain_balance_itc))
            self.treasury_balance_after = self.treasury_balance_before
    
    def calculate_totals(self):
        """Calculate totals from source and allocation entries"""
        # Calculate inflow total
        self.itc_in_total = sum(
            Decimal(str(entry.amount_itc)) for entry in self.source_entries
        )
        
        # Calculate outflow total (only executed allocations)
        self.itc_out_total = sum(
            Decimal(str(entry.amount_itc)) for entry in self.allocation_entries
            if entry.status == 'executed'
        )
        
        # Calculate net change
        self.itc_net_change = self.itc_in_total - self.itc_out_total
        
        # Update treasury balance after
        self.treasury_balance_after = self.treasury_balance_before + self.itc_net_change
    
    def generate_proof_hash(self):
        """Generate hash of both ledgers for immutability"""
        # Create a string representation of all entries
        source_data = json.dumps([
            {
                'source_type': entry.source_type,
                'source_ref_id': entry.source_ref_id,
                'amount_itc': float(entry.amount_itc),
                'meta_json': entry.meta_json
            }
            for entry in sorted(self.source_entries, key=lambda x: x.id)
        ], sort_keys=True)
        
        allocation_data = json.dumps([
            {
                'allocation_type': entry.allocation_type,
                'recipient_type': entry.recipient_type,
                'recipient_id': entry.recipient_id,
                'amount_itc': float(entry.amount_itc),
                'status': entry.status,
                'meta_json': entry.meta_json
            }
            for entry in sorted(self.allocation_entries, key=lambda x: x.id)
        ], sort_keys=True)
        
        # Combine and hash
        combined_data = f"{self.epoch_id}:{source_data}:{allocation_data}"
        self.proof_hash = hashlib.sha256(combined_data.encode()).hexdigest()
        
        return self.proof_hash
    
    def close_epoch(self):
        """Close epoch for inflow, allow governance to start"""
        if self.status != 'open':
            raise ValueError(f"Cannot close epoch with status: {self.status}")
        
        self.calculate_totals()
        self.status = 'closed'
        print(f"🔒 Epoch {self.epoch_id} closed for inflow. ITC In: {self.itc_in_total}")
    
    def finalize(self):
        """Finalize the epoch block"""
        if self.status not in ['closed', 'approved']:
            raise ValueError(f"Cannot finalize epoch with status: {self.status}")
        
        try:
            self.calculate_totals()
            self.generate_proof_hash()
            self.status = 'finalized'
            self.finalized_at = datetime.utcnow()
            
            # Update treasury balance
            musicchain = MusicChain.query.first()
            if musicchain:
                musicchain.musicchain_balance_itc = float(self.treasury_balance_after)
                musicchain.last_updated = datetime.utcnow()
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise Exception(f"Failed to finalize epoch {self.epoch_id}: {str(e)}") from e
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        creator = User.query.get(self.created_by) if self.created_by else None
        return {
            'id': self.id,
            'epoch_id': self.epoch_id,
            'time_start': self.time_start.isoformat() if self.time_start else None,
            'time_end': self.time_end.isoformat() if self.time_end else None,
            'itc_in_total': float(self.itc_in_total),
            'itc_out_total': float(self.itc_out_total),
            'itc_net_change': float(self.itc_net_change),
            'treasury_balance_before': float(self.treasury_balance_before),
            'treasury_balance_after': float(self.treasury_balance_after),
            'status': self.status,
            'created_by': self.created_by,
            'created_by_username': creator.username if creator else None,
            'proof_hash': self.proof_hash,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'finalized_at': self.finalized_at.isoformat() if self.finalized_at else None,
            'notes': self.notes,
            'source_count': len(self.source_entries) if hasattr(self, 'source_entries') and self.source_entries else 0,
            'allocation_count': len(self.allocation_entries) if hasattr(self, 'allocation_entries') and self.allocation_entries else 0
        }


class ITCSourceEntry(db.Model):
    """
    Left side ledger: ITC inflow from Pentablock actions and other sources
    """
    __tablename__ = 'itc_source_entry'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_block_id = db.Column(db.Integer, ForeignKey('itc_epoch_block.id'), nullable=False)
    
    # Source identification
    source_type = db.Column(db.String(50), nullable=False)  # PENTABLOCK_FEE, SLASH, PENALTY, CONVERSION, OTHER
    source_ref_id = db.Column(db.String(255), nullable=True)  # Links to Pentablock/ActionBlock/Tx
    source_ref_type = db.Column(db.String(50), nullable=True)  # pentablock, actionblock, transaction
    
    # Amount and details
    amount_itc = db.Column(db.Numeric(20, 8), nullable=False)
    meta_json = db.Column(db.Text, nullable=True)  # JSON metadata
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    source_timestamp = db.Column(db.DateTime, nullable=True)  # Original source timestamp
    
    def __init__(self, epoch_block_id, source_type, amount_itc, source_ref_id=None, source_ref_type=None, meta_json=None):
        self.epoch_block_id = epoch_block_id
        self.source_type = source_type
        self.amount_itc = amount_itc
        self.source_ref_id = source_ref_id
        self.source_ref_type = source_ref_type
        self.meta_json = meta_json
    
    @property
    def meta(self):
        """Parse meta_json as dictionary"""
        if self.meta_json:
            try:
                return json.loads(self.meta_json)
            except:
                return {}
        return {}
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'epoch_block_id': self.epoch_block_id,
            'source_type': self.source_type,
            'source_ref_id': self.source_ref_id,
            'source_ref_type': self.source_ref_type,
            'amount_itc': float(self.amount_itc),
            'meta': self.meta,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'source_timestamp': self.source_timestamp.isoformat() if self.source_timestamp else None
        }


class ITCAllocationEntry(db.Model):
    """
    Right side ledger: Governance allocations and decisions
    """
    __tablename__ = 'itc_allocation_entry'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_block_id = db.Column(db.Integer, ForeignKey('itc_epoch_block.id'), nullable=False)
    
    # Allocation identification
    allocation_type = db.Column(db.String(50), nullable=False)  # GRANTS, CREATOR_POOL, DEV_FUND, MARKETING, BUYBACK_BURN, etc.
    proposal_id = db.Column(db.String(255), nullable=True)  # Link to governance proposal
    
    # Recipient details
    recipient_type = db.Column(db.String(50), nullable=False)  # user, pool, burn, contract, ops_wallet
    recipient_id = db.Column(db.String(255), nullable=True)  # User ID, pool name, etc.
    
    # Amount and execution
    amount_itc = db.Column(db.Numeric(20, 8), nullable=False)
    status = db.Column(db.String(20), default='proposed', nullable=False)  # proposed, approved, executed, failed
    execution_tx_id = db.Column(db.String(255), nullable=True)  # Blockchain transaction ID
    
    # Metadata
    meta_json = db.Column(db.Text, nullable=True)  # JSON metadata (milestone, notes, vote outcome)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime, nullable=True)
    
    def __init__(self, epoch_block_id, allocation_type, recipient_type, amount_itc, recipient_id=None, meta_json=None):
        self.epoch_block_id = epoch_block_id
        self.allocation_type = allocation_type
        self.recipient_type = recipient_type
        self.amount_itc = amount_itc
        self.recipient_id = recipient_id
        self.meta_json = meta_json
    
    @property
    def meta(self):
        """Parse meta_json as dictionary"""
        if self.meta_json:
            try:
                return json.loads(self.meta_json)
            except:
                return {}
        return {}
    
    def execute(self, execution_tx_id=None):
        """Mark allocation as executed"""
        self.status = 'executed'
        self.execution_tx_id = execution_tx_id
        self.executed_at = datetime.utcnow()

        tx_data = {
            "governance_allocation": True,
            "allocation_type": self.allocation_type,
            "epoch_block_id": self.epoch_block_id,
            "allocation_entry_id": self.id,
            "meta": self.meta,
        }
        now = datetime.utcnow()

        if self.recipient_type == 'user' and self.recipient_id:
            try:
                target_user_id = int(self.recipient_id)
            except (TypeError, ValueError):
                target_user_id = None
            tx = BlockchainTransaction(
                from_user="0xMusicChainTreasury",
                to_user=f"user:{self.recipient_id}",
                amount=float(self.amount_itc),
                tx_type=f"governance_{self.allocation_type.lower()}",
                user_id=target_user_id,
                data=tx_data,
                timestamp=now,
            )
            db.session.add(tx)
        elif self.recipient_type == 'burn':
            tx = BlockchainTransaction(
                from_user="0xMusicChainTreasury",
                to_user="0xMusicChainBurn",
                amount=float(self.amount_itc),
                tx_type="governance_burn",
                user_id=None,
                data=tx_data,
                timestamp=now,
            )
            db.session.add(tx)
        elif self.recipient_type in ('ops_wallet', 'pool', 'contract'):
            target_label = {
                'ops_wallet': '0xMusicChainOps',
                'pool': f"pool:{self.recipient_id or self.allocation_type.lower()}",
                'contract': f"contract:{self.recipient_id or self.allocation_type.lower()}",
            }[self.recipient_type]
            tx = BlockchainTransaction(
                from_user="0xMusicChainTreasury",
                to_user=target_label,
                amount=float(self.amount_itc),
                tx_type=f"governance_{self.recipient_type}",
                user_id=None,
                data=tx_data,
                timestamp=now,
            )
            db.session.add(tx)
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'epoch_block_id': self.epoch_block_id,
            'allocation_type': self.allocation_type,
            'proposal_id': self.proposal_id,
            'recipient_type': self.recipient_type,
            'recipient_id': self.recipient_id,
            'amount_itc': float(self.amount_itc),
            'status': self.status,
            'execution_tx_id': self.execution_tx_id,
            'meta': self.meta,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'executed_at': self.executed_at.isoformat() if self.executed_at else None
        }


class ITCEpochManager:
    """
    Manager for ITC Epoch operations
    """
    
    @staticmethod
    def create_epoch(time_start=None, time_end=None, created_by=None):
        """Create a new ITC epoch block"""
        if time_start is None:
            time_start = datetime.utcnow()
        
        if time_end is None:
            # Default to 24 hours
            time_end = time_start + timedelta(hours=24)
        
        if created_by is None:
            # Use system user (ID 1 or create system user)
            created_by = 1
        
        # Generate unique epoch ID
        base_epoch_id = f"epoch_{time_start.strftime('%Y%m%d_%H%M%S')}"
        epoch_id = base_epoch_id
        suffix = 1
        while ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first() is not None:
            epoch_id = f"{base_epoch_id}_{suffix}"
            suffix += 1
        
        epoch = ITCEpochBlock(epoch_id, time_start, time_end, created_by)
        db.session.add(epoch)
        db.session.commit()
        
        return epoch
    
    @staticmethod
    def add_source_entry(epoch_id, source_type, amount_itc, source_ref_id=None, source_ref_type=None, meta_json=None):
        """Add a source entry to an epoch"""
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        if not epoch:
            raise ValueError(f"Epoch {epoch_id} not found")
        
        if epoch.status != 'open':
            raise ValueError(f"Epoch {epoch_id} is not open for new entries")
        
        entry = ITCSourceEntry(
            epoch.id, source_type, amount_itc, 
            source_ref_id, source_ref_type, meta_json
        )
        db.session.add(entry)
        db.session.commit()
        
        return entry
    
    @staticmethod
    def add_allocation_entry(epoch_id, allocation_type, recipient_type, amount_itc, recipient_id=None, meta_json=None):
        """Add an allocation entry to an epoch"""
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        if not epoch:
            raise ValueError(f"Epoch {epoch_id} not found")
        
        if epoch.status not in ['open', 'closed', 'proposed']:
            raise ValueError(f"Epoch {epoch_id} is not open for allocations")
        
        entry = ITCAllocationEntry(
            epoch.id, allocation_type, recipient_type, amount_itc, recipient_id, meta_json
        )
        db.session.add(entry)
        db.session.commit()
        
        return entry
    
    @staticmethod
    def get_current_epoch():
        """Get the current open epoch"""
        return ITCEpochBlock.query.filter_by(status='open').order_by(ITCEpochBlock.created_at.desc()).first()
    
    @staticmethod
    def get_epoch_summary(epoch_id):
        """Get summary of an epoch"""
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        if not epoch:
            return None
        
        # Calculate source breakdown
        source_breakdown = {}
        if hasattr(epoch, 'source_entries') and epoch.source_entries:
            for entry in epoch.source_entries:
                source_breakdown[entry.source_type] = source_breakdown.get(entry.source_type, 0) + float(entry.amount_itc)
        
        # Calculate allocation breakdown
        allocation_breakdown = {}
        if hasattr(epoch, 'allocation_entries') and epoch.allocation_entries:
            for entry in epoch.allocation_entries:
                allocation_breakdown[entry.allocation_type] = allocation_breakdown.get(entry.allocation_type, 0) + float(entry.amount_itc)
        
        epoch_dict = epoch.to_dict()
        # Ensure finalized_at is properly set
        if 'finalized_at' not in epoch_dict or epoch_dict['finalized_at'] is None:
            epoch_dict['finalized_at'] = epoch.finalized_at.isoformat() if epoch.finalized_at else None
        
        return {
            'epoch': epoch_dict,
            'source_breakdown': source_breakdown,
            'allocation_breakdown': allocation_breakdown,
            'source_entries': [entry.to_dict() for entry in epoch.source_entries] if hasattr(epoch, 'source_entries') and epoch.source_entries else [],
            'allocation_entries': [entry.to_dict() for entry in epoch.allocation_entries] if hasattr(epoch, 'allocation_entries') and epoch.allocation_entries else []
        }


# Allocation type constants that map to MusicChain balances
class AllocationType:
    CREATOR_POOL = 'CREATOR_POOL'
    DEV_FUND = 'DEV_FUND'
    MARKETING = 'MARKETING'
    OPS_FUND = 'OPS_FUND'
    LIQUIDITY = 'LIQUIDITY'
    BUYBACK_BURN = 'BUYBACK_BURN'
    GRANTS = 'GRANTS'
    INSURANCE = 'INSURANCE'
    STAKING_REWARDS = 'STAKING_REWARDS'
    EMERGENCY_FUND = 'EMERGENCY_FUND'
    RESERVE = 'RESERVE'

    @classmethod
    def all_types(cls):
        return [
            cls.CREATOR_POOL,
            cls.DEV_FUND,
            cls.MARKETING,
            cls.OPS_FUND,
            cls.LIQUIDITY,
            cls.BUYBACK_BURN,
            cls.GRANTS,
            cls.INSURANCE,
            cls.STAKING_REWARDS,
            cls.EMERGENCY_FUND,
            cls.RESERVE
        ]

    @classmethod
    def get_display_name(cls, allocation_type):
        display_names = {
            cls.CREATOR_POOL: 'Creator Pool',
            cls.DEV_FUND: 'Development Fund',
            cls.MARKETING: 'Marketing Budget',
            cls.OPS_FUND: 'Operations Fund',
            cls.LIQUIDITY: 'Liquidity Provision',
            cls.BUYBACK_BURN: 'Buyback & Burn',
            cls.GRANTS: 'User Grants',
            cls.INSURANCE: 'Insurance Fund',
            cls.STAKING_REWARDS: 'Staking Rewards',
            cls.EMERGENCY_FUND: 'Emergency Fund',
            cls.RESERVE: 'Reserve Fund'
        }
        return display_names.get(allocation_type, allocation_type)

ALLOCATION_TYPES = {
    AllocationType.CREATOR_POOL: 'musicchain_balance_itc',
    AllocationType.DEV_FUND: 'musicchain_balance_itc',
    AllocationType.MARKETING: 'musicchain_balance_itc',
    AllocationType.OPS_FUND: 'musicchain_balance_itc',
    AllocationType.LIQUIDITY: 'musicchain_balance_itc',
    AllocationType.BUYBACK_BURN: 'musicchain_balance_itc',
    AllocationType.GRANTS: 'musicchain_balance_itc',
    AllocationType.INSURANCE: 'musicchain_balance_itc',
    AllocationType.STAKING_REWARDS: 'musicchain_balance_itc',
    AllocationType.EMERGENCY_FUND: 'musicchain_balance_itc',
    AllocationType.RESERVE: 'musicchain_balance_itc'
}

# Source type constants
SOURCE_TYPES = {
    'PENTABLOCK_FEE': 'Fees from pentablock processing',
    'SLASH': 'Penalty slashes',
    'PENALTY': 'Protocol penalties',
    'CONVERSION': 'Token conversions',
    'MINT': 'Direct minting',
    'OTHER': 'Other sources'
}
