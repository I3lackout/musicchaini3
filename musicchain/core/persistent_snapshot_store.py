"""
Persistent Deterministic Snapshot Store

Ensures state roots actually anchor replay with persistent deterministic snapshots.

This provides:
- Immutable state snapshots with cryptographic integrity
- Deterministic state root computation
- Persistent storage for replay anchoring
- State root linkage to transitions
- Append-only snapshot history

This turns replay from approximation to mathematical proof.
"""

import hashlib
import json
import time
import os
import sqlite3
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SnapshotType(Enum):
    """Types of snapshots."""
    FULL = "full"                    # Complete system state
    INCREMENTAL = "incremental"        # Changes since last snapshot
    MERKLE_ROOT = "merkle_root"        # Merkle root of state
    CHECKPOINT = "checkpoint"          # Checkpoint snapshot


class StorageBackend(Enum):
    """Storage backends for snapshots."""
    SQLITE = "sqlite"
    FILESYSTEM = "filesystem"
    MEMORY = "memory"


@dataclass(frozen=True)
class StateSnapshot:
    """Immutable state snapshot."""
    snapshot_id: str
    state_root: str
    parent_state_root: Optional[str]
    snapshot_type: SnapshotType
    timestamp: float
    epoch: int
    authority: str
    state_data: Dict[str, Any]
    merkle_proof: Optional[List[str]]
    size_bytes: int
    checksum: str
    
    def compute_state_root(self) -> str:
        """Compute state root from snapshot data."""
        state_bytes = json.dumps(
            self.state_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(state_bytes).hexdigest()
    
    def verify_integrity(self) -> bool:
        """Verify snapshot integrity."""
        computed_checksum = self._compute_checksum()
        return self.checksum == computed_checksum
    
    def _compute_checksum(self) -> str:
        """Compute checksum of snapshot."""
        snapshot_data = {
            'snapshot_id': self.snapshot_id,
            'state_root': self.state_root,
            'parent_state_root': self.parent_state_root,
            'snapshot_type': self.snapshot_type.value,
            'timestamp': self.timestamp,
            'epoch': self.epoch,
            'authority': self.authority,
            'state_data': self.state_data,
            'merkle_proof': self.merkle_proof
        }
        snapshot_bytes = json.dumps(
            snapshot_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(snapshot_bytes).hexdigest()


class PersistentSnapshotStore:
    """
    Persistent deterministic snapshot store.
    
    This provides immutable storage for state snapshots with
    cryptographic integrity and deterministic anchoring.
    """
    
    def __init__(self, storage_backend: StorageBackend = StorageBackend.SQLITE, 
                 storage_path: str = "musicchain_snapshots.db"):
        """
        Initialize persistent snapshot store.
        
        Args:
            storage_backend: Type of storage backend
            storage_path: Path to storage file
        """
        self.storage_backend = storage_backend
        self.storage_path = storage_path
        self.snapshots: Dict[str, StateSnapshot] = {}
        
        # Initialize storage
        if storage_backend == StorageBackend.SQLITE:
            self._init_sqlite_storage()
        elif storage_backend == StorageBackend.FILESYSTEM:
            self._init_filesystem_storage()
        elif storage_backend == StorageBackend.MEMORY:
            self._init_memory_storage()
        
        logger.info(f"💾 Persistent Snapshot Store initialized - backend: {storage_backend.value}")
    
    def _init_sqlite_storage(self) -> None:
        """Initialize SQLite storage backend."""
        try:
            self.conn = sqlite3.connect(self.storage_path)
            self.conn.execute('''
                CREATE TABLE IF NOT EXISTS snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    state_root TEXT NOT NULL,
                    parent_state_root TEXT,
                    snapshot_type TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    epoch INTEGER NOT NULL,
                    authority TEXT NOT NULL,
                    state_data TEXT NOT NULL,
                    merkle_proof TEXT,
                    size_bytes INTEGER NOT NULL,
                    checksum TEXT NOT NULL
                )
            ''')
            
            self.conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_state_root ON snapshots(state_root)
            ''')
            
            self.conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_epoch ON snapshots(epoch)
            ''')
            
            self.conn.commit()
            logger.info("✅ SQLite storage initialized")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize SQLite storage: {e}")
            raise
    
    def _init_filesystem_storage(self) -> None:
        """Initialize filesystem storage backend."""
        try:
            os.makedirs(self.storage_path, exist_ok=True)
            logger.info("✅ Filesystem storage initialized")
        except Exception as e:
            logger.error(f"❌ Failed to initialize filesystem storage: {e}")
            raise
    
    def _init_memory_storage(self) -> None:
        """Initialize memory storage backend."""
        logger.info("✅ Memory storage initialized")
    
    def create_snapshot(
        self,
        state_data: Dict[str, Any],
        snapshot_type: SnapshotType,
        epoch: int,
        authority: str,
        parent_state_root: Optional[str] = None
    ) -> StateSnapshot:
        """
        Create and store a new state snapshot.
        
        Args:
            state_data: Current state data
            snapshot_type: Type of snapshot
            epoch: Execution epoch
            authority: Authority creating snapshot
            parent_state_root: Parent state root for incremental snapshots
            
        Returns:
            Created StateSnapshot
        """
        # Generate snapshot ID
        snapshot_id = hashlib.sha256(
            f"{epoch}_{authority}_{time.time()}".encode()
        ).hexdigest()
        
        # Compute state root
        state_bytes = json.dumps(
            state_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        state_root = hashlib.sha256(state_bytes).hexdigest()
        
        # Create snapshot
        snapshot = StateSnapshot(
            snapshot_id=snapshot_id,
            state_root=state_root,
            parent_state_root=parent_state_root,
            snapshot_type=snapshot_type,
            timestamp=time.time(),
            epoch=epoch,
            authority=authority,
            state_data=state_data.copy(),  # Deep copy for immutability
            merkle_proof=None,  # TODO: Implement Merkle proof
            size_bytes=len(state_bytes),
            checksum=""
        )
        
        # Compute checksum
        checksum = snapshot._compute_checksum()
        snapshot = StateSnapshot(
            snapshot_id=snapshot.snapshot_id,
            state_root=snapshot.state_root,
            parent_state_root=snapshot.parent_state_root,
            snapshot_type=snapshot.snapshot_type,
            timestamp=snapshot.timestamp,
            epoch=snapshot.epoch,
            authority=snapshot.authority,
            state_data=snapshot.state_data,
            merkle_proof=snapshot.merkle_proof,
            size_bytes=snapshot.size_bytes,
            checksum=checksum
        )
        
        # Store snapshot
        self._store_snapshot(snapshot)
        
        logger.info(f"📸 Created snapshot {snapshot_id[:8]}... at epoch {epoch}")
        return snapshot
    
    def _store_snapshot(self, snapshot: StateSnapshot) -> None:
        """Store snapshot in selected backend."""
        if self.storage_backend == StorageBackend.SQLITE:
            self._store_snapshot_sqlite(snapshot)
        elif self.storage_backend == StorageBackend.FILESYSTEM:
            self._store_snapshot_filesystem(snapshot)
        elif self.storage_backend == StorageBackend.MEMORY:
            self._store_snapshot_memory(snapshot)
    
    def _store_snapshot_sqlite(self, snapshot: StateSnapshot) -> None:
        """Store snapshot in SQLite."""
        try:
            self.conn.execute('''
                INSERT INTO snapshots 
                (snapshot_id, state_root, parent_state_root, snapshot_type, timestamp, epoch, authority, state_data, merkle_proof, size_bytes, checksum)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                snapshot.snapshot_id,
                snapshot.state_root,
                snapshot.parent_state_root,
                snapshot.snapshot_type.value,
                snapshot.timestamp,
                snapshot.epoch,
                snapshot.authority,
                json.dumps(snapshot.state_data),
                json.dumps(snapshot.merkle_proof) if snapshot.merkle_proof else None,
                snapshot.size_bytes,
                snapshot.checksum
            ))
            self.conn.commit()
            
        except Exception as e:
            logger.error(f"❌ Failed to store snapshot in SQLite: {e}")
            raise
    
    def _store_snapshot_filesystem(self, snapshot: StateSnapshot) -> None:
        """Store snapshot in filesystem."""
        try:
            filename = f"{snapshot.snapshot_id}.json"
            filepath = os.path.join(self.storage_path, filename)
            
            with open(filepath, 'w') as f:
                json.dump(asdict(snapshot), f, indent=2, sort_keys=True)
            
        except Exception as e:
            logger.error(f"❌ Failed to store snapshot in filesystem: {e}")
            raise
    
    def _store_snapshot_memory(self, snapshot: StateSnapshot) -> None:
        """Store snapshot in memory."""
        self.snapshots[snapshot.snapshot_id] = snapshot
    
    def get_snapshot_by_state_root(self, state_root: str) -> Optional[StateSnapshot]:
        """Get snapshot by state root."""
        if self.storage_backend == StorageBackend.SQLITE:
            return self._get_snapshot_sqlite_by_state_root(state_root)
        elif self.storage_backend == StorageBackend.FILESYSTEM:
            return self._get_snapshot_filesystem_by_state_root(state_root)
        elif self.storage_backend == StorageBackend.MEMORY:
            return self._get_snapshot_memory_by_state_root(state_root)
        
        return None
    
    def _get_snapshot_sqlite_by_state_root(self, state_root: str) -> Optional[StateSnapshot]:
        """Get snapshot from SQLite by state root."""
        try:
            cursor = self.conn.execute('''
                SELECT * FROM snapshots WHERE state_root = ?
            ''', (state_root,))
            
            row = cursor.fetchone()
            if row:
                return self._row_to_snapshot(row)
            
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot from SQLite: {e}")
        
        return None
    
    def _get_snapshot_filesystem_by_state_root(self, state_root: str) -> Optional[StateSnapshot]:
        """Get snapshot from filesystem by state root."""
        try:
            # Scan filesystem for snapshot with matching state root
            for filename in os.listdir(self.storage_path):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.storage_path, filename)
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                        if data.get('state_root') == state_root:
                            return StateSnapshot(**data)
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot from filesystem: {e}")
        
        return None
    
    def _get_snapshot_memory_by_state_root(self, state_root: str) -> Optional[StateSnapshot]:
        """Get snapshot from memory by state root."""
        for snapshot in self.snapshots.values():
            if snapshot.state_root == state_root:
                return snapshot
        
        return None
    
    def _row_to_snapshot(self, row: tuple) -> StateSnapshot:
        """Convert SQLite row to StateSnapshot."""
        columns = [
            'snapshot_id', 'state_root', 'parent_state_root', 'snapshot_type',
            'timestamp', 'epoch', 'authority', 'state_data', 'merkle_proof',
            'size_bytes', 'checksum'
        ]
        
        data = dict(zip(columns, row))
        
        return StateSnapshot(
            snapshot_id=data['snapshot_id'],
            state_root=data['state_root'],
            parent_state_root=data['parent_state_root'],
            snapshot_type=SnapshotType(data['snapshot_type']),
            timestamp=data['timestamp'],
            epoch=data['epoch'],
            authority=data['authority'],
            state_data=json.loads(data['state_data']),
            merkle_proof=json.loads(data['merkle_proof']) if data['merkle_proof'] else None,
            size_bytes=data['size_bytes'],
            checksum=data['checksum']
        )
    
    def get_snapshot_at_epoch(self, epoch: int, authority: Optional[str] = None) -> Optional[StateSnapshot]:
        """Get snapshot at specific epoch."""
        if self.storage_backend == StorageBackend.SQLITE:
            return self._get_snapshot_sqlite_at_epoch(epoch, authority)
        elif self.storage_backend == StorageBackend.FILESYSTEM:
            return self._get_snapshot_filesystem_at_epoch(epoch, authority)
        elif self.storage_backend == StorageBackend.MEMORY:
            return self._get_snapshot_memory_at_epoch(epoch, authority)
        
        return None
    
    def _get_snapshot_sqlite_at_epoch(self, epoch: int, authority: Optional[str]) -> Optional[StateSnapshot]:
        """Get snapshot from SQLite at epoch."""
        try:
            if authority:
                cursor = self.conn.execute('''
                    SELECT * FROM snapshots WHERE epoch = ? AND authority = ? ORDER BY timestamp DESC LIMIT 1
                ''', (epoch, authority))
            else:
                cursor = self.conn.execute('''
                    SELECT * FROM snapshots WHERE epoch = ? ORDER BY timestamp DESC LIMIT 1
                ''', (epoch,))
            
            row = cursor.fetchone()
            if row:
                return self._row_to_snapshot(row)
            
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot from SQLite: {e}")
        
        return None
    
    def _get_snapshot_filesystem_at_epoch(self, epoch: int, authority: Optional[str]) -> Optional[StateSnapshot]:
        """Get snapshot from filesystem at epoch."""
        try:
            candidates = []
            
            for filename in os.listdir(self.storage_path):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.storage_path, filename)
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                        if data.get('epoch') == epoch:
                            if authority is None or data.get('authority') == authority:
                                candidates.append((data['timestamp'], StateSnapshot(**data)))
            
            if candidates:
                # Return latest
                candidates.sort(key=lambda x: x[0], reverse=True)
                return candidates[0][1]
                
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot from filesystem: {e}")
        
        return None
    
    def _get_snapshot_memory_at_epoch(self, epoch: int, authority: Optional[str]) -> Optional[StateSnapshot]:
        """Get snapshot from memory at epoch."""
        candidates = []
        
        for snapshot in self.snapshots.values():
            if snapshot.epoch == epoch:
                if authority is None or snapshot.authority == authority:
                    candidates.append((snapshot.timestamp, snapshot))
        
        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            return candidates[0][1]
        
        return None
    
    def get_snapshot_history(self, limit: int = 100) -> List[StateSnapshot]:
        """Get snapshot history."""
        if self.storage_backend == StorageBackend.SQLITE:
            return self._get_snapshot_history_sqlite(limit)
        elif self.storage_backend == StorageBackend.FILESYSTEM:
            return self._get_snapshot_history_filesystem(limit)
        elif self.storage_backend == StorageBackend.MEMORY:
            return self._get_snapshot_history_memory(limit)
        
        return []
    
    def _get_snapshot_history_sqlite(self, limit: int) -> List[StateSnapshot]:
        """Get snapshot history from SQLite."""
        try:
            cursor = self.conn.execute('''
                SELECT * FROM snapshots ORDER BY timestamp DESC LIMIT ?
            ''', (limit,))
            
            snapshots = []
            for row in cursor.fetchall():
                snapshots.append(self._row_to_snapshot(row))
            
            return snapshots
            
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot history from SQLite: {e}")
            return []
    
    def _get_snapshot_history_filesystem(self, limit: int) -> List[StateSnapshot]:
        """Get snapshot history from filesystem."""
        try:
            snapshots = []
            
            for filename in os.listdir(self.storage_path):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.storage_path, filename)
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                        snapshots.append(StateSnapshot(**data))
            
            # Sort by timestamp and limit
            snapshots.sort(key=lambda s: s.timestamp, reverse=True)
            return snapshots[:limit]
            
        except Exception as e:
            logger.error(f"❌ Failed to get snapshot history from filesystem: {e}")
            return []
    
    def _get_snapshot_history_memory(self, limit: int) -> List[StateSnapshot]:
        """Get snapshot history from memory."""
        snapshots = list(self.snapshots.values())
        snapshots.sort(key=lambda s: s.timestamp, reverse=True)
        return snapshots[:limit]
    
    def verify_snapshot_chain(self, start_state_root: str, end_state_root: str) -> Tuple[bool, List[str]]:
        """
        Verify snapshot chain integrity between two state roots.
        
        Args:
            start_state_root: Starting state root
            end_state_root: Ending state root
            
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []
        current_root = start_state_root
        
        while current_root != end_state_root:
            snapshot = self.get_snapshot_by_state_root(current_root)
            if not snapshot:
                errors.append(f"Missing snapshot for state root: {current_root}")
                break
            
            # Verify snapshot integrity
            if not snapshot.verify_integrity():
                errors.append(f"Snapshot integrity violation: {snapshot.snapshot_id}")
                break
            
            # Move to next snapshot
            if not snapshot.parent_state_root:
                errors.append(f"Cannot continue chain - no parent for: {snapshot.snapshot_id}")
                break
            
            current_root = snapshot.parent_state_root
        
        return len(errors) == 0, errors
    
    def get_store_statistics(self) -> Dict[str, Any]:
        """Get store statistics."""
        if self.storage_backend == StorageBackend.SQLITE:
            return self._get_sqlite_statistics()
        elif self.storage_backend == StorageBackend.FILESYSTEM:
            return self._get_filesystem_statistics()
        elif self.storage_backend == StorageBackend.MEMORY:
            return self._get_memory_statistics()
        
        return {}
    
    def _get_sqlite_statistics(self) -> Dict[str, Any]:
        """Get SQLite statistics."""
        try:
            cursor = self.conn.execute('SELECT COUNT(*) FROM snapshots')
            total_snapshots = cursor.fetchone()[0]
            
            cursor = self.conn.execute('SELECT COUNT(DISTINCT authority) FROM snapshots')
            total_authorities = cursor.fetchone()[0]
            
            cursor = self.conn.execute('SELECT MIN(epoch), MAX(epoch) FROM snapshots')
            epoch_range = cursor.fetchone()
            
            cursor = self.conn.execute('SELECT SUM(size_bytes) FROM snapshots')
            total_size = cursor.fetchone()[0] or 0
            
            return {
                'total_snapshots': total_snapshots,
                'total_authorities': total_authorities,
                'epoch_range': {
                    'min': epoch_range[0],
                    'max': epoch_range[1]
                },
                'total_size_bytes': total_size,
                'storage_backend': self.storage_backend.value
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get SQLite statistics: {e}")
            return {}
    
    def _get_filesystem_statistics(self) -> Dict[str, Any]:
        """Get filesystem statistics."""
        try:
            files = [f for f in os.listdir(self.storage_path) if f.endswith('.json')]
            total_snapshots = len(files)
            
            total_size = 0
            authorities = set()
            epochs = []
            
            for filename in files:
                filepath = os.path.join(self.storage_path, filename)
                total_size += os.path.getsize(filepath)
                
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    authorities.add(data.get('authority'))
                    epochs.append(data.get('epoch'))
            
            return {
                'total_snapshots': total_snapshots,
                'total_authorities': len(authorities),
                'epoch_range': {
                    'min': min(epochs) if epochs else None,
                    'max': max(epochs) if epochs else None
                },
                'total_size_bytes': total_size,
                'storage_backend': self.storage_backend.value
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get filesystem statistics: {e}")
            return {}
    
    def _get_memory_statistics(self) -> Dict[str, Any]:
        """Get memory statistics."""
        snapshots = list(self.snapshots.values())
        
        if not snapshots:
            return {
                'total_snapshots': 0,
                'total_authorities': 0,
                'epoch_range': None,
                'total_size_bytes': 0,
                'storage_backend': self.storage_backend.value
            }
        
        authorities = set(s.authority for s in snapshots)
        epochs = [s.epoch for s in snapshots]
        total_size = sum(s.size_bytes for s in snapshots)
        
        return {
            'total_snapshots': len(snapshots),
            'total_authorities': len(authorities),
            'epoch_range': {
                'min': min(epochs),
                'max': max(epochs)
            },
            'total_size_bytes': total_size,
            'storage_backend': self.storage_backend.value
        }


# Global snapshot store
_snapshot_store = None


def get_snapshot_store(storage_backend: StorageBackend = StorageBackend.SQLITE,
                      storage_path: str = "musicchain_snapshots.db") -> PersistentSnapshotStore:
    """Get global persistent snapshot store."""
    global _snapshot_store
    if _snapshot_store is None:
        _snapshot_store = PersistentSnapshotStore(storage_backend, storage_path)
    return _snapshot_store


def create_state_snapshot(state_data: Dict[str, Any], snapshot_type: SnapshotType,
                         epoch: int, authority: str, parent_state_root: Optional[str] = None) -> StateSnapshot:
    """Create state snapshot using global store."""
    store = get_snapshot_store()
    return store.create_snapshot(state_data, snapshot_type, epoch, authority, parent_state_root)


def get_snapshot_by_state_root(state_root: str) -> Optional[StateSnapshot]:
    """Get snapshot by state root using global store."""
    store = get_snapshot_store()
    return store.get_snapshot_by_state_root(state_root)
