#!/usr/bin/env python3
"""
Create LiveSessionChat table for SIA chat integration - Simple version
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import mysql.connector
from datetime import datetime

def create_chat_table_simple():
    """Create the live_session_chat table using raw MySQL"""
    try:
        # Database connection
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='root',
            database='musicchain'
        )
        cursor = conn.cursor()
        
        # Create table SQL
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS live_session_chat (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            session_id BIGINT NOT NULL,
            user_id BIGINT NOT NULL,
            message_type VARCHAR(20) NOT NULL DEFAULT 'text',
            interaction_type VARCHAR(20) NULL,
            resource_type VARCHAR(10) NULL,
            amount DECIMAL(20, 8) NULL,
            message TEXT NULL,
            username VARCHAR(100) NOT NULL,
            timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
            INDEX idx_session_id (session_id),
            INDEX idx_user_id (user_id),
            INDEX idx_timestamp (timestamp)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
        
        cursor.execute(create_table_sql)
        conn.commit()
        
        # Verify table exists
        cursor.execute("SHOW TABLES LIKE 'live_session_chat'")
        result = cursor.fetchone()
        
        if result:
            print("✅ LiveSessionChat table created successfully!")
            print(f"📊 Table 'live_session_chat' exists and is ready")
            
            # Show table structure
            cursor.execute("DESCRIBE live_session_chat")
            columns = cursor.fetchall()
            print("📋 Table structure:")
            for column in columns:
                print(f"   - {column[0]}: {column[1]}")
        else:
            print("❌ Table creation failed!")
            
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error creating chat table: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    create_chat_table_simple()
