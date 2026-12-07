#!/usr/bin/env python3
"""
Database initialization script
"""
import os
import sys

# Add the current directory to Python path
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

try:
    # Import the Flask app and models
    from app import app, db
    from blockchain_models import Track, User, Artist
    
    def init_database():
        with app.app_context():
            print("🔍 Creating database tables...")
            
            # Create all tables
            db.create_all()
            print("✅ All tables created successfully!")
            
            # Check if track table now exists
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"📋 Available tables: {tables}")
            
            if 'track' in tables:
                print("✅ Track table created successfully!")
                
                # Get track table columns
                columns = inspector.get_columns('track')
                print("📊 Track table columns:")
                for col in columns:
                    nullable = "NULL" if col['nullable'] else "NOT NULL"
                    pk = "PK" if col['primary_key'] else ""
                    print(f"  {col['name']}: {col['type']} ({nullable}) {pk}")
            else:
                print("❌ Track table still not found")
    
    if __name__ == "__main__":
        init_database()
        
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running this from the correct directory")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
