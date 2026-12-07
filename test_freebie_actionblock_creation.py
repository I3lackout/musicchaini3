"""
Test freebie ActionBlock creation directly
"""

from blockchain_models import db, User
from action_block_factory import create_freebie_transfer
from sqlalchemy import text

def test_freebie_actionblock_creation():
    """Test creating a freebie transfer ActionBlock"""
    print("🔧 TESTING FREEBIE ACTIONBLOCK CREATION")
    
    # Get a test user
    user = db.session.execute(
        text("SELECT id, username FROM user LIMIT 1")
    ).fetchone()
    
    if not user:
        print("❌ No users found in database")
        return
    
    user_id, username = user
    print(f"\n📋 Testing with user: {username} (ID: {user_id})")
    
    # Create test freebie transfers
    freebie_transfers = {
        'pinteractions': 130,
        'tinteractions': 130,
        'fuel': 13,
        'gas': 13,
        'mccc': 1.03
    }
    
    print(f"\n📦 Creating ActionBlock with transfers: {freebie_transfers}")
    
    try:
        action_block = create_freebie_transfer(user_id, freebie_transfers)
        print(f"✅ ActionBlock created successfully")
        print(f"   ID: {action_block.id}")
        print(f"   Action Type: {action_block.action_type}")
        print(f"   Actor User ID: {action_block.actor_user_id}")
        print(f"   Payload: {action_block.payload_json}")
        print(f"   Chain Effects: {action_block.chain_effects_json}")
        
        # Add to database
        db.session.add(action_block)
        db.session.commit()
        print(f"✅ ActionBlock committed to database")
        
    except Exception as e:
        print(f"❌ Error creating ActionBlock: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    from app import app
    with app.app_context():
        test_freebie_actionblock_creation()
