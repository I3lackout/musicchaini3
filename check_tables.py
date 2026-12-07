#!/usr/bin/env python3
"""
Table checker for MusicChain database
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def check_all_tables():
    """Check what tables exist in the database"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        # Get all tables that should exist according to SQLAlchemy metadata
        expected_tables = set(db.metadata.tables.keys())
        
        # Get all tables that actually exist in the database
        existing_tables = set(inspector.get_table_names())
        
        print("🔍 MusicChain Database Table Check")
        print("=" * 50)
        
        print(f"\n📊 Expected tables (SQLAlchemy models): {len(expected_tables)}")
        for table in sorted(expected_tables):
            status = "✅" if table in existing_tables else "❌"
            print(f"  {status} {table}")
        
        print(f"\n📋 Existing tables (in database): {len(existing_tables)}")
        for table in sorted(existing_tables):
            print(f"  ✅ {table}")
        
        print(f"\n❌ Missing tables: {len(expected_tables - existing_tables)}")
        for table in sorted(expected_tables - existing_tables):
            print(f"  ❌ {table}")
        
        print(f"\n🎯 Success rate: {len(existing_tables & expected_tables)}/{len(expected_tables)} tables created")
        
        # Check specific important tables
        important_tables = ['user', 'track', 'blocks', 'transactions', 'notifications', 't_interaction', 'p_interaction']
        print(f"\n🔥 Important tables status:")
        for table in important_tables:
            status = "✅" if table in existing_tables else "❌"
            print(f"  {status} {table}")

if __name__ == "__main__":
    check_all_tables()
