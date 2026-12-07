"""
Setup Persistence for Transition Instances

Creates the database table and migrates existing data.
Run this to set up persistent transition instance storage.
"""

import sys
import os

# Add the parent directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

def setup_transition_instance_persistence():
    """Set up persistent transition instance storage."""
    print("🔧 Setting up Transition Instance Persistence...")
    
    try:
        # Import required modules
        from musicchain.models.transition_instance import create_transition_instance_table, migrate_from_memory
        from blockchain_models import db
        
        # Create the table
        if create_transition_instance_table():
            print("✅ Transition instance table created successfully")
        else:
            print("❌ Failed to create transition instance table")
            return False
        
        # Migrate existing in-memory instances
        migrated_count = migrate_from_memory()
        if migrated_count > 0:
            print(f"✅ Migrated {migrated_count} transition instances to database")
        else:
            print("ℹ️ No transition instances to migrate")
        
        # Test the setup
        from musicchain.models.transition_instance import TransitionInstanceModel
        stats = TransitionInstanceModel.get_statistics()
        print(f"📊 Database now contains {stats['total_instances']} transition instances")
        print(f"   - Committed: {stats['committed']}")
        print(f"   - Rejected: {stats['rejected']}")
        print(f"   - Pending: {stats['pending']}")
        print(f"   - Rolled back: {stats['rolled_back']}")
        
        print("🎉 Transition instance persistence setup completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Setup failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    setup_transition_instance_persistence()
