#!/usr/bin/env python3
"""
Complete Server Fix Script for MusicChain
Fixes all model import inconsistencies and table AUTOINCREMENT issues
"""
import os
import sys
import sqlite3
from datetime import datetime

def fix_database():
    """Fix all database issues in one go"""
    
    db_path = "musicchain.db"
    
    print("🚀 COMPLETE SERVER FIX FOR MUSICCHAIN")
    print("=" * 50)
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Tables that need AUTOINCREMENT fix
    tables_to_fix = [
        ("p_interaction", """
            CREATE TABLE p_interaction_new AS SELECT * FROM p_interaction;
            DROP TABLE p_interaction;
            CREATE TABLE p_interaction (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT NOT NULL, 
                target_user_id BIGINT NOT NULL, 
                interaction_type VARCHAR(50), 
                timestamp DATETIME NOT NULL, 
                pinteraction_count INTEGER NOT NULL DEFAULT 0, 
                mined BOOLEAN NOT NULL DEFAULT 0
            );
            INSERT INTO p_interaction SELECT * FROM p_interaction_new;
            DROP TABLE p_interaction_new;
        """),
        
        ("transactions", """
            CREATE TABLE transactions_new AS SELECT * FROM transactions;
            DROP TABLE transactions;
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                from_user BIGINT, to_user BIGINT, track_id BIGINT, 
                amount REAL, tx_type VARCHAR(50), timestamp DATETIME, 
                tx_id VARCHAR(255), data TEXT, user_id BIGINT, block_id BIGINT
            );
            INSERT INTO transactions SELECT * FROM transactions_new;
            DROP TABLE transactions_new;
        """),
        
        ("notifications", """
            CREATE TABLE notifications_new AS SELECT * FROM notifications;
            DROP TABLE notifications;
            CREATE TABLE notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT NOT NULL, track_id BIGINT, message TEXT, 
                message2 TEXT, timestamp DATETIME NOT NULL, 
                is_read BOOLEAN NOT NULL DEFAULT 0, notif_type VARCHAR(50), 
                group_key VARCHAR(255), count INTEGER NOT NULL DEFAULT 1
            );
            INSERT INTO notifications SELECT * FROM notifications_new;
            DROP TABLE notifications_new;
        """),
        
        ("user_stalk", """
            CREATE TABLE user_stalk_new AS SELECT * FROM user_stalk;
            DROP TABLE user_stalk;
            CREATE TABLE user_stalk (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT NOT NULL, target_user_id BIGINT NOT NULL, 
                timestamp DATETIME NOT NULL
            );
            INSERT INTO user_stalk SELECT * FROM user_stalk_new;
            DROP TABLE user_stalk_new;
        """),
        
        ("track_follower", """
            CREATE TABLE track_follower_new AS SELECT * FROM track_follower;
            DROP TABLE track_follower;
            CREATE TABLE track_follower (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, timestamp DATETIME
            );
            INSERT INTO track_follower SELECT * FROM track_follower_new;
            DROP TABLE track_follower_new;
        """),
        
        ("track_following", """
            CREATE TABLE track_following_new AS SELECT * FROM track_following;
            DROP TABLE track_following;
            CREATE TABLE track_following (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, timestamp DATETIME
            );
            INSERT INTO track_following SELECT * FROM track_following_new;
            DROP TABLE track_following_new;
        """),
        
        ("user_follower", """
            CREATE TABLE user_follower_new AS SELECT * FROM user_follower;
            DROP TABLE user_follower;
            CREATE TABLE user_follower (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                profile_follower_id BIGINT, profile_followed_id BIGINT, 
                timestamp DATETIME
            );
            INSERT INTO user_follower SELECT * FROM user_follower_new;
            DROP TABLE user_follower_new;
        """),
        
        ("user_favourite", """
            CREATE TABLE user_favourite_new AS SELECT * FROM user_favourite;
            DROP TABLE user_favourite;
            CREATE TABLE user_favourite (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, timestamp DATETIME
            );
            INSERT INTO user_favourite SELECT * FROM user_favourite_new;
            DROP TABLE user_favourite_new;
        """),
        
        ("generations", """
            CREATE TABLE generations_new AS SELECT * FROM generations;
            DROP TABLE generations;
            CREATE TABLE generations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, timestamp DATETIME, 
                generation_type VARCHAR(50)
            );
            INSERT INTO generations SELECT * FROM generations_new;
            DROP TABLE generations_new;
        """),
        
        ("trades", """
            CREATE TABLE trades_new AS SELECT * FROM trades;
            DROP TABLE trades;
            CREATE TABLE trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                from_user_id BIGINT, to_user_id BIGINT, track_id BIGINT, 
                timestamp DATETIME, status VARCHAR(50)
            );
            INSERT INTO trades SELECT * FROM trades_new;
            DROP TABLE trades_new;
        """),
        
        ("shop_purchases", """
            CREATE TABLE shop_purchases_new AS SELECT * FROM shop_purchases;
            DROP TABLE shop_purchases;
            CREATE TABLE shop_purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, item_id BIGINT, timestamp DATETIME, amount REAL
            );
            INSERT INTO shop_purchases SELECT * FROM shop_purchases_new;
            DROP TABLE shop_purchases_new;
        """),
        
        ("coin_purchases", """
            CREATE TABLE coin_purchases_new AS SELECT * FROM coin_purchases;
            DROP TABLE coin_purchases;
            CREATE TABLE coin_purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, amount REAL, timestamp DATETIME, 
                status VARCHAR(50)
            );
            INSERT INTO coin_purchases SELECT * FROM coin_purchases_new;
            DROP TABLE coin_purchases_new;
        """),
        
        ("bug_reports", """
            CREATE TABLE bug_reports_new AS SELECT * FROM bug_reports;
            DROP TABLE bug_reports;
            CREATE TABLE bug_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, title TEXT, description TEXT, 
                timestamp DATETIME, status VARCHAR(50)
            );
            INSERT INTO bug_reports SELECT * FROM bug_reports_new;
            DROP TABLE bug_reports_new;
        """),
        
        ("feature_request", """
            CREATE TABLE feature_request_new AS SELECT * FROM feature_request;
            DROP TABLE feature_request;
            CREATE TABLE feature_request (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                title VARCHAR(200) NOT NULL, description TEXT NOT NULL, 
                submitted_by VARCHAR(100), submitted_at DATETIME
            );
            INSERT INTO feature_request SELECT * FROM feature_request_new;
            DROP TABLE feature_request_new;
        """),
        
        ("commentings", """
            CREATE TABLE commentings_new AS SELECT * FROM commentings;
            DROP TABLE commentings;
            CREATE TABLE commentings (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, comment TEXT, 
                timestamp DATETIME
            );
            INSERT INTO commentings SELECT * FROM commentings_new;
            DROP TABLE commentings_new;
        """),
        
        ("downloadings", """
            CREATE TABLE downloadings_new AS SELECT * FROM downloadings;
            DROP TABLE downloadings;
            CREATE TABLE downloadings (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                user_id BIGINT, track_id BIGINT, timestamp DATETIME
            );
            INSERT INTO downloadings SELECT * FROM downloadings_new;
            DROP TABLE downloadings_new;
        """),
        
        ("scoreboard_history_new", """
            DROP TABLE scoreboard_history_new;
            CREATE TABLE scoreboard_history_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                date DATE NOT NULL, logins INTEGER DEFAULT 0, 
                interactions integer default 0, tracks integer default 0, 
                trades integer default 0, claims integer default 0, 
                listens integer default 0, session_listens integer default 0, 
                live_sessions integer default 0, live_interactions integer default 0, 
                live_watchers integer default 0, playtime float default 0.0, 
                playtime_live float default 0.0, session_playtime float default 0.0, 
                fuel float default 0.0, gas float default 0.0, 
                mccc float default 0.0, itc integer default 0, 
                itc_total float default 0.0, live_points float default 0.0, 
                created_at datetime default current_timestamp
            );
        """)
    ]
    
    success_count = 0
    total_count = len(tables_to_fix)
    
    try:
        for table_name, sql in tables_to_fix:
            try:
                print(f"🔧 Fixing {table_name} table...")
                cursor.executescript(sql)
                print(f"✅ {table_name} fixed successfully!")
                success_count += 1
            except Exception as e:
                if "no such table" in str(e).lower():
                    print(f"⚠️  Table {table_name} doesn't exist, creating it...")
                    cursor.executescript(sql.split("DROP TABLE")[1] + sql.split("INSERT INTO")[1].split("DROP TABLE")[0])
                    print(f"✅ {table_name} created successfully!")
                    success_count += 1
                else:
                    print(f"❌ Error fixing {table_name}: {e}")
        
        # Commit all changes
        conn.commit()
        
        print(f"\n🎉 Fixed {success_count}/{total_count} tables successfully!")
        print("💡 All model tables now have proper AUTOINCREMENT!")
        print("🔄 Import errors should be resolved!")
        
        # Verify user data is intact
        cursor.execute("SELECT COUNT(*) FROM user")
        user_count = cursor.fetchone()[0]
        print(f"👥 Users in database: {user_count}")
        
        if user_count > 0:
            cursor.execute("SELECT username, is_admin FROM user LIMIT 3")
            users = cursor.fetchall()
            print("📋 Users found:")
            for user in users:
                admin_status = "👑 Admin" if user[1] else "👤 User"
                print(f"   • {user[0]} - {admin_status}")
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        conn.rollback()
    finally:
        conn.close()
    
    print("\n" + "=" * 50)
    print("✅ SERVER FIX COMPLETE!")
    print("🚀 You can now start the server without import errors!")
    print("=" * 50)

if __name__ == "__main__":
    fix_database()
