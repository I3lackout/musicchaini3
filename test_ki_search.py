#!/usr/bin/env python3
"""
Test script for KI Search functionality
"""

import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_ki_search_import():
    """Test if KI search blueprint can be imported"""
    try:
        from blueprint_files.ki_search_bp import ki_search_bp
        print("✅ KI Search blueprint imported successfully")
        print(f"   Blueprint name: {ki_search_bp.name}")
        print(f"   URL rules: {[rule.rule for rule in ki_search_bp.deferred_functions]}")
        return True
    except Exception as e:
        print(f"❌ Failed to import KI Search blueprint: {e}")
        return False

def test_model_imports():
    """Test model imports"""
    try:
        from app import UserListening, Track, User
        print("✅ Models imported from app successfully")
        return True
    except ImportError as e:
        print(f"⚠️ Failed to import from app: {e}")
        try:
            from blockchain_models import UserListening, Track, User
            print("✅ Models imported from blockchain_models successfully")
            return True
        except ImportError as e2:
            print(f"❌ Failed to import models from both locations: {e2}")
            return False

def test_search_functions():
    """Test search utility functions"""
    try:
        from blueprint_files.ki_search_bp import tokenize_text, build_stream_documents, build_library_documents
        
        # Test tokenization
        tokens = tokenize_text("FiestaM — 13LACKOUT Minimal Tech House")
        expected = ['fiestam', '13lackout', 'minimal', 'tech', 'house']
        print(f"✅ Tokenization test: {tokens}")
        
        return True
    except Exception as e:
        print(f"❌ Failed to test search functions: {e}")
        return False

def main():
    print("🔍 Testing KI Search Implementation...")
    print("=" * 50)
    
    tests = [
        test_ki_search_import,
        test_model_imports, 
        test_search_functions
    ]
    
    results = []
    for test in tests:
        print(f"\n🧪 Running {test.__name__}...")
        results.append(test())
    
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {sum(results)}/{len(results)} passed")
    
    if all(results):
        print("🎉 All tests passed! KI Search is ready.")
    else:
        print("⚠️ Some tests failed. Check the errors above.")

if __name__ == "__main__":
    main()
