"""
Investigate blocks 26 and 27 to understand the blockchain failure
- Block 26 has previous_hash 0 (tinteraction track-follow)
- Block 27 (listening block) wasn't created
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

def investigate_blocks():
    """Investigate blocks 25, 26, and 27"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get blocks 25, 26, 27 from BlockModel
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type, timestamp
                FROM blocks 
                WHERE `index` IN (25, 26, 27)
                ORDER BY `index`
            """)
            blocks = cursor.fetchall()
            
            print("\n=== BlockModel Blocks 25-27 ===")
            if blocks:
                for block in blocks:
                    print(f"Block #{block['index']}:")
                    print(f"  Hash: {block['hash']}")
                    print(f"  Previous Hash: {block['previous_hash']}")
                    print(f"  Block Type: {block['block_type']}")
                    print(f"  Timestamp: {block['timestamp']}")
                    print()
            else:
                print("No blocks found with indices 25-27")
                print()
            
            # Get all BlockModel blocks to see what exists
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type, timestamp
                FROM blocks 
                ORDER BY `index` DESC
                LIMIT 10
            """)
            all_blocks = cursor.fetchall()
            
            print("=== Recent BlockModel Blocks (Last 10) ===")
            for block in all_blocks:
                print(f"Block #{block['index']}:")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                print(f"  Block Type: {block['block_type']}")
                print(f"  Timestamp: {block['timestamp']}")
                print()
            
            # Get recent actionblocks
            cursor.execute("""
                SELECT id, block_hash, prev_hash, confirmation_hash, action_type, block_number
                FROM actionblock
                ORDER BY block_number DESC
                LIMIT 5
            """)
            actionblocks = cursor.fetchall()
            
            print("=== Recent ActionBlocks ===")
            for ab in actionblocks:
                print(f"ActionBlock #{ab['block_number']}:")
                print(f"  ID: {ab['id']}")
                print(f"  Block Hash: {ab['block_hash']}")
                print(f"  Prev Hash: {ab['prev_hash']}")
                print(f"  Confirmation Hash: {ab['confirmation_hash']}")
                print(f"  Action Type: {ab['action_type']}")
                print()
            
            # Get recent trackblocks
            cursor.execute("""
                SELECT id, block_hash, previous_hash, confirmation_hash, type
                FROM trackblock
                ORDER BY id DESC
                LIMIT 5
            """)
            trackblocks = cursor.fetchall()
            
            print("=== Recent TrackBlocks ===")
            for tb in trackblocks:
                print(f"TrackBlock #{tb['id']}:")
                print(f"  Block Hash: {tb['block_hash']}")
                print(f"  Previous Hash: {tb['previous_hash']}")
                print(f"  Confirmation Hash: {tb['confirmation_hash']}")
                print(f"  Type: {tb['type']}")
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
    investigate_blocks()
