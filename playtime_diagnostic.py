#!/usr/bin/env python3
"""
Diagnostic script to check playtime functionality
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def diagnose_playtime():
    """Diagnose playtime functionality issues"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔍 Playtime Diagnostic")
        print("=" * 50)
        
        # Check tables
        tables = inspector.get_table_names()
        required_tables = [
            'user_listening', 'musicchain', 'musicchain_log', 'notifications',
            'user_like', 'user_repost', 'track_follower', 'downloadings', 
            'commentings', 'i3_subblock', 'blocks', 'transactions'
        ]
        
        print("📋 Table Status:")
        for table in required_tables:
            status = "✅ EXISTS" if table in tables else "❌ MISSING"
            print(f"  {table}: {status}")
        
        # Check user_listening columns if table exists
        if 'user_listening' in tables:
            print("\n📋 user_listening Columns:")
            columns = [col['name'] for col in inspector.get_columns('user_listening')]
            required_columns = [
                'id', 'track_id', 'user_id', 'last_listen_at', 'total_playtime',
                'session_count', 'listenings', 'playtime', 'time_difference',
                'user_given_playtime_specific_track', 'listened_at',
                'paused_pending_playtime', 'last_committed_playtime', 'last_committed_at'
            ]
            
            for col in required_columns:
                status = "✅ EXISTS" if col in columns else "❌ MISSING"
                print(f"  {col}: {status}")
        
        # Test a simple query
        print("\n🧪 Testing Simple Query:")
        try:
            result = engine.execute(text("SELECT COUNT(*) FROM track"))
            track_count = result.scalar()
            print(f"  ✅ Track count: {track_count}")
        except Exception as e:
            print(f"  ❌ Track query failed: {e}")
        
        # Test user_listening query
        if 'user_listening' in tables:
            try:
                result = engine.execute(text("SELECT COUNT(*) FROM user_listening"))
                listening_count = result.scalar()
                print(f"  ✅ User listening count: {listening_count}")
            except Exception as e:
                print(f"  ❌ User listening query failed: {e}")
        
        # Check track table for missing columns
        print("\n📋 Track Table Critical Columns:")
        if 'track' in tables:
            track_columns = [col['name'] for col in inspector.get_columns('track')]
            critical_columns = ['id', 'user_id', 'artist_id', 'chain_head_id', 'playtime', 'listenings']
            
            for col in critical_columns:
                status = "✅ EXISTS" if col in track_columns else "❌ MISSING"
                print(f"  {col}: {status}")
        
        print("\n🎯 Recommendations:")
        missing_tables = [t for t in required_tables if t not in tables]
        if missing_tables:
            print(f"  ⚠️ Run comprehensive_playtime_fix.py to create: {missing_tables}")
        else:
            print("  ✅ All required tables exist")
        
        # Check if we can test the playtime route
        if 'user_listening' in tables and 'track' in tables:
            print("  ✅ Ready to test playtime functionality")
        else:
            print("  ❌ Missing critical tables for playtime")

if __name__ == "__main__":
    diagnose_playtime()
