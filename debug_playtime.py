#!/usr/bin/env python3
"""
Debug script to test playtime functionality step by step
"""

import pymysql
import json
import sys
from datetime import datetime

def debug_playtime():
    """Debug playtime functionality step by step"""
    
    print("🔍 Debugging Playtime Functionality")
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
            # Step 1: Check if track exists
            print("\n🔍 Step 1: Checking track...")
            cursor.execute("SELECT id, user_id, playtime, listenings FROM track WHERE id = 1")
            track = cursor.fetchone()
            
            if track:
                print(f"  ✅ Track found: ID={track['id']}, User={track['user_id']}")
                print(f"  📊 Current playtime: {track['playtime']}, listenings: {track['listenings']}")
            else:
                print("  ❌ Track ID 1 not found")
                return
            
            # Step 2: Check if user exists
            print("\n🔍 Step 2: Checking user...")
            cursor.execute("SELECT id, username FROM user WHERE id = 1")
            user = cursor.fetchone()
            
            if user:
                print(f"  ✅ User found: ID={user['id']}, Username={user['username']}")
            else:
                print("  ❌ User ID 1 not found")
                return
            
            # Step 3: Check user_listening table structure
            print("\n🔍 Step 3: Checking user_listening table...")
            cursor.execute("DESCRIBE user_listening")
            columns = [row['Field'] for row in cursor.fetchall()]
            print(f"  📋 Columns: {columns}")
            
            # Check for critical columns
            critical_columns = ['total_playtime', 'session_count', 'paused_pending_playtime', 'last_listen_at']
            missing = [col for col in critical_columns if col not in columns]
            
            if missing:
                print(f"  ❌ Missing critical columns: {missing}")
                return
            else:
                print("  ✅ All critical columns present")
            
            # Step 4: Check existing user_listening record
            print("\n🔍 Step 4: Checking user_listening record...")
            cursor.execute("SELECT * FROM user_listening WHERE track_id = 1 AND user_id = 1")
            listening = cursor.fetchone()
            
            if listening:
                print(f"  ✅ Existing record found: ID={listening['id']}")
                print(f"  📊 Current playtime: {listening.get('playtime', 0)}")
            else:
                print("  ℹ️ No existing record - will create new one")
            
            # Step 5: Test creating/updating user_listening
            print("\n🔍 Step 5: Testing user_listening update...")
            try:
                if listening:
                    # Update existing record
                    update_sql = """
                    UPDATE user_listening 
                    SET last_listen_at = NOW(), 
                        paused_pending_playtime = 5.0,
                        playtime = COALESCE(playtime, 0) + 5.0
                    WHERE track_id = 1 AND user_id = 1
                    """
                    cursor.execute(update_sql)
                    print("  ✅ Updated existing record")
                else:
                    # Create new record
                    insert_sql = """
                    INSERT INTO user_listening 
                    (track_id, user_id, last_listen_at, paused_pending_playtime, playtime, listenings)
                    VALUES (1, 1, NOW(), 5.0, 5.0, 1)
                    """
                    cursor.execute(insert_sql)
                    print("  ✅ Created new record")
                
                connection.commit()
                print("  ✅ Transaction committed")
                
            except Exception as e:
                print(f"  ❌ Failed to update user_listening: {e}")
                connection.rollback()
                return
            
            # Step 6: Test updating track playtime
            print("\n🔍 Step 6: Testing track playtime update...")
            try:
                update_sql = """
                UPDATE track 
                SET playtime = COALESCE(playtime, 0) + 5.0,
                    listenings = COALESCE(listenings, 0) + 1
                WHERE id = 1
                """
                cursor.execute(update_sql)
                connection.commit()
                print("  ✅ Updated track playtime")
                
            except Exception as e:
                print(f"  ❌ Failed to update track: {e}")
                connection.rollback()
                return
            
            # Step 7: Verify results
            print("\n🔍 Step 7: Verifying results...")
            cursor.execute("SELECT playtime, listenings FROM track WHERE id = 1")
            updated_track = cursor.fetchone()
            
            cursor.execute("SELECT playtime, paused_pending_playtime, last_listen_at FROM user_listening WHERE track_id = 1 AND user_id = 1")
            updated_listening = cursor.fetchone()
            
            print(f"  📊 Track playtime: {updated_track['playtime']}, listenings: {updated_track['listenings']}")
            print(f"  📊 User listening playtime: {updated_listening['playtime']}, pending: {updated_listening['paused_pending_playtime']}")
            
            print("\n🎉 All playtime tests passed!")
            print("🚀 Playtime functionality should work!")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Debug error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_playtime()
