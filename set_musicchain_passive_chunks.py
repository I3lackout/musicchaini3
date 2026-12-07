#!/usr/bin/env python3
"""
Set MusicChain Passive Chunks to 4 in IX3 Ascension Bridge
- Updates IX3ChunkTracker for role="musicchain" to current_count=4
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from hybrid_bridge_models import IX3ChunkTracker

def set_musicchain_passive_chunks():
    """Set musicchain passive chunks to 4"""
    with app.app_context():
        print("=" * 60)
        print("SETTING MUSICCHAIN PASSIVE CHUNKS TO 4")
        print("=" * 60)
        
        # Get musicchain chunk tracker (user_id=None for global tracker)
        chain_tracker = IX3ChunkTracker.query.filter_by(role="musicchain", user_id=None).first()
        
        if not chain_tracker:
            print("\n❌ MusicChain chunk tracker not found! Creating new one...")
            chain_tracker = IX3ChunkTracker(
                role="musicchain",
                user_id=None,
                current_count=4,
                chunks_completed=0,
                totals_mccc=0,
                totals_fuel=0,
                totals_gas=0,
                event_types={}
            )
            db.session.add(chain_tracker)
            db.session.commit()
            print("✅ Created new MusicChain chunk tracker with current_count=4")
        else:
            print(f"\nCurrent MusicChain chunk tracker:")
            print(f"  ID: {chain_tracker.id}")
            print(f"  Role: {chain_tracker.role}")
            print(f"  Current count (buffer): {chain_tracker.current_count}")
            print(f"  Chunks completed: {chain_tracker.chunks_completed}")
            print(f"  Totals MCCC: {chain_tracker.totals_mccc}")
            
            print(f"\nUpdating current_count to 4...")
            chain_tracker.current_count = 4
            db.session.add(chain_tracker)
            db.session.commit()
            print("✅ MusicChain chunk tracker updated to current_count=4")
        
        # Verify update
        chain_tracker = IX3ChunkTracker.query.filter_by(role="musicchain", user_id=None).first()
        print(f"\nUpdated MusicChain chunk tracker:")
        print(f"  Current count (buffer): {chain_tracker.current_count}")
        print(f"  Chunks completed: {chain_tracker.chunks_completed}")
        
        print("\n✅ MusicChain passive chunks set to 4 successfully!")

if __name__ == "__main__":
    set_musicchain_passive_chunks()
