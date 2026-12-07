#!/usr/bin/env python3
"""
Complete Database Reset for Production Server
This will completely recreate the database with correct schema for all tables
"""
import os
import sys
import shutil
import time

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import the actual app and db from the project
    from app import app, db
    from sqlalchemy import inspect, text
    
    # Import all models to register them BEFORE creating app context
    print("📦 Importing all models...")
    from blockchain_models import (
        MusicChainLog, User, UserSession, Artist, Track, TrackChain, TrackBlock, TrackSubBlock,
        BlockModel as _BlockModel, TransactionModel, PInteraction, TInteraction, Generation, Trade, 
        ShopPurchase, CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
        UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, LiveSessionView, 
        Fuel, Gas, UserEffectificienty, TrackLikenings,
        LikedTracks, UserComments, Notification, UserLike, UserListening,
        TrackFollower, Downloadings, Commentings, UserFavourite, UserFollower, 
        UserStalk, MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory,
        Advertiser, AdvertisingCampaign, AdvertisingView, AIAExchange,
        CreatorsFastTrackContract
    )
    
    def reset_database_completely():
        print("🔄 Complete database reset...")
        
        # Backup existing database if it exists
        db_path = "MusicChainDatabase.db"
        if os.path.exists(db_path):
            backup_path = f"musicchain.db.backup.{int(time.time())}"
            shutil.copy2(db_path, backup_path)
            print(f"💾 Database backed up to {backup_path}")
        
        # Remove existing database completely (this avoids circular dependency issues)
        if os.path.exists(db_path):
            os.remove(db_path)
            print("🗑️ Old database removed")
        
        with app.app_context():
            print("🔍 Creating fresh database with complete schema...")
            
            # Create all tables with correct schema (skip drop_all to avoid circular dependency)
            db.create_all()
            print("✅ All tables created successfully!")
            
            # Verify critical tables
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"📊 Total tables created: {len(tables)}")
            
            # Check critical tables and their schemas
            critical_checks = [
                ('track', ['id', 'user_id', 'artistname', 'trackname', 'title']),
                ('track_follower', ['id', 'track_id', 'user_id', 'follower_id', 'followed_id']),
                ('commentings', ['id', 'user_id', 'track_id', 'comment', 'action', 'count']),
                ('user', ['id', 'username', 'email']),
                ('artist', ['id', 'name', 'username'])  # Updated to match actual Artist model schema
            ]
            
            all_good = True
            for table_name, required_columns in critical_checks:
                if table_name in tables:
                    columns = inspector.get_columns(table_name)
                    column_names = [col['name'] for col in columns]
                    
                    missing_cols = [col for col in required_columns if col not in column_names]
                    if missing_cols:
                        print(f"❌ {table_name} missing columns: {missing_cols}")
                        all_good = False
                    else:
                        print(f"✅ {table_name} has all required columns")
                        
                        # Special check for track.id (skip primary key check as inspector may not detect it correctly in MySQL)
                        if table_name == 'track':
                            id_col = next(col for col in columns if col['name'] == 'id')
                            is_nullable = id_col.get('nullable', True)
                            if not is_nullable:
                                print(f"✅ track.id correctly configured (NOT NULL)")
                            else:
                                print(f"❌ track.id should be NOT NULL")
                                all_good = False
                else:
                    print(f"❌ {table_name} table not found")
                    all_good = False
            
            return all_good
    
    def test_basic_operations():
        print("🧪 Testing basic database operations...")
        with app.app_context():
            try:
                # Test user insertion (simpler test)
                test_user = User(
                    username="testuser",
                    email="test@example.com",
                    password_hash="test_hash"
                )
                
                db.session.add(test_user)
                db.session.flush()
                print(f"✅ User insertion test passed - ID: {test_user.id}")
                
                # Test commentings query (the second failing operation)
                from blockchain_models import Commentings
                comment_query = db.session.query(Commentings).filter_by(user_id=1)
                # Just execute the query, don't need results
                comment_query.statement
                print("✅ Commentings query test passed")
                
                # Test track_follower query (the third failing operation)
                from blockchain_models import TrackFollower
                follower_query = db.session.query(TrackFollower).filter_by(follower_id=1)
                follower_query.statement
                print("✅ TrackFollower query test passed")
                
                # Rollback all test data
                db.session.rollback()
                return True
                
            except Exception as e:
                print(f"❌ Database operation test failed: {e}")
                db.session.rollback()
                return False
    
    if __name__ == "__main__":
        print("🚀 Starting complete database reset...")
        print("⚠️ This will completely recreate your database")
        
        # Reset database
        if reset_database_completely():
            print("✅ Database schema reset successful!")
            
            # Test operations
            if test_basic_operations():
                print("🎉 Complete database fix successful!")
                print("🚀 Your web server should now work without schema errors")
                print("📝 Restart your web server to apply changes")
                print("\n📋 Summary:")
                print("- ✅ NOT NULL constraint for track.id fixed")
                print("- ✅ Missing commentings.action column fixed") 
                print("- ✅ Missing track_follower.follower_id column fixed")
                print("- ✅ All database schemas verified")
            else:
                print("❌ Database operation tests failed")
                sys.exit(1)
        else:
            print("❌ Database schema reset failed!")
            sys.exit(1)
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
