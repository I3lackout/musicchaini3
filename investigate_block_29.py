"""
Investigate block #29 with previous_hash = 0 from boost operation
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

def investigate_block_29():
    """Investigate recent blocks to find the one with previous_hash = 0"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Get the most recent blocks
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type, timestamp
                FROM blocks 
                ORDER BY `index` DESC
                LIMIT 5
            """)
            blocks = cursor.fetchall()
            
            print("\n=== Recent Blocks ===")
            for block in blocks:
                print(f"Block #{block['index']} ({block['block_type']}):")
                print(f"  Hash: {block['hash']}")
                print(f"  Previous Hash: {block['previous_hash']}")
                print(f"  Timestamp: {block['timestamp']}")
                print()
            
            # Find blocks with previous_hash = 0
            cursor.execute("""
                SELECT `index`, hash, previous_hash, block_type, timestamp
                FROM blocks 
                WHERE previous_hash = '0' OR previous_hash IS NULL
                ORDER BY `index` DESC
            """)
            zero_hash_blocks = cursor.fetchall()
            
            if zero_hash_blocks:
                print(f"=== Blocks with previous_hash = 0 ({len(zero_hash_blocks)} found) ===")
                for block in zero_hash_blocks:
                    print(f"Block #{block['index']} ({block['block_type']}):")
                    print(f"  Hash: {block['hash']}")
                    print(f"  Previous Hash: {block['previous_hash']}")
                    print(f"  Timestamp: {block['timestamp']}")
                    print()
            else:
                print("✅ No blocks with previous_hash = 0 found")
        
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
    investigate_block_29()
