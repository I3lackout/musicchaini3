"""
Fix blocks #3 and #5's previous_hash to point to correct previous blocks
- Block #3 should point to block #2's hash
- Block #5 should point to block #4's hash
"""
import pymysql

# Remote database configuration
REMOTE_HOST = "localhost"
REMOTE_USER = "MusicChainiThreeUser"
REMOTE_PASSWORD = "TestZ123"
REMOTE_DB = "MusicChainDatabase"

def get_remote_connection():
    """Create a connection to the remote MySQL database"""
    try:
        connection = pymysql.connect(
            host=REMOTE_HOST,
            user=REMOTE_USER,
            password=REMOTE_PASSWORD,
            database=REMOTE_DB,
            cursorclass=pymysql.cursors.DictCursor
        )
        print(f"✅ Connected to remote database: {REMOTE_HOST}/{REMOTE_DB}")
        return connection
    except Exception as e:
        print(f"❌ Error connecting to remote database: {e}")
        return None

def fix_blocks_3_5_previous_hash():
    """Fix blocks #3 and #5's previous_hash"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get blocks 2, 3, 4, 5
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` IN (2, 3, 4, 5)
                ORDER BY `index`
            """)
            blocks = cursor.fetchall()
            
            print("\n=== Current Block Chain ===")
            for block in blocks:
                print(f"Block #{block['index']} ({block['block_type']}):")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                print()
            
            if len(blocks) < 4:
                print("❌ Not enough blocks found")
                return False
            
            block_2 = blocks[0]
            block_3 = blocks[1]
            block_4 = blocks[2]
            block_5 = blocks[3]
            
            # Fix block #3's previous_hash to point to block #2
            if block_3['previous_hash'] == '0' or block_3['previous_hash'] is None:
                print(f"❌ Block #3 has invalid previous_hash: {block_3['previous_hash']}")
                print(f"   Should point to block #2's hash: {block_2['hash']}")
                print()
                
                print("🔧 Fixing block #3's previous_hash to point to block #2's hash...")
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE `index` = %s
                """, (block_2['hash'], block_3['index']))
                connection.commit()
                
                # Verify the fix
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` = 3
                """)
                block_3_fixed = cursor.fetchone()
                
                print(f"✅ Block #3 fixed:")
                print(f"   Previous Hash: {block_3_fixed['previous_hash']}")
                print(f"   Expected: {block_2['hash']}")
                print(f"   Match: {'✓' if block_3_fixed['previous_hash'] == block_2['hash'] else '✗'}")
                print()
            else:
                print(f"✅ Block #3 already has correct previous_hash: {block_3['previous_hash']}")
                print()
            
            # Fix block #4's previous_hash to point to block #3
            if block_4['previous_hash'] == '0' or block_4['previous_hash'] is None:
                print(f"❌ Block #4 has invalid previous_hash: {block_4['previous_hash']}")
                print(f"   Should point to block #3's hash: {block_3['hash']}")
                print()
                
                print("🔧 Fixing block #4's previous_hash to point to block #3's hash...")
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE `index` = %s
                """, (block_3['hash'], block_4['index']))
                connection.commit()
                
                # Verify the fix
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` = 4
                """)
                block_4_fixed = cursor.fetchone()
                
                print(f"✅ Block #4 fixed:")
                print(f"   Previous Hash: {block_4_fixed['previous_hash']}")
                print(f"   Expected: {block_3['hash']}")
                print(f"   Match: {'✓' if block_4_fixed['previous_hash'] == block_3['hash'] else '✗'}")
                print()
            else:
                print(f"✅ Block #4 already has correct previous_hash: {block_4['previous_hash']}")
                print()
            
            # Fix block #5's previous_hash to point to block #4
            if block_5['previous_hash'] == '0' or block_5['previous_hash'] is None:
                print(f"❌ Block #5 has invalid previous_hash: {block_5['previous_hash']}")
                print(f"   Should point to block #4's hash: {block_4['hash']}")
                print()
                
                print("🔧 Fixing block #5's previous_hash to point to block #4's hash...")
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE `index` = %s
                """, (block_4['hash'], block_5['index']))
                connection.commit()
                
                # Verify the fix
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` = 5
                """)
                block_5_fixed = cursor.fetchone()
                
                print(f"✅ Block #5 fixed:")
                print(f"   Previous Hash: {block_5_fixed['previous_hash']}")
                print(f"   Expected: {block_4['hash']}")
                print(f"   Match: {'✓' if block_5_fixed['previous_hash'] == block_4['hash'] else '✗'}")
                print()
            else:
                print(f"✅ Block #5 already has correct previous_hash: {block_5['previous_hash']}")
                print()
            
            # Show updated chain
            print("=== Updated Block Chain ===")
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` IN (2, 3, 4, 5)
                ORDER BY `index`
            """)
            updated_blocks = cursor.fetchall()
            
            for block in updated_blocks:
                print(f"Block #{block['index']} ({block['block_type']}):")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                if block['index'] > 2:
                    prev_block = next((b for b in updated_blocks if b['index'] == block['index'] - 1), None)
                    if prev_block:
                        match = '✓' if block['previous_hash'] == prev_block['hash'] else '✗'
                        print(f"  Chain Link: {match}")
                print()
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if connection:
            connection.close()
            print("\n🔌 Closed remote database connection")

if __name__ == "__main__":
    fix_blocks_3_5_previous_hash()
