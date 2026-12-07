"""
Check if FREEBIE_TRANSFER actionblocks exist in database
"""

from blockchain_models import db, ActionBlock
from sqlalchemy import text

def check_freebie_actionblocks():
    """Check for FREEBIE_TRANSFER actionblocks"""
    print("🔧 CHECKING FREEBIE_TRANSFER ACTIONBLOCKS")
    
    # Check for FREEBIE_TRANSFER actionblocks
    freebie_blocks = db.session.execute(
        text("SELECT id, action_type, actor_user_id, payload_json FROM actionblock WHERE action_type = 'FREEBIE_TRANSFER'")
    ).fetchall()
    
    print(f"\n📊 FREEBIE_TRANSFER ActionBlocks found: {len(freebie_blocks)}")
    
    if freebie_blocks:
        for block in freebie_blocks:
            actionblock_id, action_type, actor_user_id, payload_json = block
            print(f"\n   ID: {actionblock_id}")
            print(f"   Action Type: {action_type}")
            print(f"   Actor User ID: {actor_user_id}")
            print(f"   Payload: {payload_json}")
    else:
        print("❌ No FREEBIE_TRANSFER ActionBlocks found in database")
    
    # Check all actionblock types
    all_types = db.session.execute(
        text("SELECT action_type, COUNT(*) as count FROM actionblock GROUP BY action_type ORDER BY count DESC")
    ).fetchall()
    
    print(f"\n📋 All ActionBlock types:")
    for action_type, count in all_types:
        print(f"   {action_type}: {count}")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        check_freebie_actionblocks()
