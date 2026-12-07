#!/usr/bin/env python3
"""
Simple database initialization script
"""
import os
import sys

# Add the musicchaini3 directory to Python path
sys.path.insert(0, '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

try:
    # Import Flask app and db first
    from app import app, db
    
    def init_database():
        with app.app_context():
            print("🔍 Creating database tables...")
            
            # Create all tables without running app initialization code
            db.create_all()
            print("✅ All tables created successfully!")
            
            # Check what tables were created
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"📋 Created tables: {len(tables)}")
            for table in sorted(tables):
                print(f"  - {table}")
            
            # Check track table specifically
            if 'track' in tables:
                print("✅ Track table created successfully!")
                columns = inspector.get_columns('track')
                print("📊 Track table columns:")
                for col in columns:
                    nullable = "NULL" if col['nullable'] else "NOT NULL"
                    pk = "PK" if col['primary_key'] else ""
                    auto = "AUTO" if col.get('autoincrement') else ""
                    print(f"  {col['name']}: {col['type']} ({nullable}) {pk} {auto}")
            else:
                print("❌ Track table not found")
    
    if __name__ == "__main__":
        init_database()
        
except ImportError as e:
    print(f"❌ Import error: {e}")
    import traceback
    traceback.print_exc()
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
