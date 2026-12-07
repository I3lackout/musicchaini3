#!/usr/bin/env python3
"""
Create LiveSessionViewerResource table
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import LiveSessionViewerResource

def create_table():
    with app.app_context():
        try:
            # Create the table
            LiveSessionViewerResource.__table__.create(db.engine, checkfirst=True)
            print("✅ LiveSessionViewerResource table created successfully")
            
            # Check if table exists
            inspector = db.inspect(db.engine)
            if inspector.has_table('live_session_viewer_resource'):
                print("✅ Table exists in database")
                
                # Show columns
                columns = inspector.get_columns('live_session_viewer_resource')
                print("\n📋 Table columns:")
                for col in columns:
                    print(f"  - {col['name']}: {col['type']}")
            else:
                print("❌ Table was not created")
                
        except Exception as e:
            print(f"❌ Error creating table: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    create_table()
