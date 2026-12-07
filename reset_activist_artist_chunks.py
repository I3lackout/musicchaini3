#!/usr/bin/env python3
"""
Reset Activist and Artist (Passivist) Chunks to 0
- Resets IX3ChunkTracker for role="activist" to current_count=0, chunks_completed=0
- Resets IX3ChunkTracker for role="artist" to current_count=0, chunks_completed=0
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from hybrid_bridge_models import IX3ChunkTracker

def reset_activist_artist_chunks():
    """Reset activist and artist chunks to 0"""
    with app.app_context():
        print("=" * 60)
        print("RESETTING ACTIVIST & ARTIST CHUNKS TO 0")
        print("=" * 60)
        
        # Reset activist chunks
        print("\n--- Activist Chunks ---")
        activist_trackers = IX3ChunkTracker.query.filter_by(role="activist").all()
        print(f"Found {len(activist_trackers)} activist tracker(s)")
        
        for tracker in activist_trackers:
            print(f"  User ID: {tracker.user_id}, Current count: {tracker.current_count}, Chunks completed: {tracker.chunks_completed}")
            tracker.current_count = 0
            tracker.chunks_completed = 0
            tracker.totals_mccc = 0
            tracker.totals_fuel = 0
            tracker.totals_gas = 0
            tracker.event_types = {}
            db.session.add(tracker)
        
        print("✅ Activist chunks reset to 0")
        
        # Reset artist chunks (passivist)
        print("\n--- Artist (Passivist) Chunks ---")
        artist_trackers = IX3ChunkTracker.query.filter_by(role="artist").all()
        print(f"Found {len(artist_trackers)} artist tracker(s)")
        
        for tracker in artist_trackers:
            print(f"  User ID: {tracker.user_id}, Current count: {tracker.current_count}, Chunks completed: {tracker.chunks_completed}")
            tracker.current_count = 0
            tracker.chunks_completed = 0
            tracker.totals_mccc = 0
            tracker.totals_fuel = 0
            tracker.totals_gas = 0
            tracker.event_types = {}
            db.session.add(tracker)
        
        print("✅ Artist (passivist) chunks reset to 0")
        
        db.session.commit()
        
        # Verify reset
        print("\n--- Verification ---")
        activist_after = IX3ChunkTracker.query.filter_by(role="activist").all()
        artist_after = IX3ChunkTracker.query.filter_by(role="artist").all()
        
        print(f"Activist trackers: {len(activist_after)}")
        for tracker in activist_after:
            print(f"  User ID: {tracker.user_id}, Current count: {tracker.current_count}, Chunks completed: {tracker.chunks_completed}")
        
        print(f"Artist trackers: {len(artist_after)}")
        for tracker in artist_after:
            print(f"  User ID: {tracker.user_id}, Current count: {tracker.current_count}, Chunks completed: {tracker.chunks_completed}")
        
        print("\n✅ Activist and artist chunks reset successfully!")

if __name__ == "__main__":
    reset_activist_artist_chunks()
