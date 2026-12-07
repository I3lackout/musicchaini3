#!/usr/bin/env python3
"""
Test ITC Epoch System via Flask App Context
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from itc_epoch_system import ITCEpochManager
from pentablock_itc_bridge import get_itc_epoch_dashboard
from datetime import datetime

def test_itc_epoch_via_app():
    """Test ITC epoch system through Flask app context"""
    
    with app.app_context():
        try:
            print("🧪 Testing ITC Epoch System via Flask App...")
            
            # Test creating an epoch
            epoch = ITCEpochManager.create_epoch()
            print(f"✅ Created epoch: {epoch.epoch_id}")
            
            # Test dashboard
            dashboard = get_itc_epoch_dashboard()
            print(f"✅ Dashboard data:")
            print(f"   Current epoch: {dashboard.get('current_epoch', {}).get('epoch_id', 'None')}")
            print(f"   Treasury balance: {dashboard.get('treasury_balance', 0)}")
            print(f"   Epoch count: {dashboard.get('epoch_count', 0)}")
            
            # Test processing pentablocks
            from pentablock_itc_bridge import auto_process_pentablocks
            processed = auto_process_pentablocks()
            print(f"✅ Processed {processed} pentablocks")
            
            print("🎉 ITC Epoch System is working!")
            return True
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    test_itc_epoch_via_app()
