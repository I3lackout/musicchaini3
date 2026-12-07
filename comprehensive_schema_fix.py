#!/usr/bin/env python3
"""
Comprehensive Database Schema Fix for Production Server
Fixes missing columns and schema inconsistencies
"""
import os
import sys

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import Flask components
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect, text
    import sqlite3
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import all models to register them
    from blockchain_models import (
        TrackFollower, Track, User, Artist, MusicChainLog, UserSession, 
        TrackChain, TrackBlock, TrackSubBlock, BlockModel, TransactionModel, 
        PInteraction, TInteraction, Generation, Trade, ShopPurchase, 
        CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
        UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, 
        LiveSessionView, Fuel, Gas, UserEffectificienty, UserReposts, 
        UserReposting, TrackLikenings, LikedTracks, UserComments, 
        Notification, UserLike, UserListening, UserRepost, TrackFollower, 
        Downloadings, Commentings, UserFavourite, UserFollower, UserStalk, 
        MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory,
        Advertiser, AdvertisingCampaign, AdvertisingView, AIAExchange,
        CreatorsFastTrackContract
    )
    
    def fix_database_schema():
        print("🔧 Fixing MusicChain database schema...")
        
        with app.app_context():
            # Get database connection for direct SQL operations
            engine = db.engine
            inspector = inspect(engine)
            
            # Check track_follower table schema
            print("🔍 Checking track_follower table schema...")
            if 'track_follower' in inspector.get_table_names():
                columns = inspector.get_columns('track_follower')
                column_names = [col['name'] for col in columns]
                
                print(f"📊 Current columns: {column_names}")
                
                # Check for missing columns
                required_columns = ['id', 'track_id', 'user_id', 'follower_id', 'followed_id', 'timestamp', 'action', 'count']
                missing_columns = [col for col in required_columns if col not in column_names]
                
                if missing_columns:
                    print(f"⚠️ Missing columns: {missing_columns}")
                    
                    # Add missing columns using raw SQL
                    with engine.connect() as conn:
                        for col in missing_columns:
                            if col == 'follower_id':
                                print("➕ Adding follower_id column...")
                                conn.execute(text("ALTER TABLE track_follower ADD COLUMN follower_id BIGINT"))
                            elif col == 'followed_id':
                                print("➕ Adding followed_id column...")
                                conn.execute(text("ALTER TABLE track_follower ADD COLUMN followed_id BIGINT"))
                            elif col == 'timestamp':
                                print("➕ Adding timestamp column...")
                                conn.execute(text("ALTER TABLE track_follower ADD COLUMN timestamp DATETIME DEFAULT CURRENT_TIMESTAMP"))
                            elif col == 'action':
                                print("➕ Adding action column...")
                                conn.execute(text("ALTER TABLE track_follower ADD COLUMN action VARCHAR(50) DEFAULT 'follow'"))
                            elif col == 'count':
                                print("➕ Adding count column...")
                                conn.execute(text("ALTER TABLE track_follower ADD COLUMN count INTEGER DEFAULT 1"))
                        
                        conn.commit()
                    
                    print("✅ Missing columns added to track_follower table")
                else:
                    print("✅ track_follower table has all required columns")
            else:
                print("❌ track_follower table not found - creating it...")
                db.create_all()
            
            # Verify the fix
            print("🔍 Verifying track_follower schema...")
            inspector = inspect(engine)
            if 'track_follower' in inspector.get_table_names():
                columns = inspector.get_columns('track_follower')
                column_names = [col['name'] for col in columns]
                
                if 'follower_id' in column_names:
                    print("✅ follower_id column exists!")
                    print(f"📊 Final track_follower columns: {column_names}")
                    return True
                else:
                    print("❌ follower_id column still missing")
                    return False
            else:
                print("❌ track_follower table not found")
                return False
    
    def check_all_tables():
        print("📋 Checking all database tables...")
        with app.app_context():
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"📊 Total tables: {len(tables)}")
            
            # Check for critical tables
            critical_tables = ['track', 'track_follower', 'user', 'artist']
            for table in critical_tables:
                if table in tables:
                    print(f"✅ {table} table exists")
                else:
                    print(f"❌ {table} table missing")
    
    if __name__ == "__main__":
        print("🚀 Starting comprehensive database schema fix...")
        
        # Check all tables first
        check_all_tables()
        
        # Fix the schema
        if fix_database_schema():
            print("🎉 Database schema fix successful!")
            print("🚀 Restart your web server to apply changes")
        else:
            print("❌ Database schema fix failed!")
            sys.exit(1)
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
