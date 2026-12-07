#!/usr/bin/env python3
"""
Truncate Listenings and TIA Interaction Tables
- Clears user_listening table (listenings)
- Clears t_interaction table (TIAs)
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db

def truncate_listenings_tia_tables():
    """Truncate listenings and TIA interaction tables"""
    with app.app_context():
        print("=" * 60)
        print("TRUNCATING LISTENINGS & TIA INTERACTION TABLES")
        print("=" * 60)
        
        # Check current counts using direct SQL
        try:
            listening_count = db.session.execute(db.text("SELECT COUNT(*) FROM user_listening")).scalar()
            print(f"\nCurrent listenings count: {listening_count or 0}")
        except Exception as e:
            print(f"\nListenings table check failed: {e}")
            listening_count = 0
        
        try:
            tia_count = db.session.execute(db.text("SELECT COUNT(*) FROM t_interaction")).scalar()
            print(f"Current TIA count: {tia_count or 0}")
        except Exception as e:
            print(f"\nTIA table check failed: {e}")
            tia_count = 0
        
        # Truncate listenings table
        if listening_count > 0:
            print("\nTruncating user_listening table...")
            db.session.execute(db.text("DELETE FROM user_listening"))
            db.session.commit()
            print("✅ Listenings table truncated")
        else:
            print("\nSkipping listenings truncation (already empty)")
        
        # Truncate TIA table
        if tia_count > 0:
            print("Truncating t_interaction table...")
            db.session.execute(db.text("DELETE FROM t_interaction"))
            db.session.commit()
            print("✅ TIA table truncated")
        else:
            print("Skipping TIA truncation (already empty)")
        
        # Verify truncation
        try:
            listening_after = db.session.execute(db.text("SELECT COUNT(*) FROM user_listening")).scalar()
            tia_after = db.session.execute(db.text("SELECT COUNT(*) FROM t_interaction")).scalar()
            
            print("\n" + "=" * 60)
            print("Table counts after truncation:")
            print("=" * 60)
            print(f"  user_listening: {listening_after or 0} records")
            print(f"  t_interaction: {tia_after or 0} records")
        except Exception as e:
            print(f"\nVerification failed: {e}")
        
        print("\n✅ Listenings and TIA tables truncated successfully!")

if __name__ == "__main__":
    truncate_listenings_tia_tables()
