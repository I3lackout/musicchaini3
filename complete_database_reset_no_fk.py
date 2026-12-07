#!/usr/bin/env python3
"""
Complete database reset with foreign key checks disabled
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from app import app
from extensions import db
from sqlalchemy import text
import json
from datetime import datetime

def complete_database_reset_no_fk():
    """
    Complete database reset with foreign key checks disabled
    """
    
    with app.app_context():
        try:
            print("🔄 Starting complete database reset (FK checks disabled)...")
            
            # Disable foreign key checks
            db.session.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
            print("✅ Foreign key checks disabled")
            
            # Delete all data from all tables
            tables_to_clear = [
                'user_effectificienty', 'tradehistory', 'trade_offer', 'generations', 
                'coin_purchases', 'shop_purchases', 'top_up', 'user_purchase', 'artist',
                'user_inspiration', 'user_promotion', 'user_boost', 'user_like', 'user_comments',
                'track_following', 'track_follower', 'user_listening', 'commented', 'commentings',
                'user_stalk', 'user_follower', 'user_favourite', 'user_boosting', 'user_boosts',
                'p_interaction', 't_interaction', 'download', 'downloaded', 'downloadings',
                'banned_ips', 'security_events', 'playlist_earnings_windows', 'playlist_boosts',
                'playlist_favourites', 'playlist_follows', 'playlist_likes', 'playlist_tracks', 'playlists',
                'itc_conversion', 'claim_history', 'itc_allocation_entry', 'itc_source_entry', 'itc_epoch_block',
                'log_entry', 'i3_main_block', 'i3_block', 'itc_subblock', 'musicchain_global_chain_block',
                'user_passive_chain_block', 'user_active_chain_block', 'ix3_chunk_record', 'ix3_chunk_tracker',
                'governance_vote', 'governance_proposal', 'musicchain_level_idea', 'ix3_tunnel_exchange',
                'ix3_consensus_event', 'ix3_consensus_node', 'ix3_smart_contract', 'ix3_governance_proposal',
                'ix3_ruleset', 'ix3_chunk_audit_log', 'ix3_swap_log', 'bridge_transaction', 'campaign_rating',
                'aia_exchange', 'advertising_view', 'advertising_campaign', 'advertiser', 'bug_reports',
                'feature_request', 'tracksubblock', 'actionblock', 'trackchain', 'trackblock', 't_interaction',
                'download', 'downloaded', 'downloadings', 'banned_ips', 'security_events',
                'scoreboard_history_new', 'itc_conversion', 'claim_history', 'itc_allocation_entry', 'itc_source_entry',
                'itc_epoch_block', 'log_entry', 'i3_main_block', 'i3_block', 'itc_subblock',
                'musicchain_global_chain_block', 'user_passive_chain_block', 'user_active_chain_block',
                'ix3_chunk_record', 'ix3_chunk_tracker', 'governance_vote', 'governance_proposal',
                'musicchain_level_idea', 'ix3_tunnel_exchange', 'ix3_consensus_event', 'ix3_consensus_node',
                'ix3_smart_contract', 'ix3_governance_proposal', 'ix3_ruleset', 'ix3_chunk_audit_log',
                'ix3_swap_log', 'bridge_transaction', 'campaign_rating', 'aia_exchange', 'advertising_view',
                'advertising_campaign', 'advertiser', 'bug_reports', 'feature_request', 'tracksubblock',
                'actionblock', 'trackchain', 'trackblock', 't_interaction', 'download', 'downloaded',
                'downloadings', 'banned_ips', 'security_events', 'scoreboard_history_new', 'resource_snapshot',
                'resource', 'gas', 'fuel', 'mc_cc', 'live_session_view', 'live_session',
                'stream_interaction', 'play_validations', 'pause_locks', 'play_sessions', 'music_chain_log',
                'i3_subblock', 'transactions', 'blocks', 'track_likenings', 'liked_tracks',
                'user_reposts_table', 'user_downloads_table', 'user_likes', 'user_sessions', 'user',
                'track', 'user_listened', 'commentings', 'commented', 'user_listening', 'track_follower',
                'track_following', 'user_comments', 'user_like', 'user_boost', 'user_inspiration',
                'user_promotion', 'notifications', 'user_favourite', 'user_follower', 'user_stalk',
                'user_listened', 'commentings', 'commented', 'user_listening', 'track_follower',
                'track_following', 'user_comments', 'user_like', 'user_boost', 'user_inspiration',
                'user_promotion', 'notifications'
            ]
            
            for table in tables_to_clear:
                try:
                    db.session.execute(text(f"DELETE FROM {table}"))
                    print(f"   🗑️ Cleared {table}")
                except Exception as e:
                    print(f"   ⚠️ Could not clear {table}: {e}")
            
            # Keep only users 1 (I3LACKOUT) and 2 (MusicChain)
            print("🗑️ Deleting all users except 1 & 2...")
            db.session.execute(text("DELETE FROM user WHERE id NOT IN (1, 2)"))
            
            # Delete all track data
            print("🗑️ Deleting all track data...")
            db.session.execute(text("DELETE FROM track"))
            
            print("✅ All data cleared except users 1 & 2")
            
            # Re-enable foreign key checks
            db.session.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
            print("✅ Foreign key checks re-enabled")
            
            # Now create only blocks #584-#588
            print("📋 Creating clean blocks #584-#588...")
            
            blocks_data = {
                584: {
                    'mccc': 0.000023123693129600003,
                    'fuel': -0.000043061036127200000,
                    'gas': 0.000020948200000000000,
                    'playtime': 64.456
                },
                585: {
                    'mccc': 0.0000164487608600000003,
                    'fuel': -0.000030630949894999995,
                    'gas': 0.000014901249999999999,
                    'playtime': 45.85
                },
                586: {
                    'mccc': 0.000001809543070400000,
                    'fuel': -0.000003369738522800000,
                    'gas': 0.000001639300000000000,
                    'playtime': 5.044
                },
                587: {
                    'mccc': 0.000051343597314094800,
                    'fuel': -0.000095612257369586080,
                    'gas': 0.000046513155974999990,
                    'playtime': 143.117403
                },
                588: {
                    'mccc': 0.000063773119422400000,
                    'fuel': -0.000118758564386800020,
                    'gas': 0.000057773300000000000,
                    'playtime': 177.764
                }
            }
            
            for block_id, data in blocks_data.items():
                print(f"📋 Creating block #{block_id}...")
                
                block_data = {
                    'listen_summary': {
                        'mccc': data['mccc'],
                        'fuel': data['fuel'],
                        'gas': data['gas'],
                        'playtime': data['playtime']
                    }
                }
                
                insert_block = text("""
                    INSERT INTO blocks (id, `index`, block_type, timestamp, data, hash)
                    VALUES (:id, :id, 'listenings', NOW(), :data, CONCAT('block_', CAST(:id AS CHAR)))
                """)
                
                db.session.execute(insert_block, {
                    'id': block_id,
                    'data': json.dumps(block_data)
                })
                
                # Create 4 transactions per block
                num_transactions = 4
                for i in range(num_transactions):
                    insert_tx = text("""
                        INSERT INTO transactions (from_user, to_user, track_id, amount, tx_type, user_id, timestamp, data, tx_id, block_id)
                        VALUES (:from_user, :to_user, :track_id, :amount, :tx_type, :user_id, :timestamp, :data, :tx_id, :block_id)
                    """)
                    
                    db.session.execute(insert_tx, {
                        'from_user': 1,
                        'to_user': 2,
                        'track_id': 1,
                        'amount': data['playtime'] / num_transactions,
                        'tx_type': 'listen',
                        'user_id': 1,
                        'timestamp': datetime.utcnow(),
                        'data': json.dumps({
                            'mccc': data['mccc'] / num_transactions,
                            'fuel': data['fuel'] / num_transactions,
                            'gas': data['gas'] / num_transactions,
                            'playtime': data['playtime'] / num_transactions
                        }),
                        'tx_id': f"listen_{block_id}_{i+1}",
                        'block_id': block_id
                    })
                
                print(f"   ✅ Created {num_transactions} transactions for block #{block_id}")
            
            db.session.commit()
            print("🎯 Complete database reset finished! Only users 1 & 2 and blocks #584-#588 exist.")
            
        except Exception as e:
            print(f"❌ Error during reset: {e}")
            db.session.rollback()

if __name__ == "__main__":
    complete_database_reset_no_fk()
