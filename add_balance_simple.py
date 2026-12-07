#!/usr/bin/env python3
"""
Simple script to add 300€ money_balance to user ID 1 using Flask app's database connection.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def add_test_balance():
    """Add 300€ to user ID 1's money_balance."""
    
    # Use the same connection as your app
    db_uri = 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase?charset=utf8mb4'
    
    try:
        import pymysql
        from decimal import Decimal
        
        # Parse connection details
        import re
        pattern = r'mysql\+pymysql://([^:]+):([^@]+)@([^/]+)/([^?]+)'
        match = re.match(pattern, db_uri)
        
        if not match:
            print("❌ Could not parse database URI")
            return
            
        user, password, host, database = match.groups()
        
        # Connect to database
        connection = pymysql.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            charset='utf8mb4'
        )
        cursor = connection.cursor()
        
        # Check current balance
        cursor.execute("SELECT id, username, money_balance FROM user WHERE id = 1")
        result = cursor.fetchone()
        
        if not result:
            print("❌ User ID 1 not found!")
            return
        
        user_id, username, current_balance = result
        print(f"👤 Found user: {username} (ID: {user_id})")
        print(f"💰 Current money_balance: {current_balance or 0}")
        
        # Add 300€
        if current_balance is None:
            new_balance = Decimal('300')
        else:
            new_balance = Decimal(str(current_balance)) + Decimal('300')
        
        # Update balance
        update_query = "UPDATE user SET money_balance = %s WHERE id = 1"
        cursor.execute(update_query, (float(new_balance),))
        connection.commit()
        
        print(f"✅ Updated money_balance: {new_balance}")
        print("🎉 User ID 1 now has +300€ for testing!")
        
    except Exception as e:
        print(f"❌ Error updating balance: {e}")
    finally:
        if 'connection' in locals():
            connection.close()

if __name__ == "__main__":
    print("💰 Adding Test Balance to User ID 1")
    print("=" * 40)
    add_test_balance()
