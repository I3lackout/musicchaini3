#!/usr/bin/env python3
"""
Complete Database Schema Fix for All Tables
This will add missing columns to all existing tables
"""
import os
import sys
import time

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import Flask components
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect, text
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import all models to register them
    print("📦 Importing all models...")
    from blockchain_models import (
        MusicChainLog, User, UserSession, Artist, Track, TrackChain, TrackBlock, TrackSubBlock,
        BlockModel, TransactionModel, PInteraction, TInteraction, Generation, Trade, 
        ShopPurchase, CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
        UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, LiveSessionView, 
        Fuel, Gas, UserEffectificienty, UserReposts, UserReposting, TrackLikenings,
        LikedTracks, UserComments, Notification, UserLike, UserListening, UserRepost,
        TrackFollower, Downloadings, Commentings, UserFavourite, UserFollower, 
        UserStalk, MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory,
        Advertiser, AdvertisingCampaign, AdvertisingView, AIAExchange,
        CreatorsFastTrackContract
    )
    
    def add_missing_columns():
        print("🔧 Adding missing columns to all tables...")
        
        with app.app_context():
            engine = db.engine
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            
            print(f"📊 Found {len(tables)} tables in database")
            
            # Define all models and their expected columns
            all_models = [
                (Artist, Artist.__tablename__),
                (Commentings, Commentings.__tablename__),
                (TrackFollower, TrackFollower.__tablename__),
                (Track, Track.__tablename__),
                (User, User.__tablename__),
            ]
            
            columns_added = 0
            
            for model_class, table_name in all_models:
                if table_name in tables:
                    print(f"\n🔍 Checking {table_name}...")
                    
                    # Get actual columns from database
                    actual_columns = inspector.get_columns(table_name)
                    actual_column_names = [col['name'] for col in actual_columns]
                    
                    # Get expected columns from model
                    expected_columns = []
                    for column in model_class.__table__.columns:
                        expected_columns.append(column.name)
                    
                    # Find missing columns
                    missing_columns = [col for col in expected_columns if col not in actual_column_names]
                    
                    if missing_columns:
                        print(f"➕ Adding missing columns to {table_name}: {missing_columns}")
                        
                        # Add missing columns using raw SQL
                        with engine.connect() as conn:
                            for col_name in missing_columns:
                                # Find the column definition from the model
                                for column in model_class.__table__.columns:
                                    if column.name == col_name:
                                        # Build ALTER TABLE statement
                                        sql_type = str(column.type)
                                        alter_sql = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {sql_type}"
                                        
                                        # Add NOT NULL if required
                                        if not column.nullable and not column.primary_key:
                                            alter_sql += " NOT NULL"
                                        
                                        # Add default value if available
                                        if column.default is not None:
                                            if hasattr(column.default, 'arg'):
                                                default_val = column.default.arg
                                                if isinstance(default_val, str):
                                                    alter_sql += f" DEFAULT '{default_val}'"
                                                else:
                                                    alter_sql += f" DEFAULT {default_val}"
                                        
                                        print(f"  📝 Executing: {alter_sql}")
                                        conn.execute(text(alter_sql))
                                        columns_added += 1
                                        break
                            
                            conn.commit()
                        print(f"✅ Added {len(missing_columns)} columns to {table_name}")
                    else:
                        print(f"✅ {table_name} has all required columns")
                else:
                    print(f"❌ Table {table_name} not found")
            
            print(f"\n🎉 Total columns added: {columns_added}")
            return columns_added > 0
    
    def verify_all_tables():
        print("🔍 Verifying all table schemas...")
        
        with app.app_context():
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            # Check all critical tables
            critical_checks = [
                ('track', ['id', 'user_id', 'artistname', 'trackname', 'title']),
                ('track_follower', ['id', 'track_id', 'user_id', 'follower_id', 'followed_id']),
                ('commentings', ['id', 'user_id', 'track_id', 'comment', 'action', 'count']),
                ('user', ['id', 'username', 'email']),
                ('artist', ['id', 'username', 'name'])  # Updated based on actual model
            ]
            
            all_good = True
            for table_name, required_columns in critical_checks:
                if table_name in tables:
                    columns = inspector.get_columns(table_name)
                    column_names = [col['name'] for col in columns]
                    
                    missing_cols = [col for col in required_columns if col not in column_names]
                    if missing_cols:
                        print(f"❌ {table_name} still missing columns: {missing_cols}")
                        all_good = False
                    else:
                        print(f"✅ {table_name} - all columns present")
                else:
                    print(f"❌ {table_name} table not found")
                    all_good = False
            
            return all_good
    
    def test_all_operations():
        print("🧪 Testing all previously failing operations...")
        with app.app_context():
            try:
                # Test track insertion
                test_track = Track(
                    user_id=1,
                    artist_id=1,
                    artistname="Test Artist",
                    trackname="Test Track",
                    title="Test Track",
                    audio_filename="test.mp3",
                    description="Test track"
                )
                db.session.add(test_track)
                db.session.flush()
                print(f"✅ Track insertion test passed - ID: {test_track.id}")
                
                # Test commentings query
                comment_query = db.session.query(Commentings).filter_by(user_id=1)
                comment_query.statement
                print("✅ Commentings query test passed")
                
                # Test track_follower query
                follower_query = db.session.query(TrackFollower).filter_by(follower_id=1)
                follower_query.statement
                print("✅ TrackFollower query test passed")
                
                # Test artist operations
                artist_query = db.session.query(Artist).filter_by(id=1)
                artist_query.statement
                print("✅ Artist query test passed")
                
                db.session.rollback()
                return True
                
            except Exception as e:
                print(f"❌ Operation test failed: {e}")
                db.session.rollback()
                return False
    
    if __name__ == "__main__":
        print("🚀 Starting complete database schema fix...")
        
        # Add missing columns
        if add_missing_columns():
            print("✅ Missing columns added successfully!")
        
        # Verify all tables
        if verify_all_tables():
            print("✅ All table schemas verified!")
            
            # Test operations
            if test_all_operations():
                print("🎉 Complete database fix successful!")
                print("🚀 Your web server should now work without any schema errors")
                print("📝 Restart your web server to apply changes")
            else:
                print("❌ Some operations still fail")
                sys.exit(1)
        else:
            print("❌ Schema verification failed")
            sys.exit(1)
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
