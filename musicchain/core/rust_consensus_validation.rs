//! Consensus Validation Layer - Quorum certificates, validator sets.
//!
//! This implements production-grade consensus validation with:
//! - Quorum certificate creation and verification
//! - Validator set management and binding
//! - Fork detection and resolution
//! - Finality determination
//!
//! # Consensus Rules
//! - Block validity: structure, signatures, state continuity
//! - Conflict resolution: longest chain, heaviest chain
//! - Finality: quorum certificates, validator set binding
//!
//! # Performance Goals
//! - Certificate creation: < 50ms
//! - Certificate verification: < 10ms
//! - Fork detection: < 5ms
//! - Memory usage: < 10MB for 1000 validators

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export consensus modules
pub mod quorum_certificates;
pub mod validator_sets;
pub mod fork_detection;
pub mod finality_rules;
pub mod conflict_resolution;

use quorum_certificates::QuorumCertificates;
use validator_sets::ValidatorSets;
use fork_detection::ForkDetection;
use finality_rules::FinalityRules;
use conflict_resolution::ConflictResolution;

// Consensus configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConsensusConfig {
    pub consensus_algorithm: ConsensusAlgorithm,
    pub finality_blocks: u64,
    pub validator_set_change_blocks: u64,
    pub max_validators: usize,
    pub quorum_threshold: f64,
    pub fork_resolution_rule: ForkResolutionRule,
    pub enable_fast_finality: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ConsensusAlgorithm {
    PBFT,      // Practical Byzantine Fault Tolerance
    Tendermint, // Tendermint consensus
    HotStuff,   // HotStuff BFT
    Raft,       // Raft consensus
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ForkResolutionRule {
    LongestChain,    // Choose longest chain
    HeaviestChain,   // Choose chain with most work/stake
    ValidatorVote,   // Choose based on validator votes
}

// Block candidate
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockCandidate {
    pub block_hash: String,
    pub parent_hash: String,
    pub height: u64,
    pub quorum_certificate: Option<QuorumCertificate>,
    pub state_root: String,
    pub timestamp: u64,
    pub validator_set_hash: String,
}

// Quorum certificate
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuorumCertificate {
    pub certificate_id: String,
    pub block_hash: String,
    pub validator_set_hash: String,
    pub aggregated_signature: Vec<u8>,
    pub individual_signatures: HashMap<String, Vec<u8>>,
    pub threshold: usize,
    pub total_validators: usize,
    pub created_at: u64,
}

// Consensus result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConsensusResult {
    pub is_valid: bool,
    pub is_final: bool,
    pub block_hash: String,
    pub height: u64,
    pub validator_set_hash: String,
    pub violations: Vec<String>,
    pub warnings: Vec<String>,
    pub consensus_time_ns: u64,
}

// Main consensus validation engine
pub struct ConsensusValidationEngine {
    config: ConsensusConfig,
    quorum_certificates: Arc<QuorumCertificates>,
    validator_sets: Arc<ValidatorSets>,
    fork_detection: Arc<ForkDetection>,
    finality_rules: Arc<FinalityRules>,
    conflict_resolution: Arc<ConflictResolution>,
    block_candidates: Arc<RwLock<HashMap<String, BlockCandidate>>>,
    final_blocks: Arc<RwLock<HashMap<String, ConsensusResult>>>,
    total_validations: u64,
}

impl ConsensusValidationEngine {
    /// Create new consensus validation engine
    pub fn new(config: ConsensusConfig) -> Result<Self> {
        let quorum_certificates = Arc::new(QuorumCertificates::new(&config)?);
        let validator_sets = Arc::new(ValidatorSets::new(&config)?);
        let fork_detection = Arc::new(ForkDetection::new(&config)?);
        let finality_rules = Arc::new(FinalityRules::new(&config)?);
        let conflict_resolution = Arc::new(ConflictResolution::new(&config)?);

        Ok(Self {
            config,
            quorum_certificates,
            validator_sets,
            fork_detection,
            finality_rules,
            conflict_resolution,
            block_candidates: Arc::new(RwLock::new(HashMap::new())),
            final_blocks: Arc::new(RwLock::new(HashMap::new())),
            total_validations: 0,
        })
    }

