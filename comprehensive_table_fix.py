#!/usr/bin/env python3
"""
Comprehensive fix for all tables with ID autoincrement issues
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def fix_table_with_autoincrement(table_name, columns_def):
    """Generic function to fix a table with autoincrement"""
    
    print(f"🔧 Fixing {table_name} table...")
    
    with app.app_context():
        try:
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
    
    print("🚀 Starting comprehensive table fixes...")
    
    # Define table schemas that need fixing
    tables_to_fix = {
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
        '''
    }
    
    success_count = 0
    total_count = len(tables_to_fix)
    
    for table_name, columns_def in tables_to_fix.items():
        if fix_table_with_autoincrement(table_name, columns_def):
            success_count += 1
    
    print(f"\n🎉 Fixed {success_count}/{total_count} tables successfully!")
    print("💡 Platform interactions should work correctly now!")
    print("🔄 Please restart the server to apply all changes")

if __name__ == "__main__":
    main()
