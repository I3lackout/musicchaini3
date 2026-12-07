//! Append-only Event Log - Immutable, content-addressed.
//!
//! This implements production-grade event logging with:
//! - Append-only immutable storage
//! - Content-addressable event storage
//! - Cryptographic event chaining
//! - Tamper-evident ground truth
//!
//! # Event Structure
//! Each event contains:
//! - pre_state_hash: Hash of state before transition
//! - post_state_hash: Hash of state after transition
//! - transition_root: Root hash of transition data
//! - signatures: Validator signatures
//! - event_hash: Hash of complete event
//!
//! # Performance Goals
//! - Append: < 5ms
//! - Lookup: < 10ms
//! - Verification: < 20ms
//! - Storage: < 100MB for 100k events

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export event log modules
pub mod event_storage;
pub mod cryptographic_chaining;
pub mod tamper_evidence;
pub mod content_addressing;

use event_storage::EventStorage;
use cryptographic_chaining::CryptographicChaining;
use tamper_evidence::TamperEvidence;
use content_addressing::ContentAddressing;

// Event log configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventLogConfig {
    pub storage_backend: StorageBackend,
    pub enable_compression: bool,
    pub enable_encryption: bool,
    pub max_event_size: usize,
    pub chain_id: String,
    pub retention_days: u64,
    pub enable_content_addressing: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum StorageBackend {
    RocksDB,
    LMDB,
    Memory,
}

// Event entry
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventEntry {
    pub event_id: String,
    pub pre_state_hash: String,
    pub post_state_hash: String,
    pub transition_root: String,
    pub signatures: HashMap<String, Vec<u8>>,  // validator_id -> signature
    pub event_hash: String,
    pub previous_event_hash: String,
    pub timestamp: u64,
    pub chain_id: String,
    pub metadata: HashMap<String, String>,
}

// Event chain
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventChain {
    pub chain_id: String,
    pub genesis_hash: String,
    pub latest_hash: String,
    pub total_events: u64,
    pub created_at: u64,
    pub last_updated: u64,
}

// Event proof
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventProof {
    pub event_hash: String,
    pub chain_proof: Vec<String>,
    pub tamper_evidence: TamperEvidence,
    pub verification_time_ns: u64,
}

// Main event log engine
pub struct EventLogEngine {
    config: EventLogConfig,
    event_storage: Arc<EventStorage>,
    cryptographic_chaining: Arc<CryptographicChaining>,
    tamper_evidence: Arc<TamperEvidence>,
    content_addressing: Arc<ContentAddressing>,
    event_chains: Arc<RwLock<HashMap<String, EventChain>>>,
    total_events: u64,
}

impl EventLogEngine {
    /// Create new event log engine
    pub fn new(config: EventLogConfig) -> Result<Self> {
        let event_storage = Arc::new(EventStorage::new(&config)?);
        let cryptographic_chaining = Arc::new(CryptographicChaining::new(&config)?);
        let tamper_evidence = Arc::new(TamperEvidence::new(&config)?);
        let content_addressing = Arc::new(ContentAddressing::new(&config)?);

        Ok(Self {
            config,
            event_storage,
            cryptographic_chaining,
            tamper_evidence,
            content_addressing,
            event_chains: Arc::new(RwLock::new(HashMap::new())),
            total_events: 0,
        })
    }

    /// Append event to log
    pub fn append_event(
        &mut self,
        pre_state_hash: &str,
        post_state_hash: &str,
        transition_root: &str,
        signatures: HashMap<String, Vec<u8>>
    ) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get previous event hash
        let previous_event_hash = self.get_latest_event_hash(&self.config.chain_id)?;

        // Create event entry
        let event_id = format!("event_{}", start_time);
        let event_hash = self.compute_event_hash(
            pre_state_hash,
            post_state_hash,
            transition_root,
            &previous_event_hash,
            &signatures,
            start_time
        )?;

