"""
Delete Track Block #4 from database

Track Block #4:
Hash: 417a4515a9b6796ec2b1c79afafdfe245e3db34a53fbc46bd5eeeaec5da39211
Track ID: 1
Track Title: LIZED
"""

from blockchain_models import db
from sqlalchemy import text

def delete_trackblock_4():
    """Delete Track Block #4 from database"""
    print("🔧 DELETING TRACK BLOCK #4")
    
    trackblock_hash = "417a4515a9b6796ec2b1c79afafdfe245e3db34a53fbc46bd5eeeaec5da39211"
    
    # Check if trackblock exists
    result = db.session.execute(
        text("SELECT id, track_id, block_hash FROM trackblock WHERE block_hash = :hash"),
        {'hash': trackblock_hash}
    ).fetchone()
    
    if not result:
        print(f"❌ TrackBlock with hash {trackblock_hash} not found!")
        return
    
    trackblock_id, track_id, block_hash = result
    
    print(f"\n📋 Found TrackBlock:")
    print(f"   ID: {trackblock_id}")
    print(f"   Track ID: {track_id}")
    print(f"   Block Hash: {block_hash}")
    
    # Delete the trackblock
    db.session.execute(
        text("DELETE FROM trackblock WHERE id = :id"),
        {'id': trackblock_id}
    )
    db.session.commit()
    
    print(f"\n✅ TrackBlock #{trackblock_id} deleted successfully!")
    
    # Verify deletion
    verify = db.session.execute(
        text("SELECT COUNT(*) FROM trackblock WHERE block_hash = :hash"),
        {'hash': trackblock_hash}
    ).scalar()
    
    if verify == 0:
        print(f"✅ Verification: TrackBlock successfully deleted from database")
    else:
        print(f"❌ Verification: TrackBlock still exists in database")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        delete_trackblock_4()
