#!/usr/bin/env python3
"""
Alter filename column lengths in track table
Changes waveform_image_filename from VARCHAR(100) to VARCHAR(255)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from extensions import db

def alter_filename_columns():
    """Alter filename columns to VARCHAR(255)"""
    with app.app_context():
        print("Altering filename columns in track table...")
        
        try:
            # Alter track_image_filename column
            db.session.execute(db.text("""
                ALTER TABLE track 
                MODIFY COLUMN track_image_filename VARCHAR(255) NOT NULL
            """))
            db.session.commit()
            print("✅ Successfully altered track_image_filename column to VARCHAR(255)")
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error altering track_image_filename column: {e}")
            raise

if __name__ == '__main__':
    alter_filename_columns()
