#!/usr/bin/env python3
"""
Quick Database Fix for Production Server
Run this directly on root@152.53.122.73
"""
import os
import sys

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import Flask components
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import models
    from blockchain_models import Track, User, Artist
    
    def fix_database():
        print("🔧 Fixing MusicChain database...")
        
        with app.app_context():
            # Create all tables
            db.create_all()
            print("✅ Database tables created!")
            
            # Verify track table
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            if 'track' in tables:
                columns = inspector.get_columns('track')
                id_col = next(col for col in columns if col['name'] == 'id')
                
                if id_col['primary_key'] and not id_col['nullable']:
                    print("✅ Track.id column is properly configured!")
                    print(f"📊 Database has {len(tables)} tables")
                    return True
                else:
                    print("❌ Track.id configuration issue")
                    return False
            else:
                print("❌ Track table not found")
                return False
    
    if __name__ == "__main__":
        if fix_database():
            print("🎉 Database fix successful!")
            print("🚀 Restart your web server to apply changes")
        else:
            print("❌ Database fix failed!")
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
