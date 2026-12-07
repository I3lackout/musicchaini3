#!/usr/bin/env python3
"""
🎵 MusicChain Gold Upload Blocks - Test Script
Creates test ActionBlocks to demonstrate the gold upload system
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, User
from blockchain_models import ActionBlock
from action_block_factory import create_track_upload, create_trading_offer_cancellation, ActionBlockFactory
from datetime import datetime

def create_test_upload_blocks():
    """Create test gold upload blocks"""
    print("🎵 Creating Test Gold Upload Blocks...")
    print("=" * 50)
    
    with app.app_context():
        # Get test user
        user = User.query.first()
        if not user:
            print("❌ No users found!")
            return
        
        print(f"👤 Using user: {user.username} (ID: {user.id})")
        print(f"💰 Current balances: PIA={user.pinteraction_balance}, TIA={user.tinteraction_balance}")
        
        # Test 1: Iron Tier Upload
        print("\n🟨 Creating Iron Tier Upload Block...")
        iron_cost_breakdown = {
            'pia_paid': 3.0,
            'tia_paid': 3.0,
            'fuel_consumed': 0.5,
            'gas_received': 2.25,
            'chain_fee': 0.0,
            'tier': 'Iron'
        }
        
        iron_resource_deltas = {
            'pinteraction': -3.0,
            'tinteraction': -3.0,
            'fuel': -0.5,
            'gas': 2.25
        }
        
        iron_effects = {
            'track_minted': True,
            'track_id': 1001,
            'track_title': 'Test Iron Track',
            'track_type': 'audio',
            'chain_entry_created': True,
            'genesis_stats_snapshot': True,
            'tier_applied': 'Iron'
        }
        
        action_block_iron = create_track_upload(
            user_id=user.id,
            track_id=1001,
            track_title='Test Iron Track',
            cost_breakdown=iron_cost_breakdown,
            resource_deltas=iron_resource_deltas,
            effects=iron_effects,
            confirmation_data='test_upload_iron_1001'
        )
        
        success, committed_block, error = ActionBlockFactory.commit_action_block(action_block_iron)
        if success:
            print(f"✅ Iron Upload Block Created: #{committed_block.id}")
        else:
            print(f"❌ Error creating Iron block: {error}")
        
        # Test 2: Gold Tier Upload
        print("\n🟨 Creating Gold Tier Upload Block...")
        gold_cost_breakdown = {
            'pia_paid': 6.0,
            'tia_paid': 6.0,
            'fuel_consumed': 1.4,
            'gas_received': 6.30,
            'chain_fee': 0.0,
            'tier': 'Gold'
        }
        
        gold_resource_deltas = {
            'pinteraction': -6.0,
            'tinteraction': -6.0,
            'fuel': -1.4,
            'gas': 6.30
        }
        
        gold_effects = {
            'track_minted': True,
            'track_id': 1002,
            'track_title': 'Test Gold Track',
            'track_type': 'audio',
            'chain_entry_created': True,
            'genesis_stats_snapshot': True,
            'tier_applied': 'Gold'
        }
        
        action_block_gold = create_track_upload(
            user_id=user.id,
            track_id=1002,
            track_title='Test Gold Track',
            cost_breakdown=gold_cost_breakdown,
            resource_deltas=gold_resource_deltas,
            effects=gold_effects,
            confirmation_data='test_upload_gold_1002'
        )
        
        success, committed_block, error = ActionBlockFactory.commit_action_block(action_block_gold)
        if success:
            print(f"✅ Gold Upload Block Created: #{committed_block.id}")
        else:
            print(f"❌ Error creating Gold block: {error}")
        
        # Test 3: Trading Offer Cancellation
        print("\n🔵 Creating Trading Offer Cancellation Block...")
        offer_details = {
            'resource_from': 'pinteraction',
            'amount_from': 10.0,
            'resource_to': 'mccc',
            'amount_to': 5.0,
            'created_at': datetime.utcnow().isoformat(),
            'user_from_id': user.id
        }
        
        refund_amounts = {'pinteraction': 9.8}  # 98% refund
        fee_burned = {'pinteraction': 0.2}     # 2% fee
        
        action_block_cancel = create_trading_offer_cancellation(
            user_id=user.id,
            offer_id=5001,
            offer_details=offer_details,
            refund_amounts=refund_amounts,
            fee_burned=fee_burned,
            confirmation_text='CANCEL_OFFER_5001'
        )
        
        success, committed_block, error = ActionBlockFactory.commit_action_block(action_block_cancel)
        if success:
            print(f"✅ Trading Cancellation Block Created: #{committed_block.id}")
        else:
            print(f"❌ Error creating cancellation block: {error}")

def show_created_blocks():
    """Display created ActionBlocks"""
    print("\n📊 Created ActionBlocks:")
    print("=" * 50)
    
    with app.app_context():
        blocks = ActionBlock.query.order_by(ActionBlock.created_at.desc()).limit(10).all()
        
        for block in blocks:
            print(f"\n🧱 Block #{block.id}")
            print(f"   Type: {block.action_type}")
            print(f"   Color: {block.color}")
            print(f"   Actor: User #{block.actor_user_id}")
            print(f"   Created: {block.created_at}")
            
            if block.payload_json:
                payload = block.payload_json
                if 'track_title' in payload:
                    print(f"   Track: {payload['track_title']}")
                if 'cost_breakdown' in payload:
                    costs = payload['cost_breakdown']
                    print(f"   Costs: PIA={costs.get('pia_paid', 0)}, TIA={costs.get('tia_paid', 0)}")
                    print(f"   Fuel→Gas: {costs.get('fuel_consumed', 0)}→{costs.get('gas_received', 0)}")
                if 'offer_id' in payload:
                    print(f"   Offer: #{payload['offer_id']} (Cancelled)")
            
            if block.chain_effects_json and block.chain_effects_json.effects:
                print(f"   Effects: {len(block.chain_effects_json.effects)} chain effects")

def main():
    print("🎵 MusicChain Gold Upload Blocks - Test Script")
    print("=" * 60)
    
    try:
        create_test_upload_blocks()
        show_created_blocks()
        
        print("\n🎉 Test Complete!")
        print("🔗 Check the I3lockchain view to see your gold blocks!")
        print("📱 Visit: http://localhost:5000/I3lockchain-view")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
