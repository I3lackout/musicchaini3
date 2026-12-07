"""Immutable Event Log Layer - Pre/post hash + transition root + signatures.

Implements production-grade immutable event logging:
- Append-only event storage
- Cryptographic event chaining
- Tamper-evident logging
- Efficient event retrieval
- Ground truth verification

CRITICAL: Each entry = pre_state_hash + post_state_hash + transition_root + signatures
CRITICAL: Provides immutable source of truth for all operations
"""

import logging
import hashlib
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class ImmutableEvent:
    """Immutable event entry."""
    __slots__ = ('event_id', 'prev_event_hash', 'post_state_hash', 'transition_root', 'signatures', 'timestamp', 'event_hash')
    
    event_id: str
    prev_event_hash: str
    post_state_hash: str
    transition_root: str
    signatures: Dict[str, bytes]  # signer_id -> signature
    timestamp: datetime
    event_hash: str


@dataclass
class EventChain:
    """Immutable event chain."""
    __slots__ = ('chain_id', 'genesis_hash', 'latest_hash', 'event_count', 'created_at')
    
    chain_id: str
    genesis_hash: str
    latest_hash: str
    event_count: int
    created_at: datetime


@dataclass
class EventLogMetrics:
    """Event log performance metrics."""
    __slots__ = ('total_events', 'total_chains', 'avg_append_time', 'avg_retrieval_time', 'log_size_bytes')
    
    total_events: int = 0
    total_chains: int = 0
    avg_append_time: float = 0.0
    avg_retrieval_time: float = 0.0
    log_size_bytes: int = 0


