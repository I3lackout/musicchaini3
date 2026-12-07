#!/usr/bin/env python3
"""
Test script to verify BlockModel conflicts are resolved
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_blockmodel_imports():
    """Test that all BlockModel imports work without conflicts"""
    print("🧪 Testing BlockModel imports from different files...")
    
    try:
        # Test main blockchain_models import
        from blockchain_models import BlockModel as MainBlockModel
        print("✅ Main blockchain_models import successful")
        
        # Test live_session_blockchain import
        from live_session_blockchain import LiveSessionBlockModel
        print("✅ Live session blockchain import successful")
        
        # Test tx_blockchain import
        from tx_blockchain import BlockModel as TxBlockModel
        print("✅ TX blockchain import successful")
        
        # Test blockchain_base import
        from blockchain_base import BlockModel as BaseBlockModel
        print("✅ Blockchain base import successful")
        
        # Verify they all refer to the same class
        print(f"\n📋 Import verification:")
        print(f"  Main BlockModel: {MainBlockModel.__name__}")
        print(f"  LiveSession BlockModel: {LiveSessionBlockModel.__name__}")
        print(f"  TX BlockModel: {TxBlockModel.__name__}")
        print(f"  Base BlockModel: {BaseBlockModel.__name__}")
        
        # All should be the same underlying class
        if (MainBlockModel is LiveSessionBlockModel and 
            MainBlockModel is TxBlockModel and 
            MainBlockModel is BaseBlockModel):
            print("✅ All imports refer to the same underlying class")
            return True
        else:
            print("❌ Imports refer to different classes")
            return False
            
    except Exception as e:
        print(f"❌ Error testing BlockModel imports: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    try:
        success = test_blockmodel_imports()
        if success:
            print("\n✅ BlockModel conflict resolution test passed!")
        else:
            print("\n❌ BlockModel conflict resolution test failed!")
            sys.exit(1)
    except Exception as e:
        print(f"❌ Error in test: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
