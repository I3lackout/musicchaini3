"""
Test Route Structure
Simple test to verify that the modular route structure is correct
without requiring the full app.py context.
"""

import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

def test_route_structure():
    """Test that the route files exist and have the correct structure."""
    
    print("🔍 Testing Route Structure")
    print("=" * 50)
    
    # Check that route files exist
    route_files = [
        'routes/__init__.py',
        'routes/interactions/__init__.py',
        'routes/interactions/profile_interactions.py',
        'routes/interactions/track_interactions.py',
        'routes/interactions/session_interactions.py',
        'routes/interactions/ad_interactions.py'
    ]
    
    for file_path in route_files:
        if os.path.exists(file_path):
            print(f"✅ {file_path} exists")
        else:
            print(f"❌ {file_path} missing")
            return False
    
    return True


def test_blueprint_definitions():
    """Test that blueprints are properly defined."""
    
    print("\n🔍 Testing Blueprint Definitions")
    print("=" * 50)
    
    try:
        # Test profile interactions blueprint
        sys.path.append('routes/interactions')
        import profile_interactions
        
        if hasattr(profile_interactions, 'profile_interactions_bp'):
            print("✅ Profile interactions blueprint defined")
        else:
            print("❌ Profile interactions blueprint not found")
            return False
        
        # Test track interactions blueprint
        import track_interactions
        
        if hasattr(track_interactions, 'track_interactions_bp'):
            print("✅ Track interactions blueprint defined")
        else:
            print("❌ Track interactions blueprint not found")
            return False
        
        # Test session interactions blueprint
        import session_interactions
        
        if hasattr(session_interactions, 'session_interactions_bp'):
            print("✅ Session interactions blueprint defined")
        else:
            print("❌ Session interactions blueprint not found")
            return False
        
        # Test ad interactions blueprint
        import ad_interactions
        
        if hasattr(ad_interactions, 'ad_interactions_bp'):
            print("✅ Ad interactions blueprint defined")
        else:
            print("❌ Ad interactions blueprint not found")
            return False
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False


def test_route_functions():
    """Test that route functions are defined."""
    
    print("\n🔍 Testing Route Functions")
    print("=" * 50)
    
    try:
        # Test profile interaction functions
        sys.path.append('routes/interactions')
        import profile_interactions
        
        expected_functions = [
            'send_hugg',
            'send_boost', 
            'send_peek',
            'send_mindblown',
            'send_collabwish',
            'interact_with_user',
            'register_profile_interaction_routes'
        ]
        
        for func_name in expected_functions:
            if hasattr(profile_interactions, func_name):
                print(f"✅ {func_name} defined")
            else:
                print(f"❌ {func_name} not defined")
                return False
        
        # Test track interaction functions
        import track_interactions
        
        track_functions = [
            'like_track',
            'boost_track', 
            'download_track_by_filename',
            'add_comment',
            'get_track_comments',
            'register_track_interaction_routes'
        ]
        
        for func_name in track_functions:
            if hasattr(track_interactions, func_name):
                print(f"✅ {func_name} defined")
            else:
                print(f"❌ {func_name} not defined")
                return False
        
        # Check that the real TIA logic is present
        if hasattr(track_interactions, 'like_track'):
            # Check if it has the complex logic by looking for key constants
            import inspect
            source = inspect.getsource(track_interactions.like_track)
            if 'calculate_resource_gain' in source and 'apply_rewards' in source:
                print("✅ Real TIA logic implemented")
            else:
                print("❌ Real TIA logic not found")
                return False
        
        # Check ad_interactions functions
        import ad_interactions
        ad_functions = [
            'update_advertising_aia_status',
            'aia_exchange', 
            'record_ad_view',
            'rate_campaign',
            'get_campaign_ratings',
            'advertising_limit_status',
            'register_ad_interaction_routes'
        ]
        
        for func_name in ad_functions:
            if hasattr(ad_interactions, func_name):
                print(f"✅ {func_name} defined")
            else:
                print(f"❌ {func_name} not defined")
                return False
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False


def test_registration_functions():
    """Test that registration functions are defined."""
    
    print("\n🔍 Testing Registration Functions")
    print("=" * 50)
    
    try:
        # Test main registration function
        sys.path.append('routes')
        import interactions
        
        if hasattr(interactions, 'register_all_interaction_routes'):
            print("✅ register_all_interaction_routes defined")
        else:
            print("❌ register_all_interaction_routes not defined")
            return False
        
        if hasattr(interactions, 'get_interaction_route_info'):
            print("✅ get_interaction_route_info defined")
        else:
            print("❌ get_interaction_route_info not defined")
            return False
        
        if hasattr(interactions, 'validate_interaction_routes'):
            print("✅ validate_interaction_routes defined")
        else:
            print("❌ validate_interaction_routes not defined")
            return False
        
        # Test main routes registration
        import routes
        
        if hasattr(routes, 'register_all_routes'):
            print("✅ register_all_routes defined")
        else:
            print("❌ register_all_routes not defined")
            return False
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False


def test_route_endpoints():
    """Test that route endpoints are properly defined."""
    
    print("\n🔍 Testing Route Endpoints")
    print("=" * 50)
    
    try:
        # Test profile interactions endpoints
        sys.path.append('routes/interactions')
        import profile_interactions
        
        blueprint = profile_interactions.profile_interactions_bp
        
        # Check that the blueprint has routes
        if hasattr(blueprint, 'deferred_functions'):
            route_count = len(blueprint.deferred_functions)
            print(f"✅ Profile interactions has {route_count} routes")
        else:
            print("⚠️  Profile interactions route count unknown")
        
        # Test track interactions endpoints
        import track_interactions
        
        blueprint = track_interactions.track_interactions_bp
        
        if hasattr(blueprint, 'deferred_functions'):
            route_count = len(blueprint.deferred_functions)
            print(f"✅ Track interactions has {route_count} routes")
        else:
            print("⚠️  Track interactions route count unknown")
        
        # Test session interactions endpoints
        import session_interactions
        
        blueprint = session_interactions.session_interactions_bp
        
        if hasattr(blueprint, 'deferred_functions'):
            route_count = len(blueprint.deferred_functions)
            print(f"✅ Session interactions has {route_count} routes")
        else:
            print("⚠️  Session interactions route count unknown")
        
        # Test ad interactions endpoints
        import ad_interactions
        
        blueprint = ad_interactions.ad_interactions_bp
        
        if hasattr(blueprint, 'deferred_functions'):
            route_count = len(blueprint.deferred_functions)
            print(f"✅ Ad interactions has {route_count} routes")
        else:
            print("⚠️  Ad interactions route count unknown")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False


def main():
    """Main test function."""
    
    print("🧪 MusicChain Route Structure Test")
    print("=" * 50)
    
    tests = [
        ("Route Structure", test_route_structure),
        ("Blueprint Definitions", test_blueprint_definitions),
        ("Route Functions", test_route_functions),
        ("Registration Functions", test_registration_functions),
        ("Route Endpoints", test_route_endpoints)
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
        print("🎉 All tests passed! Route structure is correct.")
        return True
    else:
        print("⚠️  Some tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
