#!/usr/bin/env python3
"""
Production database migration script to add tip_total column to live_session table (MySQL/MariaDB)
"""
import pymysql
import os

def add_tip_total_column_production():
    """Add tip_total column to production live_session table using MySQL"""
    
    # Production database connection details
    db_config = {
        'host': 'localhost',
        'user': 'root',
        'password': '',  # Will be read from environment or prompt
        'database': 'musicchain',
        'charset': 'utf8mb4'
    }
    
    # Try to get password from environment
    db_password = os.environ.get('MYSQL_ROOT_PASSWORD')
    if db_password:
        db_config['password'] = db_password
    
    try:
        # Connect to MySQL
        print("Connecting to production database...")
        connection = pymysql.connect(**db_config)
        cursor = connection.cursor()
        
        # Check if column already exists
        cursor.execute("SHOW COLUMNS FROM live_session LIKE 'tip_total'")
        result = cursor.fetchone()
        
        if not result:
            print("Adding tip_total column to live_session table...")
            cursor.execute("ALTER TABLE live_session ADD COLUMN tip_total FLOAT DEFAULT 0.0")
            print("✅ tip_total column added successfully")
        else:
            print("✅ tip_total column already exists")
            
        # Update existing records to have default value
        cursor.execute("UPDATE live_session SET tip_total = 0.0 WHERE tip_total IS NULL")
        connection.commit()
        print("✅ Existing records updated with default tip_total values")
        
        # Verify the column was added
        cursor.execute("SHOW COLUMNS FROM live_session")
        columns = [row[0] for row in cursor.fetchall()]
        print(f"✅ live_session table columns: {columns}")
        
        cursor.close()
        connection.close()
        return True
        
    except Exception as e:
        print(f"❌ Error adding tip_total column: {e}")
        if 'connection' in locals():
            connection.close()
        return False

if __name__ == "__main__":
    if add_tip_total_column_production():
        print("Production migration completed successfully!")
    else:
        print("Production migration failed!")
        exit(1)
