#!/usr/bin/env python3

import sys
import os
sys.path.append('/root/MusicChain-iThree/musicchaini3')

from app import app, db
from sqlalchemy import text

def create_live_session_tables():
    """Create missing live session economics tables"""
    
    with app.app_context():
        # Create live_session_viewer_resource table
        create_viewer_resource_sql = """
        CREATE TABLE IF NOT EXISTS live_session_viewer_resource (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            user_id BIGINT NOT NULL,
            is_active BOOLEAN DEFAULT TRUE,
            is_paused BOOLEAN DEFAULT FALSE,
            current_session_start TIMESTAMP NULL,
            total_watch_time DECIMAL(15,6) DEFAULT 0.0,
            mccc_earned DECIMAL(20,8) DEFAULT 0.0,
            fuel_earned DECIMAL(20,8) DEFAULT 0.0,
            gas_burned DECIMAL(20,8) DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY unique_session_viewer (session_id, user_id),
            INDEX idx_session_id (session_id),
            INDEX idx_user_id (user_id),
            INDEX idx_is_active (is_active)
        )
        """
        
        # Create live_session_transaction table
        create_transaction_sql = """
        CREATE TABLE IF NOT EXISTS live_session_transaction (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            user_id BIGINT NOT NULL,
            interaction_type VARCHAR(32) NOT NULL,
            resource_type VARCHAR(16) NOT NULL,
            mccc_delta DECIMAL(20,8) DEFAULT 0.0,
            fuel_delta DECIMAL(20,8) DEFAULT 0.0,
            gas_delta DECIMAL(20,8) DEFAULT 0.0,
            amount DECIMAL(20,8) DEFAULT 0.0,
            interaction_metadata JSON,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_session_id (session_id),
            INDEX idx_user_id (user_id),
            INDEX idx_interaction_type (interaction_type),
            INDEX idx_timestamp (timestamp)
        )
        """
        
        # Create live_session_block table
        create_block_sql = """
        CREATE TABLE IF NOT EXISTS live_session_block (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            viewer_count INT DEFAULT 0,
            mccc_generated DECIMAL(20,8) DEFAULT 0.0,
            fuel_generated DECIMAL(20,8) DEFAULT 0.0,
            gas_generated DECIMAL(20,8) DEFAULT 0.0,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_session_id (session_id),
            INDEX idx_is_active (is_active)
        )
        """
        
        try:
            # Execute table creation
            with db.engine.connect() as conn:
                conn.execute(text(create_viewer_resource_sql))
                print("✅ Table live_session_viewer_resource created")
                
                conn.execute(text(create_transaction_sql))
                print("✅ Table live_session_transaction created")
                
                conn.execute(text(create_block_sql))
                print("✅ Table live_session_block created")
            
            print("🎉 All live session economics tables created successfully!")
            
        except Exception as e:
            print(f"❌ Error creating tables: {str(e)}")
            return False
            
        return True

if __name__ == "__main__":
    create_live_session_tables()
