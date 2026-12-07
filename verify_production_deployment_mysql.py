#!/usr/bin/env python3
"""
Production Live Session Verification for MariaDB/MySQL
Run this on remote server after deployment to verify the fix
"""

import os
import sys
import pymysql
from datetime import datetime

def get_mysql_connection():
    """Get MySQL/MariaDB connection from environment or config"""
    # Try to get from .env file first
    if os.path.exists('.env'):
        with open('.env', 'r') as f:
            for line in f:
                if line.strip() and not line.startswith('#'):
                    key, value = line.strip().split('=', 1)
                    os.environ[key] = value
    
    # Parse DATABASE_URL if available
    db_url = os.environ.get('DATABASE_URL', '')
    if db_url.startswith('mysql://') or db_url.startswith('mariadb://'):
        # Parse: mysql://user:pass@host:port/database
        import re
        pattern = r'(?:mysql|mariadb)://([^:]+):([^@]*)@([^:]+):?(\d*)/?(.+)'
        match = re.match(pattern, db_url)
        if match:
            user, password, host, port, database = match.groups()
            return {
                'host': host,
                'port': int(port) if port else 3306,
                'user': user,
                'password': password,
                'database': database or ''
            }
    
    # Fallback to common defaults
    return {
        'host': os.environ.get('DB_HOST', 'localhost'),
        'port': int(os.environ.get('DB_PORT', 3306)),
        'user': os.environ.get('DB_USER', 'root'),
        'password': os.environ.get('DB_PASSWORD', ''),
        'database': os.environ.get('DB_NAME', 'MusicChainDatabase')
    }

