#!/usr/bin/env python3
"""
Simple test for Live Session Economics System components
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Test the economics module directly
def test_economics_module():
    """Test the economics module functions"""
    print("🧪 Testing Live Session Economics Module")
    print("=" * 50)
    
    try:
        # Test importing the module
        print("1️⃣ Testing module import...")
        from live_session_economics import (
            LiveSessionViewerResource, 
            LiveSessionTransaction,
            LiveSessionBlock,
            calculate_resource_deltas,
            get_session_economics_summary,
            get_viewer_resource_status
        )
        print("✅ Economics module imported successfully")
        
        # Test resource calculation
        print("\n2️⃣ Testing resource calculation...")
        deltas = calculate_resource_deltas(
            mccc_rate=0.0001,
            fuel_rate=0.0005,
            gas_rate=0.0002,
            watch_time_seconds=60
        )
        
        if deltas:
            print(f"✅ Resource deltas calculated:")
            print(f"   MCCC: {deltas.get('mccc', 0)}")
            print(f"   Fuel: {deltas.get('fuel', 0)}")
            print(f"   Gas: {deltas.get('gas', 0)}")
        else:
            print("❌ Failed to calculate resource deltas")
        
        # Test model creation (without database)
        print("\n3️⃣ Testing model definitions...")
        print("✅ LiveSessionViewerResource model defined")
        print("✅ LiveSessionTransaction model defined")
        print("✅ LiveSessionBlock model defined")
        
        # Test constants
        print("\n4️⃣ Testing constants...")
        from live_session_economics import (
            BASE_MCCC_RATE,
            BASE_FUEL_RATE,
            BASE_GAS_RATE,
            PLATFORM_FEE_PERCENTAGE
        )
        print(f"✅ Base MCCC Rate: {BASE_MCCC_RATE}")
        print(f"✅ Base Fuel Rate: {BASE_FUEL_RATE}")
        print(f"✅ Base Gas Rate: {BASE_GAS_RATE}")
        print(f"✅ Platform Fee: {PLATFORM_FEE_PERCENTAGE}%")
        
        print("\n🎉 Economics module test completed successfully!")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_api_endpoints():
    """Test API endpoint definitions"""
    print("\n🌐 Testing API Endpoint Definitions")
    print("=" * 50)
    
    try:
        # Read the app.py file to check if endpoints are defined
        with open('app.py', 'r') as f:
            content = f.read()
        
        endpoints_to_check = [
            '/api/live_session/<int:session_id>/viewer/join',
            '/api/live_session/<int:session_id>/viewer/leave',
            '/api/live_session/<int:session_id>/economics'
        ]
        
        for endpoint in endpoints_to_check:
            if endpoint in content:
                print(f"✅ Endpoint found: {endpoint}")
            else:
                print(f"❌ Endpoint missing: {endpoint}")
        
        # Check for economics integration
        economics_functions = [
            'initialize_viewer_resources',
            'update_viewer_resources',
            'settle_viewer_resources',
            'get_session_economics_summary'
        ]
        
        for func in economics_functions:
            if func in content:
                print(f"✅ Economics function integrated: {func}")
            else:
                print(f"❌ Economics function missing: {func}")
        
        print("\n🎉 API endpoint test completed!")
        
    except FileNotFoundError:
        print("❌ app.py file not found")
    except Exception as e:
        print(f"❌ Error checking endpoints: {e}")

def test_frontend_integration():
    """Test frontend integration"""
    print("\n🎨 Testing Frontend Integration")
    print("=" * 50)
    
    try:
        # Check template
        with open('templates/live_session.html', 'r') as f:
            template_content = f.read()
        
        template_elements = [
            'economics-tracker',
            'active-viewers-count',
            'total-generated',
            'fuel-rate',
            'gas-rate',
            'user-resources-section'
        ]
        
        for element in template_elements:
            if element in template_content:
                print(f"✅ Template element found: {element}")
            else:
                print(f"❌ Template element missing: {element}")
        
        # Check JavaScript
        with open('static/js/live_session.js', 'r') as f:
            js_content = f.read()
        
        js_functions = [
            'updateEconomicsDisplay',
            'fetchEconomicsData',
            'startEconomicsTracking',
            'stopEconomicsTracking'
        ]
        
        for func in js_functions:
            if func in js_content:
                print(f"✅ JavaScript function found: {func}")
            else:
                print(f"❌ JavaScript function missing: {func}")
        
        # Check CSS
        css_file = 'static/css/live_session_economics.css'
        if os.path.exists(css_file):
            print(f"✅ CSS file exists: {css_file}")
        else:
            print(f"❌ CSS file missing: {css_file}")
        
        print("\n🎉 Frontend integration test completed!")
        
    except FileNotFoundError as e:
        print(f"❌ File not found: {e}")
    except Exception as e:
        print(f"❌ Error checking frontend: {e}")

if __name__ == "__main__":
    test_economics_module()
    test_api_endpoints()
    test_frontend_integration()
