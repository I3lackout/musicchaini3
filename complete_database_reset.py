#!/usr/bin/env python3
"""
Complete database reset - keep only users 1 & 2, remove everything else
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from app import app
from extensions import db
from sqlalchemy import text
import json
from datetime import datetime

def complete_database_reset():
    """
    Complete database reset - keep only users 1 & 2, remove everything else
    Then recreate only blocks #584-#588 with proper data
    """
    
    with app.app_context():
        try:
            print("🔄 Starting complete database reset...")
            
            # Keep only users 1 (I3LACKOUT) and 2 (MusicChain)
            print("🗑️ Deleting all users except 1 & 2...")
            db.session.execute(text("DELETE FROM user WHERE id NOT IN (1, 2)"))
            
            # Delete all track data
            print("🗑️ Deleting all track data...")
            db.session.execute(text("DELETE FROM track"))
            
            # Delete all blockchain data
            print("🗑️ Deleting all blockchain data...")
            db.session.execute(text("DELETE FROM blocks"))
            db.session.execute(text("DELETE FROM transactions"))
            db.session.execute(text("DELETE FROM i3_subblock"))
            db.session.execute(text("DELETE FROM music_chain_log"))
            db.session.execute(text("DELETE FROM play_sessions"))
            db.session.execute(text("DELETE FROM pause_locks"))
            db.session.execute(text("DELETE FROM play_validations"))
            db.session.execute(text("DELETE FROM stream_interaction"))
            db.session.execute(text("DELETE FROM live_session"))
            db.session.execute(text("DELETE FROM live_session_view"))
            
            # Delete all resource data
            print("🗑️ Deleting all resource data...")
            db.session.execute(text("DELETE FROM fuel"))
            db.session.execute(text("DELETE FROM gas"))
            db.session.execute(text("DELETE FROM mc_cc"))
            db.session.execute(text("DELETE FROM resource"))
            db.session.execute(text("DELETE FROM resource_snapshot"))
            
            # Delete all interaction data
            print("🗑️ Deleting all interaction data...")
            db.session.execute(text("DELETE FROM p_interaction"))
            db.session.execute(text("DELETE FROM user_boosts"))
            db.session.execute(text("DELETE FROM user_boosting"))
            db.session.execute(text("DELETE FROM track_likenings"))
            db.session.execute(text("DELETE FROM liked_tracks"))
            db.session.execute(text("DELETE FROM user_likes"))
            db.session.execute(text("DELETE FROM user_reposts_table"))
            db.session.execute(text("DELETE FROM user_downloads_table"))
            
            # Delete all social data
            print("🗑️ Deleting all social data...")
            db.session.execute(text("DELETE FROM user_favourite"))
            db.session.execute(text("DELETE FROM user_follower"))
            db.session.execute(text("DELETE FROM user_stalk"))
            db.session.execute(text("DELETE FROM user_listened"))
            db.session.execute(text("DELETE FROM commentings"))
            db.session.execute(text("DELETE FROM commented"))
            db.session.execute(text("DELETE FROM user_listening"))
            db.session.execute(text("DELETE FROM track_follower"))
            db.session.execute(text("DELETE FROM track_following"))
            db.session.execute(text("DELETE FROM user_comments"))
            db.session.execute(text("DELETE FROM user_like"))
            db.session.execute(text("DELETE FROM user_boost"))
            db.session.execute(text("DELETE FROM user_inspiration"))
            db.session.execute(text("DELETE FROM user_promotion"))
            db.session.execute(text("DELETE FROM notifications"))
            
            # Delete all commerce data
            print("🗑️ Deleting all commerce data...")
            db.session.execute(text("DELETE FROM artist"))
            db.session.execute(text("DELETE FROM user_purchase"))
            db.session.execute(text("DELETE FROM top_up"))
            db.session.execute(text("DELETE FROM shop_purchases"))
            db.session.execute(text("DELETE FROM coin_purchases"))
            db.session.execute(text("DELETE FROM generations"))
            db.session.execute(text("DELETE FROM trades"))
            db.session.execute(text("DELETE FROM user_effectificienty"))
            db.session.execute(text("DELETE FROM trade_offer"))
            db.session.execute(text("DELETE FROM tradehistory"))
            db.session.execute(text("DELETE FROM creators_fast_track_contract"))
            
            # Delete all playlist data
            print("🗑️ Deleting all playlist data...")
            db.session.execute(text("DELETE FROM playlists"))
            db.session.execute(text("DELETE FROM playlist_tracks"))
            db.session.execute(text("DELETE FROM playlist_likes"))
            db.session.execute(text("DELETE FROM playlist_follows"))
            db.session.execute(text("DELETE FROM playlist_favourites"))
            db.session.execute(text("DELETE FROM playlist_boosts"))
            db.session.execute(text("DELETE FROM playlist_earnings_windows"))
            
            # Delete all other tables
            print("🗑️ Deleting all other data...")
            db.session.execute(text("DELETE FROM security_events"))
            db.session.execute(text("DELETE FROM banned_ips"))
            db.session.execute(text("DELETE FROM downloadings"))
            db.session.execute(text("DELETE FROM downloaded"))
            db.session.execute(text("DELETE FROM download"))
            db.session.execute(text("DELETE FROM t_interaction"))
            db.session.execute(text("DELETE FROM trackblock"))
            db.session.execute(text("DELETE FROM trackchain"))
            db.session.execute(text("DELETE FROM actionblock"))
            db.session.execute(text("DELETE FROM tracksubblock"))
            db.session.execute(text("DELETE FROM feature_request"))
            db.session.execute(text("DELETE FROM bug_reports"))
            db.session.execute(text("DELETE FROM advertiser"))
            db.session.execute(text("DELETE FROM advertising_campaign"))
            db.session.execute(text("DELETE FROM advertising_view"))
            db.session.execute(text("DELETE FROM aia_exchange"))
            db.session.execute(text("DELETE FROM campaign_rating"))
            db.session.execute(text("DELETE FROM bridge_transaction"))
            db.session.execute(text("DELETE FROM ix3_swap_log"))
            db.session.execute(text("DELETE FROM ix3_chunk_audit_log"))
            db.session.execute(text("DELETE FROM ix3_ruleset"))
            db.session.execute(text("DELETE FROM ix3_governance_proposal"))
            db.session.execute(text("DELETE FROM ix3_smart_contract"))
            db.session.execute(text("DELETE FROM ix3_consensus_node"))
            db.session.execute(text("DELETE FROM ix3_consensus_event"))
            db.session.execute(text("DELETE FROM ix3_tunnel_exchange"))
            db.session.execute(text("DELETE FROM musicchain_level_idea"))
            db.session.execute(text("DELETE FROM governance_proposal"))
            db.session.execute(text("DELETE FROM governance_vote"))
            db.session.execute(text("DELETE FROM ix3_chunk_tracker"))
            db.session.execute(text("DELETE FROM ix3_chunk_record"))
            db.session.execute(text("DELETE FROM user_active_chain_block"))
            db.session.execute(text("DELETE FROM user_passive_chain_block"))
            db.session.execute(text("DELETE FROM musicchain_global_chain_block"))
            db.session.execute(text("DELETE FROM itc_subblock"))
            db.session.execute(text("DELETE FROM i3_block"))
            db.session.execute(text("DELETE FROM i3_main_block"))
            db.session.execute(text("DELETE FROM log_entry"))
            db.session.execute(text("DELETE FROM itc_epoch_block"))
            db.session.execute(text("DELETE FROM itc_source_entry"))
            db.session.execute(text("DELETE FROM itc_allocation_entry"))
            db.session.execute(text("DELETE FROM claim_history"))
            db.session.execute(text("DELETE FROM itc_conversion"))
            db.session.execute(text("DELETE FROM scoreboard_history_new"))
            
            print("✅ All data deleted except users 1 & 2")
            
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
    complete_database_reset()
