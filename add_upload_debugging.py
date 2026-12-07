#!/usr/bin/env python3
"""
Simple script to add debugging to existing upload_track route
without replacing the entire function
"""
import os
import logging
import time
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload_debug.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def add_upload_debugging():
    """
    Add debugging to the existing upload_track function in app.py
    """
    app_file = 'app.py'
    
    print("🔍 Adding debugging to upload_track route...")
    
    # Read the current app.py
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the upload_track function
    if 'def upload_track(username):' not in content:
        print("❌ upload_track function not found!")
        return False
    
    # Add debug imports at the top
    import_section = '''
# DEBUG IMPORTS - Added by debug script
import time
import logging
debug_logger = logging.getLogger('upload_debug')
'''
    
    if 'DEBUG IMPORTS - Added by debug script' not in content:
        # Find a good place to add imports (after existing imports)
        lines = content.split('\n')
        insert_line = 0
        for i, line in enumerate(lines):
            if line.startswith('from flask import') and insert_line == 0:
                insert_line = i + 1
                break
        
        lines.insert(insert_line, import_section)
        content = '\n'.join(lines)
        print("✅ Added debug imports")
    
    # Add debug wrapper around upload_track function
    debug_wrapper = '''
# DEBUG WRAPPER - Added by debug script
def upload_track_debug(username):
    """Debug wrapper for upload_track"""
    debug_logger.info("🚀 === UPLOAD_TRACK DEBUG START ===")
    start_time = time.time()
    
    try:
        result = upload_track_original(username)
        duration = time.time() - start_time
        debug_logger.info(f"✅ Upload completed in {duration:.3f}s")
        return result
    except Exception as e:
        duration = time.time() - start_time
        debug_logger.error(f"❌ Upload failed after {duration:.3f}s: {e}")
        debug_logger.error(f"❌ Error type: {type(e).__name__}")
        import traceback
        debug_logger.error(f"❌ Traceback: {traceback.format_exc()}")
        raise

# Rename original function
upload_track_original = upload_track

# Replace with debug version
upload_track = upload_track_debug
'''
    
    if 'DEBUG WRAPPER - Added by debug script' not in content:
        # Find the end of upload_track function and add wrapper after it
        lines = content.split('\n')
        insert_line = len(lines)
        
        for i, line in enumerate(lines):
            if line.strip().startswith('def shorten_filename('):
                insert_line = i
                break
        
        lines.insert(insert_line, debug_wrapper)
        content = '\n'.join(lines)
        print("✅ Added debug wrapper")
    
    # Add debug logging to key points in upload_track
    debug_additions = [
        # After user validation
        ('user = current_user', '''
    debug_logger.info(f"👤 User: {user.username} (ID: {user.id})")
    debug_logger.info(f"🏆 User tier: {user.badge}")
    debug_logger.info(f"💰 User balances - MCCC: {getattr(user, 'mccc_balance', 'N/A')}, Fuel: {getattr(user, 'fuel_balance', 'N/A')}")
'''),
        
        # After file upload
        ('audio.save(audio_path)', '''
    debug_logger.info(f"💾 Audio saved: {audio_path} ({os.path.getsize(audio_path)/1024/1024:.2f} MB)")
'''),
        
        # After track creation
        ('new_track = Track(', '''
    debug_logger.info(f"🎵 Creating track: {title} by {artistname}")
    debug_logger.info(f"🎵 Track type: {track_type}")
'''),
        
        # After database commit
        ('db.session.commit()', '''
    debug_logger.info("💾 Track saved to database")
'''),
        
        # Before return statements
        ('return jsonify({"success": True', '''
    debug_logger.info("🎉 Returning success response")
'''),
        
        ('return redirect(url_for(', '''
    debug_logger.info(f"🔄 Redirecting to: {username}'s library")
''')
    ]
    
    for pattern, addition in debug_additions:
        if pattern in content and addition not in content:
            content = content.replace(pattern, pattern + addition)
            print(f"✅ Added debug for: {pattern[:30]}...")
    
    # Write the modified content back
    with open(app_file, 'w') as f:
        f.write(content)
    
    print("✅ Debug logging added to upload_track!")
    print("📄 Check 'upload_debug.log' for detailed debugging")
    print("🔄 Restart your Flask app to enable debugging")
    
    return True

def create_debug_test():
    """Create a simple test to verify debugging is working"""
    test_content = '''
#!/usr/bin/env python3
"""
Test script to verify upload debugging is working
"""
import requests
import json

def test_upload_debug():
    """Test upload route to verify debugging"""
    print("🧪 Testing upload debugging...")
    
    # Test with a simple GET request first
    try:
        response = requests.get("http://localhost:5000/user/testuser/upload_track")
        print(f"📄 GET Response: {response.status_code}")
    except Exception as e:
        print(f"❌ GET test failed: {e}")
    
    print("📄 Check 'upload_debug.log' for debug output")
    print("🎉 Debug test completed!")

if __name__ == "__main__":
    test_upload_debug()
'''
    
    with open('test_upload_debug.py', 'w') as f:
        f.write(test_content)
    
    print("✅ Created test_upload_debug.py")
    print("🧪 Run: python3 test_upload_debug.py")

if __name__ == "__main__":
    print("🔍 Upload Debug Adder")
    print("=" * 40)
    
    success = add_upload_debugging()
    
    if success:
        print("\n🎉 Debugging added successfully!")
        print("📋 Next steps:")
        print("1. Restart your Flask application")
        print("2. Try uploading a track")
        print("3. Check 'upload_debug.log' for detailed info")
        print("4. Run 'python3 test_upload_debug.py' to test")
        
        create_debug_test()
    else:
        print("\n❌ Failed to add debugging!")
        print("💡 Make sure app.py exists and contains upload_track function")
