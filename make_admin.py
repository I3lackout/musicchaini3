#!/usr/bin/env python3
"""
Give user ID 1 (I3LACKOUT) admin privileges
"""

import pymysql
import sys

def make_user_admin():
    """Set user ID 1 as admin"""
    
    print("🔧 Making User ID 1 Admin")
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
            # Check if user exists
            cursor.execute("SELECT id, username, is_admin FROM user WHERE id = 1")
            user = cursor.fetchone()
            
            if user:
                print(f"📋 Found user: ID={user['id']}, Username={user['username']}")
                print(f"📋 Current admin status: {user['is_admin']}")
                
                # Update user to admin
                cursor.execute("UPDATE user SET is_admin = TRUE WHERE id = 1")
                connection.commit()
                
                print("✅ User ID 1 is now admin!")
                
                # Verify
                cursor.execute("SELECT is_admin FROM user WHERE id = 1")
                admin_status = cursor.fetchone()['is_admin']
                print(f"📋 New admin status: {admin_status}")
                
            else:
                print("❌ User ID 1 not found")
                
                # Show all users
                cursor.execute("SELECT id, username FROM user LIMIT 5")
                users = cursor.fetchall()
                print("📋 Available users:")
                for u in users:
                    print(f"  ID {u['id']}: {u['username']}")
        
        connection.close()
        print("\n🎉 Admin setup completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    make_user_admin()
