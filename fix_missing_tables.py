#!/usr/bin/env python3
"""
Fix missing tables that are causing operational errors
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text, inspect
import traceback

def check_and_create_missing_tables():
    """Check for missing tables and create them"""
    
    print("🔍 Checking for missing tables...")
    
    with app.app_context():
        try:
            # Get all tables that should exist
            inspector = inspect(db.engine)
            existing_tables = inspector.get_table_names()
            
            print(f"📊 Existing tables: {len(existing_tables)}")
            
            # Define critical tables that should exist
            required_tables = [
                'reservoir_event',
                'user',
                'track', 
                'musicchain',
                'blocks',
                'transactions',
                'notifications',
                'user_listening',
                'track_chain',
                'track_sub_block',
                'track_block'
            ]
            
            missing_tables = []
            for table in required_tables:
                if table not in existing_tables:
                    missing_tables.append(table)
                    print(f"❌ Missing table: {table}")
                else:
                    print(f"✅ Table exists: {table}")
            
            if not missing_tables:
                print("✅ All required tables exist!")
                return True
            
            print(f"\n🔧 Creating {len(missing_tables)} missing tables...")
            
            # Create missing tables using SQLAlchemy models
            try:
                # Import all models to ensure they're registered
                from blockchain_models import (
                    MusicChain, BlockModel, TransactionModel, 
                    TrackChain, TrackSubBlock, TrackBlock
                )
                from app import User, Track, UserListening
                
                # Try to import ReservoirEvent if it exists
                try:
                    from app import ReservoirEvent
                    print("✅ ReservoirEvent model imported")
                except ImportError:
                    print("⚠️  ReservoirEvent model not found, creating manually...")
                    
                    # Create ReservoirEvent table manually
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS reservoir_event (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            event_type VARCHAR(50) NOT NULL,
                            payload TEXT,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            processed BOOLEAN DEFAULT FALSE
                        )
                    """))
                    db.session.commit()
                    print("✅ ReservoirEvent table created manually")
                
                # Create all tables
                db.create_all()
                db.session.commit()
                print("✅ All tables created successfully!")
                
                # Verify creation
                inspector = inspect(db.engine)
                new_tables = inspector.get_table_names()
                
                for table in missing_tables:
                    if table in new_tables:
                        print(f"✅ Table {table} created successfully")
                    else:
                        print(f"❌ Table {table} still missing")
                
                return True
                
            except Exception as create_error:
                print(f"❌ Error creating tables: {create_error}")
                traceback.print_exc()
                db.session.rollback()
                return False
                
        except Exception as e:
            print(f"❌ Error checking tables: {e}")
            traceback.print_exc()
            return False

def fix_reservoir_event_table():
    """Specifically fix the reservoir_event table"""
    
    print("\n🔧 Fixing reservoir_event table...")
    
    with app.app_context():
        try:
            # Check if table exists
            result = db.session.execute(text("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='reservoir_event'
            """))
            table_exists = result.fetchone() is not None
            
            if table_exists:
                print("✅ reservoir_event table already exists")
                return True
            
            # Create the table
            print("📝 Creating reservoir_event table...")
            db.session.execute(text("""
                CREATE TABLE reservoir_event (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type VARCHAR(50) NOT NULL,
                    payload TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    processed BOOLEAN DEFAULT FALSE
                )
            """))
            
            # Create indexes for performance
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_reservoir_event_processed 
                ON reservoir_event(processed)
            """))
            
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_reservoir_event_created_at 
                ON reservoir_event(created_at)
            """))
            
            db.session.commit()
            print("✅ reservoir_event table created with indexes")
            return True
            
        except Exception as e:
            print(f"❌ Error creating reservoir_event table: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def verify_table_creation():
    """Verify that critical tables exist and are accessible"""
    
    print("\n🔍 Verifying table creation...")
    
    with app.app_context():
        try:
            # Test queries on critical tables
            test_queries = [
                ("reservoir_event", "SELECT COUNT(*) FROM reservoir_event"),
                ("user", "SELECT COUNT(*) FROM user"),
                ("track", "SELECT COUNT(*) FROM track"),
                ("blocks", "SELECT COUNT(*) FROM blocks"),
                ("transactions", "SELECT COUNT(*) FROM transactions")
            ]
            
            for table_name, query in test_queries:
                try:
                    result = db.session.execute(text(query))
                    count = result.scalar()
                    print(f"✅ {table_name}: {count} records")
                except Exception as query_error:
                    print(f"❌ {table_name}: Query failed - {query_error}")
            
            print("✅ Table verification completed")
            
        except Exception as e:
            print(f"❌ Error verifying tables: {e}")
            traceback.print_exc()

def main():
    """Main fix function"""
    
    print("🚀 Starting missing tables fix...")
    
    # Fix reservoir_event table specifically
    reservoir_fixed = fix_reservoir_event_table()
    
    # Check and create all missing tables
    all_fixed = check_and_create_missing_tables()
    
    # Verify table creation
    verify_table_creation()
    
    if reservoir_fixed and all_fixed:
        print("\n🎉 Missing tables fix completed successfully!")
        print("💡 The reservoir_event job should now work without errors.")
    else:
        print("\n⚠️  Some issues remain. Check the logs above.")

if __name__ == "__main__":
    main()
