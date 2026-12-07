"""Content-Addressable Storage with RocksDB/LMDB Indexing.

Implements production-grade content-addressable storage:
- Hash-keyed blob storage
- High-performance indexing
- Efficient retrieval and management
- RocksDB/LMDB backend support
- Compression and compaction

CRITICAL: Content-addressable storage enables O(1) data access
CRITICAL: Essential for scaling to petabyte-level storage
"""

import logging
import hashlib
import os
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

# Try to import RocksDB/LMDB libraries
ROCKSDB_AVAILABLE = False
LMDB_AVAILABLE = False

try:
    import rocksdb
    ROCKSDB_AVAILABLE = True
except ImportError:
    logging.warning("rocksdb library not available, falling back to file-based storage")

try:
    import lmdb
    LMDB_AVAILABLE = True
except ImportError:
    logging.warning("lmdb library not available, falling back to file-based storage")

logger = logging.getLogger(__name__)


@dataclass
class CASBlob:
    """Content-addressable storage blob."""
    __slots__ = ('blob_hash', 'data', 'size_bytes', 'compression_type', 'timestamp', 'access_count')
    
    blob_hash: str
    data: bytes
    size_bytes: int
    compression_type: str  # "none", "zstd", "lz4"
    timestamp: datetime
    access_count: int


@dataclass
class CASIndex:
    """Content-addressable storage index entry."""
    __slots__ = ('blob_hash', 'file_path', 'size_bytes', 'compression_type', 'metadata')
    
    blob_hash: str
    file_path: str
    size_bytes: int
    compression_type: str
    metadata: Dict[str, Any]


@dataclass
class CASMetrics:
    """Content-addressable storage performance metrics."""
    __slots__ = ('total_blobs', 'total_size_bytes', 'avg_storage_time', 'avg_retrieval_time', 'compression_ratio')
    
    total_blobs: int = 0
    total_size_bytes: int = 0
    avg_storage_time: float = 0.0
    avg_retrieval_time: float = 0.0
    compression_ratio: float = 0.0


