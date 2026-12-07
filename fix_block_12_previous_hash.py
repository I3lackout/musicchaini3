"""
Fix block #12's previous_hash to point to block #11's hash
Block #12 is an interactions block with previous_hash = 0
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

def fix_block_12_previous_hash():
    """Fix block #11's previous_hash to point to block #10's hash"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get blocks 10, 11, and 12
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` IN (10, 11, 12)
                ORDER BY `index`
            """)
            blocks = cursor.fetchall()
            
            print("\n=== Current Block Chain ===")
            for block in blocks:
                print(f"Block #{block['index']} ({block['block_type']}):")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                print()
            
            if len(blocks) < 3:
                print("❌ Not enough blocks found")
                return False
            
            block_10 = blocks[0]
            block_11 = blocks[1]
            block_12 = blocks[2]
            
            # Check if block #11's previous_hash is 0
            if block_11['previous_hash'] == '0' or block_11['previous_hash'] is None:
                print(f"❌ Block #11 has invalid previous_hash: {block_11['previous_hash']}")
                print(f"   Should point to block #10's hash: {block_10['hash']}")
                print()
                
                # Fix block #11's previous_hash
                print("🔧 Fixing block #11's previous_hash to point to block #10's hash...")
                cursor.execute("""
                    UPDATE blocks 
                    SET previous_hash = %s 
                    WHERE `index` = %s
                """, (block_10['hash'], block_11['index']))
                connection.commit()
                
                # Verify the fix
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` = 11
                """)
                block_11_fixed = cursor.fetchone()
                
                print(f"✅ Block #11 fixed:")
                print(f"   Previous Hash: {block_11_fixed['previous_hash']}")
                print(f"   Expected: {block_10['hash']}")
                print(f"   Match: {'✓' if block_11_fixed['previous_hash'] == block_10['hash'] else '✗'}")
                print()
                
                # Show updated chain
                print("=== Updated Block Chain ===")
                cursor.execute("""
                    SELECT `index`, hash, previous_hash, block_type
                    FROM blocks 
                    WHERE `index` IN (10, 11, 12)
                    ORDER BY `index`
                """)
                updated_blocks = cursor.fetchall()
                
                for block in updated_blocks:
                    print(f"Block #{block['index']} ({block['block_type']}):")
                    print(f"  Hash: {block['hash']}")
                    print(f"  Previous Hash: {block['previous_hash']}")
                    if block['index'] > 10:
                        prev_block = next((b for b in updated_blocks if b['index'] == block['index'] - 1), None)
                        if prev_block:
                            match = '✓' if block['previous_hash'] == prev_block['hash'] else '✗'
                            print(f"  Chain Link: {match}")
                    print()
                
            else:
                print(f"✅ Block #11 already has correct previous_hash: {block_11['previous_hash']}")
        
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
    fix_block_12_previous_hash()
