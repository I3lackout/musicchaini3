#!/usr/bin/env python3
"""
Fix table creation for MusicChain database
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def create_tables_step_by_step():
    """Create tables in correct dependency order"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 MusicChain Table Fixer")
        print("=" * 50)
        
        # Step 1: Create core tables without foreign keys first
        core_tables = [
            ('user', """
                CREATE TABLE user (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    username VARCHAR(80) UNIQUE,
                    email VARCHAR(120) UNIQUE,
                    password_hash VARCHAR(255),
                    badge VARCHAR(20),
                    mccc_balance FLOAT DEFAULT 0.0,
                    fuel_balance FLOAT DEFAULT 0.0,
                    gas_balance FLOAT DEFAULT 0.0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_seen DATETIME,
                    is_active BOOL DEFAULT TRUE,
                    PRIMARY KEY (id)
                )
            """),
            ('track', """
                CREATE TABLE track (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT,
                    artistname VARCHAR(255),
                    trackname VARCHAR(255),
                    title VARCHAR(255),
                    audio_filename VARCHAR(255),
                    track_image_filename VARCHAR(255),
                    waveform_image_filename VARCHAR(255),
                    background_image_filename VARCHAR(255),
                    video_filename VARCHAR(255),
                    uploaded_at DATETIME,
                    file_hash VARCHAR(255),
                    upload_count INTEGER DEFAULT 0,
                    genre VARCHAR(100),
                    listenings INTEGER DEFAULT 0,
                    total_given_playtime FLOAT DEFAULT 0.0,
                    total_received_playtime FLOAT DEFAULT 0.0,
                    total_given_listenings INTEGER DEFAULT 0,
                    total_received_listenings INTEGER DEFAULT 0,
                    playtime FLOAT DEFAULT 0.0,
                    length INTEGER,
                    description TEXT,
                    downloads_count INTEGER DEFAULT 0,
                    like_count INTEGER DEFAULT 0,
                    repost_count INTEGER DEFAULT 0,
                    track_followers_count INTEGER DEFAULT 0,
                    comment_count INTEGER DEFAULT 0,
                    status VARCHAR(50),
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id)
                )
            """),
            ('blocks', """
                CREATE TABLE blocks (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    `index` INTEGER NOT NULL,
                    timestamp DATETIME,
                    data TEXT,
                    previous_hash VARCHAR(64),
                    proof VARCHAR(128),
                    hash VARCHAR(128),
                    nonce INTEGER,
                    block_type VARCHAR(50),
                    is_mined BOOL DEFAULT FALSE,
                    miner_address VARCHAR(255),
                    sub_blocks TEXT,
                    session_id VARCHAR(64),
                    committed_playtime FLOAT,
                    track_id BIGINT,
                    user_id BIGINT,
                    playtime_contributed FLOAT,
                    playtime_rounded INTEGER,
                    is_phantom BOOL DEFAULT FALSE,
                    repaired BOOL DEFAULT FALSE,
                    creator_id BIGINT,
                    PRIMARY KEY (id),
                    UNIQUE (`index`)
                )
            """),
            ('transactions', """
                CREATE TABLE transactions (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    from_user BIGINT,
                    to_user BIGINT,
                    track_id BIGINT,
                    amount FLOAT,
                    tx_type VARCHAR(50),
                    timestamp DATETIME,
                    tx_id VARCHAR(64),
                    data TEXT,
                    user_id BIGINT,
                    block_id BIGINT,
                    PRIMARY KEY (id),
                    UNIQUE (tx_id)
                )
            """),
            ('notifications', """
                CREATE TABLE notifications (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    track_id BIGINT,
                    message VARCHAR(255) NOT NULL,
                    message2 VARCHAR(255),
                    timestamp DATETIME NOT NULL,
                    is_read BOOL NOT NULL DEFAULT FALSE,
                    notif_type VARCHAR(50) NOT NULL,
                    group_key VARCHAR(100),
                    count INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (id)
                )
            """),
            ('t_interaction', """
                CREATE TABLE t_interaction (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT,
                    track_id INTEGER,
                    track_owner_id BIGINT,
                    interaction_type VARCHAR(50) NOT NULL,
                    timestamp DATETIME,
                    mined BOOL DEFAULT FALSE,
                    PRIMARY KEY (id)
                )
            """),
            ('p_interaction', """
                CREATE TABLE p_interaction (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT,
                    target_user_id BIGINT,
                    interaction_type VARCHAR(50) NOT NULL,
                    timestamp DATETIME,
                    mined BOOL DEFAULT FALSE,
                    PRIMARY KEY (id)
                )
            """)
        ]
        
        print("📋 Creating core tables...")
        for table_name, create_sql in core_tables:
            if table_name not in inspector.get_table_names():
                try:
                    with engine.begin() as conn:
                        conn.execute(text(create_sql))
                    print(f"  ✅ Created table: {table_name}")
                except Exception as e:
                    print(f"  ❌ Failed to create {table_name}: {e}")
            else:
                print(f"  ✅ Table already exists: {table_name}")
        
        # Step 2: Add foreign keys after core tables exist
        print("\n🔗 Adding foreign key constraints...")
        
        foreign_keys = [
            ("ALTER TABLE track ADD CONSTRAINT fk_track_user FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE blocks ADD CONSTRAINT fk_blocks_track FOREIGN KEY (track_id) REFERENCES track (id) ON DELETE SET NULL"),
            ("ALTER TABLE blocks ADD CONSTRAINT fk_blocks_user FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE blocks ADD CONSTRAINT fk_blocks_creator FOREIGN KEY (creator_id) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE transactions ADD CONSTRAINT fk_tx_from_user FOREIGN KEY (from_user) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE transactions ADD CONSTRAINT fk_tx_to_user FOREIGN KEY (to_user) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE transactions ADD CONSTRAINT fk_tx_track FOREIGN KEY (track_id) REFERENCES track (id) ON DELETE SET NULL"),
            ("ALTER TABLE transactions ADD CONSTRAINT fk_tx_user FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE SET NULL"),
            ("ALTER TABLE transactions ADD CONSTRAINT fk_tx_block FOREIGN KEY (block_id) REFERENCES blocks (id) ON DELETE CASCADE"),
            ("ALTER TABLE notifications ADD CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES user (id)"),
            ("ALTER TABLE notifications ADD CONSTRAINT fk_notif_track FOREIGN KEY (track_id) REFERENCES track (id) ON DELETE SET NULL"),
            ("ALTER TABLE t_interaction ADD CONSTRAINT fk_ti_user FOREIGN KEY (user_id) REFERENCES user (id)"),
            ("ALTER TABLE t_interaction ADD CONSTRAINT fk_ti_track FOREIGN KEY (track_id) REFERENCES track (id)"),
            ("ALTER TABLE t_interaction ADD CONSTRAINT fk_ti_owner FOREIGN KEY (track_owner_id) REFERENCES user (id)"),
            ("ALTER TABLE p_interaction ADD CONSTRAINT fk_pi_user FOREIGN KEY (user_id) REFERENCES user (id)"),
            ("ALTER TABLE p_interaction ADD CONSTRAINT fk_pi_target FOREIGN KEY (target_user_id) REFERENCES user (id)")
        ]
        
        for fk_sql in foreign_keys:
            try:
                with engine.begin() as conn:
                    conn.execute(text(fk_sql))
                print(f"  ✅ Added foreign key: {fk_sql.split()[2]}")
            except Exception as e:
                if "Duplicate key name" in str(e) or "already exists" in str(e):
                    print(f"  ✅ Foreign key already exists: {fk_sql.split()[2]}")
                else:
                    print(f"  ❌ Failed to add foreign key: {e}")
        
        # Step 3: Now create all remaining tables with SQLAlchemy
        print("\n🚀 Creating remaining tables with SQLAlchemy...")
        try:
            db.create_all()
            print("  ✅ SQLAlchemy create_all() completed")
        except Exception as e:
            print(f"  ❌ SQLAlchemy create_all() failed: {e}")
        
        # Final check
        print("\n📊 Final table status:")
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())
        expected_tables = set(db.metadata.tables.keys())
        
        success_count = len(existing_tables & expected_tables)
        total_count = len(expected_tables)
        
        print(f"  🎯 Success: {success_count}/{total_count} tables created")
        print(f"  📈 Success rate: {(success_count/total_count)*100:.1f}%")
        
        missing = expected_tables - existing_tables
        if missing:
            print(f"  ❌ Still missing: {len(missing)} tables")
            for table in sorted(missing):
                print(f"    - {table}")

if __name__ == "__main__":
    create_tables_step_by_step()