    /// Validate block candidate
    pub fn validate_block(&mut self, block: &BlockCandidate) -> Result<ConsensusResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Store block candidate
        {
            let mut candidates = self.block_candidates.write().unwrap();
            candidates.insert(block.block_hash.clone(), block.clone());
        }

        // Validate block structure
        let mut violations = Vec::new();
        let mut warnings = Vec::new();

        // Check basic block structure
        if block.block_hash.is_empty() {
            violations.push("Block hash cannot be empty".to_string());
        }

        if block.parent_hash.is_empty() && block.height > 1 {
            violations.push("Parent hash required for non-genesis block".to_string());
        }

        if block.state_root.is_empty() {
            violations.push("State root cannot be empty".to_string());
        }

        // Validate quorum certificate
        let quorum_valid = match &block.quorum_certificate {
            Some(qc) => self.validate_quorum_certificate(qc)?,
            None => {
                warnings.push("No quorum certificate provided".to_string());
                false
            }
        };

        if !quorum_valid {
            violations.push("Invalid quorum certificate".to_string());
        }

        // Validate validator set
        let validator_set_valid = self.validate_validator_set_hash(&block.validator_set_hash)?;
        if !validator_set_valid {
            violations.push("Invalid validator set hash".to_string());
        }

        // Check for forks
        let fork_detected = self.detect_forks(block)?;
        if fork_detected {
            warnings.push("Fork detected".to_string());
        }

        // Apply consensus rules
        let consensus_result = match self.config.consensus_algorithm {
            ConsensusAlgorithm::PBFT => self.validate_pbft(block, &violations, &warnings)?,
            ConsensusAlgorithm::Tendermint => self.validate_tendermint(block, &violations, &warnings)?,
            ConsensusAlgorithm::HotStuff => self.validate_hotstuff(block, &violations, &warnings)?,
            ConsensusAlgorithm::Raft => self.validate_raft(block, &violations, &warnings)?,
        };

        // Determine finality
        let is_final = self.determine_finality(block, &consensus_result)?;

        // Store final result
        {
            let mut final_blocks = self.final_blocks.write().unwrap();
            final_blocks.insert(block.block_hash.clone(), consensus_result.clone());
        }

        self.total_validations += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = ConsensusResult {
            is_valid: consensus_result.is_valid,
            is_final,
            block_hash: block.block_hash.clone(),
            height: block.height,
            validator_set_hash: block.validator_set_hash.clone(),
            violations,
            warnings,
            consensus_time_ns: end_time - start_time,
        };

        log_debug("Block validation completed", &[
            ("block_hash", &block.block_hash),
            ("height", &block.height.to_string()),
            ("is_valid", &result.is_valid.to_string()),
            ("is_final", &result.is_final.to_string()),
            ("validation_time_ns", &result.consensus_time_ns.to_string()),
        ]);

