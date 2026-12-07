"""
I3 SubBlock Model - Missing model for i3_subblock table
"""

from blockchain_models import db, BigInteger, DateTime, Text, Boolean
from datetime import datetime

class I3SubBlock(db.Model):
    """Model for i3_subblock table"""
    __tablename__ = 'i3_subblock'
    
    id = db.Column(BigInteger, primary_key=True)
    # Add other columns as needed based on the actual table structure
    created_at = db.Column(DateTime, default=datetime.utcnow)
    data = db.Column(Text, nullable=True)
    processed = db.Column(Boolean, default=False)
    
    # Relationships
    # pentablock = db.relationship('_BlockModel', back_populates='subblocks')  # Temporarily disabled

# Import this model to fix the relationship issue
def register_i3_subblock():
    """Register the I3SubBlock model"""
    return I3SubBlock
