#!/usr/bin/env python3
"""
Create only blocks #584-#588 without deleting existing data
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from app import app
from extensions import db
from sqlalchemy import text
import json
from datetime import datetime

def create_clean_blocks():
    """
    Create only blocks #584-#588 with proper data
    """
    
    # Block data from user's listen_summary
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
    
    with app.app_context():
        try:
            print("📋 Creating clean blocks #584-#588...")
            
            for block_id, data in blocks_data.items():
                print(f"📋 Creating block #{block_id}...")
                
                # Create block with listen_summary
                block_data = {
                    'listen_summary': {
                        'mccc': data['mccc'],
                        'fuel': data['fuel'],
                        'gas': data['gas'],
                        'playtime': data['playtime']
                    }
                }
                
                insert_block = text("""
                    INSERT IGNORE INTO blocks (id, `index`, block_type, timestamp, data, hash)
                    VALUES (:id, :id, 'listenings', NOW(), :data, CONCAT('block_', CAST(:id AS CHAR)))
                """)
                
                db.session.execute(insert_block, {
                    'id': block_id,
                    'data': json.dumps(block_data)
                })
                
                # Create 4 transactions per block
                num_transactions = 4
                for i in range(num_transactions):
                    tx_data = {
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
                        'tx_id': f"listen_{block_id}_{i+1}"
                    }
                    
                    insert_tx = text("""
                        INSERT IGNORE INTO transactions (from_user, to_user, track_id, amount, tx_type, user_id, timestamp, data, tx_id, block_id)
                        VALUES (:from_user, :to_user, :track_id, :amount, :tx_type, :user_id, :timestamp, :data, :tx_id, :block_id)
                    """)
                    
                    db.session.execute(insert_tx, {
                        'from_user': tx_data['from_user'],
                        'to_user': tx_data['to_user'],
                        'track_id': tx_data['track_id'],
                        'amount': tx_data['amount'],
                        'tx_type': tx_data['tx_type'],
                        'user_id': tx_data['user_id'],
                        'timestamp': tx_data['timestamp'],
                        'data': tx_data['data'],
                        'tx_id': tx_data['tx_id'],
                        'block_id': block_id
                    })
                
                print(f"   ✅ Created {num_transactions} transactions for block #{block_id}")
            
            db.session.commit()
            print("🎯 Clean blocks #584-#588 created successfully!")
            
        except Exception as e:
            print(f"❌ Error during creation: {e}")
            db.session.rollback()

if __name__ == "__main__":
    create_clean_blocks()
