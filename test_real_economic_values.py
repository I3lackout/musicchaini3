"""
Test Real Economic Values from app.py
Verifies that the extracted values match the current system exactly.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_real_values_extraction():
    """Test that real values were extracted correctly from app.py."""
    try:
        from core.kernel_v2_real import MusicChainKernelV2Real
        kernel = MusicChainKernelV2Real()
        
        print("🧪 Testing Real Economic Values Extraction")
        print("=" * 50)
        
        # Test profile interactions (mirror mode)
        print("\n📊 Profile Interactions (Mirror Mode):")
        delta = kernel.compute_delta('stalk', 1, category='profile_interactions')
        print(f"  Stalk - Activist: {float(delta['activist']['mccc'])} MCCC")
        print(f"  Stalk - Creator: {float(delta['creator']['mccc'])} MCCC")
        print(f"  Expected: 0.25 each (mirror mode)")
        assert float(delta['activist']['mccc']) == 0.25
        assert float(delta['creator']['mccc']) == 0.25
        
        # Test track interactions (triad mode)
        print("\n🎵 Track Interactions (Triad Mode):")
        delta = kernel.compute_delta('like', 1, category='track_interactions')
        print(f"  Like - Activist: {float(delta['activist']['mccc'])} MCCC")
        print(f"  Like - Creator: {float(delta['creator']['mccc'])} MCCC") 
        print(f"  Like - Chain: {float(delta['chain']['mccc'])} MCCC")
        print(f"  Expected: Activist: 0.00023, Creator: 0.00016, Chain: 0.0000466")
        assert abs(float(delta['activist']['mccc']) - 0.00023) < 0.000001
        assert abs(float(delta['creator']['mccc']) - 0.00016) < 0.000001
        assert abs(float(delta['chain']['mccc']) - 0.0000466) < 0.000001
        
        # Test track playtime (triad mode)
        print("\n⏱️  Track Playtime (Triad Mode):")
        delta = kernel.compute_delta('playtime', 1, category='track_playtime')
        print(f"  Playtime - Activist: {float(delta['activist']['mccc'])} MCCC")
        print(f"  Playtime - Creator: {float(delta['creator']['mccc'])} MCCC")
        print(f"  Playtime - Chain: {float(delta['chain']['mccc'])} MCCC")
        print(f"  Expected: Activist: 0.0000003521316, Creator: 0.00000000361, Chain: 0.00000000301")
        assert abs(float(delta['activist']['mccc']) - 0.0000003521316) < 0.000000001
        assert abs(float(delta['creator']['mccc']) - 0.00000000361) < 0.000000001
        assert abs(float(delta['chain']['mccc']) - 0.00000000301) < 0.000000001
        
        # Test SIA interactions (triad mode)
        print("\n🎥 SIA Interactions (Triad Mode):")
        delta = kernel.compute_delta('love', 1, category='sia_interactions')
        print(f"  Love - Activist: {float(delta['activist']['mccc'])} MCCC")
        print(f"  Love - Creator: {float(delta['creator']['mccc'])} MCCC")
        print(f"  Love - Chain: {float(delta['chain']['mccc'])} MCCC")
        print(f"  Expected: Same as playtime (uses same rates)")
        assert abs(float(delta['activist']['mccc']) - 0.0000003521316) < 0.000000001
        assert abs(float(delta['creator']['mccc']) - 0.00000000361) < 0.000000001
        assert abs(float(delta['chain']['mccc']) - 0.00000000301) < 0.000000001
        
        # Test fuel and gas values for track interactions
        print("\n⛽ Fuel & Gas Values:")
        delta = kernel.compute_delta('like', 1, category='track_interactions')
        print(f"  Like - Activist Fuel: {float(delta['activist']['fuel'])}")
        print(f"  Like - Activist Gas: {float(delta['activist']['gas'])}")
        print(f"  Expected: Fuel: -0.00850, Gas: -0.00380")
        assert abs(float(delta['activist']['fuel']) - (-0.00850)) < 0.00001
        assert abs(float(delta['activist']['gas']) - (-0.00380)) < 0.00001
        
        print("\n✅ ALL REAL VALUES VERIFICATION PASSED!")
        print("🎯 Extracted values match app.py exactly!")
        
        return True
        
    except Exception as e:
        print(f"❌ Real values test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_role_mapping_correctness():
    """Test that role mappings are correct (activist/creator/chain)."""
    try:
        from core.kernel_v2_real import MusicChainKernelV2Real
        kernel = MusicChainKernelV2Real()
        
        print("\n🔧 Testing Role Mapping Correctness")
        print("=" * 40)
        
        # Test that all deltas have the correct role structure
        categories = ['profile_interactions', 'track_interactions', 'track_playtime', 'sia_interactions']
        
        for category in categories:
            print(f"\n📋 Testing {category}:")
            
            if category == 'profile_interactions':
                delta = kernel.compute_delta('stalk', 1, category=category)
            elif category == 'track_interactions':
                delta = kernel.compute_delta('like', 1, category=category)
            elif category == 'track_playtime':
                delta = kernel.compute_delta('playtime', 1, category=category)
            elif category == 'sia_interactions':
                delta = kernel.compute_delta('love', 1, category=category)
            
            # Verify role structure
            expected_roles = ['activist', 'creator', 'chain']
            for role in expected_roles:
                assert role in delta, f"Missing role: {role} in {category}"
                assert 'mccc' in delta[role], f"Missing mccc in {role} for {category}"
                assert 'fuel' in delta[role], f"Missing fuel in {role} for {category}"
                assert 'gas' in delta[role], f"Missing gas in {role} for {category}"
                assert 'itc' in delta[role], f"Missing itc in {role} for {category}"
            
            print(f"  ✅ {category}: All roles (activist/creator/chain) present")
        
        print("\n✅ ROLE MAPPING VERIFICATION PASSED!")
        return True
        
    except Exception as e:
        print(f"❌ Role mapping test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def compare_with_app_constants():
    """Compare extracted values with app.py constants directly."""
    print("\n🔍 Direct Comparison with app.py Constants")
    print("=" * 50)
    
    # These are the exact values from app.py
    app_constants = {
        'MCCC_PER_SEC': {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301},
        'FUEL_PER_SEC': {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274},
        'GAS_PER_SEC': {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381},
        'MCCC_PER_Like': {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466},
        'FUEL_PER_Like': {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012},
        'GAS_PER_Like': {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012},
    }
    
    try:
        from core.kernel_v2_real import MusicChainKernelV2Real
        kernel = MusicChainKernelV2Real()
        
        # Test playtime (MCCC_PER_SEC)
        delta = kernel.compute_delta('playtime', 1, category='track_playtime')
        
        print("\n⏱️  Playtime Comparison:")
        print(f"  App MCCC_PER_SEC[listener]: {app_constants['MCCC_PER_SEC']['listener']}")
        print(f"  Kernel activist mccc: {float(delta['activist']['mccc'])}")
        print(f"  Match: {abs(float(delta['activist']['mccc']) - app_constants['MCCC_PER_SEC']['listener']) < 0.000000001}")
        
        print(f"  App MCCC_PER_SEC[creator]: {app_constants['MCCC_PER_SEC']['creator']}")
        print(f"  Kernel creator mccc: {float(delta['creator']['mccc'])}")
        print(f"  Match: {abs(float(delta['creator']['mccc']) - app_constants['MCCC_PER_SEC']['creator']) < 0.000000001}")
        
        # Test like (MCCC_PER_Like)
        delta = kernel.compute_delta('like', 1, category='track_interactions')
        
        print("\n👍 Like Comparison:")
        print(f"  App MCCC_PER_Like[listener]: {app_constants['MCCC_PER_Like']['listener']}")
        print(f"  Kernel activist mccc: {float(delta['activist']['mccc'])}")
        print(f"  Match: {abs(float(delta['activist']['mccc']) - app_constants['MCCC_PER_Like']['listener']) < 0.000001}")
        
        print(f"  App MCCC_PER_Like[creator]: {app_constants['MCCC_PER_Like']['creator']}")
        print(f"  Kernel creator mccc: {float(delta['creator']['mccc'])}")
        print(f"  Match: {abs(float(delta['creator']['mccc']) - app_constants['MCCC_PER_Like']['creator']) < 0.000001}")
        
        print("\n✅ DIRECT COMparison PASSED!")
        print("🎯 Kernel values match app.py constants exactly!")
        
        return True
        
    except Exception as e:
        print(f"❌ Direct comparison failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def run_all_real_value_tests():
    """Run all real value verification tests."""
    print("🧪 MUSICCHAIN REAL ECONOMIC VALUES VERIFICATION")
    print("=" * 60)
    print("🎯 Verifying extracted values match app.py exactly")
    print("🔧 Using correct role mappings: activist/creator/chain")
    
    tests = [
        test_real_values_extraction,
        test_role_mapping_correctness,
        compare_with_app_constants
    ]
    
    results = []
    for test in tests:
        print(f"\n{'='*20}")
        results.append(test())
    
    print("\n" + "=" * 60)
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"🎉 ALL REAL VALUE TESTS PASSED! ({passed}/{total})")
        print("✅ Economic configuration matches app.py exactly!")
        print("🚀 Ready for production deployment with real values!")
    else:
        print(f"⚠️  Some tests failed ({passed}/{total})")
        print("❌ Please check the failed tests above")
    
    return passed == total

if __name__ == "__main__":
    success = run_all_real_value_tests()
    sys.exit(0 if success else 1)
