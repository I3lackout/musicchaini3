#!/usr/bin/env python3
"""
Inspect all tables in the database and show their schemas
"""
import os
import sys

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import Flask components
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect, text
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///MusicChainDatabase.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    def inspect_all_tables():
        print("🔍 Inspecting all tables in database...")
        
        with app.app_context():
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print(f"\n📊 Total tables found: {len(tables)}")
            print("=" * 80)
            
            # Sort tables alphabetically
            tables_sorted = sorted(tables)
            
            for table_name in tables_sorted:
                print(f"\n📋 Table: {table_name}")
                print("-" * 80)
                
                columns = inspector.get_columns(table_name)
                print(f"  Columns ({len(columns)}):")
                
                for col in columns:
                    col_type = str(col['type'])
                    nullable = "NULL" if col['nullable'] else "NOT NULL"
                    primary = " [PK]" if col['primary_key'] else ""
                    default = f" DEFAULT {col['default']}" if col['default'] is not None else ""
                    
                    print(f"    - {col['name']}: {col_type} {nullable}{primary}{default}")
                
                # Check for foreign keys
                foreign_keys = inspector.get_foreign_keys(table_name)
                if foreign_keys:
                    print(f"  Foreign Keys ({len(foreign_keys)}):")
                    for fk in foreign_keys:
                        print(f"    - {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
                
                # Check for indexes
                indexes = inspector.get_indexes(table_name)
                if indexes:
                    print(f"  Indexes ({len(indexes)}):")
                    for idx in indexes:
                        print(f"    - {idx['name']}: {idx['column_names']}")
            
            print("\n" + "=" * 80)
            print("✅ Inspection complete!")
            
            return tables_sorted
    
    if __name__ == "__main__":
        print("🚀 Starting database table inspection...")
        
        # Check if database exists
        db_path = "MusicChainDatabase.db"
        if not os.path.exists(db_path):
            print(f"❌ Database file not found: {db_path}")
            sys.exit(1)
        
        print(f"📁 Database file: {db_path}")
        print(f"📏 File size: {os.path.getsize(db_path) / (1024*1024):.2f} MB")
        
        # Inspect tables
        tables = inspect_all_tables()
        
        print(f"\n📝 Summary:")
        print(f"  - Total tables: {len(tables)}")
        print(f"  - Database is accessible and readable")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
