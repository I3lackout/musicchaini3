#!/usr/bin/env python3
"""
Script to truncate all existing tables in the database.
This will DELETE ALL DATA from all tables - use with caution!
"""

import sys
import os

# Add the current directory to the path so we can import the app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from sqlalchemy import inspect

def truncate_all_tables():
    """Truncate all tables in the database."""
    
    with app.app_context():
        # Get the database inspector
        inspector = inspect(db.engine)
        
        # Get all table names
        table_names = inspector.get_table_names()
        
        print(f"Found {len(table_names)} tables in the database:")
        for table in table_names:
            print(f"  - {table}")
        
        # Confirm before proceeding
        response = input("\n⚠️  WARNING: This will DELETE ALL DATA from ALL tables!\n"
                        "Are you sure you want to continue? (type 'yes' to confirm): ")
        
        if response.lower() != 'yes':
            print("Operation cancelled.")
            return
        
        print("\nTruncating tables...")
        
        # Disable foreign key checks (for MySQL/MariaDB)
        db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 0"))
        
        try:
            # Truncate each table
            for table_name in table_names:
                try:
                    db.session.execute(db.text(f"TRUNCATE TABLE `{table_name}`"))
                    print(f"  ✓ Truncated: {table_name}")
                except Exception as e:
                    print(f"  ✗ Error truncating {table_name}: {e}")
            
            # Commit the changes
            db.session.commit()
            print("\n✅ All tables truncated successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Error during truncation: {e}")
            raise
        
        finally:
            # Re-enable foreign key checks
            db.session.execute(db.text("SET FOREIGN_KEY_CHECKS = 1"))
            db.session.commit()

if __name__ == "__main__":
    truncate_all_tables()
