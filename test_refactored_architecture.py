"""
Test Refactored Architecture
Simple test to verify the new clean architecture works correctly.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_kernel_import():
    """Test that the kernel can be imported and instantiated."""
    try:
        from core.kernel import MusicChainKernel
        kernel = MusicChainKernel()
        print("✅ Kernel import and instantiation successful")
        return True
    except Exception as e:
        print(f"❌ Kernel test failed: {e}")
        return False

def test_services_import():
    """Test that all services can be imported."""
    services = [
        'services.stream_service.StreamService',
        'services.profile_service.ProfileService', 
        'services.ads_service.AdsService',
        'services.sia_service.SIAService'
    ]
    
    success = True
    for service_path in services:
        try:
            module_name, class_name = service_path.rsplit('.', 1)
            module = __import__(module_name, fromlist=[class_name])
            service_class = getattr(module, class_name)
            print(f"✅ {service_path} import successful")
        except Exception as e:
            print(f"❌ {service_path} import failed: {e}")
            success = False
    
    return success

def test_kernel_compute_delta():
    """Test that kernel can compute deltas correctly."""
    try:
        from core.kernel import MusicChainKernel
        kernel = MusicChainKernel()
        
        # Test profile interaction
        delta = kernel.compute_delta('stalk', 1)
        assert 'viewer' in delta
        assert 'creator' in delta
        assert 'chain' in delta
        assert 'mccc' in delta['viewer']
        print("✅ Kernel compute_delta test successful")
        return True
    except Exception as e:
        print(f"❌ Kernel compute_delta test failed: {e}")
        return False

def test_weight_tensor_extraction():
    """Test that weight tensor was extracted correctly."""
    try:
        from core.kernel import MusicChainKernel
        kernel = MusicChainKernel()
        
        # Check that profile interaction weights exist
        profile_weights = kernel.get_reward_constants('profile_interactions')
        assert 'stalk' in profile_weights
        assert 'mccc' in profile_weights['stalk']
        assert profile_weights['stalk']['mccc'] == 0.25
        
        # Check that track playtime weights exist
        playtime_weights = kernel.get_reward_constants('track_playtime')
        assert 'listener' in playtime_weights
        assert 'mccc' in playtime_weights['listener']
        
        print("✅ Weight tensor extraction test successful")
        return True
    except Exception as e:
        print(f"❌ Weight tensor test failed: {e}")
        return False

def run_all_tests():
    """Run all architecture tests."""
    print("🧪 Testing Refactored MusicChain Architecture")
    print("=" * 50)
    
    tests = [
        test_kernel_import,
        test_services_import,
        test_kernel_compute_delta,
        test_weight_tensor_extraction
    ]
    
    results = []
    for test in tests:
        print(f"\n🔍 Running {test.__name__}...")
        results.append(test())
    
    print("\n" + "=" * 50)
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"🎉 ALL TESTS PASSED! ({passed}/{total})")
        print("✅ Refactored architecture is working correctly!")
    else:
        print(f"⚠️  Some tests failed ({passed}/{total})")
        print("❌ Please check the failed tests above")
    
    return passed == total

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
