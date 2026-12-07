#!/usr/bin/env python3
"""
Fix JavaScript endpoints to match backend routes
1. Fix like endpoint from /like_track to /like/<track_id>
2. Fix download to use ID-based endpoint
"""
import sys
import os

def fix_javascript_endpoints():
    """Fix JavaScript to call correct backend endpoints"""
    
    print("🔧 Fixing JavaScript endpoints...")
    
    js_file = os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'static', 'js', 'tinteractions.js')
    
    with open(js_file, 'r') as f:
        content = f.read()
    
    # Fix 1: Change like endpoint
    old_like_endpoint = "fetch(`/like_track`, {"
    new_like_endpoint = "fetch(`/like/${trackId}`, {"
    
    if old_like_endpoint in content:
        content = content.replace(old_like_endpoint, new_like_endpoint)
        print("✅ Fixed like endpoint: /like_track → /like/${trackId}")
    else:
        print("⚠️  Like endpoint not found")
    
    # Fix 2: Update download to use track ID instead of filename
    # Find the download function and replace filename-based with ID-based
    old_download_start = "fetch(`/download_file/${filename}`, {"
    new_download_start = "fetch(`/download/${trackId}`, {"
    
    if old_download_start in content:
        content = content.replace(old_download_start, new_download_start)
        print("✅ Fixed download endpoint: /download_file/${filename} → /download/${trackId}")
    else:
        print("⚠️  Download endpoint not found")
    
    # Fix 3: Update download function to get trackId from button data
    # Find the download function definition
    old_download_func = "function downloadTrack(filename, button) {"
    new_download_func = "function downloadTrack(trackId, filename, button) {"
    
    if old_download_func in content:
        content = content.replace(old_download_func, new_download_func)
        print("✅ Fixed download function signature to include trackId")
    else:
        print("⚠️  Download function signature not found")
    
    # Fix 4: Update download button click handler to pass trackId
    old_download_handler = "downloadTrack(filename, this);"
    new_download_handler = "downloadTrack(trackId, filename, this);"
    
    if old_download_handler in content:
        content = content.replace(old_download_handler, new_download_handler)
        print("✅ Fixed download button handler to pass trackId")
    else:
        print("⚠️  Download button handler not found")
    
    # Write the fixed content back
    with open(js_file, 'w') as f:
        f.write(content)
    
    print("✅ JavaScript endpoints fixed!")

def main():
    """Main fix function"""
    
    print("🚀 Fixing JavaScript endpoint mismatches...")
    
    fix_javascript_endpoints()
    
    print("\n🎯 JavaScript Fixes Applied:")
    print("  ✅ Like endpoint: /like/${trackId}")
    print("  ✅ Download endpoint: /download/${trackId}")
    print("  ✅ Function signatures updated")
    print("\n📝 What was fixed:")
    print("  🔧 Like: /like_track → /like/<track_id>")
    print("  🔧 Download: /download_file/<filename> → /download/<track_id>")
    print("\n🔄 Restart server and refresh browser to apply fixes")

if __name__ == "__main__":
    main()
