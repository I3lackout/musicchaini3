#!/usr/bin/env python3
"""
Comprehensive Database Schema Fix
This script fixes all missing columns that are causing SQLAlchemy errors
"""

import os
import sys

def fix_database_schema():
    """
    Fix all missing database columns to match SQLAlchemy models
    """
    
    print("Comprehensive Database Schema Fix")
    print("=" * 50)
    
    # Add current directory to path
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    
    with app.app_context():
        try:
            # Define all missing columns and their types
            schema_fixes = [
                # trades table
                {
                    'table': 'trades',
                    'column': 'user_id',
                    'type': 'INT DEFAULT NULL',
                    'description': 'User ID for trade tracking'
                },
                # trackblock table
                {
                    'table': 'trackblock',
                    'column': 'block_type',
                    'type': 'VARCHAR(50) DEFAULT NULL',
                    'description': 'Block type for blockchain tracking'
                }
            ]
            
            print("Checking and fixing database schema...")
            
            for fix in schema_fixes:
                table_name = fix['table']
                column_name = fix['column']
                column_type = fix['type']
                description = fix['description']
                
                print(f"\n--- Fixing {table_name}.{column_name} ---")
                print(f"Description: {description}")
                
                # Check if column exists
                check_query = text(f"""
                    SELECT COUNT(*) as count
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE() 
                    AND table_name = '{table_name}' 
                    AND column_name = '{column_name}'
                """)
                
                result = db.session.execute(check_query)
                column_exists = result.scalar() > 0
                
                if column_exists:
                    print(f"  Column {column_name} already exists in {table_name}")
                    continue
                
                # Add missing column
                alter_query = text(f"""
                    ALTER TABLE {table_name} 
                    ADD COLUMN {column_name} {column_type}
                """)
                
                try:
                    print(f"  Adding column {column_name} to {table_name}...")
                    db.session.execute(alter_query)
                    db.session.commit()
                    print(f"  SUCCESS: Column {column_name} added to {table_name}")
                    
                except Exception as e:
                    print(f"  ERROR: Failed to add column {column_name} to {table_name}: {e}")
                    db.session.rollback()
                    continue
            
            # Verify all fixes
            print(f"\n--- Verification ---")
            all_fixed = True
            
            for fix in schema_fixes:
                table_name = fix['table']
                column_name = fix['column']
                
                check_query = text(f"""
                    SELECT COUNT(*) as count
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE() 
                    AND table_name = '{table_name}' 
                    AND column_name = '{column_name}'
                """)
                
                result = db.session.execute(check_query)
                column_exists = result.scalar() > 0
                
                status = "OK" if column_exists else "MISSING"
                print(f"  {table_name}.{column_name}: {status}")
                
                if not column_exists:
                    all_fixed = False
            
            if all_fixed:
                print(f"\nSUCCESS: All database schema fixes completed!")
                return True
            else:
                print(f"\nWARNING: Some schema fixes failed")
                return False
        
        except Exception as e:
            print(f"Error fixing database schema: {e}")
            import traceback
            traceback.print_exc()
            return False

def test_functionality():
    """
    Test that the fixed functionality works
    """
    
    print(f"\nTesting Fixed Functionality")
    print("=" * 50)
    
    sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
    os.environ['FLASK_ENV'] = 'development'
    
    from app import app, db
    from sqlalchemy import text
    
    with app.app_context():
        try:
            # Test trades query
            print("Testing trades query...")
            trades_query = text("""
                SELECT COUNT(*) as count FROM trades LIMIT 1
            """)
            result = db.session.execute(trades_query)
            trades_count = result.scalar()
            print(f"  Trades table accessible: {trades_count} records")
            
            # Test trackblock query  
            print("Testing trackblock query...")
            trackblock_query = text("""
                SELECT COUNT(*) as count FROM trackblock LIMIT 1
            """)
            result = db.session.execute(trackblock_query)
            trackblock_count = result.scalar()
            print(f"  Trackblock table accessible: {trackblock_count} records")
            
            # Test advertising_campaign query
            print("Testing advertising_campaign query...")
            ads_query = text("""
                SELECT COUNT(*) as count FROM advertising_campaign LIMIT 1
            """)
            result = db.session.execute(ads_query)
            ads_count = result.scalar()
            print(f"  Advertising_campaign table accessible: {ads_count} records")
            
            print(f"\nSUCCESS: All tables accessible!")
            return True
            
        except Exception as e:
            print(f"Error testing functionality: {e}")
            return False

def main():
    """Main function"""
    
    print("Database Schema Fix Tool")
    print("=" * 60)
    
    # Fix the schema
    if fix_database_schema():
        print("Database schema fix completed successfully!")
        
        # Test functionality
        if test_functionality():
            print("Functionality test passed!")
        else:
            print("Functionality test failed!")
    else:
        print("Database schema fix failed!")
    
    print("\nNext steps:")
    print("1. Restart the server: systemctl restart musicchaini3")
    print("2. Test the web interface")
    print("3. Monitor for any remaining database errors")

if __name__ == "__main__":
    main()
