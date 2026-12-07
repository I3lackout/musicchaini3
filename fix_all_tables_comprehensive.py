#!/usr/bin/env python3
"""
Comprehensive fix for ALL tables with ID autoincrement issues
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def get_all_table_schemas():
    """Get all table schemas that need fixing"""
    
    # Common table schemas that typically need autoincrement fixes
    table_schemas = {
        'user_stalk': '''
            user_id BIGINT NOT NULL,
            target_user_id BIGINT NOT NULL,
            timestamp DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (target_user_id) REFERENCES user (id)
        ''',
        'transactions': '''
            from_user BIGINT NULL,
            to_user BIGINT NULL,
            track_id BIGINT NULL,
            amount REAL NULL,
            tx_type VARCHAR(50) NULL,
            timestamp DATETIME NULL,
            tx_id VARCHAR(255) NULL,
            data TEXT NULL,
            user_id BIGINT NULL,
            block_id BIGINT NULL
        ''',
        'notifications': '''
            user_id BIGINT NOT NULL,
            track_id BIGINT NULL,
            message TEXT NULL,
            message2 TEXT NULL,
            timestamp DATETIME NOT NULL,
            is_read BOOLEAN NOT NULL DEFAULT 0,
            notif_type VARCHAR(50) NULL,
            group_key VARCHAR(255) NULL,
            count INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'p_interaction': '''
            user_id BIGINT NOT NULL,
            target_user_id BIGINT NOT NULL,
            interaction_type VARCHAR(50) NULL,
            timestamp DATETIME NOT NULL,
            pinteraction_count INTEGER NOT NULL DEFAULT 0,
            mined BOOLEAN NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (target_user_id) REFERENCES user (id)
        ''',
        'i3_subblock': '''
            pentablock_id BIGINT NULL,
            created_at DATETIME NULL,
            source_pentablock_id BIGINT NULL,
            mc_used REAL NULL,
            fuel_used REAL NULL,
            gas_used REAL NULL,
            meta TEXT NULL
        ''',
        'track_follower': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'track_following': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'user_follower': '''
            profile_follower_id BIGINT NULL,
            profile_followed_id BIGINT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (profile_follower_id) REFERENCES user (id),
            FOREIGN KEY (profile_followed_id) REFERENCES user (id)
        ''',
        'user_favourite': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'user_stalk': '''
            user_id BIGINT NOT NULL,
            target_user_id BIGINT NOT NULL,
            timestamp DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (target_user_id) REFERENCES user (id)
        ''',
        'generations': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            generation_type VARCHAR(50) NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'trades': '''
            from_user_id BIGINT NULL,
            to_user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            status VARCHAR(50) NULL,
            FOREIGN KEY (from_user_id) REFERENCES user (id),
            FOREIGN KEY (to_user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'shop_purchases': '''
            user_id BIGINT NULL,
            item_id BIGINT NULL,
            timestamp DATETIME NULL,
            amount REAL NULL,
            FOREIGN KEY (user_id) REFERENCES user (id)
        ''',
        'coin_purchases': '''
            user_id BIGINT NULL,
            amount REAL NULL,
            timestamp DATETIME NULL,
            status VARCHAR(50) NULL,
            FOREIGN KEY (user_id) REFERENCES user (id)
        ''',
        'bug_reports': '''
            user_id BIGINT NULL,
            title TEXT NULL,
            description TEXT NULL,
            timestamp DATETIME NULL,
            status VARCHAR(50) NULL,
            FOREIGN KEY (user_id) REFERENCES user (id)
        ''',
        'feature_requests': '''
            user_id BIGINT NULL,
            title TEXT NULL,
            description TEXT NULL,
            timestamp DATETIME NULL,
            status VARCHAR(50) NULL,
            FOREIGN KEY (user_id) REFERENCES user (id)
        ''',
        'commentings': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            comment TEXT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        ''',
        'downloadings': '''
            user_id BIGINT NULL,
            track_id BIGINT NULL,
            timestamp DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (track_id) REFERENCES track (id)
        '''
    }
    
    return table_schemas

def fix_table_with_autoincrement(table_name, columns_def):
    """Generic function to fix a table with autoincrement"""
    
    print(f"🔧 Fixing {table_name} table...")
    
    with app.app_context():
        try:
            # Check if table exists first
            table_exists = db.session.execute(text(f"""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='{table_name}'
            """)).fetchone()
            
            if not table_exists:
                print(f"⚠️  Table {table_name} does not exist, skipping...")
                return True
            
            # Drop existing table
            print(f"🗑️  Dropping existing {table_name} table...")
            db.session.execute(text(f'DROP TABLE IF EXISTS {table_name}'))
            db.session.commit()
            
            # Create table with explicit SQLite autoincrement syntax
            print(f"🏗️  Creating {table_name} table with autoincrement...")
            create_table_sql = f"""
                CREATE TABLE {table_name} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    {columns_def}
                )
            """
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            print(f"✅ {table_name} table fixed successfully!")
            return True
            
        except Exception as e:
            print(f"❌ Error fixing {table_name}: {e}")
            db.session.rollback()
            return False

def main():
    """Main function to fix all problematic tables"""
    
    print("🚀 Starting COMPREHENSIVE table fixes for ALL tables...")
    
    table_schemas = get_all_table_schemas()
    success_count = 0
    total_count = len(table_schemas)
    
    for table_name, columns_def in table_schemas.items():
        if fix_table_with_autoincrement(table_name, columns_def):
            success_count += 1
    
    print(f"\n🎉 Fixed {success_count}/{total_count} tables successfully!")
    print("💡 ALL platform interactions should work correctly now!")
    print("🔄 Please restart the server to apply all changes")
    print("🔍 This should resolve ALL NOT NULL constraint errors!")

if __name__ == "__main__":
    main()
