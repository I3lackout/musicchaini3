#!/usr/bin/env python3
"""
Fresh Reset: Truncate all tables except User, Track, and MusicChain
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

import os
os.environ['FLASK_ENV'] = 'production'

from extensions import db
from sqlalchemy import text
from flask import Flask

# Create minimal Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

KEEP_TABLES = {'user', 'track', 'musicchain'}

def fresh_reset_all_tables():
    """Truncate all tables except User, Track, and MusicChain"""
    with app.app_context():
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        all_tables = inspector.get_table_names()
        
        print("=" * 60)
        print("FRESH RESET: TRUNCATING ALL TABLES")
        print("=" * 60)
        print(f"\nTotal tables: {len(all_tables)}")
        print(f"Tables to keep: {KEEP_TABLES}")
        print(f"Tables to truncate: {len(all_tables) - len(KEEP_TABLES)}")
        
        truncated_count = 0
        kept_count = 0
        error_count = 0
        
        for table_name in all_tables:
            if table_name in KEEP_TABLES:
                # Check row count
                try:
                    result = db.session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count = result.scalar()
                    print(f"  🔒 KEEP: {table_name} ({count} rows)")
                    kept_count += 1
                except Exception as e:
                    print(f"  🔒 KEEP: {table_name} (error checking count: {e})")
                    kept_count += 1
            else:
                try:
                    sql = text(f"DELETE FROM {table_name}")
                    db.session.execute(sql)
                    db.session.commit()
                    print(f"  ✅ TRUNCATED: {table_name}")
                    truncated_count += 1
                except Exception as e:
                    db.session.rollback()
                    print(f"  ❌ ERROR: {table_name} - {e}")
                    error_count += 1
        
        print("\n" + "=" * 60)
        print("FRESH RESET COMPLETE")
        print("=" * 60)
        print(f"Truncated: {truncated_count} tables")
        print(f"Kept: {kept_count} tables")
        print(f"Errors: {error_count} tables")

if __name__ == "__main__":
    fresh_reset_all_tables()
