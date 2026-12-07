#!/usr/bin/env python3
"""
Simple script to add missing session_id column to trackblock table
"""
import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.exc import OperationalError

def get_database_uri():
    """Get the database URI from environment or default"""
    return os.environ.get(
        "SQLALCHEMY_DATABASE_URI",
        "mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase"
    )

def add_session_id_column():
    """Add session_id column to trackblock table if it doesn't exist"""
    try:
        # Connect to database
        db_uri = get_database_uri()
        engine = create_engine(db_uri)
        
        print(f"🔗 Connecting to database: {db_uri.split('@')[1] if '@' in db_uri else 'local'}")
        
        # Check if trackblock table exists
        inspector = inspect(engine)
        if 'trackblock' not in inspector.get_table_names():
            print("❌ trackblock table does not exist in the database")
            print("📋 Available tables:", inspector.get_table_names())
            return False
        
        # Check if session_id column already exists
        columns = [col['name'] for col in inspector.get_columns('trackblock')]
        
        if 'session_id' in columns:
            print("✅ session_id column already exists in trackblock table")
            return True
        
        print("🔧 Adding session_id column to trackblock table...")
        print("📋 Current columns:", columns)
        
        # Add the column (without foreign key for now to avoid complexity)
        with engine.connect() as conn:
            sql = "ALTER TABLE trackblock ADD COLUMN session_id INT NULL"
            conn.execute(text(sql))
            conn.commit()
        
        print("✅ session_id column added successfully to trackblock table")
        
        # Verify the column was added
        inspector = inspect(engine)
        new_columns = [col['name'] for col in inspector.get_columns('trackblock')]
        print("📋 Updated columns:", new_columns)
        
        return True
        
    except OperationalError as e:
        print(f"❌ Database connection error: {e}")
        return False
    except Exception as e:
        print(f"❌ Error adding session_id column: {e}")
        return False

if __name__ == "__main__":
    print("🔧 Adding session_id column to trackblock table...")
    success = add_session_id_column()
    
    if success:
        print("✅ Database schema update completed successfully!")
    else:
        print("❌ Database schema update failed!")
        sys.exit(1)
