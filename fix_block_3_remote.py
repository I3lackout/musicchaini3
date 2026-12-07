"""
Fix ActionBlock #3 - UPLOAD_TRACK Block (Remote Server Version)

Issues to fix:
1. track_id is None - needs to be set to actual track ID
2. previous_hash points to pentablock-genesis instead of true previous block
3. genesis_reward/genesis_cost chain effects should be removed

This script is designed to run on the remote server (152.53.122.73)
"""

from blockchain_models import Track, db
from datetime import datetime
import json
from sqlalchemy import text

def fix_block_3():
    """Fix UPLOAD_TRACK ActionBlock using raw SQL to avoid ORM schema issues"""
    print("🔧 FIXING UPLOAD_TRACK ACTIONBLOCK (REMOTE SERVER)")
    
    # First, check if there's a block with block_number=3
    result = db.session.execute(
        text("SELECT id, block_hash, prev_hash, action_type, actor_user_id, payload_json, chain_effects_json, block_number FROM actionblock WHERE block_number = 3")
    ).fetchone()
    
    if not result:
        print("❌ ActionBlock with block_number=3 not found!")
        # Try to find by action_type and actor_user_id
        result = db.session.execute(
            text("SELECT id, block_hash, prev_hash, action_type, actor_user_id, payload_json, chain_effects_json, block_number FROM actionblock WHERE action_type = 'UPLOAD_TRACK' AND actor_user_id = 31")
        ).fetchone()
        
        if not result:
            print("❌ UPLOAD_TRACK ActionBlock for user 31 not found!")
            # Search for the specific hash the user provided
            target_hash = "c0c0d2e891ad51c43329e71daf112de6bed448b3869641a922079a64daa3163c"
            result = db.session.execute(
                text("SELECT id, block_hash, prev_hash, action_type, actor_user_id, payload_json, chain_effects_json, block_number FROM actionblock WHERE block_hash = :hash"),
                {'hash': target_hash}
            ).fetchone()
            if not result:
                print(f"❌ ActionBlock with hash {target_hash} not found!")
                print("\n⚠️ The ActionBlock you're trying to fix doesn't exist in the database.")
                print("   This might be a block that was displayed but not yet committed to the database.")
                print("   Please check if this block needs to be created first, or verify the hash.")
                return
    
    actionblock_id, block_hash, prev_hash, action_type, actor_user_id, payload_json, chain_effects_json, block_number = result
    
    print(f"\n📋 Current ActionBlock state:")
    print(f"   Block Number: {block_number}")
    print(f"   ID: {actionblock_id}")
    print(f"   Block Hash: {block_hash}")
    print(f"   Previous Hash: {prev_hash}")
    print(f"   Action Type: {action_type}")
    print(f"   Actor User ID: {actor_user_id}")
    print(f"   Payload: {payload_json}")
    print(f"   Chain Effects: {chain_effects_json}")
    
    # Find the track uploaded by user 31 with title "LIZED"
    track = Track.query.filter_by(user_id=actor_user_id, title="LIZED").first()
    
    if not track:
        print(f"❌ Track 'LIZED' by user {actor_user_id} not found!")
        # Try to find any track by this user
        track = Track.query.filter_by(user_id=actor_user_id).first()
        if track:
            print(f"   Found track ID {track.id} instead: {track.title}")
        else:
            print(f"   No tracks found for user {actor_user_id}")
            # Since we can't find the track, we'll need to ask the user for the track ID
            print(f"\n⚠️ Please provide the track ID for the 'LIZED' track uploaded by user {actor_user_id}")
            return
    else:
        print(f"\n✅ Found track: ID={track.id}, Title={track.title}")
    
    # Update payload with track_id
    if payload_json:
        if isinstance(payload_json, str):
            payload_dict = json.loads(payload_json)
        else:
            payload_dict = payload_json
        payload_dict['track_id'] = track.id
        updated_payload = json.dumps(payload_dict)
        print(f"   Updated payload track_id to: {track.id}")
    else:
        payload_dict = {'track_id': track.id}
        updated_payload = json.dumps(payload_dict)
        print(f"   Created payload with track_id: {track.id}")
    
    # Get the correct previous hash
    # The user said previous_hash should point to the true previous block, not pentablock-genesis
    # Current prev_hash is: dc678a32027a6e4f804f696ff56e7000009653d0dd325b04e258371f11b1cad7 (pentablock-genesis)
    # We need to find the actual previous block
    
    # Try to find the previous ActionBlock
    prev_actionblock = db.session.execute(
        text("SELECT block_hash FROM actionblock WHERE block_number < :current_num ORDER BY block_number DESC LIMIT 1"),
        {'current_num': block_number}
    ).fetchone()
    
    if prev_actionblock:
        correct_prev_hash = prev_actionblock[0]
        print(f"\n✅ Found previous ActionBlock hash: {correct_prev_hash}")
        print(f"   Current prev_hash: {prev_hash}")
        
        # Update previous_hash
        updated_prev_hash = correct_prev_hash
        print(f"   Will update prev_hash to: {correct_prev_hash}")
    else:
        print("⚠️ Previous ActionBlock not found, skipping prev_hash update")
        print("   You may need to manually set the previous hash")
        updated_prev_hash = prev_hash
    
    # Remove genesis_reward/genesis_cost from chain effects
    if chain_effects_json:
        if isinstance(chain_effects_json, str):
            effects_dict = json.loads(chain_effects_json)
        else:
            effects_dict = chain_effects_json
        
        if isinstance(effects_dict, dict):
            effects = effects_dict.get('effects', [])
            # Filter out genesis-related effects
            filtered_effects = [e for e in effects if 'genesis' not in str(e).lower()]
            effects_dict['effects'] = filtered_effects
            updated_chain_effects = json.dumps(effects_dict)
            print(f"\n✅ Removed genesis effects from chain effects")
            print(f"   Remaining effects: {len(filtered_effects)}")
        elif isinstance(effects_dict, list):
            # If it's a list, filter directly
            filtered_effects = [e for e in effects_dict if 'genesis' not in str(e).lower()]
            updated_chain_effects = json.dumps(filtered_effects)
            print(f"\n✅ Removed genesis effects from chain effects list")
            print(f"   Remaining effects: {len(filtered_effects)}")
    else:
        updated_chain_effects = chain_effects_json
    
    # Update the database using raw SQL
    db.session.execute(
        text("""UPDATE actionblock 
           SET payload_json = :payload, 
               prev_hash = :prev_hash,
               chain_effects_json = :chain_effects
           WHERE id = :id"""),
        {
            'payload': updated_payload,
            'prev_hash': updated_prev_hash,
            'chain_effects': updated_chain_effects,
            'id': actionblock_id
        }
    )
    
    db.session.commit()
    
    print("\n🎉 ActionBlock #3 fixed successfully!")
    print(f"\n📋 Updated ActionBlock #3 state:")
    print(f"   Payload track_id: {json.loads(updated_payload).get('track_id')}")
    print(f"   Previous Hash: {updated_prev_hash}")
    print(f"   Chain Effects: {updated_chain_effects}")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        fix_block_3()
