#!/usr/bin/env python3
"""
Simple test script for ITC Epoch System
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from itc_epoch_system import ITCEpochBlock, ITCSourceEntry, ITCAllocationEntry, ITCEpochManager
from blockchain_models import db, User, MusicChain
from pentablock_itc_bridge import pentablock_itc_bridge

def test_itc_epoch_system():
    """Test the ITC epoch system"""
    
    # Create minimal Flask app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:root@localhost/MusicChainDatabase'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        try:
            # Test creating an epoch
            print("🧪 Testing ITC Epoch System...")
            
            # Create a test epoch
            epoch = ITCEpochManager.create_epoch()
            print(f"✅ Created epoch: {epoch.epoch_id}")
            
            # Test adding a source entry
            source = ITCEpochManager.add_source_entry(
                epoch.epoch_id, 
                'PENTABLOCK_FEE', 
                13.5,
                source_ref_id='test_pentablock_123',
                meta_json='{"test": true}'
            )
            print(f"✅ Created source entry: {source.id}")
            
            # Test adding an allocation entry
            allocation = ITCEpochManager.add_allocation_entry(
                epoch.epoch_id,
                'CREATOR_POOL',
                'user',
                5.0,
                recipient_id='1',
                meta_json='{"test": true}'
            )
            print(f"✅ Created allocation entry: {allocation.id}")
            
            # Test calculating totals
            epoch.calculate_totals()
            print(f"✅ Calculated totals:")
            print(f"   ITC In: {epoch.itc_in_total}")
            print(f"   ITC Out: {epoch.itc_out_total}")
            print(f"   Net Change: {epoch.itc_net_change}")
            
            # Test finalizing
            epoch.finalize()
            print(f"✅ Finalized epoch: {epoch.status}")
            
            # Test dashboard
            dashboard = pentablock_itc_bridge.get_epoch_dashboard()
            print(f"✅ Dashboard data: {dashboard['epoch_count']} epochs")
            
            print("🎉 All tests passed!")
            return True
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    test_itc_epoch_system()
