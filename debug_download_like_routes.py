#!/usr/bin/env python3
"""
Debug specific issues with download and like routes
Test them individually to find exact problems
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def test_like_route_debug():
    """Test like route specifically"""
    
    print("🔍 Testing like route...")
    
    with app.app_context():
        try:
            # Check if track exists
            result = db.session.execute(text("SELECT id, title FROM track LIMIT 1"))
            track = result.fetchone()
            
            if track:
                track_id, title = track
                print(f"  📋 Found track: ID={track_id}, Title={title}")
                
                # Test track lookup methods
                print("  🔍 Testing track lookup methods...")
                
                # Method 1: db.session.get
                try:
                    from app import Track
                    track1 = db.session.get(Track, track_id)
                    print(f"    ✅ db.session.get(Track, {track_id}): {track1 is not None}")
                except Exception as e:
                    print(f"    ❌ db.session.get failed: {e}")
                
                # Method 2: Track.query.get
                try:
                    track2 = Track.query.get(track_id)
                    print(f"    ✅ Track.query.get({track_id}): {track2 is not None}")
                except Exception as e:
                    print(f"    ❌ Track.query.get failed: {e}")
                
                # Method 3: Track.query.filter_by
                try:
                    track3 = Track.query.filter_by(id=track_id).first()
                    print(f"    ✅ Track.query.filter_by(id={track_id}): {track3 is not None}")
                except Exception as e:
                    print(f"    ❌ Track.query.filter_by failed: {e}")
                    
            else:
                print("  ❌ No tracks found in database")
                
        except Exception as e:
            print(f"  ❌ Like route test failed: {e}")

def test_download_route_debug():
    """Test download route specifically"""
    
    print("\n🔍 Testing download route...")
    
    with app.app_context():
        try:
            # Check if tracks with files exist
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
                print(f"  📋 Found track: ID={track_id}, Title={title}, File={filename}")
                
                # Test filename lookup
                print("  🔍 Testing filename lookup...")
                
                try:
                    from app import Track
                    track_by_file = Track.query.filter(
                        (Track.audio_filename == filename) | (Track.video_filename == filename)
                    ).first()
                    print(f"    ✅ Filename lookup: {track_by_file is not None}")
                    if track_by_file:
                        print(f"    📋 Found track ID: {track_by_file.id}")
                except Exception as e:
                    print(f"    ❌ Filename lookup failed: {e}")
                    
            else:
                print("  ❌ No tracks with files found")
                
        except Exception as e:
            print(f"  ❌ Download route test failed: {e}")

def check_route_handlers():
    """Check if route handlers exist and are accessible"""
    
    print("\n🔍 Checking route handlers...")
    
    with app.app_context():
        try:
            # Import Flask app to check routes
            from flask import current_app
            
            # List all routes
            routes = []
            for rule in current_app.url_map.iter_rules():
                routes.append(rule.rule)
            
            # Check for specific routes
            like_routes = [r for r in routes if 'like' in r]
            download_routes = [r for r in routes if 'download' in r]
            
            print(f"  📋 Like routes found: {like_routes}")
            print(f"  📋 Download routes found: {download_routes}")
            
            # Check if our routes are registered
            if '/like/<int:track_id>' in routes:
                print("  ✅ Like route registered")
            else:
                print("  ❌ Like route NOT registered")
                
            if '/download/<int:track_id>' in routes:
                print("  ✅ ID-based download route registered")
            else:
                print("  ❌ ID-based download route NOT registered")
                
            if '/download_file/<path:filename>' in routes:
                print("  ✅ Filename-based download route registered")
            else:
                print("  ❌ Filename-based download route NOT registered")
                
        except Exception as e:
            print(f"  ❌ Route check failed: {e}")

def main():
    """Main debug function"""
    
    print("🚀 Debugging download and like route issues...")
    
    test_like_route_debug()
    test_download_route_debug()
    check_route_handlers()
    
    print("\n🎯 Debug Complete!")
    print("📝 Check the output above for specific issues")
    print("🔍 Common problems:")
    print("  ❌ Track lookup method not working")
    print("  ❌ Route not properly registered")
    print("  ❌ Missing track files")
    print("  ❌ Database query issues")

if __name__ == "__main__":
    main()
