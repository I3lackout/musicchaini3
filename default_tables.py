#!/usr/bin/env python3
"""
Default Tables Helper
Provides helper functions to ensure all model columns have proper defaults
to prevent MariaDB "Table definition has changed" errors
Also provides safe query helpers for fresh databases
"""
import sys
import os

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"
sys.path.insert(0, MUSICCHAIN_PATH)

from sqlalchemy import inspect, text
from app import app, db

# Cache for table existence checks
_table_exists_cache = {}

def table_exists(table_name):
    """
    Check if a table exists in the database.
    Uses caching to avoid repeated inspection calls.
    """
    global _table_exists_cache
    
    # Check cache first
    if table_name in _table_exists_cache:
        return _table_exists_cache[table_name]
    
    try:
        with app.app_context():
            inspector = inspect(db.engine)
            exists = table_name in inspector.get_table_names()
            _table_exists_cache[table_name] = exists
            return exists
    except Exception:
        # If inspection fails, assume table doesn't exist
        _table_exists_cache[table_name] = False
        return False

def safe_query(query_func, default_value=None, table_name=None):
    """
    Safely execute a query function, handling missing tables gracefully.
    
    Args:
        query_func: A function that executes a SQLAlchemy query
        default_value: Value to return if query fails (default: None)
        table_name: Optional table name to check before executing query
    
    Returns:
        Query result or default_value if table doesn't exist or query fails
    """
    # If table_name provided, check if table exists first
    if table_name and not table_exists(table_name):
        return default_value
    
    try:
        with app.app_context():
            return query_func()
    except Exception as e:
        # Check if error is about missing table
        error_str = str(e).lower()
        if "doesn't exist" in error_str or "table" in error_str:
            # Cache this as non-existent for future
            if table_name:
                _table_exists_cache[table_name] = False
            return default_value
        # Re-raise other errors
        raise

def clear_table_cache():
    """Clear the table existence cache."""
    global _table_exists_cache
    _table_exists_cache = {}

def ensure_column_defaults():
    """
    Ensure all columns in all tables have proper defaults
    This helps prevent MariaDB schema change errors during transactions
    
    Note: In MariaDB/MySQL, primary key columns with auto_increment don't need defaults.
    The inspector may not report auto_increment, so we skip ID columns by name pattern.
    """
    print("🔍 Checking column defaults across all tables...")
    
    with app.app_context():
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        issues_found = []
        
        for table_name in tables:
            columns = inspector.get_columns(table_name)
            
            for col in columns:
                # Check for columns that might need defaults
                col_name = col['name']
                col_type = str(col['type'])
                is_nullable = col.get('nullable', True)
                has_default = col.get('default', None) is not None
                
                # Skip primary keys
                if col.get('primary_key', False):
                    continue
                
                # Skip ID columns (likely auto-increment primary keys)
                if col_name == 'id' or col_name.endswith('_id'):
                    continue
                
                # Skip columns that are nullable (they can be NULL)
                if is_nullable:
                    continue
                
                # Non-nullable columns without defaults are potential issues
                if not has_default and not is_nullable:
                    issues_found.append({
                        'table': table_name,
                        'column': col_name,
                        'type': col_type
                    })
        
        if issues_found:
            print(f"⚠️ Found {len(issues_found)} non-PK, non-ID columns that may need defaults:")
            for issue in issues_found:
                print(f"  - {issue['table']}.{issue['column']} ({issue['type']})")
        else:
            print("✅ All non-nullable columns have defaults or are primary keys/IDs")
        
        return issues_found

def get_table_schema(table_name):
    """
    Get the complete schema for a specific table
    """
    with app.app_context():
        inspector = inspect(db.engine)
        
        if table_name not in inspector.get_table_names():
            print(f"❌ Table '{table_name}' not found")
            return None
        
        columns = inspector.get_columns(table_name)
        foreign_keys = inspector.get_foreign_keys(table_name)
        indexes = inspector.get_indexes(table_name)
        
        schema = {
            'table': table_name,
            'columns': columns,
            'foreign_keys': foreign_keys,
            'indexes': indexes
        }
        
        return schema

def print_table_schema(table_name):
    """
    Print a human-readable schema for a table
    """
    schema = get_table_schema(table_name)
    
    if not schema:
        return
    
    print(f"\n📋 Table: {schema['table']}")
    print("=" * 80)
    
    print(f"\n  Columns ({len(schema['columns'])}):")
    for col in schema['columns']:
        col_type = str(col['type'])
        nullable = "NULL" if col.get('nullable', True) else "NOT NULL"
        primary = " [PK]" if col.get('primary_key', False) else ""
        default = f" DEFAULT {col.get('default')}" if col.get('default') else ""
        
        print(f"    - {col['name']}: {col_type} {nullable}{primary}{default}")
    
    if schema['foreign_keys']:
        print(f"\n  Foreign Keys ({len(schema['foreign_keys'])}):")
        for fk in schema['foreign_keys']:
            print(f"    - {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
    
    if schema['indexes']:
        print(f"\n  Indexes ({len(schema['indexes'])}):")
        for idx in schema['indexes']:
            print(f"    - {idx['name']}: {idx['column_names']}")

if __name__ == "__main__":
    print("🚀 Default Tables Helper")
    print("=" * 80)
    
    # Check all column defaults
    issues = ensure_column_defaults()
    
    if issues:
        print(f"\n⚠️ Action may be required to add defaults to {len(issues)} columns")
    else:
        print("\n✅ Schema looks good!")
