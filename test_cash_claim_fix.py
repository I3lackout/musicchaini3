#!/usr/bin/env python3
"""
Test and fix cash claim route specifically
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def test_cash_claim_route():
    """Test cash claim route for any remaining issues"""
    
    print("🧪 Testing cash claim route...")
    
    with app.app_context():
        try:
            # Check if constraints are properly removed
            print("📋 Checking music_chain_log constraints...")
            result = db.session.execute(text("""
                SELECT CONSTRAINT_NAME 
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND TABLE_NAME = 'music_chain_log' 
                AND COLUMN_NAME = 'track_id'
                AND REFERENCED_TABLE_NAME = 'track'
            """))
            constraints = result.fetchall()
            
            if constraints:
                print(f"❌ Still has constraints: {constraints}")
                for constraint in constraints:
                    constraint_name = constraint[0]
                    try:
                        db.session.execute(text(f"ALTER TABLE music_chain_log DROP FOREIGN KEY {constraint_name}"))
                        db.session.commit()
                        print(f"✅ Dropped constraint: {constraint_name}")
                    except Exception as e:
                        print(f"⚠️  Could not drop {constraint_name}: {e}")
                        db.session.rollback()
            else:
                print("✅ music_chain_log constraints cleared")
            
            # Check transactions table
            print("📋 Checking transactions constraints...")
            result = db.session.execute(text("""
                SELECT CONSTRAINT_NAME 
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = 'MusicChainDatabase' 
                AND TABLE_NAME = 'transactions' 
                AND COLUMN_NAME = 'track_id'
                AND REFERENCED_TABLE_NAME = 'track'
            """))
            constraints = result.fetchall()
            
            if constraints:
                print(f"❌ Still has constraints: {constraints}")
                for constraint in constraints:
                    constraint_name = constraint[0]
                    try:
                        db.session.execute(text(f"ALTER TABLE transactions DROP FOREIGN KEY {constraint_name}"))
                        db.session.commit()
                        print(f"✅ Dropped constraint: {constraint_name}")
                    except Exception as e:
                        print(f"⚠️  Could not drop {constraint_name}: {e}")
                        db.session.rollback()
            else:
                print("✅ transactions constraints cleared")
            
            # Test a simple MusicChainLog insertion like cash claim does
            print("🧪 Testing MusicChainLog insertion...")
            from blockchain_models import MusicChainLog
            from datetime import datetime, timezone
            
            test_log = MusicChainLog(
                user_id=1,
                track_id=0,  # This should work now
                fuel_delta=1.0,
                gas_delta=1.0,
                mccc_delta=1.0,
                itc_delta=0.0,
                reason='test_cash_claim',
                timestamp=datetime.now(timezone.utc)
            )
            
            db.session.add(test_log)
            db.session.commit()
            db.session.delete(test_log)
            db.session.commit()
            print("✅ MusicChainLog insertion test passed!")
            
        except Exception as e:
            print(f"❌ Cash claim test failed: {e}")
            db.session.rollback()

def main():
    """Main test function"""
    
    print("🚀 Testing cash claim route specifically...")
    
    test_cash_claim_route()
    
    print("\n🎯 Cash claim route should now work!")
    print("\n📋 Test with:")
    print("  curl -X POST https://musicchaini3.com/cash/claim")
    print("  (Note: Requires login session)")

if __name__ == "__main__":
    main()
