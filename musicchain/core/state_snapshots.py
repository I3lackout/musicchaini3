"""
Deterministic State Snapshots

Implements state_root for true replay.

True replay requires:
same ingress + same state = same output

This provides:
- state_root references for deterministic snapshots
- rollback capabilities
- audit proofs
- consensus validation
- replay verification against historical state
"""

import hashlib
import json
import time
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class StateSnapshotType(Enum):
    """Types of state snapshots."""
    FULL = "full"                    # Complete system state
    INCREMENTAL = "incremental"        # Incremental changes
    MERKLE_ROOT = "merkle_root"        # Merkle root of state
    COMMITMENT_ROOT = "commitment_root"  # Root of commitment tree


@dataclass(frozen=True)
class StateSnapshot:
    """Immutable state snapshot."""
    snapshot_id: str
    state_root: str
    parent_state_root: Optional[str]
    timestamp: float
    epoch: int
    authority: str
    snapshot_type: StateSnapshotType
    state_data: Dict[str, Any]
    merkle_proof: Optional[List[str]] = None
    commitment_hashes: Optional[List[str]] = None
    
    def compute_state_hash(self) -> str:
        """Compute hash of state data."""
        state_bytes = json.dumps(
            self.state_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(state_bytes).hexdigest()
    
    def verify_state_integrity(self) -> bool:
        """Verify state snapshot integrity."""
        computed_hash = self.compute_state_hash()
        return self.state_root == computed_hash


@dataclass(frozen=True)
class StateTransition:
    """Record of state transition between snapshots."""
    from_state_root: str
    to_state_root: str
    transition_instance_id: str
    timestamp: float
    state_changes: Dict[str, Any]
    
    def compute_transition_hash(self) -> str:
        """Compute hash of state transition."""
        transition_data = {
            'from_state_root': self.from_state_root,
            'to_state_root': self.to_state_root,
            'transition_instance_id': self.transition_instance_id,
            'timestamp': self.timestamp,
            'state_changes': self.state_changes
        }
        transition_bytes = json.dumps(
            transition_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(transition_bytes).hexdigest()


class StateSnapshotManager:
    """
    Manages deterministic state snapshots for true replay.
    
    This enables:
    - State rollback capabilities
    - Historical state queries
    - Deterministic replay verification
    - Consensus validation
    """
    
    def __init__(self):
        """Initialize state snapshot manager."""
        self.snapshots: Dict[str, StateSnapshot] = {}
        self.transitions: List[StateTransition] = []
        self.current_state_root: Optional[str] = None
        
        logger.info("🔧 State Snapshot Manager initialized")
    
    def create_snapshot(
        self,
        state_data: Dict[str, Any],
        epoch: int,
        authority: str,
        snapshot_type: StateSnapshotType = StateSnapshotType.FULL,
        parent_state_root: Optional[str] = None
    ) -> StateSnapshot:
        """
        Create a new state snapshot.
        
        Args:
            state_data: Current state data
            epoch: Execution epoch
            authority: Authority creating snapshot
            snapshot_type: Type of snapshot
            parent_state_root: Parent state root for incremental snapshots
            
        Returns:
            StateSnapshot object
        """
        # Compute state root
        state_bytes = json.dumps(
            state_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        state_root = hashlib.sha256(state_bytes).hexdigest()
        
        # Generate snapshot ID
        snapshot_id = hashlib.sha256(
            f"{state_root}_{epoch}_{authority}_{time.time()}".encode()
        ).hexdigest()
        
        # Create snapshot
        snapshot = StateSnapshot(
            snapshot_id=snapshot_id,
            state_root=state_root,
            parent_state_root=parent_state_root,
            timestamp=time.time(),
            epoch=epoch,
            authority=authority,
            snapshot_type=snapshot_type,
            state_data=state_data.copy()  # Deep copy for immutability
        )
        
        # Store snapshot
        self.snapshots[snapshot_id] = snapshot
        self.current_state_root = state_root
        
        logger.info(f"📸 Created state snapshot {snapshot_id[:8]}... at epoch {epoch}")
        return snapshot
    
    def get_state_at_epoch(
        self,
        epoch: int,
        authority: Optional[str] = None
    ) -> Optional[StateSnapshot]:
        """
        Get state snapshot for specific epoch.
        
        Args:
            epoch: Target epoch
            authority: Optional authority filter
            
        Returns:
            StateSnapshot at or before epoch, or None
        """
        # Find latest snapshot at or before epoch
        candidates = [
            snapshot for snapshot in self.snapshots.values()
            if snapshot.epoch <= epoch
            and (authority is None or snapshot.authority == authority)
        ]
        
        if not candidates:
            return None
        
        # Return latest candidate
        return max(candidates, key=lambda s: s.epoch)
    
    def get_state_by_root(
        self,
        state_root: str
    ) -> Optional[StateSnapshot]:
        """Get state snapshot by state root."""
        return self.snapshots.get(state_root)
    
    def record_state_transition(
        self,
        from_state_root: str,
        to_state_root: str,
        transition_instance_id: str,
        state_changes: Dict[str, Any]
    ) -> StateTransition:
        """
        Record a state transition.
        
        Args:
            from_state_root: Previous state root
            to_state_root: New state root
            transition_instance_id: ID of transition causing change
            state_changes: Actual state changes
            
        Returns:
            StateTransition record
        """
        transition = StateTransition(
            from_state_root=from_state_root,
            to_state_root=to_state_root,
            transition_instance_id=transition_instance_id,
            timestamp=time.time(),
            state_changes=state_changes
        )
        
        self.transitions.append(transition)
        
        logger.info(f"🔄 Recorded state transition {transition_instance_id[:8]}...")
        return transition
    
    def rollback_to_state(
        self,
        target_state_root: str
    ) -> Optional[StateSnapshot]:
        """
        Rollback to a specific state.
        
        Args:
            target_state_root: State root to rollback to
            
        Returns:
            StateSnapshot if found, None otherwise
        """
        snapshot = self.get_state_by_root(target_state_root)
        if snapshot:
            self.current_state_root = target_state_root
            logger.info(f"⏪ Rolled back to state {target_state_root[:8]}...")
        
        return snapshot
    
    def verify_state_transition(
        self,
        transition_instance_id: str,
        expected_from_state_root: str,
        expected_to_state_root: str,
        state_changes: Dict[str, Any]
    ) -> bool:
        """
        Verify a state transition against recorded history.
        
        Args:
            transition_instance_id: ID of transition to verify
            expected_from_state_root: Expected previous state
            expected_to_state_root: Expected new state
            state_changes: Expected state changes
            
        Returns:
            True if transition matches recorded history
        """
        # Find transition in history
        recorded_transitions = [
            t for t in self.transitions
            if t.transition_instance_id == transition_instance_id
        ]
        
        if not recorded_transitions:
            return False
        
        # Check if any recorded transition matches
        for recorded in recorded_transitions:
            if (recorded.from_state_root == expected_from_state_root and
                recorded.to_state_root == expected_to_state_root and
                recorded.state_changes == state_changes):
                return True
        
        return False
    
    def get_transition_history(
        self,
        limit: int = 100,
        authority: Optional[str] = None
    ) -> List[StateTransition]:
        """
        Get state transition history.
        
        Args:
            limit: Maximum number of transitions to return
            authority: Optional authority filter
            
        Returns:
            List of state transitions
        """
        transitions = self.transitions
        
        if authority:
            # Filter by authority (need to map from state roots)
            authorized_transitions = []
            for transition in transitions:
                from_snapshot = self.get_state_by_root(transition.from_state_root)
                to_snapshot = self.get_state_by_root(transition.to_state_root)
                
                if (from_snapshot and from_snapshot.authority == authority) or \
                   (to_snapshot and to_snapshot.authority == authority):
                    authorized_transitions.append(transition)
            
            transitions = authorized_transitions
        
        # Return most recent transitions
        return transitions[-limit:] if len(transitions) > limit else transitions
    
    def compute_merkle_root(self, state_roots: List[str]) -> str:
        """
        Compute Merkle root of multiple state roots.
        
        Args:
            state_roots: List of state root hashes
            
        Returns:
            Merkle root hash
        """
        if not state_roots:
            return ""
        
        # Simple concatenation hash (could use proper Merkle tree)
        combined = "".join(sorted(state_roots))
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def export_snapshots(self, filepath: str) -> bool:
        """
        Export all snapshots to file.
        
        Args:
            filepath: Path to export file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            export_data = {
                "snapshots": [asdict(snapshot) for snapshot in self.snapshots.values()],
                "transitions": [asdict(transition) for transition in self.transitions],
                "current_state_root": self.current_state_root,
                "export_timestamp": time.time(),
                "version": "1.0"
            }
            
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Exported {len(self.snapshots)} snapshots to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export snapshots: {e}")
            return False
    
    def get_snapshot_statistics(self) -> Dict[str, Any]:
        """Get statistics about snapshots."""
        if not self.snapshots:
            return {
                "total_snapshots": 0,
                "total_transitions": 0,
                "authorities": [],
                "epoch_range": None,
                "current_state_root": None
            }
        
        authorities = list(set(s.authority for s in self.snapshots.values()))
        epochs = [s.epoch for s in self.snapshots.values()]
        
        return {
            "total_snapshots": len(self.snapshots),
            "total_transitions": len(self.transitions),
            "authorities": authorities,
            "epoch_range": {
                "min": min(epochs),
                "max": max(epochs)
            },
            "current_state_root": self.current_state_root,
            "latest_snapshot": max(self.snapshots.values(), key=lambda s: s.timestamp).snapshot_id[:8] + "..."
        }


# Global state snapshot manager
_state_manager = StateSnapshotManager()


def get_state_manager() -> StateSnapshotManager:
    """Get global state snapshot manager."""
    return _state_manager


def create_state_snapshot(
    state_data: Dict[str, Any],
    epoch: int,
    authority: str,
    snapshot_type: StateSnapshotType = StateSnapshotType.FULL,
    parent_state_root: Optional[str] = None
) -> StateSnapshot:
    """Create state snapshot using global manager."""
    return _state_manager.create_snapshot(
        state_data, epoch, authority, snapshot_type, parent_state_root
    )


def get_state_at_epoch(
    epoch: int,
    authority: Optional[str] = None
) -> Optional[StateSnapshot]:
    """Get state at epoch using global manager."""
    return _state_manager.get_state_at_epoch(epoch, authority)


def rollback_to_state(target_state_root: str) -> Optional[StateSnapshot]:
    """Rollback to state using global manager."""
    return _state_manager.rollback_to_state(target_state_root)
