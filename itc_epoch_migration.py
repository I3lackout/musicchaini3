"""
ITC Epoch System Database Migration

Creates the database tables for the ITC epoch system
"""

from itc_epoch_system import ITCEpochBlock, ITCSourceEntry, ITCAllocationEntry
from blockchain_models import db
from app import app

def create_itc_epoch_tables():
    """Create ITC epoch system tables"""
    try:
        with app.app_context():
            # Create tables
            db.create_all()
            print("✅ ITC epoch system tables created successfully")
            
            # Verify tables exist
            tables = [
                ITCEpochBlock.__tablename__,
                ITCSourceEntry.__tablename__,
                ITCAllocationEntry.__tablename__
            ]
            
            for table in tables:
                result = db.engine.execute(f"DESCRIBE {table}")
                print(f"✅ Table {table} verified")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating ITC epoch tables: {e}")
        return False

if __name__ == "__main__":
    create_itc_epoch_tables()
