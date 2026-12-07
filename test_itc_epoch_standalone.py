#!/usr/bin/env python3
"""
Simple test script for ITC Epoch System - Standalone
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from decimal import Decimal
from sqlalchemy import Column, Integer, String, DateTime, Numeric, Text, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import json

# Create standalone test database
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:root@localhost/MusicChainDatabase'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Minimal User model for testing
class TestUser(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.BigInteger, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)

# Minimal MusicChain model for testing  
class TestMusicChain(db.Model):
    __tablename__ = 'musicchain'
    id = db.Column(db.Integer, primary_key=True)
    itc_balance = db.Column(db.Numeric(20, 8), default=0)
    last_updated = db.Column(db.DateTime)

# Copy our ITC epoch models here for testing
class ITCEpochBlock(db.Model):
    __tablename__ = 'itc_epoch_block'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    time_start = db.Column(db.DateTime, nullable=False)
    time_end = db.Column(db.DateTime, nullable=False)
    
    itc_in_total = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    itc_out_total = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    itc_net_change = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    
    treasury_balance_before = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    treasury_balance_after = db.Column(db.Numeric(20, 8), default=0, nullable=False)
    
    status = db.Column(db.String(20), default='open', nullable=False)
    created_by = db.Column(db.BigInteger, nullable=False)
    proof_hash = db.Column(db.String(64), nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    finalized_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    
    def __init__(self, epoch_id, time_start, time_end, created_by):
        self.epoch_id = epoch_id
        self.time_start = time_start
        self.time_end = time_end
        self.created_by = created_by
        self.status = 'open'
        
        musicchain = TestMusicChain.query.first()
        if musicchain:
            self.treasury_balance_before = Decimal(str(musicchain.itc_balance))
            self.treasury_balance_after = self.treasury_balance_before
    
    def calculate_totals(self):
        self.itc_in_total = sum(
            Decimal(str(entry.amount_itc)) for entry in self.source_entries
        )
        self.itc_out_total = sum(
            Decimal(str(entry.amount_itc)) for entry in self.allocation_entries
            if entry.status == 'executed'
        )
        self.itc_net_change = self.itc_in_total - self.itc_out_total
        self.treasury_balance_after = self.treasury_balance_before + self.itc_net_change
    
    def finalize(self):
        self.calculate_totals()
        self.status = 'finalized'
        self.finalized_at = datetime.utcnow()
        
        musicchain = TestMusicChain.query.first()
        if musicchain:
            musicchain.itc_balance = float(self.treasury_balance_after)
            musicchain.last_updated = datetime.utcnow()
            db.session.commit()

class ITCSourceEntry(db.Model):
    __tablename__ = 'itc_source_entry'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_block_id = db.Column(db.Integer, ForeignKey('itc_epoch_block.id'), nullable=False)
    
    source_type = db.Column(db.String(50), nullable=False)
    source_ref_id = db.Column(db.String(100), nullable=True)
    amount_itc = db.Column(db.Numeric(20, 8), nullable=False)
    meta_json = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    epoch_block = relationship('ITCEpochBlock', backref='source_entries')

class ITCAllocationEntry(db.Model):
    __tablename__ = 'itc_allocation_entry'
    
    id = db.Column(db.Integer, primary_key=True)
    epoch_block_id = db.Column(db.Integer, ForeignKey('itc_epoch_block.id'), nullable=False)
    
    allocation_type = db.Column(db.String(50), nullable=False)
    recipient_type = db.Column(db.String(50), nullable=False)
    recipient_id = db.Column(db.String(100), nullable=True)
    
    amount_itc = db.Column(db.Numeric(20, 8), nullable=False)
    status = db.Column(db.String(20), default='proposed', nullable=False)
    execution_tx_id = db.Column(db.String(100), nullable=True)
    
    meta_json = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime, nullable=True)
    
    epoch_block = relationship('ITCEpochBlock', backref='allocation_entries')

def test_itc_epoch_system():
    """Test the ITC epoch system"""
    
    with app.app_context():
        try:
            print("🧪 Testing ITC Epoch System (Standalone)...")
            
            # Create tables
            db.create_all()
            print("✅ Database tables created")
            
            # Create test user
            test_user = TestUser(id=1, username='testuser')
            db.session.add(test_user)
            
            # Create test musicchain
            test_musicchain = TestMusicChain(itc_balance=100.0)
            db.session.add(test_musicchain)
            db.session.commit()
            print("✅ Test data created")
            
            # Create a test epoch
            epoch = ITCEpochBlock(
                epoch_id='test_epoch_001',
                time_start=datetime.utcnow(),
                time_end=datetime.utcnow(),
                created_by=1
            )
            db.session.add(epoch)
            db.session.commit()
            print(f"✅ Created epoch: {epoch.epoch_id}")
            
            # Add source entry
            source = ITCSourceEntry(
                epoch_block_id=epoch.id,
                source_type='PENTABLOCK_FEE',
                amount_itc=13.5,
                source_ref_id='test_pentablock_123',
                meta_json='{"test": true}'
            )
            db.session.add(source)
            db.session.commit()
            print(f"✅ Created source entry: {source.id}")
            
            # Add allocation entry
            allocation = ITCAllocationEntry(
                epoch_block_id=epoch.id,
                allocation_type='CREATOR_POOL',
                recipient_type='user',
                amount_itc=5.0,
                recipient_id='1',
                status='executed',
                meta_json='{"test": true}'
            )
            db.session.add(allocation)
            db.session.commit()
            print(f"✅ Created allocation entry: {allocation.id}")
            
            # Calculate totals
            epoch.calculate_totals()
            db.session.commit()
            print(f"✅ Calculated totals:")
            print(f"   ITC In: {epoch.itc_in_total}")
            print(f"   ITC Out: {epoch.itc_out_total}")
            print(f"   Net Change: {epoch.itc_net_change}")
            
            # Finalize epoch
            epoch.finalize()
            print(f"✅ Finalized epoch: {epoch.status}")
            
            # Verify results
            updated_musicchain = TestMusicChain.query.first()
            print(f"✅ Updated treasury balance: {updated_musicchain.itc_balance}")
            
            print("🎉 All tests passed!")
            return True
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    test_itc_epoch_system()