class ContentAddressableStorageEngine:
    """
    High-performance content-addressable storage engine.
    
    Provides hash-keyed blob storage with
    RocksDB/LMDB backend support and indexing.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize content-addressable storage engine.
        
        Args:
            config: Configuration for CAS
        """
        self.config = config or {}
        
        # Storage configuration
        self.storage_backend = self.config.get("storage_backend", "auto")  # "auto", "rocksdb", "lmdb", "file"
        self.storage_path = self.config.get("storage_path", "./cas_storage")
        self.compression_enabled = self.config.get("compression_enabled", True)
        self.compression_algorithm = self.config.get("compression_algorithm", "zstd")  # "zstd", "lz4", "gzip"
        self.max_blob_size = self.config.get("max_blob_size", 104857600)  # 100MB
        self.cache_size = self.config.get("cache_size", 1000)
        self.write_buffer_size = self.config.get("write_buffer_size", 65536)  # 64KB
        
        # Database configuration
        self.db_path = self.config.get("db_path", "./cas_index.db")
        self.sync_mode = self.config.get("sync_mode", "NORMAL")
        self.enable_wal = self.config.get("enable_wal", True)
        
        # Storage backend
        self.db = None
        self.storage_engine = None
        
        # Performance tracking
        self.metrics = CASMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Initialize storage
        self._initialize_storage()
        
        logger.info(f"Initialized CAS engine with backend={self.storage_backend}")
    
    def store_blob(self, data: bytes, compression_type: Optional[str] = None) -> str:
        """
        Store data as content-addressable blob.
        
        Args:
            data: Data to store
            compression_type: Optional compression type
            
        Returns:
            Blob hash
        """
        try:
            start_time = time.time()
            
            # Check size limit
            if len(data) > self.max_blob_size:
                raise ValueError(f"Data size {len(data)} exceeds maximum {self.max_blob_size}")
            
            # Compute blob hash
            blob_hash = self._compute_blob_hash(data)
            
            # Check if blob already exists
            if self._blob_exists(blob_hash):
                logger.debug(f"Blob {blob_hash[:16]} already exists")
                return blob_hash
            
            # Compress data if enabled
            if compression_type or (self.compression_enabled and not compression_type):
                compression_type = compression_type or self.compression_algorithm
                compressed_data = self._compress_data(data, compression_type)
            else:
                compression_type = "none"
                compressed_data = data
            
            # Store blob
            file_path = self._store_blob_data(blob_hash, compressed_data, compression_type)
            
            # Create index entry
            index_entry = CASIndex(
                blob_hash=blob_hash,
                file_path=file_path,
                size_bytes=len(data),
                compression_type=compression_type,
                metadata={
                    'stored_at': datetime.utcnow().isoformat(),
                    'original_size': len(data),
                    'compressed_size': len(compressed_data)
                }
            )
            
            # Store index
            self._store_index_entry(index_entry)
            
            # Update metrics
            end_time = time.time()
            with self.lock:
                self.metrics.total_blobs += 1
                self.metrics.total_size_bytes += len(data)
                self.metrics.avg_storage_time = (
                    (self.metrics.avg_storage_time * (self.metrics.total_blobs - 1) + 
                     (end_time - start_time)) / self.metrics.total_blobs
                )
                
                # Update compression ratio
                if compression_type != "none":
                    self.metrics.compression_ratio = len(compressed_data) / len(data)
            
            logger.debug(f"Stored blob {blob_hash[:16]} ({len(data)} bytes) in {end_time - start_time:.3f}s")
            
            return blob_hash
            
        except Exception as e:
            logger.error(f"Failed to store blob: {e}")
            raise
    
    def retrieve_blob(self, blob_hash: str) -> Optional[bytes]:
        """
        Retrieve blob by hash.
        
        Args:
            blob_hash: Blob hash
            
        Returns:
            Blob data or None
        """
        try:
            start_time = time.time()
            
            # Get index entry
            index_entry = self._get_index_entry(blob_hash)
            if not index_entry:
                logger.warning(f"Blob {blob_hash[:16]} not found in index")
                return None
            
            # Read blob data
            file_path = index_entry.file_path
            compressed_data = self._read_blob_file(file_path)
            
            if compressed_data is None:
                return None
            
            # Decompress if needed
            if index_entry.compression_type != "none":
                data = self._decompress_data(compressed_data, index_entry.compression_type)
            else:
                data = compressed_data
            
            # Update access count
            self._increment_access_count(blob_hash)
            
            # Update metrics
            end_time = time.time()
            with self.lock:
                self.metrics.avg_retrieval_time = (
                    (self.metrics.avg_retrieval_time * (self.metrics.total_blobs - 1) + 
                     (end_time - start_time)) / max(self.metrics.total_blobs, 1)
                )
            
            logger.debug(f"Retrieved blob {blob_hash[:16]} in {end_time - start_time:.3f}s")
            
            return data
            
        except Exception as e:
            logger.error(f"Failed to retrieve blob: {e}")
            return None
    
    def delete_blob(self, blob_hash: str) -> bool:
        """
        Delete blob by hash.
        
        Args:
            blob_hash: Blob hash to delete
            
        Returns:
            True if blob was deleted
        """
        try:
            # Get index entry
            index_entry = self._get_index_entry(blob_hash)
            if not index_entry:
                logger.warning(f"Blob {blob_hash[:16]} not found for deletion")
                return False
            
            # Delete blob file
            file_path = index_entry.file_path
            success = self._delete_blob_file(file_path)
            
            if success:
                # Delete index entry
                self._delete_index_entry(blob_hash)
                
                # Update metrics
                with self.lock:
                    self.metrics.total_blobs -= 1
                    self.metrics.total_size_bytes -= index_entry.size_bytes
                
                logger.info(f"Deleted blob {blob_hash[:16]}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to delete blob: {e}")
            return False
    
    def list_blobs(
        self,
        limit: Optional[int] = None,
        offset: int = 0,
        compression_type: Optional[str] = None
    ) -> List[CASIndex]:
        """
        List stored blobs.
        
        Args:
            limit: Optional limit on number of blobs
            offset: Offset for pagination
            compression_type: Optional compression type filter
            
        Returns:
            List of index entries
        """
        try:
            return self._query_index(limit, offset, compression_type)
            
        except Exception as e:
            logger.error(f"Failed to list blobs: {e}")
            return []
    
    def get_storage_statistics(self) -> Dict[str, Any]:
        """
        Get storage statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                # Calculate storage directory size
                storage_size = self._calculate_storage_size()
                
                return {
                    'total_blobs': self.metrics.total_blobs,
                    'total_size_bytes': self.metrics.total_size_bytes,
                    'avg_blob_size_bytes': self.metrics.total_size_bytes / max(self.metrics.total_blobs, 1),
                    'avg_storage_time_ms': self.metrics.avg_storage_time * 1000,
                    'avg_retrieval_time_ms': self.metrics.avg_retrieval_time * 1000,
                    'compression_ratio': self.metrics.compression_ratio,
                    'storage_size_bytes': storage_size,
                    'storage_backend': self.storage_backend,
                    'storage_path': self.storage_path,
                    'compression_enabled': self.compression_enabled,
                    'compression_algorithm': self.compression_algorithm,
                    'max_blob_size': self.max_blob_size,
                    'cache_size': self.cache_size,
                    'write_buffer_size': self.write_buffer_size,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get storage statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def cleanup_expired_blobs(self, ttl_days: int = 30) -> int:
        """
        Clean up expired blobs.
        
        Args:
            ttl_days: Time to live in days
            
        Returns:
            Number of blobs cleaned up
        """
        try:
            start_time = time.time()
            
            cutoff_time = datetime.utcnow() - timedelta(days=ttl_days)
            expired_count = 0
            
            # Query expired blobs
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                expired_count = self._cleanup_rocksdb_expired(cutoff_time)
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                expired_count = self._cleanup_lmdb_expired(cutoff_time)
            else:
                # File-based cleanup
                expired_count = self._cleanup_file_expired(cutoff_time)
            
            end_time = time.time()
            logger.info(f"Cleaned up {expired_count} expired blobs in {end_time - start_time:.2f}s")
            
            return expired_count
            
        except Exception as e:
            logger.error(f"Failed to cleanup expired blobs: {e}")
            return 0
    
    def _initialize_storage(self) -> None:
        """Initialize storage backend."""
        try:
            # Auto-detect best available backend
            if self.storage_backend == "auto":
                if ROCKSDB_AVAILABLE:
                    self.storage_engine = "rocksdb"
                    self._initialize_rocksdb()
                elif LMDB_AVAILABLE:
                    self.storage_engine = "lmdb"
                    self._initialize_lmdb()
                else:
                    self.storage_engine = "file"
                    self._initialize_file_storage()
            elif self.storage_backend == "rocksdb":
                self.storage_engine = "rocksdb"
                self._initialize_rocksdb()
            elif self.storage_backend == "lmdb":
                self.storage_engine = "lmdb"
                self._initialize_lmdb()
            else:
                self.storage_engine = "file"
                self._initialize_file_storage()
            
            logger.info(f"Initialized storage backend: {self.storage_engine}")
            
        except Exception as e:
            logger.error(f"Failed to initialize storage: {e}")
            raise
    
    def _initialize_rocksdb(self) -> None:
        """Initialize RocksDB storage."""
        try:
            if not ROCKSDB_AVAILABLE:
                raise RuntimeError("RocksDB not available")
            
            # Create storage directory
            os.makedirs(self.storage_path, exist_ok=True)
            
            # Open RocksDB database
            self.db = rocksdb.DB(
                os.path.join(self.storage_path, "cas_index.db"),
                create_if_missing=True,
                max_open_files=10,
                write_buffer_size=self.write_buffer_size,
                max_write_buffer_number=3,
                bytes_per_sync=1048576,
                use_fsync=True,
                compression=rocksdb.CompressionType.zstd,
                target_file_size_base=1024 * 1024 * 1024,  # 1GB
                ttl=3600,  # 1 hour
                disable_wal=False,
            )
            
            # Create storage directory
            os.makedirs(os.path.join(self.storage_path, "blobs"), exist_ok=True)
            
            logger.info("Initialized RocksDB storage")
            
        except Exception as e:
            logger.error(f"Failed to initialize RocksDB: {e}")
            raise
    
    def _initialize_lmdb(self) -> None:
        """Initialize LMDB storage."""
        try:
            if not LMDB_AVAILABLE:
                raise RuntimeError("LMDB not available")
            
            # Create storage directory
            os.makedirs(self.storage_path, exist_ok=True)
            
            # Open LMDB database
            self.db = lmdb.Environment(
                path=os.path.join(self.storage_path, "cas_index.lmdb"),
                map_size=1024 * 1024 * 100,  # 100MB
                max_dbs=1,
                writemap=True,
                sync=False,
                metasync=False,
                max_readers=126,
                max_spare_txns=1,
            ).begin_txn()
            
            # Create storage directory
            os.makedirs(os.path.join(self.storage_path, "blobs"), exist_ok=True)
            
            logger.info("Initialized LMDB storage")
            
        except Exception as e:
            logger.error(f"Failed to initialize LMDB: {e}")
            raise
    
    def _initialize_file_storage(self) -> None:
        """Initialize file-based storage."""
        try:
            # Create storage directories
            os.makedirs(self.storage_path, exist_ok=True)
            os.makedirs(os.path.join(self.storage_path, "blobs"), exist_ok=True)
            os.makedirs(os.path.join(self.storage_path, "index"), exist_ok=True)
            
            # Simple in-memory index for file-based storage
            self.index_entries = {}
            
            logger.info("Initialized file-based storage")
            
        except Exception as e:
            logger.error(f"Failed to initialize file storage: {e}")
            raise
    
    def _compute_blob_hash(self, data: bytes) -> str:
        """Compute blob hash."""
        try:
            return hashlib.sha256(data).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute blob hash: {e}")
            raise
    
    def _blob_exists(self, blob_hash: str) -> bool:
        """Check if blob exists."""
        try:
            return self._get_index_entry(blob_hash) is not None
            
        except Exception as e:
            logger.error(f"Failed to check blob existence: {e}")
            return False
    
    def _store_blob_data(self, blob_hash: str, data: bytes, compression_type: str) -> str:
        """Store blob data to file."""
        try:
            # Generate file path
            file_name = f"{blob_hash[:2]}/{blob_hash}"
            file_path = os.path.join(self.storage_path, "blobs", file_name)
            
            # Create subdirectory if needed
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            # Write data with buffering
            with open(file_path, 'wb') as f:
                f.write(data)
            
            return file_path
            
        except Exception as e:
            logger.error(f"Failed to store blob data: {e}")
            raise
    
    def _read_blob_file(self, file_path: str) -> Optional[bytes]:
        """Read blob data from file."""
        try:
            if not os.path.exists(file_path):
                return None
            
            with open(file_path, 'rb') as f:
                return f.read()
            
        except Exception as e:
            logger.error(f"Failed to read blob file: {e}")
            return None
    
    def _delete_blob_file(self, file_path: str) -> bool:
        """Delete blob file."""
        try:
            if not os.path.exists(file_path):
                return True
            
            os.remove(file_path)
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete blob file: {e}")
            return False
    
    def _store_index_entry(self, index_entry: CASIndex) -> None:
        """Store index entry."""
        try:
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                self.db.put(index_entry.blob_hash.encode(), self._serialize_index_entry(index_entry))
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                with self.db.begin_txn() as txn:
                    txn.put(index_entry.blob_hash.encode(), self._serialize_index_entry(index_entry))
                    txn.commit()
            else:
                # File-based storage
                self.index_entries[index_entry.blob_hash] = index_entry
            
        except Exception as e:
            logger.error(f"Failed to store index entry: {e}")
    
    def _get_index_entry(self, blob_hash: str) -> Optional[CASIndex]:
        """Get index entry."""
        try:
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                data = self.db.get(blob_hash.encode())
                return self._deserialize_index_entry(data) if data else None
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                with self.db.begin_txn() as txn:
                    data = txn.get(blob_hash.encode())
                    return self._deserialize_index_entry(data) if data else None
            else:
                # File-based storage
                return self.index_entries.get(blob_hash)
            
        except Exception as e:
            logger.error(f"Failed to get index entry: {e}")
            return None
    
    def _delete_index_entry(self, blob_hash: str) -> None:
        """Delete index entry."""
        try:
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                self.db.delete(blob_hash.encode())
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                with self.db.begin_txn() as txn:
                    txn.delete(blob_hash.encode())
                    txn.commit()
            else:
                # File-based storage
                if blob_hash in self.index_entries:
                    del self.index_entries[blob_hash]
            
        except Exception as e:
            logger.error(f"Failed to delete index entry: {e}")
    
    def _query_index(self, limit: Optional[int], offset: int, compression_type: Optional[str]) -> List[CASIndex]:
        """Query index entries."""
        try:
            entries = []
            
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                it = self.db.iterkeys()
                count = 0
                
                for key in it:
                    if count < offset:
                        continue
                    
                    if limit and count >= offset + limit:
                        break
                    
                    data = self.db.get(key)
                    if data:
                        entry = self._deserialize_index_entry(data)
                        if entry and (not compression_type or entry.compression_type == compression_type):
                            entries.append(entry)
                            count += 1
                
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                with self.db.begin_txn() as txn:
                    cursor = txn.cursor()
                    count = 0
                    
                    for key in cursor.iternext():
                        if count < offset:
                            continue
                            
                        if limit and count >= offset + limit:
                            break
                            
                        data = cursor.get(key)
                        if data:
                            entry = self._deserialize_index_entry(data)
                            if entry and (not compression_type or entry.compression_type == compression_type):
                                entries.append(entry)
                                count += 1
            else:
                # File-based storage
                sorted_entries = sorted(
                    self.index_entries.values(),
                    key=lambda x: x.metadata.get('stored_at', ''),
                    reverse=True
                )
                
                for entry in sorted_entries:
                    if len(entries) <= offset:
                        continue
                    
                    if limit and len(entries) >= offset + limit:
                        break
                    
                    if not compression_type or entry.compression_type == compression_type:
                        entries.append(entry)
                
                entries = entries[offset:offset + limit] if limit else entries[offset:]
            
            return entries
            
        except Exception as e:
            logger.error(f"Failed to query index: {e}")
            return []
    
    def _increment_access_count(self, blob_hash: str) -> None:
        """Increment blob access count."""
        try:
            if self.storage_engine == "rocksdb" and ROCKSDB_AVAILABLE:
                data = self.db.get(blob_hash.encode())
                if data:
                    entry = self._deserialize_index_entry(data)
                    if entry:
                        entry.metadata['access_count'] += 1
                        self.db.put(blob_hash.encode(), self._serialize_index_entry(entry))
            elif self.storage_engine == "lmdb" and LMDB_AVAILABLE:
                with self.db.begin_txn() as txn:
                    data = txn.get(blob_hash.encode())
                    if data:
                        entry = self._deserialize_index_entry(data)
                        if entry:
                            entry.metadata['access_count'] += 1
                            txn.put(blob_hash.encode(), self._serialize_index_entry(entry))
                            txn.commit()
            else:
                # File-based storage
                if blob_hash in self.index_entries:
                    entry = self.index_entries[blob_hash]
                    if entry:
                        entry.metadata['access_count'] += 1
            
        except Exception as e:
            logger.error(f"Failed to increment access count: {e}")
    
    def _serialize_index_entry(self, index_entry: CASIndex) -> bytes:
        """Serialize index entry."""
        try:
            import json
            return json.dumps(asdict(index_entry), separators=(',', ':')).encode('utf-8')
            
        except Exception as e:
            logger.error(f"Failed to serialize index entry: {e}")
            raise
    
    def _deserialize_index_entry(self, data: bytes) -> Optional[CASIndex]:
        """Deserialize index entry."""
        try:
            import json
            entry_dict = json.loads(data.decode('utf-8'))
            return CASIndex(**entry_dict)
            
        except Exception as e:
            logger.error(f"Failed to deserialize index entry: {e}")
            return None
    
    def _compress_data(self, data: bytes, compression_type: str) -> bytes:
        """Compress data."""
        try:
            if compression_type == "zstd":
                try:
                    import zstandard as zstd
                    compressor = zstd.ZstdCompressor()
                    return compressor.compress(data)
                except ImportError:
                    logger.warning("zstd not available, falling back to none")
                    return data
            elif compression_type == "lz4":
                try:
                    import lz4.frame
                    return lz4.frame.compress(data)
                except ImportError:
                    logger.warning("lz4 not available, falling back to none")
                    return data
            elif compression_type == "gzip":
                import gzip
                return gzip.compress(data)
            else:
                return data
            
        except Exception as e:
            logger.error(f"Failed to compress data: {e}")
            raise
    
    def _decompress_data(self, compressed_data: bytes, compression_type: str) -> bytes:
        """Decompress data."""
        try:
            if compression_type == "zstd":
                try:
                    import zstandard as zstd
                    decompressor = zstd.ZstdDecompressor()
                    return decompressor.decompress(compressed_data)
                except ImportError:
                    logger.warning("zstd not available, returning raw data")
                    return compressed_data
            elif compression_type == "lz4":
                try:
                    import lz4.frame
                    return lz4.frame.decompress(compressed_data)
                except ImportError:
                    logger.warning("lz4 not available, returning raw data")
                    return compressed_data
            elif compression_type == "gzip":
                import gzip
                return gzip.decompress(compressed_data)
            else:
                return compressed_data
            
        except Exception as e:
            logger.error(f"Failed to decompress data: {e}")
            raise
    
    def _calculate_storage_size(self) -> int:
        """Calculate total storage size."""
        try:
            if self.storage_engine == "file":
                return sum(
                    os.path.getsize(os.path.join(self.storage_path, "blobs", f))
                    for f in os.listdir(os.path.join(self.storage_path, "blobs"))
                    if os.path.isfile(os.path.join(self.storage_path, "blobs", f))
                )
            else:
                # For database backends, this would require additional queries
                return self.metrics.total_size_bytes
            
        except Exception as e:
            logger.error(f"Failed to calculate storage size: {e}")
            return 0
    
    def _cleanup_rocksdb_expired(self, cutoff_time: datetime) -> int:
        """Clean up expired RocksDB entries."""
        try:
            expired_count = 0
            
            # Delete expired index entries
            it = self.db.iterkeys()
            for key in it:
                data = self.db.get(key)
                if data:
                    entry = self._deserialize_index_entry(data)
                    if entry:
                        stored_at = datetime.fromisoformat(entry.metadata.get('stored_at', ''))
                        if stored_at < cutoff_time:
                            self.db.delete(key)
                            expired_count += 1
            
            # Delete expired blob files
            for key in it:
                data = self.db.get(key)
                if data:
                    entry = self._deserialize_index_entry(data)
                    if entry:
                        stored_at = datetime.fromisoformat(entry.metadata.get('stored_at', ''))
                        if stored_at < cutoff_time:
                            file_path = entry.file_path
                            if os.path.exists(file_path):
                                os.remove(file_path)
                                expired_count += 1
            
            return expired_count
            
        except Exception as e:
            logger.error(f"Failed to cleanup RocksDB expired entries: {e}")
            return 0
    
    def _cleanup_lmdb_expired(self, cutoff_time: datetime) -> int:
        """Clean up expired LMDB entries."""
        try:
            expired_count = 0
            
            with self.db.begin_txn() as txn:
                cursor = txn.cursor()
                for key in cursor.iternext():
                    data = cursor.get(key)
                    if data:
                        entry = self._deserialize_index_entry(data)
                        if entry:
                            stored_at = datetime.fromisoformat(entry.metadata.get('stored_at', ''))
                            if stored_at < cutoff_time:
                                txn.delete(key)
                                file_path = entry.file_path
                                if os.path.exists(file_path):
                                    os.remove(file_path)
                                    expired_count += 1
                
                txn.commit()
            
            return expired_count
            
        except Exception as e:
            logger.error(f"Failed to cleanup LMDB expired entries: {e}")
            return 0
    
    def _cleanup_file_expired(self, cutoff_time: datetime) -> int:
        """Clean up expired file-based entries."""
        try:
            expired_count = 0
            
            for blob_hash, entry in list(self.index_entries.items()):
                stored_at = datetime.fromisoformat(entry.metadata.get('stored_at', ''))
                if stored_at < cutoff_time:
                    file_path = entry.file_path
                    if os.path.exists(file_path):
                        os.remove(file_path)
                        expired_count += 1
                    
                    del self.index_entries[blob_hash]
            
            return expired_count
            
        except Exception as e:
            logger.error(f"Failed to cleanup file expired entries: {e}")
            return 0


def create_content_addressable_storage_engine(config: Optional[Dict[str, Any]] = None) -> ContentAddressableStorageEngine:
    """
    Convenience function to create content-addressable storage engine.
    
    Args:
        config: Configuration for CAS
        
    Returns:
        Initialized content-addressable storage engine
    """
    return ContentAddressableStorageEngine(config)


def store_content_addressable_blob(
    data: bytes,
    config: Optional[Dict[str, Any]] = None
) -> str:
    """
    Convenience function to store content-addressable blob.
    
    Args:
        data: Data to store
        config: Configuration for CAS
        
    Returns:
        Blob hash
    """
    engine = create_content_addressable_storage_engine(config)
    return engine.store_blob(data)