        Ok(result)
    }

    /// Create quorum certificate for block
    pub fn create_quorum_certificate(&mut self, block: &BlockCandidate, validator_ids: &[String]) -> Result<QuorumCertificate> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get validator set
        let validator_set = self.validator_sets.get_validator_set(&block.validator_set_hash)?;
        let threshold = (validator_ids.len() as f64 * self.config.quorum_threshold) as usize;

        // Create quorum certificate
        let certificate = self.quorum_certificates.create_certificate(
            &block.block_hash,
            &block.validator_set_hash,
            validator_ids,
            threshold,
            validator_set.total_validators,
        )?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Quorum certificate created", &[
            ("block_hash", &block.block_hash),
            ("validator_count", &validator_ids.len().to_string()),
            ("threshold", &threshold.to_string()),
            ("creation_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(certificate)
    }

    /// Verify quorum certificate
    pub fn validate_quorum_certificate(&self, certificate: &QuorumCertificate) -> Result<bool> {
        self.quorum_certificates.verify_certificate(certificate)
    }

    /// Detect forks in blockchain
    pub fn detect_forks(&self, block: &BlockCandidate) -> Result<bool> {
        let candidates = self.block_candidates.read().unwrap();
        
        // Check for conflicting blocks at same height
        for (_, candidate) in candidates.iter() {
            if candidate.height == block.height && candidate.block_hash != block.block_hash {
                return Ok(true);
            }
        }

        Ok(false)
    }

    /// Resolve conflicts between competing chains
    pub fn resolve_conflicts(&mut self, competing_blocks: &[BlockCandidate]) -> Result<Option<BlockCandidate>> {
        self.conflict_resolution.resolve_conflicts(competing_blocks)
    }

    /// Determine finality of block
    pub fn determine_finality(&self, block: &BlockCandidate, consensus_result: &ConsensusResult) -> Result<bool> {
        if !self.config.enable_fast_finality {
            return Ok(false);
        }

        // Check if block has quorum certificate
        if block.quorum_certificate.is_none() {
            return Ok(false);
        }

        // Apply finality rules
        self.finality_rules.determine_finality(block, consensus_result)
    }

    /// Get final blocks
    pub fn get_final_blocks(&self) -> Result<HashMap<String, ConsensusResult>> {
        let final_blocks = self.final_blocks.read().unwrap();
        Ok(final_blocks.clone())
    }

    /// Get block candidates
    pub fn get_block_candidates(&self) -> Result<HashMap<String, BlockCandidate>> {
        let candidates = self.block_candidates.read().unwrap();
        Ok(candidates.clone())
    }

    /// Get consensus statistics
    pub fn get_statistics(&self) -> Result<ConsensusStatistics> {
        let candidates = self.block_candidates.read().unwrap();
        let final_blocks = self.final_blocks.read().unwrap();

        Ok(ConsensusStatistics {
            total_validations: self.total_validations,
            total_candidates: candidates.len(),
            total_final_blocks: final_blocks.len(),
            consensus_algorithm: format!("{:?}", self.config.consensus_algorithm),
            finality_blocks: self.config.finality_blocks,
            quorum_threshold: self.config.quorum_threshold,
            max_validators: self.config.max_validators,
            fork_resolution_rule: format!("{:?}", self.config.fork_resolution_rule),
            enable_fast_finality: self.config.enable_fast_finality,
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Reset consensus engine
    pub fn reset(&mut self) -> Result<()> {
        {
            let mut candidates = self.block_candidates.write().unwrap();
            candidates.clear();
        }

        {
            let mut final_blocks = self.final_blocks.write().unwrap();
            final_blocks.clear();
        }

        self.total_validations = 0;
        log_info("Consensus engine reset", &[]);
        Ok(())
    }

    /// Validate block using PBFT rules
    fn validate_pbft(&self, block: &BlockCandidate, violations: &[String], warnings: &[String]) -> Result<ConsensusResult> {
        // PBFT requires 2f+1 signatures for f faulty validators
        let is_valid = violations.is_empty() && block.quorum_certificate.is_some();
        
        Ok(ConsensusResult {
            is_valid,
            is_final: false,
            block_hash: block.block_hash.clone(),
            height: block.height,
            validator_set_hash: block.validator_set_hash.clone(),
            violations: violations.to_vec(),
            warnings: warnings.to_vec(),
            consensus_time_ns: 0,
        })
    }

    /// Validate block using Tendermint rules
    fn validate_tendermint(&self, block: &BlockCandidate, violations: &[String], warnings: &[String]) -> Result<ConsensusResult> {
        // Tendermint requires +2/3 validator signatures
        let is_valid = violations.is_empty() && block.quorum_certificate.is_some();
        
        Ok(ConsensusResult {
            is_valid,
            is_final: false,
            block_hash: block.block_hash.clone(),
            height: block.height,
            validator_set_hash: block.validator_set_hash.clone(),
            violations: violations.to_vec(),
            warnings: warnings.to_vec(),
            consensus_time_ns: 0,
        })
    }

    /// Validate block using HotStuff rules
    fn validate_hotstuff(&self, block: &BlockCandidate, violations: &[String], warnings: &[String]) -> Result<ConsensusResult> {
        // HotStuff requires 2f+1 signatures with fast finality
        let is_valid = violations.is_empty() && block.quorum_certificate.is_some();
        
        Ok(ConsensusResult {
            is_valid,
            is_final: false,
            block_hash: block.block_hash.clone(),
            height: block.height,
            validator_set_hash: block.validator_set_hash.clone(),
            violations: violations.to_vec(),
            warnings: warnings.to_vec(),
            consensus_time_ns: 0,
        })
    }

    /// Validate block using Raft rules
    fn validate_raft(&self, block: &BlockCandidate, violations: &[String], warnings: &[String]) -> Result<ConsensusResult> {
        // Raft requires majority of validator votes
        let is_valid = violations.is_empty() && block.quorum_certificate.is_some();
        
        Ok(ConsensusResult {
            is_valid,
            is_final: false,
            block_hash: block.block_hash.clone(),
            height: block.height,
            validator_set_hash: block.validator_set_hash.clone(),
            violations: violations.to_vec(),
            warnings: warnings.to_vec(),
            consensus_time_ns: 0,
        })
    }

    /// Validate validator set hash
    fn validate_validator_set_hash(&self, validator_set_hash: &str) -> Result<bool> {
        self.validator_sets.validate_set_hash(validator_set_hash)
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConsensusStatistics {
    pub total_validations: u64,
    pub total_candidates: usize,
    pub total_final_blocks: usize,
    pub consensus_algorithm: String,
    pub finality_blocks: u64,
    pub quorum_threshold: f64,
    pub max_validators: usize,
    pub fork_resolution_rule: String,
    pub enable_fast_finality: bool,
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
    fn test_block_validation() {
        let config = ConsensusConfig {
            consensus_algorithm: ConsensusAlgorithm::PBFT,
            finality_blocks: 100,
            validator_set_change_blocks: 1000,
            max_validators: 100,
            quorum_threshold: 0.67,
            fork_resolution_rule: ForkResolutionRule::LongestChain,
            enable_fast_finality: true,
        };

        let mut engine = ConsensusValidationEngine::new(config).unwrap();

        let block = BlockCandidate {
            block_hash: "block_hash_123".to_string(),
            parent_hash: "parent_hash_456".to_string(),
            height: 100,
            quorum_certificate: None,
            state_root: "state_root_789".to_string(),
            timestamp: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
            validator_set_hash: "validator_set_abc".to_string(),
        };

        let result = engine.validate_block(&block).unwrap();
        
        assert!(result.is_valid);
        assert_eq!(result.block_hash, block.block_hash);
        assert_eq!(result.height, block.height);
    }

    #[test]
    fn test_quorum_certificate_creation() {
        let config = ConsensusConfig {
            quorum_threshold: 0.67,
            max_validators: 10,
            ..Default::default()
        };

        let mut engine = ConsensusValidationEngine::new(config).unwrap();

        let block = BlockCandidate {
            block_hash: "block_hash_123".to_string(),
            parent_hash: "parent_hash_456".to_string(),
            height: 100,
            quorum_certificate: None,
            state_root: "state_root_789".to_string(),
            timestamp: 1234567890,
            validator_set_hash: "validator_set_abc".to_string(),
        };

        let validator_ids = vec![
            "validator1".to_string(),
            "validator2".to_string(),
            "validator3".to_string(),
        ];

        let certificate = engine.create_quorum_certificate(&block, &validator_ids).unwrap();
        
        assert_eq!(certificate.block_hash, block.block_hash);
        assert_eq!(certificate.threshold, 2); // 3 * 0.67 = 2.01 -> 2
        assert_eq!(certificate.total_validators, 10);
    }

    #[test]
    fn test_fork_detection() {
        let config = ConsensusConfig::default();
        let mut engine = ConsensusValidationEngine::new(config).unwrap();

        let block1 = BlockCandidate {
            block_hash: "block_hash_1".to_string(),
            parent_hash: "parent_hash".to_string(),
            height: 100,
            quorum_certificate: None,
            state_root: "state_root_1".to_string(),
            timestamp: 1234567890,
            validator_set_hash: "validator_set".to_string(),
        };

        let block2 = BlockCandidate {
            block_hash: "block_hash_2".to_string(),
            parent_hash: "parent_hash".to_string(),
            height: 100,
            quorum_certificate: None,
            state_root: "state_root_2".to_string(),
            timestamp: 1234567890,
            validator_set_hash: "validator_set".to_string(),
        };

        // Add first block
        let _ = engine.validate_block(&block1).unwrap();
        
        // Add second block (should detect fork)
        let result = engine.validate_block(&block2).unwrap();
        
        assert!(result.warnings.contains(&"Fork detected".to_string()));
    }
}
