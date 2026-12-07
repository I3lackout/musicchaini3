"""
Content-Addressed State Objects

Create content-addressed state objects - fully reconstructed state per transition.

This completes the value-only state semantics by ensuring:
- Content-addressed storage
- Fully reconstructed state per transition
- No shared mutable references
- Deterministic reconstruction

State becomes content-addressed value that can be reconstructed
from any root hash without mutation.
"""

import hashlib
import json
import time
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ContentType(Enum):
    """Types of content-addressed objects."""
    STATE_FRAGMENT = "state_fragment"
    USER_DATA = "user_data"
    TRACK_DATA = "track_data"
    BALANCE_DATA = "balance_data"
    TRANSACTION_DATA = "transaction_data"
    METADATA = "metadata"


@dataclass(frozen=True, slots=True)
class ContentAddressedObject:
    """
    Content-addressed state object.
    
    Objects are immutable and content-addressed by hash.
    """
    content_hash: str
    content_type: ContentType
    content_data: bytes
    references: List[str]  # Hashes of other objects this references
    timestamp: float
    version: str = "v1"
    
    def __str__(self) -> str:
        return f"{self.content_type.value}:{self.content_hash[:8]}..."
    
    def get_content_data(self) -> Any:
        """Get decoded content data."""
        try:
            return json.loads(self.content_data.decode('utf-8'))
        except:
            return self.content_data.decode('utf-8')
    
    def verify_integrity(self) -> bool:
        """Verify object integrity."""
        computed_hash = hashlib.sha256(self.content_data).hexdigest()
        return computed_hash == self.content_hash


