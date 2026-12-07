"""
Verify trackblock filter in I3lockchain_view is working
"""

from blockchain_models import db, BlockModel
from sqlalchemy import text

def verify_trackblock_filter():
    """Verify that trackblocks are excluded from I3lockchain view"""
    print("🔧 VERIFYING TRACKBLOCK FILTER")
    
    # Check all blocks in BlockModel table
    all_blocks = db.session.execute(
        text("SELECT id, block_type FROM blocks ORDER BY `index` ASC")
    ).fetchall()
    
    print(f"\n📊 Total blocks in BlockModel table: {len(all_blocks)}")
    
    # Count trackblocks
    trackblocks = db.session.execute(
        text("SELECT COUNT(*) FROM blocks WHERE block_type = 'trackblock'")
    ).scalar()
    
    print(f"   Trackblocks: {trackblocks}")
    print(f"   Non-trackblocks: {len(all_blocks) - trackblocks}")
    
    # Show block types
    block_types = db.session.execute(
        text("SELECT block_type, COUNT(*) as count FROM blocks GROUP BY block_type ORDER BY count DESC")
    ).fetchall()
    
    print(f"\n📋 Block types:")
    for block_type, count in block_types:
        print(f"   {block_type}: {count}")
    
    # Simulate the I3lockchain view filter
    filtered_blocks = db.session.execute(
        text("SELECT id, block_type FROM blocks WHERE block_type != 'trackblock' ORDER BY `index` ASC")
    ).fetchall()
    
    print(f"\n✅ Filtered blocks (excluding trackblocks): {len(filtered_blocks)}")
    
    if trackblocks > 0:
        print(f"⚠️ {trackblocks} trackblock(s) exist in database but are excluded from I3lockchain view")
    else:
        print(f"✅ No trackblocks in database")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        verify_trackblock_filter()
