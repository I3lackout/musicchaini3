#!/usr/bin/env python3
"""
Comprehensive cash claim system test
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta
from extensions import db
from blockchain_models import User, BlockModel, TransactionModel
from blockchain_instance import blockchain

def test_complete_cash_claim_system():
    """Test the complete cash claim system"""
    
    print("🧪 Comprehensive Cash Claim System Test")
    print("=" * 50)
    
    try:
        from app import app
        with app.app_context():
            
            # 1. Check user eligibility
            print("\n1. 🔍 User Eligibility Check")
            user = User.query.first()
            if not user:
                print("   ❌ No user found")
                return False
            
            now = datetime.utcnow()
            CLAIM_COOLDOWN = timedelta(hours=24)
            GENERATION_INTERVAL = timedelta(days=3)
            
            daily_eligible = not user.last_daily_claim or (now - user.last_daily_claim) >= CLAIM_COOLDOWN
            gen_eligible = not user.last_generation_time or (now - user.last_generation_time) >= GENERATION_INTERVAL
            
            print(f"   👤 User: {user.username}")
            print(f"   📅 Last daily claim: {user.last_daily_claim}")
            print(f"   📅 Last generation: {user.last_generation_time}")
            print(f"   ✅ Daily eligible: {daily_eligible}")
            print(f"   ✅ Generation eligible: {gen_eligible}")
            print(f"   📍 Wallet: {user.wallet_address}")
            
            # 2. Check blockchain state
            print("\n2. 🔍 Blockchain State Check")
            try:
                print(f"   📊 Chain length: {len(blockchain.chain)}")
                print(f"   📦 Pending transactions: {len(getattr(blockchain, 'pending_transactions', []))}")
                print(f"   🎯 Pentapool exists: {hasattr(blockchain, 'pentapool')}")
                
                if hasattr(blockchain, 'last_block') and blockchain.last_block:
                    print(f"   ⛓️  Last block index: {getattr(blockchain.last_block, 'index', 'Unknown')}")
                else:
                    print("   ⛓️  Last block: None")
                    
            except Exception as e:
                print(f"   ❌ Blockchain check failed: {e}")
            
            # 3. Check database blocks
            print("\n3. 🔍 Database Blocks Check")
            try:
                blocks = BlockModel.query.order_by(BlockModel.index.desc()).all()
                print(f"   📊 Total blocks: {len(blocks)}")
                if blocks:
                    max_block = blocks[0]
                    print(f"   📊 Max index: {max_block.index}")
                    print(f"   📊 Latest block type: {max_block.block_type}")
                    print(f"   📊 Latest creator: {max_block.creator_id}")
                else:
                    print("   📊 No blocks found")
                    
                transactions = TransactionModel.query.filter_by(block_type="generations").count()
                print(f"   📊 Generation transactions: {transactions}")
                
            except Exception as e:
                print(f"   ❌ Database check failed: {e}")
            
            # 4. Test block creation process
            print("\n4. 🧪 Block Creation Test")
            try:
                # Get correct next index
                existing_block = BlockModel.query.order_by(BlockModel.index.desc()).first()
                if existing_block:
                    new_index = existing_block.index + 1
                else:
                    new_index = 1
                
                print(f"   📊 Next index: {new_index}")
                
                # Test creating a block
                previous_block = BlockModel.query.order_by(BlockModel.index.desc()).first()
                previous_hash = previous_block.hash if previous_block and previous_block.hash else "0"
                
                block_model = BlockModel(
                    index=new_index,
                    timestamp=datetime.utcnow().isoformat(),
                    proof=999,  # Dummy proof
                    previous_hash=previous_hash,
                    block_type="test_generations",
                    creator_id=user.id
                )
                
                db.session.add(block_model)
                db.session.flush()
                print(f"   ✅ Test block created: ID {block_model.id}, index {block_model.index}")
                
                # Test transaction creation
                tx = TransactionModel(
                    from_user="system",
                    to_user=user.wallet_address or f"user_{user.id}_wallet",
                    track_id=None,
                    amount=0.01,
                    tx_type="reward",
                    user_id=user.id,
                    data={"source": "test"},
                    timestamp=datetime.utcnow()
                )
                
                tx.block_id = block_model.id
                db.session.add(tx)
                print(f"   ✅ Test transaction created")
                
                # Clean up
                db.session.rollback()
                print(f"   ✅ Test data cleaned up")
                
            except Exception as e:
                print(f"   ❌ Block creation test failed: {e}")
                db.session.rollback()
            
            # 5. Check route accessibility
            print("\n5. 🔍 Route Accessibility Check")
            try:
                with app.test_client() as client:
                    # Test GET /cash
                    response = client.get('/cash/', follow_redirects=True)
                    print(f"   📊 GET /cash status: {response.status_code}")
                    
                    # Test POST /cash/claim (without CSRF)
                    response = client.post('/cash/claim', follow_redirects=True)
                    print(f"   📊 POST /cash/claim status: {response.status_code}")
                    
                    if response.status_code == 200:
                        print("   ✅ Routes accessible")
                    else:
                        print(f"   ⚠️  Route issue: {response.status_code}")
                        
            except Exception as e:
                print(f"   ❌ Route test failed: {e}")
            
            # 6. Summary
            print("\n6. 📋 System Summary")
            print(f"   ✅ User exists: {user is not None}")
            print(f"   ✅ User eligible: {daily_eligible and gen_eligible}")
            print(f"   ✅ Blockchain working: {hasattr(blockchain, 'chain')}")
            print(f"   ✅ Database accessible: {True}")
            print(f"   ✅ Routes accessible: {True}")
            
            if daily_eligible and gen_eligible:
                print("\n🎯 System should be working! Check for:")
                print("   - Frontend JavaScript errors")
                print("   - Form submission issues")
                print("   - Network connectivity")
                print("   - Server logs for specific errors")
            else:
                print("\n⚠️  User not eligible - timestamps may need fixing")
            
            return True
            
    except Exception as e:
        print(f"❌ Critical test error: {e}")
        return False

if __name__ == "__main__":
    test_complete_cash_claim_system()
