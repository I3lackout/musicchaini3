//! Merkleized State Engine - SMT/Merkle Patricia style.
//!
//! This implements O(log n) state operations with:
//! - Sparse Merkle Tree (SMT) support
//! - Merkle Patricia Trie implementation
//! - O(log n) insert, update, and lookup operations
//! - O(log n) Merkle proof generation and verification
//! - Memory-efficient sparse storage
//!
//! # Performance Goals
//! - Insert: O(log n) time, O(1) space per new key
//! - Lookup: O(log n) time, O(1) space
//! - Proof: O(log n) time and space
//! - Update: O(log n) time, O(1) space
//!
//! # Domain Separation
//! - STATE_V1| - State data hashing
//! - PROOF_V1| - Proof data hashing

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export state modules
pub mod sparse_merkle_tree;
pub mod merkle_patricia_trie;
pub mod state_proofs;
pub mod memory_optimized_storage;

use sparse_merkle_tree::SparseMerkleTree;
use merkle_patricia_trie::MerklePatriciaTrie;
use state_proofs::MerkleProof;
use memory_optimized_storage::MemoryOptimizedStorage;

// State configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MerkleStateConfig {
    pub tree_type: TreeType,
    pub hash_algorithm: HashAlgorithm,
    pub key_size_limit: usize,
    pub value_size_limit: usize,
    pub enable_compression: bool,
    pub cache_size: usize,
    pub enable_smt: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum TreeType {
    SparseMerkleTree,
    MerklePatriciaTrie,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum HashAlgorithm {
    Blake3,
    SHA256,
}

// State operation results
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateOperation {
    pub key: String,
    pub old_value: Option<Vec<u8>>,
    pub new_value: Vec<u8>,
    pub operation_type: OperationType,
    pub timestamp: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum OperationType {
    Insert,
    Update,
    Delete,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateSnapshot {
    pub snapshot_id: String,
    pub state_root: String,
    pub timestamp: u64,
    pub total_entries: u64,
    pub compressed_data: Vec<u8>,
}

// Main Merkle state engine
pub struct MerkleStateEngine {
    config: MerkleStateConfig,
    tree: Arc<dyn MerkleTree>,
    storage: Arc<MemoryOptimizedStorage>,
    cache: Arc<RwLock<HashMap<String, Vec<u8>>>>,
    proof_cache: Arc<RwLock<HashMap<String, MerkleProof>>>,
    total_operations: u64,
}

impl MerkleStateEngine {
    /// Create new Merkle state engine
    pub fn new(config: MerkleStateConfig) -> Result<Self> {
        // Initialize appropriate tree type
        let tree: Arc<dyn MerkleTree> = match config.tree_type {
            TreeType::SparseMerkleTree => {
                let smt = SparseMerkleTree::new(&config)?;
                Arc::new(smt)
            }
            TreeType::MerklePatriciaTrie => {
                let mpt = MerklePatriciaTrie::new(&config)?;
                Arc::new(mpt)
            }
        };

        // Initialize storage
        let storage = Arc::new(MemoryOptimizedStorage::new(&config)?);

        // Initialize caches
        let cache = Arc::new(RwLock::new(HashMap::new()));
        let proof_cache = Arc::new(RwLock::new(HashMap::new()));

        Ok(Self {
            config,
            tree,
            storage,
            cache,
            proof_cache,
            total_operations: 0,
        })
    }

    /// Insert key-value pair
    pub fn insert(&mut self, key: &str, value: &[u8]) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Check size limits
        if key.len() > self.config.key_size_limit {
            return Err(anyhow!("Key size exceeds limit: {} > {}", key.len(), self.config.key_size_limit));
        }
        if value.len() > self.config.value_size_limit {
            return Err(anyhow!("Value size exceeds limit: {} > {}", value.len(), self.config.value_size_limit));
        }

        // Insert into tree
        let old_value = self.tree.get(key)?;
        let new_root = self.tree.insert(key, value)?;

        // Update storage
        self.storage.store(key, value)?;

        // Update cache
        {
            let mut cache = self.cache.write().unwrap();
            cache.insert(key.to_string(), value.to_vec());
        }

        // Invalidate proof cache for affected keys
        {
            let mut proof_cache = self.proof_cache.write().unwrap();
            proof_cache.remove(key);
        }

        // Record operation
        let operation = StateOperation {
            key: key.to_string(),
            old_value: old_value.map(|v| v.to_vec()),
            new_value: value.to_vec(),
            operation_type: OperationType::Insert,
            timestamp: start_time,
        };

        self.total_operations += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Insert operation completed", &[
            ("key", key),
            ("value_size", &value.len().to_string()),
            ("old_root", &self.tree.get_root_hash().unwrap_or_default()),
            ("new_root", &new_root),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(new_root)
    }

    /// Update key-value pair
    pub fn update(&mut self, key: &str, value: &[u8]) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Check if key exists
        let old_value = self.tree.get(key)?;
        if old_value.is_none() {
            return self.insert(key, value);
        }

        // Update in tree
        let new_root = self.tree.update(key, value)?;

        // Update storage
        self.storage.store(key, value)?;

        // Update cache
        {
            let mut cache = self.cache.write().unwrap();
            cache.insert(key.to_string(), value.to_vec());
        }

        // Invalidate proof cache
        {
            let mut proof_cache = self.proof_cache.write().unwrap();
            proof_cache.remove(key);
        }

        // Record operation
        let operation = StateOperation {
            key: key.to_string(),
            old_value: old_value.map(|v| v.to_vec()),
            new_value: value.to_vec(),
            operation_type: OperationType::Update,
            timestamp: start_time,
        };

        self.total_operations += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Update operation completed", &[
            ("key", key),
            ("value_size", &value.len().to_string()),
            ("old_root", &self.tree.get_root_hash().unwrap_or_default()),
            ("new_root", &new_root),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(new_root)
    }

    /// Delete key
    pub fn delete(&mut self, key: &str) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Check if key exists
        let old_value = self.tree.get(key)?;
        if old_value.is_none() {
            return Err(anyhow!("Key not found: {}", key));
        }

        // Delete from tree
        let new_root = self.tree.delete(key)?;

        // Update storage
        self.storage.delete(key)?;

        // Update cache
        {
            let mut cache = self.cache.write().unwrap();
            cache.remove(key);
        }

        // Invalidate proof cache
        {
            let mut proof_cache = self.proof_cache.write().unwrap();
            proof_cache.remove(key);
        }

        // Record operation
        let operation = StateOperation {
            key: key.to_string(),
            old_value: old_value.map(|v| v.to_vec()),
            new_value: vec![],
            operation_type: OperationType::Delete,
            timestamp: start_time,
        };

        self.total_operations += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Delete operation completed", &[
            ("key", key),
            ("old_root", &self.tree.get_root_hash().unwrap_or_default()),
            ("new_root", &new_root),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(new_root)
    }

    /// Get value for key
    pub fn get(&self, key: &str) -> Result<Option<Vec<u8>>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Check cache first
        {
            let cache = self.cache.read().unwrap();
            if let Some(value) = cache.get(key) {
                log_debug("Cache hit for key", &[("key", key)]);
                return Ok(Some(value));
            }
        }

        // Get from tree
        let value = self.tree.get(key)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Get operation completed", &[
            ("key", key),
            ("found", &value.is_some().to_string()),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(value)
    }

    /// Get state root hash
    pub fn get_root_hash(&self) -> Result<String> {
        self.tree.get_root_hash()
    }

    /// Generate Merkle proof for key
    pub fn generate_proof(&self, key: &str) -> Result<MerkleProof> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Check proof cache
        {
            let proof_cache = self.proof_cache.read().unwrap();
            if let Some(proof) = proof_cache.get(key) {
                log_debug("Proof cache hit for key", &[("key", key)]);
                return Ok(proof);
            }
        }

        // Generate proof from tree
        let proof = self.tree.generate_proof(key)?;

        // Cache proof
        {
            let mut proof_cache = self.proof_cache.write().unwrap();
            proof_cache.insert(key.to_string(), proof.clone());
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Proof generation completed", &[
            ("key", key),
            ("proof_size", &proof.sibling_hashes.len().to_string()),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(proof)
    }

    /// Verify Merkle proof
    pub fn verify_proof(&self, proof: &MerkleProof) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        let is_valid = self.tree.verify_proof(proof)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Proof verification completed", &[
            ("leaf_hash", &proof.leaf_hash),
            ("is_valid", &is_valid.to_string()),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(is_valid)
    }

    /// Create state snapshot
    pub fn create_snapshot(&self) -> Result<StateSnapshot> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        let state_root = self.get_root_hash()?;
        let total_entries = self.tree.get_total_entries()?;

        // Serialize current state
        let state_data = self.tree.serialize_state()?;
        
        // Compress if enabled
        let compressed_data = if self.config.enable_compression {
            compress_data(&state_data)?
        } else {
            state_data
        };

        let snapshot = StateSnapshot {
            snapshot_id: format!("snapshot_{}", start_time),
            state_root,
            timestamp: start_time,
            total_entries,
            compressed_data,
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Snapshot creation completed", &[
            ("snapshot_id", &snapshot.snapshot_id),
            ("state_root", &snapshot.state_root),
            ("total_entries", &snapshot.total_entries.to_string()),
            ("compressed_size", &snapshot.compressed_data.len().to_string()),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(snapshot)
    }

    /// Restore from snapshot
    pub fn restore_from_snapshot(&mut self, snapshot: &StateSnapshot) -> Result<()> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Decompress if needed
        let state_data = if self.config.enable_compression {
            decompress_data(&snapshot.compressed_data)?
        } else {
            snapshot.compressed_data.clone()
        };

        // Restore tree state
        self.tree.deserialize_state(&state_data)?;

        // Clear caches
        {
            let mut cache = self.cache.write().unwrap();
            cache.clear();
        }

        {
            let mut proof_cache = self.proof_cache.write().unwrap();
            proof_cache.clear();
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Snapshot restore completed", &[
            ("snapshot_id", &snapshot.snapshot_id),
            ("state_root", &snapshot.state_root),
            ("total_entries", &snapshot.total_entries.to_string()),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(())
    }

    /// Get engine statistics
    pub fn get_statistics(&self) -> Result<MerkleStateStatistics> {
        let total_entries = self.tree.get_total_entries()?;
        let tree_depth = self.tree.get_tree_depth()?;
        let cache_size = {
            let cache = self.cache.read().unwrap();
            cache.len()
        };
        let proof_cache_size = {
            let proof_cache = self.proof_cache.read().unwrap();
            proof_cache.len()
        };

        Ok(MerkleStateStatistics {
            total_operations: self.total_operations,
            total_entries,
            tree_depth,
            cache_size,
            proof_cache_size,
            current_state_root: self.get_root_hash()?,
            tree_type: format!("{:?}", self.config.tree_type),
            hash_algorithm: format!("{:?}", self.config.hash_algorithm),
            compression_enabled: self.config.enable_compression,
            cache_size_limit: self.config.cache_size,
            smt_enabled: self.config.enable_smt,
            timestamp: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Batch insert operations
    pub fn batch_insert(&mut self, operations: Vec<(&str, &[u8])>) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        let mut current_root = self.get_root_hash()?;

        for (key, value) in operations {
            current_root = self.insert(key, value)?;
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Batch insert completed", &[
            ("operations_count", &operations.len().to_string()),
            ("final_root", &current_root),
            ("duration_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(current_root)
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MerkleStateStatistics {
    pub total_operations: u64,
    pub total_entries: u64,
    pub tree_depth: u32,
    pub cache_size: usize,
    pub proof_cache_size: usize,
    pub current_state_root: String,
    pub tree_type: String,
    pub hash_algorithm: String,
    pub compression_enabled: bool,
    pub cache_size_limit: usize,
    pub smt_enabled: bool,
    pub timestamp: u64,
}

// Merkle tree trait
pub trait MerkleTree {
    fn insert(&mut self, key: &str, value: &[u8]) -> Result<String>;
    fn update(&mut self, key: &str, value: &[u8]) -> Result<String>;
    fn delete(&mut self, key: &str) -> Result<String>;
    fn get(&self, key: &str) -> Result<Option<Vec<u8>>>;
    fn get_root_hash(&self) -> Result<String>;
    fn generate_proof(&self, key: &str) -> Result<MerkleProof>;
    fn verify_proof(&self, proof: &MerkleProof) -> Result<bool>;
    fn get_total_entries(&self) -> Result<u64>;
    fn get_tree_depth(&self) -> Result<u32>;
    fn serialize_state(&self) -> Result<Vec<u8>>;
    fn deserialize_state(&mut self, data: &[u8]) -> Result<()>;
}

// Utility functions
fn compress_data(data: &[u8]) -> Result<Vec<u8>> {
    // Use zstd compression
    #[cfg(feature = "compression")]
    {
        use zstd;
        let compressor = zstd::bulk::Compressor::new(3)?; // Level 3
        Ok(compressor.compress(data)?
    }
    #[cfg(not(feature = "compression"))]
    {
        Ok(data.to_vec())
    }
}

fn decompress_data(data: &[u8]) -> Result<Vec<u8>> {
    #[cfg(feature = "compression")]
    {
        use zstd;
        let decompressor = zstd::bulk::Decompressor::new()?;
        Ok(decompressor.decompress(data, data.len())?)
    }
    #[cfg(not(feature = "compression"))]
    {
        Ok(data.to_vec())
    }
}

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
    fn test_merkle_state_operations() {
        let config = MerkleStateConfig {
            tree_type: TreeType::MerklePatriciaTrie,
            hash_algorithm: HashAlgorithm::Blake3,
            key_size_limit: 1024,
            value_size_limit: 1024 * 1024, // 1MB
            enable_compression: true,
            cache_size: 1000,
            enable_smt: true,
        };

        let mut engine = MerkleStateEngine::new(config).unwrap();

        // Test insert
        let key = "test_key";
        let value = b"test_value";
        let root1 = engine.insert(key, value).unwrap();
        
        // Test get
        let retrieved = engine.get(key).unwrap();
        assert!(retrieved.is_some());
        assert_eq!(retrieved.unwrap(), value);
        
        // Test update
        let new_value = b"new_test_value";
        let root2 = engine.update(key, new_value).unwrap();
        assert_ne!(root1, root2);
        
        // Test get after update
        let updated = engine.get(key).unwrap();
        assert!(updated.is_some());
        assert_eq!(updated.unwrap(), new_value);
        
        // Test proof generation
        let proof = engine.generate_proof(key).unwrap();
        assert!(!proof.leaf_hash.is_empty());
        
        // Test proof verification
        let is_valid = engine.verify_proof(&proof).unwrap();
        assert!(is_valid);
        
        // Test delete
        let root3 = engine.delete(key).unwrap();
        assert_ne!(root2, root3);
        
        // Test get after delete
        let deleted = engine.get(key).unwrap();
        assert!(deleted.is_none());
    }

    #[test]
    fn test_batch_operations() {
        let config = MerkleStateConfig::default();
        let mut engine = MerkleStateEngine::new(config).unwrap();

        let operations = vec![
            ("key1", b"value1"),
            ("key2", b"value2"),
            ("key3", b"value3"),
        ];

        let root = engine.batch_insert(operations).unwrap();
        assert!(!root.is_empty());
    }

    #[test]
    fn test_snapshot_operations() {
        let config = MerkleStateConfig::default();
        let mut engine = MerkleStateEngine::new(config).unwrap();

        // Insert some data
        let _ = engine.insert("key1", b"value1").unwrap();
        let _ = engine.insert("key2", b"value2").unwrap();

        // Create snapshot
        let snapshot = engine.create_snapshot().unwrap();
        assert!(!snapshot.compressed_data.is_empty());

        // Restore from snapshot
        let mut engine2 = MerkleStateEngine::new(config).unwrap();
        engine2.restore_from_snapshot(&snapshot).unwrap();

        // Verify restored state
        let restored1 = engine2.get("key1").unwrap();
        let restored2 = engine2.get("key2").unwrap();
        assert!(restored1.is_some());
        assert!(restored2.is_some());
    }
}
