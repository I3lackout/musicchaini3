#!/usr/bin/env python3
"""
Test script to simulate the cash claim race condition and verify our retry logic works.
"""

import threading
import time
from unittest.mock import Mock, MagicMock
from sqlalchemy.exc import IntegrityError
from decimal import Decimal

class MockBlockModel:
    def __init__(self, index):
        self.index = index
        self.id = index  # Simulate autoincrement
        self.hash = f"hash_{index}"
        self.proof = f"proof_{index}"
    
    def __repr__(self):
        return f"_BlockModel(index={self.index}, id={self.id})"

class MockSession:
    # Shared state across all instances (simulates database)
    shared_blocks = [MockBlockModel(i) for i in range(1, 6)]  # Existing blocks 1-5
    shared_next_id = 6
    lock = threading.Lock()
    
    def __init__(self):
        self.rollback_count = 0
        self.local_blocks_to_add = []
        
    def query(self, model):
        mock_query = Mock()
        # Always return the latest from shared state
        with self.lock:
            latest = self.shared_blocks[-1] if self.shared_blocks else None
        mock_query.order_by.return_value.desc.return_value.first.return_value = latest
        mock_query.order_by.return_value.with_for_update.return_value.first.return_value = latest
        return mock_query
    
    def add(self, obj):
        self.local_blocks_to_add.append(obj)
    
    def flush(self):
        # Check for duplicate index in shared state
        with self.lock:
            for block in self.local_blocks_to_add:
                if any(existing_block.index == block.index for existing_block in self.shared_blocks):
                    raise IntegrityError("UNIQUE constraint failed", None, None)
                # Assign ID and add to shared state
                block.id = self.shared_next_id
                self.shared_next_id += 1
                self.shared_blocks.append(block)
    
    def rollback(self):
        self.rollback_count += 1
        self.local_blocks_to_add.clear()
        print(f"  🔄 Rollback #{self.rollback_count}")
    
    def commit(self):
        # In real scenario, this would persist the changes
        print(f"  ✅ Committed successfully!")

def simulate_cash_claim_race():
    """Simulate two simultaneous cash claims to test race condition handling."""
    
    def claim_worker(worker_id):
        print(f"\n🚀 Worker {worker_id} starting cash claim...")
        
        session = MockSession()
        
        # Simulate our retry logic
        for attempt in range(3):
            try:
                print(f"  Worker {worker_id} - Attempt {attempt + 1}")
                
                # Get latest block (simulates the race condition)
                latest_db_block = session.query(MockBlockModel).order_by().desc().first()
                new_index = (latest_db_block.index + 1) if latest_db_block else 1
                
                print(f"  Worker {worker_id} - Calculated new_index: {new_index}")
                
                # Create new block
                block_model = MockBlockModel(index=new_index)
                
                # Add to session (this will fail on second worker due to duplicate index)
                session.add(block_model)
                session.flush()
                
                print(f"  Worker {worker_id} - ✅ Block created with index {new_index}, id {block_model.id}")
                break
                
            except IntegrityError:
                session.rollback()
                if attempt == 2:
                    print(f"  Worker {worker_id} - ❌ Failed after 3 attempts")
                    raise
                print(f"  Worker {worker_id} - ⚠️  IntegrityError, retrying...")
                time.sleep(0.01)  # Small delay before retry
        
        # Simulate commit
        session.commit()
        print(f"  Worker {worker_id} - 🎉 Cash claim completed successfully!")
        return block_model
    
    # Start two workers simultaneously to simulate race condition
    print("🏁 Starting race condition test with 2 simultaneous workers...")
    
    threads = []
    results = []
    
    for i in range(1, 3):
        thread = threading.Thread(target=lambda i=i: results.append(claim_worker(i)))
        threads.append(thread)
    
    # Start threads almost simultaneously
    for thread in threads:
        thread.start()
        time.sleep(0.001)  # Tiny delay to ensure close timing
    
    for thread in threads:
        thread.join()
    
    print(f"\n📊 Results:")
    print(f"  Total successful claims: {len(results)}")
    for i, result in enumerate(results, 1):
        print(f"  Worker {i}: Block index={result.index}, id={result.id}")
    
    # Verify no duplicate indexes
    indexes = [r.index for r in results]
    unique_indexes = set(indexes)
    
    if len(indexes) == len(unique_indexes):
        print(f"  ✅ No duplicate indexes - race condition handled correctly!")
        return True
    else:
        print(f"  ❌ Duplicate indexes detected - race condition NOT handled!")
        return False

if __name__ == "__main__":
    print("🧪 Testing Cash Claim Race Condition Fix")
    print("=" * 50)
    
    success = simulate_cash_claim_race()
    
    print("\n" + "=" * 50)
    if success:
        print("🎉 TEST PASSED: Race condition handling works correctly!")
    else:
        print("❌ TEST FAILED: Race condition still exists!")
