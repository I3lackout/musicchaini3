"""Append-Only Signature Persistence - Event log/ledger table.

Implements immutable append-only signature storage:
- Event log structure for signatures
- Append-only ledger table
- Immutable signature records
- Efficient signature retrieval
- Tamper-evident storage

CRITICAL: Signatures must be stored in append-only DB, not in-memory only
CRITICAL: Provides ground truth for all cryptographic operations
"""

import logging
import sqlite3
import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class SignatureRecord:
    """Immutable signature record."""
    __slots__ = ('record_id', 'signature_hash', 'message_hash', 'signature_data', 'public_key', 'signer_id', 'timestamp', 'block_hash')
    
    record_id: str
    signature_hash: str
    message_hash: str
    signature_data: bytes
    public_key: bytes
    signer_id: str
    timestamp: datetime
    block_hash: str


@dataclass
class EventLogEntry:
    """Event log entry."""
    __slots__ = ('entry_id', 'entry_type', 'data', 'previous_hash', 'entry_hash', 'timestamp')
    
    entry_id: str
    entry_type: str  # "signature", "block", "validator_change"
    data: Dict[str, Any]
    previous_hash: str
    entry_hash: str
    timestamp: datetime


@dataclass
class LedgerMetrics:
    """Append-only ledger metrics."""
    __slots__ = ('total_records', 'total_signatures', 'total_blocks', 'append_operations', 'storage_size_bytes')
    
    total_records: int = 0
    total_signatures: int = 0
    total_blocks: int = 0
    append_operations: int = 0
    storage_size_bytes: int = 0


