"""
Remove genesis_reward and genesis_cost transactions from Block #3
"""

from blockchain_models import db, TransactionModel
from sqlalchemy import text

def remove_genesis_tx_from_block3():
    """Remove genesis transactions from Block #3 (ActionBlock #1)"""
    print("🔧 REMOVING GENESIS TRANSACTIONS FROM BLOCK #3")
    
    # Find ActionBlock #1 (Block #3 in the chain)
    actionblock = db.session.execute(
        text("SELECT id, action_type FROM actionblock WHERE action_type = 'UPLOAD_TRACK'")
    ).fetchone()
    
    if not actionblock:
        print("❌ UPLOAD_TRACK ActionBlock not found")
        return
    
    actionblock_id, action_type = actionblock
    print(f"\n📋 Found ActionBlock: ID={actionblock_id}, Type={action_type}")
    
    # Find genesis transactions linked to this actionblock
    genesis_txs = db.session.execute(
        text("""
            SELECT id, tx_type, amount FROM transactions 
            WHERE (tx_type = 'genesis_reward' OR tx_type = 'genesis_cost')
            AND data LIKE '%action_block_id%'
        """)
    ).fetchall()
    
    print(f"\n📊 Found {len(genesis_txs)} genesis transactions")
    
    if genesis_txs:
        for tx_id, tx_type, amount in genesis_txs:
            print(f"   ID: {tx_id}, Type: {tx_type}, Amount: {amount}")
            
            # Delete the transaction
            db.session.execute(
                text("DELETE FROM transactions WHERE id = :id"),
                {'id': tx_id}
            )
        
        db.session.commit()
        print(f"\n✅ Deleted {len(genesis_txs)} genesis transactions")
    else:
        print("✅ No genesis transactions found")
    
    # Verify deletion
    remaining = db.session.execute(
        text("SELECT COUNT(*) FROM transactions WHERE tx_type IN ('genesis_reward', 'genesis_cost')")
    ).scalar()
    
    print(f"\n📊 Remaining genesis transactions in database: {remaining}")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        remove_genesis_tx_from_block3()
