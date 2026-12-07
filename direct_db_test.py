#!/usr/bin/env python3
"""
Direct MariaDB Test - Bypasses .env issues
"""

import pymysql
import sys

def test_direct_connection():
    print("🔍 Direct MariaDB Connection Test")
    print("=" * 40)
    
    # Try the exact same connection you use in MySQL CLI
    try:
        print("🔗 Connecting to MusicChainDatabase as root...")
        
        connection = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='',  # Empty password if you don't use one
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = connection.cursor()
        print("✅ Connected successfully!")
        
        # Check if live_session_view exists
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = 'MusicChainDatabase' AND TABLE_NAME = 'live_session_view'
        """)
        
        table_exists = cursor.fetchone()[0] > 0
        
        if table_exists:
            print("✅ live_session_view table exists")
            
            # Get row count
            cursor.execute("SELECT COUNT(*) FROM live_session_view")
            count = cursor.fetchone()[0]
            print(f"📊 live_session_view has {count} rows")
            
        else:
            print("❌ live_session_view table missing")
            print("🔧 Creating it now...")
            
            # Create the table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS live_session_view (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    session_id INT NOT NULL,
                    user_id BIGINT NOT NULL,
                    seconds_viewed DECIMAL(10,2) DEFAULT 0.00,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_watched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES live_session(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE,
                    UNIQUE KEY unique_session_user (session_id, user_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_live_session_view_session_id ON live_session_view(session_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_live_session_view_user_id ON live_session_view(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_live_session_view_created_at ON live_session_view(created_at)")
            
            print("✅ live_session_view table created with indexes!")
        
        # Check live_session table
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = 'MusicChainDatabase' AND TABLE_NAME = 'live_session'
        """)
        
        live_session_exists = cursor.fetchone()[0] > 0
        if live_session_exists:
            print("✅ live_session table exists")
            
            cursor.execute("SELECT COUNT(*) FROM live_session WHERE is_active = TRUE")
            active_count = cursor.fetchone()[0]
            print(f"📊 Found {active_count} active sessions")
            
        else:
            print("❌ live_session table missing - this is required!")
        
        connection.commit()
        connection.close()
        
        print("\n🎉 Database is ready for WebRTC!")
        return True
        
    except pymysql.Error as e:
        print(f"❌ MySQL Error: {e}")
        print("\n🔧 Try these solutions:")
        
        error_code = e.args[0] if e.args else 0
        
        if error_code == 1045:
            print("1. Check your MySQL root password")
            print("2. Try: mysql -u root -p MusicChainDatabase")
            print("3. Update script with correct password")
            
        elif error_code == 1049:
            print("1. Database 'MusicChainDatabase' doesn't exist")
            print("2. Create it: CREATE DATABASE MusicChainDatabase;")
            print("3. Or use correct database name")
            
        elif error_code == 2002:
            print("1. MySQL/MariaDB is not running")
            print("2. Start it: systemctl start mysql")
            print("3. Check port: netstat -tlnp | grep 3306")
            
        else:
            print("1. Check MySQL/MariaDB service status")
            print("2. Verify user permissions")
            print("3. Check database exists")
        
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    success = test_direct_connection()
    sys.exit(0 if success else 1)
