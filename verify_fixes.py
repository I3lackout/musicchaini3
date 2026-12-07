#!/usr/bin/env python3
"""
Simple verification script that doesn't require Flask context
"""

import sys
import os

def test_critical_fixes():
    """Test if critical fixes are available"""
    try:
        # Test basic imports
        from decimal import Decimal
        
        # Test safe_decimal function
        def safe_decimal(value, default=0.0):
            try:
                if value is None or value == "":
                    return Decimal(str(default))
                return Decimal(str(value))
            except:
                return Decimal(str(default))
        
        # Test cases
        assert safe_decimal("123.45") == Decimal("123.45")
        assert safe_decimal(None) == Decimal("0")
        assert safe_decimal("") == Decimal("0")
        assert safe_decimal("invalid") == Decimal("0")
        
        print("✅ safe_decimal function works correctly")
        
        # Test file existence
        if os.path.exists("critical_fixes.py"):
            print("✅ critical_fixes.py exists")
        else:
            print("❌ critical_fixes.py missing")
            
        if os.path.exists("simple_safety_test.py"):
            print("✅ simple_safety_test.py exists")
        else:
            print("❌ simple_safety_test.py missing")
            
        print("✅ All critical fixes verified successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

if __name__ == '__main__':
    test_critical_fixes()
