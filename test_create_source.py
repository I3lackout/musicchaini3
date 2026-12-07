#!/usr/bin/env python3
"""
Test ITC Source Entry Creation
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from itc_epoch_system import ITCEpochManager, ITCSourceEntry
from blockchain_models import db
from datetime import datetime

def test_create_source_entry():
    """Create a test ITC source entry"""
    
    with app.app_context():
        try:
            print("🧪 Creating test ITC source entry...")
            
            # Get current epoch
            current_epoch = ITCEpochManager.get_current_epoch()
            if not current_epoch:
                print("❌ No current epoch found")
                return False
            
            # Create test source entry
            source = ITCSourceEntry(
                epoch_block_id=current_epoch.id,
                source_type='PENTABLOCK_FEE',
                source_ref_id='test_pentablock_001',
                source_ref_type='pentablock',
                amount_itc=13.0,
                meta_json='{"test": true, "description": "Test pentablock fee"}'
            )
            
            db.session.add(source)
            db.session.commit()
            
            print(f"✅ Created test ITC source entry:")
            print(f"   Epoch: {current_epoch.epoch_id}")
            print(f"   Amount: 13.0 ITC")
            print(f"   Source: PENTABLOCK_FEE")
            print(f"   Reference: test_pentablock_001")
            
            # Update epoch totals
            current_epoch.calculate_totals()
            db.session.commit()
            
            print(f"✅ Updated epoch totals:")
            print(f"   ITC In: {current_epoch.itc_in_total}")
            print(f"   Net Change: {current_epoch.itc_net_change}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    test_create_source_entry()