        let event_entry = EventEntry {
            event_id: event_id.clone(),
            pre_state_hash: pre_state_hash.to_string(),
            post_state_hash: post_state_hash.to_string(),
            transition_root: transition_root.to_string(),
            signatures,
            event_hash: event_hash.clone(),
            previous_event_hash,
            timestamp: start_time / 1_000_000_000,
            chain_id: self.config.chain_id.clone(),
            metadata: HashMap::new(),
        };

        // Store event
        if self.config.enable_content_addressing {
            self.content_addressing.store_event(&event_entry)?;
        } else {
            self.event_storage.store_event(&event_entry)?;
        }

        // Update cryptographic chain
        self.cryptographic_chaining.append_to_chain(&event_entry)?;

        // Update event chain metadata
        self.update_event_chain(&event_entry)?;

        self.total_events += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Event appended", &[
            ("event_id", &event_id),
            ("event_hash", &event_hash),
            ("pre_state_hash", pre_state_hash),
            ("post_state_hash", post_state_hash),
            ("append_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(event_id)
    }

    /// Get event by hash
    pub fn get_event(&self, event_hash: &str) -> Result<Option<EventEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let event = if self.config.enable_content_addressing {
            self.content_addressing.get_event(event_hash)?
        } else {
            self.event_storage.get_event(event_hash)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Event retrieved", &[
            ("event_hash", event_hash),
            ("found", &event.is_some().to_string()),
            ("lookup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(event)
    }

    /// Get events by state hash
    pub fn get_events_by_state_hash(
        &self,
        state_hash: &str,
        limit: Option<usize>
    ) -> Result<Vec<EventEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let events = if self.config.enable_content_addressing {
            self.content_addressing.get_events_by_state_hash(state_hash, limit)?
        } else {
            self.event_storage.get_events_by_state_hash(state_hash, limit)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Events by state hash retrieved", &[
            ("state_hash", state_hash),
            ("event_count", &events.len().to_string()),
            ("lookup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(events)
    }

    /// Get events by transition root
    pub fn get_events_by_transition_root(
        &self,
        transition_root: &str,
        limit: Option<usize>
    ) -> Result<Vec<EventEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let events = if self.config.enable_content_addressing {
            self.content_addressing.get_events_by_transition_root(transition_root, limit)?
        } else {
            self.event_storage.get_events_by_transition_root(transition_root, limit)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Events by transition root retrieved", &[
            ("transition_root", transition_root),
            ("event_count", &events.len().to_string()),
            ("lookup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(events)
    }

    /// Get events by validator
    pub fn get_events_by_validator(
        &self,
        validator_id: &str,
        limit: Option<usize>
    ) -> Result<Vec<EventEntry>> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let events = if self.config.enable_content_addressing {
            self.content_addressing.get_events_by_validator(validator_id, limit)?
        } else {
            self.event_storage.get_events_by_validator(validator_id, limit)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Events by validator retrieved", &[
            ("validator_id", validator_id),
            ("event_count", &events.len().to_string()),
            ("lookup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(events)
    }

    /// Get latest event hash
    pub fn get_latest_event_hash(&self, chain_id: &str) -> Result<String> {
        let chains = self.event_chains.read().unwrap();
        
        match chains.get(chain_id) {
            Some(chain) => Ok(chain.latest_hash.clone()),
            None => Ok(String::new()),
        }
    }

    /// Generate event proof
    pub fn generate_event_proof(&self, event_hash: &str) -> Result<EventProof> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get event
        let event = self.get_event(event_hash)?;
        if event.is_none() {
            return Err(anyhow!("Event not found: {}", event_hash));
        }

        let event_entry = event.unwrap();

        // Generate cryptographic chain proof
        let chain_proof = self.cryptographic_chaining.generate_chain_proof(&event_entry)?;

        // Generate tamper evidence
        let tamper_evidence = self.tamper_evidence.generate_evidence(&event_entry)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let proof = EventProof {
            event_hash: event_hash.to_string(),
            chain_proof,
            tamper_evidence,
            verification_time_ns: end_time - start_time,
        };

        log_debug("Event proof generated", &[
            ("event_hash", event_hash),
            ("proof_length", &chain_proof.len().to_string()),
            ("verification_time_ns", &proof.verification_time_ns.to_string()),
        ]);

        Ok(proof)
    }

    /// Verify event proof
    pub fn verify_event_proof(&self, proof: &EventProof) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Verify cryptographic chain
        let chain_valid = self.cryptographic_chaining.verify_chain_proof(&proof.chain_proof)?;

        // Verify tamper evidence
        let tamper_valid = self.tamper_evidence.verify_evidence(&proof.tamper_evidence)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = chain_valid && tamper_valid;

        log_debug("Event proof verified", &[
            ("event_hash", &proof.event_hash),
            ("is_valid", &is_valid.to_string()),
            ("verification_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(is_valid)
    }

    /// Verify chain integrity
    pub fn verify_chain_integrity(&self, chain_id: &str) -> Result<bool> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get all events for chain
        let events = self.get_all_events(chain_id, None)?;
        if events.is_empty() {
            return Ok(true); // Empty chain is valid
        }

        // Verify cryptographic chain
        let chain_valid = self.cryptographic_chaining.verify_chain_integrity(&events)?;

        // Verify tamper evidence
        let tamper_valid = self.tamper_evidence.verify_chain_integrity(&events)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = chain_valid && tamper_valid;

        log_debug("Chain integrity verified", &[
            ("chain_id", chain_id),
            ("event_count", &events.len().to_string()),
            ("is_valid", &is_valid.to_string()),
            ("verification_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(is_valid)
    }

    /// Get all events for chain
    pub fn get_all_events(
        &self,
        chain_id: &str,
        limit: Option<usize>
    ) -> Result<Vec<EventEntry>> {
        if self.config.enable_content_addressing {
            self.content_addressing.get_all_events(chain_id, limit)
        } else {
            self.event_storage.get_all_events(chain_id, limit)
        }
    }

    /// Get event statistics
    pub fn get_statistics(&self) -> Result<EventLogStatistics> {
        let chains = self.event_chains.read().unwrap();
        
        Ok(EventLogStatistics {
            total_events: self.total_events,
            total_chains: chains.len(),
            storage_backend: format!("{:?}", self.config.storage_backend),
            enable_compression: self.config.enable_compression,
            enable_encryption: self.config.enable_encryption,
            enable_content_addressing: self.config.enable_content_addressing,
            max_event_size: self.config.max_event_size,
            chain_id: self.config.chain_id.clone(),
            retention_days: self.config.retention_days,
            storage_size_bytes: if self.config.enable_content_addressing {
                self.content_addressing.get_storage_size()?
            } else {
                self.event_storage.get_storage_size()?
            },
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Cleanup expired events
    pub fn cleanup_expired_events(&mut self) -> Result<usize> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let cutoff_time = start_time - (self.config.retention_days * 24 * 60 * 60 * 1_000_000_000);

        let cleaned_count = if self.config.enable_content_addressing {
            self.content_addressing.cleanup_expired_events(cutoff_time)?
        } else {
            self.event_storage.cleanup_expired_events(cutoff_time)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Expired events cleaned up", &[
            ("cleaned_count", &cleaned_count.to_string()),
            ("cleanup_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(cleaned_count)
    }

    /// Compute event hash
    fn compute_event_hash(
        &self,
        pre_state_hash: &str,
        post_state_hash: &str,
        transition_root: &str,
        previous_event_hash: &str,
        signatures: &HashMap<String, Vec<u8>>,
        timestamp: u64
    ) -> Result<String> {
        let event_data = serde_json::json!({
            "pre_state_hash": pre_state_hash,
            "post_state_hash": post_state_hash,
            "transition_root": transition_root,
            "previous_event_hash": previous_event_hash,
            "signatures": signatures,
            "timestamp": timestamp,
            "chain_id": self.config.chain_id,
        });

        let event_json = serde_json::to_string(&event_data);
        Ok(blake3::hash(event_json.as_bytes()))
    }

    /// Update event chain metadata
    fn update_event_chain(&mut self, event: &EventEntry) -> Result<()> {
        let mut chains = self.event_chains.write().unwrap();
        
        let chain = chains.entry(event.chain_id.clone())
            .or_insert_with(|| EventChain {
                chain_id: event.chain_id.clone(),
                genesis_hash: event.event_hash.clone(),
                latest_hash: event.event_hash.clone(),
                total_events: 0,
                created_at: event.timestamp,
                last_updated: event.timestamp,
            });

        chain.latest_hash = event.event_hash.clone();
        chain.total_events += 1;
        chain.last_updated = event.timestamp;

        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventLogStatistics {
    pub total_events: u64,
    pub total_chains: usize,
    pub storage_backend: String,
    pub enable_compression: bool,
    pub enable_encryption: bool,
    pub enable_content_addressing: bool,
    pub max_event_size: usize,
    pub chain_id: String,
    pub retention_days: u64,
    pub storage_size_bytes: u64,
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
    fn test_event_appending() {
        let config = EventLogConfig {
            storage_backend: StorageBackend::Memory,
            enable_compression: false,
            enable_encryption: false,
            max_event_size: 1024 * 64, // 64KB
            chain_id: "test_chain".to_string(),
            retention_days: 30,
            enable_content_addressing: false,
        };

        let mut engine = EventLogEngine::new(config).unwrap();

        let pre_state_hash = "pre_hash_123";
        let post_state_hash = "post_hash_456";
        let transition_root = "transition_root_789";
        let mut signatures = HashMap::new();
        signatures.insert("validator1".to_string(), b"signature1".to_vec());

        let event_id = engine.append_event(
            pre_state_hash,
            post_state_hash,
            transition_root,
            signatures
        ).unwrap();

        assert!(!event_id.is_empty());
        assert_eq!(engine.total_events, 1);
    }

    #[test]
    fn test_event_retrieval() {
        let config = EventLogConfig::default();
        let mut engine = EventLogEngine::new(config).unwrap();

        // Append an event first
        let pre_state_hash = "pre_hash_123";
        let post_state_hash = "post_hash_456";
        let transition_root = "transition_root_789";
        let mut signatures = HashMap::new();
        signatures.insert("validator1".to_string(), b"signature1".to_vec());

        let event_id = engine.append_event(
            pre_state_hash,
            post_state_hash,
            transition_root,
            signatures
        ).unwrap();

        // Retrieve the event
        let event = engine.get_event(&event_id).unwrap();
        assert!(event.is_some());
        
        let event_entry = event.unwrap();
        assert_eq!(event_entry.pre_state_hash, pre_state_hash);
        assert_eq!(event_entry.post_state_hash, post_state_hash);
        assert_eq!(event_entry.transition_root, transition_root);
    }

    #[test]
    fn test_chain_integrity() {
        let config = EventLogConfig::default();
        let mut engine = EventLogEngine::new(config).unwrap();

        // Append multiple events
        for i in 1..=5 {
            let pre_hash = format!("pre_hash_{}", i);
            let post_hash = format!("post_hash_{}", i);
            let transition_root = format!("transition_root_{}", i);
            let mut signatures = HashMap::new();
            signatures.insert("validator1".to_string(), format!("signature_{}", i).as_bytes().to_vec());

            let _ = engine.append_event(&pre_hash, &post_hash, &transition_root, signatures).unwrap();
        }

        // Verify chain integrity
        let is_valid = engine.verify_chain_integrity("test_chain").unwrap();
        assert!(is_valid);
    }
}
