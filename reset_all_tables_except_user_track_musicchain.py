#!/usr/bin/env python3
"""
Reset All Tables Except User, Track, MusicChain
- Truncates all database tables except: user, track, musicchain
- Provides a comprehensive table list for verification
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

import os
os.environ['FLASK_ENV'] = 'production'

from extensions import db
from flask import Flask
from sqlalchemy import text

# Create minimal Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# Tables to KEEP (do not truncate)
KEEP_TABLES = {'user', 'track', 'musicchain'}

# All tables to truncate (comprehensive list)
ALL_TABLES = [
    'node_model',
    'user_contribution',
    'musicchain_onchain_treasury',
    'music_chain_log',
    'reservoir_event',
    'user_sessions',
    'resource',
    'resource_snapshot',
    'scoreboard_history_new',
    'blockchain_transaction',
    'play_sessions',
    'pause_locks',
    'play_validations',
    'stream_interaction',
    'live_session',
    'live_session_view',
    'p_interaction',
    'user_boosts',
    'user_boosting',
    'track_likenings',
    'liked_tracks',
    'artist',
    'shop_purchases',
    'coin_purchases',
    'generations',
    'trades',
    'tradehistory',
    'membership',
    'creators_fast_track_contract',
    'user_favourite',
    'user_follower',
    'user_stalk',
    'user_listened',
    'commentings',
    'commented',
    'user_listening',
    'track_follower',
    'track_following',
    'user_comments',
    'user_like',
    'user_boost',
    'user_inspiration',
    'user_promotion',
    'notifications',
    'security_events',
    'banned_ips',
    'downloadings',
    'downloaded',
    'download',
    't_interaction',
    'trackblock',
    'trackchain',
    'actionblock',
    'tracksubblock',
    'bug_reports',
    'advertiser',
    'advertising_campaign',
    'advertising_view',
    'aia_exchange',
    'campaign_rating',
    'metric_snapshot_second',
    'metric_snapshot_minute',
    'metric_snapshot_hour',
    'metric_snapshot_day',
    'playlists',
    'playlist_tracks',
    'playlist_likes',
    'playlist_follows',
    'playlist_favourites',
    'playlist_boosts',
    'playlist_earnings_windows',
    'log_entry',
    'claim_history',
    'itc_conversion',
    'transactions',
    'blocks',
    'ix3_chunk_tracker',
    'ix3_smart_contract',
    'ix3_epoch_block',
    'ix3_source_entry',
    'ix3_allocation_entry',
    'ix3_ascension_bridge',
    'live_session_viewer_resource',
    'ix3_epoch_system'
]

def reset_all_tables():
    """Reset all tables except User, Track, MusicChain"""
    with app.app_context():
        print("=" * 60)
        print("COMPREHENSIVE DATABASE TABLE LIST")
        print("=" * 60)
        
        print(f"\n📋 Total tables to truncate: {len(ALL_TABLES)}")
        print(f"🔒 Tables to KEEP: {KEEP_TABLES}")
        
        print("\n--- Tables to TRUNCATE ---")
        for table in sorted(ALL_TABLES):
            print(f"  - {table}")
        
        print("\n--- Tables to KEEP ---")
        for table in sorted(KEEP_TABLES):
            print(f"  ✓ {table}")
        
        print("\n" + "=" * 60)
        print("STARTING TABLE TRUNCATION")
        print("=" * 60)
        
        success_count = 0
        error_count = 0
        
        for table_name in ALL_TABLES:
            if table_name in KEEP_TABLES:
                print(f"⏭️  Skipping {table_name} (in keep list)")
                continue
            
            try:
                # Use raw SQL to truncate table with text()
                sql = text(f"DELETE FROM {table_name}")
                db.session.execute(sql)
                db.session.commit()
                print(f"✅ Truncated: {table_name}")
                success_count += 1
            except Exception as e:
                db.session.rollback()
                print(f"❌ Error truncating {table_name}: {e}")
                error_count += 1
        
        print("\n" + "=" * 60)
        print("TRUNCATION SUMMARY")
        print("=" * 60)
        print(f"✅ Successfully truncated: {success_count} tables")
        print(f"❌ Errors: {error_count} tables")
        print(f"🔒 Kept intact: {len(KEEP_TABLES)} tables")
        
        if error_count == 0:
            print("\n✅ All tables truncated successfully!")
        else:
            print(f"\n⚠️  {error_count} tables had errors")

if __name__ == "__main__":
    reset_all_tables()
