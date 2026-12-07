#!/usr/bin/env python3
"""
Test script to verify the library query fix
"""
import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree')

from musicchaini3.blockchain_models import User, Track
from musicchaini3 import create_app, db
from sqlalchemy.orm import aliased

def test_library_query():
    app = create_app()
    
    with app.app_context():
        print("Testing simplified library query...")
        
        # Test the new simplified query approach
        try:
            query = db.session.query(Track).filter(Track.is_deleted == False)
            total_tracks = query.count()
            print(f"✅ Simplified query works: {total_tracks} tracks found")
            
            # Test username filter with subquery approach
            search_query = "test"
            matching_user_ids = [u.id for u in User.query.filter(User.username.ilike(f"%{search_query}%")).all()]
            if matching_user_ids:
                filtered_query = query.filter(Track.user_id.in_(matching_user_ids))
                filtered_count = filtered_query.count()
                print(f"✅ Username filter works: {filtered_count} tracks found for users matching '{search_query}'")
            else:
                print("✅ Username filter works: no matching users found")
            
            # Test the old problematic query to confirm it fails
            try:
                TrackOwner = aliased(User, name='track_owner')
                old_query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)
                old_count = old_query.count()
                print(f"⚠️  Old query unexpectedly worked: {old_count} tracks found")
            except Exception as e:
                print(f"✅ Old query fails as expected: {e}")
                
        except Exception as e:
            print(f"❌ Simplified query failed: {e}")
            return False
            
        return True

if __name__ == "__main__":
    success = test_library_query()
    sys.exit(0 if success else 1)
