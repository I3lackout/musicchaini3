#!/usr/bin/env python3
"""
Stream Interaction Database Migration Script
Combines and implements both SQL scripts for proper stream_interaction table setup
"""

import sqlite3
import os
import sys
from datetime import datetime
from pathlib import Path

class StreamInteractionMigration:
    def __init__(self, db_path=None):
        """Initialize migration with database path"""
        if db_path is None:
            # Default to MusicChain database
            self.db_path = "/home/michael/CascadeProjects/MusicChain-iThree/musicchaini3/MusicChainDatabase.db"
        else:
            self.db_path = db_path
        
        self.backup_path = f"{self.db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
    def check_table_exists(self, conn, table_name):
        """Check if table exists in database"""
        cursor = conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name=?
        """, (table_name,))
        return cursor.fetchone() is not None
    
    def check_column_exists(self, conn, table_name, column_name):
        """Check if column exists in table"""
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = [row[1] for row in cursor.fetchall()]
        return column_name in columns
    
    def get_table_schema(self, conn, table_name):
        """Get current table schema"""
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table_name})")
        return cursor.fetchall()
    
    def backup_database(self):
        """Create backup of database before migration"""
        if os.path.exists(self.db_path):
            print(f"🔄 Creating backup: {self.backup_path}")
            import shutil
            shutil.copy2(self.db_path, self.backup_path)
            print("✅ Backup created successfully")
        else:
            print(f"⚠️ Database file not found: {self.db_path}")
            return False
        return True
    
    def add_missing_columns(self, conn):
        """Add missing columns to existing stream_interaction table"""
        print("📋 Adding missing columns to stream_interaction table...")
        
        columns_to_add = [
            ("mccc_delta", "DECIMAL(20,8) DEFAULT 0"),
            ("fuel_delta", "DECIMAL(20,8) DEFAULT 0"), 
            ("gas_delta", "DECIMAL(20,8) DEFAULT 0"),
            ("points", "REAL DEFAULT 0.0"),
            ("metadata_json", "TEXT DEFAULT NULL")
        ]
        
        for column_name, column_def in columns_to_add:
            if not self.check_column_exists(conn, 'stream_interaction', column_name):
                try:
                    sql = f"ALTER TABLE stream_interaction ADD COLUMN {column_name} {column_def}"
                    print(f"   Adding column: {column_name}")
                    conn.execute(sql)
                    print(f"   ✅ Added {column_name}")
                except sqlite3.Error as e:
                    print(f"   ❌ Error adding {column_name}: {e}")
                    return False
            else:
                print(f"   ⏭️ Column {column_name} already exists")
        
        return True
    
    def recreate_table(self, conn):
        """Drop and recreate stream_interaction table with correct schema"""
        print("🔄 Recreating stream_interaction table with correct schema...")
        
        # Drop existing table
        try:
            conn.execute("DROP TABLE IF EXISTS stream_interaction")
            print("   ✅ Dropped existing table")
        except sqlite3.Error as e:
            print(f"   ❌ Error dropping table: {e}")
            return False
        
        # Create new table with correct schema
        create_table_sql = """
        CREATE TABLE stream_interaction (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            action VARCHAR(50) NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            metadata_json TEXT DEFAULT NULL,
            mccc_delta DECIMAL(20,8) DEFAULT 0,
            fuel_delta DECIMAL(20,8) DEFAULT 0,
            gas_delta DECIMAL(20,8) DEFAULT 0,
            points REAL DEFAULT 0.0,
            FOREIGN KEY (session_id) REFERENCES live_session (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE CASCADE
        )
        """
        
        try:
            conn.execute(create_table_sql)
            print("   ✅ Created new table with correct schema")
        except sqlite3.Error as e:
            print(f"   ❌ Error creating table: {e}")
            return False
        
        # Create indexes
        indexes = [
            "CREATE INDEX idx_stream_interaction_session_id ON stream_interaction(session_id)",
            "CREATE INDEX idx_stream_interaction_user_id ON stream_interaction(user_id)",
            "CREATE INDEX idx_stream_interaction_timestamp ON stream_interaction(timestamp)"
        ]
        
        for index_sql in indexes:
            try:
                conn.execute(index_sql)
                print(f"   ✅ Created index")
            except sqlite3.Error as e:
                print(f"   ⚠️ Warning: Could not create index: {e}")
        
        return True
    
    def validate_table(self, conn):
        """Validate that table has correct schema"""
        print("🔍 Validating table schema...")
        
        schema = self.get_table_schema(conn, 'stream_interaction')
        required_columns = {
            'id', 'session_id', 'user_id', 'action', 'timestamp',
            'metadata_json', 'mccc_delta', 'fuel_delta', 'gas_delta', 'points'
        }
        
        existing_columns = {row[1] for row in schema}
        
        if not required_columns.issubset(existing_columns):
            missing = required_columns - existing_columns
            print(f"   ❌ Missing columns: {missing}")
            return False
        
        print("   ✅ Table schema is valid")
        return True
    
    def run_migration(self, force_recreate=False):
        """Run the complete migration process"""
        print(f"🚀 Starting Stream Interaction Migration")
        print(f"📁 Database: {self.db_path}")
        print(f"⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("-" * 60)
        
        # Check if database exists
        if not os.path.exists(self.db_path):
            print(f"❌ Database not found: {self.db_path}")
            return False
        
        # Create backup
        if not self.backup_database():
            return False
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("BEGIN TRANSACTION")
                
                # Check if table exists
                table_exists = self.check_table_exists(conn, 'stream_interaction')
                
                if table_exists and not force_recreate:
                    print("📋 Stream interaction table exists, adding missing columns...")
                    success = self.add_missing_columns(conn)
                else:
                    if force_recreate:
                        print("🔄 Force recreating table...")
                    else:
                        print("📋 Creating new stream interaction table...")
                    success = self.recreate_table(conn)
                
                if success:
                    # Validate the result
                    if self.validate_table(conn):
                        conn.commit()
                        print("✅ Migration completed successfully!")
                        print(f"💾 Backup saved as: {self.backup_path}")
                        return True
                    else:
                        conn.rollback()
                        print("❌ Validation failed, changes rolled back")
                        return False
                else:
                    conn.rollback()
                    print("❌ Migration failed, changes rolled back")
                    return False
                    
        except sqlite3.Error as e:
            print(f"❌ Database error: {e}")
            return False
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return False
    
    def rollback(self):
        """Rollback to backup database"""
        if os.path.exists(self.backup_path):
            print(f"🔄 Rolling back to backup: {self.backup_path}")
            import shutil
            shutil.copy2(self.backup_path, self.db_path)
            print("✅ Rollback completed")
            return True
        else:
            print("❌ No backup found for rollback")
            return False

def main():
    """Main function to run migration"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Stream Interaction Database Migration')
    parser.add_argument('--db-path', help='Path to database file')
    parser.add_argument('--force-recreate', action='store_true', 
                       help='Force recreate table instead of adding columns')
    parser.add_argument('--rollback', action='store_true', 
                       help='Rollback to backup database')
    parser.add_argument('--dry-run', action='store_true', 
                       help='Check current state without making changes')
    
    args = parser.parse_args()
    
    migration = StreamInteractionMigration(args.db_path)
    
    if args.rollback:
        migration.rollback()
        return
    
    if args.dry_run:
        print("🔍 Dry run - checking current state...")
        try:
            with sqlite3.connect(migration.db_path) as conn:
                table_exists = migration.check_table_exists(conn, 'stream_interaction')
                print(f"Table exists: {table_exists}")
                
                if table_exists:
                    schema = migration.get_table_schema(conn, 'stream_interaction')
                    print("Current schema:")
                    for row in schema:
                        print(f"  {row[1]} {row[2]} {'NOT NULL' if row[3] else ''} {row[4]}")
        except Exception as e:
            print(f"❌ Error checking database: {e}")
        return
    
    success = migration.run_migration(force_recreate=args.force_recreate)
    
    if success:
        print("\n🎉 Migration completed successfully!")
        print("The stream_interaction table is now ready for live session functionality.")
    else:
        print("\n❌ Migration failed!")
        print("Please check the error messages above and try again.")
        sys.exit(1)

if __name__ == "__main__":
    main()
