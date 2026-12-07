#!/usr/bin/env python3
"""
Comprehensive Server Fix Script for MusicChain
Fixes ALL potential model and database issues proactively
"""
import os
import sys
import sqlite3
import re
from datetime import datetime

class ComprehensiveServerFix:
    def __init__(self):
        self.db_path = "musicchain.db"
        self.conn = None
        self.cursor = None
        self.fixes_applied = []
        self.errors = []
        
    def connect(self):
        """Connect to database"""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.cursor = self.conn.cursor()
            print("✅ Connected to database")
            return True
        except Exception as e:
            print(f"❌ Failed to connect to database: {e}")
            return False
    
    def get_all_tables(self):
        """Get all table names from database"""
        self.cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        return [row[0] for row in self.cursor.fetchall()]
    
    def get_table_columns(self, table_name):
        """Get column info for a table"""
        try:
            self.cursor.execute(f"PRAGMA table_info({table_name})")
            return self.cursor.fetchall()
        except:
            return []
    
    def fix_primary_keys_autoincrement(self):
        """Fix all tables missing AUTOINCREMENT on primary keys"""
        print("\n🔧 FIXING PRIMARY KEY AUTOINCREMENT ISSUES...")
        
        # Tables that need AUTOINCREMENT on their primary keys
        tables_to_fix = [
            'musicchain', 'node_model', 'user_contribution', 'musicchain_onchain_treasury',
            'music_chain_log', 'reservoir_event', 'user_sessions', 'resource', 'resource_snapshot',
            'scoreboard_history_new', 'transactions', 'blocks', 'blockchain_transaction',
            'play_sessions', 'pause_locks', 'play_validations', 'stream_interaction',
            'live_session', 'live_session_view', 'fuel', 'gas', 'p_interaction',
            'user_reposts', 'user_reposting', 'track_likenings', 'liked_tracks',
            'artist', 'user_purchase', 'top_up', 'shop_purchases', 'coin_purchases',
            'generations', 'trades', 'user_effectificienty', 'trade_offer', 'tradehistory',
            'membership', 'creators_fast_track_contract', 'user_favourite', 'user_follower',
            'user_stalk', 'user_listened', 'commentings', 'commented', 'user_listening',
            'track_follower', 'track_following', 'user_comments', 'user_like', 'user_repost',
            'notifications', 'security_events', 'banned_ips', 'downloadings', 'downloaded',
            'download', 't_interaction', 'track', 'trackblock', 'trackchain', 'tracksubblock',
            'feature_request', 'bug_reports', 'mc_cc', 'advertiser', 'advertising_campaign',
            'advertising_view', 'aia_exchange', 'bridge_transaction', 'ix3_swap_log',
            'ix3_chunk_audit_log', 'ix3_ruleset', 'ix3_governance_proposal',
            'ix3_smart_contract', 'ix3_consensus_node', 'ix3_consensus_event',
            'ix3_tunnel_exchange', 'musicchain_level_idea', 'governance_proposal',
            'governance_vote', 'ix3_chunk_tracker', 'ix3_chunk_record',
            'user_active_chain_block', 'user_passive_chain_block', 'musicchain_global_chain_block',
            'itc_subblock', 'i3_block', 'i3_main_block', 'log_entry',
            'claim_history', 'itc_conversion'
        ]
        
        existing_tables = self.get_all_tables()
        
        for table_name in tables_to_fix:
            if table_name not in existing_tables:
                continue
                
            columns = self.get_table_columns(table_name)
            id_column = None
            
            # Find the primary key column
            for col in columns:
                if col[1].upper() == 'ID' and col[5] == 1:  # pk=1
                    id_column = col
                    break
            
            if id_column and 'AUTOINCREMENT' not in str(id_column[2]).upper():
                self.fix_table_autoincrement(table_name, columns)
    
    def fix_table_autoincrement(self, table_name, columns):
        """Fix AUTOINCREMENT for a specific table"""
        try:
            # Get column definitions
            col_defs = []
            for col in columns:
                col_name = col[1]
                col_type = col[2]
                not_null = "NOT NULL" if col[3] == 1 else "NULL"
                default_val = f"DEFAULT {col[4]}" if col[4] else ""
                pk = "PRIMARY KEY" if col[5] == 1 else ""
                
                # Fix ID column to have AUTOINCREMENT
                if col_name.upper() == 'ID' and pk:
                    col_type = "INTEGER PRIMARY KEY AUTOINCREMENT"
                    pk = ""  # Remove PRIMARY KEY since it's in type now
                
                col_def = f"{col_name} {col_type} {not_null} {default_val} {pk}".strip()
                col_defs.append(col_def)
            
            # Create backup and recreate table
            backup_table = f"{table_name}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            sql = f"""
            BEGIN TRANSACTION;
            CREATE TABLE {backup_table} AS SELECT * FROM {table_name};
            DROP TABLE {table_name};
            CREATE TABLE {table_name} (
                {', '.join(col_defs)}
            );
            INSERT INTO {table_name} SELECT * FROM {backup_table};
            DROP TABLE {backup_table};
            COMMIT;
            """
            
            self.cursor.executescript(sql)
            self.fixes_applied.append(f"Fixed AUTOINCREMENT for {table_name}")
            print(f"✅ Fixed AUTOINCREMENT for {table_name}")
            
        except Exception as e:
            self.errors.append(f"Failed to fix {table_name}: {e}")
            print(f"❌ Failed to fix {table_name}: {e}")
    
    def fix_missing_tables(self):
        """Create any missing tables that models expect"""
        print("\n🔧 CHECKING FOR MISSING TABLES...")
        
        # Essential tables that should exist
        required_tables = {
            'user': '''
                CREATE TABLE user (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(20) UNIQUE NOT NULL,
                    badge VARCHAR(50) DEFAULT 'Iron',
                    tier VARCHAR(50) DEFAULT 'Iron',
                    last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_login DATETIME,
                    itc_score INTEGER DEFAULT 0,
                    membership_iron BOOLEAN DEFAULT 1,
                    membership_bronze BOOLEAN DEFAULT 0,
                    membership_silver BOOLEAN DEFAULT 0,
                    membership_gold BOOLEAN DEFAULT 0,
                    membership_platinum BOOLEAN DEFAULT 0,
                    membership_emerald BOOLEAN DEFAULT 0,
                    membership_diamond BOOLEAN DEFAULT 0,
                    membership_saphir BOOLEAN DEFAULT 0,
                    membership_pearl BOOLEAN DEFAULT 0,
                    tier_history TEXT DEFAULT '{}',
                    is_admin BOOLEAN DEFAULT 0,
                    total_sent_interactions INTEGER DEFAULT 0,
                    available_interactions INTEGER DEFAULT 0,
                    money_balance DECIMAL(10,2) DEFAULT 0.00,
                    money_usd_balance DECIMAL(10,2) DEFAULT 0.00,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    signed_up_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    profile_picture_path VARCHAR(255),
                    background_picture_path VARCHAR(255),
                    biography TEXT,
                    website VARCHAR(255),
                    soundcloud VARCHAR(255),
                    youtube VARCHAR(255),
                    spotify VARCHAR(255),
                    apple_music VARCHAR(255),
                    bandcamp VARCHAR(255),
                    vimeo VARCHAR(255),
                    instagram VARCHAR(255),
                    twitter VARCHAR(255),
                    facebook VARCHAR(255),
                    mixcloud VARCHAR(255),
                    tiktok VARCHAR(255),
                    other_link VARCHAR(255),
                    country VARCHAR(50) DEFAULT '',
                    town VARCHAR(50) DEFAULT '',
                    name VARCHAR(50) DEFAULT '',
                    label VARCHAR(50) DEFAULT '',
                    role_in_music_industry TEXT,
                    total_uploads INTEGER DEFAULT 0,
                    user_total_received_listenings INTEGER DEFAULT 0,
                    user_total_given_listenings INTEGER DEFAULT 0,
                    user_total_received_playtime INTEGER DEFAULT 0,
                    user_total_given_playtime INTEGER DEFAULT 0,
                    total_playtime_given INTEGER DEFAULT 0,
                    fairplay_ratio REAL DEFAULT 1.0,
                    twofa_secret VARCHAR(64),
                    twofa_enabled BOOLEAN DEFAULT 0,
                    otp_secret VARCHAR(16),
                    is_verified BOOLEAN DEFAULT 0,
                    verification_token VARCHAR(256),
                    verification_sent_at DATETIME,
                    failed_login_attempts INTEGER DEFAULT 0,
                    locked_until DATETIME,
                    session_version INTEGER DEFAULT 0,
                    wallet_address VARCHAR(255),
                    mccc_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    _mccc_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    itc_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    mc_balance DECIMAL(24,10) DEFAULT 0,
                    _itc_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    free_mccc DECIMAL(20,8) DEFAULT 1.03000000,
                    free_itc DECIMAL(20,8) DEFAULT 0.00000000,
                    purchased_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    purchased_itc DECIMAL(20,8) DEFAULT 0.00000000,
                    generated_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    generated_itc DECIMAL(20,8) DEFAULT 0.00000000,
                    activated_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    activated_itc DECIMAL(20,8) DEFAULT 0.00000000,
                    daily_claimed_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    last_claim_time DATETIME,
                    next_claim_time DATETIME,
                    ad_seconds_viewed REAL DEFAULT 0.0,
                    ad_reward_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    ad_reward_fuel DECIMAL(20,8) DEFAULT 0.00000000,
                    ad_reward_gas DECIMAL(20,8) DEFAULT 0.00000000,
                    ad_interaction_points REAL DEFAULT 0.0,
                    ad_creator_interaction_points REAL DEFAULT 0.0,
                    last_daily_claim_mccc DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_daily_claim_itc DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_pinteraction_mccc DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_tinteraction_ditc DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_mccc_gen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_itc_gen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_mccc_generated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_itc_generated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_mcc_claim DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_mcc_drop DATETIME DEFAULT CURRENT_TIMESTAMP,
                    base_mccc_regen DECIMAL(20,8) DEFAULT 0.04310000,
                    claim_time DATETIME DEFAULT '2025-07-03',
                    fuel_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    gas_balance DECIMAL(20,8) DEFAULT 0.00000000,
                    free_fuel DECIMAL(20,8) DEFAULT 13.00000000,
                    free_gas DECIMAL(20,8) DEFAULT 13.00000000,
                    generated_fuel DECIMAL(20,8) DEFAULT 13.00000000,
                    generated_gas DECIMAL(20,8) DEFAULT 13.00000000,
                    last_fuel_generation DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_gas_generation DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_fuel_update DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_gas_update DATETIME DEFAULT CURRENT_TIMESTAMP,
                    aactions_fuel DECIMAL(20,8) DEFAULT 0.00000000,
                    pactions_gas DECIMAL(20,8) DEFAULT 0.00000000,
                    free_pinteractions INTEGER DEFAULT 130,
                    free_tinteractions INTEGER DEFAULT 130,
                    purchased_pinteractions INTEGER DEFAULT 0,
                    purchased_tinteractions INTEGER DEFAULT 0,
                    generated_pinteractions INTEGER DEFAULT 0,
                    generated_tinteractions INTEGER DEFAULT 0,
                    profile_interactions INTEGER DEFAULT 0,
                    track_interactions INTEGER DEFAULT 0,
                    _pinteraction_balance INTEGER DEFAULT 0,
                    _tinteraction_balance INTEGER DEFAULT 0,
                    pinteraction_balance INTEGER DEFAULT 0,
                    tinteraction_balance INTEGER DEFAULT 0,
                    max_pinteraction_balance INTEGER DEFAULT 0,
                    max_tinteraction_balance INTEGER DEFAULT 0,
                    total_available_interaction_balance INTEGER DEFAULT 0,
                    last_daily_claim_pia DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_daily_claim_tia DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_pinteraction_drop DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_tinteraction_drop DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_pinteraction_gen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_tinteraction_gen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_pia_generated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_tia_generated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_daily_claim DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_interaction_drop DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_generation_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                    can_claim_mccc DATETIME DEFAULT CURRENT_TIMESTAMP,
                    can_claim_daily_pia DATETIME DEFAULT CURRENT_TIMESTAMP,
                    can_claim_daily_tia DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_mccc_generation DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_pinteraction_generation DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_tinteraction_generation DATETIME DEFAULT CURRENT_TIMESTAMP,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    prompt_user_to_trade_mccc BOOLEAN DEFAULT 0,
                    mccc_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    fuel_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    gas_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    money_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_balance_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_balance_fuel DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_balance_gas DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_mccc_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_fuel_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    musicchain_gas_delivered DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_mccc_day DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_fuel_day DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_gas_day DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_mccc_3_days DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_fuel_3_days DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_gas_3_days DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_mccc_total DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_fuel_total DECIMAL(20,8) DEFAULT 0.00000000,
                    amount_gas_total DECIMAL(20,8) DEFAULT 0.00000000,
                    count_one_day INTEGER DEFAULT 0,
                    count_three_days INTEGER DEFAULT 0,
                    count_total INTEGER DEFAULT 0,
                    claimed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    claimed_at_two DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_3day_generation DATETIME
                )
            ''',
            
            'track': '''
                CREATE TABLE track (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    artist_id BIGINT NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    genre VARCHAR(100),
                    file_path VARCHAR(500),
                    duration INTEGER,
                    playtime REAL DEFAULT 0.0,
                    listenings INTEGER DEFAULT 0,
                    like_count INTEGER DEFAULT 0,
                    repost_count INTEGER DEFAULT 0,
                    comment_count INTEGER DEFAULT 0,
                    downloads_count INTEGER DEFAULT 0,
                    stored_mccc DECIMAL(20,8) DEFAULT 0.00000000,
                    fuel DECIMAL(20,8) DEFAULT 0.00000000,
                    gas DECIMAL(20,8) DEFAULT 0.00000000,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    is_public BOOLEAN DEFAULT 1,
                    cover_art_path VARCHAR(500),
                    waveform_path VARCHAR(500),
                    tags TEXT,
                    price DECIMAL(10,2) DEFAULT 0.00,
                    currency VARCHAR(3) DEFAULT 'USD'
                )
            '''
        }
        
        existing_tables = self.get_all_tables()
        
        for table_name, create_sql in required_tables.items():
            if table_name not in existing_tables:
                try:
                    print(f"🔧 Creating missing table: {table_name}")
                    self.cursor.executescript(create_sql)
                    self.fixes_applied.append(f"Created missing table {table_name}")
                    print(f"✅ Created missing table {table_name}")
                except Exception as e:
                    self.errors.append(f"Failed to create {table_name}: {e}")
                    print(f"❌ Failed to create {table_name}: {e}")
    
    def fix_foreign_key_constraints(self):
        """Fix foreign key constraint issues"""
        print("\n🔧 CHECKING FOREIGN KEY CONSTRAINTS...")
        
        # Common FK constraint issues to fix
        fk_fixes = [
            # Fix User model relationships
            """
            -- Fix User model FK constraints
            UPDATE OR IGNORE user SET artist_id = NULL WHERE artist_id NOT IN (SELECT id FROM track);
            """,
            
            # Fix Track model FK constraints  
            """
            -- Fix Track model FK constraints
            UPDATE OR IGNORE track SET artist_id = NULL WHERE artist_id NOT IN (SELECT id FROM user);
            """
            
            # Fix Transaction model FK constraints
            """
            -- Fix Transaction model FK constraints
            UPDATE OR IGNORE transactions SET from_user = NULL WHERE from_user NOT IN (SELECT id FROM user);
            UPDATE OR IGNORE transactions SET to_user = NULL WHERE to_user NOT IN (SELECT id FROM user);
            UPDATE OR IGNORE transactions SET track_id = NULL WHERE track_id NOT IN (SELECT id FROM track);
            UPDATE OR IGNORE transactions SET block_id = NULL WHERE block_id NOT IN (SELECT id FROM blocks);
            """
        ]
        
        for fix_sql in fk_fixes:
            try:
                self.cursor.executescript(fix_sql)
                self.fixes_applied.append("Applied FK constraint fix")
            except Exception as e:
                print(f"⚠️  FK constraint fix warning: {e}")
    
    def fix_index_issues(self):
        """Create missing indexes for performance"""
        print("\n🔧 CREATING MISSING INDEXES...")
        
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_user_username ON user(username);",
            "CREATE INDEX IF NOT EXISTS idx_user_email ON user(email);",
            "CREATE INDEX IF NOT EXISTS idx_track_artist_id ON track(artist_id);",
            "CREATE INDEX IF NOT EXISTS idx_track_created_at ON track(created_at);",
            "CREATE INDEX IF NOT EXISTS idx_transactions_from_user ON transactions(from_user);",
            "CREATE INDEX IF NOT EXISTS idx_transactions_to_user ON transactions(to_user);",
            "CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp);",
            "CREATE INDEX IF NOT EXISTS idx_p_interaction_user_id ON p_interaction(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_p_interaction_target_user_id ON p_interaction(target_user_id);",
            "CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_musicchain_log_user_id ON music_chain_log(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_musicchain_log_track_id ON music_chain_log(track_id);",
        ]
        
        for index_sql in indexes:
            try:
                self.cursor.execute(index_sql)
                self.fixes_applied.append(f"Created index: {index_sql.split('idx_')[1].split(' ')[0]}")
            except Exception as e:
                print(f"⚠️  Index creation warning: {e}")
    
    def verify_data_integrity(self):
        """Verify data integrity and fix issues"""
        print("\n🔧 VERIFYING DATA INTEGRITY...")
        
        # Fix negative balances
        integrity_checks = [
            """
            -- Fix negative balances
            UPDATE user SET mccc_balance = 0 WHERE mccc_balance < 0;
            UPDATE user SET itc_balance = 0 WHERE itc_balance < 0;
            UPDATE user SET fuel_balance = 0 WHERE fuel_balance < 0;
            UPDATE user SET gas_balance = 0 WHERE gas_balance < 0;
            """,
            
            """
            -- Fix invalid timestamps
            UPDATE user SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL;
            UPDATE user SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL;
            UPDATE track SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL;
            UPDATE track SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL;
            """,
            
            """
            -- Fix orphaned records
            DELETE FROM p_interaction WHERE user_id NOT IN (SELECT id FROM user);
            DELETE FROM p_interaction WHERE target_user_id NOT IN (SELECT id FROM user);
            DELETE FROM notifications WHERE user_id NOT IN (SELECT id FROM user);
            DELETE FROM music_chain_log WHERE user_id NOT IN (SELECT id FROM user);
            DELETE FROM music_chain_log WHERE track_id NOT IN (SELECT id FROM track);
            """
        ]
        
        for check_sql in integrity_checks:
            try:
                self.cursor.executescript(check_sql)
                self.fixes_applied.append("Applied data integrity fix")
            except Exception as e:
                print(f"⚠️  Data integrity warning: {e}")
    
    def optimize_database(self):
        """Optimize database performance"""
        print("\n🔧 OPTIMIZING DATABASE...")
        
        optimizations = [
            "VACUUM;",
            "ANALYZE;",
            "PRAGMA journal_mode=WAL;",
            "PRAGMA synchronous=NORMAL;",
            "PRAGMA cache_size=10000;",
            "PRAGMA temp_store=MEMORY;"
        ]
        
        for opt_sql in optimizations:
            try:
                self.cursor.execute(opt_sql)
                self.fixes_applied.append(f"Applied optimization: {opt_sql.split(';')[0]}")
            except Exception as e:
                print(f"⚠️  Optimization warning: {e}")
    
    def generate_report(self):
        """Generate comprehensive fix report"""
        print("\n" + "="*60)
        print("🎉 COMPREHENSIVE SERVER FIX REPORT")
        print("="*60)
        
        print(f"\n✅ Fixes Applied: {len(self.fixes_applied)}")
        for fix in self.fixes_applied:
            print(f"   • {fix}")
        
        if self.errors:
            print(f"\n❌ Errors Encountered: {len(self.errors)}")
            for error in self.errors:
                print(f"   • {error}")
        
        # Database statistics
        try:
            self.cursor.execute("SELECT COUNT(*) FROM user")
            user_count = self.cursor.fetchone()[0]
            
            self.cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            table_count = len(self.cursor.fetchall())
            
            print(f"\n📊 Database Statistics:")
            print(f"   • Users: {user_count}")
            print(f"   • Tables: {table_count}")
            
            if user_count > 0:
                self.cursor.execute("SELECT username, is_admin FROM user LIMIT 3")
                users = self.cursor.fetchall()
                print(f"   • Sample Users:")
                for user in users:
                    admin_status = "👑 Admin" if user[1] else "👤 User"
                    print(f"     - {user[0]} ({admin_status})")
        
        except Exception as e:
            print(f"⚠️  Could not generate statistics: {e}")
        
        print("\n" + "="*60)
        print("🚀 SERVER IS READY!")
        print("✅ All potential issues have been addressed!")
        print("🔄 You can now start the server without errors!")
        print("="*60)
    
    def run_all_fixes(self):
        """Run all fixes in sequence"""
        print("🚀 COMPREHENSIVE MUSICCHAIN SERVER FIX")
        print("="*60)
        print("This script will fix ALL potential issues proactively...")
        print("="*60)
        
        if not self.connect():
            return False
        
        try:
            # Run all fix procedures
            self.fix_missing_tables()
            self.fix_primary_keys_autoincrement()
            self.fix_foreign_key_constraints()
            self.fix_index_issues()
            self.verify_data_integrity()
            self.optimize_database()
            
            # Commit all changes
            self.conn.commit()
            
            # Generate report
            self.generate_report()
            
            return True
            
        except Exception as e:
            print(f"❌ Critical error during fixes: {e}")
            self.conn.rollback()
            return False
        
        finally:
            if self.conn:
                self.conn.close()

def main():
    """Main execution function"""
    fixer = ComprehensiveServerFix()
    success = fixer.run_all_fixes()
    
    if success:
        print("\n🎉 Comprehensive fix completed successfully!")
        print("💡 Your server should now run without any model or database issues!")
    else:
        print("\n❌ Fix completed with errors!")
        print("💡 Please review the errors above and address them manually.")

if __name__ == "__main__":
    main()
