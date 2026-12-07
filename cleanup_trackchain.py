#!/usr/bin/env python3
"""
Database cleanup script to remove old tracks from TrackChain and TrackSubBlock
Only keeps tracks with titles: Lized1, Lized2, Lized3, Lized4
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app
from extensions import db
from blockchain_models import TrackChain, TrackSubBlock, Track
from sqlalchemy import text

def cleanup_trackchain_database():
    """Clean up TrackChain and TrackSubBlock tables, keeping only specified tracks"""
    
    # Allowed track titles
    allowed_titles = ['Lized1', 'Lized2', 'Lized3', 'Lized4']
    
    with app.app_context():
        try:
            print("🧹 Starting TrackChain and TrackSubBlock cleanup...")
            
            # Get all track IDs that should be kept
            print(f"📋 Finding tracks with titles: {allowed_titles}")
            allowed_tracks = db.session.query(Track).filter(
                Track.title.in_(allowed_titles)
            ).all()
            
            allowed_track_ids = {track.id for track in allowed_tracks}
            allowed_track_titles = {track.title for track in allowed_tracks}
            
            print(f"✅ Found {len(allowed_track_ids)} allowed tracks:")
            for track in allowed_tracks:
                print(f"   - Track ID {track.id}: '{track.title}'")
            
            # Clean TrackSubBlock - remove entries for non-allowed tracks
            print("\n🗑️  Cleaning TrackSubBlock...")
            subblocks_to_delete = db.session.query(TrackSubBlock).filter(
                TrackSubBlock.track_id.notin_(allowed_track_ids)
            )
            subblocks_count = subblocks_to_delete.count()
            
            if subblocks_count > 0:
                print(f"   Found {subblocks_count} TrackSubBlock entries to delete")
                subblocks_to_delete.delete()
                print(f"   ✅ Deleted {subblocks_count} TrackSubBlock entries")
            else:
                print("   ✅ No TrackSubBlock entries to delete")
            
            # Clean TrackChain - remove entries for non-allowed tracks
            print("\n🗑️  Cleaning TrackChain...")
            chain_entries_to_delete = db.session.query(TrackChain).filter(
                TrackChain.track_id.notin_(allowed_track_ids)
            )
            chain_count = chain_entries_to_delete.count()
            
            if chain_count > 0:
                print(f"   Found {chain_count} TrackChain entries to delete")
                chain_entries_to_delete.delete()
                print(f"   ✅ Deleted {chain_count} TrackChain entries")
            else:
                print("   ✅ No TrackChain entries to delete")
            
            # Commit changes
            db.session.commit()
            print("\n💾 Changes committed to database")
            
            # Show remaining counts
            remaining_subblocks = db.session.query(TrackSubBlock).count()
            remaining_chains = db.session.query(TrackChain).count()
            
            print(f"\n📊 Remaining entries after cleanup:")
            print(f"   TrackSubBlock: {remaining_subblocks}")
            print(f"   TrackChain: {remaining_chains}")
            
            # Show what tracks are still in the blockchain
            print(f"\n🎵 Tracks still in TrackSubBlock:")
            remaining_tracks = db.session.query(Track.title).join(TrackSubBlock).distinct().all()
            for (title,) in remaining_tracks:
                print(f"   - '{title}'")
                
        except Exception as e:
            print(f"❌ Error during cleanup: {e}")
            db.session.rollback()
            raise

if __name__ == "__main__":
    cleanup_trackchain_database()
    print("\n🎉 TrackChain database cleanup completed!")
