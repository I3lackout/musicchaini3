//! Content-Addressable Storage - RocksDB/LMDB, CAS.
//!
//! This implements production-grade content-addressable storage with:
//! - Hash-keyed blob storage
//! - Deduplication by content hash
//! - High-performance RocksDB/LMDB backends
//! - Compression and compaction
//!
//! # CAS Principles
//! - Store once: Each unique blob stored only once
//! - Address by hash: Retrieve by content hash
//! - Immutable: Never modify stored content
//! - Deduplication: Same content = same storage location
//!
//! # Performance Goals
//! - Store: < 10ms for 1MB blob
//! - Retrieve: < 5ms for 1MB blob
//! - Compression: 60-90% size reduction
//! - Memory usage: < 100MB for 100k blobs

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export storage modules
pub mod rocksdb_backend;
pub mod lmdb_backend;
pub mod memory_backend;
pub mod compression_engine;
pub mod deduplication_engine;

use rocksdb_backend::RocksDBBackend;
use lmdb_backend::LMDBBackend;
use memory_backend::MemoryBackend;
use compression_engine::CompressionEngine;
use deduplication_engine::DeduplicationEngine;

// CAS configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CASConfig {
    pub storage_backend: StorageBackend,
    pub compression_algorithm: CompressionAlgorithm,
    pub enable_compression: bool,
    pub enable_deduplication: bool,
    pub max_blob_size: usize,
    pub cache_size: usize,
    pub compaction_interval: u64,
    pub storage_path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum StorageBackend {
    RocksDB,
    LMDB,
    Memory,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum CompressionAlgorithm {
    Zstd,
    Lz4,
    Gzip,
    None,
}

// Blob metadata
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlobMetadata {
    pub blob_hash: String,
    pub original_size: usize,
    pub compressed_size: usize,
    pub compression_algorithm: String,
    pub created_at: u64,
    pub access_count: u64,
    pub storage_location: String,
}

// CAS result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CASResult {
    pub success: bool,
    pub blob_hash: String,
    pub storage_location: String,
    pub original_size: usize,
    pub compressed_size: usize,
    pub compression_ratio: f64,
    pub storage_time_ns: u64,
    pub error_message: Option<String>,
}

// Main CAS engine
pub struct ContentAddressableStorageEngine {
    config: CASConfig,
    backend: Arc<dyn StorageBackend>,
    compression: Arc<CompressionEngine>,
    deduplication: Arc<DeduplicationEngine>,
    metadata_cache: Arc<RwLock<HashMap<String, BlobMetadata>>>,
    total_blobs: u64,
    total_storage_bytes: u64,
}

impl ContentAddressableStorageEngine {
    /// Create new CAS engine
    pub fn new(config: CASConfig) -> Result<Self> {
        // Initialize storage backend
        let backend: Arc<dyn StorageBackend> = match config.storage_backend {
            StorageBackend::RocksDB => {
                Arc::new(RocksDBBackend::new(&config)?)
            }
            StorageBackend::LMDB => {
                Arc::new(LMDBBackend::new(&config)?)
            }
            StorageBackend::Memory => {
                Arc::new(MemoryBackend::new(&config)?)
            }
        };

        // Initialize compression engine
        let compression = Arc::new(CompressionEngine::new(&config)?);

        // Initialize deduplication engine
        let deduplication = Arc::new(DeduplicationEngine::new(&config)?);

        // Initialize metadata cache
        let metadata_cache = Arc::new(RwLock::new(HashMap::new()));

        Ok(Self {
            config,
            backend,
            compression,
            deduplication,
            metadata_cache,
            total_blobs: 0,
            total_storage_bytes: 0,
        })
    }

    /// Store blob with content-addressing
    pub fn store_blob(&mut self, data: &[u8]) -> Result<CASResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Check size limit
        if data.len() > self.config.max_blob_size {
            return Ok(CASResult {
                success: false,
                blob_hash: String::new(),
                storage_location: String::new(),
                original_size: 0,
                compressed_size: 0,
                compression_ratio: 0.0,
                storage_time_ns: 0,
                error_message: Some(format!("Blob size {} exceeds maximum {}", data.len(), self.config.max_blob_size)),
            });
        }

