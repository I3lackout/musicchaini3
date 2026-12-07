#!/usr/bin/env python3
"""
Database migration script for Inspire & Promote system
Creates new tables and adds columns to existing tables
"""

import sys
import os

# Add the project directory to the Python path
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from flask import Flask
from sqlalchemy import text
from extensions import db
from blockchain_models import UserInspiration, UserPromotion
from app import app

def create_inspire_promote_tables():
    """Create the new inspire and promote tables"""
    
    with app.app_context():
        print("🔧 Creating UserInspiration table...")
        try:
            UserInspiration.__table__.create(db.engine, checkfirst=True)
            print("✅ UserInspiration table created successfully!")
        except Exception as e:
            print(f"❌ Error creating UserInspiration table: {e}")
        
        print("🔧 Creating UserPromotion table...")
        try:
            UserPromotion.__table__.create(db.engine, checkfirst=True)
            print("✅ UserPromotion table created successfully!")
        except Exception as e:
            print(f"❌ Error creating UserPromotion table: {e}")

def add_like_boost_columns():
    """Add inspiration_level and promotion_level columns to existing tables"""
    
    with app.app_context():
        print("🔧 Adding inspiration_level column to user_like table...")
        try:
            # Check if column exists
            inspector = db.inspect(db.engine)
            columns = inspector.get_columns('user_like')
            
            if 'inspiration_level' not in [col['name'] for col in columns]:
                with db.engine.connect() as conn:
                    conn.execute(text("""
                        ALTER TABLE user_like 
                        ADD COLUMN inspiration_level VARCHAR(20) DEFAULT 'casual'
                    """))
                    conn.commit()
                print("✅ inspiration_level column added to user_like table!")
            else:
                print("ℹ️ inspiration_level column already exists in user_like table")
                
        except Exception as e:
            print(f"❌ Error adding inspiration_level column: {e}")
        
        print("🔧 Adding promotion_level column to user_boost table...")
        try:
            # Check if column exists
            inspector = db.inspect(db.engine)
            columns = inspector.get_columns('user_boost')
            
            if 'promotion_level' not in [col['name'] for col in columns]:
                with db.engine.connect() as conn:
                    conn.execute(text("""
                        ALTER TABLE user_boost 
                        ADD COLUMN promotion_level VARCHAR(20) DEFAULT 'basic'
                    """))
                    conn.commit()
                print("✅ promotion_level column added to user_boost table!")
            else:
                print("ℹ️ promotion_level column already exists in user_boost table")
                
        except Exception as e:
            print(f"❌ Error adding promotion_level column: {e}")

def main():
    print("🚀 Starting Inspire & Promote Database Migration...")
    print("=" * 60)
    
    try:
        create_inspire_promote_tables()
        print()
        add_like_boost_columns()
        print()
        print("🎉 Migration completed successfully!")
        print("🔥 Inspire & Promote system is ready to use!")
        
    except Exception as e:
        print(f"💥 Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
