#!/usr/bin/env python3
"""
Fix JavaScript endpoints with correct path
"""
import os

def fix_javascript_endpoints():
    """Fix JavaScript to call correct backend endpoints"""
    
    print("🔧 Fixing JavaScript endpoints...")
    
    # Correct path - file is in current directory
    js_file = 'static/js/tinteractions.js'
    
    if not os.path.exists(js_file):
        print(f"❌ File not found: {js_file}")
        print("📁 Current directory contents:")
        for item in os.listdir('.'):
            print(f"  📄 {item}")
        return False
    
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
    old_download_start = "fetch(`/download_file/${filename}`, {"
    new_download_start = "fetch(`/download/${trackId}`, {"
    
    if old_download_start in content:
        content = content.replace(old_download_start, new_download_start)
        print("✅ Fixed download endpoint: /download_file/${filename} → /download/${trackId}")
    else:
        print("⚠️  Download endpoint not found")
    
    # Fix 3: Update download function signature
    old_download_func = "function downloadTrack(filename, button) {"
    new_download_func = "function downloadTrack(trackId, filename, button) {"
    
    if old_download_func in content:
        content = content.replace(old_download_func, new_download_func)
        print("✅ Fixed download function signature to include trackId")
    else:
        print("⚠️  Download function signature not found")
    
    # Fix 4: Update download button click handler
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
    return True

def main():
    """Main fix function"""
    
    print("🚀 Fixing JavaScript endpoint mismatches...")
    
    if fix_javascript_endpoints():
        print("\n🎯 JavaScript Fixes Applied:")
        print("  ✅ Like endpoint: /like/${trackId}")
        print("  ✅ Download endpoint: /download/${trackId}")
        print("  ✅ Function signatures updated")
        print("\n📝 What was fixed:")
        print("  🔧 Like: /like_track → /like/<track_id>")
        print("  🔧 Download: /download_file/<filename> → /download/<track_id>")
        print("\n🔄 Restart server and refresh browser to apply fixes")
    else:
        print("\n❌ Fix failed - check file paths")

if __name__ == "__main__":
    main()
