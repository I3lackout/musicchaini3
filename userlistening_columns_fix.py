#!/usr/bin/env python3
"""
Add missing columns to user_listening table based on the model
"""

import pymysql
import sys

def fix_userlistening_columns():
    """Add missing columns to match the UserListening model"""
    
    print("🔧 Fixing UserListening Table Columns")
    print("=" * 50)
    
    try:
        # Connect directly to MySQL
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
            # Check if user_listening table exists
            cursor.execute("SHOW TABLES LIKE 'user_listening'")
            table_exists = cursor.fetchone()
            
            if table_exists:
                print("✅ user_listening table exists")
                
                # Get current columns
                cursor.execute("DESCRIBE user_listening")
                current_columns = [row['Field'] for row in cursor.fetchall()]
                print(f"📋 Current columns: {len(current_columns)}")
                
                # Columns that should exist based on the model
                required_columns = [
                    ('total_playtime', 'FLOAT DEFAULT 0'),
                    ('session_count', 'INTEGER DEFAULT 0'),
                    ('user_total_given_listenings_l', 'BIGINT DEFAULT 0'),
                    ('user_total_given_playtime_l', 'FLOAT DEFAULT 0.0'),
                    ('user_total_given_listenings', 'INTEGER DEFAULT 0'),
                    ('user_total_given_playtime', 'FLOAT DEFAULT 0.0'),
                    ('listenings', 'INTEGER DEFAULT 0'),
                    ('playtime', 'FLOAT DEFAULT 0.0'),
                    ('user_given_listening_specific_track', 'INTEGER DEFAULT 1'),
                    ('user_given_playtime_specific_track', 'FLOAT DEFAULT 0.0'),
                    ('time_difference', 'FLOAT DEFAULT 0.0'),
                    ('timestamp', 'DATETIME DEFAULT CURRENT_TIMESTAMP'),
                    ('mined', 'BOOLEAN DEFAULT FALSE'),
                    ('pending_playtimes', 'JSON'),
                    ('committed_playtime', 'FLOAT DEFAULT 0.0'),
                    ('last_committed_playtime', 'FLOAT DEFAULT 0.0'),
                    ('last_committed_at', 'DATETIME'),
                    ('play_started_at', 'DATETIME'),
                    ('last_listened_at_flag', 'DATETIME'),
                    ('paused_pending_playtime', 'FLOAT DEFAULT 0.0'),
                    ('last_listen_at', 'DATETIME')
                ]
                
                added_count = 0
                for column_name, column_type in required_columns:
                    if column_name not in current_columns:
                        print(f"🔍 Adding {column_name} column...")
                        try:
                            alter_sql = f"ALTER TABLE user_listening ADD COLUMN {column_name} {column_type}"
                            cursor.execute(alter_sql)
                            connection.commit()
                            print(f"  ✅ Added {column_name} column")
                            added_count += 1
                        except Exception as e:
                            print(f"  ❌ Failed to add {column_name}: {e}")
                    else:
                        print(f"  ✅ {column_name} column already exists")
                
                # Verify final columns
                cursor.execute("DESCRIBE user_listening")
                final_columns = [row['Field'] for row in cursor.fetchall()]
                print(f"\n📊 Final result:")
                print(f"  ✅ Added: {added_count} columns")
                print(f"  📋 Total columns: {len(final_columns)}")
                
                # Check specifically for the problematic columns
                critical_columns = ['total_playtime', 'session_count']
                missing_critical = [col for col in critical_columns if col not in final_columns]
                
                if not missing_critical:
                    print("  🎉 All critical columns present!")
                else:
                    print(f"  ⚠️ Still missing: {missing_critical}")
                
            else:
                print("❌ user_listening table does not exist")
        
        connection.close()
        print("\n🎉 UserListening columns fix completed!")
        print("🚀 Playtime functionality should now work!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("Make sure MySQL is running and credentials are correct")

if __name__ == "__main__":
    fix_userlistening_columns()
