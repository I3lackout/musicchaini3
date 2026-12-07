#!/usr/bin/env python3
"""
Create LiveSessionChat table for SIA chat integration
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from blockchain_models import LiveSessionChat

def create_chat_table():
    """Create the live_session_chat table"""
    with app.app_context():
        try:
            # Create the table
            LiveSessionChat.__table__.create(db.engine, checkfirst=True)
            print("✅ LiveSessionChat table created successfully!")
            
            # Verify table exists
            result = db.session.execute("""
                SELECT COUNT(*) as table_exists 
                FROM information_schema.tables 
                WHERE table_name = 'live_session_chat'
            """).fetchone()
            
            if result and result.table_exists > 0:
                print("✅ Table verification successful!")
                print(f"📊 Table 'live_session_chat' exists and is ready")
            else:
                print("❌ Table verification failed!")
                
        except Exception as e:
            print(f"❌ Error creating chat table: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    create_chat_table()
