#!/usr/bin/env python3
"""
Test script to manually trigger live session summary creation with Flask context
"""

import sys
import os
sys.path.append('/root/MusicChain-iThree/musicchaini3')

# Import the Flask app to get context
from app import app
from live_session_blockchain import create_live_session_host_summary_block

def test_summary_creation_with_context():
    """Test summary creation within Flask app context"""
    
    print("🧪 Testing live session summary creation with Flask context...")
    
    # Test with a recent session ID (change as needed)
    test_session_id = 40  # Use the most recent session from logs
    test_host_id = 1      # I3LACKOUT's user ID
    
    print(f"🔍 Testing with session_id={test_session_id}, host_id={test_host_id}")
    
    with app.app_context():
        try:
            # Call the summary function within app context
            summary_block = create_live_session_host_summary_block(
                session_id=test_session_id,
                host_id=test_host_id
            )
            
            if summary_block:
                print(f"✅ SUCCESS: Summary block created with index {summary_block.index}")
                print(f"📊 Block type: {summary_block.block_type}")
                print(f"📊 Timestamp: {summary_block.timestamp}")
                return True
            else:
                print("❌ FAILED: Summary function returned None")
                return False
                
        except Exception as e:
            print(f"❌ ERROR: Exception during summary creation: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    success = test_summary_creation_with_context()
    if success:
        print("🎉 Summary creation test PASSED")
    else:
        print("💥 Summary creation test FAILED")
    
    sys.exit(0 if success else 1)
