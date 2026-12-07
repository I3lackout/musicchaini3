"""
Fix block #22's previous_hash to point to block #21's hash
Block #22 currently has previous_hash = 0, which breaks the chain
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

def fix_block_22_previous_hash():
    """Fix block #22's previous_hash to point to block #21's hash"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get block #21 and #22
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` IN (21, 22)
                ORDER BY `index`
            """)
            blocks = cursor.fetchall()
            
            print("\n=== Current Block Chain ===")
            for block in blocks:
                print(f"Block #{block['index']}:")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                print(f"  Block Type: {block['block_type']}")
                print()
            
            if len(blocks) < 2:
                print("❌ Not enough blocks found")
                return False
            
            block_21 = blocks[0]
            block_22 = blocks[1]
            
            # Check if block #22's previous_hash is 0
            if block_22['previous_hash'] == '0' or block_22['previous_hash'] is None:
                print(f"❌ Block #22 has invalid previous_hash: {block_22['previous_hash']}")
                print(f"   Should point to block #21's hash: {block_21['hash']}")
                print()
                
                # Fix block #22's previous_hash
                print("🔧 Fixing block #22's previous_hash to point to block #21's hash...")
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE `index` = %s
                """, (block_21['hash'], block_22['index']))
                connection.commit()
                
                # Verify the fix
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` = 22
                """)
                block_22_fixed = cursor.fetchone()
                
                print(f"✅ Block #22 fixed:")
                print(f"   Previous Hash: {block_22_fixed['previous_hash']}")
                print(f"   Expected: {block_21['hash']}")
                print(f"   Match: {'✓' if block_22_fixed['previous_hash'] == block_21['hash'] else '✗'}")
                
                # Show updated chain
                print("\n=== Updated Block Chain ===")
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` IN (21, 22, 23)
                    ORDER BY `index`
                """)
                updated_blocks = cursor.fetchall()
                
                for block in updated_blocks:
                    print(f"Block #{block['index']} ({block['block_type']}):")
                    print(f"  Hash: {block['hash']}")
                    print(f"  Previous Hash: {block['previous_hash']}")
                    if block['index'] > 21:
                        prev_block = next((b for b in updated_blocks if b['index'] == block['index'] - 1), None)
                        if prev_block:
                            match = '✓' if block['previous_hash'] == prev_block['hash'] else '✗'
                            print(f"  Chain Link: {match}")
                    print()
                
            else:
                print(f"✅ Block #22 already has correct previous_hash: {block_22['previous_hash']}")
        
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
    fix_block_22_previous_hash()
