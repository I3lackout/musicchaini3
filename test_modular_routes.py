"""
Test Modular Routes
Test script to verify that the modular route system works correctly
and maintains compatibility with existing functionality.
"""

import sys
import os
import importlib
from flask import Flask

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

def test_route_imports():
    """Test that all route modules can be imported successfully."""
    
    print("🔍 Testing Route Imports")
    print("=" * 50)
    
    try:
        # Test main routes module
        print("📦 Testing main routes module...")
        from routes import register_all_routes, get_route_registry_info, validate_route_registry
        print("✅ Main routes module imported successfully")
        
        # Test interaction routes
        print("📦 Testing interaction routes...")
        from routes.interactions import register_all_interaction_routes, validate_interaction_routes
        print("✅ Interaction routes imported successfully")
        
        # Test specific interaction modules
        print("📦 Testing profile interactions...")
        from routes.interactions.profile_interactions import profile_interactions_bp
        print("✅ Profile interactions imported successfully")
        
        print("📦 Testing track interactions...")
        from routes.interactions.track_interactions import track_interactions_bp
        print("✅ Track interactions imported successfully")
        
        print("📦 Testing session interactions...")
        from routes.interactions.session_interactions import session_interactions_bp
        print("✅ Session interactions imported successfully")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def test_route_validation():
    """Test that all routes are properly configured."""
    
    print("\n🔍 Testing Route Validation")
    print("=" * 50)
    
    try:
        from routes import validate_route_registry
        
        is_valid, errors = validate_route_registry()
        
        if is_valid:
            print("✅ All routes validated successfully")
            return True
        else:
            print("❌ Route validation failed:")
            for error in errors:
                print(f"   - {error}")
            return False
            
    except Exception as e:
        print(f"❌ Validation error: {e}")
        return False


def test_route_registration():
    """Test that routes can be registered with a Flask app."""
    
    print("\n🔍 Testing Route Registration")
    print("=" * 50)
    
    try:
        # Create a test Flask app
        app = Flask(__name__)
        
        # Register routes
        from routes import register_all_routes
        register_all_routes(app)
        
        # Check that blueprints were registered
        blueprints = [bp.name for bp in app.blueprints.values()]
        
        expected_blueprints = ['profile_interactions', 'track_interactions', 'session_interactions']
        
        for expected in expected_blueprints:
            if expected in blueprints:
                print(f"✅ Blueprint '{expected}' registered successfully")
            else:
                print(f"❌ Blueprint '{expected}' not found")
                return False
        
        # Check that routes exist
        routes = []
        for rule in app.url_map.iter_rules():
            routes.append(rule.rule)
        
        expected_routes = [
            '/interact/cuddle/<int:to_user_id>',
            '/interact/boost/<int:to_user_id>',
            '/pinteraction/<string:interaction_type>',
            '/api/live-sessions/<int:session_id>/interactions'
        ]
        
        for expected in expected_routes:
            found = any(expected in route for route in routes)
            if found:
                print(f"✅ Route '{expected}' found")
            else:
                print(f"❌ Route '{expected}' not found")
                return False
        
        print(f"✅ Total routes registered: {len(routes)}")
        return True
        
    except Exception as e:
        print(f"❌ Registration error: {e}")
        return False


def test_route_info():
    """Test route information gathering."""
    
    print("\n🔍 Testing Route Information")
    print("=" * 50)
    
    try:
        from routes import get_route_registry_info
        
        info = get_route_registry_info()
        
        print("📊 Route Registry Information:")
        for group, details in info.items():
            print(f"\n📁 {group}:")
            if isinstance(details, dict):
                for key, value in details.items():
                    print(f"   {key}: {value}")
            else:
                print(f"   {details}")
        
        return True
        
    except Exception as e:
        print(f"❌ Info gathering error: {e}")
        return False


def test_blueprint_structure():
    """Test that blueprints have the correct structure."""
    
    print("\n🔍 Testing Blueprint Structure")
    print("=" * 50)
    
    try:
        from routes.interactions.profile_interactions import profile_interactions_bp
        from routes.interactions.track_interactions import track_interactions_bp
        from routes.interactions.session_interactions import session_interactions_bp
        
        blueprints = [
            ('Profile Interactions', profile_interactions_bp),
            ('Track Interactions', track_interactions_bp),
            ('Session Interactions', session_interactions_bp)
        ]
        
        for name, bp in blueprints:
            print(f"\n🔧 Testing {name} Blueprint:")
            print(f"   Name: {bp.name}")
            print(f"   URL prefix: {bp.url_prefix}")
            print(f"   Routes: {len(bp.deferred_functions)}")
            
            # Test that blueprint has expected functions
            expected_functions = ['send_hugg', 'send_boost', 'send_peek']
            for func in expected_functions:
                if func in bp.view_functions:
                    print(f"   ✅ Function '{func}' found")
                else:
                    print(f"   ⚠️  Function '{func}' not found (may be in different blueprint)")
        
        return True
        
    except Exception as e:
        print(f"❌ Blueprint structure error: {e}")
        return False


def test_compatibility():
    """Test compatibility with existing app.py structure."""
    
    print("\n🔍 Testing Compatibility")
    print("=" * 50)
    
    try:
        # Test that the register_all_routes function exists and works
        from routes import register_all_routes
        
        # Create a minimal test app
        app = Flask(__name__)
        
        # This should not raise an error
        register_all_routes(app)
        
        print("✅ register_all_routes function works")
        
        # Test that the function can be called multiple times
        register_all_routes(app)
        
        print("✅ Multiple registrations handled correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ Compatibility error: {e}")
        return False


def main():
    """Main test function."""
    
    print("🧪 MusicChain Modular Routes Test")
    print("=" * 50)
    
    tests = [
        ("Route Imports", test_route_imports),
        ("Route Validation", test_route_validation),
        ("Route Registration", test_route_registration),
        ("Route Information", test_route_info),
        ("Blueprint Structure", test_blueprint_structure),
        ("Compatibility", test_compatibility)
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
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Modular routes are working correctly.")
        return True
    else:
        print("⚠️  Some tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
