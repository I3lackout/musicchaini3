//! Snapshot System - Periodic state checkpoints.
//!
//! This implements production-grade snapshot system with:
//! - Periodic state checkpoints
//! - Fast state restoration
//! - Incremental snapshots
//! - Compression and deduplication
//!
//! # Snapshot Strategy
//! - Full snapshots: Every N blocks
//! - Incremental snapshots: Between full snapshots
//! - State root tracking: Always available
//! - Fast sync: From latest snapshot + incremental
//!
//! # Performance Goals
//! - Full snapshot: < 100ms for 1M state entries
//! - Incremental snapshot: < 20ms for 10K changes
//! - Restore: < 50ms for full restore
//! - Storage: < 10MB for 100 snapshots

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export snapshot modules
pub mod snapshot_storage;
pub mod incremental_snapshots;
pub mod state_root_tracker;
pub mod compression_engine;
pub mod snapshot_recovery;

use snapshot_storage::SnapshotStorage;
use incremental_snapshots::IncrementalSnapshots;
use state_root_tracker::StateRootTracker;
use compression_engine::SnapshotCompression;
use snapshot_recovery::SnapshotRecovery;

// Snapshot configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SnapshotConfig {
    pub snapshot_interval: u64,        // Blocks between full snapshots
    pub max_snapshots: usize,          // Maximum snapshots to retain
    pub enable_compression: bool,
    pub compression_algorithm: CompressionAlgorithm,
    pub enable_incremental: bool,
    pub incremental_interval: u64,    // Blocks between incremental snapshots
    pub storage_backend: StorageBackend,
    pub enable_recovery: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum CompressionAlgorithm {
    Zstd,
    Lz4,
    Gzip,
    None,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum StorageBackend {
    RocksDB,
    LMDB,
    FileSystem,
}

// Snapshot metadata
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SnapshotMetadata {
    pub snapshot_id: String,
    pub block_height: u64,
    pub state_root: String,
    pub snapshot_type: SnapshotType,
    pub created_at: u64,
    pub original_size: usize,
    pub compressed_size: usize,
    pub compression_ratio: f64,
    pub parent_snapshot_id: Option<String>,
    pub incremental_changes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum SnapshotType {
    Full,
    Incremental,
}

// State change for incremental snapshots
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateChange {
    pub key: String,
    pub old_value: Option<Vec<u8>>,
    pub new_value: Vec<u8>,
    pub change_type: ChangeType,
    pub timestamp: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ChangeType {
    Create,
    Update,
    Delete,
}

// Snapshot result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SnapshotResult {
    pub success: bool,
    pub snapshot_id: String,
    pub snapshot_type: SnapshotType,
    pub block_height: u64,
    pub state_root: String,
    pub original_size: usize,
    pub compressed_size: usize,
    pub compression_ratio: f64,
    pub snapshot_time_ns: u64,
    pub error_message: Option<String>,
}

// Main snapshot system
pub struct SnapshotSystem {
    config: SnapshotConfig,
    snapshot_storage: Arc<SnapshotStorage>,
    incremental_snapshots: Arc<IncrementalSnapshots>,
    state_root_tracker: Arc<StateRootTracker>,
    compression_engine: Arc<SnapshotCompression>,
    recovery_engine: Arc<SnapshotRecovery>,
    snapshots: Arc<RwLock<HashMap<String, SnapshotMetadata>>>,
    total_snapshots: u64,
    last_full_snapshot_height: u64,
}

impl SnapshotSystem {
    /// Create new snapshot system
    pub fn new(config: SnapshotConfig) -> Result<Self> {
        let snapshot_storage = Arc::new(SnapshotStorage::new(&config)?);
        let incremental_snapshots = Arc::new(IncrementalSnapshots::new(&config)?);
        let state_root_tracker = Arc::new(StateRootTracker::new(&config)?);
        let compression_engine = Arc::new(SnapshotCompression::new(&config)?);
        let recovery_engine = Arc::new(SnapshotRecovery::new(&config)?);

        Ok(Self {
            config,
            snapshot_storage,
            incremental_snapshots,
            state_root_tracker,
            compression_engine,
            recovery_engine,
            snapshots: Arc::new(RwLock::new(HashMap::new())),
            total_snapshots: 0,
            last_full_snapshot_height: 0,
        })
    }

    /// Create full snapshot
    pub fn create_full_snapshot(
        &mut self,
        block_height: u64,
        state_root: &str,
        state_data: &[u8]
    ) -> Result<SnapshotResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Check if full snapshot is needed
        if block_height - self.last_full_snapshot_height < self.config.snapshot_interval {
            return Ok(SnapshotResult {
                success: false,
                snapshot_id: String::new(),
                snapshot_type: SnapshotType::Full,
                block_height,
                state_root: state_root.to_string(),
                original_size: 0,
                compressed_size: 0,
                compression_ratio: 0.0,
                snapshot_time_ns: 0,
                error_message: Some("Full snapshot not due yet".to_string()),
            });
        }

        // Compress snapshot data
        let (compressed_data, compression_ratio) = if self.config.enable_compression {
            let compressed = self.compression_engine.compress(state_data)?;
            let ratio = compressed.len() as f64 / state_data.len() as f64;
            (compressed, ratio)
        } else {
            (state_data.to_vec(), 1.0)
        };

        // Create snapshot metadata
        let snapshot_id = format!("full_snapshot_{}", start_time);
        let metadata = SnapshotMetadata {
            snapshot_id: snapshot_id.clone(),
            block_height,
            state_root: state_root.to_string(),
            snapshot_type: SnapshotType::Full,
            created_at: start_time / 1_000_000_000,
            original_size: state_data.len(),
            compressed_size: compressed_data.len(),
            compression_ratio,
            parent_snapshot_id: None,
            incremental_changes: 0,
        };

        // Store snapshot
        self.snapshot_storage.store_snapshot(&snapshot_id, &compressed_data)?;
        self.state_root_tracker.track_state_root(block_height, state_root)?;

        // Update snapshots registry
        {
            let mut snapshots = self.snapshots.write().unwrap();
            snapshots.insert(snapshot_id.clone(), metadata.clone());
        }

        // Update tracking
        self.total_snapshots += 1;
        self.last_full_snapshot_height = block_height;

        // Cleanup old snapshots
        self.cleanup_old_snapshots()?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Full snapshot created", &[
            ("snapshot_id", &snapshot_id),
            ("block_height", &block_height.to_string()),
            ("state_root", state_root),
            ("original_size", &state_data.len().to_string()),
            ("compressed_size", &compressed_data.len().to_string()),
            ("compression_ratio", &compression_ratio.to_string()),
            ("snapshot_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(SnapshotResult {
            success: true,
            snapshot_id,
            snapshot_type: SnapshotType::Full,
            block_height,
            state_root: state_root.to_string(),
            original_size: state_data.len(),
            compressed_size: compressed_data.len(),
            compression_ratio,
            snapshot_time_ns: end_time - start_time,
            error_message: None,
        })
    }

    /// Create incremental snapshot
    pub fn create_incremental_snapshot(
        &mut self,
        block_height: u64,
        state_root: &str,
        changes: &[StateChange]
    ) -> Result<SnapshotResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Check if incremental snapshot is needed
        if !self.config.enable_incremental {
            return Ok(SnapshotResult {
                success: false,
                snapshot_id: String::new(),
                snapshot_type: SnapshotType::Incremental,
                block_height,
                state_root: state_root.to_string(),
                original_size: 0,
                compressed_size: 0,
                compression_ratio: 0.0,
                snapshot_time_ns: 0,
                error_message: Some("Incremental snapshots disabled".to_string()),
            });
        }

        // Serialize changes
        let changes_data = serde_json::to_vec(changes)?;

        // Compress changes data
        let (compressed_data, compression_ratio) = if self.config.enable_compression {
            let compressed = self.compression_engine.compress(&changes_data)?;
            let ratio = compressed.len() as f64 / changes_data.len() as f64;
            (compressed, ratio)
        } else {
            (changes_data, 1.0)
        };

        // Create snapshot metadata
        let snapshot_id = format!("incremental_snapshot_{}", start_time);
        let metadata = SnapshotMetadata {
            snapshot_id: snapshot_id.clone(),
            block_height,
            state_root: state_root.to_string(),
            snapshot_type: SnapshotType::Incremental,
            created_at: start_time / 1_000_000_000,
            original_size: changes_data.len(),
            compressed_size: compressed_data.len(),
            compression_ratio,
            parent_snapshot_id: self.get_latest_full_snapshot_id(),
            incremental_changes: changes.len() as u64,
        };

        // Store incremental snapshot
        self.incremental_snapshots.store_incremental(&snapshot_id, &compressed_data)?;
        self.state_root_tracker.track_state_root(block_height, state_root)?;

        // Update snapshots registry
        {
            let mut snapshots = self.snapshots.write().unwrap();
            snapshots.insert(snapshot_id.clone(), metadata.clone());
        }

        // Update tracking
        self.total_snapshots += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Incremental snapshot created", &[
            ("snapshot_id", &snapshot_id),
            ("block_height", &block_height.to_string()),
            ("state_root", state_root),
            ("changes_count", &changes.len().to_string()),
            ("original_size", &changes_data.len().to_string()),
            ("compressed_size", &compressed_data.len().to_string()),
            ("compression_ratio", &compression_ratio.to_string()),
            ("snapshot_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(SnapshotResult {
            success: true,
            snapshot_id,
            snapshot_type: SnapshotType::Incremental,
            block_height,
            state_root: state_root.to_string(),
            original_size: changes_data.len(),
            compressed_size: compressed_data.len(),
            compression_ratio,
            snapshot_time_ns: end_time - start_time,
            error_message: None,
        })
    }

    /// Restore state from snapshot
    pub fn restore_from_snapshot(
        &self,
        snapshot_id: &str,
        target_height: Option<u64>
    ) -> Result<Vec<u8>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get snapshot metadata
        let snapshots = self.snapshots.read().unwrap();
        let metadata = snapshots.get(snapshot_id)
            .ok_or_else(|| anyhow!("Snapshot not found: {}", snapshot_id))?;

        match metadata.snapshot_type {
            SnapshotType::Full => {
                // Restore from full snapshot
                let compressed_data = self.snapshot_storage.get_snapshot(snapshot_id)?;
                let state_data = if self.config.enable_compression {
                    self.compression_engine.decompress(&compressed_data)?
                } else {
                    compressed_data
                };

                let end_time = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos();

                log_debug("Full snapshot restored", &[
                    ("snapshot_id", snapshot_id),
                    ("block_height", &metadata.block_height.to_string()),
                    ("state_root", &metadata.state_root),
                    ("restored_size", &state_data.len().to_string()),
                    ("restore_time_ns", &(end_time - start_time).to_string()),
                ]);

                Ok(state_data)
            }
            SnapshotType::Incremental => {
                // Restore from incremental snapshot
                if let Some(parent_id) = &metadata.parent_snapshot_id {
                    // First restore parent full snapshot
                    let parent_data = self.restore_from_snapshot(parent_id, None)?;
                    
                    // Then apply incremental changes
                    let compressed_changes = self.incremental_snapshots.get_incremental(snapshot_id)?;
                    let changes_data = if self.config.enable_compression {
                        self.compression_engine.decompress(&compressed_changes)?
                    } else {
                        compressed_changes
                    };

                    let changes: Vec<StateChange> = serde_json::from_slice(&changes_data)?;
                    let state_data = self.recovery_engine.apply_incremental_changes(
                        &parent_data,
                        &changes,
                        target_height
                    )?;

                    let end_time = SystemTime::now()
                        .duration_since(UNIX_EPOCH)
                        .unwrap()
                        .as_nanos();

                    log_debug("Incremental snapshot restored", &[
                        ("snapshot_id", snapshot_id),
                        ("parent_id", parent_id),
                        ("block_height", &metadata.block_height.to_string()),
                        ("changes_count", &changes.len().to_string()),
                        ("restored_size", &state_data.len().to_string()),
                        ("restore_time_ns", &(end_time - start_time).to_string()),
                    ]);

                    Ok(state_data)
                } else {
                    Err(anyhow!("Incremental snapshot has no parent: {}", snapshot_id))
                }
            }
        }
    }

    /// Get latest full snapshot
    pub fn get_latest_full_snapshot(&self) -> Result<Option<SnapshotMetadata>> {
        let snapshots = self.snapshots.read().unwrap();
        
        let mut latest_full = None;
        let mut latest_height = 0;
        
        for metadata in snapshots.values() {
            if matches!(metadata.snapshot_type, SnapshotType::Full) && metadata.block_height > latest_height {
                latest_height = metadata.block_height;
                latest_full = Some(metadata.clone());
            }
        }

        Ok(latest_full)
    }

    /// Get latest full snapshot ID
    fn get_latest_full_snapshot_id(&self) -> Option<String> {
        if let Some(metadata) = self.get_latest_full_snapshot().unwrap() {
            Some(metadata.snapshot_id)
        } else {
            None
        }
    }

    /// Get snapshots by height range
    pub fn get_snapshots_by_range(
        &self,
        start_height: u64,
        end_height: u64,
        limit: Option<usize>
    ) -> Result<Vec<SnapshotMetadata>> {
        let snapshots = self.snapshots.read().unwrap();
        
        let mut matching_snapshots: Vec<&SnapshotMetadata> = snapshots
            .values()
            .filter(|m| m.block_height >= start_height && m.block_height <= end_height)
            .collect();

        // Sort by height
        matching_snapshots.sort_by(|a, b| a.block_height.cmp(&b.block_height));

        // Apply limit
        let result = if let Some(limit) = limit {
            matching_snapshots.into_iter().take(limit).cloned().collect()
        } else {
            matching_snapshots.into_iter().cloned().collect()
        };

        Ok(result)
    }

    /// Get snapshot by ID
    pub fn get_snapshot_metadata(&self, snapshot_id: &str) -> Result<Option<SnapshotMetadata>> {
        let snapshots = self.snapshots.read().unwrap();
        Ok(snapshots.get(snapshot_id).cloned())
    }

    /// Delete snapshot
    pub fn delete_snapshot(&mut self, snapshot_id: &str) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get snapshot metadata
        let snapshots = self.snapshots.read().unwrap();
        let metadata = snapshots.get(snapshot_id);

        if metadata.is_none() {
            return Ok(false);
        }

        let metadata = metadata.unwrap();

        // Delete from appropriate storage
        let deleted = match metadata.snapshot_type {
            SnapshotType::Full => {
                self.snapshot_storage.delete_snapshot(snapshot_id)?
            }
            SnapshotType::Incremental => {
                self.incremental_snapshots.delete_incremental(snapshot_id)?
            }
        };

        // Remove from registry
        if deleted {
            let mut snapshots = self.snapshots.write().unwrap();
            snapshots.remove(snapshot_id);
            self.total_snapshots = self.total_snapshots.saturating_sub(1);
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Snapshot deleted", &[
            ("snapshot_id", snapshot_id),
            ("snapshot_type", &format!("{:?}", metadata.snapshot_type)),
            ("deleted", &deleted.to_string()),
            ("deletion_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(deleted)
    }

    /// Get snapshot statistics
    pub fn get_statistics(&self) -> Result<SnapshotStatistics> {
        let snapshots = self.snapshots.read().unwrap();
        
        let full_snapshots = snapshots.values()
            .filter(|m| matches!(m.snapshot_type, SnapshotType::Full))
            .count();
        
        let incremental_snapshots = snapshots.values()
            .filter(|m| matches!(m.snapshot_type, SnapshotType::Incremental))
            .count();

        let total_original_size = snapshots.values()
            .map(|m| m.original_size)
            .sum();
        
        let total_compressed_size = snapshots.values()
            .map(|m| m.compressed_size)
            .sum();

        let avg_compression_ratio = if total_original_size > 0 {
            total_compressed_size as f64 / total_original_size as f64
        } else {
            1.0
        };

        Ok(SnapshotStatistics {
            total_snapshots: self.total_snapshots,
            full_snapshots,
            incremental_snapshots,
            total_original_size,
            total_compressed_size,
            avg_compression_ratio,
            last_full_snapshot_height: self.last_full_snapshot_height,
            snapshot_interval: self.config.snapshot_interval,
            incremental_interval: self.config.incremental_interval,
            enable_compression: self.config.enable_compression,
            compression_algorithm: format!("{:?}", self.config.compression_algorithm),
            enable_incremental: self.config.enable_incremental,
            storage_backend: format!("{:?}", self.config.storage_backend),
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Cleanup old snapshots
    fn cleanup_old_snapshots(&mut self) -> Result<()> {
        let snapshots = self.snapshots.read().unwrap();
        
        if snapshots.len() <= self.config.max_snapshots {
            return Ok(());
        }

        // Sort snapshots by creation time
        let mut sorted_snapshots: Vec<_> = snapshots.values().collect();
        sorted_snapshots.sort_by(|a, b| a.created_at.cmp(&b.created_at));

        // Remove oldest snapshots
        let to_remove = sorted_snapshots.len() - self.config.max_snapshots;
        for i in 0..to_remove {
            let snapshot = &sorted_snapshots[i];
            
            match snapshot.snapshot_type {
                SnapshotType::Full => {
                    self.snapshot_storage.delete_snapshot(&snapshot.snapshot_id)?;
                }
                SnapshotType::Incremental => {
                    self.incremental_snapshots.delete_incremental(&snapshot.snapshot_id)?;
                }
            }
        }

        let mut snapshots = self.snapshots.write().unwrap();
        for i in 0..to_remove {
            let snapshot = &sorted_snapshots[i];
            snapshots.remove(&snapshot.snapshot_id);
        }

        log_info("Old snapshots cleaned up", &[
            ("removed_count", &to_remove.to_string()),
            ("retained_count", &(snapshots.len() - to_remove).to_string()),
        ]);

        Ok(())
    }

    /// Reset snapshot system
    pub fn reset(&mut self) -> Result<()> {
        self.snapshot_storage.reset()?;
        self.incremental_snapshots.reset()?;
        self.state_root_tracker.reset()?;
        {
            let mut snapshots = self.snapshots.write().unwrap();
            snapshots.clear();
        }
        self.total_snapshots = 0;
        self.last_full_snapshot_height = 0;

        log_info("Snapshot system reset", &[]);
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SnapshotStatistics {
    pub total_snapshots: u64,
    pub full_snapshots: usize,
    pub incremental_snapshots: usize,
    pub total_original_size: usize,
    pub total_compressed_size: usize,
    pub avg_compression_ratio: f64,
    pub last_full_snapshot_height: u64,
    pub snapshot_interval: u64,
    pub incremental_interval: u64,
    pub enable_compression: bool,
    pub compression_algorithm: String,
    pub enable_incremental: bool,
    pub storage_backend: String,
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
    fn test_full_snapshot_creation() {
        let config = SnapshotConfig {
            snapshot_interval: 10,
            max_snapshots: 100,
            enable_compression: true,
            compression_algorithm: CompressionAlgorithm::Zstd,
            enable_incremental: true,
            incremental_interval: 1,
            storage_backend: StorageBackend::Memory,
            enable_recovery: true,
        };

        let mut system = SnapshotSystem::new(config).unwrap();

        let state_data = b"test state data for full snapshot";
        let result = system.create_full_snapshot(100, "test_root_123", state_data).unwrap();

        assert!(result.success);
        assert!(!result.snapshot_id.is_empty());
        assert_eq!(result.block_height, 100);
        assert_eq!(result.state_root, "test_root_123");
        assert_eq!(result.original_size, state_data.len());
        assert!(result.compressed_size < result.original_size); // Should be compressed
        assert!(result.compression_ratio < 1.0);
    }

    #[test]
    fn test_incremental_snapshot_creation() {
        let config = SnapshotConfig {
            enable_incremental: true,
            incremental_interval: 1,
            ..Default::default()
        };

        let mut system = SnapshotSystem::new(config).unwrap();

        let changes = vec![
            StateChange {
                key: "test_key".to_string(),
                old_value: None,
                new_value: b"new_value".to_vec(),
                change_type: ChangeType::Create,
                timestamp: 1234567890,
            }
        ];

        let result = system.create_incremental_snapshot(101, "test_root_456", &changes).unwrap();

        assert!(result.success);
        assert!(!result.snapshot_id.is_empty());
        assert_eq!(result.block_height, 101);
        assert_eq!(result.state_root, "test_root_456");
        assert_eq!(result.original_size, serde_json::to_vec(&changes).unwrap().len());
    }

    #[test]
    fn test_snapshot_restoration() {
        let config = SnapshotConfig::default();
        let mut system = SnapshotSystem::new(config).unwrap();

        // Create full snapshot
        let state_data = b"test state data for restoration";
        let snapshot_result = system.create_full_snapshot(100, "test_root_789", state_data).unwrap();

        // Restore from snapshot
        let restored_data = system.restore_from_snapshot(&snapshot_result.snapshot_id, None).unwrap();

        assert_eq!(restored_data, state_data);
    }

    #[test]
    fn test_snapshot_cleanup() {
        let config = SnapshotConfig {
            max_snapshots: 2,
            ..Default::default()
        };

        let mut system = SnapshotSystem::new(config).unwrap();

        // Create 3 snapshots (should trigger cleanup)
        let _ = system.create_full_snapshot(100, "root1", b"data1").unwrap();
        let _ = system.create_full_snapshot(101, "root2", b"data2").unwrap();
        let _ = system.create_full_snapshot(102, "root3", b"data3").unwrap();

        // Should have only 2 snapshots (max limit)
        let stats = system.get_statistics().unwrap();
        assert_eq!(stats.total_snapshots, 2);
    }
}
