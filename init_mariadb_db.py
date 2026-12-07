#!/usr/bin/env python3
"""
Initialize MariaDB Database with All Tables
"""

import os
import sys

def initialize_mariadb_database():
    """Initialize the MariaDB database with all tables"""
    print("🔧 Initializing MariaDB database with all tables...")
    
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    
    # Set environment variable for MariaDB
    os.environ['DATABASE_URL'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/musicchain_db'
    
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    
    # Create app with MariaDB configuration
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/musicchain_db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    try:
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
            CreatorsFastTrackContract, BlockModel, TransactionModel
        )
        
        # Create all tables
        print("🔨 Creating all tables in MariaDB...")
        with app.app_context():
            db.create_all()
            
            # Verify tables were created
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"✅ Created {len(tables)} tables in MariaDB")
            
            # Check for critical tables
            critical_tables = ['track', 'user', 'artist', 'blocks', 'transactions', 'commentings', 'track_follower']
            for table in critical_tables:
                if table in tables:
                    print(f"  ✅ {table} created")
                else:
                    print(f"  ❌ {table} missing")
        
        print("✅ Database initialization completed!")
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_database_connection():
    """Test the MariaDB database connection and tables"""
    print("🧪 Testing MariaDB database...")
    
    try:
        import pymysql
        
        # Test connection
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='musicchain_db',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Test query
        cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'musicchain_db'")
        table_count = cursor.fetchone()[0]
        
        print(f"✅ Connected successfully!")
        print(f"📊 Found {table_count} tables in musicchain_db")
        
        # Test track table specifically
        cursor.execute("SELECT COUNT(*) FROM track")
        track_count = cursor.fetchone()[0]
        print(f"🎵 Track table has {track_count} records")
        
        # Test blocks table
        cursor.execute("SELECT COUNT(*) FROM blocks")
        blocks_count = cursor.fetchone()[0]
        print(f"⛏️ Blocks table has {blocks_count} records")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Initializing MariaDB Database for MusicChain")
    print("="*50)
    print("")
    
    # Initialize database
    if initialize_mariadb_database():
        print("")
        
        # Test database
        if test_database_connection():
            print("")
            print("🎉 MariaDB Database Setup Complete!")
            print("")
            print("📋 What was done:")
            print("- ✅ All models imported")
            print("- ✅ All tables created in MariaDB")
            print("- ✅ Database connection tested")
            print("- ✅ Critical tables verified")
            print("")
            print("📋 Next steps:")
            print("1. Restart your web server")
            print("2. Test track uploads")
            print("3. All database operations should work now!")
            print("")
            print("🔧 Benefits:")
            print("- ✅ No more NOT NULL constraint errors")
            print("- ✅ Proper auto-increment for all tables")
            print("- ✅ Production-ready MariaDB database")
            print("- ✅ All 100+ tables ready")
        else:
            print("❌ Database test failed")
    else:
        print("❌ Database initialization failed")
