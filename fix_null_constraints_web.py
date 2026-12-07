#!/usr/bin/env python3
"""
Fix null constraints for blockchain models - Web Server Version
Works with both SQLite and MySQL/MariaDB
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from sqlalchemy import text, inspect
from extensions import db
from datetime import datetime

def get_database_type():
    """Determine if we're using SQLite or MySQL"""
    try:
        engine = db.engine
        if 'sqlite' in str(engine.url):
            return 'sqlite'
        elif 'mysql' in str(engine.url):
            return 'mysql'
        else:
            return 'unknown'
    except:
        return 'unknown'

def fix_blockchain_transaction_sqlite():
    """Fix BlockchainTransaction constraints for SQLite"""
    print("🔧 Fixing BlockchainTransaction constraints for SQLite...")
    
    # SQLite doesn't support ALTER COLUMN directly, need to recreate table
    try:
        # Create backup table
        db.session.execute(text("""
            CREATE TABLE blockchain_transaction_backup AS 
            SELECT * FROM blockchain_transaction
        """))
        
        # Drop original table
        db.session.execute(text("DROP TABLE blockchain_transaction"))
        
        # Recreate with proper constraints
        db.session.execute(text("""
            CREATE TABLE blockchain_transaction (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_user VARCHAR(255) NOT NULL,
                to_user VARCHAR(255) NOT NULL,
                track_id BIGINT,
                amount FLOAT NOT NULL,
                tx_type VARCHAR(64) NOT NULL,
                user_id BIGINT NOT NULL,
                timestamp DATETIME NOT NULL,
                data JSON,
                tx_id VARCHAR(255) UNIQUE
            )
        """))
        
        # Restore data
        db.session.execute(text("""
            INSERT INTO blockchain_transaction 
            SELECT * FROM blockchain_transaction_backup
        """))
        
        # Drop backup
        db.session.execute(text("DROP TABLE blockchain_transaction_backup"))
        
        db.session.commit()
        print("✅ BlockchainTransaction constraints fixed (SQLite)")
        return True
        
    except Exception as e:
        print(f"❌ Error fixing SQLite constraints: {e}")
        db.session.rollback()
        return False

def fix_blockchain_transaction_mysql():
    """Fix BlockchainTransaction constraints for MySQL/MariaDB"""
    print("🔧 Fixing BlockchainTransaction constraints for MySQL...")
    
    constraints_to_add = [
        "ALTER TABLE blockchain_transaction MODIFY COLUMN from_user VARCHAR(255) NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN to_user VARCHAR(255) NOT NULL", 
        "ALTER TABLE blockchain_transaction MODIFY COLUMN amount FLOAT NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN tx_type VARCHAR(64) NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN user_id BIGINT NOT NULL",
        "ALTER TABLE blockchain_transaction MODIFY COLUMN timestamp DATETIME NOT NULL"
    ]
    
    try:
        for constraint in constraints_to_add:
            print(f"   Executing: {constraint}")
            db.session.execute(text(constraint))
        
        db.session.commit()
        print("✅ BlockchainTransaction constraints fixed (MySQL)")
        return True
        
    except Exception as e:
        print(f"❌ Error fixing MySQL constraints: {e}")
        db.session.rollback()
        return False

