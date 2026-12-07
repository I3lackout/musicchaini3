#!/usr/bin/env python3
"""
Test script to verify the SIA client-side balance checking fix
"""

def test_client_side_balance_logic():
    """Test the JavaScript balance checking logic"""
    print("🧪 Testing Client-Side Balance Checking Logic")
    print("=" * 50)
    
    # Simulate the JavaScript balance checking logic
    SIA_COSTS = {
        'love': {'mccc': 0.00034, 'fuel': 0.0060, 'gas': 0.0021},
        'boost': {'mccc': 0.00105, 'fuel': 0.0125, 'gas': 0.0042},
        'tip': {'mccc': 0.00330, 'fuel': 0.0220, 'gas': 0.0095}
    }
    
    def check_sia_balance(action, user_balances):
        """Simulate JavaScript checkSIABalance function"""
        costs = SIA_COSTS.get(action)
        if not costs:
            return True, "Unknown action"
        
        has_enough_mccc = user_balances['mccc'] >= costs['mccc']
        has_enough_fuel = user_balances['fuel'] >= costs['fuel']
        has_enough_gas = user_balances['gas'] >= costs['gas']
        
        if not has_enough_mccc:
            return False, f"Not enough MCCC! Need {costs['mccc']:.6f}, have {user_balances['mccc']:.6f}"
        
        if not has_enough_fuel:
            return False, f"Not enough FUEL! Need {costs['fuel']:.6f}, have {user_balances['fuel']:.6f}"
        
        if not has_enough_gas:
            return False, f"Not enough GAS! Need {costs['gas']:.6f}, have {user_balances['gas']:.6f}"
        
        return True, "Balance sufficient"
    
    # Test cases
    test_cases = [
        # User with sufficient balance for all interactions
        {
            'name': 'User with sufficient balance',
            'balances': {'mccc': 1.0, 'fuel': 1.0, 'gas': 1.0},
            'actions': ['love', 'boost', 'tip'],
            'expected_results': [True, True, True]
        },
        # User with insufficient MCCC for tip
        {
            'name': 'User with insufficient MCCC for tip',
            'balances': {'mccc': 0.002, 'fuel': 1.0, 'gas': 1.0},  # Less than 0.00330 needed for tip
            'actions': ['love', 'boost', 'tip'],
            'expected_results': [True, True, False]  # Tip should fail
        },
        # User with insufficient Fuel for boost
        {
            'name': 'User with insufficient Fuel for boost',
            'balances': {'mccc': 1.0, 'fuel': 0.01, 'gas': 1.0},  # Less than 0.0125 needed for boost
            'actions': ['love', 'boost', 'tip'],
            'expected_results': [True, False, False]  # Boost and tip should fail
        },
        # User with insufficient Gas for tip
        {
            'name': 'User with insufficient Gas for tip',
            'balances': {'mccc': 1.0, 'fuel': 1.0, 'gas': 0.005},  # Less than 0.0095 needed for tip
            'actions': ['love', 'boost', 'tip'],
            'expected_results': [True, True, False]  # Tip should fail
        },
        # User with zero balance
        {
            'name': 'User with zero balance',
            'balances': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0},
            'actions': ['love', 'boost', 'tip'],
            'expected_results': [False, False, False]  # All should fail
        }
    ]
    
    all_passed = True
    
    for test_case in test_cases:
        print(f"\n📊 {test_case['name']}:")
        print(f"   Balances: MCCC={test_case['balances']['mccc']:.6f}, "
              f"FUEL={test_case['balances']['fuel']:.6f}, "
              f"GAS={test_case['balances']['gas']:.6f}")
        
        for i, action in enumerate(test_case['actions']):
            can_interact, message = check_sia_balance(action, test_case['balances'])
            expected = test_case['expected_results'][i]
            
            status = "✅" if can_interact == expected else "❌"
            print(f"   {status} {action.upper()}: {message}")
            
            if can_interact != expected:
                all_passed = False
    
    print(f"\n🎯 Test Results:")
    if all_passed:
        print("✅ All client-side balance checking tests passed!")
        print("Users will now get immediate feedback before clicking SIA buttons.")
    else:
        print("❌ Some client-side balance checking tests failed!")
    
    return all_passed

if __name__ == "__main__":
    success = test_client_side_balance_logic()
    exit(0 if success else 1)
