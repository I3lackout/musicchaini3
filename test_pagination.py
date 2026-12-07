#!/usr/bin/env python3
"""
Test the pagination logic for I3lockchain view
"""

import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_pagination_logic():
    """Test pagination calculation logic"""
    
    # Simulate pagination settings
    BLOCKS_PER_PAGE = 503
    
    # Test cases
    test_cases = [
        {"total_blocks": 100, "expected_pages": 1},
        {"total_blocks": 503, "expected_pages": 1},
        {"total_blocks": 504, "expected_pages": 2},
        {"total_blocks": 1000, "expected_pages": 2},
        {"total_blocks": 1006, "expected_pages": 3},
        {"total_blocks": 2000, "expected_pages": 4},
    ]
    
    print("🧪 Testing Pagination Logic")
    print("=" * 50)
    
    for i, case in enumerate(test_cases, 1):
        total_blocks = case["total_blocks"]
        expected_pages = case["expected_pages"]
        
        # Calculate pages using same formula as in app
        total_pages = (total_blocks + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE
        
        status = "✅" if total_pages == expected_pages else "❌"
        
        print(f"Test {i}: {status}")
        print(f"  Total blocks: {total_blocks}")
        print(f"  Expected pages: {expected_pages}")
        print(f"  Calculated pages: {total_pages}")
        print()
    
    # Test page range logic
    print("🧪 Testing Page Range Logic")
    print("=" * 50)
    
    current_page = 5
    total_pages = 10
    
    # Same logic as in template
    page_range = range(max(1, current_page-2), min(total_pages+1, current_page+3))
    
    print(f"Current page: {current_page}")
    print(f"Total pages: {total_pages}")
    print(f"Page range: {list(page_range)}")
    print(f"Should show pages: {list(page_range)}")

if __name__ == "__main__":
    test_pagination_logic()
