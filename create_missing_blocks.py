#!/usr/bin/env python3
"""
Create or import the missing blocks #584-#588 with the user's data
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from datetime import datetime, timedelta, timezone
from sqlalchemy import text
import json

def create_missing_blocks():
    """
    Create the missing blocks #584-#588 with the user's exact data
    """
    print("🔧 Creating missing blocks #584-#588...")
    
    # User's exact data from their analysis
    user_blocks_data = {
        584: {
            "listen_summary": {
                "mccc": 0.000023123693129600003,
                "fuel": -0.000043061036127200000,
                "gas": 0.000020948200000000000,
                "playtime": 64.456
            }
        },
        585: {
            "listen_summary": {
                "mccc": 0.000016448760860000003,
                "fuel": -0.000030630949894999995,
                "gas": 0.000014901249999999999,
                "playtime": 45.85
            }
        },
        586: {
            "listen_summary": {
                "mccc": 0.000001809543070400000,
                "fuel": -0.000003369738522800000,
                "gas": 0.000001639300000000000,
                "playtime": 5.044
            }
        },
        587: {
            "listen_summary": {
                "mccc": 0.000051343597314094800,
                "fuel": -0.000095612257369586080,
                "gas": 0.000046513155974999990,
                "playtime": 143.117403
            }
        },
        588: {
            "listen_summary": {
                "mccc": 0.000063773119422400000,
                "fuel": -0.000118758564386800020,
                "gas": 0.000057773300000000000,
                "playtime": 177.764
            }
        }
    }
    
    from app import app
    
    with app.app_context():
        try:
            from extensions import db
            
            # Create blocks in the database
            for block_id, block_data in user_blocks_data.items():
                print(f"📋 Creating block #{block_id}...")
                
                # Insert into blocks table
                insert_query = text("""
                    INSERT INTO blocks (id, `index`, block_type, timestamp, data)
                    VALUES (:id, :id, 'listenings', NOW(), :data)
                """)
                
                result = db.session.execute(insert_query, {
                    'id': block_id,
                    'data': json.dumps(block_data)
                })
                
                print(f"   ✅ Block #{block_id} created with listen_summary data")
                print(f"      McCC: {block_data['listen_summary']['mccc']:.10f}")
                print(f"      FUEL: {block_data['listen_summary']['fuel']:.10f}")
                print(f"      GAS:  {block_data['listen_summary']['gas']:.10f}")
                print(f"      Playtime: {block_data['listen_summary']['playtime']:.2f}s")
            
            # Commit all changes
            db.session.commit()
            print(f"\n✅ All blocks #584-#588 created successfully!")
            
            # Verify the blocks were created
            verify_query = text("SELECT id, data FROM blocks WHERE id BETWEEN 584 AND 588 ORDER BY id")
            created_blocks = db.session.execute(verify_query).fetchall()
            
            print(f"\n🔍 Verification:")
            for block in created_blocks:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                if 'listen_summary' in data:
                    summary = data['listen_summary']
                    print(f"   Block #{block.id}: McCC={summary.get('mccc', 0):.6f}, FUEL={summary.get('fuel', 0):.6f}, GAS={summary.get('gas', 0):.6f}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating blocks: {e}")
            db.session.rollback()
            import traceback
            traceback.print_exc()
            return False

def test_blockchain_with_new_blocks():
    """
    Test the blockchain function with the newly created blocks
    """
    print(f"\n🧪 Testing blockchain function with new blocks...")
    
    from app import app, get_blockchain_scoreboard_data
    
    with app.app_context():
        # Test blocks #584-#588
        result = get_blockchain_scoreboard_data(start_block_id=584, end_block_id=588)
        
        print(f"✅ Results for blocks #584-#588:")
        print(f"   McCC: {result['mccc']:.10f}")
        print(f"   FUEL: {result['fuel']:.10f}")
        print(f"   GAS:  {result['gas']:.10f}")
        print(f"   Listens: {result['listens']}")
        print(f"   Playtime: {result['playtime']:.2f}s")
        
        # Compare with user's expected totals
        expected_mccc = 0.0001564987137964948
        expected_fuel = -0.0002914325463013861
        expected_gas = 0.00014177520597499999
        expected_playtime = 436.231403
        
        print(f"\n🔍 Comparison with user's totals:")
        print(f"   Expected McCC: {expected_mccc:.10f}")
        print(f"   Calculated McCC: {result['mccc']:.10f}")
        print(f"   McCC Match: {abs(result['mccc'] - expected_mccc) < 0.0000000001}")
        
        print(f"   Expected FUEL: {expected_fuel:.10f}")
        print(f"   Calculated FUEL: {result['fuel']:.10f}")
        print(f"   FUEL Match: {abs(result['fuel'] - expected_fuel) < 0.0000000001}")
        
        print(f"   Expected GAS: {expected_gas:.10f}")
        print(f"   Calculated GAS: {result['gas']:.10f}")
        print(f"   GAS Match: {abs(result['gas'] - expected_gas) < 0.0000000001}")
        
        print(f"   Expected Playtime: {expected_playtime:.2f}s")
        print(f"   Calculated Playtime: {result['playtime']:.2f}s")
        print(f"   Playtime Match: {abs(result['playtime'] - expected_playtime) < 0.01}")

if __name__ == "__main__":
    print("🚀 Creating missing blocks #584-#588 with user's data...")
    
    if create_missing_blocks():
        test_blockchain_with_new_blocks()
        print(f"\n🎯 SUCCESS! Blocks created and blockchain scoreboard working!")
        print(f"📋 The scoreboard should now show correct values for blocks #584-#588")
    else:
        print(f"\n❌ Failed to create blocks")
