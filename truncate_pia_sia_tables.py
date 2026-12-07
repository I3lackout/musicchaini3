#!/usr/bin/env python3
"""
Truncate PIA and SIA Tables in Stream Sections
- Clears p_interaction (PIA) table
- Clears stream_interaction (SIA) table
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

from app import app, db
from blockchain_models import PInteraction, StreamInteraction

def truncate_pia_sia_tables():
    """Truncate PIA and SIA interaction tables"""
    with app.app_context():
        print("=" * 60)
        print("TRUNCATING PIA AND SIA TABLES")
        print("=" * 60)
        
        # Check current counts
        pia_count = db.session.query(PInteraction).count()
        sia_count = db.session.query(StreamInteraction).count()
        
        print("\nCurrent table counts:")
        print(f"  PIA (p_interaction): {pia_count} records")
        print(f"  SIA (stream_interaction): {sia_count} records")
        
        # Truncate PIA table
        print("\nTruncating PIA table...")
        db.session.execute(db.text("DELETE FROM p_interaction"))
        db.session.commit()
        print("✅ PIA table truncated")
        
        # Truncate SIA table
        print("Truncating SIA table...")
        db.session.execute(db.text("DELETE FROM stream_interaction"))
        db.session.commit()
        print("✅ SIA table truncated")
        
        # Verify truncation
        pia_count_after = db.session.query(PInteraction).count()
        sia_count_after = db.session.query(StreamInteraction).count()
        
        print("\n" + "=" * 60)
        print("Table counts after truncation:")
        print("=" * 60)
        print(f"  PIA (p_interaction): {pia_count_after} records")
        print(f"  SIA (stream_interaction): {sia_count_after} records")
        
        print("\n✅ PIA and SIA tables truncated successfully!")

if __name__ == "__main__":
    truncate_pia_sia_tables()
