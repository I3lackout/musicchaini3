#!/usr/bin/env python3
"""
Fix genesis block aggregation - properly add resources to MusicChain balance
"""

import pymysql
import json
import sys
from datetime import datetime

def fix_genesis_aggregation():
    """Aggregate genesis resources to MusicChain balance properly"""
    
    print("🔧 Fixing Genesis Resource Aggregation")
    print("=" * 50)
    
    try:
        # Connect to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        
        print("✅ Connected to MySQL database")
        
        with connection.cursor() as cursor:
            # 1. Check current MusicChain balance
            cursor.execute("SELECT * FROM musicchain LIMIT 1")
            musicchain = cursor.fetchone()
            
            print(f"📋 Current MusicChain balance:")
            print(f"   McCC: {musicchain['musicchain_balance_mccc']}")
            print(f"   FUEL: {musicchain['musicchain_balance_fuel']}")
            print(f"   GAS: {musicchain['musicchain_balance_gas']}")
            print(f"   ITC: {musicchain['musicchain_balance_itc']}")
            
            # 2. Get genesis transactions
            cursor.execute("""
                SELECT * FROM transactions 
                WHERE block_id IN (
                    SELECT id FROM blocks WHERE `index` < 3
                ) AND tx_type LIKE 'genesis_%'
                ORDER BY tx_type
            """)
            genesis_txs = cursor.fetchall()
            
            print(f"\n📋 Found {len(genesis_txs)} genesis transactions:")
            
            # Calculate totals from genesis transactions
            totals = {
                'mccc': 0.0,
                'fuel': 0.0,
                'gas': 0.0,
                'itc': 0.0
            }
            
            for tx in genesis_txs:
                print(f"   {tx['tx_type']}: {tx['amount']}")
                
                if 'mccc' in tx['tx_type']:
                    totals['mccc'] += float(tx['amount'])
                elif 'fuel' in tx['tx_type']:
                    totals['fuel'] += float(tx['amount'])
                elif 'gas' in tx['tx_type']:
                    totals['gas'] += float(tx['amount'])
                elif 'itc' in tx['tx_type']:
                    totals['itc'] += float(tx['amount'])
            
            print(f"\n💰 Genesis totals calculated:")
            print(f"   McCC: {totals['mccc']}")
            print(f"   FUEL: {totals['fuel']}")
            print(f"   GAS: {totals['gas']}")
            print(f"   ITC: {totals['itc']}")
            
            # 3. Update MusicChain balance with genesis totals
            print(f"\n🔧 Updating MusicChain balance...")
            cursor.execute("""
                UPDATE musicchain SET
                    musicchain_balance_mccc = %s,
                    musicchain_balance_fuel = %s,
                    musicchain_balance_gas = %s,
                    musicchain_balance_itc = %s,
                    musicchain_generation_mccc = %s,
                    musicchain_generation_fuel = %s,
                    musicchain_generation_gas = %s,
                    musicchain_generation_itc = %s,
                    last_updated = NOW()
            """, (
                totals['mccc'],
                totals['fuel'], 
                totals['gas'],
                totals['itc'],
                totals['mccc'],
                totals['fuel'],
                totals['gas'],
                totals['itc']
            ))
            
            connection.commit()
            print("   ✅ MusicChain balance updated")
            
            # 4. Create MusicChainLog entries for genesis aggregation
            print(f"\n📝 Creating MusicChain log entries...")
            
            log_entries = [
                (None, None, totals['mccc'], 0.0, 0.0, totals['itc'], 'genesis_aggregation', 
                 'Genesis McCC aggregation to MusicChain balance'),
                (None, None, 0.0, totals['fuel'], 0.0, 0.0, 'genesis_aggregation',
                 'Genesis FUEL aggregation to MusicChain balance'),
                (None, None, 0.0, 0.0, totals['gas'], 0.0, 'genesis_aggregation',
                 'Genesis GAS aggregation to MusicChain balance'),
                (None, None, 0.0, 0.0, 0.0, totals['itc'], 'genesis_aggregation',
                 'Genesis ITC aggregation to MusicChain balance')
            ]
            
            for user_id, track_id, fuel_delta, gas_delta, mccc_delta, itc_delta, reason, message in log_entries:
                cursor.execute("""
                    INSERT INTO musicchain_log 
                    (user_id, track_id, fuel_delta, gas_delta, mccc_delta, itc_delta, reason, timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                """, (user_id, track_id, fuel_delta, gas_delta, mccc_delta, itc_delta, reason))
            
            connection.commit()
            print(f"   ✅ Created {len(log_entries)} MusicChain log entries")
            
            # 5. Verify final balance
            cursor.execute("SELECT * FROM musicchain LIMIT 1")
            final_balance = cursor.fetchone()
            
            print(f"\n🎉 Genesis aggregation completed!")
            print(f"💰 Final MusicChain balance:")
            print(f"   McCC: {final_balance['musicchain_balance_mccc']}")
            print(f"   FUEL: {final_balance['musicchain_balance_fuel']}")
            print(f"   GAS: {final_balance['musicchain_balance_gas']}")
            print(f"   ITC: {final_balance['musicchain_balance_itc']}")
            
            print(f"\n📊 Generation totals:")
            print(f"   McCC Generated: {final_balance['musicchain_generation_mccc']}")
            print(f"   FUEL Generated: {final_balance['musicchain_generation_fuel']}")
            print(f"   GAS Generated: {final_balance['musicchain_generation_gas']}")
            print(f"   ITC Generated: {final_balance['musicchain_generation_itc']}")
            
            # 6. Update block types to be properly recognized
            print(f"\n🔧 Updating block types for proper recognition...")
            cursor.execute("UPDATE blocks SET block_type = 'genesis' WHERE `index` = 0")
            cursor.execute("UPDATE blocks SET block_type = 'genesis' WHERE `index` = 1") 
            cursor.execute("UPDATE blocks SET block_type = 'genesis' WHERE `index` = 2")
            connection.commit()
            print("   ✅ Block types updated to 'genesis'")
            
            print(f"\n🚀 MusicChain is now properly initialized!")
            print(f"🌐 Refresh the blockchain page to see updated balances!")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_genesis_aggregation()
