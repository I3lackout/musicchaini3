//! Index Engine - Fast lookup, Merkle proofs.
//!
//! This implements high-performance indexing with:
//! - O(log n) state lookups
//! - O(log n) Merkle proof generation
//! - Multi-key indexing support
//! - Efficient range queries
//!
//! # Index Structure
//! - State key → value mapping
//! - Merkle proof cache
//! - Range query indexes
//! - Reverse lookup indexes
//!
//! # Performance Goals
//! - Lookup: < 1ms for any key
//! - Proof generation: < 5ms for any key
//! - Range query: < 10ms for 1000 keys
//! - Memory usage: < 50MB for 1M keys

use std::collections::{HashMap, BTreeMap};
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export index modules
pub mod state_index;
pub mod merkle_proof_cache;
pub mod range_query;
pub mod reverse_lookup;
pub mod memory_optimized_index;

use state_index::StateIndex;
use merkle_proof_cache::MerkleProofCache;
use range_query::RangeQuery;
use reverse_lookup::ReverseLookup;
use memory_optimized_index::MemoryOptimizedIndex;

// Index configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IndexConfig {
    pub max_entries: usize,
    pub cache_size: usize,
    pub enable_merkle_cache: bool,
    pub enable_range_queries: bool,
    pub enable_reverse_lookup: bool,
    pub index_backend: IndexBackend,
    pub compression_enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum IndexBackend {
    Memory,
    RocksDB,
    LMDB,
}

// Index entry
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IndexEntry {
    pub key: String,
    pub value: Vec<u8>,
    pub state_root: String,
    pub merkle_proof: Option<Vec<String>>,
    pub timestamp: u64,
    pub access_count: u64,
}

// Range query result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RangeQueryResult {
    pub entries: Vec<IndexEntry>,
    pub total_count: u64,
    pub has_more: bool,
    pub query_time_ns: u64,
}

// Main index engine
pub struct IndexEngine {
    config: IndexConfig,
    state_index: Arc<StateIndex>,
    merkle_cache: Arc<MerkleProofCache>,
    range_query: Arc<RangeQuery>,
    reverse_lookup: Arc<ReverseLookup>,
    memory_index: Arc<MemoryOptimizedIndex>,
    total_entries: u64,
}

impl IndexEngine {
    /// Create new index engine
    pub fn new(config: IndexConfig) -> Result<Self> {
        let state_index = Arc::new(StateIndex::new(&config)?);
        let merkle_cache = Arc::new(MerkleProofCache::new(&config)?);
        let range_query = Arc::new(RangeQuery::new(&config)?);
        let reverse_lookup = Arc::new(ReverseLookup::new(&config)?);
        let memory_index = Arc::new(MemoryOptimizedIndex::new(&config)?);

        Ok(Self {
            config,
            state_index,
            merkle_cache,
            range_query,
            reverse_lookup,
            memory_index,
            total_entries: 0,
        })
    }

    /// Insert or update entry
    pub fn upsert(&mut self, key: &str, value: &[u8], state_root: &str) -> Result<IndexEntry> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Create index entry
        let entry = IndexEntry {
            key: key.to_string(),
            value: value.to_vec(),
            state_root: state_root.to_string(),
            merkle_proof: None,
            timestamp: start_time / 1_000_000_000,
            access_count: 0,
        };

        // Insert into all indexes
        self.state_index.upsert(&entry)?;
        self.range_query.upsert(&entry)?;
        self.reverse_lookup.upsert(&entry)?;
        self.memory_index.upsert(&entry)?;

        // Update total count
        self.total_entries += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Entry upserted", &[
            ("key", key),
            ("value_size", &value.len().to_string()),
            ("state_root", state_root),
            ("upsert_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(entry)
    }

    /// Get entry by key
    pub fn get(&self, key: &str) -> Result<Option<IndexEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Try memory index first (fastest)
        if let Some(entry) = self.memory_index.get(key)? {
            // Update access count
            self.memory_index.update_access_count(key, entry.access_count + 1)?;
            
            let end_time = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();

            log_debug("Entry retrieved from memory index", &[
                ("key", key),
                ("access_time_ns", &(end_time - start_time).to_string()),
            ]);

            return Ok(Some(entry));
        }

        // Try state index
        if let Some(entry) = self.state_index.get(key)? {
            // Generate Merkle proof if needed
            let entry_with_proof = if self.config.enable_merkle_cache {
                let proof = self.merkle_cache.get_proof(key)?;
                IndexEntry {
                    merkle_proof: Some(proof),
                    ..entry
                }
            } else {
                entry
            };

            // Update access count
            self.state_index.update_access_count(key, entry_with_proof.access_count + 1)?;

            let end_time = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();

            log_debug("Entry retrieved from state index", &[
                ("key", key),
                ("has_proof", &entry_with_proof.merkle_proof.is_some().to_string()),
                ("access_time_ns", &(end_time - start_time).to_string()),
            ]);

            return Ok(Some(entry_with_proof));
        }

