"""
Persistent Functional State Tree

Implement persistent functional state tree - fully reconstructed state per transition.

This replaces in-memory mutation semantics with:
- Fully reconstructed state per transition
- No shared mutable references
- Pure functional state transitions
- Content-addressed state storage

State becomes a value that is computed, not mutated.
"""

import hashlib
import json
import time
from typing import Dict, Any, Optional, Tuple, List, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class StateNodeType(Enum):
    """Types of state nodes."""
    LEAF = "leaf"                    # Terminal value
    BRANCH = "branch"                  # Contains child nodes
    MAP = "map"                     # Key-value mapping
    LIST = "list"                    # Ordered sequence


@dataclass(frozen=True, slots=True)
class StateNode:
    """
    Immutable state node in functional state tree.
    
    Each node is content-addressed and immutable.
    """
    node_hash: str
    node_type: StateNodeType
    value: Optional[Any] = None
    children: Optional[Dict[str, str]] = None
    key_value_pairs: Optional[List[Tuple[str, Any]]] = None
    sequence_items: Optional[List[Any]] = None
    timestamp: float = 0.0
    
    def is_leaf(self) -> bool:
        """Check if node is leaf."""
        return self.node_type == StateNodeType.LEAF
    
    def is_branch(self) -> bool:
        """Check if node is branch."""
        return self.node_type == StateNodeType.BRANCH
    
    def is_map(self) -> bool:
        """Check if node is map."""
        return self.node_type == StateNodeType.MAP
    
    def is_list(self) -> bool:
        """Check if node is list."""
        return self.node_type == StateNodeType.LIST


