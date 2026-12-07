#!/usr/bin/env python3
"""
Fix all tables with NOT NULL constraint on ID columns
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_transactions_table():
    """Fix transactions table with proper SQLite autoincrement"""
    
    print("🔧 Fixing transactions table with proper SQLite autoincrement...")
    
    with app.app_context():
        try:
            # Check current table structure
            print('🔍 Current transactions table structure:')
            table_info = db.session.execute(text('PRAGMA table_info(transactions)')).fetchall()
            for col in table_info:
                print(f"  - {col[1]} ({col[2]}) {'NULL' if col[3] == 1 else 'NOT NULL'} {'PK' if col[5] == 1 else ''}")
            
            # Drop existing table
            print("\n🗑️  Dropping existing transactions table...")
            db.session.execute(text('DROP TABLE IF EXISTS transactions'))
            db.session.commit()
            
            # Create table with explicit SQLite autoincrement syntax
            print("🏗️  Creating transactions table with explicit autoincrement...")
            create_table_sql = """
                CREATE TABLE transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_user BIGINT NULL,
                    to_user BIGINT NULL,
                    track_id BIGINT NULL,
                    amount REAL NULL,
                    tx_type VARCHAR(50) NULL,
                    timestamp DATETIME NULL,
                    tx_id VARCHAR(255) NULL,
                    data TEXT NULL,
                    user_id BIGINT NULL,
                    block_id BIGINT NULL
                )
            """
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            # Verify table structure
            print("\n🔍 New transactions table structure:")
            table_info = db.session.execute(text('PRAGMA table_info(transactions)')).fetchall()
            for col in table_info:
                print(f"  - {col[1]} ({col[2]}) {'NULL' if col[3] == 1 else 'NOT NULL'} {'PK' if col[5] == 1 else ''}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

def check_all_tables():
    """Check all tables for potential ID constraint issues"""
    
    print("🔍 Checking all tables for ID constraint issues...")
    
    with app.app_context():
        try:
            # Get all table names
            tables = db.session.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
            
            problematic_tables = []
            
            for table in tables:
                table_name = table[0]
                if table_name in ['sqlite_sequence', 'sqlite_stat1', 'sqlite_stat2', 'sqlite_stat3', 'sqlite_stat4']:
                    continue
                
                try:
                    table_info = db.session.execute(text(f'PRAGMA table_info({table_name})')).fetchall()
                    
                    for col in table_info:
                        col_name = col[1]
                        col_type = col[2]
                        nullable = col[3]
                        is_pk = col[5]
                        
                        if col_name == 'id' and is_pk == 1 and 'INT' in col_type.upper() and nullable == 0:
                            # Check if it's using proper SQLite autoincrement syntax
                            if 'INTEGER PRIMARY KEY AUTOINCREMENT' not in str(table_info):
                                problematic_tables.append(table_name)
                                break
                                
                except Exception as e:
                    print(f"⚠️  Could not check table {table_name}: {e}")
            
            if problematic_tables:
                print(f"\n🚨 Tables with potential ID autoincrement issues: {problematic_tables}")
            else:
                print("\n✅ No obvious ID autoincrement issues found")
                
            return problematic_tables
            
        except Exception as e:
            print(f"❌ Error checking tables: {e}")
            return []

def main():
    """Main function"""
    
    print("🚀 Starting comprehensive table fix...")
    
    # Check all tables first
    problematic = check_all_tables()
    
    # Fix transactions table specifically
    if fix_transactions_table():
        print("\n✅ transactions table fixed with proper SQLite autoincrement!")
    
    print("\n💡 You may need to run similar fixes for other tables if issues persist")

if __name__ == "__main__":
    main()
