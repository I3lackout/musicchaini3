#!/usr/bin/env python3
"""
Test script to verify APScheduler is working
"""
import sys
import os
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

os.environ['FLASK_ENV'] = 'development'

from app import app, scheduler
from blockchain_models import MetricSnapshotSecond

with app.app_context():
    try:
        print("🧪 Testing APScheduler...")
        
        # Check if scheduler is running
        print(f"Scheduler running: {scheduler.running}")
        print(f"Scheduler jobs: {len(scheduler.get_jobs())}")
        
        # List all jobs
        for job in scheduler.get_jobs():
            print(f"  - {job.id}: {job.next_run_time}")
        
        # Manually trigger a scheduler job
        print("\n🔧 Manually triggering metric capture...")
        scheduler.run_job('capture_metrics_job')
        
        # Check if snapshot was created
        count = MetricSnapshotSecond.query.filter(
            MetricSnapshotSecond.timestamp >= func.date_sub(func.now(), text('INTERVAL 10 SECOND'))
        ).count()
        print(f"📊 Snapshots created in last 10 seconds: {count}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
