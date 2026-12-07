"""
Check scheduler job status for TrackBlockchainRefreshJob
"""

from blockchain_models import db
from sqlalchemy import text

def check_scheduler_status():
    """Check if TrackBlockchainRefreshJob is running and when it last executed"""
    print("🔧 CHECKING SCHEDULER STATUS")
    
    # Check recent TrackBlocks to see when last snapshot was created
    recent_blocks = db.session.execute(
        text("""
            SELECT id, timestamp, listenings, playtime, type 
            FROM trackblock 
            ORDER BY timestamp DESC 
            LIMIT 5
        """)
    ).fetchall()
    
    print(f"\n📊 Recent TrackBlocks:")
    for block_id, timestamp, listenings, playtime, block_type in recent_blocks:
        print(f"   ID: {block_id}, Type: {block_type}, Listenings: {listenings}, Playtime: {playtime}s, Timestamp: {timestamp}")
    
    # Check if there are any tracks
    track_count = db.session.execute(
        text("SELECT COUNT(*) FROM track")
    ).scalar()
    
    print(f"\n📊 Total tracks in database: {track_count}")
    
    if track_count == 0:
        print("⚠️ No tracks found - this is why no snapshots are being created")
    else:
        print("✅ Tracks exist - snapshots should be created every minute")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        check_scheduler_status()
