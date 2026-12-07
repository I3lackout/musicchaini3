#!/usr/bin/env python3
"""
Create MusicChain record with correct schema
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

def check_musicchain_schema():
    """Check the actual MusicChain table schema"""
    
    print("🔍 Checking MusicChain table schema...")
    
    with app.app_context():
        try:
            schema = db.session.execute(text("PRAGMA table_info(musicchain)")).fetchall()
            columns = []
            print("📋 MusicChain table columns:")
            for col in schema:
                col_name = col[1]
                col_type = col[2]
                nullable = col[3]  # 0 = NOT NULL, 1 = NULL
                columns.append(col_name)
                nullable_str = "NULL" if nullable == 1 else "NOT NULL"
                print(f"  - {col_name} ({col_type}) {nullable_str}")
            
            print(f"\n📊 Total columns: {len(columns)}")
            return columns
            
        except Exception as e:
            print(f"❌ Error checking schema: {e}")
            traceback.print_exc()
            return []

def create_musicchain_record():
    """Create MusicChain record with correct column count"""
    
    print("\n🔧 Creating MusicChain record...")
    
    with app.app_context():
        try:
            # Check if MusicChain record exists
            result = db.session.execute(text("SELECT COUNT(*) FROM musicchain"))
            count = result.scalar()
            
            if count > 0:
                print("✅ MusicChain record already exists")
                return True
            
            # Get actual schema
            columns = check_musicchain_schema()
            
            if not columns:
                print("❌ Could not determine schema")
                return False
            
            # Build INSERT statement dynamically based on actual columns
            print("📝 Building INSERT statement...")
            
            # Create a minimal record with only the required columns
            minimal_columns = [col for col in columns if col in [
                'id', 'musicchain_balance_mccc', 'musicchain_balance_fuel', 
                'musicchain_balance_gas', 'musicchain_balance_itc',
                'musicchain_generation_mccc', 'musicchain_generation_fuel',
                'musicchain_generation_gas', 'musicchain_generation_itc',
                'last_updated'
            ]]
            
            print(f"📋 Using {len(minimal_columns)} essential columns")
            
            # Create values for the minimal columns
            values = {}
            for col in minimal_columns:
                if col == 'id':
                    values[col] = 1
                elif col == 'last_updated':
                    values[col] = 'datetime(\'now\')'
                else:
                    values[col] = 0.0
            
            # Build the SQL
            cols_str = ', '.join(minimal_columns)
            vals_str = ', '.join([f':{col}' if col != 'last_updated' else 'datetime(\'now\')' for col in minimal_columns])
            
            sql = f"INSERT INTO musicchain ({cols_str}) VALUES ({vals_str})"
            print(f"🔧 SQL: {sql}")
            
            # Execute the insert
            db.session.execute(text(sql), values)
            db.session.commit()
            
            print("✅ MusicChain record created successfully!")
            
            # Verify the record
            result = db.session.execute(text("SELECT * FROM musicchain WHERE id = 1")).fetchone()
            if result:
                print("📊 Created record:")
                for i, col in enumerate(columns):
                    if i < len(result):
                        print(f"  - {col}: {result[i]}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating MusicChain record: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def update_musicchain_balances():
    """Update MusicChain with proper balances after creation"""
    
    print("\n💰 Updating MusicChain balances...")
    
    with app.app_context():
        try:
            # Update with the expected balances from genesis transactions
            updates = {
                'musicchain_balance_mccc': 53.0,  # 213+31+161 - 103-301 + 52
                'musicchain_balance_fuel': 31.0,   # penta seed
                'musicchain_balance_gas': 93.0,    # penta seed
                'musicchain_balance_itc': 223.0,   # genesis rewards
                'musicchain_generation_mccc': 52.0,
                'musicchain_generation_fuel': 31.0,
                'musicchain_generation_gas': 93.0,
                'musicchain_generation_itc': 0.0,
                'burned_mccc': 404.0,  # 103 + 301
                'burned_total': 404.0,
                'musicchain_interaction': 0.0
            }
            
            for field, value in updates.items():
                try:
                    db.session.execute(text(f"""
                        UPDATE musicchain 
                        SET {field} = :value 
                        WHERE id = 1
                    """), {"value": value})
                    print(f"  ✅ Set {field}: {value}")
                except Exception as update_error:
                    print(f"  ⚠️  Could not update {field}: {update_error}")
            
            db.session.commit()
            
            # Verify final state
            result = db.session.execute(text("SELECT * FROM musicchain WHERE id = 1")).fetchone()
            if result:
                print("\n📊 Final MusicChain state:")
                schema = db.session.execute(text("PRAGMA table_info(musicchain)")).fetchall()
                for i, col in enumerate(schema):
                    col_name = col[1]
                    if i < len(result) and 'balance' in col_name.lower():
                        print(f"  - {col_name}: {result[i]}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error updating balances: {e}")
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting MusicChain creation (fixed)...")
    
    # Create MusicChain record
    created = create_musicchain_record()
    
    if created:
        # Update balances
        updated = update_musicchain_balances()
        
        if updated:
            print("\n🎉 MusicChain setup completed successfully!")
            print("💡 Ready to process transactions and setup admin user!")
        else:
            print("\n⚠️  MusicChain created but balance update failed")
    else:
        print("\n❌ Failed to create MusicChain record!")

if __name__ == "__main__":
    main()
