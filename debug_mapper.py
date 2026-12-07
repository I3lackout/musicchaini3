#!/usr/bin/env python3
"""
SQLAlchemy Mapper Debug Tool
Identifies duplicate model registrations causing "Multiple classes found for path" errors
"""

from sqlalchemy import event
from sqlalchemy.orm import mapper, registry
from collections import defaultdict
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

@event.listens_for(mapper, "mapper_configured")
def mapper_configured(mapper, class_):
    print(f"[MAPPER CONFIGURED] {class_.__name__} -> {class_.__module__}")

def debug_registry(base):
    print("\n=== SQLAlchemy Registry Debug ===")
    for mapper in base.registry.mappers:
        cls = mapper.class_
        print(f"{cls.__name__} -> {cls.__module__}")
    print("================================\n")

def find_duplicate_models(base):
    name_map = defaultdict(list)

    for mapper in base.registry.mappers:
        cls = mapper.class_
        name_map[cls.__name__].append(cls.__module__)

    print("\n=== DUPLICATE MODEL NAMES ===")
    found_duplicates = False
    for name, modules in name_map.items():
        if len(modules) > 1:
            found_duplicates = True
            print(f"⚠️ {name} found in:")
            for m in modules:
                print(f"   - {m}")
    if not found_duplicates:
        print("✅ No duplicate model names found")
    print("=============================\n")

def main():
    print("🔍 Starting SQLAlchemy Mapper Debug...")
    
    # Import app to trigger all model registrations
    try:
        from app import app, db
        with app.app_context():
            print("✅ App imported successfully")
            
            # Debug the registry
            debug_registry(db.Model)
            
            # Find duplicates
            find_duplicate_models(db.Model)
            
    except Exception as e:
        print(f"❌ Error during import: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
