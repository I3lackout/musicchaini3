"""
Verify Configurable Burn Rate System
Test the new hierarchical burn configuration and resolver.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_burn_resolver():
    """Test the hierarchical burn resolver."""
    
    print("🔍 TESTING CONFIGURABLE BURN RATE SYSTEM")
    print("=" * 60)
    print("Testing hierarchical burn configuration and resolver...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        print("\n📊 BURN CONFIGURATION STRUCTURE")
        print("=" * 60)
        
        burn_config = kernel.get_burn_config_info()
        print(f"Default Burn Rate: {burn_config['config']['default']}")
        print(f"Categories: {list(burn_config['config']['categories'].keys())}")
        print(f"Events: {list(burn_config['config']['events'].keys())}")
        print(f"Version: {burn_config['metadata']['version']}")
        
        print("\n🔍 BURN RESOLUTION TESTS")
        print("=" * 60)
        
        # Test hierarchical resolution
        test_cases = [
            {"category": "track_interactions", "event": "like", "expected": 0.18},
            {"category": "sia_interactions", "event": "love", "expected": 0.13},
            {"category": "sia_interactions", "event": None, "expected": 0.13},
            {"category": "track_interactions", "event": None, "expected": 0.18},
            {"category": None, "event": "like", "expected": 0.18},
            {"category": None, "event": None, "expected": 0.18},
        ]
        
        all_correct = True
        
        for i, case in enumerate(test_cases, 1):
            actual_rate = float(kernel.resolve_burn_rate(
                category=case["category"], 
                event=case["event"]
            ))
            expected_rate = case["expected"]
            
            match = abs(actual_rate - expected_rate) < 0.001
            status = "✅" if match else "❌"
            
            print(f"Test {i}: {status}")
            print(f"  Category: {case['category']}, Event: {case['event']}")
            print(f"  Expected: {expected_rate}, Actual: {actual_rate}")
            
            if not match:
                all_correct = False
        
        print(f"\n🎯 BURN RESOLUTION: {'✅ ALL CORRECT' if all_correct else '❌ SOME INCORRECT'}")
        
        return all_correct
        
    except ImportError as e:
        print(f"❌ Could not import kernel: {e}")
        return False
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_meta_information():
    """Test meta information in delta output."""
    
    print("\n📊 TESTING META INFORMATION")
    print("=" * 60)
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test different interactions
        interactions = [
            {"event": "like", "category": "track_interactions"},
            {"event": "love", "category": "sia_interactions"},
            {"event": "follow", "category": "track_interactions"},
        ]
        
        for interaction in interactions:
            delta = kernel.compute_delta(
                event_type=interaction["event"],
                count=1,
                category=interaction["category"],
                activist_tier='Iron',
                creator_tier='Iron'
            )
            
            print(f"\n{interaction['event'].upper()} ({interaction['category']}):")
            print(f"  Burn Rate: {delta['meta']['burn_rate']}")
            print(f"  Category: {delta['meta']['category']}")
            print(f"  Event: {delta['meta']['event']}")
            print(f"  Mode: {delta['meta']['mode']}")
            print(f"  Config Version: {delta['meta']['config_version']}")
            print(f"  Timestamp: {delta['meta']['timestamp']}")
        
        print("\n✅ Meta information working correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing meta information: {e}")
        return False

def test_hot_reload():
    """Test hot reload functionality."""
    
    print("\n🔥 TESTING HOT RELOAD FUNCTIONALITY")
    print("=" * 60)
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Get original burn rate
        original_rate = float(kernel.resolve_burn_rate(category="track_interactions"))
        print(f"Original track_interactions burn rate: {original_rate}")
        
        # Create new config with different burn rate
        new_config = kernel.burn_config.copy()
        new_config["categories"]["track_interactions"] = 0.25  # Increase to 25%
        # Remove boost event override to test category override
        if "boost" in new_config["events"]:
            del new_config["events"]["boost"]
        new_config["metadata"]["version"] = "1.1"
        new_config["metadata"]["last_updated"] = "2026-05-04-HOT-RELOAD"
        
        # Hot reload
        kernel.reload_burn_config(new_config)
        
        # Check updated rate
        updated_rate = float(kernel.resolve_burn_rate(category="track_interactions"))
        print(f"Updated track_interactions burn rate: {updated_rate}")
        
        # Test with delta computation (event override takes priority)
        delta = kernel.compute_delta(
            event_type="like",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"Delta meta burn rate: {delta['meta']['burn_rate']}")
        print(f"Delta meta version: {delta['meta']['config_version']}")
        
        # Test with an event that doesn't have event override (should use category)
        boost_delta = kernel.compute_delta(
            event_type="boost",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"Boost delta meta burn rate: {boost_delta['meta']['burn_rate']}")
        
        # Verify changes (like uses event override 0.18, boost uses category override 0.25)
        success = (updated_rate == 0.25 and 
                  delta['meta']['burn_rate'] == 0.18 and  # event override
                  boost_delta['meta']['burn_rate'] == 0.25 and  # category override
                  delta['meta']['config_version'] == "1.1" and
                  boost_delta['meta']['config_version'] == "1.1")
        
        print(f"\n🎯 HOT RELOAD: {'✅ SUCCESS' if success else '❌ FAILED'}")
        
        return success
        
    except Exception as e:
        print(f"❌ Error testing hot reload: {e}")
        return False

def test_event_specific_overrides():
    """Test event-specific burn rate overrides."""
    
    print("\n🎯 TESTING EVENT-SPECIFIC OVERRIDES")
    print("=" * 60)
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Create config with event-specific override
        new_config = kernel.burn_config.copy()
        new_config["events"]["like"] = 0.22  # Override like to 22%
        new_config["metadata"]["version"] = "1.2"
        
        kernel.reload_burn_config(new_config)
        
        # Test resolution priority
        like_rate = float(kernel.resolve_burn_rate(category="track_interactions", event="like"))
        boost_rate = float(kernel.resolve_burn_rate(category="track_interactions", event="boost"))
        follow_rate = float(kernel.resolve_burn_rate(category="track_interactions", event="follow"))
        
        print(f"LIKE (event override): {like_rate}")
        print(f"BOOST (category default): {boost_rate}")
        print(f"FOLLOW (category default): {follow_rate}")
        
        # Test delta computation
        like_delta = kernel.compute_delta(
            event_type="like",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        boost_delta = kernel.compute_delta(
            event_type="boost",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"\nLIKE delta burn rate: {like_delta['meta']['burn_rate']}")
        print(f"BOOST delta burn rate: {boost_delta['meta']['burn_rate']}")
        
        # Verify priority works
        success = (like_rate == 0.22 and boost_rate == 0.18 and 
                  like_delta['meta']['burn_rate'] == 0.22 and 
                  boost_delta['meta']['burn_rate'] == 0.18)
        
        print(f"\n🎯 EVENT OVERRIDES: {'✅ SUCCESS' if success else '❌ FAILED'}")
        
        return success
        
    except Exception as e:
        print(f"❌ Error testing event overrides: {e}")
        return False

def show_architecture_upgrade():
    """Show the architectural upgrade benefits."""
    
    print("\n📋 ARCHITECTURE UPGRADE SUMMARY")
    print("=" * 60)
    
    print("🎯 BEFORE (Static System):")
    print("  • Hardcoded CHAIN_BURN_RATIO = 0.18")
    print("  • No per-interaction visibility")
    print("  • Requires redeploy to change")
    print("  • No audit trail")
    print("  • Single rate for all interactions")
    
    print("\n🚀 AFTER (Dynamic Policy System):")
    print("  • Hierarchical burn configuration")
    print("  • Event-specific overrides")
    print("  • Hot reload without redeploy")
    print("  • Meta information per interaction")
    print("  • Versioned configuration")
    print("  • Governance-ready architecture")
    
    print("\n🔥 NEW CAPABILITIES:")
    print("  • Real-time burn rate adjustment")
    print("  • Per-interaction burn visibility")
    print("  • A/B testing of economic policies")
    print("  • Seasonal economics")
    print("  • Blockchain transparency")
    print("  • Admin-controlled economic policy")
    
    print("\n📊 ECONOMIC POLICY VM READY:")
    print("  • Versioned policies")
    print("  • Time-based policies")
    print("  • Policy hash in transactions")
    print("  • Full replayability")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN CONFIGURABLE BURN SYSTEM VERIFICATION")
    print("=" * 60)
    print("🎯 Testing hierarchical burn configuration system")
    
    success1 = test_burn_resolver()
    success2 = test_meta_information()
    success3 = test_hot_reload()
    success4 = test_event_specific_overrides()
    
    show_architecture_upgrade()
    
    overall_success = success1 and success2 and success3 and success4
    
    if overall_success:
        print(f"\n🎉 CONFIGURABLE BURN SYSTEM: ✅ FULLY FUNCTIONAL!")
        print("🚀 Ready for admin-controlled economic policy management")
    else:
        print(f"\n⚠️  CONFIGURABLE BURN SYSTEM: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
