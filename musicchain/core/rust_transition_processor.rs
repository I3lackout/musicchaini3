//! Transition Processor - CBOR, validation, hashing.
//!
//! This handles transition processing with:
//! - CBOR decoding and validation
//! - Domain-separated hashing
//! - Schema validation
//! - Input sanitization
//!
//! # Domain Separation
//! - TX_V1| - Transition data hashing
//! - STATE_V1| - State data hashing
//! - SIG_V1| - Signature data hashing

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export transition modules
pub mod cbor_decoder;
pub mod transition_validator;
pub mod domain_hashing;
pub mod input_sanitizer;

use cbor_decoder::CBORDecoder;
use transition_validator::TransitionValidator;
use domain_hashing::DomainHashing;
use input_sanitizer::InputSanitizer;

// Transition configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TransitionConfig {
    pub max_transition_size: usize,
    pub max_input_entries: usize,
    pub enable_schema_validation: bool,
    pub enable_input_sanitization: bool,
    pub hash_algorithm: HashAlgorithm,
    pub domain_separator: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum HashAlgorithm {
    Blake3,
    SHA256,
}

// Parsed transition
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParsedTransition {
    pub transition_id: String,
    pub operation: String,
    pub inputs: HashMap<String, serde_json::Value>,
    pub pre_state_hash: String,
    pub timestamp: u64,
    pub signature_data: Option<Vec<u8>>,
    pub domain_separator: String,
}

// Transition validation result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ValidationResult {
    pub is_valid: bool,
    pub errors: Vec<String>,
    pub warnings: Vec<String>,
    pub sanitized_inputs: HashMap<String, serde_json::Value>,
}

// Main transition processor
pub struct TransitionProcessor {
    config: TransitionConfig,
    decoder: Arc<CBORDecoder>,
    validator: Arc<TransitionValidator>,
    hasher: Arc<DomainHashing>,
    sanitizer: Arc<InputSanitizer>,
    total_processed: u64,
}

impl TransitionProcessor {
    /// Create new transition processor
    pub fn new(config: &TransitionConfig) -> Result<Self> {
        let decoder = Arc::new(CBORDecoder::new(config)?);
        let validator = Arc::new(TransitionValidator::new(config)?);
        let hasher = Arc::new(DomainHashing::new(config)?);
        let sanitizer = Arc::new(InputSanitizer::new(config)?);

        Ok(Self {
            config: config.clone(),
            decoder,
            validator,
            hasher,
            sanitizer,
            total_processed: 0,
        })
    }

    /// Parse and validate transition from CBOR bytes
    pub fn parse_transition(&self, transition_bytes: &[u8]) -> Result<ParsedTransition> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Decode CBOR
        let mut transition = self.decoder.decode(transition_bytes)?;

        // Add domain separator
        transition.domain_separator = self.config.domain_separator.clone();

        // Validate schema
        if self.config.enable_schema_validation {
            let validation_result = self.validator.validate_transition(&transition)?;
            if !validation_result.is_valid {
                return Err(anyhow!("Schema validation failed: {:?}", validation_result.errors));
            }
            
            // Apply sanitized inputs
            if self.config.enable_input_sanitization {
                transition.inputs = validation_result.sanitized_inputs;
            }
        }

        // Validate size limits
        if transition_bytes.len() > self.config.max_transition_size {
            return Err(anyhow!("Transition size exceeds limit: {} > {}", 
                transition_bytes.len(), self.config.max_transition_size));
        }

        if transition.inputs.len() > self.config.max_input_entries {
            return Err(anyhow!("Input entries exceed limit: {} > {}", 
                transition.inputs.len(), self.config.max_input_entries));
        }

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Transition parsed successfully", &[
            ("transition_id", &transition.transition_id),
            ("operation", &transition.operation),
            ("input_count", &transition.inputs.len().to_string()),
            ("parse_time_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(transition)
    }

    /// Validate transition
    pub fn validate_transition(&self, transition: &ParsedTransition) -> Result<ValidationResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Schema validation
        let mut errors = Vec::new();
        let mut warnings = Vec::new();

        if self.config.enable_schema_validation {
            let schema_result = self.validator.validate_transition(transition)?;
            if !schema_result.is_valid {
                errors.extend(schema_result.errors);
            }
            warnings.extend(schema_result.warnings);
        }

        // Input sanitization
        let sanitized_inputs = if self.config.enable_input_sanitization {
            self.sanitizer.sanitize_inputs(&transition.inputs)?
        } else {
            transition.inputs.clone()
        };

        // Business logic validation
        self.validate_business_logic(transition, &mut errors, &mut warnings)?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        let is_valid = errors.is_empty();

        log_debug("Transition validation completed", &[
            ("transition_id", &transition.transition_id),
            ("is_valid", &is_valid.to_string()),
            ("error_count", &errors.len().to_string()),
            ("warning_count", &warnings.len().to_string()),
            ("validation_time_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(ValidationResult {
            is_valid,
            errors,
            warnings,
            sanitized_inputs,
        })
    }

