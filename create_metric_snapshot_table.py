#!/usr/bin/env python3

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)

# Database configuration
preferred_db = os.getenv("DATABASE_URL", 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase')
app.config['SQLALCHEMY_DATABASE_URI'] = preferred_db
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Define the MetricSnapshotSecond model
class MetricSnapshotSecond(db.Model):
    __tablename__ = 'metric_snapshot_second'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    
    # Global Listeners
    active_listeners = db.Column(db.Integer, default=0)
    current_sessions = db.Column(db.Integer, default=0)
    active_tracks = db.Column(db.Integer, default=0)
    global_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # User Resources (current user specific)
    user_mccc_flow = db.Column(db.Numeric(20, 10), default=0)
    user_fuel_flow = db.Column(db.Numeric(20, 10), default=0)
    user_gas_flow = db.Column(db.Numeric(20, 10), default=0)
    user_net_resources = db.Column(db.Numeric(20, 10), default=0)
    
    # Listenings (current user specific)
    your_current_listeners = db.Column(db.Integer, default=0)
    your_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # TIAS
    live_interactions_per_min = db.Column(db.Integer, default=0)
    live_likes_per_min = db.Column(db.Integer, default=0)
    live_boosts_per_min = db.Column(db.Integer, default=0)
    live_follows_per_min = db.Column(db.Integer, default=0)
    live_downloads_per_min = db.Column(db.Integer, default=0)
    live_comments_per_min = db.Column(db.Integer, default=0)
    
    # PIAS
    playlist_likes_per_min = db.Column(db.Integer, default=0)
    playlist_follows_per_min = db.Column(db.Integer, default=0)
    playlist_favourites_per_min = db.Column(db.Integer, default=0)
    playlist_boosts_per_min = db.Column(db.Integer, default=0)
    
    # SIAS
    system_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_per_min = db.Column(db.Integer, default=0)
    resource_updates_per_min = db.Column(db.Integer, default=0)
    
    # System Calls
    api_calls_per_min = db.Column(db.Integer, default=0)
    db_queries_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_sys_per_min = db.Column(db.Integer, default=0)
    resource_updates_sys_per_min = db.Column(db.Integer, default=0)
    
    # Ads & AIAS
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # Blockchain validation fields
    blockchain_validated = db.Column(db.Boolean, default=False)
    validation_timestamp = db.Column(db.DateTime, nullable=True)
    
    user_id = db.Column(db.BigInteger, nullable=True, index=True)  # Foreign key constraint removed to avoid dependency issues

if __name__ == '__main__':
    with app.app_context():
        print("Creating metric_snapshot_second table...")
        try:
            # Create the table
            MetricSnapshotSecond.__table__.create(bind=db.engine, checkfirst=True)
            print("✅ Table created successfully!")
            
            # Check if table exists
            result = db.session.execute(text("SHOW TABLES LIKE 'metric_snapshot_second'"))
            if result.fetchone():
                print("✅ Table exists in database!")
            else:
                print("❌ Table was not created!")
                
        except Exception as e:
            print(f"❌ Error creating table: {e}")
            sys.exit(1)
