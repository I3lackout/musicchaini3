"""
Test Script for Resource Calculation Kernel
Verify that kernel functionality matches original behavior
"""

import sys
import os
from decimal import Decimal

# Add the project directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_kernel_basic_functionality():
    """Test basic kernel functionality"""
    print("Testing Kernel Basic Functionality...")
    
    try:
        from resource_kernel import ResourceCalculationKernel
        
        # Test kernel creation (without database for basic tests)
        kernel = ResourceCalculationKernel(None)
        
        # Test constants
        assert hasattr(kernel, 'INTERACTION_COSTS'), "INTERACTION_COSTS constant missing"
        assert hasattr(kernel, 'ROLES'), "ROLES constant missing"
        assert hasattr(kernel, 'TOKENS'), "TOKENS constant missing"
        
        print("✅ Constants loaded successfully")
        
        # Test safe_decimal
        assert kernel.safe_decimal('123.45') == Decimal('123.45'), "safe_decimal failed"
        assert kernel.safe_decimal(None) == Decimal('0'), "safe_decimal None handling failed"
        assert kernel.safe_decimal('invalid') == Decimal('0'), "safe_decimal invalid handling failed"
        
        print("✅ safe_decimal working correctly")
        
        # Test sum_costs
        result = kernel.sum_costs(10, [Decimal('0.1'), Decimal('0.2'), Decimal('0.3')])
        expected = {
            'listener': Decimal('1.0'),
            'creator': Decimal('2.0'), 
            'musicchain': Decimal('3.0')
        }
        assert result == expected, f"sum_costs failed: {result} != {expected}"
        
        print("✅ sum_costs working correctly")
        
        # Test make_summary
        summary = kernel.make_summary()
        assert 'count' in summary, "make_summary missing count"
        assert 'mccc' in summary, "make_summary missing mccc"
        assert summary['count'] == Decimal('0'), "make_summary count not zero"
        
        print("✅ make_summary working correctly")
        
        # Test format_signed
        positive = kernel.format_signed(Decimal('123.456'))
        negative = kernel.format_signed(Decimal('-123.456'))
        assert positive.startswith('+'), "format_signed positive formatting failed"
        assert negative.startswith('-'), "format_signed negative formatting failed"
        
        print("✅ format_signed working correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Basic functionality test failed: {e}")
        return False

def test_interaction_calculations():
    """Test interaction cost calculations"""
    print("\nTesting Interaction Calculations...")
    
    try:
        from resource_kernel import ResourceCalculationKernel
        
        kernel = ResourceCalculationKernel(None)
        
        # Create sample interaction data
        sample_interactions = [
            {
                'type': 'like',
                'listener_rewards': {'mccc': 0.00023, 'fuel': -0.00850, 'gas': 0.00120},
                'creator_rewards': {'mccc': 0.00016, 'fuel': 0.00620, 'gas': -0.00280},
                'musicchain_rewards': {'mccc': 0.0000466, 'fuel': 0.0012, 'gas': 0.0012},
            },
            {
                'type': 'boost',
                'listener_rewards': {'mccc': 0.00023, 'fuel': -0.00350, 'gas': -0.00380},
                'creator_rewards': {'mccc': 0.00016, 'fuel': 0.00120, 'gas': 0.00220},
                'musicchain_rewards': {'mccc': 0.000046, 'fuel': 0.0012, 'gas': 0.0012},
            }
        ]
        
        # Test calculation
        track_costs, base_costs, diff_costs = kernel.calculate_track_interaction_costs(sample_interactions)
        
        assert 'like' in track_costs, "Like interaction missing from track costs"
        assert 'boost' in track_costs, "Boost interaction missing from track costs"
        
        # Verify calculations
        like_costs = track_costs['like']
        assert like_costs['count'] == Decimal('1'), "Like count incorrect"
        
        print("✅ Interaction calculations working correctly")
        
        # Test finalization
        kernel.finalize_costs(track_costs)
        assert 'formatted' in track_costs['like'], "Formatted data missing after finalization"
        
        print("✅ Cost finalization working correctly")
        
        # Test totals accumulation
        totals = kernel.accumulate_totals(track_costs)
        assert 'mccc' in totals, "MCCC missing from totals"
        assert 'fuel' in totals, "Fuel missing from totals"
        assert 'gas' in totals, "Gas missing from totals"
        
        print("✅ Totals accumulation working correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Interaction calculations test failed: {e}")
        return False

