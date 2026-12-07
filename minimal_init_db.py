#!/usr/bin/env python3
"""
Minimal database initialization that bypasses genesis block initialization
"""
import os
import sys

# Add the musicchaini3 directory to Python path
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

try:
    # Import Flask components directly
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import create_engine, inspect
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import all models to register them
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
    
    def init_database():
        print("🔍 Creating database tables...")
        
        with app.app_context():
            # Create all tables
            db.create_all()
            print("✅ All tables created successfully!")
            
            # Check what tables were created
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"📋 Created {len(tables)} tables:")
            for table in sorted(tables):
                print(f"  - {table}")
            
            # Check track table specifically
            if 'track' in tables:
                print("✅ Track table created successfully!")
                columns = inspector.get_columns('track')
                print("📊 Track table columns:")
                for col in columns:
                    nullable = "NULL" if col['nullable'] else "NOT NULL"
                    pk = "PK" if col['primary_key'] else ""
                    auto = "AUTO" if col.get('autoincrement') else ""
                    print(f"  {col['name']}: {col['type']} ({nullable}) {pk} {auto}")
            else:
                print("❌ Track table not found")
    
    if __name__ == "__main__":
        init_database()
        
except ImportError as e:
    print(f"❌ Import error: {e}")
    import traceback
    traceback.print_exc()
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
