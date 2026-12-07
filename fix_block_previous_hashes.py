#!/usr/bin/env python3
"""
Fix blockchain blocks with incorrect previous_hash values.

Blocks to fix:
- Block #18 (trades): previous_hash is 0, should point to block #17
- Block #19 (Action Block): previous_hash might be incorrect, should point to block #18
- Block #20 (listenings): previous_hash is 0, should point to action block #19
"""

import sys
import os
import pymysql
from sqlalchemy import create_engine, MetaData, Table, select, update

# Direct MySQL connection (use localhost when running on the remote server)
db_uri = 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase'

def fix_block_previous_hashes():
    """Fix the previous_hash values for blocks #18 and #19"""
    
    print("🔍 Investigating blockchain blocks...")
    
    # Hashes from user's information
    block_17_hash = "f6cb69df15596e81f1e027335eb07c1000d6854e0aa1c3fb607256259a4d37c7"
    block_18_hash = "21c1507e6ffcff76ab6274d62f822f7460c46c3506833c672d3053c7a2604bd2"
    action_block_19_hash = "b102dd0f2c0a59f6e369a8d457c79a013dcb7c87c5d0247b67306e9ff1d318fb"
    block_20_hash = "9947b8f65d1a283bea02ce1d7ff9b5df27d727f17d3451f8c5cf3a8d1226f0f7"
    
    try:
        # Create engine
        engine = create_engine(db_uri)
        
        # Reflect the tables
        metadata = MetaData()
        metadata.reflect(bind=engine)
        
        # Get tables
        blocks_table = metadata.tables['blocks']
        actionblock_table = metadata.tables['actionblock']
        
        with engine.connect() as conn:
            # Get block #17 (interactions) by hash
            stmt_17 = select(blocks_table).where(blocks_table.c.hash == block_17_hash)
            result_17 = conn.execute(stmt_17).fetchone()
            
            if result_17:
                print(f"\n✅ Block #17 found (interactions):")
                print(f"   Index: {result_17.index}")
                print(f"   Hash: {result_17.hash}")
                print(f"   Previous Hash: {result_17.previous_hash}")
                print(f"   Block Type: {result_17.block_type}")
            else:
                print("❌ Block #17 not found by hash!")
                # Try to find it by index
                stmt_17_idx = select(blocks_table).where(blocks_table.c.index == 17)
                result_17 = conn.execute(stmt_17_idx).fetchone()
                if result_17:
                    print(f"⚠️  Found by index instead:")
                    print(f"   Index: {result_17.index}")
                    print(f"   Hash: {result_17.hash}")
                    print(f"   Previous Hash: {result_17.previous_hash}")
                    print(f"   Block Type: {result_17.block_type}")
                else:
                    print("❌ Block #17 not found at all!")
                    return
            
            # Get block #18 (trades) by hash
            stmt_18 = select(blocks_table).where(blocks_table.c.hash == block_18_hash)
            result_18 = conn.execute(stmt_18).fetchone()
            
            if result_18:
                print(f"\n🔴 Block #18 found (trades - ISSUE - previous_hash is 0):")
                print(f"   Index: {result_18.index}")
                print(f"   Hash: {result_18.hash}")
                print(f"   Previous Hash: {result_18.previous_hash}")
                print(f"   Block Type: {result_18.block_type}")
            else:
                print("❌ Block #18 not found by hash!")
                # Try to find it by index
                stmt_18_idx = select(blocks_table).where(blocks_table.c.index == 18)
                result_18 = conn.execute(stmt_18_idx).fetchone()
                if result_18:
                    print(f"⚠️  Found by index instead:")
                    print(f"   Index: {result_18.index}")
                    print(f"   Hash: {result_18.hash}")
                    print(f"   Previous Hash: {result_18.previous_hash}")
                    print(f"   Block Type: {result_18.block_type}")
                else:
                    print("❌ Block #18 not found at all!")
                    return
            
            # Get block #19 (Action Block) by hash
            stmt_19 = select(actionblock_table).where(actionblock_table.c.block_hash == action_block_19_hash)
            result_19 = conn.execute(stmt_19).fetchone()
            
            if result_19:
                print(f"\n🔵 Action Block #19 found:")
                print(f"   Block Number: {result_19.block_number}")
                print(f"   Hash: {result_19.block_hash}")
                print(f"   Previous Hash: {result_19.prev_hash}")
                print(f"   Action Type: {result_19.action_type}")
            else:
                print("❌ Action Block #19 not found by hash!")
                # Try to find it by block_number
                stmt_19_num = select(actionblock_table).where(actionblock_table.c.block_number == 19)
                result_19 = conn.execute(stmt_19_num).fetchone()
                if result_19:
                    print(f"⚠️  Found by block_number instead:")
                    print(f"   Block Number: {result_19.block_number}")
                    print(f"   Hash: {result_19.block_hash}")
                    print(f"   Previous Hash: {result_19.prev_hash}")
                    print(f"   Action Type: {result_19.action_type}")
                else:
                    print("❌ Action Block #19 not found at all!")
                    return
            
            # Get block #20 (listenings) by hash
            stmt_20 = select(blocks_table).where(blocks_table.c.hash == block_20_hash)
            result_20 = conn.execute(stmt_20).fetchone()
            
            if result_20:
                print(f"\n🔴 Block #20 found (listenings - ISSUE - previous_hash is 0):")
                print(f"   Index: {result_20.index}")
                print(f"   Hash: {result_20.hash}")
                print(f"   Previous Hash: {result_20.previous_hash}")
                print(f"   Block Type: {result_20.block_type}")
            else:
                print("❌ Block #20 not found by hash!")
                # Try to find it by index
                stmt_20_idx = select(blocks_table).where(blocks_table.c.index == 20)
                result_20 = conn.execute(stmt_20_idx).fetchone()
                if result_20:
                    print(f"⚠️  Found by index instead:")
                    print(f"   Index: {result_20.index}")
                    print(f"   Hash: {result_20.hash}")
                    print(f"   Previous Hash: {result_20.previous_hash}")
                    print(f"   Block Type: {result_20.block_type}")
                else:
                    print("❌ Block #20 not found at all!")
                    return
            
            print("\n" + "="*60)
            print("🔧 FIXING BLOCKS...")
            print("="*60)
            
            # Fix block #18 - set previous_hash to block #17's hash
            print(f"\n📝 Fixing Block #18:")
            print(f"   Current previous_hash: {result_18.previous_hash}")
            print(f"   New previous_hash: {result_17.hash}")
            
            update_18 = update(blocks_table).where(blocks_table.c.id == result_18.id).values(previous_hash=result_17.hash)
            conn.execute(update_18)
            
            # Fix action block #19 - set prev_hash to block #18's hash
            print(f"\n📝 Fixing Action Block #19:")
            print(f"   Current prev_hash: {result_19.prev_hash}")
            print(f"   New prev_hash: {result_18.hash}")
            
            update_19 = update(actionblock_table).where(actionblock_table.c.id == result_19.id).values(prev_hash=result_18.hash)
            conn.execute(update_19)
            
            # Fix block #20 - set previous_hash to action block #19's hash
            print(f"\n📝 Fixing Block #20:")
            print(f"   Current previous_hash: {result_20.previous_hash}")
            print(f"   New previous_hash: {result_19.block_hash}")
            
            update_20 = update(blocks_table).where(blocks_table.c.id == result_20.id).values(previous_hash=result_19.block_hash)
            conn.execute(update_20)
            
            # Commit changes
            conn.commit()
            print("\n✅ Changes committed successfully!")
            
            # Verify the fixes
            print("\n🔍 Verifying fixes...")
            
            result_18_after = conn.execute(stmt_18).fetchone()
            result_19_after = conn.execute(stmt_19).fetchone()
            result_20_after = conn.execute(stmt_20).fetchone()
            
            print(f"\n✅ Block #18 (after fix):")
            print(f"   Previous Hash: {result_18_after.previous_hash}")
            print(f"   Expected: {result_17.hash}")
            print(f"   Match: {'✅' if result_18_after.previous_hash == result_17.hash else '❌'}")
            
            print(f"\n✅ Action Block #19 (after fix):")
            print(f"   Prev Hash: {result_19_after.prev_hash}")
            print(f"   Expected: {result_18.hash}")
            print(f"   Match: {'✅' if result_19_after.prev_hash == result_18.hash else '❌'}")
            
            print(f"\n✅ Block #20 (after fix):")
            print(f"   Previous Hash: {result_20_after.previous_hash}")
            print(f"   Expected: {result_19.block_hash}")
            print(f"   Match: {'✅' if result_20_after.previous_hash == result_19.block_hash else '❌'}")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return

if __name__ == "__main__":
    fix_block_previous_hashes()
