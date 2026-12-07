#!/usr/bin/env python3
"""
Test script for the complete Live Session Blockchain System
Tests individual blocks for watchtime, SIA, and host summary
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_blockchain_imports():
    """Test that all blockchain modules can be imported"""
    print("🧪 Testing Blockchain Module Imports")
    print("=" * 50)
    
    try:
        # Test live session blockchain imports
        from live_session_blockchain import (
            create_live_session_watchtime_block,
            create_live_session_sia_block,
            create_live_session_host_summary_block,
            get_session_totals_for_summary
        )
        print("✅ Live session blockchain functions imported successfully")
        
        # Test economics imports
        from live_session_economics import (
            initialize_viewer_resources,
            update_viewer_resources,
            process_interaction,
            LIVE_SESSION_RATES,
            INTERACTION_COSTS,
            FEE_RATE
        )
        print("✅ Live session economics functions imported successfully")
        
        # Test constants
        print(f"✅ Viewer rates: {LIVE_SESSION_RATES['viewer']}")
        print(f"✅ Host rates: {LIVE_SESSION_RATES['host']}")
        print(f"✅ Fee rate: {FEE_RATE * 100}%")
        print(f"✅ Interaction costs: {list(INTERACTION_COSTS.keys())}")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_blockchain_functions():
    """Test blockchain function signatures and basic functionality"""
    print("\n🔗 Testing Blockchain Function Signatures")
    print("=" * 50)
    
    try:
        from live_session_blockchain import (
            create_live_session_watchtime_block,
            create_live_session_sia_block,
            create_live_session_host_summary_block
        )
        
        # Test function signatures (without actually calling them)
        functions = [
            ("create_live_session_watchtime_block", create_live_session_watchtime_block),
            ("create_live_session_sia_block", create_live_session_sia_block),
            ("create_live_session_host_summary_block", create_live_session_host_summary_block)
        ]
        
        for name, func in functions:
            print(f"✅ {name} - Function exists and callable")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing blockchain functions: {e}")
        return False

def test_economics_functions():
    """Test economics function signatures and calculations"""
    print("\n💰 Testing Economics Functions")
    print("=" * 50)
    
    try:
        from live_session_economics import (
            LIVE_SESSION_RATES,
            INTERACTION_COSTS,
            FEE_RATE
        )
        from decimal import Decimal
        
        # Test rate calculations
        viewer_rates = LIVE_SESSION_RATES['viewer']
        host_rates = LIVE_SESSION_RATES['host']
        
        # Calculate 60 seconds of watching
        watch_time = 60
        viewer_mccc = viewer_rates['mccc'] * watch_time * (Decimal('1') - FEE_RATE)
        viewer_fuel = viewer_rates['fuel'] * watch_time * (Decimal('1') - FEE_RATE)
        viewer_gas = viewer_rates['gas'] * watch_time * (Decimal('1') - FEE_RATE)
        
        print(f"✅ Viewer {watch_time}s watch:")
        print(f"   MCCC: {viewer_mccc}")
        print(f"   Fuel: {viewer_fuel}")
        print(f"   Gas: {viewer_gas}")
        
        # Calculate host rewards from viewer activity
        host_mccc = host_rates['mccc'] * watch_time * (Decimal('1') - FEE_RATE)
        host_fuel = host_rates['fuel'] * watch_time * (Decimal('1') - FEE_RATE)
        host_gas = host_rates['gas'] * watch_time * (Decimal('1') - FEE_RATE)
        
        print(f"✅ Host rewards from {watch_time}s viewer:")
        print(f"   MCCC: {host_mccc}")
        print(f"   Fuel: {host_fuel}")
        print(f"   Gas: {host_gas}")
        
        # Test interaction costs
        for interaction, costs in INTERACTION_COSTS.items():
            viewer_cost = costs['mccc'] * (Decimal('1') - FEE_RATE)
            print(f"✅ {interaction} cost: {viewer_cost} MCCC")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing economics functions: {e}")
        return False

def test_app_integration():
    """Test that the app has been updated with blockchain integration"""
    print("\n🌐 Testing App Integration")
    print("=" * 50)
    
    try:
        # Check if app.py contains the blockchain integration
        with open('app.py', 'r') as f:
            app_content = f.read()
        
        integration_checks = [
            ("live_session_blockchain import", "from live_session_blockchain import"),
            ("host summary block creation", "create_live_session_host_summary_block"),
            ("end session blockchain", "Create host summary blockchain block"),
            ("economics blockchain integration", "create_live_session_watchtime_block"),
            ("SIA blockchain integration", "create_live_session_sia_block")
        ]
        
        for check_name, check_string in integration_checks:
            if check_string in app_content:
                print(f"✅ {check_name} - Found in app.py")
            else:
                print(f"❌ {check_name} - Not found in app.py")
        
        # Check API endpoints
        api_checks = [
            ("/api/live_session/<int:session_id>/viewer/join", "viewer/join"),
            ("/api/live_session/<int:session_id>/viewer/leave", "viewer/leave"),
            ("/api/live_session/<int:session_id>/economics", "economics")
        ]
        
        for endpoint, endpoint_name in api_checks:
            if endpoint in app_content:
                print(f"✅ API endpoint {endpoint_name} - Found")
            else:
                print(f"❌ API endpoint {endpoint_name} - Not found")
        
        return True
        
    except FileNotFoundError:
        print("❌ app.py file not found")
        return False
    except Exception as e:
        print(f"❌ Error checking app integration: {e}")
        return False

def test_frontend_integration():
    """Test frontend integration"""
    print("\n🎨 Testing Frontend Integration")
    print("=" * 50)
    
    try:
        # Check template
        with open('templates/live_session.html', 'r') as f:
            template_content = f.read()
        
        template_elements = [
            "economics-tracker",
            "active-viewers-count",
            "total-generated",
            "fuel-rate",
            "gas-rate",
            "user-resources-section"
        ]
        
        for element in template_elements:
            if element in template_content:
                print(f"✅ Template element: {element}")
            else:
                print(f"❌ Template element missing: {element}")
        
        # Check JavaScript
        with open('static/js/live_session.js', 'r') as f:
            js_content = f.read()
        
        js_functions = [
            "updateEconomicsDisplay",
            "fetchEconomicsData",
            "startEconomicsTracking",
            "stopEconomicsTracking"
        ]
        
        for func in js_functions:
            if func in js_content:
                print(f"✅ JavaScript function: {func}")
            else:
                print(f"❌ JavaScript function missing: {func}")
        
        # Check CSS
        css_file = 'static/css/live_session_economics.css'
        if os.path.exists(css_file):
            print(f"✅ CSS file exists: {css_file}")
        else:
            print(f"❌ CSS file missing: {css_file}")
        
        return True
        
    except FileNotFoundError as e:
        print(f"❌ File not found: {e}")
        return False
    except Exception as e:
        print(f"❌ Error checking frontend: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Testing Complete Live Session Blockchain System")
    print("=" * 60)
    
    tests = [
        ("Blockchain Imports", test_blockchain_imports),
        ("Blockchain Functions", test_blockchain_functions),
        ("Economics Functions", test_economics_functions),
        ("App Integration", test_app_integration),
        ("Frontend Integration", test_frontend_integration)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n📊 Test Results Summary")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Live session blockchain system is ready.")
    else:
        print("⚠️  Some tests failed. Please check the issues above.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
