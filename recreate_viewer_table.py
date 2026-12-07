#!/usr/bin/env python3
"""
Recreate LiveSessionViewerResource table to match model
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import LiveSessionViewerResource

def recreate_table():
    with app.app_context():
        try:
            # Drop the table if it exists
            print("🗑️ Dropping existing table...")
            LiveSessionViewerResource.__table__.drop(db.engine, checkfirst=True)
            
            # Create the table again
            print("📦 Creating table from model...")
            LiveSessionViewerResource.__table__.create(db.engine, checkfirst=True)
            print("✅ Table recreated successfully")
            
            # Verify columns
            inspector = db.inspect(db.engine)
            columns = inspector.get_columns('live_session_viewer_resource')
            print("\n📋 Updated table columns:")
            for col in columns:
                print(f"  - {col['name']}: {col['type']}")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    recreate_table()