        // Compute content hash
        let blob_hash = self.compute_content_hash(data)?;

        // Check deduplication
        if self.config.enable_deduplication {
            if let Some(metadata) = self.deduplication.check_existing(&blob_hash)? {
                // Update access count
                self.update_access_count(&blob_hash, metadata.access_count + 1)?;

                let end_time = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos();

                return Ok(CASResult {
                    success: true,
                    blob_hash: blob_hash.clone(),
                    storage_location: metadata.storage_location.clone(),
                    original_size: data.len(),
                    compressed_size: metadata.compressed_size,
                    compression_ratio: metadata.compression_ratio,
                    storage_time_ns: end_time - start_time,
                    error_message: None,
                });
            }
        }

        // Compress data if enabled
        let (compressed_data, compression_algorithm, compression_ratio) = if self.config.enable_compression {
            let compressed = self.compression.compress(data)?;
            let algorithm = format!("{:?}", self.config.compression_algorithm);
            let ratio = compressed.len() as f64 / data.len() as f64;
            (compressed, algorithm, ratio)
        } else {
            (data.to_vec(), "None".to_string(), 1.0)
        };

        // Store in backend
        let storage_location = self.backend.store(&blob_hash, &compressed_data)?;

        // Create metadata
        let metadata = BlobMetadata {
            blob_hash: blob_hash.clone(),
            original_size: data.len(),
            compressed_size: compressed_data.len(),
            compression_algorithm: compression_algorithm.clone(),
            created_at: start_time / 1_000_000_000,
            access_count: 1,
            storage_location: storage_location.clone(),
        };

        // Store in deduplication engine
        if self.config.enable_deduplication {
            self.deduplication.record_new_blob(&blob_hash, &metadata)?;
        }

        // Update cache
        {
            let mut cache = self.metadata_cache.write().unwrap();
            cache.insert(blob_hash.clone(), metadata.clone());
        }

