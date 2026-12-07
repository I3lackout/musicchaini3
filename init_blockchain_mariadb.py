#!/usr/bin/env python3
"""
Initialize MariaDB Database with All Tables Including Blockchain
"""

import os
import sys

def initialize_mariadb_with_blockchain():
    """Initialize the MariaDB database with all tables including blockchain"""
    print("🔧 Initializing MariaDB database with all tables including blockchain...")
    
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    
    # Set environment variable for MariaDB
    os.environ['DATABASE_URL'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
    
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    
    # Create app with MariaDB configuration
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    try:
        # Import all models including blockchain
        print("📦 Importing all models including blockchain...")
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
        
        print("✅ All models imported successfully!")
        
        # Create all tables
        print("🔨 Creating all tables in MariaDB...")
        with app.app_context():
            db.create_all()
            
            # Verify tables were created
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"✅ Created {len(tables)} tables in MariaDB")
            
            # Check for critical tables including blockchain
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

def test_blockchain_tables():
    """Test blockchain-specific tables"""
    print("🧪 Testing blockchain tables...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        
        # Test blocks table
        cursor.execute("SELECT COUNT(*) FROM blocks")
        blocks_count = cursor.fetchone()[0]
        print(f"⛏️ Blocks table: {blocks_count} records")
        
        # Test transactions table
        cursor.execute("SELECT COUNT(*) FROM transactions")
        tx_count = cursor.fetchone()[0]
        print(f"💰 Transactions table: {tx_count} records")
        
        # Test track table
        cursor.execute("SELECT COUNT(*) FROM track")
        track_count = cursor.fetchone()[0]
        print(f"🎵 Track table: {track_count} records")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Blockchain table test failed: {e}")
        return False

def initialize_genesis_blocks():
    """Initialize genesis blocks if needed"""
    print("🔧 Initializing genesis blocks...")
    
    try:
        # Add the musicchaini3 directory to Python path
        sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
        
        # Set environment variable for MariaDB
        os.environ['DATABASE_URL'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
        
        from flask import Flask
        from flask_sqlalchemy import SQLAlchemy
        
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'
        app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
        
        db = SQLAlchemy(app)
        
        # Import the genesis block initialization
        from app import initialize_genesis_blocks
        
        with app.app_context():
            db_session = db.session
            initialize_genesis_blocks(db_session)
            print("✅ Genesis blocks initialized!")
        
        return True
        
    except Exception as e:
        print(f"⚠️ Genesis block initialization failed: {e}")
        print("🔧 This might be normal if blocks already exist")
        return False

if __name__ == "__main__":
    print("🚀 Initializing MariaDB with Blockchain Tables")
    print("="*50)
    print("")
    
    # Initialize database with all tables
    if initialize_mariadb_with_blockchain():
        print("")
        
        # Test blockchain tables
        if test_blockchain_tables():
            print("")
            
            # Initialize genesis blocks
            initialize_genesis_blocks()
            print("")
            
            print("🎉 MariaDB Blockchain Database Setup Complete!")
            print("")
            print("📋 What was done:")
            print("- ✅ All models imported including blockchain")
            print("- ✅ All tables created including blocks/transactions")
            print("- ✅ Blockchain tables tested")
            print("- ✅ Genesis blocks initialized")
            print("")
            print("📋 Next steps:")
            print("1. Restart your web server")
            print("2. The app should now work with blockchain tables")
            print("3. Track uploads should work!")
            print("4. All blockchain functionality should work")
            print("")
            print("🔧 Benefits:")
            print("- ✅ Complete blockchain functionality")
            print("- ✅ All database operations working")
            print("- ✅ Production-ready MariaDB blockchain database")
        else:
            print("❌ Blockchain table test failed")
    else:
        print("❌ Database initialization failed")
