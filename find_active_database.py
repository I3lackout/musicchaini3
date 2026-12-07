#!/usr/bin/env python3
"""
Find all database files and determine which one is actually being used
"""
import os
import sys
import glob

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

def find_all_db_files():
    """Find all .db files in the directory"""
    print("🔍 Searching for all database files...")
    
    db_files = []
    
    # Search in musicchaini3 directory
    for root, dirs, files in os.walk(MUSICCHAIN_PATH):
        for file in files:
            if file.endswith('.db') or file.endswith('.sqlite') or file.endswith('.sqlite3'):
                full_path = os.path.join(root, file)
                size = os.path.getsize(full_path) / (1024*1024)  # MB
                db_files.append((full_path, size))
    
    print(f"\n📊 Found {len(db_files)} database files:")
    print("=" * 80)
    
    for path, size in sorted(db_files, key=lambda x: x[1], reverse=True):
        print(f"  📁 {path}")
        print(f"     Size: {size:.2f} MB")
    
    return db_files

def check_app_config():
    """Check what database the app is configured to use"""
    print("\n🔍 Checking app configuration...")
    print("=" * 80)
    
    # Check .env file
    env_file = os.path.join(MUSICCHAIN_PATH, '.env')
    if os.path.exists(env_file):
        print(f"📄 Found .env file:")
        with open(env_file, 'r') as f:
            for line in f:
                if 'DATABASE' in line.upper() or 'SQLALCHEMY' in line.upper():
                    print(f"  {line.strip()}")
    
    # Check app.py for database config
    app_py = os.path.join(MUSICCHAIN_PATH, 'app.py')
    if os.path.exists(app_py):
        print(f"\n📄 Checking app.py for database config...")
        with open(app_py, 'r') as f:
            lines = f.readlines()
            for i, line in enumerate(lines):
                if 'SQLALCHEMY_DATABASE_URI' in line:
                    print(f"  Line {i+1}: {line.strip()}")
                    # Show next few lines for context
                    for j in range(1, 4):
                        if i+j < len(lines):
                            print(f"    {lines[i+j].strip()}")

def test_db_connection(db_path):
    """Test if we can connect to a specific database"""
    print(f"\n🔍 Testing connection to: {db_path}")
    
    try:
        import sqlite3
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Get table count
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print(f"  ✅ Connected successfully!")
        print(f"  📊 Tables found: {len(tables)}")
        
        if len(tables) > 0:
            print(f"  📋 Sample tables:")
            for table in tables[:10]:
                print(f"    - {table[0]}")
        
        # Check for user table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='user'")
        user_table = cursor.fetchone()
        if user_table:
            cursor.execute("SELECT COUNT(*) FROM user")
            user_count = cursor.fetchone()[0]
            print(f"  👥 User table exists with {user_count} users")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"  ❌ Connection failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Finding active database...")
    print("=" * 80)
    
    # Find all DB files
    db_files = find_all_db_files()
    
    # Check app config
    check_app_config()
    
    # Test connections to the largest databases
    print("\n🔍 Testing connections to largest databases...")
    print("=" * 80)
    
    if db_files:
        # Sort by size and test the top 5
        for path, size in sorted(db_files, key=lambda x: x[1], reverse=True)[:5]:
            test_db_connection(path)
    
    print("\n" + "=" * 80)
    print("✅ Search complete!")
