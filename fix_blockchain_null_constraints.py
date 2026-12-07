#!/usr/bin/env python3
"""
Fix null constraints for blockchain models
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from sqlalchemy import text
from extensions import db

def fix_blockchain_transaction_constraints():
    """Add proper null constraints to BlockchainTransaction model"""
    
    constraints_to_add = [
        "ALTER TABLE blockchain_transaction MODIFY COLUMN from_user VARCHAR(255) NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN to_user VARCHAR(255) NOT NULL", 
        "ALTER TABLE blockchain_transaction MODIFY COLUMN amount FLOAT NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN tx_type VARCHAR(64) NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN user_id BIGINT NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN timestamp DATETIME NOT NULL"
    ]
    
    print("🔧 Fixing BlockchainTransaction null constraints...")
    
    try:
        for constraint in constraints_to_add:
            print(f"   Executing: {constraint}")
            db.session.execute(text(constraint))
        
        db.session.commit()
        print("✅ BlockchainTransaction constraints fixed successfully!")
        
    except Exception as e:
        print(f"❌ Error fixing constraints: {e}")
        db.session.rollback()
        return False
    
    return True

def check_user_model_duplicates():
    """Check for duplicate fields in User model"""
    
    print("🔍 Checking User model for duplicate fields...")
    
    # Check if duplicates exist in database schema
    try:
        result = db.session.execute(text("""
            SELECT COLUMN_NAME, COUNT(*) as count 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'user'
            GROUP BY COLUMN_NAME 
            HAVING COUNT(*) > 1
        """))
        
        duplicates = result.fetchall()
        if duplicates:
            print("❌ Found duplicate columns:")
            for dup in duplicates:
                print(f"   - {dup[0]}: {dup[1]} occurrences")
        else:
            print("✅ No duplicate columns found in database")
            
    except Exception as e:
        print(f"⚠️  Could not check duplicates: {e}")

def verify_blockchain_constraints():
    """Verify all blockchain models have proper constraints"""
    
    print("🔍 Verifying blockchain model constraints...")
    
    critical_tables = [
        'blockchain_transaction',
        'music_chain_log', 
        'user_active_chain_block',
        'user_passive_chain_block',
        'musicchain_global_chain_block'
    ]
    
    for table in critical_tables:
        try:
            result = db.session.execute(text(f"""
                SELECT COLUMN_NAME, IS_NULLABLE 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = '{table}'
                AND COLUMN_NAME IN ('user_id', 'amount', 'tx_type', 'from_user', 'to_user')
                ORDER BY COLUMN_NAME
            """))
            
            columns = result.fetchall()
            print(f"\n📋 {table}:")
            for col in columns:
                status = "✅" if col[1] == 'NO' else "❌"
                print(f"   {status} {col[0]}: nullable={col[1]}")
                
        except Exception as e:
            print(f"❌ Error checking {table}: {e}")

if __name__ == "__main__":
    print("🚀 Starting blockchain null constraint fixes...")
    
    # Import app context
    from app import app
    with app.app_context():
        # Fix BlockchainTransaction constraints
        if fix_blockchain_transaction_constraints():
            # Check for duplicates
            check_user_model_duplicates()
            
            # Verify all constraints
            verify_blockchain_constraints()
            
            print("\n🎯 Blockchain null constraint analysis complete!")
        else:
            print("\n❌ Failed to fix constraints. Please check the errors above.")
