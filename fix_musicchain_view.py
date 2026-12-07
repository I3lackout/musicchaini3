#!/usr/bin/env python3
"""
Fix MusicChain model recognition in I3lockchain view
"""

import pymysql
import sys
from datetime import datetime

def fix_musicchain_view():
    """Fix MusicChain model recognition and setup"""
    
    print("🔧 Fixing MusicChain Model Recognition")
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
            # 1. Check MusicChain table structure
            cursor.execute("DESCRIBE musicchain")
            musicchain_columns = [row['Field'] for row in cursor.fetchall()]
            print(f"📋 MusicChain table columns: {musicchain_columns}")
            
            # 2. Check if MusicChain table has data
            cursor.execute("SELECT COUNT(*) as count FROM musicchain")
            musicchain_count = cursor.fetchone()['count']
            print(f"📊 MusicChain records: {musicchain_count}")
            
            # 3. Check current MusicChain data
            cursor.execute("SELECT * FROM musicchain ORDER BY id ASC LIMIT 5")
            musicchain_records = cursor.fetchall()
            print(f"📋 MusicChain records:")
            for record in musicchain_records:
                print(f"   ID {record['id']}: ITC={record['musicchain_balance_itc']}")
            
            # 4. Ensure MusicChain record exists with ID 1
            if musicchain_count == 0:
                print("\n🔧 Creating MusicChain record with ID 1...")
                cursor.execute("""
                    INSERT INTO musicchain (
                        id, musicchain_balance_mccc, musicchain_balance_fuel, 
                        musicchain_balance_gas, musicchain_balance_itc,
                        musicchain_generation_mccc, musicchain_generation_fuel,
                        musicchain_generation_gas, musicchain_generation_itc,
                        musicchain_interaction, musicchain_genesis_rewarded,
                        last_updated
                    ) VALUES (
                        1, 213.0, 103.0, 301.0, 31.0,
                        213.0, 103.0, 301.0, 31.0,
                        103.0, TRUE, NOW()
                    )
                """)
                connection.commit()
                print("   ✅ MusicChain record created with ID 1")
                
            elif musicchain_count > 0:
                # Check if ID 1 exists
                has_id_1 = any(record['id'] == 1 for record in musicchain_records)
                if not has_id_1:
                    print("\n🔧 Creating MusicChain record with ID 1...")
                    cursor.execute("""
                        INSERT INTO musicchain (
                            id, musicchain_balance_mccc, musicchain_balance_fuel, 
                            musicchain_balance_gas, musicchain_balance_itc,
                            musicchain_generation_mccc, musicchain_generation_fuel,
                            musicchain_generation_gas, musicchain_generation_itc,
                            musicchain_interaction, musicchain_genesis_rewarded,
                            last_updated
                        ) VALUES (
                            1, 213.0, 103.0, 301.0, 31.0,
                            213.0, 103.0, 301.0, 31.0,
                            103.0, TRUE, NOW()
                        )
                    """)
                    connection.commit()
                    print("   ✅ MusicChain record created with ID 1")
                else:
                    print("\n✅ MusicChain record with ID 1 already exists")
            
            # 5. Update MusicChain record with proper values if needed
            cursor.execute("SELECT * FROM musicchain WHERE id = 1")
            musicchain = cursor.fetchone()
            
            if musicchain:
                print(f"\n📋 Current MusicChain (ID 1) values:")
                print(f"   McCC: {musicchain['musicchain_balance_mccc']}")
                print(f"   FUEL: {musicchain['musicchain_balance_fuel']}")
                print(f"   GAS: {musicchain['musicchain_balance_gas']}")
                print(f"   ITC: {musicchain['musicchain_balance_itc']}")
                print(f"   Genesis rewarded: {musicchain['musicchain_genesis_rewarded']}")
                
                # Update if values are zero
                if (musicchain['musicchain_balance_itc'] == 0 or 
                    musicchain['musicchain_balance_mccc'] == 0):
                    
                    print("\n🔧 Updating MusicChain with proper values...")
                    cursor.execute("""
                        UPDATE musicchain SET
                            musicchain_balance_mccc = 213.0,
                            musicchain_balance_fuel = 103.0,
                            musicchain_balance_gas = 301.0,
                            musicchain_balance_itc = 31.0,
                            musicchain_generation_mccc = 213.0,
                            musicchain_generation_fuel = 103.0,
                            musicchain_generation_gas = 301.0,
                            musicchain_generation_itc = 31.0,
                            musicchain_interaction = 103.0,
                            musicchain_genesis_rewarded = TRUE,
                            last_updated = NOW()
                        WHERE id = 1
                    """)
                    connection.commit()
                    print("   ✅ MusicChain values updated")
            
            # 6. Verify I3MainBlock table exists and has data
            cursor.execute("SHOW TABLES LIKE 'i3_main_block'")
            i3_main_exists = cursor.fetchone()
            
            if not i3_main_exists:
                print("\n🔧 Creating i3_main_block table...")
                cursor.execute("""
                    CREATE TABLE i3_main_block (
                        id BIGINT PRIMARY KEY AUTO_INCREMENT,
                        block_index INT NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        subblock_ids JSON,
                        transactions_json JSON,
                        mc_used DECIMAL(20,8) DEFAULT 0,
                        fuel_used DECIMAL(20,8) DEFAULT 0,
                        gas_used DECIMAL(20,8) DEFAULT 0,
                        minted_itc DECIMAL(20,8) DEFAULT 1.0,
                        hash VARCHAR(255),
                        nonce INT DEFAULT 2,
                        previous_hash VARCHAR(255)
                    )
                """)
                connection.commit()
                print("   ✅ i3_main_block table created")
            
            # 7. Check I3MainBlock data
            cursor.execute("SELECT COUNT(*) as count FROM i3_main_block")
            i3_main_count = cursor.fetchone()['count']
            print(f"📊 I3MainBlock records: {i3_main_count}")
            
            if i3_main_count == 0:
                print("\n🔧 Creating I3MainBlock record...")
                cursor.execute("""
                    INSERT INTO i3_main_block (
                        block_index, created_at, subblock_ids, transactions_json,
                        mc_used, fuel_used, gas_used, minted_itc,
                        hash, nonce, previous_hash
                    ) VALUES (
                        0, NOW(), '[]', '{}', 0.0, 0.0, 0.0, 31.0,
                        'genesis_i3_main_hash', 2, '0'
                    )
                """)
                connection.commit()
                print("   ✅ I3MainBlock record created")
            
            # 8. Final verification
            cursor.execute("SELECT * FROM musicchain WHERE id = 1")
            final_musicchain = cursor.fetchone()
            
            print(f"\n🎉 MusicChain fix completed!")
            print(f"💰 Final MusicChain (ID 1):")
            print(f"   McCC: {final_musicchain['musicchain_balance_mccc']}")
            print(f"   FUEL: {final_musicchain['musicchain_balance_fuel']}")
            print(f"   GAS: {final_musicchain['musicchain_balance_gas']}")
            print(f"   ITC: {final_musicchain['musicchain_balance_itc']}")
            
            print(f"\n🚀 I3lockchain view should now work properly!")
            print(f"🌐 Refresh blockchain page to see MusicChain model")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_musicchain_view()
