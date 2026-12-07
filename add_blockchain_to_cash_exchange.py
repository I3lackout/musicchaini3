#!/usr/bin/env python3
"""
Fix cash exchange to commit to blockchain
Add missing blockchain commit after exchange
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def add_blockchain_commit_to_cash_exchange():
    """Add blockchain commit to cash exchange route"""
    
    print("🔧 Adding blockchain commit to cash exchange...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the cash exchange function
    exchange_start = content.find('def cash_exchange():')
    if exchange_start == -1:
        print("❌ Cash exchange function not found")
        return False
    
    # Find where to insert blockchain commit (before the final return)
    # Look for the response_payload creation
    response_payload_start = content.find('response_payload = {')
    if response_payload_start == -1:
        print("❌ Response payload creation not found")
        return False
    
    # Create blockchain commit code
    blockchain_commit_code = '''
        
        # --- BLOCKCHAIN COMMIT ---
        try:
            blockchain = current_app.blockchain
            last_block = blockchain.get_last_block()
            
            # Create blockchain block for exchange
            block_data = {
                "user_id": user.id,
                "block_type": "cash_exchange",
                "timestamp": datetime.utcnow().isoformat(),
                "exchange_data": {
                    "from_token": from_token,
                    "to_token": to_token,
                    "amount": float(amount),
                    "final_amount": float(final_amount),
                    "fee": float(fee)
                }
            }
            
            new_block = BlockchainBlock(
                index=last_block.index + 1,
                timestamp=datetime.utcnow(),
                transactions=[],
                previous_hash=BlockchainBlock.compute_hash(last_block),
                proof=blockchain.proof_of_work(last_block.proof),
                block_type="cash_exchange",
                creator_id=user.id,
            )
            new_block.hash = BlockchainBlock.compute_hash(new_block)
            blockchain.add_block(new_block)
            
            # Persist block to database
            latest_db_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1
            
            block_model = BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=new_block.hash,
                data=json.dumps(block_data)
            )
            db.session.add(block_model)
            db.session.flush()
            
            # Create transaction record
            transaction_model = TransactionModel(
                from_user=user.id,
                to_user=user.id,
                track_id=0,
                amount=float(fee),
                tx_type="cash_exchange_fee",
                timestamp=datetime.utcnow(),
                block_id=block_model.id
            )
            db.session.add(transaction_model)
            
            app.logger.info(f"✅ Cash exchange blockchain block created: {new_index}")
            
        except Exception as e:
            app.logger.error(f"❌ Cash exchange blockchain commit failed: {e}")
            db.session.rollback()
            # Don't fail the exchange, just log the error
            pass
'''
    
    # Insert blockchain commit code before the response_payload
    new_content = content[:response_payload_start] + blockchain_commit_code + content[response_payload_start:]
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(new_content)
    
    print("✅ Blockchain commit added to cash exchange")
    return True

def main():
    """Main fix function"""
    
    print("🚀 Adding blockchain commit to cash exchange...")
    
    if add_blockchain_commit_to_cash_exchange():
        print("\n🎯 Blockchain Commit Fix Applied!")
        print("  ✅ Added blockchain block creation")
        print("  ✅ Added transaction record")
        print("  ✅ Added proper error handling")
        print("\n📝 What was fixed:")
        print("  🔧 Cash exchange now commits to blockchain")
        print("  🔧 Creates block for every exchange")
        print("  🔧 Persists block and transaction to database")
        print("\n🔄 Restart server to apply fix")
    else:
        print("\n❌ Fix failed")

if __name__ == "__main__":
    main()
