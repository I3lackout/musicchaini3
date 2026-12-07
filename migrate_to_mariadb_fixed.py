#!/usr/bin/env python3
"""
Data Migration: SQLite to MariaDB
"""

import os
import sys
import sqlite3
import pymysql

def check_mariadb_support():
    """Check if MariaDB/MySQL support is available"""
    print("🔍 Checking MariaDB/MySQL support...")
    
    try:
        import pymysql
        print("✅ PyMySQL is available")
        return True
    except ImportError:
        print("❌ PyMySQL not installed")
        print("📦 Installing PyMySQL...")
        os.system("pip3 install pymysql")
        return True

def create_mariadb_config():
    """Create MariaDB configuration"""
    print("🔧 Creating MariaDB configuration...")
    
    config_content = """# MariaDB Configuration for MusicChain
# Add this to your environment or .env file

# Database Configuration
DATABASE_URL=mysql+pymysql://musicchain_user:musicchain_password@localhost/musicchain_db

# Alternative: Direct configuration
# DB_HOST=localhost
# DB_PORT=3306
# DB_USER=musicchain_user
# DB_PASSWORD=musicchain_password
# DB_NAME=musicchain_db

# MariaDB Connection Settings
SQLALCHEMY_DATABASE_URI=mysql+pymysql://musicchain_user:musicchain_password@localhost/musicchain_db
SQLALCHEMY_TRACK_MODIFICATIONS=False
SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 10, 'pool_recycle': 3600}
"""
    
    with open('mariadb_config.txt', 'w') as f:
        f.write(config_content)
    
    print("✅ MariaDB configuration saved to mariadb_config.txt")

def setup_mariadb_commands():
    """Create setup commands for MariaDB"""
    commands = """#!/bin/bash
# MariaDB Setup Commands
# Run these commands on your server

# 1. Install MariaDB
sudo apt update
sudo apt install mariadb-server mariadb-client

# 2. Start and enable MariaDB
sudo systemctl start mariadb
sudo systemctl enable mariadb

# 3. Secure MariaDB
sudo mysql_secure_installation

# 4. Create database and user
sudo mysql -u root -p << EOF
CREATE DATABASE musicchain_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'musicchain_user'@'localhost' IDENTIFIED BY 'musicchain_password';
GRANT ALL PRIVILEGES ON musicchain_db.* TO 'musicchain_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
EOF

# 5. Test connection
mysql -u musicchain_user -p musicchain_db

# 6. Install Python MySQL connector
pip3 install pymysql

# 7. Update app.py to use MariaDB
# Change the DATABASE_URL environment variable or app config
"""
    
    with open('setup_mariadb.sh', 'w') as f:
        f.write(commands)
    
    os.chmod('setup_mariadb.sh', 0o755)
    print("✅ MariaDB setup commands saved to setup_mariadb.sh")

def update_app_config():
    """Create updated app configuration for MariaDB"""
    config_update = """# Update this section in app.py

# Replace this line:
preferred_db = os.getenv("DATABASE_URL", 'sqlite:///musicchain.db')

# With this:
preferred_db = os.getenv("DATABASE_URL", 'mysql+pymysql://musicchain_user:musicchain_password@localhost/musicchain_db')

# Or add conditional database selection:
if os.getenv("USE_MARIADB", "false").lower() == "true":
    preferred_db = os.getenv("DATABASE_URL", 'mysql+pymysql://musicchain_user:musicchain_password@localhost/musicchain_db')
else:
    preferred_db = os.getenv("DATABASE_URL", 'sqlite:///musicchain.db')
"""
    
    with open('app_config_update.txt', 'w') as f:
        f.write(config_update)
    
    print("✅ App configuration update saved to app_config_update.txt")

def migrate_data():
    """Migrate data from SQLite to MariaDB"""
    print("🔄 Migrating data from SQLite to MariaDB...")
    
    try:
        # SQLite connection
        sqlite_conn = sqlite3.connect('musicchain.db')
        sqlite_cursor = sqlite_conn.cursor()
        
        # MariaDB connection
        mariadb_conn = pymysql.connect(
            host='localhost',
            user='musicchain_user',
            password='musicchain_password',
            database='musicchain_db',
            charset='utf8mb4'
        )
        mariadb_cursor = mariadb_conn.cursor()
        
        # Get all tables from SQLite
        sqlite_cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = sqlite_cursor.fetchall()
        
        print(f"📊 Found {len(tables)} tables to migrate")
        
        for table_name, in tables:
            print(f"🔄 Migrating {table_name}...")
            
            # Get table structure
            sqlite_cursor.execute(f"SELECT * FROM {table_name}")
            data = sqlite_cursor.fetchall()
            
            if data:
                # Get column names
                sqlite_cursor.execute(f"PRAGMA table_info({table_name})")
                columns = sqlite_cursor.fetchall()
                col_names = [col[1] for col in columns]
                
                # Insert data into MariaDB
                placeholders = ','.join(['%s' for _ in col_names])
                insert_sql = f"INSERT INTO {table_name} ({','.join(col_names)}) VALUES ({placeholders})"
                
                try:
                    mariadb_cursor.executemany(insert_sql, data)
                    print(f"  ✅ Migrated {len(data)} records")
                except Exception as e:
                    print(f"  ⚠️ Error migrating {table_name}: {e}")
        
        # Commit changes
        mariadb_conn.commit()
        sqlite_conn.close()
        mariadb_conn.close()
        
        print("✅ Migration completed!")
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 MariaDB Migration Setup")
    print("="*50)
    print("")
    
    print("📋 Migration Plan:")
    print("1. Install and configure MariaDB")
    print("2. Create database and user")
    print("3. Update application configuration")
    print("4. Migrate existing data")
    print("5. Test with MariaDB")
    print("")
    
    # Check support
    check_mariadb_support()
    print("")
    
    # Create all necessary files
    create_mariadb_config()
    setup_mariadb_commands()
    update_app_config()
    
    print("")
    print("🎉 Migration files created!")
    print("")
    print("📋 Next steps:")
    print("1. Run: bash setup_mariadb.sh")
    print("2. Update app.py with the new configuration")
    print("3. Run: python3 migrate_to_mariadb.py --migrate")
    print("4. Test your application with MariaDB")
    print("")
    print("🔧 Benefits of MariaDB:")
    print("- ✅ Better auto-increment handling")
    print("- ✅ More robust for production")
    print("- ✅ Better performance for large datasets")
    print("- ✅ Proper foreign key constraints")
    print("- ✅ Better concurrent access handling")
    
    # Check if migration is requested
    if len(sys.argv) > 1 and sys.argv[1] == '--migrate':
        print("\n🔄 Starting data migration...")
        migrate_data()
