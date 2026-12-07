#!/usr/bin/env python3
"""
Test the cash claim endpoint directly
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta
from flask import Flask
from extensions import db
from blockchain_models import User
from app import _BlockModel
from decimal import Decimal

def test_cash_claim_simulation():
    """Simulate what happens during a cash claim"""
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        try:
            # Get a test user
            user = User.query.first()
            if not user:
                print("❌ No users found in database")
                return
                
            print(f"✅ Testing with user: {user.username} (ID: {user.id})")
            
            # Constants
            CLAIM_COOLDOWN_LOCAL = timedelta(hours=24)
            GENERATION_INTERVAL_LOCAL = timedelta(days=3)
            now = datetime.utcnow()
            
            # Check eligibility (same logic as app.py)
            daily_claimed = (now - (user.last_daily_claim or datetime.min)) >= CLAIM_COOLDOWN_LOCAL
            gen_claimed = (now - (user.last_generation_time or datetime.min)) >= GENERATION_INTERVAL_LOCAL
            
            print(f"🎯 Daily claim eligible: {daily_claimed}")
            print(f"🎯 Generation eligible: {gen_claimed}")
            
            if not (daily_claimed or gen_claimed):
                print("⚠️ User not eligible for any claims")
                return
                
            print(f"💰 Current balances:")
            print(f"   McCC: {getattr(user, 'mccc_balance', 0)}")
            print(f"   Fuel: {getattr(user, 'fuel_balance', 0)}")
            print(f"   Gas: {getattr(user, 'gas_balance', 0)}")
            print(f"   PIA: {getattr(user, 'pinteraction_balance', 0)}")
            print(f"   TIA: {getattr(user, 'tinteraction_balance', 0)}")
            
            # Simulate the reward calculation (Iron tier)
            tier_name = "Iron"
            mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = 1.0, 1.0, 1.0, 1.0, 1.0
            
            DAILY_REWARDS_BASE = {
                "mccc_balance": Decimal("0.01"),
                "pinteraction_balance": Decimal("2"),
                "tinteraction_balance": Decimal("2"),
                "fuel_balance": Decimal("0.02"),
                "gas_balance": Decimal("0.0333"),
            }
            GEN_REWARDS_BASE = {
                "mccc_balance": Decimal("0.0431"),
                "pinteraction_balance": Decimal("4"),
                "tinteraction_balance": Decimal("6"),
                "fuel_balance": Decimal("0.03"),
                "gas_balance": Decimal("0.06"),
            }
            
            daily_rewards_calc = {
                "McCC": DAILY_REWARDS_BASE["mccc_balance"] * Decimal(str(mccc_mult)),
                "PIA": DAILY_REWARDS_BASE["pinteraction_balance"] * Decimal(str(pia_mult)),
                "TIA": DAILY_REWARDS_BASE["tinteraction_balance"] * Decimal(str(tia_mult)),
                "FUEL": DAILY_REWARDS_BASE["fuel_balance"] * Decimal(str(fuel_mult)),
                "GAS": DAILY_REWARDS_BASE["gas_balance"] * Decimal(str(gas_mult)),
            }
            
            gen_rewards_calc = {
                "McCC": GEN_REWARDS_BASE["mccc_balance"] * Decimal(str(mccc_mult)),
                "PIA": GEN_REWARDS_BASE["pinteraction_balance"] * Decimal(str(pia_mult)),
                "TIA": GEN_REWARDS_BASE["tinteraction_balance"] * Decimal(str(tia_mult)),
                "FUEL": GEN_REWARDS_BASE["fuel_balance"] * Decimal(str(fuel_mult)),
                "GAS": GEN_REWARDS_BASE["gas_balance"] * Decimal(str(gas_mult)),
            }
            
            print(f"\n🎁 Rewards to be applied:")
            if daily_claimed:
                print(f"   Daily McCC: {daily_rewards_calc['McCC']}")
                print(f"   Daily PIA: {daily_rewards_calc['PIA']}")
                print(f"   Daily TIA: {daily_rewards_calc['TIA']}")
                print(f"   Daily Fuel: {daily_rewards_calc['FUEL']}")
                print(f"   Daily Gas: {daily_rewards_calc['GAS']}")
            
            if gen_claimed:
                print(f"   Gen McCC: {gen_rewards_calc['McCC']}")
                print(f"   Gen PIA: {gen_rewards_calc['PIA']}")
                print(f"   Gen TIA: {gen_rewards_calc['TIA']}")
                print(f"   Gen Fuel: {gen_rewards_calc['FUEL']}")
                print(f"   Gen Gas: {gen_rewards_calc['GAS']}")
            
            # Check current block count
            block_count = _BlockModel.query.count()
            print(f"\n📊 Current block count: {block_count}")
            
            # Get latest block
            latest_block = _BlockModel.query.order_by(_BlockModel.timestamp.desc()).first()
            if latest_block:
                print(f"📊 Latest block: ID={latest_block.id}, type={latest_block.block_type}, timestamp={latest_block.timestamp}")
            else:
                print("📊 No blocks found")
                
            print(f"\n✅ Simulation complete - user should be eligible for claims!")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_cash_claim_simulation()
