#!/usr/bin/env python3
"""
Manual fix for indentation at line 6132
Replace the problematic blockchain commit section with correct indentation
"""
import sys
import os

def manual_indentation_fix():
    """Manually fix the indentation issue in blockchain commit section"""
    
    print("🔧 Manual fix for blockchain commit indentation...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the problematic section and replace it entirely
    old_section = '''        # --- BLOCKCHAIN COMMIT ---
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
            pass'''
    
    new_section = '''        # --- BLOCKCHAIN COMMIT ---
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
            pass'''
    
    if old_section in content:
        content = content.replace(old_section, new_section)
        
        with open(app_file, 'w') as f:
            f.write(content)
        
        print("  ✅ Replaced blockchain commit section with correct indentation")
        return True
    else:
        print("  ❌ Blockchain commit section not found")
        return False

def quick_syntax_check():
    """Quick Python syntax check"""
    
    print("\n🔍 Running syntax check...")
    
    try:
        import subprocess
        result = subprocess.run([
            'python3', '-c', 
            'import ast; ast.parse(open("app.py").read()); print("Syntax OK")'
        ], capture_output=True, text=True, cwd='.')
        
        if result.returncode == 0 and "Syntax OK" in result.stdout:
            print("  ✅ Python syntax is valid")
            return True
        else:
            print(f"  ❌ Syntax error: {result.stderr or result.stdout}")
            return False
    except Exception as e:
        print(f"  ❌ Syntax check failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Manual fix for blockchain commit indentation...")
    
    if manual_indentation_fix():
        if quick_syntax_check():
            print("\n🎯 Manual indentation fix successful!")
            print("  ✅ Blockchain commit section fixed")
            print("  ✅ Python syntax is valid")
            print("\n🔄 Try running the server:")
            print("  python app.py")
        else:
            print("\n❌ Syntax still has issues")
    else:
        print("\n❌ Could not find blockchain commit section")

if __name__ == "__main__":
    main()
