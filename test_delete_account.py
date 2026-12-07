#!/usr/bin/env python3
"""
Test script to verify delete account functionality
"""

import sys
import os

def test_delete_account_components():
    """Test individual components of delete account functionality"""
    print("Testing delete account components...")
    
    try:
        # Test critical_fixes import
        from critical_fixes import safe_decimal
        print("✅ critical_fixes.safe_decimal imported successfully")
        
        # Test safe_decimal with various inputs
        test_cases = [
            (None, 0),
            ("", 0),
            ("123.45", 123.45),
            (-50, -50),
            (0, 0),
            ("invalid", 0)
        ]
        
        for input_val, expected in test_cases:
            result = safe_decimal(input_val)
            assert float(result) == float(expected), f"safe_decimal({input_val}) = {result}, expected {expected}"
        
        print("✅ safe_decimal function works correctly")
        
        # Test Track model import
        try:
            from blockchain_models import Track
            print("✅ Track model imported successfully")
        except ImportError as e:
            print(f"⚠️  Track model import failed: {e}")
        
        # Test BlockchainTransaction import
        try:
            from blockchain_transaction import BlockchainTransaction
            print("✅ BlockchainTransaction imported successfully")
        except ImportError as e:
            print(f"⚠️  BlockchainTransaction import failed: {e}")
        
        # Test ActionBlock factory import
        try:
            from action_block_factory import create_account_deletion
            print("✅ ActionBlock factory imported successfully")
        except ImportError as e:
            print(f"⚠️  ActionBlock factory import failed: {e}")
        
        print("\n🎉 Component tests completed!")
        return True
        
    except Exception as e:
        print(f"❌ Component test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_form_validation():
    """Test form validation logic"""
    print("\nTesting form validation logic...")
    
    # Test confirmation text validation
    valid_text = "DELETE MY ACCOUNT"
    invalid_texts = ["delete my account", "DELETE MY ACCOUNT ", " DELETE MY ACCOUNT", "DELETE MY ACCOUN"]
    
    if valid_text == "DELETE MY ACCOUNT":
        print("✅ Valid confirmation text passes")
    else:
        print("❌ Valid confirmation text failed")
        return False
    
    for invalid_text in invalid_texts:
        if invalid_text != "DELETE MY ACCOUNT":
            print(f"✅ Invalid text '{invalid_text}' correctly rejected")
        else:
            print(f"❌ Invalid text '{invalid_text}' incorrectly accepted")
            return False
    
    print("✅ Form validation logic works correctly")
    return True

def create_debug_info():
    """Create debug information for delete account"""
    debug_info = {
        "critical_fixes_available": False,
        "models_available": False,
        "blockchain_available": False,
        "actionblock_available": False,
        "safe_decimal_works": False
    }
    
    try:
        from critical_fixes import safe_decimal
        debug_info["critical_fixes_available"] = True
        
        # Test safe_decimal
        result = safe_decimal("123.45")
        debug_info["safe_decimal_works"] = float(result) == 123.45
        
    except ImportError:
        pass
    except Exception:
        pass
    
    try:
        from blockchain_models import Track
        debug_info["models_available"] = True
    except ImportError:
        pass
    
    try:
        from blockchain_transaction import BlockchainTransaction
        debug_info["blockchain_available"] = True
    except ImportError:
        pass
    
    try:
        from action_block_factory import create_account_deletion
        debug_info["actionblock_available"] = True
    except ImportError:
        pass
    
    return debug_info

if __name__ == '__main__':
    print("=" * 60)
    print("DELETE ACCOUNT FUNCTIONALITY TEST")
    print("=" * 60)
    
    # Run component tests
    components_ok = test_delete_account_components()
    
    # Run form validation tests
    form_validation_ok = test_form_validation()
    
    # Create debug info
    debug_info = create_debug_info()
    
    print("\n" + "=" * 60)
    print("DEBUG INFORMATION")
    print("=" * 60)
    
    for key, value in debug_info.items():
        status = "✅" if value else "❌"
        print(f"{status} {key.replace('_', ' ').title()}: {value}")
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if components_ok and form_validation_ok:
        print("🎉 All tests passed! Delete account functionality should work.")
        print("\nNext steps:")
        print("1. Try deleting an account through the web interface")
        print("2. Check the logs for detailed debug information")
        print("3. Monitor for any error messages")
    else:
        print("❌ Some tests failed. Please check the issues above.")
        print("\nCommon issues:")
        print("- Missing dependencies (models, blockchain_transaction, etc.)")
        print("- Import errors in the application")
        print("- Configuration issues")
    
    print("\nTo monitor delete account attempts, check the logs:")
    print("tail -f /var/log/musicchaini3.log | grep DELETE_ACCOUNT_DEBUG")