class PersistentFunctionalStateTree:
    """
    Persistent functional state tree.
    
    This implements fully reconstructed state per transition
    with no shared mutable references.
    """
    
    def __init__(self, storage_path: str = "functional_state_tree.db"):
        """
        Initialize persistent functional state tree.
        
        Args:
            storage_path: Path to persistent storage
        """
        self.storage_path = storage_path
        self.node_cache: Dict[str, StateNode] = {}
        self.root_hash: Optional[str] = None
        
        # Initialize storage
        self._initialize_storage()
        
        logger.info(f"🌳 Persistent Functional State Tree initialized: {storage_path}")
    
    def _initialize_storage(self) -> None:
        """Initialize persistent storage."""
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS state_nodes (
                    node_hash TEXT PRIMARY KEY,
                    node_type TEXT NOT NULL,
                    value TEXT,
                    children TEXT,
                    key_value_pairs TEXT,
                    sequence_items TEXT,
                    timestamp REAL NOT NULL
                )
            ''')
            
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_node_type ON state_nodes(node_type)
            ''')
            
            conn.commit()
            conn.close()
            
            logger.info("✅ Persistent storage initialized")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize storage: {e}")
            raise
    
    def store_node(self, node: StateNode) -> str:
        """
        Store state node persistently.
        
        Args:
            node: State node to store
            
        Returns:
            Node hash
        """
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            
            # Serialize components
            value_json = json.dumps(node.value) if node.value is not None else None
            children_json = json.dumps(node.children) if node.children else None
            key_value_pairs_json = json.dumps(node.key_value_pairs) if node.key_value_pairs else None
            sequence_items_json = json.dumps(node.sequence_items) if node.sequence_items else None
            
            conn.execute('''
                INSERT OR REPLACE INTO state_nodes 
                (node_hash, node_type, value, children, key_value_pairs, sequence_items, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                node.node_hash,
                node.node_type.value,
                value_json,
                children_json,
                key_value_pairs_json,
                sequence_items_json,
                node.timestamp
            ))
            
            conn.commit()
            conn.close()
            
            # Cache node
            self.node_cache[node.node_hash] = node
            
            return node.node_hash
            
        except Exception as e:
            logger.error(f"❌ Failed to store node: {e}")
            raise
    
    def get_node(self, node_hash: str) -> Optional[StateNode]:
        """
        Get state node by hash.
        
        Args:
            node_hash: Hash of node to retrieve
            
        Returns:
            State node if found, None otherwise
        """
        # Check cache first
        if node_hash in self.node_cache:
            return self.node_cache[node_hash]
        
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            cursor = conn.execute('''
                SELECT * FROM state_nodes WHERE node_hash = ?
            ''', (node_hash,))
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                return None
            
            # Deserialize components
            value = json.loads(row[2]) if row[2] else None
            children = json.loads(row[3]) if row[3] else None
            key_value_pairs = json.loads(row[4]) if row[4] else None
            sequence_items = json.loads(row[5]) if row[5] else None
            
            node = StateNode(
                node_hash=row[0],
                node_type=StateNodeType(row[1]),
                value=value,
                children=children,
                key_value_pairs=key_value_pairs,
                sequence_items=sequence_items,
                timestamp=row[6]
            )
            
            # Cache node
            self.node_cache[node_hash] = node
            
            return node
            
        except Exception as e:
            logger.error(f"❌ Failed to get node {node_hash[:8]}...: {e}")
            return None
    
    def create_leaf_node(self, value: Any) -> StateNode:
        """
        Create leaf node.
        
        Args:
            value: Value to store
            
        Returns:
            Leaf state node
        """
        # Serialize value
        value_bytes = json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')
        node_hash = hashlib.sha256(value_bytes).hexdigest()
        
        return StateNode(
            node_hash=node_hash,
            node_type=StateNodeType.LEAF,
            value=value,
            timestamp=time.time()
        )
    
    def create_map_node(self, key_value_pairs: List[Tuple[str, Any]]) -> StateNode:
        """
        Create map node.
        
        Args:
            key_value_pairs: List of (key, value) pairs
            
        Returns:
            Map state node
        """
        # Sort keys for determinism
        sorted_pairs = sorted(key_value_pairs, key=lambda x: x[0])
        
        # Serialize pairs
        pairs_bytes = json.dumps(sorted_pairs, separators=(',', ':')).encode('utf-8')
        node_hash = hashlib.sha256(pairs_bytes).hexdigest()
        
        return StateNode(
            node_hash=node_hash,
            node_type=StateNodeType.MAP,
            key_value_pairs=sorted_pairs,
            timestamp=time.time()
        )
    
    def create_list_node(self, items: List[Any]) -> StateNode:
        """
        Create list node.
        
        Args:
            items: List of items
            
        Returns:
            List state node
        """
        # Serialize items
        items_bytes = json.dumps(items, separators=(',', ':')).encode('utf-8')
        node_hash = hashlib.sha256(items_bytes).hexdigest()
        
        return StateNode(
            node_hash=node_hash,
            node_type=StateNodeType.LIST,
            sequence_items=items,
            timestamp=time.time()
        )
    
    def create_branch_node(self, children: Dict[str, str]) -> StateNode:
        """
        Create branch node.
        
        Args:
            children: Dictionary of child node hashes
            
        Returns:
            Branch state node
        """
        # Sort children for determinism
        sorted_children = dict(sorted(children.items()))
        
        # Serialize children
        children_bytes = json.dumps(sorted_children, separators=(',', ':')).encode('utf-8')
        node_hash = hashlib.sha256(children_bytes).hexdigest()
        
        return StateNode(
            node_hash=node_hash,
            node_type=StateNodeType.BRANCH,
            children=sorted_children,
            timestamp=time.time()
        )
    
    def build_state_tree(self, state_dict: Dict[str, Any]) -> str:
        """
        Build state tree from dictionary.
        
        Args:
            state_dict: Dictionary representation of state
            
        Returns:
            Root hash of state tree
        """
        # Create nodes for each key-value pair
        child_hashes = {}
        
        for key, value in state_dict.items():
            if isinstance(value, dict):
                # Recursively build nested dict
                child_hash = self.build_state_tree(value)
                child_hashes[key] = child_hash
            elif isinstance(value, list):
                # Create list node
                list_node = self.create_list_node(value)
                self.store_node(list_node)
                child_hashes[key] = list_node.node_hash
            else:
                # Create leaf node
                leaf_node = self.create_leaf_node(value)
                self.store_node(leaf_node)
                child_hashes[key] = leaf_node.node_hash
        
        # Create root branch node
        root_node = self.create_branch_node(child_hashes)
        self.store_node(root_node)
        
        return root_node.node_hash
    
    def get_state_value(self, root_hash: str, key_path: List[str]) -> Optional[Any]:
        """
        Get value from state tree by key path.
        
        Args:
            root_hash: Root hash of state tree
            key_path: List of keys to traverse
            
        Returns:
            Value at path if found, None otherwise
        """
        current_hash = root_hash
        
        for key in key_path:
            node = self.get_node(current_hash)
            if not node:
                return None
            
            if node.is_map() and node.key_value_pairs:
                # Find key in map
                for pair_key, pair_value in node.key_value_pairs:
                    if pair_key == key:
                        # Get value node
                        if isinstance(pair_value, str):
                            # Value is hash of another node
                            return self.get_state_value(pair_value, [])
                        else:
                            # Value is direct value
                            return pair_value
                
                return None
            else:
                return None
        
        return None
    
    def reconstruct_state(self, root_hash: str) -> Optional[Dict[str, Any]]:
        """
        Reconstruct complete state dictionary from tree.
        
        Args:
            root_hash: Root hash of state tree
            
        Returns:
            Complete state dictionary if reconstructable
        """
        def reconstruct_node(node_hash: str) -> Optional[Dict[str, Any]]:
            node = self.get_node(node_hash)
            if not node:
                return None
            
            if node.is_leaf():
                return node.value
            elif node.is_map() and node.key_value_pairs:
                reconstructed = {}
                for key, value in node.key_value_pairs:
                    if isinstance(value, str):
                        # Value is hash of another node
                        child_value = reconstruct_node(value)
                        if child_value is not None:
                            reconstructed[key] = child_value
                        else:
                            return None
                    else:
                        reconstructed[key] = value
                return reconstructed
            elif node.is_branch() and node.children:
                reconstructed = {}
                for key, child_hash in node.children.items():
                    child_value = reconstruct_node(child_hash)
                    if child_value is not None:
                        reconstructed[key] = child_value
                    else:
                        return None
                return reconstructed
            else:
                return None
        
        return reconstruct_node(root_hash)
    
    def apply_transition(self, root_hash: str, transition_func: Callable[[Dict[str, Any]], Tuple[Dict[str, Any], Dict[str, Any]]]) -> str:
        """
        Apply transition to state tree.
        
        Args:
            root_hash: Current root hash
            transition_func: Function that transforms state
            
        Returns:
            New root hash after transition
        """
        # Reconstruct current state
        current_state = self.reconstruct_state(root_hash)
        if current_state is None:
            raise ValueError(f"Cannot reconstruct state from root: {root_hash[:8]}...")
        
        # Apply transition
        new_state, transition_metadata = transition_func(current_state)
        
        # Build new state tree
        new_root_hash = self.build_state_tree(new_state)
        
        logger.info(f"🔄 Transition applied: {root_hash[:8]}... → {new_root_hash[:8]}...")
        
        return new_root_hash
    
    def get_tree_statistics(self) -> Dict[str, Any]:
        """Get tree statistics."""
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            cursor = conn.execute('SELECT COUNT(*) FROM state_nodes')
            total_nodes = cursor.fetchone()[0]
            
            cursor = conn.execute('SELECT node_type, COUNT(*) FROM state_nodes GROUP BY node_type')
            type_counts = dict(cursor.fetchall())
            
            cursor = conn.execute('SELECT MIN(timestamp), MAX(timestamp) FROM state_nodes')
            time_range = cursor.fetchone()
            
            conn.close()
            
            return {
                'total_nodes': total_nodes,
                'type_counts': {StateNodeType(t).value: c for t, c in type_counts.items()},
                'time_range': {
                    'earliest': time_range[0],
                    'latest': time_range[1]
                },
                'cache_size': len(self.node_cache),
                'current_root': self.root_hash
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get tree statistics: {e}")
            return {
                'total_nodes': 0,
                'type_counts': {},
                'time_range': None,
                'cache_size': len(self.node_cache),
                'current_root': self.root_hash
            }


# Global functional state tree
_functional_state_tree = None


def get_functional_state_tree(storage_path: str = "functional_state_tree.db") -> PersistentFunctionalStateTree:
    """Get global functional state tree."""
    global _functional_state_tree
    if _functional_state_tree is None:
        _functional_state_tree = PersistentFunctionalStateTree(storage_path)
    return _functional_state_tree


def build_functional_state(state_dict: Dict[str, Any]) -> str:
    """Build functional state tree using global tree."""
    tree = get_functional_state_tree()
    return tree.build_state_tree(state_dict)


def apply_functional_transition(root_hash: str, transition_func: Callable[[Dict[str, Any]], Tuple[Dict[str, Any], Dict[str, Any]]]) -> str:
    """Apply transition using global functional state tree."""
    tree = get_functional_state_tree()
    return tree.apply_transition(root_hash, transition_func)
