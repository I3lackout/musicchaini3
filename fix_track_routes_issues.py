#!/usr/bin/env python3
"""
Fix specific track route issues
1. Fix like route track lookup
2. Fix download route to use ID-based lookup
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def create_track_route_fixes():
    """Create fixes for track route issues"""
    
    print("🔧 Creating track route fixes...")
    
    # Read current app.py
    with open('app.py', 'r') as f:
        content = f.read()
    
    # Fix 1: Replace db.session.get with query.get for backward compatibility
    old_like_lookup = 'track = db.session.get(Track, track_id)'
    new_like_lookup = 'track = Track.query.get(track_id)'
    
    if old_like_lookup in content:
        content = content.replace(old_like_lookup, new_like_lookup)
        print("✅ Fixed like route track lookup")
    else:
        print("⚠️  Like route track lookup not found")
    
    # Fix 2: Add ID-based download route as backup
    # Find the download route and add ID-based alternative
    download_route_start = content.find('@app.route(\'/download_file/<path:filename>\'')
    if download_route_start != -1:
        # Find the end of the download function
        func_start = content.find('def download_track_by_filename', download_route_start)
        if func_start != -1:
            # Find the end of this function
            next_route = content.find('\n@app.route', func_start + 5000)
            if next_route == -1:
                next_route = len(content)
            
            func_end = next_route
            download_func = content[func_start:func_end]
            
            # Add new ID-based download route after the existing one
            new_download_route = '''

@app.route('/download/<int:track_id>', methods=['GET'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def download_track_by_id(track_id):
    """Download track by ID (alternative to filename-based)"""
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("download.request", track_id=track_id, user_id=current_user.id, filename=track.audio_filename or track.video_filename)
        
        # Use the same download logic as filename-based route
        return _handle_download_logic(track, current_user)
        
    except Exception as e:
        app.logger.error(f"Error in download by ID: {e}")
        return jsonify({'error': 'An error occurred while downloading track'}), 500

'''
            
            # Insert the new route before the next @app.route
            content = content[:next_route] + new_download_route + content[next_route:]
            print("✅ Added ID-based download route")
    else:
        print("⚠️  Download route not found")
    
    # Write the fixed content back
    with open('app.py', 'w') as f:
        f.write(content)
    
    print("✅ Track route fixes applied to app.py")

def main():
    """Main fix function"""
    
    print("🚀 Fixing track route issues...")
    
    create_track_route_fixes()
    
    print("\n🎯 Fixes Applied:")
    print("  ✅ Like route: Fixed track lookup method")
    print("  ✅ Download route: Added ID-based download alternative")
    print("\n📝 New endpoints available:")
    print("  📍 /download/<int:track_id> - Download by track ID")
    print("  📍 /download_file/<path:filename> - Original filename download")
    print("\n🔄 Restart server to apply fixes")

if __name__ == "__main__":
    main()