    /// Compute transition hash with domain separation
    pub fn compute_transition_hash(&self, transition: &ParsedTransition) -> Result<String> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Create domain-separated data for hashing
        let hash_data = serde_json::json!({
            "domain_separator": &transition.domain_separator,
            "transition_id": &transition.transition_id,
            "operation": &transition.operation,
            "inputs": &transition.inputs,
            "pre_state_hash": &transition.pre_state_hash,
            "timestamp": transition.timestamp,
        });

        // Compute hash with domain separation
        let transition_hash = self.hasher.hash_with_domain(
            &hash_data.to_string().as_bytes(),
            &transition.domain_separator
        )?;

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        log_debug("Transition hash computed", &[
            ("transition_id", &transition.transition_id),
            ("domain_separator", &transition.domain_separator),
            ("hash", &transition_hash),
            ("hash_time_ms", &(end_time - start_time).to_string()),
        ]);

        Ok(transition_hash)
    }

    /// Validate signature data
    pub fn validate_signature(&self, transition: &ParsedTransition) -> Result<bool> {
        match &transition.signature_data {
            Some(signature) => {
                // Basic signature validation
                if signature.len() < 64 {  // Minimum signature size
                    return Ok(false);
                }
                
                // Check signature format (simplified)
                // In production, this would use proper cryptographic verification
                Ok(true)
            }
            None => Ok(false),  // No signature
        }
    }

    /// Get total processed count
    pub fn get_total_processed(&self) -> u64 {
        self.total_processed
    }

    /// Reset processor state
    pub fn reset(&mut self) -> Result<()> {
        self.total_processed = 0;
        log_info("Transition processor reset", &[]);
        Ok(())
    }

    /// Get processor statistics
    pub fn get_statistics(&self) -> Result<ProcessorStatistics> {
        Ok(ProcessorStatistics {
            total_processed: self.total_processed,
            max_transition_size: self.config.max_transition_size,
            max_input_entries: self.config.max_input_entries,
            schema_validation_enabled: self.config.enable_schema_validation,
            input_sanitization_enabled: self.config.enable_input_sanitization,
            hash_algorithm: format!("{:?}", self.config.hash_algorithm),
            domain_separator: self.config.domain_separator.clone(),
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Validate business logic rules
    fn validate_business_logic(
        &self,
        transition: &ParsedTransition,
        errors: &mut Vec<String>,
        warnings: &mut Vec<String>
    ) -> Result<()> {
        // Validate operation
        match transition.operation.as_str() {
            "transfer" => self.validate_transfer_operation(transition, errors, warnings)?,
            "mint" => self.validate_mint_operation(transition, errors, warnings)?,
            "burn" => self.validate_burn_operation(transition, errors, warnings)?,
            "update" => self.validate_update_operation(transition, errors, warnings)?,
            _ => {
                warnings.push(format!("Unknown operation: {}", transition.operation));
            }
        }

        // Validate timestamp (for ordering only, not execution)
        if transition.timestamp == 0 {
            errors.push("Timestamp cannot be zero".to_string());
        }

        // Validate pre-state hash
        if transition.pre_state_hash.is_empty() && transition.operation != "mint" {
            errors.push("Pre-state hash required for non-mint operations".to_string());
        }

        Ok(())
    }

    /// Validate transfer operation
    fn validate_transfer_operation(
        &self,
        transition: &ParsedTransition,
        errors: &mut Vec<String>,
        warnings: &mut Vec<String>
    ) -> Result<()> {
        // Check required fields for transfer
        let required_fields = vec!["from", "to", "amount"];
        for field in &required_fields {
            if !transition.inputs.contains_key(*field) {
                errors.push(format!("Missing required field: {}", field));
            }
        }

        // Validate amount
        if let Some(amount) = transition.inputs.get("amount") {
            if let serde_json::Value::Number(num) = amount {
                if num.is_f64() && num.as_f64().unwrap() < 0.0 {
                    errors.push("Transfer amount cannot be negative".to_string());
                }
            } else {
                errors.push("Invalid amount format".to_string());
            }
        }

        // Validate addresses
        if let Some(from_addr) = transition.inputs.get("from") {
            if let serde_json::Value::String(addr) = from_addr {
                if addr.is_empty() {
                    errors.push("From address cannot be empty".to_string());
                }
            } else {
                errors.push("Invalid from address format".to_string());
            }
        }

        if let Some(to_addr) = transition.inputs.get("to") {
            if let serde_json::Value::String(addr) = to_addr {
                if addr.is_empty() {
                    errors.push("To address cannot be empty".to_string());
                }
            } else {
                errors.push("Invalid to address format".to_string());
            }
        }

        Ok(())
    }

    /// Validate mint operation
    fn validate_mint_operation(
        &self,
        transition: &ParsedTransition,
        errors: &mut Vec<String>,
        warnings: &mut Vec<String>
    ) -> Result<()> {
        // Check required fields for mint
        let required_fields = vec!["to", "amount"];
        for field in &required_fields {
            if !transition.inputs.contains_key(*field) {
                errors.push(format!("Missing required field: {}", field));
            }
        }

        // Validate amount
        if let Some(amount) = transition.inputs.get("amount") {
            if let serde_json::Value::Number(num) = amount {
                if num.is_f64() && num.as_f64().unwrap() <= 0.0 {
                    errors.push("Mint amount must be positive".to_string());
                }
            } else {
                errors.push("Invalid amount format".to_string());
            }
        }

        Ok(())
    }

    /// Validate burn operation
    fn validate_burn_operation(
        &self,
        transition: &ParsedTransition,
        errors: &mut Vec<String>,
        warnings: &mut Vec<String>
    ) -> Result<()> {
        // Check required fields for burn
        let required_fields = vec!["from", "amount"];
        for field in &required_fields {
            if !transition.inputs.contains_key(*field) {
                errors.push(format!("Missing required field: {}", field));
            }
        }

        // Validate amount
        if let Some(amount) = transition.inputs.get("amount") {
            if let serde_json::Value::Number(num) = amount {
                if num.is_f64() && num.as_f64().unwrap() <= 0.0 {
                    errors.push("Burn amount must be positive".to_string());
                }
            } else {
                errors.push("Invalid amount format".to_string());
            }
        }

        Ok(())
    }

    /// Validate update operation
    fn validate_update_operation(
        &self,
        transition: &ParsedTransition,
        errors: &mut Vec<String>,
        warnings: &mut Vec<String>
    ) -> Result<()> {
        // Check required fields for update
        let required_fields = vec!["key", "value"];
        for field in &required_fields {
            if !transition.inputs.contains_key(*field) {
                errors.push(format!("Missing required field: {}", field));
            }
        }

        // Validate key
        if let Some(key) = transition.inputs.get("key") {
            if let serde_json::Value::String(k) = key {
                if k.is_empty() {
                    errors.push("Update key cannot be empty".to_string());
                }
            } else {
                errors.push("Invalid key format".to_string());
            }
        }

        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProcessorStatistics {
    pub total_processed: u64,
    pub max_transition_size: usize,
    pub max_input_entries: usize,
    pub schema_validation_enabled: bool,
    pub input_sanitization_enabled: bool,
    pub hash_algorithm: String,
    pub domain_separator: String,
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
    fn test_transition_parsing() {
        let config = TransitionConfig {
            max_transition_size: 1024 * 64, // 64KB
            max_input_entries: 100,
            enable_schema_validation: true,
            enable_input_sanitization: true,
            hash_algorithm: HashAlgorithm::Blake3,
            domain_separator: "TX_V1|".to_string(),
        };

        let processor = TransitionProcessor::new(&config).unwrap();

        // Test valid transition
        let transition_data = serde_json::json!({
            "transition_id": "test_tx_1",
            "operation": "transfer",
            "inputs": {
                "from": "0x1234567890abcdef",
                "to": "0x9876543210fedcba",
                "amount": 100.0
            },
            "pre_state_hash": "abc123",
            "timestamp": 1234567890,
        });

        let transition_bytes = serde_cbor::to_vec(&transition_data);
        let parsed = processor.parse_transition(&transition_bytes).unwrap();

        assert_eq!(parsed.transition_id, "test_tx_1");
        assert_eq!(parsed.operation, "transfer");
        assert_eq!(parsed.inputs.get("from").unwrap(), &serde_json::Value::String("0x1234567890abcdef".to_string()));
    }

    #[test]
    fn test_transition_validation() {
        let config = TransitionConfig::default();
        let processor = TransitionProcessor::new(&config).unwrap();

        let transition = ParsedTransition {
            transition_id: "test_tx".to_string(),
            operation: "transfer".to_string(),
            inputs: HashMap::new(),
            pre_state_hash: "abc123".to_string(),
            timestamp: 1234567890,
            domain_separator: "TX_V1|".to_string(),
            signature_data: None,
        };

        let result = processor.validate_transition(&transition).unwrap();
        assert!(result.is_valid);
    }

    #[test]
    fn test_transition_hashing() {
        let config = TransitionConfig {
            hash_algorithm: HashAlgorithm::Blake3,
            domain_separator: "TX_V1|".to_string(),
            ..Default::default()
        };

        let processor = TransitionProcessor::new(&config).unwrap();

        let transition = ParsedTransition {
            transition_id: "test_tx".to_string(),
            operation: "transfer".to_string(),
            inputs: HashMap::new(),
            pre_state_hash: "abc123".to_string(),
            timestamp: 1234567890,
            domain_separator: "TX_V1|".to_string(),
            signature_data: None,
        };

        let hash1 = processor.compute_transition_hash(&transition).unwrap();
        let hash2 = processor.compute_transition_hash(&transition).unwrap();

        assert_eq!(hash1, hash2);  // Deterministic hashing
    }
}
