#!/usr/bin/env python3
"""
Debug the new download route that's returning 500 error
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def debug_download_route():
    """Debug the new download route"""
    
    print("🔍 Debugging new download route...")
    
    with app.app_context():
        try:
            # Check if the new route was added correctly
            from flask import current_app
            
            routes = []
            for rule in current_app.url_map.iter_rules():
                routes.append(rule.rule)
            
            download_routes = [r for r in routes if 'download' in r and '<int:track_id>' in r]
            print(f"  📋 ID-based download routes: {download_routes}")
            
            if '/download/<int:track_id>' not in routes:
                print("  ❌ New download route NOT found!")
                print("  🔧 Route fix script may have failed")
                return False
            else:
                print("  ✅ New download route found")
            
            # Test the download logic directly
            print("  🔍 Testing download logic...")
            
            # Find a track with file
            result = db.session.execute(text("""
                SELECT id, title, audio_filename, video_filename 
                FROM track 
                WHERE audio_filename IS NOT NULL OR video_filename IS NOT NULL 
                LIMIT 1
            """))
            track = result.fetchone()
            
            if track:
                track_id, title, audio_file, video_file = track
                filename = audio_file or video_file
                print(f"  📋 Test track: ID={track_id}, File={filename}")
                
                # Test the download logic
                from app import Track
                test_track = Track.query.get(track_id)
                
                if test_track:
                    print(f"  ✅ Track lookup successful: {test_track.title}")
                    print(f"  📁 Audio file: {test_track.audio_filename}")
                    print(f"  📁 Video file: {test_track.video_filename}")
                    
                    # Check if file exists
                    upload_folder = current_app.config.get('UPLOAD_FOLDER', '/tmp')
                    file_path = os.path.join(upload_folder, filename)
                    
                    if os.path.exists(file_path):
                        print(f"  ✅ File exists: {file_path}")
                    else:
                        print(f"  ❌ File NOT found: {file_path}")
                        print(f"  📁 Upload folder: {upload_folder}")
                        print(f"  📁 Available files:")
                        if os.path.exists(upload_folder):
                            for f in os.listdir(upload_folder)[:10]:  # Show first 10
                                print(f"    📄 {f}")
                else:
                    print(f"  ❌ Track lookup failed for ID: {track_id}")
            else:
                print("  ❌ No tracks with files found")
                
        except Exception as e:
            print(f"  ❌ Debug failed: {e}")
            import traceback
            traceback.print_exc()

def check_helper_function():
    """Check if the helper function exists"""
    
    print("\n🔍 Checking helper function...")
    
    with app.app_context():
        try:
            # Check if _handle_download_logic function exists
            from app import _handle_download_logic
            print("  ✅ _handle_download_logic function found")
        except ImportError:
            print("  ❌ _handle_download_logic function NOT found")
            print("  🔧 Need to create this helper function")

def main():
    """Main debug function"""
    
    print("🚀 Debugging download route 500 error...")
    
    debug_download_route()
    check_helper_function()
    
    print("\n🎯 Debug Complete!")
    print("📝 Common 500 error causes:")
    print("  ❌ Missing helper function _handle_download_logic")
    print("  ❌ File not found on disk")
    print("  ❌ Track lookup failed")
    print("  ❌ Permission issues")

if __name__ == "__main__":
    main()
