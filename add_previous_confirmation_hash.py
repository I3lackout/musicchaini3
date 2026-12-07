"""
Add previous_confirmation_hash column to actionblock and trackblock tables
for unified confirmation hash chain system.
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

def add_previous_confirmation_hash_columns():
    """Add previous_confirmation_hash column to actionblock and trackblock tables"""
    connection = get_remote_connection()
    if not connection:
        return False
    
    try:
        with connection.cursor() as cursor:
            # Check if previous_confirmation_hash exists in actionblock
            cursor.execute("""
                SELECT COLUMN_NAME 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'actionblock' AND COLUMN_NAME = 'previous_confirmation_hash'
            """, (REMOTE_DB,))
            actionblock_column = cursor.fetchone()
            
            if not actionblock_column:
                print("🔧 Adding previous_confirmation_hash column to actionblock table...")
                cursor.execute("""
                    ALTER TABLE actionblock 
                    ADD COLUMN previous_confirmation_hash VARCHAR(64) NULL 
                    AFTER confirmation_hash
                """)
                connection.commit()
                print("✅ previous_confirmation_hash column added to actionblock")
            else:
                print("✅ previous_confirmation_hash column already exists in actionblock")
            
            # Check if previous_confirmation_hash exists in trackblock
            cursor.execute("""
                SELECT COLUMN_NAME 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'trackblock' AND COLUMN_NAME = 'previous_confirmation_hash'
            """, (REMOTE_DB,))
            trackblock_column = cursor.fetchone()
            
            if not trackblock_column:
                print("🔧 Adding previous_confirmation_hash column to trackblock table...")
                cursor.execute("""
                    ALTER TABLE trackblock 
                    ADD COLUMN previous_confirmation_hash VARCHAR(64) NULL 
                    AFTER confirmation_hash
                """)
                connection.commit()
                print("✅ previous_confirmation_hash column added to trackblock")
            else:
                print("✅ previous_confirmation_hash column already exists in trackblock")
        
        print("\n✅ Column addition completed successfully!")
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
    add_previous_confirmation_hash_columns()
