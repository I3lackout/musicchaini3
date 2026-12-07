#!/usr/bin/env python3
"""
⚠️ DANGEROUS DATABASE RESET SCRIPT ⚠️

This script can reset database tables by setting fields to NULL or clearing data.
USE WITH EXTREME CAUTION - THIS CANNOT BE UNDONE!

Features:
- Dry-run mode to preview changes before executing
- Selective table clearing
- Confirmation prompts
- Safety checks

Usage:
    python3 reset_database.py --dry-run          # Preview changes
    python3 reset_database.py --tables users     # Reset specific table
    python3 reset_database.py --all              # Reset all tables (requires confirmation)
"""

import sys
import os
from datetime import datetime

# Add the parent directory to the path to import app modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import Flask app and database
try:
    from app import app, db
    from blockchain_models import _BlockModel as BlockModel
    from models import User, Track, MusicChain
except ImportError as e:
    print(f"❌ Error importing modules: {e}")
    print("Make sure you're running this from the correct directory.")
    sys.exit(1)

def get_all_tables():
    """Get all database table models"""
    tables = []
    
    # Get all models from db.Model
    for table_class in db.Model.__subclasses__():
        tables.append(table_class)
    
    return tables

def reset_table_to_null(table_class, dry_run=False):
    """Reset all nullable columns in a table to NULL"""
    table_name = table_class.__tablename__
    
    # Get all columns that are nullable
    columns_to_null = []
    for column in table_class.__table__.columns:
        if column.nullable and column.name != 'id':  # Don't nullify primary keys
            columns_to_null.append(column.name)
    
    if not columns_to_null:
        print(f"  ℹ️  No nullable columns found in {table_name}")
        return
    
    if dry_run:
        print(f"  📋 Would NULL columns in {table_name}: {', '.join(columns_to_null)}")
        return
    
    try:
        # Update all rows to set nullable columns to NULL
        update_dict = {col: None for col in columns_to_null}
        table_class.query.update(update_dict)
        db.session.commit()
        print(f"  ✅ Reset {len(columns_to_null)} columns in {table_name} to NULL")
    except Exception as e:
        db.session.rollback()
        print(f"  ❌ Error resetting {table_name}: {e}")

def truncate_table(table_class, dry_run=False):
    """Delete all rows from a table"""
    table_name = table_class.__tablename__
    
    if dry_run:
        print(f"  📋 Would truncate table: {table_name}")
        return
    
    try:
        table_class.query.delete()
        db.session.commit()
        print(f"  ✅ Truncated table: {table_name}")
    except Exception as e:
        db.session.rollback()
        print(f"  ❌ Error truncating {table_name}: {e}")

def confirm_action(message):
    """Ask for user confirmation"""
    response = input(f"\n⚠️  {message} (yes/no): ").strip().lower()
    return response == 'yes'

def main():
    print("=" * 70)
    print("⚠️  DANGEROUS DATABASE RESET SCRIPT ⚠️")
    print("=" * 70)
    print("This script can reset database tables by setting fields to NULL or clearing data.")
    print("USE WITH EXTREME CAUTION - THIS CANNOT BE UNDONE!")
    print("=" * 70)
    
    # Parse command line arguments
    dry_run = '--dry-run' in sys.argv
    truncate_mode = '--truncate' in sys.argv
    all_tables = '--all' in sys.argv
    
    # Get specific tables if provided
    specific_tables = []
    for arg in sys.argv[1:]:
        if arg.startswith('--tables='):
            specific_tables = arg.split('=')[1].split(',')
    
    if dry_run:
        print("\n🔍 DRY-RUN MODE - No changes will be made")
        print("-" * 70)
    
    # Get all tables
    tables = get_all_tables()
    
    if not tables:
        print("❌ No database tables found!")
        sys.exit(1)
    
    print(f"\nFound {len(tables)} tables in database:")
    for table in tables:
        table_name = table.__tablename__
        row_count = table.query.count()
        print(f"  - {table_name}: {row_count} rows")
    
    # Filter tables if specific ones requested
    if specific_tables:
        filtered_tables = [t for t in tables if t.__tablename__ in specific_tables]
        if not filtered_tables:
            print(f"\n❌ No matching tables found for: {', '.join(specific_tables)}")
            sys.exit(1)
        tables = filtered_tables
        print(f"\nTargeting specific tables: {', '.join(specific_tables)}")
    
    if not all_tables and not specific_tables:
        print("\n❌ Please specify --all or --tables=table1,table2")
        print("Use --dry-run to preview changes first")
        sys.exit(1)
    
    # Show what will be done
    print("\n" + "=" * 70)
    if truncate_mode:
        print("🗑️  TRUNCATE MODE - All data will be DELETED from selected tables")
    else:
        print("📝 NULL MODE - Nullable columns will be set to NULL")
    print("=" * 70)
    
    # Show preview
    for table in tables:
        table_name = table.__tablename__
        if truncate_mode:
            print(f"\n📋 Table: {table_name}")
            truncate_table(table, dry_run=True)
        else:
            print(f"\n📋 Table: {table_name}")
            reset_table_to_null(table, dry_run=True)
    
    # Ask for confirmation if not dry run
    if not dry_run:
        print("\n" + "=" * 70)
        print("⚠️  YOU ARE ABOUT TO MODIFY THE DATABASE")
        print("=" * 70)
        
        if not confirm_action("Are you sure you want to proceed?"):
            print("\n❌ Operation cancelled by user")
            sys.exit(0)
        
        if not confirm_action("Are you REALLY sure? This cannot be undone!"):
            print("\n❌ Operation cancelled by user")
            sys.exit(0)
        
        # Execute the changes
        print("\n" + "=" * 70)
        print("🔧 EXECUTING DATABASE RESET")
        print("=" * 70)
        
        for table in tables:
            table_name = table.__tablename__
            print(f"\nProcessing: {table_name}")
            if truncate_mode:
                truncate_table(table, dry_run=False)
            else:
                reset_table_to_null(table, dry_run=False)
        
        print("\n" + "=" * 70)
        print("✅ Database reset completed successfully")
        print("=" * 70)
    else:
        print("\n" + "=" * 70)
        print("✅ Dry-run completed. Remove --dry-run to execute.")
        print("=" * 70)

if __name__ == '__main__':
    try:
        with app.app_context():
            main()
    except KeyboardInterrupt:
        print("\n\n❌ Operation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
