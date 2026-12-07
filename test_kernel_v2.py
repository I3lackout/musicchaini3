"""
Test the upgraded MusicChain Kernel v2.0
Tests the rule-driven economic tensor engine.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_kernel_v2_import():
    """Test that the new kernel can be imported and instantiated."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        print("✅ Kernel v2 import and instantiation successful")
        return True
    except Exception as e:
        print(f"❌ Kernel v2 test failed: {e}")
        return False

def test_unified_compute_delta():
    """Test that the single compute_delta function works for all categories."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        
        # Test profile interaction (mirror mode)
        delta = kernel.compute_delta('stalk', 1, category='profile_interactions')
        assert 'viewer' in delta
        assert 'creator' in delta
        assert 'chain' in delta
        assert delta['viewer']['mccc'] == delta['creator']['mccc']  # mirror mode
        print("✅ Profile interaction (mirror mode) test successful")
        
        # Test track interaction (creator mode)
        delta = kernel.compute_delta('like', 1, category='track_interactions')
        assert delta['creator']['mccc'] > 0
        assert delta['viewer']['mccc'] == 0  # creator mode
        print("✅ Track interaction (creator mode) test successful")
        
        # Test SIA interaction (triad mode)
        delta = kernel.compute_delta('love', 1, category='sia_interactions')
        assert delta['viewer']['mccc'] > 0
        assert delta['creator']['mccc'] > 0  # host
        assert delta['chain']['mccc'] > 0
        print("✅ SIA interaction (triad mode) test successful")
        
        return True
    except Exception as e:
        print(f"❌ Unified compute_delta test failed: {e}")
        return False

def test_weight_resolution():
    """Test that weight resolution works correctly."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        
        # Test weight resolution without category
        weights = kernel._resolve_weights('stalk')
        assert 'mccc' in weights
        assert weights['mccc'] == 0.25
        print("✅ Weight resolution (no category) test successful")
        
        # Test weight resolution with category
        weights = kernel._resolve_weights('like', 'track_interactions')
        assert 'mccc' in weights
        assert weights['mccc'] == 0.00023
        print("✅ Weight resolution (with category) test successful")
        
        # Test unknown event
        weights = kernel._resolve_weights('unknown_event')
        assert weights == {}
        print("✅ Weight resolution (unknown event) test successful")
        
        return True
    except Exception as e:
        print(f"❌ Weight resolution test failed: {e}")
        return False

def test_mode_resolution():
    """Test that mode resolution works correctly."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        
        # Test mode resolution for different categories
        assert kernel._resolve_mode('profile_interactions') == 'mirror'
        assert kernel._resolve_mode('track_interactions') == 'creator'
        assert kernel._resolve_mode('sia_interactions') == 'triad'
        assert kernel._resolve_mode('advertising') == 'viewer'
        assert kernel._resolve_mode('unknown') == 'creator'  # default
        print("✅ Mode resolution test successful")
        
        return True
    except Exception as e:
        print(f"❌ Mode resolution test failed: {e}")
        return False

def test_external_config():
    """Test loading configuration from external files."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        
        # Test loading from files
        kernel = MusicChainKernelV2()
        kernel.load_from_file(
            weights_file='musicchain/config/economic_weights.json',
            rules_file='musicchain/config/economic_rules.yaml'
        )
        
        # Verify weights loaded
        weights = kernel.get_reward_constants('profile_interactions')
        assert 'stalk' in weights
        print("✅ External config loading test successful")
        
        return True
    except Exception as e:
        print(f"❌ External config test failed: {e}")
        return False

