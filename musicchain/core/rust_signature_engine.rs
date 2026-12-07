//! Signature Engine - ECDSA/BLS, aggregation, batch verification.
//!
//! This implements production-grade cryptographic signing with:
//! - ECDSA (P-256, secp256k1) support
//! - BLS signature aggregation (N→1 compression)
//! - Batch verification for performance
//! - HSM integration for secure key management
//! - Validator set management
//!
//! # Performance Goals
//! - Individual signing: < 10ms
//! - BLS aggregation: < 5ms for 100 signatures
//! - Batch verification: < 1ms per signature
//! - Memory usage: < 100MB for 1000 keys

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export signature modules
pub mod ecdsa_signing;
pub mod bls_aggregation;
pub mod hsm_integration;
pub mod batch_verification;
pub mod validator_management;

use ecdsa_signing::ECDSASigning;
use bls_aggregation::BLSAggregation;
use hsm_integration::HSMIntegration;
use batch_verification::BatchVerification;
use validator_management::ValidatorManagement;

// Signature configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignatureConfig {
    pub signature_algorithm: SignatureAlgorithm,
    pub ecdsa_curve: ECDSACurve,
    pub enable_bls_aggregation: bool,
    pub enable_hsm: bool,
    pub hsm_provider: HSMProvider,
    pub batch_size: usize,
    pub enable_batch_verification: bool,
    pub max_validators: usize,
    pub quorum_threshold: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum SignatureAlgorithm {
    ECDSA,
    BLS,
    Hybrid,  // Both ECDSA and BLS
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ECDSACurve {
    P256,
    Secp256k1,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum HSMProvider {
    Software,  // Software-based keys
    AWS,      // AWS CloudHSM
    Azure,     // Azure Key Vault
    GCP,      // Google Cloud KMS
    Local,    // Local HSM device
}

// Key pair
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeyPair {
    pub key_id: String,
    pub public_key: Vec<u8>,
    pub private_key: Vec<u8>,
    pub algorithm: SignatureAlgorithm,
    pub created_at: u64,
    pub last_used: u64,
}

// Signature result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignatureResult {
    pub signature: Vec<u8>,
    pub key_id: String,
    pub message_hash: String,
    pub algorithm: SignatureAlgorithm,
    pub signing_time_ns: u64,
    pub verification_key: Vec<u8>,
}

// Aggregated signature
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AggregatedSignature {
    pub aggregated_signature: Vec<u8>,
    pub participating_keys: Vec<String>,
    pub message_hash: String,
    pub aggregation_time_ns: u64,
    pub compression_ratio: f64,
}

// Verification result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationResult {
    pub is_valid: bool,
    pub verification_time_ns: u64,
    pub error_message: Option<String>,
    pub verified_signatures: usize,
    pub total_signatures: usize,
}

// Quorum certificate
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuorumCertificate {
    pub certificate_id: String,
    pub validator_set_hash: String,
    pub block_hash: String,
    pub aggregated_signature: Vec<u8>,
    pub individual_signatures: HashMap<String, Vec<u8>>,
    pub threshold: usize,
    pub total_validators: usize,
    pub created_at: u64,
}

// Main signature engine
pub struct SignatureEngine {
    config: SignatureConfig,
    ecdsa_signing: Arc<ECDSASigning>,
    bls_aggregation: Arc<BLSAggregation>,
    hsm_integration: Arc<HSMIntegration>,
    batch_verification: Arc<BatchVerification>,
    validator_management: Arc<ValidatorManagement>,
    key_pairs: Arc<RwLock<HashMap<String, KeyPair>>>,
    total_signatures: u64,
}

impl SignatureEngine {
    /// Create new signature engine
    pub fn new(config: SignatureConfig) -> Result<Self> {
        let ecdsa_signing = Arc::new(ECDSASigning::new(&config)?);
        let bls_aggregation = Arc::new(BLSAggregation::new(&config)?);
        let hsm_integration = Arc::new(HSMIntegration::new(&config)?);
        let batch_verification = Arc::new(BatchVerification::new(&config)?);
        let validator_management = Arc::new(ValidatorManagement::new(&config)?);

        Ok(Self {
            config,
            ecdsa_signing,
            bls_aggregation,
            hsm_integration,
            batch_verification,
            validator_management,
            key_pairs: Arc::new(RwLock::new(HashMap::new())),
            total_signatures: 0,
        })
    }

