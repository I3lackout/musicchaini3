#!/usr/bin/env python3
"""
Test script to manually trigger metric capture and debug issues
"""
import sys
import os
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

# Set up environment
os.environ['FLASK_ENV'] = 'development'

from app import app, db, capture_metric_snapshot
from blockchain_models import MetricSnapshotSecond

with app.app_context():
    try:
        print("🧪 Testing metric capture...")
        
        # Try to capture a snapshot
        snapshot = capture_metric_snapshot(user_id=1)
        
        if snapshot:
            print(f"✅ Snapshot created successfully!")
            print(f"   ID: {snapshot.id}")
            print(f"   Timestamp: {snapshot.timestamp}")
            print(f"   Active Listeners: {snapshot.active_listeners}")
            print(f"   Blockchain Validated: {snapshot.blockchain_validated}")
        else:
            print("❌ Snapshot creation returned None")
            
        # Check if snapshots exist in database
        count = db.session.query(MetricSnapshotSecond).count()
        print(f"📊 Total snapshots in database: {count}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
