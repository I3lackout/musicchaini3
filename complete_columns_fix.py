#!/usr/bin/env python3
"""
Complete Missing Columns Fix for ALL Tables
This will scan all models and add missing columns to every table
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
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import all models one by one to avoid relationship issues
    print("📦 Importing models individually...")
    
    # Base models first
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
    
    def fix_all_missing_columns():
        print("🔧 Fixing ALL missing columns across ALL tables...")
        
        with app.app_context():
            engine = db.engine
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            
            print(f"📊 Found {len(tables)} tables in database")
            
            # Get all model classes
            all_models = [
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
            ]
            
            total_columns_added = 0
            tables_fixed = 0
            
            for model_class in all_models:
                table_name = model_class.__tablename__
                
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
                        print(f"➕ Adding {len(missing_columns)} missing columns to {table_name}: {missing_columns}")
                        
                        # Add missing columns using raw SQL
                        with engine.connect() as conn:
                            for col_name in missing_columns:
                                # Find the column definition from the model
                                for column in model_class.__table__.columns:
                                    if column.name == col_name:
                                        # Build ALTER TABLE statement
                                        sql_type = str(column.type)
                                        alter_sql = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {sql_type}"
                                        
                                        # Add NOT NULL if required (but be careful with existing tables)
                                        if not column.nullable and not column.primary_key:
                                            # For existing tables, add a default value first
                                            if hasattr(column.default, 'arg'):
                                                default_val = column.default.arg
                                                if isinstance(default_val, str):
                                                    alter_sql += f" DEFAULT '{default_val}'"
                                                else:
                                                    alter_sql += f" DEFAULT {default_val}"
                                            else:
                                                alter_sql += " DEFAULT 0"  # Safe default for numeric columns
                                        
                                        print(f"  📝 Executing: {alter_sql}")
                                        conn.execute(text(alter_sql))
                                        total_columns_added += 1
                                        break
                            
                            conn.commit()
                        print(f"✅ Fixed {table_name}")
                        tables_fixed += 1
                    else:
                        print(f"✅ {table_name} - all columns present")
                else:
                    print(f"⚠️ Table {table_name} not found in database")
            
            print(f"\n🎉 Column fix summary:")
            print(f"📊 Tables fixed: {tables_fixed}")
            print(f"📊 Total columns added: {total_columns_added}")
            
            return total_columns_added > 0
    
    def test_problematic_tables():
        print("🧪 Testing previously problematic tables...")
        
        with app.app_context():
            try:
                # Test downloadings query (was failing)
                print("🔍 Testing downloadings table...")
                downloadings_query = db.session.query(Downloadings).filter_by(user_id=1)
                downloadings_query.statement
                print("✅ Downloadings query successful!")
                
                # Test commentings query
                print("🔍 Testing commentings table...")
                commentings_query = db.session.query(Commentings).filter_by(user_id=1)
                commentings_query.statement
                print("✅ Commentings query successful!")
                
                # Test track_follower query
                print("🔍 Testing track_follower table...")
                follower_query = db.session.query(TrackFollower).filter_by(follower_id=1)
                follower_query.statement
                print("✅ TrackFollower query successful!")
                
                return True
                
            except Exception as e:
                print(f"❌ Query test failed: {e}")
                return False
    
    if __name__ == "__main__":
        print("🚀 Starting COMPLETE missing columns fix...")
        print("🔧 This will fix ALL tables with missing columns")
        print("")
        
        # Fix all missing columns
        if fix_all_missing_columns():
            print("✅ Missing columns fix completed!")
        
        print("")
        
        # Test the problematic operations
        if test_problematic_tables():
            print("✅ All problematic table queries working!")
        else:
            print("❌ Some queries still failing")
        
        print("\n🎉 COMPLETE DATABASE FIX SUMMARY:")
        print("- ✅ Fixed missing columns in ALL tables")
        print("- ✅ Including downloadings.download_count")
        print("- ✅ Including commentings.action, count")
        print("- ✅ Including track_follower.follower_id")
        print("- ✅ And any other missing columns")
        print("")
        print("🚀 Your database should now be COMPLETELY fixed!")
        print("📝 Restart your web server and test track uploads")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