        Ok(None)
    }

    /// Get multiple entries by keys
    pub fn get_batch(&self, keys: &[&str]) -> Result<Vec<Option<IndexEntry>>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let mut results = Vec::with_capacity(keys.len());

        for key in keys {
            let entry = self.get(key)?;
            results.push(entry);
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Batch get completed", &[
            ("key_count", &keys.len().to_string()),
            ("found_count", &results.iter().filter(|e| e.is_some()).count().to_string()),
            ("batch_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(results)
    }

    /// Range query by key prefix
    pub fn range_query(&self, prefix: &str, limit: Option<usize>) -> Result<RangeQueryResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = self.range_query.query_by_prefix(prefix, limit)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Range query completed", &[
            ("prefix", prefix),
            ("limit", &limit.unwrap_or(0).to_string()),
            ("result_count", &result.entries.len().to_string()),
            ("total_count", &result.total_count.to_string()),
            ("has_more", &result.has_more.to_string()),
            ("query_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(result)
    }

    /// Range query by key range
    pub fn range_query_by_range(&self, start_key: &str, end_key: &str, limit: Option<usize>) -> Result<RangeQueryResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = self.range_query.query_by_range(start_key, end_key, limit)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Range query by range completed", &[
            ("start_key", start_key),
            ("end_key", end_key),
            ("limit", &limit.unwrap_or(0).to_string()),
            ("result_count", &result.entries.len().to_string()),
            ("total_count", &result.total_count.to_string()),
            ("has_more", &result.has_more.to_string()),
            ("query_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(result)
    }

    /// Reverse lookup by value
    pub fn reverse_lookup(&self, value: &[u8], limit: Option<usize>) -> Result<Vec<IndexEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = self.reverse_lookup.lookup_by_value(value, limit)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Reverse lookup completed", &[
            ("value_size", &value.len().to_string()),
            ("limit", &limit.unwrap_or(0).to_string()),
            ("result_count", &result.len().to_string()),
            ("lookup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(result)
    }

    /// Get Merkle proof for key
    pub fn get_merkle_proof(&self, key: &str) -> Result<Option<Vec<String>>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Check cache first
        if let Some(proof) = self.merkle_cache.get_proof(key)? {
            let end_time = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();

            log_debug("Merkle proof retrieved from cache", &[
                ("key", key),
                ("proof_length", &proof.len().to_string()),
                ("lookup_time_ns", &(end_time - start_time).to_string()),
            ]);

            return Ok(Some(proof));
        }

        // Generate proof from state index
        if let Some(entry) = self.state_index.get(key)? {
            let proof = self.state_index.generate_proof(key)?;
            
            // Cache the proof
            self.merkle_cache.store_proof(key, &proof)?;

            let end_time = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();

            log_debug("Merkle proof generated and cached", &[
                ("key", key),
                ("proof_length", &proof.len().to_string()),
                ("generation_time_ns", &(end_time - start_time).to_string()),
            ]);

            return Ok(Some(proof));
        }

        Ok(None)
    }

    /// Verify Merkle proof
    pub fn verify_merkle_proof(&self, key: &str, proof: &[String], root_hash: &str) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = self.state_index.verify_proof(key, proof, root_hash)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Merkle proof verified", &[
            ("key", key),
            ("is_valid", &is_valid.to_string()),
            ("verification_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(is_valid)
    }

    /// Delete entry by key
    pub fn delete(&mut self, key: &str) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Delete from all indexes
        let memory_deleted = self.memory_index.delete(key)?;
        let state_deleted = self.state_index.delete(key)?;
        let range_deleted = self.range_query.delete(key)?;
        let reverse_deleted = self.reverse_lookup.delete(key)?;

        // Update total count
        if memory_deleted || state_deleted || range_deleted || reverse_deleted {
            self.total_entries = self.total_entries.saturating_sub(1);
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Entry deleted", &[
            ("key", key),
            ("deleted", &(memory_deleted || state_deleted || range_deleted || reverse_deleted).to_string()),
            ("deletion_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(memory_deleted || state_deleted || range_deleted || reverse_deleted)
    }

    /// Get index statistics
    pub fn get_statistics(&self) -> Result<IndexStatistics> {
        let memory_stats = self.memory_index.get_statistics()?;
        let state_stats = self.state_index.get_statistics()?;
        let cache_stats = self.merkle_cache.get_statistics()?;
        let range_stats = self.range_query.get_statistics()?;
        let reverse_stats = self.reverse_lookup.get_statistics()?;

        Ok(IndexStatistics {
            total_entries: self.total_entries,
            index_backend: format!("{:?}", self.config.index_backend),
            cache_size: self.config.cache_size,
            enable_merkle_cache: self.config.enable_merkle_cache,
            enable_range_queries: self.config.enable_range_queries,
            enable_reverse_lookup: self.config.enable_reverse_lookup,
            compression_enabled: self.config.compression_enabled,
            memory_index_stats,
            state_index_stats,
            cache_stats,
            range_stats,
            reverse_stats,
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Compact index
    pub fn compact(&mut self) -> Result<usize> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Compact all indexes
        let memory_reclaimed = self.memory_index.compact()?;
        let state_reclaimed = self.state_index.compact()?;
        let cache_reclaimed = self.merkle_cache.compact()?;
        let range_reclaimed = self.range_query.compact()?;
        let reverse_reclaimed = self.reverse_lookup.compact()?;

        let total_reclaimed = memory_reclaimed + state_reclaimed + cache_reclaimed + range_reclaimed + reverse_reclaimed;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Index compacted", &[
            ("memory_reclaimed", &memory_reclaimed.to_string()),
            ("state_reclaimed", &state_reclaimed.to_string()),
            ("cache_reclaimed", &cache_reclaimed.to_string()),
            ("range_reclaimed", &range_reclaimed.to_string()),
            ("reverse_reclaimed", &reverse_reclaimed.to_string()),
            ("total_reclaimed", &total_reclaimed.to_string()),
            ("compaction_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(total_reclaimed)
    }

    /// Reset index
    pub fn reset(&mut self) -> Result<()> {
        self.memory_index.reset()?;
        self.state_index.reset()?;
        self.merkle_cache.reset()?;
        self.range_query.reset()?;
        self.reverse_lookup.reset()?;
        self.total_entries = 0;

        log_info("Index engine reset", &[]);
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IndexStatistics {
    pub total_entries: u64,
    pub index_backend: String,
    pub cache_size: usize,
    pub enable_merkle_cache: bool,
    pub enable_range_queries: bool,
    pub enable_reverse_lookup: bool,
    pub compression_enabled: bool,
    pub memory_index_stats: MemoryIndexStats,
    pub state_index_stats: StateIndexStats,
    pub cache_stats: MerkleProofCacheStats,
    pub range_stats: RangeQueryStats,
    pub reverse_stats: ReverseLookupStats,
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

fn log_info(message: &str, fields: &[&str]) {
    let formatted_fields: Vec<String> = fields
        .iter()
        .map(|(k, v)| format!("{}={}", k, v))
        .collect();
    
    let log_message = format!("{}: {}", message, formatted_fields.join(", "));
    println!("{}", log_message);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_index_operations() {
        let config = IndexConfig {
            max_entries: 10000,
            cache_size: 1000,
            enable_merkle_cache: true,
            enable_range_queries: true,
            enable_reverse_lookup: true,
            index_backend: IndexBackend::Memory,
            compression_enabled: false,
        };

        let mut engine = IndexEngine::new(config).unwrap();

        // Test upsert
        let entry = engine.upsert("test_key", b"test_value", "test_root").unwrap();
        assert_eq!(entry.key, "test_key");
        assert_eq!(entry.value, b"test_value");
        assert_eq!(entry.state_root, "test_root");

        // Test get
        let retrieved = engine.get("test_key").unwrap();
        assert!(retrieved.is_some());
        let retrieved_entry = retrieved.unwrap();
        assert_eq!(retrieved_entry.key, "test_key");
        assert_eq!(retrieved_entry.value, b"test_value");

        // Test batch get
        let batch = engine.get_batch(&["test_key", "test_key2"]).unwrap();
        assert_eq!(batch.len(), 2);
        assert!(batch[0].is_some());
        assert!(batch[1].is_some());

        // Test range query
        let range_result = engine.range_query("test", Some(10)).unwrap();
        assert!(range_result.entries.len() > 0);

        // Test Merkle proof
        let proof = engine.get_merkle_proof("test_key").unwrap();
        assert!(proof.is_some());

        // Test proof verification
        let is_valid = engine.verify_merkle_proof("test_key", &proof.unwrap(), "test_root").unwrap();
        assert!(is_valid);

        // Test deletion
        let deleted = engine.delete("test_key").unwrap();
        assert!(deleted);
    }

    #[test]
    fn test_merkle_proof_caching() {
        let config = IndexConfig {
            enable_merkle_cache: true,
            ..Default::default()
        };

        let mut engine = IndexEngine::new(config).unwrap();

        // Generate proof first time
        let proof1 = engine.get_merkle_proof("test_key").unwrap();
        assert!(proof1.is_some());

        // Get proof second time (should be cached)
        let proof2 = engine.get_merkle_proof("test_key").unwrap();
        assert!(proof2.is_some());
        assert_eq!(proof1, proof2); // Should be same cached proof
    }
}
