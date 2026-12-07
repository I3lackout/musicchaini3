"""
Database Migration Script: Create PredictedResourceState Table

This script creates the predicted_resource_state table for the
Predictive Thermodynamic Credit Assignment system.

Run this script to add the table to your database.
"""

import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from datetime import datetime

def create_predicted_resource_state_table():
    """
    Create the predicted_resource_state table.
    """
    with app.app_context():
        try:
            # Import the model
            from blockchain_models import PredictedResourceState
            
            # Create the table
            db.create_all()
            
            # Verify the table exists
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            if 'predicted_resource_state' in tables:
                print("✅ Successfully created predicted_resource_state table")
                
                # Get table info
                columns = inspector.get_columns('predicted_resource_state')
                print(f"\n📊 Table has {len(columns)} columns:")
                for col in columns:
                    print(f"   - {col['name']}: {col['type']}")
                
                return True
            else:
                print("❌ Failed to create predicted_resource_state table")
                return False
                
        except Exception as e:
            print(f"❌ Error creating table: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == '__main__':
    print("🔧 Creating predicted_resource_state table...")
    print("=" * 60)
    
    success = create_predicted_resource_state_table()
    
    print("=" * 60)
    if success:
        print("✅ Migration completed successfully")
        sys.exit(0)
    else:
        print("❌ Migration failed")
        sys.exit(1)
