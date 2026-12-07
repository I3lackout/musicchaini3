#!/usr/bin/env python3
"""
Complete MariaDB Database Reset
This will drop all tables and recreate them using the app's models
"""
import os
import sys

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import the actual app and db from the project
    from app import app, db
    from sqlalchemy import inspect, text
    
    def reset_mariadb_database():
        print("🔄 Complete MariaDB database reset...")
        
        with app.app_context():
            # Get all table names
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"📊 Found {len(tables)} tables to drop")
            
            # Drop all tables using raw SQL to avoid circular dependency issues
            for table in tables:
                try:
                    db.session.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                    print(f"  🗑️ Dropped table: {table}")
                except Exception as e:
                    print(f"  ⚠️ Error dropping {table}: {e}")
            
            db.session.commit()
            print("✅ All tables dropped")
            
            # Recreate all tables
            print("🔨 Recreating all tables...")
            db.create_all()
            print("✅ All tables created successfully!")
            
            # Verify tables were created
            inspector = inspect(db.engine)
            new_tables = inspector.get_table_names()
            print(f"📊 Total tables created: {len(new_tables)}")
            
            return True
    
    if __name__ == "__main__":
        print("🚀 Starting MariaDB database reset...")
        print("⚠️ This will completely delete all data in the database")
        
        # Reset database
        if reset_mariadb_database():
            print("🎉 MariaDB database reset successful!")
            print("📝 Restart your web server to apply changes")
        else:
            print("❌ Database reset failed!")
            sys.exit(1)
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
