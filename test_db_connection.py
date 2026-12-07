#!/usr/bin/env python3
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Check what database URL is being used
database_url = os.getenv("DATABASE_URL", "NOT_SET")
default_mysql_uri = os.getenv("DEFAULT_MYSQL_URI", "NOT_SET")

print(f"DATABASE_URL: {database_url}")
print(f"DEFAULT_MYSQL_URI: {default_mysql_uri}")

# Test database connection
try:
    from sqlalchemy import create_engine
    preferred_db = os.getenv("DATABASE_URL", default_mysql_uri)
    print(f"Trying to connect to: {preferred_db}")
    
    engine = create_engine(preferred_db, pool_pre_ping=True)
    conn = engine.connect()
    print("✅ Database connection successful!")
    
    # Test a simple query
    result = conn.execute("SELECT DATABASE() as current_db;")
    db_name = result.fetchone()[0]
    print(f"✅ Connected to database: {db_name}")
    
    # Check if user table exists
    try:
        result = conn.execute("SHOW TABLES LIKE 'user';")
        user_table = result.fetchone()
        if user_table:
            print("✅ User table exists")
            # Count users
            result = conn.execute("SELECT COUNT(*) as user_count FROM user;")
            user_count = result.fetchone()[0]
            print(f"✅ Found {user_count} users in database")
        else:
            print("❌ User table does not exist")
    except Exception as e:
        print(f"❌ Error checking user table: {e}")
    
    conn.close()
    
except Exception as e:
    print(f"❌ Database connection failed: {e}")
