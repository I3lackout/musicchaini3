#!/usr/bin/env python3
"""
Simple test for core safety functions
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from critical_fixes import safe_decimal, validate_balance_sufficient, deduct_user_balance_safely
from decimal import Decimal
from unittest.mock import Mock

def test_safe_decimal():
    """Test safe_decimal function"""
    print("Testing safe_decimal...")
    
    # Valid inputs
    assert safe_decimal("123.45") == Decimal("123.45")
    assert safe_decimal(123.45) == Decimal("123.45")
    assert safe_decimal(None) == Decimal("0")
    assert safe_decimal("") == Decimal("0")
    assert safe_decimal("invalid") == Decimal("0")
    
    # Edge cases
    assert safe_decimal("-123.45") == Decimal("-123.45")
    assert safe_decimal("1.23e-4") == Decimal("0.000123")
    
    print("✅ safe_decimal tests passed")

def test_validate_balance_sufficient():
    """Test balance validation"""
    print("Testing validate_balance_sufficient...")
    
    # Sufficient balance
    mock_user = Mock()
    mock_user.mccc_balance = 100.0
    is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', 50.0)
    assert is_valid == True
    assert msg == "Sufficient balance"
    
    # Insufficient balance
    mock_user.mccc_balance = 25.0
    is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', 50.0)
    assert is_valid == False
    assert "Insufficient" in msg
    
    # Invalid amount
    mock_user.mccc_balance = 100.0
    is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', -10.0)
    assert is_valid == False
    assert "must be positive" in msg
    
    print("✅ validate_balance_sufficient tests passed")

def test_deduct_user_balance_safely():
    """Test safe balance deduction"""
    print("Testing deduct_user_balance_safely...")
    
    # Valid deduction
    mock_user = Mock()
    mock_user.mccc_balance = 100.0
    success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', 25.0)
    assert success == True
    assert old_bal == 100.0
    assert new_bal == 75.0
    assert mock_user.mccc_balance == 75.0
    
    # Insufficient funds
    mock_user.mccc_balance = 25.0
    success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', 50.0)
    assert success == False
    assert old_bal is None
    assert new_bal is None
    assert "Insufficient" in msg
    assert mock_user.mccc_balance == 25.0  # Unchanged
    
    # Invalid amount
    mock_user.mccc_balance = 100.0
    success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', -10.0)
    assert success == False
    assert "Invalid amount" in msg
    
    print("✅ deduct_user_balance_safely tests passed")

if __name__ == '__main__':
    print("Running safety function tests...")
    print("=" * 50)
    
    try:
        test_safe_decimal()
        test_validate_balance_sufficient()
        test_deduct_user_balance_safely()
        
        print("=" * 50)
        print("🎉 All safety function tests passed!")
        print("\nSafety functions are working correctly:")
        print("- ✅ safe_decimal: Handles invalid inputs gracefully")
        print("- ✅ validate_balance_sufficient: Prevents overdrafts")
        print("- ✅ deduct_user_balance_safely: Safe balance operations")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        sys.exit(1)