class AppendOnlySignaturesEngine:
    """
    Append-only signature persistence engine.
    
    Provides immutable storage for all signatures
    with tamper-evident event logging.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize append-only signatures engine.
        
        Args:
            config: Configuration for signature persistence
        """
        self.config = config or {}
        
        # Database configuration
        self.db_path = self.config.get("db_path", ":memory:")  # Use file path for persistence
        self.wal_enabled = self.config.get("wal_enabled", True)
        self.sync_mode = self.config.get("sync_mode", "NORMAL")  # FULL, NORMAL, OFF
        self.page_size = self.config.get("page_size", 4096)
        self.cache_size = self.config.get("cache_size", 2000)
        
        # Initialize database
        self.db: Optional[sqlite3.Connection] = None
        self._initialize_database()
        
        # Performance tracking
        self.metrics = LedgerMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"Initialized append-only signatures engine with db={self.db_path}")
    
    def append_signature(
        self,
        message_hash: str,
        signature_data: bytes,
        public_key: bytes,
        signer_id: str,
        block_hash: str
    ) -> SignatureRecord:
        """
        Append signature to immutable ledger.
        
        Args:
            message_hash: Hash of signed message
            signature_data: Raw signature bytes
            public_key: Signer's public key
            signer_id: Signer identifier
            block_hash: Associated block hash
            
        Returns:
            Created signature record
        """
        try:
            start_time = time.time()
            
            with self.lock:
                # Generate record ID
                record_id = f"sig_{int(time.time() * 1000000)}"
                
                # Compute signature hash
                signature_hash = self._compute_signature_hash(
                    message_hash, signature_data, public_key, signer_id
                )
                
                # Create signature record
                signature_record = SignatureRecord(
                    record_id=record_id,
                    signature_hash=signature_hash,
                    message_hash=message_hash,
                    signature_data=signature_data,
                    public_key=public_key,
                    signer_id=signer_id,
                    timestamp=datetime.utcnow(),
                    block_hash=block_hash
                )
                
                # Append to signatures table
                self._append_signature_record(signature_record)
                
                # Create event log entry
                event_entry = EventLogEntry(
                    entry_id=f"event_{int(time.time() * 1000000)}",
                    entry_type="signature",
                    data={
                        "record_id": record_id,
                        "signature_hash": signature_hash,
                        "signer_id": signer_id,
                        "block_hash": block_hash
                    },
                    previous_hash=self._get_last_event_hash(),
                    entry_hash="",  # Will be computed
                    timestamp=datetime.utcnow()
                )
                
                # Compute event entry hash
                event_entry.entry_hash = self._compute_event_hash(event_entry)
                
                # Append to event log
                self._append_event_log_entry(event_entry)
                
                # Update metrics
                self.metrics.total_records += 1
                self.metrics.total_signatures += 1
                self.metrics.append_operations += 1
                
                end_time = time.time()
                logger.debug(f"Appended signature in {end_time - start_time:.3f}s")
            
            return signature_record
            
        except Exception as e:
            logger.error(f"Failed to append signature: {e}")
            raise
    
    def get_signature_by_hash(self, signature_hash: str) -> Optional[SignatureRecord]:
        """
        Get signature by hash.
        
        Args:
            signature_hash: Signature hash to lookup
            
        Returns:
            Signature record or None
        """
        try:
            with self.lock:
                cursor = self.db.cursor()
                cursor.execute("""
                    SELECT record_id, signature_hash, message_hash, signature_data,
                           public_key, signer_id, timestamp, block_hash
                    FROM signatures
                    WHERE signature_hash = ?
                """, (signature_hash,))
                
                row = cursor.fetchone()
                if row:
                    return SignatureRecord(
                        record_id=row[0],
                        signature_hash=row[1],
                        message_hash=row[2],
                        signature_data=row[3],
                        public_key=row[4],
                        signer_id=row[5],
                        timestamp=datetime.fromisoformat(row[6]),
                        block_hash=row[7]
                    )
                
                return None
                
        except Exception as e:
            logger.error(f"Failed to get signature by hash: {e}")
            return None
    
    def get_signatures_by_block(self, block_hash: str) -> List[SignatureRecord]:
        """
        Get all signatures for a block.
        
        Args:
            block_hash: Block hash
            
        Returns:
            List of signature records
        """
        try:
            with self.lock:
                cursor = self.db.cursor()
                cursor.execute("""
                    SELECT record_id, signature_hash, message_hash, signature_data,
                           public_key, signer_id, timestamp, block_hash
                    FROM signatures
                    WHERE block_hash = ?
                    ORDER BY timestamp
                """, (block_hash,))
                
                signatures = []
                for row in cursor.fetchall():
                    signatures.append(SignatureRecord(
                        record_id=row[0],
                        signature_hash=row[1],
                        message_hash=row[2],
                        signature_data=row[3],
                        public_key=row[4],
                        signer_id=row[5],
                        timestamp=datetime.fromisoformat(row[6]),
                        block_hash=row[7]
                    ))
                
                return signatures
                
        except Exception as e:
            logger.error(f"Failed to get signatures by block: {e}")
            return []
    
    def get_signatures_by_signer(self, signer_id: str, limit: Optional[int] = None) -> List[SignatureRecord]:
        """
        Get signatures by signer.
        
        Args:
            signer_id: Signer identifier
            limit: Optional limit on number of signatures
            
        Returns:
            List of signature records
        """
        try:
            with self.lock:
                cursor = self.db.cursor()
                query = """
                    SELECT record_id, signature_hash, message_hash, signature_data,
                           public_key, signer_id, timestamp, block_hash
                    FROM signatures
                    WHERE signer_id = ?
                    ORDER BY timestamp DESC
                """
                params = [signer_id]
                
                if limit:
                    query += " LIMIT ?"
                    params.append(limit)
                
                cursor.execute(query, params)
                
                signatures = []
                for row in cursor.fetchall():
                    signatures.append(SignatureRecord(
                        record_id=row[0],
                        signature_hash=row[1],
                        message_hash=row[2],
                        signature_data=row[3],
                        public_key=row[4],
                        signer_id=row[5],
                        timestamp=datetime.fromisoformat(row[6]),
                        block_hash=row[7]
                    ))
                
                return signatures
                
        except Exception as e:
            logger.error(f"Failed to get signatures by signer: {e}")
            return []
    
    def verify_ledger_integrity(self) -> bool:
        """
        Verify ledger integrity using event log.
        
        Returns:
            True if ledger is intact
        """
        try:
            with self.lock:
                cursor = self.db.cursor()
                
                # Get all event log entries in order
                cursor.execute("""
                    SELECT entry_id, entry_type, data, previous_hash, entry_hash, timestamp
                    FROM event_log
                    ORDER BY timestamp
                """)
                
                entries = cursor.fetchall()
                
                # Verify chain integrity
                previous_hash = ""
                for entry in entries:
                    entry_id, entry_type, data, prev_hash, entry_hash, timestamp = entry
                    
                    # Verify previous hash link
                    if prev_hash != previous_hash:
                        logger.error(f"Event log chain broken at {entry_id}")
                        return False
                    
                    # Verify entry hash
                    expected_hash = self._compute_event_hash_from_data(
                        entry_id, entry_type, data, prev_hash, timestamp
                    )
                    
                    if entry_hash != expected_hash:
                        logger.error(f"Event hash mismatch at {entry_id}")
                        return False
                    
                    previous_hash = entry_hash
                
                logger.info("Ledger integrity verified successfully")
                return True
                
        except Exception as e:
            logger.error(f"Failed to verify ledger integrity: {e}")
            return False
    
    def get_ledger_statistics(self) -> Dict[str, Any]:
        """
        Get ledger statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                # Get database size
                cursor = self.db.cursor()
                cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
                db_size = cursor.fetchone()[0] if cursor.fetchone() else 0
                
                return {
                    'total_records': self.metrics.total_records,
                    'total_signatures': self.metrics.total_signatures,
                    'total_blocks': self.metrics.total_blocks,
                    'append_operations': self.metrics.append_operations,
                    'storage_size_bytes': db_size,
                    'db_path': self.db_path,
                    'wal_enabled': self.wal_enabled,
                    'sync_mode': self.sync_mode,
                    'page_size': self.page_size,
                    'cache_size': self.cache_size,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get ledger statistics: {e}")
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
            
            # Create signatures table (append-only)
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS signatures (
                    record_id TEXT PRIMARY KEY,
                    signature_hash TEXT UNIQUE NOT NULL,
                    message_hash TEXT NOT NULL,
                    signature_data BLOB NOT NULL,
                    public_key BLOB NOT NULL,
                    signer_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    block_hash TEXT NOT NULL
                )
            """)
            
            # Create event log table (append-only chain)
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS event_log (
                    entry_id TEXT PRIMARY KEY,
                    entry_type TEXT NOT NULL,
                    data TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    entry_hash TEXT UNIQUE NOT NULL,
                    timestamp TEXT NOT NULL
                )
            """)
            
            # Create indexes for efficient queries
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_signature_hash ON signatures(signature_hash)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_block_hash ON signatures(block_hash)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_signer_id ON signatures(signer_id)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON signatures(timestamp)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_event_timestamp ON event_log(timestamp)")
            
            self.db.commit()
            
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    def _append_signature_record(self, record: SignatureRecord) -> None:
        """Append signature record to database."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT INTO signatures (
                    record_id, signature_hash, message_hash, signature_data,
                    public_key, signer_id, timestamp, block_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.record_id,
                record.signature_hash,
                record.message_hash,
                record.signature_data,
                record.public_key,
                record.signer_id,
                record.timestamp.isoformat(),
                record.block_hash
            ))
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to append signature record: {e}")
            raise
    
    def _append_event_log_entry(self, entry: EventLogEntry) -> None:
        """Append event log entry."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT INTO event_log (
                    entry_id, entry_type, data, previous_hash, entry_hash, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                entry.entry_id,
                entry.entry_type,
                json.dumps(entry.data, separators=(',', ':')),
                entry.previous_hash,
                entry.entry_hash,
                entry.timestamp.isoformat()
            ))
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to append event log entry: {e}")
            raise
    
    def _get_last_event_hash(self) -> str:
        """Get hash of last event log entry."""
        try:
            cursor = self.db.cursor()
            cursor.execute("""
                SELECT entry_hash FROM event_log
                ORDER BY timestamp DESC
                LIMIT 1
            """)
            
            row = cursor.fetchone()
            return row[0] if row else ""
            
        except Exception as e:
            logger.error(f"Failed to get last event hash: {e}")
            return ""
    
    def _compute_signature_hash(
        self,
        message_hash: str,
        signature_data: bytes,
        public_key: bytes,
        signer_id: str
    ) -> str:
        """Compute hash of signature data."""
        try:
            signature_data = {
                'message_hash': message_hash,
                'signature': signature_data.hex(),
                'public_key': public_key.hex(),
                'signer_id': signer_id
            }
            
            signature_json = json.dumps(signature_data, sort_keys=True, separators=(',', ':'))
            return hashlib.sha256(signature_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute signature hash: {e}")
            raise
    
    def _compute_event_hash(self, entry: EventLogEntry) -> str:
        """Compute hash of event log entry."""
        try:
            return self._compute_event_hash_from_data(
                entry.entry_id,
                entry.entry_type,
                json.dumps(entry.data, separators=(',', ':')),
                entry.previous_hash,
                entry.timestamp.isoformat()
            )
            
        except Exception as e:
            logger.error(f"Failed to compute event hash: {e}")
            raise
    
    def _compute_event_hash_from_data(
        self,
        entry_id: str,
        entry_type: str,
        data: str,
        previous_hash: str,
        timestamp: str
    ) -> str:
        """Compute event hash from raw data."""
        try:
            event_data = {
                'entry_id': entry_id,
                'entry_type': entry_type,
                'data': data,
                'previous_hash': previous_hash,
                'timestamp': timestamp
            }
            
            event_json = json.dumps(event_data, sort_keys=True, separators=(',', ':'))
            return hashlib.sha256(event_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute event hash from data: {e}")
            raise


def create_append_only_signatures_engine(config: Optional[Dict[str, Any]] = None) -> AppendOnlySignaturesEngine:
    """
    Convenience function to create append-only signatures engine.
    
    Args:
        config: Configuration for signature persistence
        
    Returns:
        Initialized append-only signatures engine
    """
    return AppendOnlySignaturesEngine(config)


def append_signature(
    message_hash: str,
    signature_data: bytes,
    public_key: bytes,
    signer_id: str,
    block_hash: str,
    config: Optional[Dict[str, Any]] = None
) -> SignatureRecord:
    """
    Convenience function to append signature.
    
    Args:
        message_hash: Hash of signed message
        signature_data: Raw signature bytes
        public_key: Signer's public key
        signer_id: Signer identifier
        block_hash: Associated block hash
        config: Configuration for signature persistence
        
    Returns:
        Created signature record
    """
    engine = create_append_only_signatures_engine(config)
    return engine.append_signature(
        message_hash, signature_data, public_key, signer_id, block_hash
    )
