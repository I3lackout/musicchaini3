"""
Fix Blockchain Hash Chain - Remote Server

Current incorrect chain:
Block #0 (genesis): 9159994dd51a8f2b9b6bd24738b48cdd1fdc038fecf2ac93d81e40d2ca5ce7fc
Block #1 (pentablock-genesis): dc678a32027a6e4f804f696ff56e7000009653d0dd325b04e258371f11b1cad7 (prev: #0)
Block #2 (itc-genesis): 6f5095ab982f0132d0b1906658a3ef481e3b764b811d9bcaad4e5bb3b94f6e44 (prev: #1)
Block #3 (upload-block): c0c0d2e891ad51c43329e71daf112de6bed448b3869641a922079a64daa3163c (prev: #1 ❌ WRONG)
Block #4 (trackblock): 417a4515a9b6796ec2b1c79afafdfe245e3db34a53fbc46bd5eeeaec5da39211 (prev: #3 confirmation)

Correct chain should be:
Block #3 should have previous_hash = Block #2 hash (6f5095ab982f0132d0b1906658a3ef481e3b764b811d9bcaad4e5bb3b94f6e44)
"""

from blockchain_models import db
from sqlalchemy import text

def fix_blockchain_hashes():
    """Fix the blockchain hash chain"""
    print("🔧 FIXING BLOCKCHAIN HASH CHAIN")
    
    # Current incorrect previous_hash for Upload Block #3
    wrong_prev_hash = "dc678a32027a6e4f804f696ff56e7000009653d0dd325b04e258371f11b1cad7"  # PentaBlock #1
    
    # Correct previous_hash should be ITCBlock #2
    correct_prev_hash = "6f5095ab982f0132d0b1906658a3ef481e3b764b811d9bcaad4e5bb3b94f6e44"  # ITCBlock #2
    
    # Upload Block #3 hash
    upload_block_hash = "c0c0d2e891ad51c43329e71daf112de6bed448b3869641a922079a64daa3163c"
    
    # Get current state
    result = db.session.execute(
        text("SELECT id, block_hash, prev_hash, action_type, actor_user_id FROM actionblock WHERE block_hash = :hash"),
        {'hash': upload_block_hash}
    ).fetchone()
    
    if not result:
        print("❌ Upload Block #3 not found!")
        return
    
    actionblock_id, block_hash, current_prev_hash, action_type, actor_user_id = result
    
    print(f"\n📋 Current Upload Block #3 state:")
    print(f"   ID: {actionblock_id}")
    print(f"   Block Hash: {block_hash}")
    print(f"   Current Previous Hash: {current_prev_hash}")
    print(f"   Action Type: {action_type}")
    print(f"   Actor User ID: {actor_user_id}")
    
    if current_prev_hash == wrong_prev_hash:
        print(f"\n⚠️ Previous hash is incorrect (points to PentaBlock #1)")
        print(f"   Should point to ITCBlock #2: {correct_prev_hash}")
        
        # Update previous_hash
        db.session.execute(
            text("UPDATE actionblock SET prev_hash = :new_prev WHERE id = :id"),
            {'new_prev': correct_prev_hash, 'id': actionblock_id}
        )
        db.session.commit()
        
        print(f"\n✅ Updated previous_hash to: {correct_prev_hash}")
    else:
        print(f"\n✅ Previous hash is already correct")
    
    # Verify the fix
    print("\n🔍 Verifying the fix:")
    
    # Get updated state
    result = db.session.execute(
        text("SELECT id, block_hash, prev_hash, action_type FROM actionblock WHERE block_hash = :hash"),
        {'hash': upload_block_hash}
    ).fetchone()
    
    if result:
        actionblock_id, block_hash, updated_prev_hash, action_type = result
        print(f"\n� Updated Upload Block #3 state:")
        print(f"   Block Hash: {block_hash}")
        print(f"   Previous Hash: {updated_prev_hash}")
        
        if updated_prev_hash == correct_prev_hash:
            print(f"   ✅ Previous hash is now correct (points to ITCBlock #2)")
        else:
            print(f"   ❌ Previous hash still incorrect")
    
    print("\n🎉 Blockchain hash chain fix complete!")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        fix_blockchain_hashes()
