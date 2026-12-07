#!/usr/bin/env python3
"""
Final fix for remaining MusicChain tables
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from app import app, db
from sqlalchemy import inspect, text

def create_remaining_tables():
    """Create the remaining 11 tables that failed"""
    
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        
        print("🔧 Final MusicChain Table Fix")
        print("=" * 50)
        
        # Tables that still need to be created
        remaining_tables = [
            ('claim_history', """
                CREATE TABLE claim_history (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    claim_type VARCHAR(50) NOT NULL,
                    amount FLOAT NOT NULL,
                    claimed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id)
                )
            """),
            ('governance_vote', """
                CREATE TABLE governance_vote (
                    id INTEGER NOT NULL AUTO_INCREMENT,
                    proposal_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    choice VARCHAR(10) NOT NULL,
                    weight NUMERIC(30, 10),
                    created_at DATETIME,
                    PRIMARY KEY (id),
                    CONSTRAINT uq_gov_vote_once UNIQUE (proposal_id, user_id),
                    FOREIGN KEY (proposal_id) REFERENCES governance_proposal (id),
                    FOREIGN KEY (user_id) REFERENCES user (id)
                )
            """),
            ('itc_conversion', """
                CREATE TABLE itc_conversion (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    itc_amount FLOAT NOT NULL,
                    mccc_amount FLOAT NOT NULL,
                    converted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id)
                )
            """),
            ('liked_tracks_table', """
                CREATE TABLE liked_tracks_table (
                    user_id INTEGER,
                    track_id INTEGER,
                    PRIMARY KEY (user_id, track_id),
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (track_id) REFERENCES track (id)
                )
            """),
            ('track_follower', """
                CREATE TABLE track_follower (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    track_id BIGINT NOT NULL,
                    track_follower_count INTEGER,
                    last_track_follower DATETIME,
                    user_id INTEGER NOT NULL,
                    follower_id BIGINT NOT NULL,
                    followed_id BIGINT NOT NULL,
                    timestamp DATETIME,
                    action VARCHAR(50) NOT NULL,
                    count INTEGER NOT NULL,
                    PRIMARY KEY (id),
                    FOREIGN KEY (track_id) REFERENCES track (id),
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (follower_id) REFERENCES user (id),
                    FOREIGN KEY (followed_id) REFERENCES user (id)
                )
            """),
            ('track_following', """
                CREATE TABLE track_following (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id INTEGER NOT NULL,
                    track_id BIGINT NOT NULL,
                    follower_id BIGINT NOT NULL,
                    following_id BIGINT NOT NULL,
                    followed_id BIGINT NOT NULL,
                    timestamp DATETIME,
                    action VARCHAR(50) NOT NULL,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (track_id) REFERENCES track (id),
                    FOREIGN KEY (follower_id) REFERENCES user (id),
                    FOREIGN KEY (following_id) REFERENCES user (id),
                    FOREIGN KEY (followed_id) REFERENCES user (id)
                )
            """),
            ('user_active_chain_block', """
                CREATE TABLE user_active_chain_block (
                    user_id INTEGER NOT NULL,
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    block_index INTEGER NOT NULL,
                    previous_hash VARCHAR(128),
                    block_hash VARCHAR(128),
                    event_count INTEGER NOT NULL,
                    totals_mccc NUMERIC(24, 10),
                    totals_fuel NUMERIC(24, 10),
                    totals_gas NUMERIC(24, 10),
                    event_types JSON,
                    chunk_record_id INTEGER NOT NULL,
                    proof_ref VARCHAR(64),
                    created_at DATETIME,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id)
                )
            """),
            ('user_listened', """
                CREATE TABLE user_listened (
                    id INTEGER NOT NULL AUTO_INCREMENT,
                    listenings INTEGER NOT NULL,
                    playtime INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    track_id INTEGER NOT NULL,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (track_id) REFERENCES track (id)
                )
            """),
            ('user_passive_chain_block', """
                CREATE TABLE user_passive_chain_block (
                    user_id INTEGER NOT NULL,
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    block_index INTEGER NOT NULL,
                    previous_hash VARCHAR(128),
                    block_hash VARCHAR(128),
                    event_count INTEGER NOT NULL,
                    totals_mccc NUMERIC(24, 10),
                    totals_fuel NUMERIC(24, 10),
                    totals_gas NUMERIC(24, 10),
                    event_types JSON,
                    chunk_record_id INTEGER NOT NULL,
                    proof_ref VARCHAR(64),
                    created_at DATETIME,
                    PRIMARY KEY (id),
                    FOREIGN KEY (user_id) REFERENCES user (id)
                )
            """),
            ('user_reposting', """
                CREATE TABLE user_reposting (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    track_id INTEGER NOT NULL,
                    repost_id BIGINT NOT NULL,
                    timestamp DATETIME,
                    action VARCHAR(50) NOT NULL,
                    PRIMARY KEY (id),
                    CONSTRAINT unique_user_reposting UNIQUE (user_id, repost_id),
                    FOREIGN KEY (user_id) REFERENCES user (id),
                    FOREIGN KEY (track_id) REFERENCES track (id),
                    FOREIGN KEY (repost_id) REFERENCES user_repost (id)
                )
            """),
            ('itc_subblock', """
                CREATE TABLE itc_subblock (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    pentablock_id BIGINT NOT NULL,
                    created_at DATETIME,
                    source_pentablock_id VARCHAR(128),
                    mc_used NUMERIC(20, 9) NOT NULL,
                    fuel_used NUMERIC(20, 9) NOT NULL,
                    gas_used NUMERIC(20, 9) NOT NULL,
                    meta JSON,
                    hash VARCHAR(255),
                    nonce INTEGER,
                    i3_block_id INTEGER,
                    previous_hash VARCHAR(255),
                    used_in_itc_block BIGINT,
                    PRIMARY KEY (id),
                    FOREIGN KEY (pentablock_id) REFERENCES i3_subblock (id),
                    FOREIGN KEY (i3_block_id) REFERENCES i3_block (id),
                    FOREIGN KEY (used_in_itc_block) REFERENCES i3_block (id)
                )
            """)
        ]
        
        print("📋 Creating remaining tables...")
        success_count = 0
        for table_name, create_sql in remaining_tables:
            if table_name not in inspector.get_table_names():
                try:
                    with engine.begin() as conn:
                        conn.execute(text(create_sql))
                    print(f"  ✅ Created table: {table_name}")
                    success_count += 1
                except Exception as e:
                    print(f"  ❌ Failed to create {table_name}: {e}")
            else:
                print(f"  ✅ Table already exists: {table_name}")
                success_count += 1
        
        # Final status
        print(f"\n📊 Final Status:")
        print(f"  ✅ Created: {success_count}/{len(remaining_tables)} remaining tables")
        
        # Check overall database status
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())
        expected_tables = set(db.metadata.tables.keys())
        
        final_success = len(existing_tables & expected_tables)
        total_expected = len(expected_tables)
        
        print(f"\n🎯 Overall Database Status:")
        print(f"  📈 Success rate: {(final_success/total_expected)*100:.1f}%")
        print(f"  📊 Tables created: {final_success}/{total_expected}")
        
        if final_success == total_expected:
            print("  🎉 ALL TABLES CREATED SUCCESSFULLY!")
        else:
            still_missing = expected_tables - existing_tables
            if still_missing:
                print(f"  ❌ Still missing: {len(still_missing)} tables")
                for table in sorted(still_missing):
                    print(f"    - {table}")

if __name__ == "__main__":
    create_remaining_tables()
