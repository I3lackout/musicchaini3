"""
Transition Instance Database Model

Persistent storage for transition instances - the foundation of:
- Replay source
- Audit source  
- Causal history
- Lineage history

Without persistence, the universe forgets itself.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import Column, String, Integer, DateTime, Text, Index
from sqlalchemy.ext.declarative import declarative_base

from blockchain_models import db

Base = declarative_base()


class TransitionInstanceModel(db.Model):
    """
    Persistent Transition Instance Model
    
    Stores every transition instance in the database for:
    - Replay verification
    - Audit trails
    - Causal history analysis
    - Lineage tracking
    """
    __tablename__ = 'transition_instances'
    
    # Primary identifier
    transition_instance_id = Column(String(255), primary_key=True, nullable=False)
    
    # Transition metadata
    transition_id = Column(String(100), nullable=False, index=True)
    caused_by_capability = Column(String(255), nullable=False, index=True)
    
    # Execution context
    execution_epoch = Column(Integer, nullable=False, index=True)
    authority = Column(String(50), nullable=False, index=True)
    
    # Status and lifecycle
    status = Column(String(20), nullable=False, default='committed', index=True)
    # Valid statuses: 'committed', 'rejected', 'pending', 'rolled_back'
    
    # Hashes for verification
    canonical_input_hash = Column(String(255), nullable=False, index=True)
    canonical_output_hash = Column(String(255), nullable=True, index=True)  # Can be null for rejected transitions
    commitment_hash = Column(String(255), nullable=False, index=True)
    
    # Additional data (JSON string for flexibility)
    additional_data = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships (if needed later)
    # parent_transition_id = Column(String(255), ForeignKey('transition_instances.transition_instance_id'), nullable=True)
    # child_transitions = relationship("TransitionInstanceModel", backref="parent_transition")
    
    # Indexes for common queries
    __table_args__ = (
        Index('idx_transition_capability', 'transition_id', 'caused_by_capability'),
        Index('idx_epoch_status', 'execution_epoch', 'status'),
        Index('idx_authority_status', 'authority', 'status'),
        Index('idx_created_status', 'created_at', 'status'),
        Index('idx_commitment_lookup', 'commitment_hash'),
    )
    
    def __repr__(self):
        return (
            f"<TransitionInstanceModel(id={self.transition_instance_id}, "
            f"transition={self.transition_id}, status={self.status}, "
            f"epoch={self.execution_epoch})>"
        )
    
    def to_dict(self):
        """Convert to dictionary representation."""
        return {
            'transition_instance_id': self.transition_instance_id,
            'transition_id': self.transition_id,
            'caused_by_capability': self.caused_by_capability,
            'execution_epoch': self.execution_epoch,
            'authority': self.authority,
            'status': self.status,
            'canonical_input_hash': self.canonical_input_hash,
            'canonical_output_hash': self.canonical_output_hash,
            'commitment_hash': self.commitment_hash,
            'additional_data': self.additional_data,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    @classmethod
    def find_by_id(cls, transition_instance_id: str) -> Optional['TransitionInstanceModel']:
        """Find transition instance by ID."""
        return cls.query.filter_by(transition_instance_id=transition_instance_id).first()
    
    @classmethod
    def find_by_capability(cls, capability_id: str, limit: int = 100) -> list['TransitionInstanceModel']:
        """Find transition instances caused by a specific capability."""
        return cls.query.filter_by(caused_by_capability=capability_id)\
                      .order_by(cls.created_at.desc())\
                      .limit(limit).all()
    
    @classmethod
    def find_by_epoch_range(cls, start_epoch: int, end_epoch: int) -> list['TransitionInstanceModel']:
        """Find transition instances within an epoch range."""
        return cls.query.filter(cls.execution_epoch >= start_epoch,
                              cls.execution_epoch < end_epoch)\
                      .order_by(cls.execution_epoch.asc()).all()
    
    @classmethod
    def find_by_status(cls, status: str, limit: int = 100) -> list['TransitionInstanceModel']:
        """Find transition instances by status."""
        return cls.query.filter_by(status=status)\
                      .order_by(cls.created_at.desc())\
                      .limit(limit).all()
    
    @classmethod
    def find_recent(cls, limit: int = 50) -> list['TransitionInstanceModel']:
        """Find most recent transition instances."""
        return cls.query.order_by(cls.created_at.desc()).limit(limit).all()
    
    @classmethod
    def get_statistics(cls) -> dict:
        """Get transition instance statistics."""
        from sqlalchemy import func
        
        stats = cls.query.with_entities(
            func.count(cls.transition_instance_id).label('total'),
            func.count(func.case([(cls.status == 'committed', )])).label('committed'),
            func.count(func.case([(cls.status == 'rejected', )])).label('rejected'),
            func.count(func.case([(cls.status == 'pending', )])).label('pending'),
            func.count(func.case([(cls.status == 'rolled_back', )])).label('rolled_back'),
            func.max(cls.execution_epoch).label('latest_epoch'),
            func.min(cls.execution_epoch).label('earliest_epoch')
        ).first()
        
        return {
            'total_instances': stats.total or 0,
            'committed': stats.committed or 0,
            'rejected': stats.rejected or 0,
            'pending': stats.pending or 0,
            'rolled_back': stats.rolled_back or 0,
            'latest_epoch': stats.latest_epoch or 0,
            'earliest_epoch': stats.earliest_epoch or 0,
        }
    
    def update_status(self, new_status: str) -> bool:
        """
        Update transition status with validation.
        
        Args:
            new_status: New status to set
            
        Returns:
            True if successful, False otherwise
        """
        # Import here to avoid circular imports
        from ..core.transition_lifecycle import TransitionLifecyclePolicy
        
        # Validate status transition
        if not TransitionLifecyclePolicy.is_valid_transition(self.status, new_status):
            return False
        
        self.status = new_status
        self.updated_at = datetime.utcnow()
        db.session.add(self)
        
        try:
            db.session.commit()
            return True
        except Exception:
            db.session.rollback()
            return False
    
    def get_additional_data_dict(self) -> dict:
        """Get additional data as dictionary."""
        if not self.additional_data:
            return {}
        
        try:
            import json
            return json.loads(self.additional_data)
        except Exception:
            return {}
    
    def set_additional_data(self, data: dict) -> None:
        """Set additional data from dictionary."""
        try:
            import json
            self.additional_data = json.dumps(data)
        except Exception:
            self.additional_data = None


# Create table function
def create_transition_instance_table():
    """Create the transition instance table."""
    try:
        TransitionInstanceModel.__table__.create(db.engine, checkfirst=True)
        print("✅ Transition instance table created successfully")
        return True
    except Exception as e:
        print(f"❌ Failed to create transition instance table: {e}")
        return False


# Migration helper
def migrate_from_memory():
    """
    Migrate in-memory transition instances to database.
    
    This is a one-time migration to move from the in-memory
    _TRANSITION_INSTANCES list to persistent storage.
    """
    try:
        from routes import list_transition_instances
        
        # Get in-memory instances
        memory_instances = list_transition_instances(limit=10000)
        
        migrated_count = 0
        for instance in memory_instances:
            # Check if already exists
            if not TransitionInstanceModel.find_by_id(instance.transition_instance_id):
                db_instance = TransitionInstanceModel(
                    transition_instance_id=instance.transition_instance_id,
                    transition_id=instance.transition_id,
                    caused_by_capability=instance.caused_by_capability,
                    execution_epoch=instance.execution_epoch,
                    authority=instance.authority,
                    status=getattr(instance, 'status', 'committed'),
                    canonical_input_hash=instance.canonical_input_hash,
                    canonical_output_hash=instance.canonical_output_hash,
                    commitment_hash=instance.commitment_hash,
                    created_at=datetime.utcnow()
                )
                db.session.add(db_instance)
                migrated_count += 1
        
        if migrated_count > 0:
            db.session.commit()
            print(f"✅ Migrated {migrated_count} transition instances to database")
        else:
            print("ℹ️ No new transition instances to migrate")
        
        return migrated_count
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        db.session.rollback()
        return 0
