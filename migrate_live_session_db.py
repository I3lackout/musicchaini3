#!/usr/bin/env python3
"""
Database migration script for Live Session Economics
Adds missing columns to live_session_viewer_resource table
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def run_migration():
    """Run the database migration"""
    print("🔄 Running Live Session Economics Database Migration")
    print("=" * 60)
    
    try:
        # Import after adding to path
        from app import app, db
        from sqlalchemy import text
        
        with app.app_context():
            print("📋 Checking database schema...")
            
            # Check if table exists
            table_check = text("""
                SELECT COUNT(*) as count 
                FROM information_schema.tables 
                WHERE table_name = 'live_session_viewer_resource'
            """)
            
            result = db.session.execute(table_check)
            table_exists = result.fetchone()[0] > 0
            
            if not table_exists:
                print("❌ Table 'live_session_viewer_resource' does not exist")
                return False
            
            print("✅ Table 'live_session_viewer_resource' exists")
            
            # Check existing columns
            column_check = text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'live_session_viewer_resource'
                ORDER BY ordinal_position
            """)
            
            result = db.session.execute(column_check)
            existing_columns = {row[0]: row[1] for row in result}
            
            print(f"📊 Existing columns: {list(existing_columns.keys())}")
            
            # Columns to add (from our model)
            required_columns = {
                'joined_at': 'datetime',
                'last_active_at': 'datetime', 
                'total_watch_time': 'float',
                'current_session_start': 'datetime',
                'mccc_rate': 'decimal',
                'fuel_rate': 'decimal',
                'gas_rate': 'decimal',
                'mccc_earned': 'decimal',
                'fuel_earned': 'decimal',
                'gas_burned': 'decimal',
                'is_active': 'tinyint(1)',
                'is_paused': 'tinyint(1)',
                'disconnect_count': 'int',
                'last_settled_at': 'datetime',
                'total_settled_mccc': 'decimal',
                'total_settled_fuel': 'decimal',
                'total_settled_gas': 'decimal'
            }
            
            # Columns to add
            columns_to_add = []
            for col_name, col_type in required_columns.items():
                if col_name not in existing_columns:
                    columns_to_add.append((col_name, col_type))
            
            if not columns_to_add:
                print("✅ All required columns already exist")
                return True
            
            print(f"🔧 Adding {len(columns_to_add)} missing columns...")
            
            # Add missing columns
            for col_name, col_type in columns_to_add:
                default_value = 'DEFAULT CURRENT_TIMESTAMP' if col_type == 'datetime' else 'DEFAULT 0'
                nullable = 'NOT NULL' if col_type in ['tinyint(1)', 'int'] else ''
                
                if col_type == 'decimal':
                    col_type = 'DECIMAL(10,8)'
                elif col_type == 'tinyint(1)':
                    default_value = 'DEFAULT 0'
                elif col_type == 'datetime' and col_name != 'current_session_start':
                    default_value = 'DEFAULT CURRENT_TIMESTAMP'
                elif col_type == 'datetime' and col_name == 'current_session_start':
                    nullable = 'NULL'
                    default_value = ''
                
                alter_sql = f"""
                    ALTER TABLE live_session_viewer_resource 
                    ADD COLUMN {col_name} {col_type} {default_value} {nullable}
                """
                
                print(f"   Adding {col_name}...")
                db.session.execute(text(alter_sql))
            
            # Commit changes
            db.session.commit()
            print("✅ Migration completed successfully!")
            
            # Verify columns
            result = db.session.execute(column_check)
            final_columns = {row[0]: row[1] for row in result}
            print(f"📊 Final columns: {list(final_columns.keys())}")
            
            return True
            
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main migration function"""
    print("🚀 Live Session Economics Database Migration")
    print("=" * 60)
    
    success = run_migration()
    
    if success:
        print("\n🎉 Migration completed successfully!")
        print("The live session economics system should now work properly.")
    else:
        print("\n❌ Migration failed!")
        print("Please check the error messages above.")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
