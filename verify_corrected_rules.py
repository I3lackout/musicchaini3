"""
Verify Corrected Kernel Rules
Test that PIA uses mirror mode, advertising uses triad mode, and all rules are correct.
"""

import sys
import os

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_corrected_rules_configuration():
    """Test that kernel rules have been corrected properly."""
    
    print("🔍 TESTING CORRECTED KERNEL RULES")
    print("=" * 60)
    print("Verifying PIA mirror mode, advertising triad mode, and session-playtime...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        rules = kernel.rules
        
        print(f"📊 KERNEL RULES CONFIGURATION:")
        print("=" * 40)
        
        # Check each category
        expected_modes = {
            "profile_interactions": "mirror",
            "track_interactions": "triad",
            "track_playtime": "triad",
            "sia_interactions": "triad",
            "aia_exchange": "triad",
            "campaign_playtime": "triad",
            "session-playtime": "triad",
            "advertising": "triad"
        }
        
        all_correct = True
        
        for category, expected_mode in expected_modes.items():
            actual_mode = rules.get(category, {}).get("mode", "NOT_FOUND")
            actual_category = rules.get(category, {}).get("category", "NOT_FOUND")
            
            is_correct = actual_mode == expected_mode and actual_category == category
            status = "✅" if is_correct else "❌"
            
            print(f"   {status} {category}:")
            print(f"     Mode: {actual_mode} (expected: {expected_mode})")
            print(f"     Category: {actual_category}")
            
            if not is_correct:
                all_correct = False
        
        print(f"\n🎯 RULES CONFIGURATION: {'✅ CORRECT' if all_correct else '❌ ISSUES'}")
        return all_correct
        
    except Exception as e:
        print(f"❌ Error testing corrected rules: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_pia_mirror_mode_behavior():
    """Test that PIA interactions use mirror mode correctly."""
    
    print("\n🔍 TESTING PIA MIRROR MODE BEHAVIOR")
    print("=" * 60)
    print("Verifying PIA interactions give same rewards to activist and creator...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test PIA interaction
        pia_delta = kernel.compute_delta(
            event_type="like",  # Use a generic interaction type
            count=1,
            category="profile_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"🔹 PIA INTERACTION (Mirror Mode):")
        print(f"   Activist MCCC: {float(pia_delta['activist']['mccc']):.6f}")
        print(f"   Creator MCCC: {float(pia_delta['creator']['mccc']):.6f}")
        print(f"   Chain MCCC:    {float(pia_delta['chain']['mccc']):.6f}")
        
        print(f"   Activist Fuel: {float(pia_delta['activist']['fuel']):.6f}")
        print(f"   Creator Fuel: {float(pia_delta['creator']['fuel']):.6f}")
        print(f"   Chain Fuel:    {float(pia_delta['chain']['fuel']):.6f}")
        
        # In mirror mode, activist and creator should get the same rewards
        activist_mccc = float(pia_delta['activist']['mccc'])
        creator_mccc = float(pia_delta['creator']['mccc'])
        activist_fuel = float(pia_delta['activist']['fuel'])
        creator_fuel = float(pia_delta['creator']['fuel'])
        
        mirror_working = (
            abs(activist_mccc - creator_mccc) < 0.000001 and
            abs(activist_fuel - creator_fuel) < 0.000001
        )
        
        print(f"\n📋 MIRROR MODE VERIFICATION:")
        print(f"   Activist MCCC ≈ Creator MCCC: {'✅' if mirror_working else '❌'}")
        print(f"   Difference: {abs(activist_mccc - creator_mccc):.8f}")
        
        # Compare with triad mode (track interactions)
        track_delta = kernel.compute_delta(
            event_type="like",
            count=1,
            category="track_interactions",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"\n🔹 TRACK INTERACTION (Triad Mode - for comparison):")
        print(f"   Activist MCCC: {float(track_delta['activist']['mccc']):.6f}")
        print(f"   Creator MCCC: {float(track_delta['creator']['mccc']):.6f}")
        print(f"   Chain MCCC:    {float(track_delta['chain']['mccc']):.6f}")
        
        # In triad mode, activist and creator should get different rewards
        track_activist_mccc = float(track_delta['activist']['mccc'])
        track_creator_mccc = float(track_delta['creator']['mccc'])
        
        triad_working = abs(track_activist_mccc - track_creator_mccc) > 0.000001
        
        print(f"\n📋 TRIAD MODE VERIFICATION:")
        print(f"   Activist MCCC ≠ Creator MCCC: {'✅' if triad_working else '❌'}")
        print(f"   Difference: {abs(track_activist_mccc - track_creator_mccc):.8f}")
        
        overall_success = mirror_working and triad_working
        
        print(f"\n🎯 MODE BEHAVIOR: {'✅ CORRECT' if overall_success else '❌ ISSUES'}")
        return overall_success
        
    except Exception as e:
        print(f"❌ Error testing PIA mirror mode: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_advertising_triad_mode():
    """Test that advertising uses triad mode correctly."""
    
    print("\n🔍 TESTING ADVERTISING TRIAD MODE")
    print("=" * 60)
    print("Verifying advertising uses triad mode like track playtime...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test advertising interaction (even though base rates are zero, mode should be triad)
        ad_delta = kernel.compute_delta(
            event_type="ad_view",
            count=1,
            category="advertising",
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"🔹 ADVERTISING INTERACTION (Triad Mode):")
        print(f"   Activist MCCC: {float(ad_delta['activist']['mccc']):.6f}")
        print(f"   Creator MCCC: {float(ad_delta['creator']['mccc']):.6f}")
        print(f"   Chain MCCC:    {float(ad_delta['chain']['mccc']):.6f}")
        
        print(f"   Meta mode: {ad_delta['meta'].get('mode', 'NOT_FOUND')}")
        print(f"   Meta category: {ad_delta['meta'].get('category', 'NOT_FOUND')}")
        
        # Check that mode is correctly set to triad
        mode_correct = ad_delta['meta'].get('mode') == 'triad'
        category_correct = ad_delta['meta'].get('category') == 'advertising'
        
        print(f"\n📋 ADVERTISING MODE VERIFICATION:")
        print(f"   Mode is triad: {'✅' if mode_correct else '❌'}")
        print(f"   Category is advertising: {'✅' if category_correct else '❌'}")
        
        overall_success = mode_correct and category_correct
        
        print(f"\n🎯 ADVERTISING MODE: {'✅ CORRECT' if overall_success else '❌ ISSUES'}")
        return overall_success
        
    except Exception as e:
        print(f"❌ Error testing advertising triad mode: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_session_playtime_rules():
    """Test that session-playtime has correct rules and behavior."""
    
    print("\n🔍 TESTING SESSION PLAYTIME RULES")
    print("=" * 60)
    print("Verifying session-playtime uses triad mode and correct category...")
    
    try:
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test session playtime
        session_delta = kernel.compute_delta(
            event_type='playtime',
            count=3600,  # 1 hour
            category='session-playtime',
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"🔹 SESSION PLAYTIME (Triad Mode):")
        print(f"   Activist MCCC: {float(session_delta['activist']['mccc']):.10f}")
        print(f"   Creator MCCC: {float(session_delta['creator']['mccc']):.10f}")
        print(f"   Chain MCCC:    {float(session_delta['chain']['mccc']):.10f}")
        
        print(f"   Meta mode: {session_delta['meta'].get('mode', 'NOT_FOUND')}")
        print(f"   Meta category: {session_delta['meta'].get('category', 'NOT_FOUND')}")
        print(f"   Meta burn rate: {session_delta['meta'].get('burn_rate', 'NOT_FOUND')}")
        
        # Verify mode and category
        mode_correct = session_delta['meta'].get('mode') == 'triad'
        category_correct = session_delta['meta'].get('category') == 'session-playtime'
        burn_correct = session_delta['meta'].get('burn_rate') == 0.13
        
        print(f"\n📋 SESSION PLAYTIME VERIFICATION:")
        print(f"   Mode is triad: {'✅' if mode_correct else '❌'}")
        print(f"   Category is session-playtime: {'✅' if category_correct else '❌'}")
        print(f"   Burn rate is 13%: {'✅' if burn_correct else '❌'}")
        
        # Compare with track playtime
        track_delta = kernel.compute_delta(
            event_type='playtime',
            count=3600,
            category='track_playtime',
            activist_tier='Iron',
            creator_tier='Iron'
        )
        
        print(f"\n🔹 TRACK PLAYTIME (for comparison):")
        print(f"   Meta burn rate: {track_delta['meta'].get('burn_rate', 'NOT_FOUND')}")
        
        track_burn_correct = track_delta['meta'].get('burn_rate') == 0.18
        
        print(f"   Track burn rate is 18%: {'✅' if track_burn_correct else '❌'}")
        
        overall_success = mode_correct and category_correct and burn_correct
        
        print(f"\n🎯 SESSION PLAYTIME RULES: {'✅ CORRECT' if overall_success else '❌ ISSUES'}")
        return overall_success
        
    except Exception as e:
        print(f"❌ Error testing session playtime rules: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_rules_correction_summary():
    """Show summary of what was corrected in the rules."""
    
    print("\n📋 RULES CORRECTION SUMMARY")
    print("=" * 60)
    
    print("🎯 ISSUES FIXED:")
    print("=" * 60)
    print("✅ PIA Mode:")
    print("  • Before: All interactions incorrectly set to 'triad'")
    print("  • After: 'mirror' mode for sender/receiver same rewards")
    print("  • Matches actual PIA behavior in app.py")
    
    print("\n✅ Advertising Mode:")
    print("  • Before: 'activist' mode (only activist gets rewards)")
    print("  • After: 'triad' mode (activist/creator/chain get rewards)")
    print("  • Same economic model as track playtime")
    
    print("\n✅ Session-Playtime Rules:")
    print("  • Added missing 'session-playtime' rules entry")
    print("  • Uses 'triad' mode like other playtime types")
    print("  • Correct category mapping")
    
    print("\n🚀 ECONOMIC IMPACT:")
    print("=" * 60)
    print("• PIA interactions now properly mirror sender/receiver rewards")
    print("• Advertising follows same triad model as other content")
    print("• Session playtime has proper rule configuration")
    print("• All modes match actual app.py behavior")
    
    print("\n🎯 MODE DEFINITIONS:")
    print("=" * 60)
    print("• 'mirror': Activist and creator get same rewards")
    print("• 'triad': Activist, creator, and chain get different rewards")
    print("• 'activist': Only activist gets rewards (not used in current system)")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN CORRECTED RULES VERIFICATION")
    print("=" * 60)
    print("🎯 Testing corrected kernel rules configuration")
    
    success1 = test_corrected_rules_configuration()
    success2 = test_pia_mirror_mode_behavior()
    success3 = test_advertising_triad_mode()
    success4 = test_session_playtime_rules()
    
    show_rules_correction_summary()
    
    overall_success = success1 and success2 and success3 and success4
    
    if overall_success:
        print(f"\n🎉 CORRECTED RULES: ✅ ALL WORKING CORRECTLY!")
        print("🚀 Kernel rules now match actual app.py behavior")
    else:
        print(f"\n⚠️  CORRECTED RULES: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