class ContentAddressedStateStore:
    """
    Content-addressed state store.
    
    Stores immutable objects that can be reconstructed
    from any root hash without mutation.
    """
    
    def __init__(self, storage_path: str = "content_addressed_state.db"):
        """
        Initialize content-addressed state store.
        
        Args:
            storage_path: Path to storage database
        """
        self.storage_path = storage_path
        self.object_cache: Dict[str, ContentAddressedObject] = {}
        
        # Initialize storage
        self._initialize_storage()
        
        logger.info(f"📦 Content-Addressed State Store initialized: {storage_path}")
    
    def _initialize_storage(self) -> None:
        """Initialize storage database."""
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS content_objects (
                    content_hash TEXT PRIMARY KEY,
                    content_type TEXT NOT NULL,
                    content_data BLOB NOT NULL,
                    references TEXT,
                    timestamp REAL NOT NULL,
                    version TEXT DEFAULT 'v1'
                )
            ''')
            
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_content_type ON content_objects(content_type)
            ''')
            
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_timestamp ON content_objects(timestamp)
            ''')
            
            conn.commit()
            conn.close()
            
            logger.info("✅ Content-addressed storage initialized")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize storage: {e}")
            raise
    
    def store_object(self, content_type: ContentType, content_data: Any, 
                   references: List[str] = None) -> str:
        """
        Store content-addressed object.
        
        Args:
            content_type: Type of content
            content_data: Data to store
            references: List of referenced object hashes
            
        Returns:
            Content hash of stored object
        """
        # Serialize content data
        if isinstance(content_data, dict):
            content_bytes = json.dumps(
                content_data, 
                sort_keys=True, 
                separators=(',', ':')
            ).encode('utf-8')
        elif isinstance(content_data, list):
            content_bytes = json.dumps(
                content_data, 
                separators=(',', ':')
            ).encode('utf-8')
        elif isinstance(content_data, str):
            content_bytes = content_data.encode('utf-8')
        else:
            content_bytes = str(content_data).encode('utf-8')
        
        # Compute content hash
        content_hash = hashlib.sha256(content_bytes).hexdigest()
        
        # Create object
        obj = ContentAddressedObject(
            content_hash=content_hash,
            content_type=content_type,
            content_data=content_bytes,
            references=references or [],
            timestamp=time.time()
        )
        
        # Store object
        self._store_object(obj)
        
        logger.info(f"📦 Stored object: {content_type.value}:{content_hash[:8]}...")
        return content_hash
    
    def _store_object(self, obj: ContentAddressedObject) -> None:
        """Store object in database."""
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            
            references_json = json.dumps(obj.references)
            
            conn.execute('''
                INSERT OR REPLACE INTO content_objects 
                (content_hash, content_type, content_data, references, timestamp, version)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                obj.content_hash,
                obj.content_type.value,
                obj.content_data,
                references_json,
                obj.timestamp,
                obj.version
            ))
            
            conn.commit()
            conn.close()
            
            # Cache object
            self.object_cache[obj.content_hash] = obj
            
        except Exception as e:
            logger.error(f"❌ Failed to store object: {e}")
            raise
    
    def get_object(self, content_hash: str) -> Optional[ContentAddressedObject]:
        """
        Get content-addressed object by hash.
        
        Args:
            content_hash: Hash of object to retrieve
            
        Returns:
            Content-addressed object if found, None otherwise
        """
        # Check cache first
        if content_hash in self.object_cache:
            return self.object_cache[content_hash]
        
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            cursor = conn.execute('''
                SELECT * FROM content_objects WHERE content_hash = ?
            ''', (content_hash,))
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                return None
            
            # Deserialize object
            references = json.loads(row[3]) if row[3] else []
            
            obj = ContentAddressedObject(
                content_hash=row[0],
                content_type=ContentType(row[1]),
                content_data=row[2],
                references=references,
                timestamp=row[4],
                version=row[5]
            )
            
            # Cache object
            self.object_cache[content_hash] = obj
            
            return obj
            
        except Exception as e:
            logger.error(f"❌ Failed to get object {content_hash[:8]}...: {e}")
            return None
    
    def reconstruct_state(self, root_hash: str) -> Optional[Dict[str, Any]]:
        """
        Reconstruct complete state from root hash.
        
        Args:
            root_hash: Root hash of state to reconstruct
            
        Returns:
            Complete state dictionary if reconstructable
        """
        try:
            # Get root object
            root_obj = self.get_object(root_hash)
            if not root_obj:
                logger.error(f"❌ Root object not found: {root_hash[:8]}...")
                return None
            
            if root_obj.content_type != ContentType.STATE_FRAGMENT:
                logger.error(f"❌ Root object is not state fragment: {root_obj.content_type}")
                return None
            
            # Get state fragment data
            state_data = root_obj.get_content_data()
            
            # Reconstruct state by following references
            reconstructed_state = self._reconstruct_from_references(state_data.get('references', []))
            
            logger.info(f"🔄 Reconstructed state from root: {root_hash[:8]}...")
            return reconstructed_state
            
        except Exception as e:
            logger.error(f"❌ Failed to reconstruct state: {e}")
            return None
    
    def _reconstruct_from_references(self, references: List[str]) -> Dict[str, Any]:
        """
        Reconstruct state by following object references.
        
        Args:
            references: List of object hashes to follow
            
        Returns:
            Reconstructed state dictionary
        """
        state = {
            'users': {},
            'tracks': {},
            'balances': {},
            'transactions': [],
            'metadata': {}
        }
        
        for ref_hash in references:
            obj = self.get_object(ref_hash)
            if not obj:
                logger.warning(f"⚠️ Missing reference: {ref_hash[:8]}...")
                continue
            
            # Merge object data into state
            content_data = obj.get_content_data()
            
            if obj.content_type == ContentType.USER_DATA:
                user_id = content_data.get('id')
                if user_id:
                    state['users'][user_id] = content_data
            
            elif obj.content_type == ContentType.TRACK_DATA:
                track_id = content_data.get('id')
                if track_id:
                    state['tracks'][track_id] = content_data
            
            elif obj.content_type == ContentType.BALANCE_DATA:
                user_id = content_data.get('user_id')
                balance = content_data.get('balance')
                if user_id and balance is not None:
                    state['balances'][user_id] = balance
            
            elif obj.content_type == ContentType.TRANSACTION_DATA:
                transaction = content_data
                state['transactions'].append(transaction)
            
            elif obj.content_type == ContentType.METADATA:
                epoch = content_data.get('epoch')
                total_supply = content_data.get('total_supply')
                if epoch is not None:
                    state['epoch'] = epoch
                if total_supply is not None:
                    state['total_supply'] = total_supply
        
        return state
    
    def create_state_root(self, state: Dict[str, Any]) -> str:
        """
        Create state root from state dictionary.
        
        Args:
            state: State dictionary to root
            
        Returns:
            Content hash of state root object
        """
        # Create state fragment
        state_fragment = {
            'references': [],
            'epoch': state.get('epoch', 0),
            'total_supply': state.get('total_supply', 0)
        }
        
        # Store individual objects
        user_hashes = []
        for user_id, user_data in state.get('users', {}).items():
            user_hash = self.store_object(ContentType.USER_DATA, user_data)
            user_hashes.append(user_hash)
            state_fragment['references'].append(user_hash)
        
        track_hashes = []
        for track_id, track_data in state.get('tracks', {}).items():
            track_hash = self.store_object(ContentType.TRACK_DATA, track_data)
            track_hashes.append(track_hash)
            state_fragment['references'].append(track_hash)
        
        balance_hashes = []
        for user_id, balance in state.get('balances', {}).items():
            balance_data = {'user_id': user_id, 'balance': balance}
            balance_hash = self.store_object(ContentType.BALANCE_DATA, balance_data)
            balance_hashes.append(balance_hash)
            state_fragment['references'].append(balance_hash)
        
        transaction_hashes = []
        for transaction in state.get('transactions', []):
            transaction_hash = self.store_object(ContentType.TRANSACTION_DATA, transaction)
            transaction_hashes.append(transaction_hash)
            state_fragment['references'].extend(transaction_hashes)
        
        # Store metadata
        metadata = {
            'epoch': state.get('epoch', 0),
            'total_supply': state.get('total_supply', 0)
        }
        metadata_hash = self.store_object(ContentType.METADATA, metadata)
        state_fragment['references'].append(metadata_hash)
        
        # Store state fragment and return its hash
        root_hash = self.store_object(ContentType.STATE_FRAGMENT, state_fragment)
        
        logger.info(f"🌱 Created state root: {root_hash[:8]}...")
        return root_hash
    
    def get_store_statistics(self) -> Dict[str, Any]:
        """Get store statistics."""
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.storage_path)
            
            # Get total objects
            cursor = conn.execute('SELECT COUNT(*) FROM content_objects')
            total_objects = cursor.fetchone()[0]
            
            # Get objects by type
            cursor = conn.execute('''
                SELECT content_type, COUNT(*) FROM content_objects GROUP BY content_type
            ''')
            type_counts = dict(cursor.fetchall())
            
            # Get time range
            cursor = conn.execute('''
                SELECT MIN(timestamp), MAX(timestamp) FROM content_objects
            ''')
            time_range = cursor.fetchone()
            
            conn.close()
            
            return {
                'total_objects': total_objects,
                'type_counts': {ContentType(t).value: c for t, c in type_counts.items()},
                'time_range': {
                    'earliest': time_range[0],
                    'latest': time_range[1]
                },
                'cache_size': len(self.object_cache),
                'storage_path': self.storage_path
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get store statistics: {e}")
            return {
                'total_objects': 0,
                'type_counts': {},
                'time_range': None,
                'cache_size': 0,
                'storage_path': self.storage_path
            }


# Global content-addressed state store
_content_addressed_state_store = None


def get_content_addressed_state_store(storage_path: str = "content_addressed_state.db") -> ContentAddressedStateStore:
    """Get global content-addressed state store."""
    global _content_addressed_state_store
    if _content_addressed_state_store is None:
        _content_addressed_state_store = ContentAddressedStateStore(storage_path)
    return _content_addressed_state_store


def create_content_addressed_state(state: Dict[str, Any]) -> str:
    """Create content-addressed state using global store."""
    store = get_content_addressed_state_store()
    return store.create_state_root(state)


def reconstruct_content_addressed_state(root_hash: str) -> Optional[Dict[str, Any]]:
    """Reconstruct content-addressed state using global store."""
    store = get_content_addressed_state_store()
    return store.reconstruct_state(root_hash)
