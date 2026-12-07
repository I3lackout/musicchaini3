#!/usr/bin/env python3
"""
Add blockchain commitment to cash claim route
Implement individual blockchain blocks for cash claims
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def add_blockchain_to_cash_claim():
    """Add blockchain block creation to cash claim route"""
    
    print("🔧 Adding blockchain commitment to cash claim...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the cash claim function
    claim_start = content.find('def cash_claim():')
    if claim_start == -1:
        print("❌ Cash claim function not found")
        return False
    
    # Find where to insert blockchain commit (before the final return)
    # Look for the success response
    success_response_start = content.find('return jsonify({', claim_start)
    if success_response_start == -1:
        print("❌ Success response not found")
        return False
    
    # Create blockchain commit code for cash claim
    blockchain_commit_code = '''
        
        # --- BLOCKCHAIN COMMIT FOR CASH CLAIM ---
        try:
            blockchain = current_app.blockchain
            last_block = blockchain.get_last_block()
            
            # Create blockchain block for cash claim
            block_data = {
                "user_id": user.id,
                "block_type": "cash_claim",
                "timestamp": datetime.utcnow().isoformat(),
                "claim_data": {
                    "claim_type": "daily" if daily_can_claim else "generation",
                    "rewards": {
                        "mccc": float(mccc_reward),
                        "fuel": float(fuel_reward), 
                        "gas": float(gas_reward),
                        "tia": float(tia_reward),
                        "pia": float(pia_reward)
                    }
                }
            }
            
            new_block = BlockchainBlock(
                index=last_block.index + 1,
                timestamp=datetime.utcnow(),
                transactions=[],
                previous_hash=BlockchainBlock.compute_hash(last_block),
                proof=blockchain.proof_of_work(last_block.proof),
                block_type="cash_claim",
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
            
            # Create transaction record for cash claim
            transaction_model = TransactionModel(
                from_user=0,  # System
                to_user=user.id,
                track_id=0,
                amount=float(mccc_reward + fuel_reward + gas_reward),
                tx_type="cash_claim_reward",
                timestamp=datetime.utcnow(),
                block_id=block_model.id
            )
            db.session.add(transaction_model)
            
            app.logger.info(f"✅ Cash claim blockchain block created: {new_index}")
            
        except Exception as e:
            app.logger.error(f"❌ Cash claim blockchain commit failed: {e}")
            db.session.rollback()
            # Don't fail the claim, just log the error
            pass'''
    
    # Insert blockchain commit code before the success response
    new_content = content[:success_response_start] + blockchain_commit_code + content[success_response_start:]
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(new_content)
    
    print("✅ Blockchain commit added to cash claim")
    return True

def main():
    """Main fix function"""
    
    print("🚀 Adding blockchain commitment to cash claim...")
    
    if add_blockchain_to_cash_claim():
        print("\n🎯 Cash Claim Blockchain Fix Applied!")
        print("  ✅ Added blockchain block creation")
        print("  ✅ Added transaction record")
        print("  ✅ Added proper error handling")
        print("  ✅ Maintains existing MusicChainLog")
        print("\n📝 What was fixed:")
        print("  🔧 Cash claim now commits to blockchain")
        print("  🔧 Creates individual blocks for each claim")
        print("  🔧 Persists block and transaction to database")
        print("  🔧 Mobile app will see claim transactions")
        print("\n🔄 Restart server to apply fix")
    else:
        print("\n❌ Fix failed")

if __name__ == "__main__":
    main()
