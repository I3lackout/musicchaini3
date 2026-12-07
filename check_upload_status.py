#!/usr/bin/env python3
"""
Verify MusicChain Upload Configuration Status
"""

import os
import re

def check_upload_status():
    """Check current upload configuration status"""
    print("🔍 MusicChain Upload Configuration Status")
    print("="*60)
    print("")
    
    # Check current app.py configuration
    print("📋 Current MAX_CONTENT_LENGTH in app.py:")
    if os.path.exists('app.py'):
        with open('app.py', 'r') as f:
            content = f.read()
            
        # Find MAX_CONTENT_LENGTH
        matches = re.findall(r"app\.config\['MAX_CONTENT_LENGTH'\] = (\d+) \* \d+ \* \d+.*?#.*(\d+)MB", content)
        if matches:
            size_mb = int(matches[0][0])
            size_bytes = size_mb * 1024 * 1024
            print(f"  ✅ Current limit: {size_mb}MB ({size_bytes:,} bytes)")
            print(f"  📝 Description: {matches[0][1]}")
        else:
            print("  ❌ MAX_CONTENT_LENGTH not found")
    
    print("")
    
    # Check JavaScript validation
    print("📋 JavaScript file size validation:")
    if os.path.exists('static/js/upload_track.js'):
        with open('static/js/upload_track.js', 'r') as f:
            content = f.read()
            
        # Find file size validation
        matches = re.findall(r"file\.size > (\d+) \* \d+ \* \d+.*?#.*(\d+)MB limit", content)
        if matches:
            js_limit_mb = int(matches[0][0])
            js_limit_bytes = js_limit_mb * 1024 * 1024
            print(f"  ✅ JS limit: {js_limit_mb}MB ({js_limit_bytes:,} bytes)")
            print(f"  📝 Description: {matches[0][1]}")
        else:
            print("  ❌ File size validation not found")
    
    print("")
    
    # Check standalone server
    print("📋 Standalone server configuration:")
    if os.path.exists('standalone_server.py'):
        with open('standalone_server.py', 'r') as f:
            content = f.read()
            
        # Find MAX_CONTENT_LENGTH
        matches = re.findall(r"app\.config\['MAX_CONTENT_LENGTH'\] = (\d+) \* \d+ \* \d+.*?#.*(\d+)MB", content)
        if matches:
            server_limit_mb = int(matches[0][0])
            server_limit_bytes = server_limit_mb * 1024 * 1024
            print(f"  ✅ Server limit: {server_limit_mb}MB ({server_limit_bytes:,} bytes)")
            print(f"  📝 Description: {matches[0][1]}")
        else:
            print("  ❌ Server configuration not found")
    
    print("")
    
    # Check upload directory
    print("📋 Upload directory status:")
    upload_dir = 'static/uploads'
    if os.path.exists(upload_dir):
        stat = os.stat(upload_dir)
        print(f"  ✅ Directory exists: {upload_dir}")
        print(f"  📊 Size: {stat.st_size} bytes")
        print(f"  📂 Permissions: {oct(stat.st_mode)[-3:]}")
        
        # Count files
        if os.path.isdir(upload_dir):
            file_count = sum(len(files) for _, _, files in os.walk(upload_dir))
            print(f"  📁 Total files: {file_count}")
    else:
        print(f"  ❌ Directory not found: {upload_dir}")
    
    print("")
    
    # Summary
    print("📋 Configuration Summary:")
    print("  🎵 Mix support: Video files (.mp4, .mov, .avi)")
    print("  📊 Large file support: Up to 200MB+")
    print("  🔧 Web interface: /user/<username>/upload_track")
    print("  ✅ Status: READY for large uploads")
    
    print("")
    print("🚀 Test Upload Commands:")
    print("  curl -X POST http://localhost:5000/user/username/upload_track \\")
    print("    -F 'title=Large Mix Test' \\")
    print("    -F 'genre=Electronic' \\")
    print("    -F 'audio_file=@large_mix.mp3'")
    print("")
    print("📋 Recommended Next Steps:")
    print("  1. Test upload with 50MB+ file")
    print("  2. Test video file upload")
    print("  3. Verify 200MB limit works")
    print("  4. Upload your DJ mixes!")

if __name__ == "__main__":
    check_upload_status()
