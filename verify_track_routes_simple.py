#!/usr/bin/env python3
"""
Simple track route verification - works from current directory
"""
import os

def verify_track_routes():
    """Verify track routes are correctly implemented"""
    
    print("🔍 Verifying track routes from current directory...")
    
    # Check if app.py exists in current directory
    if os.path.exists('app.py'):
        print("✅ app.py found in current directory")
        
        # Read app.py to check track route implementations
        with open('app.py', 'r') as f:
            content = f.read()
        
        # Track routes to check
        track_routes = [
            ('like_track', 'like_track(track_id=0)', 'Like track'),
            ('add_comment', 'add_comment(track_id)', 'Comment on track'),
            ('download_track_by_filename', 'download_track_by_filename(filename)', 'Download track'),
            ('update_playtime_route', 'update_playtime_route(track_id)', 'Update playtime'),
        ]
        
        print("\n📋 Checking track route implementations:")
        
        for route_name, route_signature, description in track_routes:
            print(f"\n🔍 {route_name}: {description}")
            
            # Find the route function
            if route_signature in content:
                print(f"  ✅ Route signature found: {route_signature}")
                
                # Check for proper track_id usage in function
                func_start = content.find(route_signature)
                if func_start != -1:
                    # Get function content (next 200 lines should be enough)
                    func_content = content[func_start:func_start + 5000]
                    
                    # Check for proper track_id usage
                    if 'track_id=track_id' in func_content:
                        print("  ✅ Uses track_id from URL parameter")
                    elif 'track.id' in func_content:
                        print("  ✅ Uses track.id from track object")
                    elif 'track_id=0' in func_content:
                        print("  ❌ Uses hardcoded track_id=0")
                    else:
                        print("  ⚠️  Track ID usage unclear")
                else:
                    print(f"  ❌ Route signature not found: {route_signature}")
            else:
                print(f"  ❌ Route not found: {route_signature}")
    else:
        print("❌ app.py not found in current directory")
        print("📁 Current directory contents:")
        for item in os.listdir('.'):
            print(f"  📄 {item}")

def main():
    """Main verification function"""
    
    print("🚀 Simple track route verification...")
    
    verify_track_routes()
    
    print("\n🎯 Verification Complete!")
    print("📍 Track routes should use actual track ID from URL")
    print("  🔍 Check server logs for any track_id errors")

if __name__ == "__main__":
    main()