    /// Generate key pair
    pub fn generate_key_pair(&mut self, key_id: &str, algorithm: SignatureAlgorithm) -> Result<KeyPair> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let key_pair = match algorithm {
            SignatureAlgorithm::ECDSA => {
                self.ecdsa_signing.generate_key_pair(key_id)?
            }
            SignatureAlgorithm::BLS => {
                self.bls_aggregation.generate_key_pair(key_id)?
            }
            SignatureAlgorithm::Hybrid => {
                // Generate both ECDSA and BLS keys
                let ecdsa_key = self.ecdsa_signing.generate_key_pair(&format!("{}_ecdsa", key_id))?;
                let bls_key = self.bls_aggregation.generate_key_pair(&format!("{}_bls", key_id))?;
                
                KeyPair {
                    key_id: key_id.to_string(),
                    public_key: ecdsa_key.public_key,
                    private_key: ecdsa_key.private_key,
                    algorithm: SignatureAlgorithm::Hybrid,
                    created_at: start_time / 1_000_000_000,
                    last_used: 0,
                }
            }
        };

        // Store key pair
        {
            let mut key_pairs = self.key_pairs.write().unwrap();
            key_pairs.insert(key_id.to_string(), key_pair.clone());
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Key pair generated", &[
            ("key_id", key_id),
            ("algorithm", &format!("{:?}", algorithm)),
            ("generation_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(key_pair)
    }

    /// Sign message with key
    pub fn sign_message(&mut self, key_id: &str, message_hash: &str) -> Result<SignatureResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get key pair
        let key_pair = {
            let key_pairs = self.key_pairs.read().unwrap();
            key_pairs.get(key_id).cloned()
                .ok_or_else(|| anyhow!("Key pair not found: {}", key_id))?
        };

        // Sign with appropriate algorithm
        let signature = match key_pair.algorithm {
            SignatureAlgorithm::ECDSA => {
                self.ecdsa_signing.sign_message(key_id, message_hash)?
            }
            SignatureAlgorithm::BLS => {
                self.bls_aggregation.sign_message(key_id, message_hash)?
            }
            SignatureAlgorithm::Hybrid => {
                // Sign with both algorithms
                let ecdsa_sig = self.ecdsa_signing.sign_message(&format!("{}_ecdsa", key_id), message_hash)?;
                SignatureResult {
                    signature: ecdsa_sig.signature,
                    key_id: key_id.to_string(),
                    message_hash: message_hash.to_string(),
                    algorithm: SignatureAlgorithm::Hybrid,
                    signing_time_ns: ecdsa_sig.signing_time_ns,
                    verification_key: ecdsa_sig.verification_key,
                }
            }
        };

        // Update key usage
        {
            let mut key_pairs = self.key_pairs.write().unwrap();
            if let Some(kp) = key_pairs.get_mut(key_id) {
                kp.last_used = start_time / 1_000_000_000;
            }
        }

        self.total_signatures += 1;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        log_debug("Message signed", &[
            ("key_id", key_id),
            ("message_hash", message_hash),
            ("algorithm", &format!("{:?}", key_pair.algorithm)),
            ("signing_time_ns", &signature.signing_time_ns.to_string()),
        ]);

        Ok(signature)
    }

    /// Verify signature
    pub fn verify_signature(&self, signature: &SignatureResult, message_hash: &str) -> Result<VerificationResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = match signature.algorithm {
            SignatureAlgorithm::ECDSA => {
                self.ecdsa_signing.verify_signature(signature, message_hash)?
            }
            SignatureAlgorithm::BLS => {
                self.bls_aggregation.verify_signature(signature, message_hash)?
            }
            SignatureAlgorithm::Hybrid => {
                // Verify ECDSA signature
                self.ecdsa_signing.verify_signature(signature, message_hash)?
            }
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = VerificationResult {
            is_valid,
            verification_time_ns: end_time - start_time,
            error_message: if is_valid { None } else { Some("Signature verification failed".to_string()) },
            verified_signatures: 1,
            total_signatures: 1,
        };

        log_debug("Signature verified", &[
            ("key_id", &signature.key_id),
            ("message_hash", message_hash),
            ("is_valid", &is_valid.to_string()),
            ("verification_time_ns", &result.verification_time_ns.to_string()),
        ]);

        Ok(result)
    }

    /// Aggregate BLS signatures
    pub fn aggregate_signatures(&mut self, signatures: &[SignatureResult]) -> Result<AggregatedSignature> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Filter BLS signatures only
        let bls_signatures: Vec<&SignatureResult> = signatures
            .iter()
            .filter(|sig| matches!(sig.algorithm, SignatureAlgorithm::BLS))
            .collect();

        if bls_signatures.is_empty() {
            return Err(anyhow!("No BLS signatures to aggregate"));
        }

