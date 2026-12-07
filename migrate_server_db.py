#!/usr/bin/env python3
"""
🔧 MusicChain Server Database Migration
Add missing columns for ActionBlock and Track deletion tracking
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from sqlalchemy import text

def migrate_database():
    """Add missing columns to server database"""
    print("🔧 MusicChain Server Database Migration")
    print("=" * 50)
    
    with app.app_context():
        try:
            # Check and add Track deletion columns
            print("\n📋 Adding Track deletion columns...")
            
            # Check if is_deleted column exists
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.columns 
                WHERE table_name = 'track' AND column_name = 'is_deleted'
            """))
            
            is_deleted_exists = result.fetchone()[0] > 0
            
            if not is_deleted_exists:
                print("   Adding is_deleted column...")
                db.session.execute(text("""
                    ALTER TABLE track 
                    ADD COLUMN is_deleted BOOLEAN DEFAULT FALSE
                """))
                print("   ✅ is_deleted column added")
            else:
                print("   ✅ is_deleted column already exists")
            
            # Check if deleted_at column exists
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.columns 
                WHERE table_name = 'track' AND column_name = 'deleted_at'
            """))
            
            deleted_at_exists = result.fetchone()[0] > 0
            
            if not deleted_at_exists:
                print("   Adding deleted_at column...")
                db.session.execute(text("""
                    ALTER TABLE track 
                    ADD COLUMN deleted_at DATETIME NULL
                """))
                print("   ✅ deleted_at column added")
            else:
                print("   ✅ deleted_at column already exists")
            
            # Check if deleted_by_user_id column exists
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.columns 
                WHERE table_name = 'track' AND column_name = 'deleted_by_user_id'
            """))
            
            deleted_by_user_id_exists = result.fetchone()[0] > 0
            
            if not deleted_by_user_id_exists:
                print("   Adding deleted_by_user_id column...")
                db.session.execute(text("""
                    ALTER TABLE track 
                    ADD COLUMN deleted_by_user_id BIGINT NULL
                """))
                print("   ✅ deleted_by_user_id column added")
            else:
                print("   ✅ deleted_by_user_id column already exists")
            
            # Check if original_artist column exists
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.columns 
                WHERE table_name = 'track' AND column_name = 'original_artist'
            """))
            
            original_artist_exists = result.fetchone()[0] > 0
            
            if not original_artist_exists:
                print("   Adding original_artist column...")
                db.session.execute(text("""
                    ALTER TABLE track 
                    ADD COLUMN original_artist VARCHAR(255) NULL
                """))
                print("   ✅ original_artist column added")
            else:
                print("   ✅ original_artist column already exists")
            
            # Check if chain_head_id column exists
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.columns 
                WHERE table_name = 'track' AND column_name = 'chain_head_id'
            """))
            
            chain_head_id_exists = result.fetchone()[0] > 0
            
            if not chain_head_id_exists:
                print("   Adding chain_head_id column...")
                db.session.execute(text("""
                    ALTER TABLE track 
                    ADD COLUMN chain_head_id BIGINT NULL
                """))
                print("   ✅ chain_head_id column added")
            else:
                print("   ✅ chain_head_id column already exists")
            
            # Check if ActionBlock table exists
            print("\n📋 Checking ActionBlock table...")
            
            result = db.session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.tables 
                WHERE table_name = 'actionblock'
            """))
            
            actionblock_exists = result.fetchone()[0] > 0
            
            if not actionblock_exists:
                print("   Creating ActionBlock table...")
                
                # Create ActionBlock table
                db.session.execute(text("""
                    CREATE TABLE actionblock (
                        id BIGINT NOT NULL AUTO_INCREMENT,
                        block_hash VARCHAR(64) NOT NULL,
                        prev_hash VARCHAR(64) NULL,
                        block_number BIGINT NOT NULL,
                        action_type VARCHAR(50) NOT NULL,
                        actor_user_id BIGINT NOT NULL,
                        target_user_id BIGINT NULL,
                        payload_json LONGTEXT NOT NULL,
                        chain_effects_json LONGTEXT NOT NULL,
                        confirmation_hash VARCHAR(64) NULL,
                        ip_address VARCHAR(45) NULL,
                        user_agent TEXT NULL,
                        created_at DATETIME NOT NULL,
                        is_irreversible BOOLEAN DEFAULT TRUE,
                        color VARCHAR(20) DEFAULT 'blue',
                        PRIMARY KEY (id),
                        UNIQUE KEY (block_hash),
                        UNIQUE KEY (block_number),
                        INDEX (action_type),
                        INDEX (actor_user_id),
                        INDEX (target_user_id),
                        INDEX (created_at),
                        INDEX (color)
                    )
                """))
                
                print("   ✅ ActionBlock table created")
            else:
                print("   ✅ ActionBlock table already exists")
            
            # Commit all changes
            db.session.commit()
            print("\n🎉 Database migration completed successfully!")
            
            # Show table info
            print("\n📊 Database Status:")
            
            # Track table columns
            result = db.session.execute(text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'track' 
                AND column_name IN ('is_deleted', 'deleted_at', 'deleted_by_user_id', 'original_artist', 'chain_head_id')
                ORDER BY column_name
            """))
            
            print("   Track deletion columns:")
            for row in result:
                print(f"     - {row[0]}: {row[1]}")
            
            # ActionBlock table
            result = db.session.execute(text("""
                SELECT COUNT(*) as count FROM actionblock
            """))
            
            actionblock_count = result.fetchone()[0]
            print(f"   ActionBlock records: {actionblock_count}")
            
        except Exception as e:
            print(f"❌ Migration error: {e}")
            db.session.rollback()
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    migrate_database()
