#!/usr/bin/env python3
"""
⚠️ DANGEROUS REMOTE DATABASE RESET SCRIPT ⚠️

This script can reset the remote database tables by setting fields to NULL or clearing data.
USE WITH EXTREME CAUTION - THIS CANNOT BE UNDONE!

Remote server: root@152.53.122.73
Database: musicchain_db
User: musicchain_user

Features:
- Dry-run mode to preview changes before executing
- Selective table clearing
- Confirmation prompts
- Safety checks

Usage:
    python3 reset_remote_database.py --dry-run          # Preview changes
    python3 reset_remote_database.py --tables users     # Reset specific table
    python3 reset_remote_database.py --all              # Reset all tables (requires confirmation)
"""

import sys
import os
import pymysql
from datetime import datetime

# Database configuration
REMOTE_HOST = "localhost"  # Use localhost since script runs on same server
REMOTE_USER = "MusicChainiThreeUser"
REMOTE_PASSWORD = "TestZ123"
REMOTE_DB = "MusicChainDatabase"

def get_remote_connection():
    """Create a connection to the remote MySQL database"""
    try:
        connection = pymysql.connect(
            host=REMOTE_HOST,
            user=REMOTE_USER,
            password=REMOTE_PASSWORD,
            database=REMOTE_DB,
            cursorclass=pymysql.cursors.DictCursor
        )
        print(f"✅ Connected to remote database: {REMOTE_HOST}/{REMOTE_DB}")
        return connection
    except Exception as e:
        print(f"❌ Error connecting to remote database: {e}")
        return None

def get_all_tables(connection):
    """Get all tables in the database"""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            return [list(table.values())[0] for table in tables]
    except Exception as e:
        print(f"❌ Error getting tables: {e}")
        return []

def get_table_columns(connection, table_name):
    """Get column information for a table"""
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()
            return columns
    except Exception as e:
        print(f"❌ Error getting columns for {table_name}: {e}")
        return []

def reset_table_to_null(connection, table_name, dry_run=False):
    """Reset all nullable columns in a table to NULL"""
    columns = get_table_columns(connection, table_name)
    
    # Get all columns that are nullable and not primary keys
    columns_to_null = []
    for column in columns:
        col_name = column['Field']
        col_type = column['Type']
        col_null = column['Null']
        col_key = column['Key']
        
        if col_null == 'YES' and col_key != 'PRI':
            columns_to_null.append(col_name)
    
    if not columns_to_null:
        print(f"  ℹ️  No nullable columns found in {table_name}")
        return
    
    if dry_run:
        print(f"  📋 Would NULL columns in {table_name}: {', '.join(columns_to_null)}")
        return
    
    try:
        with connection.cursor() as cursor:
            # Build UPDATE statement
            set_clause = ', '.join([f"{col} = NULL" for col in columns_to_null])
            update_sql = f"UPDATE {table_name} SET {set_clause}"
            cursor.execute(update_sql)
            connection.commit()
            print(f"  ✅ Reset {len(columns_to_null)} columns in {table_name} to NULL")
    except Exception as e:
        connection.rollback()
        print(f"  ❌ Error resetting {table_name}: {e}")

def truncate_table(connection, table_name, dry_run=False, disable_fk=False):
    """Delete all rows from a table"""
    if dry_run:
        print(f"  📋 Would truncate table: {table_name}")
        return
    
    try:
        with connection.cursor() as cursor:
            if disable_fk:
                cursor.execute("SET FOREIGN_KEY_CHECKS=0")
            cursor.execute(f"TRUNCATE TABLE {table_name}")
            if disable_fk:
                cursor.execute("SET FOREIGN_KEY_CHECKS=1")
            connection.commit()
            print(f"  ✅ Truncated table: {table_name}")
    except Exception as e:
        connection.rollback()
        print(f"  ❌ Error truncating {table_name}: {e}")

