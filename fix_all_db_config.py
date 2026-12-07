#!/usr/bin/env python3
"""
Fix All Database Configurations in app.py
"""

import os
import sys

def fix_app_database_config():
    """Fix all database configurations to use MusicChainDatabase"""
    print("🔧 Fixing all database configurations in app.py...")
    
    # Read current app.py
    with open('app.py', 'r') as f:
        content = f.read()
    
    # Fix all database configurations
    replacements = [
        # Fix the main database configuration
        ("preferred_db = os.getenv(\"DATABASE_URL\", 'sqlite:///musicchain.db')", 
         "preferred_db = os.getenv(\"DATABASE_URL\", 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase')"),
        
        # Fix any remaining sqlite references
        ("'sqlite:///musicchain.db'", "'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'"),
        
        # Fix DEFAULT_MYSQL_URI if it exists
        ("DEFAULT_MYSQL_URI = 'sqlite:///musicchain.db'", 
         "DEFAULT_MYSQL_URI = 'mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase'"),
    ]
    
    changes_made = 0
    for old_text, new_text in replacements:
        if old_text in content:
            content = content.replace(old_text, new_text)
            changes_made += 1
            print(f"✅ Fixed: {old_text[:50]}...")
        else:
            print(f"⚠️ Not found: {old_text[:50]}...")
    
    # Write updated content back
    with open('app.py', 'w') as f:
        f.write(content)
    
    print(f"✅ Made {changes_made} configuration changes")
    return changes_made > 0

def create_env_file():
    """Create .env file with correct database configuration"""
    print("📝 Creating .env file...")
    
    env_content = """# MusicChain Database Configuration
DATABASE_URL=mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase
USE_MARIADB=true

# Flask Configuration
FLASK_ENV=production
SECRET_KEY=your-secret-key-here

# MariaDB Settings
DB_HOST=localhost
DB_PORT=3306
DB_USER=musicchain_user
DB_PASSWORD=secure_password
DB_NAME=MusicChainDatabase
"""
    
    with open('.env', 'w') as f:
        f.write(env_content)
    
    print("✅ .env file created")

def test_database_connection():
    """Test the database connection"""
    print("🧪 Testing database connection...")
    
    try:
        import pymysql
        
        conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='secure_password',
            database='MusicChainDatabase',
            charset='utf8mb4'
        )
        
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'MusicChainDatabase'")
        table_count = cursor.fetchone()[0]
        
        print(f"✅ Connected to MusicChainDatabase!")
        print(f"📊 Found {table_count} tables")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Connection test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Fixing All Database Configurations")
    print("="*50)
    print("")
    
    # Fix app.py configurations
    if fix_app_database_config():
        print("")
        
        # Create .env file
        create_env_file()
        print("")
        
        # Test connection
        if test_database_connection():
            print("")
            print("🎉 Database Configuration Fixed!")
            print("")
            print("📋 What was done:")
            print("- ✅ Fixed all DATABASE_URL configurations")
            print("- ✅ Created .env file")
            print("- ✅ Tested database connection")
            print("")
            print("📋 Next steps:")
            print("1. Restart your web server")
            print("2. The app should now connect to MusicChainDatabase")
            print("3. Track uploads should work!")
        else:
            print("❌ Database connection test failed")
    else:
        print("❌ No configuration changes made")