def verify_database_schema():
    """Verify MariaDB/MySQL database schema"""
    print("🔍 Verifying MariaDB/MySQL Database Schema")
    print("=" * 50)
    
    try:
        config = get_mysql_connection()
        print(f"🔗 Connecting to: {config['host']}:{config['port']}/{config['database']}")
        
        connection = pymysql.connect(
            host=config['host'],
            port=config['port'],
            user=config['user'],
            password=config['password'],
            database=config['database'],
            charset='utf8mb4'
        )
        
        cursor = connection.cursor()
        
        # Check live_session_view table exists
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session_view'
        """, (config['database'],))
        
        table_exists = cursor.fetchone()[0] > 0
        
        if not table_exists:
            print("❌ live_session_view table missing")
            return False
        
        print("✅ live_session_view table exists")
        
        # Check table structure
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session_view'
            ORDER BY ORDINAL_POSITION
        """, (config['database'],))
        
        columns = cursor.fetchall()
        required_columns = {
            'id': 'bigint',
            'session_id': 'int', 
            'user_id': 'bigint',
            'seconds_viewed': 'decimal',
            'created_at': 'timestamp',
            'last_watched_at': 'timestamp'
        }
        
        column_info = {col[0]: col[1] for col in columns}
        missing_columns = [col for col, expected_type in required_columns.items() 
                         if col not in column_info]
        
        if missing_columns:
            print(f"❌ Missing columns: {missing_columns}")
            return False
        
        print("✅ All required columns present")
        
        # Check indexes
        cursor.execute("""
            SELECT INDEX_NAME, COUNT(*) as column_count
            FROM INFORMATION_SCHEMA.STATISTICS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session_view' 
            AND INDEX_NAME LIKE 'idx_live_session_view_%'
            GROUP BY INDEX_NAME
        """, (config['database'],))
        
        indexes = cursor.fetchall()
        expected_indexes = ['idx_live_session_view_session_id', 'idx_live_session_view_user_id', 'idx_live_session_view_created_at']
        found_indexes = [idx[0] for idx in indexes]
        missing_indexes = [idx for idx in expected_indexes if idx not in found_indexes]
        
        if missing_indexes:
            print(f"⚠️ Missing indexes: {missing_indexes}")
        else:
            print("✅ Performance indexes created")
        
        # Check foreign key constraints
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session_view'
            AND REFERENCED_TABLE_NAME IS NOT NULL
        """, (config['database'],))
        
        fk_count = cursor.fetchone()[0]
        if fk_count < 2:
            print("⚠️ Missing foreign key constraints")
        else:
            print("✅ Foreign key constraints present")
        
        # Check engine and charset
        cursor.execute("""
            SELECT ENGINE, TABLE_COLLATION
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session_view'
        """, (config['database'],))
        
        table_info = cursor.fetchone()
        if table_info:
            engine, collation = table_info
            if engine.upper() == 'INNODB':
                print("✅ Using InnoDB engine")
            else:
                print(f"⚠️ Using {engine} engine (InnoDB recommended)")
            
            if 'utf8mb4' in collation:
                print("✅ Using UTF8MB4 charset")
            else:
                print(f"⚠️ Using {collation} charset")
        
        connection.close()
        return True
        
    except Exception as e:
        print(f"❌ Database verification failed: {e}")
        return False

def verify_live_session_functionality():
    """Test live session functionality with MariaDB/MySQL"""
    print("\n🎥 Testing Live Session Functionality")
    print("=" * 50)
    
    try:
        config = get_mysql_connection()
        connection = pymysql.connect(
            host=config['host'],
            port=config['port'],
            user=config['user'],
            password=config['password'],
            database=config['database'],
            charset='utf8mb4'
        )
        
        cursor = connection.cursor()
        
        # Check live_session table exists
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'live_session'
        """, (config['database'],))
        
        live_session_exists = cursor.fetchone()[0] > 0
        if not live_session_exists:
            print("❌ live_session table not found")
            return False
        
        print("✅ live_session table exists")
        
        # Test basic queries
        cursor.execute("SELECT COUNT(*) FROM live_session WHERE is_active = TRUE")
        active_sessions = cursor.fetchone()[0]
        print(f"📊 Found {active_sessions} active sessions")
        
        cursor.execute("SELECT COUNT(*) FROM live_session_view")
        viewer_records = cursor.fetchone()[0]
        print(f"👥 Total viewer records: {viewer_records}")
        
        # Test insert/delete operations (if we have users)
        cursor.execute("SELECT COUNT(*) FROM user LIMIT 1")
        has_users = cursor.fetchone()[0] > 0
        
        if has_users:
            try:
                # Start transaction for testing
                connection.begin()
                
                # Insert test session
                cursor.execute("""
                    INSERT INTO live_session (host_id, title, is_active, viewers_count, session_type)
                    VALUES (%s, %s, %s, %s, %s)
                """, (1, "MySQL Test Session", True, 0, "public"))
                
                session_id = cursor.lastrowid
                print(f"✅ Created test session: ID={session_id}")
                
                # Insert test viewer
                cursor.execute("""
                    INSERT INTO live_session_view (session_id, user_id, seconds_viewed)
                    VALUES (%s, %s, %s)
                """, (session_id, 1, 15.5))
                
                viewer_id = cursor.lastrowid
                print(f"✅ Created test viewer: ID={viewer_id}")
                
                # Test query with join
                cursor.execute("""
                    SELECT ls.id, ls.title, COUNT(lsv.id) as viewer_count
                    FROM live_session ls
                    LEFT JOIN live_session_view lsv ON ls.id = lsv.session_id
                    WHERE ls.id = %s
                    GROUP BY ls.id, ls.title
                """, (session_id,))
                
                result = cursor.fetchone()
                if result:
                    print(f"✅ Session query works: {result[2]} viewers")
                
                # Cleanup
                cursor.execute("DELETE FROM live_session_view WHERE session_id = %s", (session_id,))
                cursor.execute("DELETE FROM live_session WHERE id = %s", (session_id,))
                
                connection.commit()
                print("✅ Test cleanup successful")
                return True
                
            except Exception as e:
                connection.rollback()
                print(f"⚠️ Functionality test failed: {e}")
                return False
        else:
            print("⚠️ No users found - skipping functionality test")
            return True  # Schema is correct, just missing data
            
    except Exception as e:
        print(f"❌ Functionality test failed: {e}")
        return False

def main():
    """Run all MariaDB/MySQL production verification checks"""
    print("🔍 MariaDB/MySQL Production Live Session Verification")
    print("=" * 60)
    print(f"📅 Run at: {datetime.now().isoformat()}")
    print()
    
    tests = [
        ("Database Schema", verify_database_schema),
        ("Live Session Functionality", verify_live_session_functionality)
    ]
    
    results = {}
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"❌ {test_name} crashed: {e}")
            results[test_name] = False
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 MARIA DB/MYSQL VERIFICATION SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All MariaDB/MySQL verifications passed!")
        print("Your live session database is ready for production.")
        print("\n🚀 You can now:")
        print("1. Test live session creation in the web interface")
        print("2. Verify WebRTC peer connections work")
        print("3. Monitor viewer tracking functionality")
        print("\n🔧 If WebRTC issues persist:")
        print("- Check network/firewall settings (UDP ports)")
        print("- Verify STUN/TURN server configuration")
        print("- Check browser WebRTC permissions")
        print("- Review Socket.IO event handling")
    else:
        print(f"\n⚠️ {total - passed} verification(s) failed.")
        print("Please address these issues before proceeding.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
