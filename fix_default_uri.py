#!/usr/bin/env python3
"""
Fix DEFAULT_MYSQL_URI in app.py
"""

import os

def fix_default_mysql_uri():
    """Fix the DEFAULT_MYSQL_URI to use MariaDB"""
    print("🔧 Fixing DEFAULT_MYSQL_URI...")
    
    # Read current app.py
    with open('app.py', 'r') as f:
        content = f.read()
    
    # Fix DEFAULT_MYSQL_URI
    old_uri = '''DEFAULT_MYSQL_URI = os.getenv(
    "DEFAULT_MYSQL_URI",
    "sqlite:///musicchain.db",
)'''
    
    new_uri = '''DEFAULT_MYSQL_URI = os.getenv(
    "DEFAULT_MYSQL_URI",
    "mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase",
)'''
    
    if old_uri in content:
        content = content.replace(old_uri, new_uri)
        
        # Write updated content back
        with open('app.py', 'w') as f:
            f.write(content)
        
        print("✅ Fixed DEFAULT_MYSQL_URI")
        return True
    else:
        print("❌ Could not find DEFAULT_MYSQL_URI to fix")
        return False

def create_env_file():
    """Create .env file with correct database configuration"""
    print("📝 Creating .env file...")
    
    env_content = """# MusicChain Database Configuration
DATABASE_URL=mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase
DEFAULT_MYSQL_URI=mysql+pymysql://musicchain_user:secure_password@localhost/MusicChainDatabase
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

if __name__ == "__main__":
    print("🚀 Fixing DEFAULT_MYSQL_URI")
    print("="*50)
    print("")
    
    # Fix the DEFAULT_MYSQL_URI
    if fix_default_mysql_uri():
        print("")
        
        # Create .env file
        create_env_file()
        print("")
        
        print("🎉 DEFAULT_MYSQL_URI Fixed!")
        print("")
        print("📋 What was done:")
        print("- ✅ Fixed DEFAULT_MYSQL_URI to use MariaDB")
        print("- ✅ Created .env file with correct settings")
        print("")
        print("📋 Next steps:")
        print("1. Restart your web server")
        print("2. The app should now connect to MusicChainDatabase")
        print("3. Track uploads should work!")
    else:
        print("❌ Failed to fix DEFAULT_MYSQL_URI")