class ImmutableEventLogLayer:
    """
    High-performance immutable event log layer.
    
    Provides tamper-evident ground truth
    through cryptographic event chaining.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize immutable event log layer.
        
        Args:
            config: Configuration for event log
        """
        self.config = config or {}
        
        # Event log configuration
        self.db_path = self.config.get("db_path", ":memory:")
        self.wal_enabled = self.config.get("wal_enabled", True)
        self.sync_mode = self.config.get("sync_mode", "NORMAL")
        self.page_size = self.config.get("page_size", 4096)
        self.cache_size = self.config.get("cache_size", 2000)
        self.max_events_per_chain = self.config.get("max_events_per_chain", 1000000)
        
        # Event storage
        self.events: Dict[str, ImmutableEvent] = {}  # event_hash -> event
        self.chains: Dict[str, EventChain] = {}  # chain_id -> chain
        self.event_index: Dict[str, List[str]] = {}  # timestamp -> [event_hash]
        self.transition_index: Dict[str, List[str]] = {}  # transition_root -> [event_hash]
        
        # Performance tracking
        self.metrics = EventLogMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Initialize database
        self.db: Optional[sqlite3.Connection] = None
        self._initialize_database()
        
        logger.info(f"Initialized immutable event log layer with db={self.db_path}")
    
    def create_chain(self, chain_id: str, genesis_event: ImmutableEvent) -> EventChain:
        """
        Create new event chain.
        
        Args:
            chain_id: Unique chain identifier
            genesis_event: Genesis event
            
        Returns:
            Created event chain
        """
        try:
            # Validate genesis event
            if genesis_event.prev_event_hash:
                raise ValueError("Genesis event must have empty prev_event_hash")
            
            # Compute genesis event hash
            genesis_event.event_hash = self._compute_event_hash(genesis_event)
            
            # Create chain
            chain = EventChain(
                chain_id=chain_id,
                genesis_hash=genesis_event.event_hash,
                latest_hash=genesis_event.event_hash,
                event_count=1,
                created_at=datetime.utcnow()
            )
            
            # Store event and chain
            with self.lock:
                self.events[genesis_event.event_hash] = genesis_event
                self.chains[chain_id] = chain
                self.metrics.total_chains += 1
                self.metrics.total_events += 1
                
                # Update indexes
                self._update_indexes(genesis_event)
                
                # Persist to database
                self._persist_event(genesis_event)
                self._persist_chain(chain)
            
            logger.info(f"Created event chain {chain_id} with genesis event")
            
            return chain
            
        except Exception as e:
            logger.error(f"Failed to create event chain: {e}")
            raise
    
    def append_event(
        self,
        chain_id: str,
        post_state_hash: str,
        transition_root: str,
        signatures: Dict[str, bytes]
    ) -> ImmutableEvent:
        """
        Append event to chain.
        
        Args:
            chain_id: Chain to append to
            post_state_hash: New state hash
            transition_root: Transition root hash
            signatures: Event signatures
            
        Returns:
            Created immutable event
        """
        try:
            start_time = time.time()
            
            with self.lock:
                # Get chain
                chain = self.chains.get(chain_id)
                if not chain:
                    raise ValueError(f"Chain {chain_id} not found")
                
                # Check chain limits
                if chain.event_count >= self.max_events_per_chain:
                    raise ValueError(f"Chain {chain_id} is full")
                
                # Create event
                event = ImmutableEvent(
                    event_id=f"event_{int(time.time())}_{chain.event_count}",
                    prev_event_hash=chain.latest_hash,
                    post_state_hash=post_state_hash,
                    transition_root=transition_root,
                    signatures=signatures.copy(),
                    timestamp=datetime.utcnow(),
                    event_hash=""  # Will be computed
                )
                
                # Compute event hash
                event.event_hash = self._compute_event_hash(event)
                
                # Store event
                self.events[event.event_hash] = event
                
                # Update chain
                chain.latest_hash = event.event_hash
                chain.event_count += 1
                
                # Update metrics
                self.metrics.total_events += 1
                self.metrics.avg_append_time = (
                    (self.metrics.avg_append_time * (self.metrics.total_events - 1) + 
                     (time.time() - start_time)) / self.metrics.total_events
                )
                
                # Update indexes
                self._update_indexes(event)
                
                # Persist to database
                self._persist_event(event)
                self._update_chain_in_db(chain)
            
            logger.debug(f"Appended event {event.event_id} to chain {chain_id}")
            
            return event
            
        except Exception as e:
            logger.error(f"Failed to append event: {e}")
            raise
    
    def get_event(self, event_hash: str) -> Optional[ImmutableEvent]:
        """
        Get event by hash.
        
        Args:
            event_hash: Event hash
            
        Returns:
            Event or None
        """
        try:
            start_time = time.time()
            
            with self.lock:
                event = self.events.get(event_hash)
                
                # Update metrics
                if event:
                    end_time = time.time()
                    self.metrics.avg_retrieval_time = (
                        (self.metrics.avg_retrieval_time * (self.metrics.total_events - 1) + 
                         (end_time - start_time)) / max(self.metrics.total_events, 1)
                    )
                
                return event
                
        except Exception as e:
            logger.error(f"Failed to get event: {e}")
            return None
    
    def get_chain_events(
        self,
        chain_id: str,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[ImmutableEvent]:
        """
        Get events from chain.
        
        Args:
            chain_id: Chain identifier
            limit: Optional limit on number of events
            offset: Offset from latest event
            
        Returns:
            List of events
        """
        try:
            start_time = time.time()
            
            with self.lock:
                chain = self.chains.get(chain_id)
                if not chain:
                    return []
                
                # Walk back through events
                events = []
                current_hash = chain.latest_hash
                count = 0
                
                while current_hash and (limit is None or count < limit):
                    event = self.events.get(current_hash)
                    if not event:
                        break
                    
                    if count >= offset:
                        events.append(event)
                    
                    current_hash = event.prev_event_hash
                    count += 1
                
                # Update metrics
                end_time = time.time()
                self.metrics.avg_retrieval_time = (
                    (self.metrics.avg_retrieval_time * (self.metrics.total_events - 1) + 
                     (end_time - start_time)) / max(self.metrics.total_events, 1)
                )
                
                return events
                
        except Exception as e:
            logger.error(f"Failed to get chain events: {e}")
            return []
    
    def get_events_by_transition_root(
        self,
        transition_root: str,
        limit: Optional[int] = None
    ) -> List[ImmutableEvent]:
        """
        Get events by transition root.
        
        Args:
            transition_root: Transition root hash
            limit: Optional limit on number of events
            
        Returns:
            List of events
        """
        try:
            with self.lock:
                event_hashes = self.transition_index.get(transition_root, [])
                if limit:
                    event_hashes = event_hashes[-limit:]
                
                return [
                    self.events[event_hash]
                    for event_hash in event_hashes
                    if event_hash in self.events
                ]
                
        except Exception as e:
            logger.error(f"Failed to get events by transition root: {e}")
            return []
    
    def verify_chain_integrity(self, chain_id: str) -> bool:
        """
        Verify chain integrity.
        
        Args:
            chain_id: Chain identifier
            
        Returns:
            True if chain is valid
        """
        try:
            start_time = time.time()
            
            with self.lock:
                chain = self.chains.get(chain_id)
                if not chain:
                    return False
                
                # Walk through chain and verify each event
                current_hash = chain.latest_hash
                while current_hash:
                    event = self.events.get(current_hash)
                    if not event:
                        return False
                    
                    # Verify event hash
                    computed_hash = self._compute_event_hash(event)
                    if computed_hash != event.event_hash:
                        return False
                    
                    # Move to previous event
                    current_hash = event.prev_event_hash
                    
                    # Stop at genesis
                    if not current_hash:
                        break
                
                end_time = time.time()
                logger.debug(f"Verified chain {chain_id} integrity in {end_time - start_time:.3f}s")
                
                return True
                
        except Exception as e:
            logger.error(f"Failed to verify chain integrity: {e}")
            return False
    
    def get_event_log_statistics(self) -> Dict[str, Any]:
        """
        Get event log statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                # Calculate log size
                log_size = sum(
                    len(asdict(event).get('event_id', '').encode('utf-8'))
                    for event in self.events.values()
                )
                
                return {
                    'total_events': len(self.events),
                    'total_chains': len(self.chains),
                    'avg_append_time_ms': self.metrics.avg_append_time * 1000,
                    'avg_retrieval_time_ms': self.metrics.avg_retrieval_time * 1000,
                    'log_size_bytes': log_size,
                    'avg_event_size_bytes': log_size / max(len(self.events), 1),
                    'max_events_per_chain': self.max_events_per_chain,
                    'db_path': self.db_path,
                    'wal_enabled': self.wal_enabled,
                    'sync_mode': self.sync_mode,
                    'page_size': self.page_size,
                    'cache_size': self.cache_size,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get event log statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def _initialize_database(self) -> None:
        """Initialize database schema."""
        try:
            self.db = sqlite3.connect(self.db_path)
            
            # Configure database for performance
            self.db.execute(f"PRAGMA journal_mode = {'WAL' if self.wal_enabled else 'DELETE'}")
            self.db.execute(f"PRAGMA synchronous = {self.sync_mode}")
            self.db.execute(f"PRAGMA page_size = {self.page_size}")
            self.db.execute(f"PRAGMA cache_size = {self.cache_size}")
            self.db.execute("PRAGMA foreign_keys = ON")
            
            # Create events table (append-only)
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    prev_event_hash TEXT NOT NULL,
                    post_state_hash TEXT NOT NULL,
                    transition_root TEXT NOT NULL,
                    signatures BLOB NOT NULL,
                    timestamp TEXT NOT NULL,
                    event_hash TEXT UNIQUE NOT NULL
                )
            """)
            
            # Create chains table
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS chains (
                    chain_id TEXT PRIMARY KEY,
                    genesis_hash TEXT NOT NULL,
                    latest_hash TEXT NOT NULL,
                    event_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            
            # Create indexes for efficient queries
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_event_hash ON events(event_hash)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_prev_event_hash ON events(prev_event_hash)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_transition_root ON events(transition_root)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON events(timestamp)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_chain_latest ON chains(latest_hash)")
            
            self.db.commit()
            
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    def _persist_event(self, event: ImmutableEvent) -> None:
        """Persist event to database."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT INTO events (
                    event_id, prev_event_hash, post_state_hash, transition_root,
                    signatures, timestamp, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                event.event_id,
                event.prev_event_hash,
                event.post_state_hash,
                event.transition_root,
                json.dumps(event.signatures, separators=(',', ':')),
                event.timestamp.isoformat(),
                event.event_hash
            ))
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to persist event: {e}")
            raise
    
    def _persist_chain(self, chain: EventChain) -> None:
        """Persist chain to database."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO chains (
                    chain_id, genesis_hash, latest_hash, event_count, created_at
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                chain.chain_id,
                chain.genesis_hash,
                chain.latest_hash,
                chain.event_count,
                chain.created_at.isoformat()
            ))
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to persist chain: {e}")
            raise
    
    def _update_chain_in_db(self, chain: EventChain) -> None:
        """Update chain in database."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                UPDATE chains SET
                    latest_hash = ?,
                    event_count = ?
                WHERE chain_id = ?
            """, (
                chain.latest_hash,
                chain.event_count,
                chain.chain_id
            ))
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to update chain in database: {e}")
            raise
    
    def _update_indexes(self, event: ImmutableEvent) -> None:
        """Update in-memory indexes."""
        try:
            # Update timestamp index
            ts = int(event.timestamp.timestamp())
            if ts not in self.event_index:
                self.event_index[ts] = []
            self.event_index[ts].append(event.event_hash)
            
            # Update transition root index
            if event.transition_root not in self.transition_index:
                self.transition_index[event.transition_root] = []
            self.transition_index[event.transition_root].append(event.event_hash)
            
        except Exception as e:
            logger.error(f"Failed to update indexes: {e}")
    
    def _compute_event_hash(self, event: ImmutableEvent) -> str:
        """Compute hash of event."""
        try:
            event_data = {
                'event_id': event.event_id,
                'prev_event_hash': event.prev_event_hash,
                'post_state_hash': event.post_state_hash,
                'transition_root': event.transition_root,
                'signatures': {
                    signer_id: sig.hex() for signer_id, sig in event.signatures.items()
                },
                'timestamp': event.timestamp.isoformat()
            }
            
            import json
            event_json = json.dumps(event_data, sort_keys=True, separators=(',', ':'))
            return hashlib.sha256(event_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute event hash: {e}")
            raise


def create_immutable_event_log_layer(config: Optional[Dict[str, Any]] = None) -> ImmutableEventLogLayer:
    """
    Convenience function to create immutable event log layer.
    
    Args:
        config: Configuration for event log
        
    Returns:
        Initialized immutable event log layer
    """
    return ImmutableEventLogLayer(config)


def append_immutable_event(
    chain_id: str,
    post_state_hash: str,
    transition_root: str,
    signatures: Dict[str, bytes],
    config: Optional[Dict[str, Any]] = None
) -> ImmutableEvent:
    """
    Convenience function to append immutable event.
    
    Args:
        chain_id: Chain to append to
        post_state_hash: New state hash
        transition_root: Transition root hash
        signatures: Event signatures
        config: Configuration for event log
        
    Returns:
        Created immutable event
    """
    engine = create_immutable_event_log_layer(config)
    return engine.append_event(chain_id, post_state_hash, transition_root, signatures)
