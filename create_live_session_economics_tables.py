#!/usr/bin/env python3
"""
Database Migration Script for Live Session Economics System
Creates the new tables for viewer blocks, transactions, and resource tracking
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app_server_current import app, db
from blockchain_models import LiveSessionBlock, LiveSessionTransaction, LiveSessionViewerResource
from decimal import Decimal

def create_live_session_economics_tables():
    """Create the new tables for live session economics"""
    
    with app.app_context():
        print("🏗️  Creating Live Session Economics tables...")
        
        try:
            # Create LiveSessionBlock table
            print("📦 Creating LiveSessionBlock table...")
            LiveSessionBlock.__table__.create(db.engine, checkfirst=True)
            print("✅ LiveSessionBlock table created successfully")
            
            # Create LiveSessionTransaction table  
            print("📦 Creating LiveSessionTransaction table...")
            LiveSessionTransaction.__table__.create(db.engine, checkfirst=True)
            print("✅ LiveSessionTransaction table created successfully")
            
            # Create LiveSessionViewerResource table
            print("📦 Creating LiveSessionViewerResource table...")
            LiveSessionViewerResource.__table__.create(db.engine, checkfirst=True)
            print("✅ LiveSessionViewerResource table created successfully")
            
            # Commit the changes
            db.session.commit()
            print("💾 Database changes committed successfully")
            
            # Verify tables were created
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            required_tables = [
                'live_session_block',
                'live_session_transaction', 
                'live_session_viewer_resource'
            ]
            
            print("\n🔍 Verifying tables were created...")
            for table in required_tables:
                if table in tables:
                    print(f"✅ {table} exists")
                else:
                    print(f"❌ {table} missing")
            
            print("\n🎉 Live Session Economics tables migration completed!")
            
        except Exception as e:
            print(f"❌ Error creating tables: {e}")
            db.session.rollback()
            sys.exit(1)

def verify_table_structure():
    """Verify the table structures are correct"""
    
    with app.app_context():
        print("\n🔍 Verifying table structures...")
        
        inspector = db.inspect(db.engine)
        
        # Check LiveSessionBlock columns
        print("\n📦 LiveSessionBlock columns:")
        columns = inspector.get_columns('live_session_block')
        for col in columns:
            print(f"  - {col['name']}: {col['type']}")
        
        # Check LiveSessionTransaction columns
        print("\n📦 LiveSessionTransaction columns:")
        columns = inspector.get_columns('live_session_transaction')
        for col in columns:
            print(f"  - {col['name']}: {col['type']}")
            
        # Check LiveSessionViewerResource columns
        print("\n📦 LiveSessionViewerResource columns:")
        columns = inspector.get_columns('live_session_viewer_resource')
        for col in columns:
            print(f"  - {col['name']}: {col['type']}")

def create_indexes():
    """Create performance indexes for the new tables"""
    
    with app.app_context():
        print("\n🚀 Creating performance indexes...")
        
        try:
            # Indexes for LiveSessionBlock
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_block_session_id 
                ON live_session_block(session_id)
            """)
            
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_block_active 
                ON live_session_block(session_id, is_active)
            """)
            
            # Indexes for LiveSessionTransaction
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_transaction_session_id 
                ON live_session_transaction(session_id)
            """)
            
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_transaction_user_id 
                ON live_session_transaction(user_id)
            """)
            
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_transaction_block_id 
                ON live_session_transaction(block_id)
            """)
            
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_transaction_type 
                ON live_session_transaction(interaction_type)
            """)
            
            # Indexes for LiveSessionViewerResource
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_viewer_resource_session_user 
                ON live_session_viewer_resource(session_id, user_id)
            """)
            
            db.engine.execute("""
                CREATE INDEX IF NOT EXISTS idx_live_session_viewer_resource_active 
                ON live_session_viewer_resource(session_id, is_active, is_paused)
            """)
            
            print("✅ Performance indexes created successfully")
            
        except Exception as e:
            print(f"⚠️  Warning: Could not create indexes: {e}")
            print("   Indexes may need to be created manually")

if __name__ == "__main__":
    print("🎵 MusicChain Live Session Economics Migration")
    print("=" * 50)
    
    # Create tables
    create_live_session_economics_tables()
    
    # Verify structure
    verify_table_structure()
    
    # Create indexes
    create_indexes()
    
    print("\n✨ Migration completed successfully!")
    print("🚀 Live Session Economics system is ready to use!")