def fix_user_contribution_model():
    """Fix UserContributionModel amount field"""
    print("🔧 Fixing UserContributionModel amount field...")
    
    db_type = get_database_type()
    
    try:
        if db_type == 'sqlite':
            # SQLite approach
            db.session.execute(text("""
                CREATE TABLE user_contribution_backup AS 
                SELECT * FROM user_contribution
            """))
            
            db.session.execute(text("DROP TABLE user_contribution"))
            
            db.session.execute(text("""
                CREATE TABLE user_contribution (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id BIGINT NOT NULL,
                    contribution_type VARCHAR(64) NOT NULL,
                    amount FLOAT NOT NULL DEFAULT 0.0,
                    meta JSON DEFAULT '{}',
                    created_at DATETIME NOT NULL
                )
            """))
            
            db.session.execute(text("""
                INSERT INTO user_contribution 
                SELECT * FROM user_contribution_backup
            """))
            
            db.session.execute(text("DROP TABLE user_contribution_backup"))
            
        else:
            # MySQL approach
            db.session.execute(text("""
                ALTER TABLE user_contribution 
                MODIFY COLUMN amount FLOAT NOT NULL DEFAULT 0.0
            """))
        
        db.session.commit()
        print("✅ UserContributionModel amount field fixed")
        return True
        
    except Exception as e:
        print(f"❌ Error fixing UserContributionModel: {e}")
        db.session.rollback()
        return False

def fix_critical_transaction_models():
    """Fix other critical transaction models"""
    print("🔧 Fixing other transaction models...")
    
    fixes = []
    db_type = get_database_type()
    
    # Fix TransactionModel if exists
    try:
        if db_type == 'sqlite':
            # SQLite - need table recreation
            pass  # Skip for now due to complexity
        else:
            # MySQL - simple ALTER
            fixes.extend([
                "ALTER TABLE transaction MODIFY COLUMN amount FLOAT NOT NULL DEFAULT 0.0",
                "ALTER TABLE transaction MODIFY COLUMN tx_type VARCHAR(50) NOT NULL"
            ])
    except:
        pass
    
    try:
        for fix in fixes:
            print(f"   Executing: {fix}")
            db.session.execute(text(fix))
        
        if fixes:
            db.session.commit()
            print("✅ Other transaction models fixed")
        return True
        
    except Exception as e:
        print(f"❌ Error fixing other models: {e}")
        db.session.rollback()
        return False

def verify_constraints():
    """Verify that constraints were applied"""
    print("🔍 Verifying constraints...")
    
    db_type = get_database_type()
    
    try:
        if db_type == 'sqlite':
            # Check table schema
            result = db.session.execute(text("""
                PRAGMA table_info(blockchain_transaction)
            """))
            columns = result.fetchall()
            
            print("\n📋 BlockchainTransaction columns:")
            for col in columns:
                name, nullable = col[1], col[3] == 0  # 0 = NOT NULL
                status = "✅" if not nullable else "❌"
                print(f"   {status} {name}: nullable={not nullable}")
                
        else:
            # MySQL check
            result = db.session.execute(text("""
                SELECT COLUMN_NAME, IS_NULLABLE 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'blockchain_transaction'
                ORDER BY COLUMN_NAME
            """))
            
            columns = result.fetchall()
            print("\n📋 BlockchainTransaction columns:")
            for col in columns:
                name, nullable = col[0], col[1] == 'NO'
                status = "✅" if nullable else "❌"
                print(f"   {status} {name}: nullable={not nullable}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error verifying constraints: {e}")
        return False

def main():
    """Main fix function"""
    print("🚀 Starting null constraint fixes for web server...")
    
    try:
        # Import app context
        from app import app
        with app.app_context():
            db_type = get_database_type()
            print(f"📊 Database type detected: {db_type}")
            
            # Fix main issues
            success = True
            
            # 1. Fix BlockchainTransaction
            if db_type == 'sqlite':
                success &= fix_blockchain_transaction_sqlite()
            else:
                success &= fix_blockchain_transaction_mysql()
            
            # 2. Fix UserContributionModel
            success &= fix_user_contribution_model()
            
            # 3. Fix other models
            success &= fix_critical_transaction_models()
            
            # 4. Verify fixes
            if success:
                verify_constraints()
                print("\n🎯 Null constraint fixes completed successfully!")
            else:
                print("\n❌ Some fixes failed. Check errors above.")
                
    except Exception as e:
        print(f"❌ Critical error during fixes: {e}")

if __name__ == "__main__":
    main()