def get_row_count(connection, table_name):
    """Get the number of rows in a table"""
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) as count FROM {table_name}")
            result = cursor.fetchone()
            return result['count']
    except Exception as e:
        print(f"  ❌ Error counting rows in {table_name}: {e}")
        return 0

def confirm_action(message, force=False):
    """Ask for user confirmation"""
    if force:
        print(f"\n⚠️  {message} - SKIPPED (force mode)")
        return True
    response = input(f"\n⚠️  {message} (yes/no): ").strip().lower()
    return response == 'yes'

def main():
    print("=" * 70)
    print("⚠️  DANGEROUS REMOTE DATABASE RESET SCRIPT ⚠️")
    print("=" * 70)
    print(f"Remote server: {REMOTE_HOST}")
    print(f"Database: {REMOTE_DB}")
    print("This script can reset database tables by setting fields to NULL or clearing data.")
    print("USE WITH EXTREME CAUTION - THIS CANNOT BE UNDONE!")
    print("=" * 70)
    
    # Parse command line arguments
    dry_run = '--dry-run' in sys.argv
    truncate_mode = '--truncate' in sys.argv
    all_tables = '--all' in sys.argv
    force_mode = '--force' in sys.argv
    disable_fk = '--disable-fk' in sys.argv
    
    # Get specific tables if provided
    specific_tables = []
    for arg in sys.argv[1:]:
        if arg.startswith('--tables='):
            specific_tables = arg.split('=')[1].split(',')
    
    if dry_run:
        print("\n🔍 DRY-RUN MODE - No changes will be made")
        print("-" * 70)
    
    # Connect to remote database
    connection = get_remote_connection()
    if not connection:
        sys.exit(1)
    
    # Get all tables
    tables = get_all_tables(connection)
    
    if not tables:
        print("❌ No tables found in remote database!")
        connection.close()
        sys.exit(1)
    
    print(f"\nFound {len(tables)} tables in remote database:")
    for table in tables:
        row_count = get_row_count(connection, table)
        print(f"  - {table}: {row_count} rows")
    
    # Filter tables if specific ones requested
    if specific_tables:
        filtered_tables = [t for t in tables if t in specific_tables]
        if not filtered_tables:
            print(f"\n❌ No matching tables found for: {', '.join(specific_tables)}")
            connection.close()
            sys.exit(1)
        tables = filtered_tables
        print(f"\nTargeting specific tables: {', '.join(specific_tables)}")
    
    if not all_tables and not specific_tables:
        print("\n❌ Please specify --all or --tables=table1,table2")
        print("Use --dry-run to preview changes first")
        connection.close()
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
        print(f"\n📋 Table: {table}")
        if truncate_mode:
            truncate_table(connection, table, dry_run=True)
        else:
            reset_table_to_null(connection, table, dry_run=True)
    
    # Ask for confirmation if not dry run
    if not dry_run:
        print("\n" + "=" * 70)
        print("⚠️  YOU ARE ABOUT TO MODIFY THE REMOTE DATABASE")
        print("=" * 70)
        
        if not confirm_action("Are you sure you want to proceed?", force_mode):
            print("\n❌ Operation cancelled by user")
            connection.close()
            sys.exit(0)
        
        if not confirm_action("Are you REALLY sure? This cannot be undone!", force_mode):
            print("\n❌ Operation cancelled by user")
            connection.close()
            sys.exit(0)
        
        # Execute the changes
        print("\n" + "=" * 70)
        print("🔧 EXECUTING REMOTE DATABASE RESET")
        print("=" * 70)
        
        for table in tables:
            print(f"\nProcessing: {table}")
            if truncate_mode:
                truncate_table(connection, table, dry_run=False, disable_fk=disable_fk)
            else:
                reset_table_to_null(connection, table, dry_run=False)
        
        print("\n" + "=" * 70)
        print("✅ Remote database reset completed successfully")
        print("=" * 70)
    else:
        print("\n" + "=" * 70)
        print("✅ Dry-run completed. Remove --dry-run to execute.")
        print("=" * 70)
    
    connection.close()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n❌ Operation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
