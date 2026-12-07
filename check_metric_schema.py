#!/usr/bin/env python3
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, MetricSnapshotSecond
from sqlalchemy import inspect, text

def check_table_schema():
    with app.app_context():
        try:
            # Get table info from SQLAlchemy
            inspector = inspect(db.engine)
            columns = inspector.get_columns('metric_snapshot_second')
            
            print("=== SQLAlchemy Model Columns ===")
            for col in MetricSnapshotSecond.__table__.columns:
                print(f"  {col.name} - {col.type}")
            
            print("\n=== Actual Database Columns ===")
            for col in columns:
                print(f"  {col['name']} - {col['type']}")
            
            # Check for missing columns
            model_columns = set(col.name for col in MetricSnapshotSecond.__table__.columns)
            db_columns = set(col['name'] for col in columns)
            
            missing_in_db = model_columns - db_columns
            extra_in_db = db_columns - model_columns
            
            if missing_in_db:
                print(f"\n=== Missing in Database ===")
                for col in missing_in_db:
                    print(f"  {col}")
            
            if extra_in_db:
                print(f"\n=== Extra in Database ===")
                for col in extra_in_db:
                    print(f"  {col}")
                    
            # Try a simple query
            print("\n=== Testing Simple Query ===")
            try:
                result = db.session.query(MetricSnapshotSecond).limit(1).all()
                print(f"Query successful: {len(result)} rows")
            except Exception as e:
                print(f"Query failed: {e}")
                
        except Exception as e:
            print(f"Error checking schema: {e}")

if __name__ == "__main__":
    check_table_schema()