def test_advertising_economics():
    """Test complex advertising economics."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        
        # Test advertising with complex parameters
        delta = kernel.compute_delta(
            event_type='advertising',
            count=1,
            category='advertising',
            seconds_viewed=60,
            campaign_rates={'mccc': 0.001, 'fuel': 0.0005, 'gas': 0.0003},
            multipliers={'mccc_gain': 1.2, 'fuel_gain': 1.1, 'gas_gain': 1.15}
        )
        
        assert delta['viewer']['mccc'] > 0
        assert delta['creator']['mccc'] == 0  # advertising is viewer-only
        print("✅ Advertising economics test successful")
        
        return True
    except Exception as e:
        print(f"❌ Advertising economics test failed: {e}")
        return False

def test_aggregation():
    """Test delta aggregation."""
    try:
        from core.kernel_v2 import MusicChainKernelV2
        kernel = MusicChainKernelV2()
        
        # Create multiple deltas
        delta1 = kernel.compute_delta('like', 1, category='track_interactions')
        delta2 = kernel.compute_delta('boost', 2, category='track_interactions')
        
        # Aggregate
        aggregated = kernel.aggregate_deltas([delta1, delta2])
        
        assert aggregated['creator']['mccc'] > 0
        assert aggregated['viewer']['mccc'] == 0
        print("✅ Delta aggregation test successful")
        
        return True
    except Exception as e:
        print(f"❌ Delta aggregation test failed: {e}")
        return False

def run_all_v2_tests():
    """Run all kernel v2 tests."""
    print("🧪 Testing MusicChain Kernel v2.0 - Rule-Driven Economic Engine")
    print("=" * 70)
    
    tests = [
        test_kernel_v2_import,
        test_unified_compute_delta,
        test_weight_resolution,
        test_mode_resolution,
        test_external_config,
        test_advertising_economics,
        test_aggregation
    ]
    
    results = []
    for test in tests:
        print(f"\n🔍 Running {test.__name__}...")
        results.append(test())
    
    print("\n" + "=" * 70)
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"🎉 ALL KERNEL V2 TESTS PASSED! ({passed}/{total})")
        print("✅ Rule-driven economic tensor engine is working correctly!")
        print("🚀 Ready for production deployment!")
    else:
        print(f"⚠️  Some tests failed ({passed}/{total})")
        print("❌ Please check the failed tests above")
    
    return passed == total

def demonstrate_architecture_improvements():
    """Demonstrate the architectural improvements."""
    print("\n🏗️  ARCHITECTURE IMPROVEMENTS DEMONSTRATION")
    print("=" * 50)
    
    from core.kernel_v2 import MusicChainKernelV2
    kernel = MusicChainKernelV2()
    
    print("\n📊 BEFORE (Method Explosion):")
    print("❌ _compute_profile_interaction_delta()")
    print("❌ _compute_track_interaction_delta()")
    print("❌ _compute_sia_interaction_delta()")
    print("❌ _compute_advertising_delta()")
    print("❌ + New method for every new system")
    
    print("\n🎯 AFTER (Single Function):")
    print("✅ compute_delta(event, count, category)")
    print("✅ Handles ALL economic calculations")
    print("✅ Rule-driven behavior")
    print("✅ No code changes for new events")
    
    print("\n🧪 EXAMPLES:")
    
    # Profile interaction
    delta = kernel.compute_delta('stalk', 1, 'profile_interactions')
    print(f"👥 Profile 'stalk': viewer={float(delta['viewer']['mccc'])}, creator={float(delta['creator']['mccc'])}")
    
    # Track interaction
    delta = kernel.compute_delta('like', 1, 'track_interactions')
    print(f"🎵 Track 'like': viewer={float(delta['viewer']['mccc'])}, creator={float(delta['creator']['mccc'])}")
    
    # SIA interaction
    delta = kernel.compute_delta('love', 1, 'sia_interactions')
    print(f"🎥 SIA 'love': viewer={float(delta['viewer']['mccc'])}, host={float(delta['creator']['mccc'])}, chain={float(delta['chain']['mccc'])}")
    
    print("\n🔥 CONFIGURATION-DRIVEN:")
    print("✅ Add new event: Just add to economic_weights.json")
    print("✅ Change behavior: Just update economic_rules.yaml")
    print("✅ No redeploy needed for economic changes")
    print("✅ Season-based economies possible")

if __name__ == "__main__":
    success = run_all_v2_tests()
    demonstrate_architecture_improvements()
    sys.exit(0 if success else 1)