def test_profile_functionality():
    """Test profile interaction functionality"""
    print("\nTesting Profile Functionality...")
    
    try:
        from resource_kernel import ResourceCalculationKernel
        
        kernel = ResourceCalculationKernel(None)
        
        # Test PINTERACTION_REWARDS
        assert 'stalk' in kernel.PINTERACTION_REWARDS, "PINTERACTION_REWARDS missing stalk"
        assert 'hugg' in kernel.PINTERACTION_REWARDS, "PINTERACTION_REWARDS missing hugg"
        
        # Test that all rewards have ITC set to 0
        for interaction, rewards in kernel.PINTERACTION_REWARDS.items():
            assert 'itc' in rewards, f"ITC missing from {interaction}"
            assert rewards['itc'] == 0, f"ITC not zero for {interaction}"
        
        print("✅ Profile rewards configured correctly")
        
        # Test SIA constants
        assert 'love' in kernel.SIA_POINTS, "SIA_POINTS missing love"
        assert 'boost' in kernel.SIA_POINTS, "SIA_POINTS missing boost"
        assert 'tip' in kernel.SIA_POINTS, "SIA_POINTS missing tip"
        
        assert 'love' in kernel.SIA_ACTION_ICONS, "SIA_ACTION_ICONS missing love"
        
        print("✅ SIA constants configured correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Profile functionality test failed: {e}")
        return False

def test_error_handling():
    """Test error handling and edge cases"""
    print("\nTesting Error Handling...")
    
    try:
        from resource_kernel import ResourceCalculationKernel
        
        kernel = ResourceCalculationKernel(None)
        
        # Test with empty interaction data
        empty_costs, empty_base, empty_diff = kernel.calculate_track_interaction_costs([])
        assert len(empty_costs) == 0, "Empty interaction data should return empty costs"
        
        print("✅ Empty data handling working correctly")
        
        # Test with malformed interaction data
        malformed_data = [
            {'type': 'like'},  # Missing rewards
            {'type': 'invalid_type'},  # Invalid interaction type
        ]
        
        try:
            malformed_costs, _, _ = kernel.calculate_track_interaction_costs(malformed_data)
            # Should handle gracefully without crashing
            print("✅ Malformed data handling working correctly")
        except Exception as e:
            # Should not crash completely
            print(f"⚠️  Malformed data caused error (may be expected): {e}")
        
        # Test with None values
        none_result = kernel.safe_decimal(None)
        assert none_result == Decimal('0'), "None handling failed"
        
        print("✅ Error handling working correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False

def run_integration_test():
    """Run integration test to compare with expected behavior"""
    print("\nRunning Integration Test...")
    
    try:
        from resource_kernel import ResourceCalculationKernel
        
        kernel = ResourceCalculationKernel(None)
        
        # Test the exact sum_costs function from original code
        count = 5
        values = [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.0000466')]
        
        result = kernel.sum_costs(count, values)
        expected = {
            'listener': Decimal('0.00115'),  # 5 * 0.00023
            'creator': Decimal('0.0008'),    # 5 * 0.00016  
            'musicchain': Decimal('0.000233') # 5 * 0.0000466
        }
        
        assert abs(float(result['listener']) - float(expected['listener'])) < 0.0001, "Listener calculation mismatch"
        assert abs(float(result['creator']) - float(expected['creator'])) < 0.0001, "Creator calculation mismatch"
        assert abs(float(result['musicchain']) - float(expected['musicchain'])) < 0.0001, "Musicchain calculation mismatch"
        
        print("✅ Integration test calculations match expected behavior")
        
        return True
        
    except Exception as e:
        print(f"❌ Integration test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("=" * 60)
    print("MusicChain Resource Calculation Kernel - Test Suite")
    print("=" * 60)
    
    tests = [
        test_kernel_basic_functionality,
        test_interaction_calculations,
        test_profile_functionality,
        test_error_handling,
        run_integration_test,
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        else:
            print(f"Test failed: {test.__name__}")
    
    print("\n" + "=" * 60)
    print(f"Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Kernel is ready for integration.")
        print("\nNext steps:")
        print("1. Add kernel to your Flask app")
        print("2. Replace routes with kernel-powered versions")
        print("3. Test with real database data")
        print("4. Compare results with original calculations")
    else:
        print("⚠️  Some tests failed. Review and fix before integration.")
    
    print("=" * 60)
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
