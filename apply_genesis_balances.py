#!/usr/bin/env python3
"""
Apply Genesis Block Balances to MusicChain Table
- Updates MusicChain table with genesis costs & rewards
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import MusicChain

def apply_genesis_balances():
    """Apply genesis block costs and rewards to MusicChain table"""
    with app.app_context():
        print("=" * 60)
        print("APPLYING GENESIS BALANCES TO MUSICCHAIN TABLE")
        print("=" * 60)
        
        # Get or create MusicChain record
        musicchain = MusicChain.query.first()
        if not musicchain:
            musicchain = MusicChain()
            db.session.add(musicchain)
            db.session.commit()
            print("✅ Created new MusicChain record")
        
        print("\nCurrent MusicChain balances:")
        print(f"  ITC: {musicchain.musicchain_balance_itc or 0}")
        print(f"  Fuel: {musicchain.musicchain_balance_fuel or 0}")
        print(f"  Gas: {musicchain.musicchain_balance_gas or 0}")
        print(f"  MCCC: {musicchain.musicchain_balance_mccc or 0}")
        
        # Genesis block totals from tx_blockchain.create_genesis_blocks()
        # Block #0 (genesis): rewards 31.0, 213.0; costs 103.0, 301.0
        # Block #1 (genesis pentablock): fuel 31.0, gas 93.0, mccc 52.0
        # Block #2 (genesis itcblock): rewards 31.0, 161.0
        
        genesis_itc_rewards = 31.0 + 213.0 + 31.0 + 161.0  # 436.0
        genesis_itc_costs = 103.0 + 301.0  # 404.0
        genesis_itc_net = genesis_itc_rewards - genesis_itc_costs  # 32.0
        
        genesis_fuel = 31.0  # from pentablock
        genesis_gas = 93.0   # from pentablock
        genesis_mccc = 52.0  # from pentablock
        
        print("\n" + "=" * 60)
        print("Genesis Block Totals:")
        print("=" * 60)
        print(f"  ITC Rewards: {genesis_itc_rewards}")
        print(f"  ITC Costs: {genesis_itc_costs}")
        print(f"  ITC Net: {genesis_itc_net}")
        print(f"  Fuel: {genesis_fuel}")
        print(f"  Gas: {genesis_gas}")
        print(f"  MCCC: {genesis_mccc}")
        
        # Update MusicChain balances
        print("\nUpdating MusicChain balances...")
        musicchain.musicchain_balance_itc = genesis_itc_net
        musicchain.musicchain_balance_fuel = genesis_fuel
        musicchain.musicchain_balance_gas = genesis_gas
        musicchain.musicchain_balance_mccc = genesis_mccc
        
        db.session.add(musicchain)
        db.session.commit()
        
        print("\n" + "=" * 60)
        print("Updated MusicChain balances:")
        print("=" * 60)
        print(f"  ITC: {musicchain.musicchain_balance_itc}")
        print(f"  Fuel: {musicchain.musicchain_balance_fuel}")
        print(f"  Gas: {musicchain.musicchain_balance_gas}")
        print(f"  MCCC: {musicchain.musicchain_balance_mccc}")
        
        print("\n✅ Genesis balances applied successfully!")

if __name__ == "__main__":
    apply_genesis_balances()
