#!/usr/bin/env python3
"""
Find the correct database file location
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app

def find_database():
    """Find the database file location"""
    
    print("🔍 Searching for database files...")
    
    # Check common locations
    search_paths = [
        os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'),
        os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree'),
        os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'database'),
        '/root/MusicChain-iThree/musicchaini3',
        '/root/MusicChain-iThree/musicchaini3/database'
    ]
    
    for path in search_paths:
        print(f"\n📁 Checking: {path}")
        try:
            files = os.listdir(path)
            db_files = [f for f in files if f.endswith('.db')]
            if db_files:
                print(f"  ✅ Found database files: {db_files}")
                for db_file in db_files:
                    full_path = os.path.join(path, db_file)
                    size = os.path.getsize(full_path)
                    print(f"    📊 {db_file}: {size:,} bytes")
            else:
                print("  ❌ No .db files found")
        except Exception as e:
            print(f"  ❌ Error accessing: {e}")
    
    # Also check app config
    print(f"\n🔧 App database config:")
    try:
        with app.app_context():
            from extensions import db
            print(f"  Database URI: {app.config.get('SQLALCHEMY_DATABASE_URI', 'Not set')}")
    except Exception as e:
        print(f"  ❌ Error checking config: {e}")

if __name__ == "__main__":
    find_database()
