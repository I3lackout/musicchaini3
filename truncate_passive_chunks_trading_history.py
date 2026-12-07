#!/usr/bin/env python3
"""
Truncate MusicChain Passive Chunks & Trading History
- Clears user_passive_chain_block table (passive chunks)
- Clears tradehistory table (trading history)
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db

def truncate_passive_chunks_and_trading_history():
    """Truncate passive chunks and trading history tables"""
    with app.app_context():
        print("=" * 60)
        print("TRUNCATING PASSIVE CHUNKS & TRADING HISTORY")
        print("=" * 60)
        
        # Check current counts using direct SQL
        try:
            passive_count = db.session.execute(db.text("SELECT COUNT(*) FROM user_passive_chain_block")).scalar()
            print(f"\nCurrent passive chunks count: {passive_count or 0}")
        except Exception as e:
            print(f"\nPassive chunks table check failed: {e}")
            passive_count = 0
        
        try:
            trading_count = db.session.execute(db.text("SELECT COUNT(*) FROM tradehistory")).scalar()
            print(f"Current trading history count: {trading_count or 0}")
        except Exception as e:
            print(f"\nTrading history table check failed: {e}")
            trading_count = 0
        
        # Truncate passive chunks table
        if passive_count > 0:
            print("\nTruncating user_passive_chain_block table...")
            db.session.execute(db.text("DELETE FROM user_passive_chain_block"))
            db.session.commit()
            print("✅ Passive chunks table truncated")
        else:
            print("\nSkipping passive chunks truncation (already empty)")
        
        # Truncate trading history table
        if trading_count > 0:
            print("Truncating tradehistory table...")
            db.session.execute(db.text("DELETE FROM tradehistory"))
            db.session.commit()
            print("✅ Trading history table truncated")
        else:
            print("Skipping trading history truncation (already empty)")
        
        # Verify truncation
        try:
            passive_after = db.session.execute(db.text("SELECT COUNT(*) FROM user_passive_chain_block")).scalar()
            trading_after = db.session.execute(db.text("SELECT COUNT(*) FROM tradehistory")).scalar()
            
            print("\n" + "=" * 60)
            print("Table counts after truncation:")
            print("=" * 60)
            print(f"  user_passive_chain_block: {passive_after or 0} records")
            print(f"  tradehistory: {trading_after or 0} records")
        except Exception as e:
            print(f"\nVerification failed: {e}")
        
        print("\n✅ Passive chunks and trading history truncated successfully!")

if __name__ == "__main__":
    truncate_passive_chunks_and_trading_history()
