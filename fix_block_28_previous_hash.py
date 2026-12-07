"""
Fix block #28's previous_hash to point to block #27's hash
Block #28 currently has previous_hash = 0, which breaks the chain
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

def fix_block_28_previous_hash():
    """Fix the listening block with previous_hash = 0 to point to the previous interactions block"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get the listening block with previous_hash = 0
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE block_type = 'listenings' AND (previous_hash = '0' OR previous_hash IS NULL)
                ORDER BY `index` DESC
                LIMIT 1
            """)
            listening_block = cursor.fetchone()
            
            if not listening_block:
                print("❌ No listening block with previous_hash = 0 found")
                return False
            
            print(f"Found listening block with previous_hash = 0:")
            print(f"  Block #{listening_block['index']}:")
            print(f"  Hash: {listening_block['hash']}")
            print(f"  Previous Hash: {listening_block['previous_hash']}")
            print(f"  Block Type: {listening_block['block_type']}")
            print()
            
            # Get the previous interactions block
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE block_type = 'interactions'
                ORDER BY `index` DESC
                LIMIT 1
            """)
            interactions_block = cursor.fetchone()
            
            if not interactions_block:
                print("❌ No interactions block found")
                return False
            
            print(f"Found previous interactions block:")
            print(f"  Block #{interactions_block['index']}:")
            print(f"  Hash: {interactions_block['hash']}")
            print(f"  Previous Hash: {interactions_block['previous_hash']}")
            print(f"  Block Type: {interactions_block['block_type']}")
            print()
            
            # Fix the listening block's previous_hash
            print(f"🔧 Fixing listening block #{listening_block['index']} previous_hash to point to interactions block #{interactions_block['index']}...")
            cursor.execute("""
                UPDATE blocks 
                SET previous_hash = %s 
                WHERE `index` = %s
            """, (interactions_block['hash'], listening_block['index']))
            connection.commit()
            
            # Verify the fix
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` = %s
            """, (listening_block['index'],))
            listening_block_fixed = cursor.fetchone()
            
            print(f"✅ Listening block fixed:")
            print(f"   Previous Hash: {listening_block_fixed['previous_hash']}")
            print(f"   Expected: {interactions_block['hash']}")
            print(f"   Match: {'✓' if listening_block_fixed['previous_hash'] == interactions_block['hash'] else '✗'}")
            
            # Show updated chain
            print("\n=== Updated Block Chain ===")
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type
                FROM blocks 
                WHERE `index` IN (%s, %s)
                ORDER BY `index`
            """, (interactions_block['index'], listening_block['index']))
            updated_blocks = cursor.fetchall()
            
            for block in updated_blocks:
                print(f"Block #{block['index']} ({block['block_type']}):")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                if block['index'] == listening_block['index']:
                    match = '✓' if block['previous_hash'] == interactions_block['hash'] else '✗'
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
    fix_block_28_previous_hash()
