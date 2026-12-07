#!/usr/bin/env python3
"""
Script to add 300€ money_balance to user ID 1 for testing.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extensions import db
from blockchain_models import User
from flask import Flask
from decimal import Decimal

def add_test_balance():
    """Add 300€ to user ID 1's money_balance."""
    app = Flask(__name__)
    app.config.from_object('blueprint_files.config.Config')
    
    with app.app_context():
        db.init_app(app)
        
        try:
            # Find user ID 1
            user = User.query.get(1)
            if not user:
                print("❌ User ID 1 not found!")
                return
            
            print(f"👤 Found user: {user.username} (ID: {user.id})")
            print(f"💰 Current money_balance: {user.money_balance or 0}")
            
            # Add 300€
            current_balance = Decimal(str(user.money_balance or 0))
            new_balance = current_balance + Decimal('300')
            user.money_balance = new_balance
            
            db.session.commit()
            
            print(f"✅ Updated money_balance: {new_balance}")
            print("🎉 User ID 1 now has +300€ for testing!")
            
        except Exception as e:
            print(f"❌ Error updating balance: {e}")
            db.session.rollback()

if __name__ == "__main__":
    print("💰 Adding Test Balance to User ID 1")
    print("=" * 40)
    add_test_balance()
