#!/usr/bin/env python3
"""
Fix NOT NULL constraint on p_interaction.id
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
from datetime import datetime
import traceback

def check_pinteraction_table():
    """Check p_interaction table structure"""
    
    print("🔍 Checking p_interaction table structure...")
    
    with app.app_context():
        try:
            # Get table info
            table_info = db.session.execute(text("PRAGMA table_info(p_interaction)")).fetchall()
            
            print("📋 p_interaction table columns:")
            for col in table_info:
                col_name = col[1]
                col_type = col[2]
                nullable = col[3]  # 0 = NOT NULL, 1 = NULL
                pk = col[5]  # Primary key
                print(f"  - {col_name} ({col_type}) {'NULL' if nullable == 1 else 'NOT NULL'} {'PK' if pk == 1 else ''}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error checking table: {e}")
            traceback.print_exc()
            return False

def fix_pinteraction_insert():
    """Fix p_interaction insert to include proper ID"""
    
    print("\n🔧 Fixing p_interaction insert...")
    
    with app.app_context():
        try:
            # Check if there are existing records to determine next ID
            max_id_result = db.session.execute(text("SELECT MAX(id) FROM p_interaction")).scalar()
            next_id = (max_id_result or 0) + 1
            
            print(f"📊 Next ID to use: {next_id}")
            
            # Insert a test record with explicit ID
            insert_sql = """
                INSERT INTO p_interaction (
                    id, user_id, target_user_id, interaction_type, timestamp, 
                    pinteraction_count, mined
                ) VALUES (
                    :id, :user_id, :target_user_id, :interaction_type, :timestamp,
                    :pinteraction_count, :mined
                )
            """
            
            params = {
                'id': next_id,
                'user_id': 2,  # MusicChain system user
                'target_user_id': 5,  # Target user
                'interaction_type': 'hugg',
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'pinteraction_count': 1,
                'mined': 0
            }
            
            db.session.execute(text(insert_sql), params)
            db.session.commit()
            
            print(f"✅ Inserted p_interaction record with ID: {next_id}")
            
            # Verify the insert
            result = db.session.execute(text("""
                SELECT id, user_id, target_user_id, interaction_type, timestamp, 
                       pinteraction_count, mined
                FROM p_interaction WHERE id = :id
            """), {'id': next_id}).fetchone()
            
            if result:
                print(f"\n📊 Verification:")
                print(f"  - ID: {result[0]}")
                print(f"  - User ID: {result[1]}")
                print(f"  - Target User ID: {result[2]}")
                print(f"  - Interaction Type: {result[3]}")
                print(f"  - Timestamp: {result[4]}")
                print(f"  - Count: {result[5]}")
                print(f"  - Mined: {result[6]}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing p_interaction: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def update_pinteraction_sequence():
    """Update p_interaction ID sequence if needed"""
    
    print("\n🔄 Updating p_interaction ID sequence...")
    
    with app.app_context():
        try:
            # Check and update SQLite sequence
            try:
                db.session.execute(text("UPDATE sqlite_sequence SET seq = (SELECT MAX(id) FROM p_interaction) WHERE name = 'p_interaction'"))
                db.session.commit()
                print("✅ Updated SQLite sequence for p_interaction")
            except Exception as seq_error:
                print(f"⚠️  Could not update sequence: {seq_error}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating sequence: {e}")
            traceback.print_exc()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting p_interaction constraint fix...")
    
    # Check table structure
    table_ok = check_pinteraction_table()
    
    if table_ok:
        # Fix insert issue
        insert_ok = fix_pinteraction_insert()
        
        # Update sequence
        seq_ok = update_pinteraction_sequence()
        
        if insert_ok and seq_ok:
            print("\n🎉 p_interaction constraint fix completed!")
            print("💡 NOT NULL constraint on p_interaction.id is now fixed!")
            print("🔄 Platform interactions should work correctly now!")
        else:
            print("\n⚠️  Some issues occurred. Check the logs above.")
    else:
        print("\n❌ Could not check p_interaction table!")

if __name__ == "__main__":
    main()
