"""
Find all genesis transactions and their block associations
"""

from blockchain_models import db
from sqlalchemy import text

def find_genesis_tx_details():
    """Find all genesis transactions and their block associations"""
    print("🔧 FINDING GENESIS TRANSACTION DETAILS")
    
    # Find all genesis transactions
    genesis_txs = db.session.execute(
        text("""
            SELECT id, tx_type, amount, block_id, data 
            FROM transactions 
            WHERE tx_type IN ('genesis_reward', 'genesis_cost')
            ORDER BY id
        """)
    ).fetchall()
    
    print(f"\n📊 Found {len(genesis_txs)} genesis transactions:")
    
    for tx_id, tx_type, amount, block_id, data in genesis_txs:
        print(f"\n   ID: {tx_id}")
        print(f"   Type: {tx_type}")
        print(f"   Amount: {amount}")
        print(f"   Block ID: {block_id}")
        print(f"   Data: {data}")
        
        # Find which block this belongs to
        if block_id:
            block = db.session.execute(
                text("SELECT id, block_type, `index` FROM blocks WHERE id = :block_id"),
                {'block_id': block_id}
            ).fetchone()
            if block:
                b_id, b_type, b_index = block
                print(f"   → Block: ID={b_id}, Type={b_type}, Index={b_index}")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        find_genesis_tx_details()
