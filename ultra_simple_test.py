#!/usr/bin/env python3
"""
🎵 Ultra Simple MusicChain Gold Upload Blocks Test
Create ActionBlocks using the model constructor properly
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import ActionBlock, User
from datetime import datetime, timezone
import json

def create_ultra_simple_blocks():
    """Create ActionBlocks using the model properly"""
    print("🎵 Creating Ultra Simple ActionBlocks...")
    print("=" * 50)
    
    with app.app_context():
        # Get test user
        user = User.query.first()
        if not user:
            print("❌ No users found!")
            return
        
        print(f"👤 Using user: {user.username} (ID: {user.id})")
        
        try:
            # Test 1: Gold Upload Block
            print("\n🟨 Creating Gold Upload Block...")
            
            gold_block = ActionBlock(
                action_type='UPLOAD_TRACK',
                actor_user_id=user.id,
                payload={
                    'track_id': 1001,
                    'track_title': 'Test Gold Track',
                    'cost_breakdown': {
                        'pia_paid': 3.0,
                        'tia_paid': 3.0,
                        'fuel_consumed': 0.5,
                        'gas_received': 2.25,
                        'tier': 'Iron'
                    },
                    'resource_deltas': {
                        'pinteraction': -3.0,
                        'tinteraction': -3.0,
                        'fuel': -0.5,
                        'gas': 2.25
                    },
                    'effects': {
                        'track_minted': True,
                        'chain_entry_created': True,
                        'tier_applied': 'Iron'
                    },
                    'total_cost': 6.5,
                    'economic_event': True
                }
            )
            
            # Set additional properties
            gold_block.chain_effects_json = {
                'effects': [
                    {
                        'type': 'RESOURCE_CONSUMPTION',
                        'details': {
                            'user_id': user.id,
                            'total_consumed': 6.5,
                            'total_produced': 2.25
                        }
                    },
                    {
                        'type': 'TRACK_MINTED',
                        'details': {
                            'track_id': 1001,
                            'track_title': 'Test Gold Track',
                            'permanent': True
                        }
                    }
                ]
            }
            gold_block.color = '#f39c12'  # Gold color
            gold_block.is_irreversible = True
            gold_block.ip_address = '127.0.0.1'
            gold_block.user_agent = 'Test Script'
            
            # Manually set block hash and number to avoid _get_previous_hash call
            gold_block.block_hash = f'gold_hash_{datetime.now().timestamp()}'
            gold_block.block_number = 1
            
            db.session.add(gold_block)
            db.session.commit()
            print(f"✅ Gold Upload Block Created: #{gold_block.id}")
            
            # Test 2: Blue Cancellation Block
            print("\n🔵 Creating Trading Cancellation Block...")
            
            blue_block = ActionBlock(
                action_type='CANCEL_TRADING_OFFER',
                actor_user_id=user.id,
                payload={
                    'offer_id': 5001,
                    'offer_details': {
                        'resource_from': 'pinteraction',
                        'amount_from': 10.0,
                        'resource_to': 'mccc',
                        'amount_to': 5.0
                    },
                    'refund_amounts': {'pinteraction': 9.8},
                    'fee_burned': {'pinteraction': 0.2},
                    'total_refunded': 9.8,
                    'total_fees_burned': 0.2
                }
            )
            
            blue_block.chain_effects_json = {
                'effects': [
                    {
                        'type': 'TOKENS_REFUNDED',
                        'details': {
                            'user_id': user.id,
                            'refund_amounts': {'pinteraction': 9.8},
                            'total_refunded': 9.8
                        }
                    },
                    {
                        'type': 'FEES_BURNED',
                        'details': {
                            'burned_to_chain': True,
                            'fee_amounts': {'pinteraction': 0.2},
                            'total_burned': 0.2
                        }
                    }
                ]
            }
            blue_block.color = '#3498db'  # Blue color
            blue_block.is_irreversible = True
            blue_block.ip_address = '127.0.0.1'
            blue_block.user_agent = 'Test Script'
            blue_block.block_hash = f'blue_hash_{datetime.now().timestamp()}'
            blue_block.block_number = 2
            blue_block.prev_hash = gold_block.block_hash
            
            db.session.add(blue_block)
            db.session.commit()
            print(f"✅ Trading Cancellation Block Created: #{blue_block.id}")
            
            # Test 3: Purple Governance Block
            print("\n🟣 Creating Governance Block...")
            
            purple_block = ActionBlock(
                action_type='STAKE_ITC',
                actor_user_id=user.id,
                payload={
                    'itc_amount': 100.0,
                    'stake_duration': 30,
                    'reward_rate': 0.05,
                    'governance_event': True
                }
            )
            
            purple_block.chain_effects_json = {
                'effects': [
                    {
                        'type': 'ITC_STAKED',
                        'details': {
                            'user_id': user.id,
                            'itc_amount': 100.0,
                            'stake_duration': 30
                        }
                    }
                ]
            }
            purple_block.color = '#9b59b6'  # Purple color
            purple_block.is_irreversible = True
            purple_block.ip_address = '127.0.0.1'
            purple_block.user_agent = 'Test Script'
            purple_block.block_hash = f'purple_hash_{datetime.now().timestamp()}'
            purple_block.block_number = 3
            purple_block.prev_hash = blue_block.block_hash
            
            db.session.add(purple_block)
            db.session.commit()
            print(f"✅ Governance Block Created: #{purple_block.id}")
            
            print("🎉 All ActionBlocks created successfully!")
            
        except Exception as e:
            print(f"❌ Error creating blocks: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return

def show_created_blocks():
    """Display created ActionBlocks"""
    print("\n📊 Created ActionBlocks:")
    print("=" * 50)
    
    with app.app_context():
        try:
            blocks = ActionBlock.query.order_by(ActionBlock.created_at.desc()).limit(10).all()
            
            for block in blocks:
                # Color emoji based on block color
                color_emoji = "🟨" if block.color == '#f39c12' else "🔵" if block.color == '#3498db' else "🟣" if block.color == '#9b59b6' else "⚪"
                
                print(f"\n{color_emoji} Block #{block.id}")
                print(f"   Type: {block.action_type}")
                print(f"   Color: {block.color}")
                print(f"   Actor: User #{block.actor_user_id}")
                print(f"   Created: {block.created_at}")
                print(f"   Block Number: {block.block_number}")
                print(f"   Block Hash: {block.block_hash}")
                print(f"   Previous Hash: {block.prev_hash}")
                
                # Parse payload JSON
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
                    if 'itc_amount' in payload:
                        print(f"   ITC Staked: {payload['itc_amount']}")
                
                # Parse effects JSON
                if block.chain_effects_json and hasattr(block.chain_effects_json, 'effects'):
                    effects = block.chain_effects_json.effects
                    if effects:
                        print(f"   Effects: {len(effects)} chain effects")
                        
        except Exception as e:
            print(f"❌ Error querying blocks: {e}")
            import traceback
            traceback.print_exc()

def main():
    print("🎵 MusicChain Ultra Simple ActionBlock Test")
    print("=" * 60)
    
    try:
        create_ultra_simple_blocks()
        show_created_blocks()
        
        print("\n🎉 Test Complete!")
        print("🔗 Check the I3lockchain view to see your beautiful blocks!")
        print("📱 Visit: http://localhost:5000/I3lockchain-view")
        print("\n🎨 You should see:")
        print("   🟨 Gold Upload Blocks with cost breakdowns")
        print("   🔵 Blue Action Blocks for cancellations") 
        print("   🟣 Purple Governance Blocks for ITC staking")
        print("\n✨ The gold upload blocks show:")
        print("   - Exact PIA/TIA costs for uploads")
        print("   - Fuel→Gas swap amounts")
        print("   - Resource conservation tracking")
        print("   - Chain effects and audit trails")
        print("   - Economic transparency on blockchain!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
