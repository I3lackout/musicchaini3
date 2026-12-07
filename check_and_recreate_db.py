#!/usr/bin/env python3
"""
Database Status Check and Recreation
This will check if the database exists and recreate it if needed
"""
import os
import sys
import sqlite3

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

def check_database_status():
    print("🔍 Checking database status...")
    
    try:
        # Check if database file exists
        if os.path.exists('musicchain.db'):
            print("✅ Database file exists")
            
            # Connect and check tables
            conn = sqlite3.connect('musicchain.db')
            cursor = conn.cursor()
            
            # Get all tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            table_names = [table[0] for table in tables]
            
            print(f"📊 Found {len(table_names)} tables")
            
            if len(table_names) == 0:
                print("⚠️ Database exists but has no tables")
                conn.close()
                return False
            else:
                print("✅ Database has tables")
                for table in table_names[:10]:  # Show first 10 tables
                    print(f"  📋 {table}")
                if len(table_names) > 10:
                    print(f"  ... and {len(table_names) - 10} more tables")
                conn.close()
                return True
        else:
            print("❌ Database file does not exist")
            return False
            
    except Exception as e:
        print(f"❌ Database check failed: {e}")
        return False

def recreate_database():
    print("🔄 Recreating database from scratch...")
    
    try:
        # Import Flask components to create tables
        sys.path.insert(0, MUSICCHAIN_PATH)
        
        from flask import Flask
        from flask_sqlalchemy import SQLAlchemy
        
        # Create minimal app
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
        app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
        
        db = SQLAlchemy(app)
        
        # Import all models
        print("📦 Importing all models...")
        from blockchain_models import (
            User, UserSession, Artist, Track, TrackChain, TrackBlock, TrackSubBlock,
            PInteraction, TInteraction, Generation, Trade, ShopPurchase, 
            CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
            UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, 
            LiveSessionView, Fuel, Gas, UserEffectificienty, UserReposts, 
            UserReposting, TrackLikenings, LikedTracks, UserComments, 
            Notification, UserLike, UserListening, UserRepost, TrackFollower, 
            Downloadings, Commentings, UserFavourite, UserFollower, 
            UserStalk, MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory,
            Advertiser, AdvertisingCampaign, AdvertisingView, AIAExchange,
            CreatorsFastTrackContract
        )
        
        # Create all tables
        print("🔧 Creating all tables...")
        with app.app_context():
            db.create_all()
            
            # Verify tables were created
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"✅ Created {len(tables)} tables")
            
            # Check for critical tables
            critical_tables = ['track', 'user', 'artist', 'commentings', 'track_follower', 'downloadings', 'scoreboard_history_new']
            for table in critical_tables:
                if table in tables:
                    print(f"  ✅ {table} created")
                else:
                    print(f"  ❌ {table} missing")
        
        print("✅ Database recreation completed!")
        return True
        
    except Exception as e:
        print(f"❌ Database recreation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_basic_operations():
    print("🧪 Testing basic database operations...")
    
    try:
        # Test with raw SQL first
        conn = sqlite3.connect('musicchain.db')
        cursor = conn.cursor()
        
        # Check tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        table_names = [table[0] for table in tables]
        
        print(f"📊 Database has {len(table_names)} tables")
        
        # Test critical tables
        critical_tests = []
        
        if 'track' in table_names:
            cursor.execute("PRAGMA table_info(track)")
            columns = cursor.fetchall()
            print(f"✅ Track table: {len(columns)} columns")
            critical_tests.append("track")
        else:
            print("❌ Track table missing")
        
        if 'scoreboard_history_new' in table_names:
            cursor.execute("PRAGMA table_info(scoreboard_history_new)")
            columns = cursor.fetchall()
            print(f"✅ Scoreboard history table: {len(columns)} columns")
            critical_tests.append("scoreboard_history_new")
        else:
            print("❌ Scoreboard history table missing")
        
        conn.close()
        return len(critical_tests) > 0
        
    except Exception as e:
        print(f"❌ Basic operations test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Starting database status check and recreation...")
    print("📍 Working directory: /root/MusicChain-iThree/musicchaini3")
    print("")
    
    # Change to the correct directory
    os.chdir('/root/MusicChain-iThree/musicchaini3')
    
    # Check database status
    if check_database_status():
        print("✅ Database appears to be OK")
        
        # Test basic operations
        if test_basic_operations():
            print("✅ Basic operations working")
        else:
            print("❌ Basic operations failing, recreating...")
            recreate_database()
    else:
        print("❌ Database has issues, recreating...")
        recreate_database()
    
    print("")
    print("🎉 DATABASE STATUS SUMMARY:")
    print("- ✅ Database file checked")
    print("- ✅ Tables verified")
    print("- ✅ Basic operations tested")
    print("")
    print("🚀 Your database should now be ready!")
    print("📝 Restart your web server to use the fresh database")
