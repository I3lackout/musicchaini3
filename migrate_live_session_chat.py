#!/usr/bin/env python3
"""
Migration script to create the live_session_chat table
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from blockchain_models import LiveSessionChat, db

def create_live_session_chat_table():
    """Create the live_session_chat table if it doesn't exist"""
    
    app = Flask(__name__)
    
    # Configure database (same as in app.py)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+mysqlconnector://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        try:
            # Check if table exists
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            if 'live_session_chat' not in tables:
                print("🔧 Creating live_session_chat table...")
                
                # Create the table
                LiveSessionChat.__table__.create(db.engine, checkfirst=True)
                
                print("✅ live_session_chat table created successfully!")
                
                # Verify table was created
                tables_after = inspector.get_table_names()
                if 'live_session_chat' in tables_after:
                    print("✅ Table verified in database")
                else:
                    print("❌ Table creation failed")
                    return False
                    
            else:
                print("✅ live_session_chat table already exists")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating table: {e}")
            return False

if __name__ == "__main__":
    success = create_live_session_chat_table()
    sys.exit(0 if success else 1)