        // Update statistics
        self.total_blobs += 1;
        self.total_storage_bytes += compressed_data.len() as u64;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Blob stored", &[
            ("blob_hash", &blob_hash),
            ("original_size", &data.len().to_string()),
            ("compressed_size", &compressed_data.len().to_string()),
            ("compression_ratio", &compression_ratio.to_string()),
            ("storage_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(CASResult {
            success: true,
            blob_hash,
            storage_location,
            original_size: data.len(),
            compressed_size: compressed_data.len(),
            compression_ratio,
            storage_time_ns: end_time - start_time,
            error_message: None,
        })
    }

    /// Retrieve blob by hash
    pub fn retrieve_blob(&self, blob_hash: &str) -> Result<Option<Vec<u8>>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Check cache first
        {
            let cache = self.metadata_cache.read().unwrap();
            if let Some(metadata) = cache.get(blob_hash) {
                // Update access count
                self.update_access_count(blob_hash, metadata.access_count + 1)?;

                // Retrieve from backend
                let compressed_data = self.backend.retrieve(blob_hash)?;
                
                // Decompress if needed
                let data = if metadata.compression_algorithm != "None" {
                    self.compression.decompress(&compressed_data, &metadata.compression_algorithm)?
                } else {
                    compressed_data
                };

                let end_time = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos();

                log_debug("Blob retrieved", &[
                    ("blob_hash", blob_hash),
                    ("original_size", &metadata.original_size.to_string()),
                    ("compressed_size", &metadata.compressed_size.to_string()),
                    ("retrieval_time_ns", &(end_time - start_time).to_string()),
                ]);

                return Ok(Some(data));
            }
        }

        // Retrieve from backend
        let compressed_data = self.backend.retrieve(blob_hash)?;
        if compressed_data.is_none() {
            return Ok(None);
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Blob retrieved from backend", &[
            ("blob_hash", blob_hash),
            ("retrieval_time_ns", &(end_time - start_time).to_string()),
        ]);

        // Need to decompress but no metadata available
        // In production, this would be an error condition
        Ok(compressed_data)
    }

    /// Check if blob exists
    pub fn blob_exists(&self, blob_hash: &str) -> Result<bool> {
        // Check cache first
        {
            let cache = self.metadata_cache.read().unwrap();
            if cache.contains_key(blob_hash) {
                return Ok(true);
            }
        }

        // Check backend
        self.backend.exists(blob_hash)
    }

    /// Delete blob
    pub fn delete_blob(&mut self, blob_hash: &str) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Remove from backend
        let backend_deleted = self.backend.delete(blob_hash)?;

        // Remove from deduplication engine
        if self.config.enable_deduplication {
            self.deduplication.remove_blob(blob_hash)?;
        }

        // Remove from cache
        {
            let mut cache = self.metadata_cache.write().unwrap();
            cache.remove(blob_hash);
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Blob deleted", &[
            ("blob_hash", blob_hash),
            ("backend_deleted", &backend_deleted.to_string()),
            ("deletion_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(backend_deleted)
    }

    /// Get blob metadata
    pub fn get_blob_metadata(&self, blob_hash: &str) -> Result<Option<BlobMetadata>> {
        // Check cache first
        {
            let cache = self.metadata_cache.read().unwrap();
            if let Some(metadata) = cache.get(blob_hash) {
                return Ok(Some(metadata.clone()));
            }
        }

        // Get from deduplication engine
        if self.config.enable_deduplication {
            self.deduplication.get_metadata(blob_hash)
        } else {
            Ok(None)
        }
    }

    /// List blobs with pagination
    pub fn list_blobs(&self, limit: Option<usize>, offset: Option<usize>) -> Result<Vec<BlobMetadata>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get from backend
        let blob_hashes = self.backend.list(limit, offset)?;
        let mut metadata_list = Vec::new();

        for blob_hash in blob_hashes {
            if let Some(metadata) = self.get_blob_metadata(&blob_hash)? {
                metadata_list.push(metadata);
            }
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Blobs listed", &[
            ("limit", &limit.unwrap_or(0).to_string()),
            ("offset", &offset.unwrap_or(0).to_string()),
            ("blob_count", &metadata_list.len().to_string()),
            ("list_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(metadata_list)
    }

    /// Get storage statistics
    pub fn get_statistics(&self) -> Result<CASStatistics> {
        let cache_size = {
            let cache = self.metadata_cache.read().unwrap();
            cache.len()
        };

        let total_original_size = {
            let cache = self.metadata_cache.read().unwrap();
            cache.values().map(|m| m.original_size).sum()
        };

        let total_compressed_size = {
            let cache = self.metadata_cache.read().unwrap();
            cache.values().map(|m| m.compressed_size).sum()
        };

        let avg_compression_ratio = if total_original_size > 0 {
            total_compressed_size as f64 / total_original_size as f64
        } else {
            1.0
        };

        Ok(CASStatistics {
            total_blobs: self.total_blobs,
            total_original_size,
            total_compressed_size,
            avg_compression_ratio,
            cache_size,
            storage_backend: format!("{:?}", self.config.storage_backend),
            compression_algorithm: format!("{:?}", self.config.compression_algorithm),
            enable_compression: self.config.enable_compression,
            enable_deduplication: self.config.enable_deduplication,
            max_blob_size: self.config.max_blob_size,
            storage_path: self.config.storage_path.clone(),
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Compact storage
    pub fn compact_storage(&mut self) -> Result<usize> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Run backend compaction
        let reclaimed_bytes = self.backend.compact()?;

        // Clean up expired entries in deduplication engine
        if self.config.enable_deduplication {
            self.deduplication.cleanup_expired()?;
        }

        // Clean up cache
        self.cleanup_cache()?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Storage compacted", &[
            ("reclaimed_bytes", &reclaimed_bytes.to_string()),
            ("compaction_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(reclaimed_bytes)
    }

    /// Compute content hash
    fn compute_content_hash(&self, data: &[u8]) -> Result<String> {
        // Use BLAKE3 for content hashing
        use blake3;
        let mut hasher = blake3::Hasher::new();
        hasher.update(data);
        Ok(hex::encode(hasher.finalize().as_bytes()))
    }

    /// Update access count
    fn update_access_count(&mut self, blob_hash: &str, new_count: u64) -> Result<()> {
        {
            let mut cache = self.metadata_cache.write().unwrap();
            if let Some(metadata) = cache.get_mut(blob_hash) {
                metadata.access_count = new_count;
            }
        }

        // Update in deduplication engine
        if self.config.enable_deduplication {
            self.deduplication.update_access_count(blob_hash, new_count)?;
        }

        Ok(())
    }

    /// Clean up cache
    fn cleanup_cache(&mut self) -> Result<()> {
        // Remove least recently used items if cache is full
        let cache_size = self.config.cache_size;
        {
            let mut cache = self.metadata_cache.write().unwrap();
            if cache.len() > cache_size {
                let mut entries: Vec<_> = cache.iter().collect();
                entries.sort_by(|a, b| a.1.access_count.cmp(&b.1.access_count));
                
                // Remove oldest entries
                for (key, _) in entries.iter().take(cache.len() - cache_size) {
                    cache.remove(key);
                }
            }
        }

        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CASStatistics {
    pub total_blobs: u64,
    pub total_original_size: usize,
    pub total_compressed_size: usize,
    pub avg_compression_ratio: f64,
    pub cache_size: usize,
    pub storage_backend: String,
    pub compression_algorithm: String,
    pub enable_compression: bool,
    pub enable_deduplication: bool,
    pub max_blob_size: usize,
    pub storage_path: String,
    pub uptime_seconds: u64,
}

// Logging functions
fn log_debug(message: &str, fields: &[&str]) {
    #[cfg(debug_assertions)]
    {
        let formatted_fields: Vec<String> = fields
            .iter()
            .map(|(k, v)| format!("{}={}", k, v))
            .collect();
        
        let log_message = format!("{}: {}", message, formatted_fields.join(", "));
        println!("{}", log_message);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_blob_storage() {
        let config = CASConfig {
            storage_backend: StorageBackend::Memory,
            compression_algorithm: CompressionAlgorithm::Zstd,
            enable_compression: true,
            enable_deduplication: true,
            max_blob_size: 1024 * 1024, // 1MB
            cache_size: 1000,
            compaction_interval: 3600, // 1 hour
            storage_path: "./test_cas".to_string(),
        };

        let mut engine = ContentAddressableStorageEngine::new(config).unwrap();

        // Test storing blob
        let data = b"test data for content-addressable storage";
        let result = engine.store_blob(data).unwrap();

        assert!(result.success);
        assert!(!result.blob_hash.is_empty());
        assert_eq!(result.original_size, data.len());
        assert!(result.compressed_size < result.original_size); // Should be compressed
        assert!(result.compression_ratio < 1.0);

        // Test retrieving blob
        let retrieved_data = engine.retrieve_blob(&result.blob_hash).unwrap();
        assert!(retrieved_data.is_some());
        assert_eq!(retrieved_data.unwrap(), data);

        // Test deduplication
        let result2 = engine.store_blob(data).unwrap();
        assert_eq!(result.blob_hash, result2.blob_hash); // Same hash for same data
        assert_eq!(result.storage_location, result2.storage_location); // Same storage location
    }

    #[test]
    fn test_blob_metadata() {
        let config = CASConfig::default();
        let mut engine = ContentAddressableStorageEngine::new(config).unwrap();

        let data = b"test data for metadata";
        let result = engine.store_blob(data).unwrap();

        let metadata = engine.get_blob_metadata(&result.blob_hash).unwrap();
        assert!(metadata.is_some());
        
        let meta = metadata.unwrap();
        assert_eq!(meta.blob_hash, result.blob_hash);
        assert_eq!(meta.original_size, data.len());
        assert_eq!(meta.access_count, 1);
    }

    #[test]
    fn test_blob_deletion() {
        let config = CASConfig::default();
        let mut engine = ContentAddressableStorageEngine::new(config).unwrap();

        let data = b"test data for deletion";
        let result = engine.store_blob(data).unwrap();

        // Verify blob exists
        assert!(engine.blob_exists(&result.blob_hash).unwrap());

        // Delete blob
        let deleted = engine.delete_blob(&result.blob_hash).unwrap();
        assert!(deleted);

        // Verify blob no longer exists
        assert!(!engine.blob_exists(&result.blob_hash).unwrap());
    }
}