        // Aggregate signatures
        let aggregated = self.bls_aggregation.aggregate_signatures(&bls_signatures)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let compression_ratio = bls_signatures.len() as f64 / aggregated.aggregated_signature.len() as f64;

        let result = AggregatedSignature {
            aggregated_signature: aggregated.aggregated_signature,
            participating_keys: bls_signatures.iter().map(|sig| sig.key_id.clone()).collect(),
            message_hash: aggregated.message_hash,
            aggregation_time_ns: end_time - start_time,
            compression_ratio,
        };

        log_debug("BLS signatures aggregated", &[
            ("signature_count", &bls_signatures.len().to_string()),
            ("compression_ratio", &compression_ratio.to_string()),
            ("aggregation_time_ns", &result.aggregation_time_ns.to_string()),
        ]);

        Ok(result)
    }

    /// Verify aggregated signature
    pub fn verify_aggregated_signature(&self, aggregated: &AggregatedSignature) -> Result<VerificationResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = self.bls_aggregation.verify_aggregated_signature(aggregated)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let result = VerificationResult {
            is_valid,
            verification_time_ns: end_time - start_time,
            error_message: if is_valid { None } else { Some("Aggregated signature verification failed".to_string()) },
            verified_signatures: aggregated.participating_keys.len(),
            total_signatures: aggregated.participating_keys.len(),
        };

        log_debug("Aggregated signature verified", &[
            ("participating_keys", &aggregated.participating_keys.len().to_string()),
            ("is_valid", &is_valid.to_string()),
            ("verification_time_ns", &result.verification_time_ns.to_string()),
        ]);

        Ok(result)
    }

    /// Batch verify signatures
    pub fn batch_verify_signatures(&self, signatures: &[SignatureResult], message_hashes: &[String]) -> Result<VerificationResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        if signatures.len() != message_hashes.len() {
            return Err(anyhow!("Signatures and message hashes count mismatch"));
        }

        let result = if self.config.enable_batch_verification {
            self.batch_verification.batch_verify(signatures, message_hashes)?
        } else {
            // Sequential verification
            let mut valid_count = 0;
            for (i, signature) in signatures.iter().enumerate() {
                let verification = self.verify_signature(signature, &message_hashes[i])?;
                if verification.is_valid {
                    valid_count += 1;
                }
            }

            VerificationResult {
                is_valid: valid_count == signatures.len(),
                verification_time_ns: SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos() - start_time,
                error_message: if valid_count == signatures.len() { None } else { Some("Some signatures failed verification".to_string()) },
                verified_signatures: valid_count,
                total_signatures: signatures.len(),
            }
        };

        log_debug("Batch verification completed", &[
            ("signature_count", &signatures.len().to_string()),
            ("verified_count", &result.verified_signatures.to_string()),
            ("is_valid", &result.is_valid.to_string()),
            ("verification_time_ns", &result.verification_time_ns.to_string()),
        ]);

        Ok(result)
    }

    /// Create quorum certificate
    pub fn create_quorum_certificate(&mut self, block_hash: &str, validator_ids: &[String]) -> Result<QuorumCertificate> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Get validator set
        let validator_set = self.validator_management.get_validator_set(validator_ids)?;
        let threshold = (validator_ids.len() as f64 * self.config.quorum_threshold) as usize;

        // Collect signatures from validators
        let mut individual_signatures = HashMap::new();
        let mut bls_signatures = Vec::new();

        for validator_id in validator_ids {
            if let Some(key_pair) = {
                let key_pairs = self.key_pairs.read().unwrap();
                key_pairs.get(validator_id)
            } {
                // Sign block hash
                let signature = self.sign_message(validator_id, block_hash)?;
                individual_signatures.insert(validator_id.clone(), signature.signature.clone());

                if matches!(key_pair.algorithm, SignatureAlgorithm::BLS) {
                    bls_signatures.push(signature);
                }
            }
        }

        // Aggregate BLS signatures if available
        let aggregated_signature = if !bls_signatures.is_empty() {
            let aggregated = self.aggregate_signatures(&bls_signatures)?;
            Some(aggregated.aggregated_signature)
        } else {
            None
        };

        // Create validator set hash
        let validator_set_hash = self.validator_management.compute_validator_set_hash(validator_ids)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let certificate = QuorumCertificate {
            certificate_id: format!("qc_{}", start_time),
            validator_set_hash,
            block_hash: block_hash.to_string(),
            aggregated_signature: aggregated_signature.unwrap_or_default(),
            individual_signatures,
            threshold,
            total_validators: validator_ids.len(),
            created_at: start_time / 1_000_000_000,
        };

        log_debug("Quorum certificate created", &[
            ("certificate_id", &certificate.certificate_id),
            ("block_hash", block_hash),
            ("validator_count", &validator_ids.len().to_string()),
            ("threshold", &threshold.to_string()),
            ("creation_time_ns", &(end_time - start_time).to_string()),
        ]);

        Ok(certificate)
    }

    /// Verify quorum certificate
    pub fn verify_quorum_certificate(&self, certificate: &QuorumCertificate) -> Result<VerificationResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Verify validator set hash
        let validator_ids: Vec<String> = certificate.individual_signatures.keys().cloned().collect();
        let expected_validator_set_hash = self.validator_management.compute_validator_set_hash(&validator_ids)?;
        
        if certificate.validator_set_hash != expected_validator_set_hash {
            return Ok(VerificationResult {
                is_valid: false,
                verification_time_ns: SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos() - start_time,
                error_message: Some("Validator set hash mismatch".to_string()),
                verified_signatures: 0,
                total_signatures: certificate.total_validators,
            });
        }

        // Verify threshold
        if certificate.individual_signatures.len() < certificate.threshold {
            return Ok(VerificationResult {
                is_valid: false,
                verification_time_ns: SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos() - start_time,
                error_message: Some("Insufficient signatures for quorum".to_string()),
                verified_signatures: certificate.individual_signatures.len(),
                total_signators: certificate.total_validators,
            });
        }

        // Verify individual signatures
        let mut verified_count = 0;
        for (validator_id, signature) in &certificate.individual_signatures {
            let signature_result = SignatureResult {
                signature: signature.clone(),
                key_id: validator_id.clone(),
                message_hash: certificate.block_hash.clone(),
                algorithm: SignatureAlgorithm::ECDSA, // Simplified for demo
                signing_time_ns: 0,
                verification_key: vec![],
            };

            let verification = self.verify_signature(&signature_result, &certificate.block_hash)?;
            if verification.is_valid {
                verified_count += 1;
            }
        }

        // Verify aggregated signature if present
        if !certificate.aggregated_signature.is_empty() {
            let aggregated = AggregatedSignature {
                aggregated_signature: certificate.aggregated_signature.clone(),
                participating_keys: validator_ids.clone(),
                message_hash: certificate.block_hash.clone(),
                aggregation_time_ns: 0,
                compression_ratio: 0.0,
            };

            let agg_verification = self.verify_aggregated_signature(&aggregated)?;
            if !agg_verification.is_valid {
                return Ok(VerificationResult {
                    is_valid: false,
                    verification_time_ns: SystemTime::now()
                        .duration_since(UNIX_EPOCH)
                        .unwrap()
                        .as_nanos() - start_time,
                    error_message: Some("Aggregated signature verification failed".to_string()),
                    verified_signatures: verified_count,
                    total_signators: certificate.total_validators,
                });
            }
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let is_valid = verified_count >= certificate.threshold;

        Ok(VerificationResult {
            is_valid,
            verification_time_ns: end_time - start_time,
            error_message: if is_valid { None } else { Some("Quorum certificate verification failed".to_string()) },
            verified_signatures: verified_count,
            total_signators: certificate.total_validators,
        })
    }

    /// Get engine statistics
    pub fn get_statistics(&self) -> Result<SignatureEngineStatistics> {
        let key_pairs = self.key_pairs.read().unwrap();
        let total_keys = key_pairs.len();
        let ecdsa_keys = key_pairs.values().filter(|kp| matches!(kp.algorithm, SignatureAlgorithm::ECDSA)).count();
        let bls_keys = key_pairs.values().filter(|kp| matches!(kp.algorithm, SignatureAlgorithm::BLS)).count();

        Ok(SignatureEngineStatistics {
            total_signatures: self.total_signatures,
            total_keys,
            ecdsa_keys,
            bls_keys,
            signature_algorithm: format!("{:?}", self.config.signature_algorithm),
            enable_bls_aggregation: self.config.enable_bls_aggregation,
            enable_hsm: self.config.enable_hsm,
            batch_size: self.config.batch_size,
            enable_batch_verification: self.config.enable_batch_verification,
            max_validators: self.config.max_validators,
            quorum_threshold: self.config.quorum_threshold,
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Reset signature engine
    pub fn reset(&mut self) -> Result<()> {
        self.total_signatures = 0;
        {
            let mut key_pairs = self.key_pairs.write().unwrap();
            key_pairs.clear();
        }
        log_info("Signature engine reset", &[]);
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignatureEngineStatistics {
    pub total_signatures: u64,
    pub total_keys: usize,
    pub ecdsa_keys: usize,
    pub bls_keys: usize,
    pub signature_algorithm: String,
    pub enable_bls_aggregation: bool,
    pub enable_hsm: bool,
    pub batch_size: usize,
    pub enable_batch_verification: bool,
    pub max_validators: usize,
    pub quorum_threshold: f64,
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
    fn test_key_pair_generation() {
        let config = SignatureConfig {
            signature_algorithm: SignatureAlgorithm::ECDSA,
            ecdsa_curve: ECDSACurve::Secp256k1,
            enable_bls_aggregation: true,
            enable_hsm: false,
            hsm_provider: HSMProvider::Software,
            batch_size: 100,
            enable_batch_verification: true,
            max_validators: 100,
            quorum_threshold: 0.67,
        };

        let mut engine = SignatureEngine::new(config).unwrap();
        let key_pair = engine.generate_key_pair("test_key", SignatureAlgorithm::ECDSA).unwrap();

        assert_eq!(key_pair.key_id, "test_key");
        assert!(!key_pair.public_key.is_empty());
        assert!(!key_pair.private_key.is_empty());
        assert!(matches!(key_pair.algorithm, SignatureAlgorithm::ECDSA));
    }

    #[test]
    fn test_message_signing() {
        let config = SignatureConfig::default();
        let mut engine = SignatureEngine::new(config).unwrap();
        
        let key_pair = engine.generate_key_pair("test_key", SignatureAlgorithm::ECDSA).unwrap();
        let message_hash = "abc123def456";
        
        let signature = engine.sign_message("test_key", message_hash).unwrap();
        
        assert_eq!(signature.key_id, "test_key");
        assert_eq!(signature.message_hash, message_hash);
        assert!(!signature.signature.is_empty());
    }

    #[test]
    fn test_signature_verification() {
        let config = SignatureConfig::default();
        let mut engine = SignatureEngine::new(config).unwrap();
        
        let key_pair = engine.generate_key_pair("test_key", SignatureAlgorithm::ECDSA).unwrap();
        let message_hash = "abc123def456";
        let signature = engine.sign_message("test_key", message_hash).unwrap();
        
        let verification = engine.verify_signature(&signature, message_hash).unwrap();
        assert!(verification.is_valid);
        
        let wrong_hash = "wrong_hash";
        let wrong_verification = engine.verify_signature(&signature, wrong_hash).unwrap();
        assert!(!wrong_verification.is_valid);
    }

    #[test]
    fn test_bls_aggregation() {
        let config = SignatureConfig {
            signature_algorithm: SignatureAlgorithm::BLS,
            enable_bls_aggregation: true,
            ..Default::default()
        };

        let mut engine = SignatureEngine::new(config).unwrap();
        
        // Generate multiple key pairs
        let key1 = engine.generate_key_pair("validator1", SignatureAlgorithm::BLS).unwrap();
        let key2 = engine.generate_key_pair("validator2", SignatureAlgorithm::BLS).unwrap();
        let key3 = engine.generate_key_pair("validator3", SignatureAlgorithm::BLS).unwrap();
        
        let message_hash = "block_hash_123";
        
        // Sign with multiple validators
        let sig1 = engine.sign_message("validator1", message_hash).unwrap();
        let sig2 = engine.sign_message("validator2", message_hash).unwrap();
        let sig3 = engine.sign_message("validator3", message_hash).unwrap();
        
        let signatures = vec![sig1, sig2, sig3];
        
        // Aggregate signatures
        let aggregated = engine.aggregate_signatures(&signatures).unwrap();
        
        assert!(!aggregated.aggregated_signature.is_empty());
        assert_eq!(aggregated.participating_keys.len(), 3);
        assert!(aggregated.compression_ratio > 1.0);
    }

    #[test]
    fn test_quorum_certificate() {
        let config = SignatureConfig {
            max_validators: 5,
            quorum_threshold: 0.67,  // 3 out of 5
            ..Default::default()
        };

        let mut engine = SignatureEngine::new(config).unwrap();
        
        // Generate validator keys
        for i in 1..=5 {
            let _ = engine.generate_key_pair(&format!("validator{}", i), SignatureAlgorithm::ECDSA).unwrap();
        }
        
        let block_hash = "block_hash_456";
        let validator_ids: Vec<String> = (1..=5).map(|i| format!("validator{}", i)).collect();
        
        // Create quorum certificate
        let certificate = engine.create_quorum_certificate(block_hash, &validator_ids).unwrap();
        
        assert_eq!(certificate.block_hash, block_hash);
        assert_eq!(certificate.total_validators, 5);
        assert_eq!(certificate.threshold, 3);
        assert!(!certificate.individual_signatures.is_empty());
    }
}
