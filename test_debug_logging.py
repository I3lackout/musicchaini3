#!/usr/bin/env python3
"""
Test script to check debug logging functionality
"""

import logging
import sys
import os

def test_logging_setup():
    """Test if logging is working properly"""
    print("Testing logging setup...")
    
    # Test basic logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("Test INFO message")
    logger.warning("Test WARNING message")
    logger.error("Test ERROR message")
    
    print("✅ Basic logging test completed")

def test_flask_logging():
    """Test Flask app logging"""
    try:
        from app import app
        
        with app.app_context():
            print("Testing Flask app logging...")
            
            app.logger.info("Test Flask INFO message")
            app.logger.warning("Test Flask WARNING message")
            app.logger.error("Test Flask ERROR message")
            
            # Test DELETE_ACCOUNT_DEBUG format
            app.logger.info("[DELETE_ACCOUNT_DEBUG] Test debug message")
            app.logger.info("[DELETE_ACCOUNT_DEBUG] Form data: {'test': 'data'}")
            app.logger.info("[DELETE_ACCOUNT_DEBUG] User: testuser")
            
            print("✅ Flask logging test completed")
            
    except Exception as e:
        print(f"❌ Flask logging test failed: {e}")
        import traceback
        traceback.print_exc()

def test_delete_account_route():
    """Test delete account route to trigger debug logging"""
    try:
        from app import app
        
        with app.test_client() as client:
            print("Testing delete account route...")
            
            # Test GET route
            response = client.get('/delete_account')
            print(f"GET /delete_account status: {response.status_code}")
            
            # Test POST route (should trigger debug logging)
            response = client.post('/delete_account', data={
                'confirmation_text': 'DELETE MY ACCOUNT',
                'csrf_token': 'test-token'
            })
            print(f"POST /delete_account status: {response.status_code}")
            
            print("✅ Delete account route test completed")
            
    except Exception as e:
        print(f"❌ Delete account route test failed: {e}")
        import traceback
        traceback.print_exc()

def check_logging_configuration():
    """Check current logging configuration"""
    try:
        from app import app
        
        print("Checking logging configuration...")
        print(f"App logger level: {app.logger.level}")
        print(f"App logger handlers: {app.logger.handlers}")
        print(f"App logger propagate: {app.logger.propagate}")
        print(f"App logger disabled: {app.logger.disabled}")
        
        # Check root logger
        import logging
        root_logger = logging.getLogger()
        print(f"Root logger level: {root_logger.level}")
        print(f"Root logger handlers: {root_logger.handlers}")
        
        print("✅ Logging configuration check completed")
        
    except Exception as e:
        print(f"❌ Logging configuration check failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    print("=" * 60)
    print("DEBUG LOGGING TEST")
    print("=" * 60)
    
    print("\n1. Testing basic logging...")
    test_logging_setup()
    
    print("\n2. Checking logging configuration...")
    check_logging_configuration()
    
    print("\n3. Testing Flask logging...")
    test_flask_logging()
    
    print("\n4. Testing delete account route...")
    test_delete_account_route()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print("If you see this output, logging is working.")
    print("Check the server logs to see if the messages appear there.")
    print("\nTo monitor live logs:")
    print("journalctl -u musicchaini3.service -f")
