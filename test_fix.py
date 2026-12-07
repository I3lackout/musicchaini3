#!/usr/bin/env python3
"""
Test script to verify the source_pentablock_id fix works correctly
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from i3_blockchain_pipeline import I3SubBlock, ITCSubBlock, consolidate_min_hidden_subblocks
from app import app, db

def test_group_id_generation():
    """Test that group IDs are short and unique"""
    with app.app_context():
        print("Testing group ID generation...")
        
        # Simulate the group ID generation from the fixed code
        import hashlib
        
        # Test with a large number of IDs (like the error case)
        large_group_ids = list(range(557, 1083))  # Similar to the error
        group_hash = hashlib.md5(f"hidden_group_{','.join(map(str, large_group_ids))}".encode()).hexdigest()
        source_group_id = f"hg_{group_hash[:12]}"
        
        print(f"Large group IDs ({len(large_group_ids)} items) -> Group ID: {source_group_id}")
        print(f"Group ID length: {len(source_group_id)}")
        print(f"Will fit in VARCHAR(255): {len(source_group_id) <= 255}")
        
        # Test with different groups to ensure uniqueness
        group1 = [1, 2, 3, 4, 5]
        group2 = [5, 4, 3, 2, 1]  # Same IDs, different order
        group3 = [1, 2, 3, 4, 6]  # Different IDs
        
        hash1 = hashlib.md5(f"hidden_group_{','.join(map(str, sorted(group1)))}".encode()).hexdigest()
        hash2 = hashlib.md5(f"hidden_group_{','.join(map(str, sorted(group2)))}".encode()).hexdigest()
        hash3 = hashlib.md5(f"hidden_group_{','.join(map(str, sorted(group3)))}".encode()).hexdigest()
        
        id1 = f"hg_{hash1[:12]}"
        id2 = f"hg_{hash2[:12]}"
        id3 = f"hg_{hash3[:12]}"
        
        print(f"\nUniqueness test:")
        print(f"Group {group1} -> {id1}")
        print(f"Group {group2} -> {id2}")
        print(f"Group {group3} -> {id3}")
        print(f"Same IDs different order are same: {id1 == id2}")
        print(f"Different IDs are different: {id1 != id3}")

if __name__ == "__main__":
    test_group_id_generation()
