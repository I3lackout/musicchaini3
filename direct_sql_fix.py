#!/usr/bin/env python3
"""
Direct SQL fix for missing user_listening columns
"""

import pymysql
import sys

def direct_sql_fix():
    """Add missing columns using direct SQL connection"""
    
    print("🔧 Direct SQL Fix for user_listening")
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
                columns = [row['Field'] for row in cursor.fetchall()]
                print(f"📋 Current columns: {len(columns)}")
                
                # Add missing columns
                missing_columns = [
                    ('total_playtime', 'FLOAT DEFAULT 0'),
                    ('session_count', 'INTEGER DEFAULT 0')
                ]
                
                for column_name, column_type in missing_columns:
                    if column_name not in columns:
                        print(f"🔍 Adding {column_name} column...")
                        try:
                            alter_sql = f"ALTER TABLE user_listening ADD COLUMN {column_name} {column_type}"
                            cursor.execute(alter_sql)
                            connection.commit()
                            print(f"  ✅ Added {column_name} column")
                        except Exception as e:
                            print(f"  ❌ Failed to add {column_name}: {e}")
                    else:
                        print(f"  ✅ {column_name} column already exists")
                
                # Verify final columns
                cursor.execute("DESCRIBE user_listening")
                final_columns = [row['Field'] for row in cursor.fetchall()]
                print(f"\n📋 Final columns: {len(final_columns)}")
                print(f"📋 Columns: {final_columns}")
                
            else:
                print("❌ user_listening table does not exist")
        
        connection.close()
        print("\n🎉 Direct SQL fix completed!")
        print("🚀 Playtime functionality should now work!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("Make sure MySQL is running and credentials are correct")

if __name__ == "__main__":
    direct_sql_fix()
