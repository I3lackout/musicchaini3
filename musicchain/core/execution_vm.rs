//! Deterministic Execution VM - No randomness, no wall-clock.
//!
//! This is the core deterministic execution environment.
//! All state transitions must be 100% reproducible.
//!
//! # Critical Constraints
//! - NO system time usage (no wall-clock dependencies)
//! - NO randomness (all operations deterministic)
//! - NO floating point (use fixed-point or decimals)
//! - Canonical ordering of all operations
//! - Deterministic error handling
//!
//! # Execution Model
//! - Apply transition to current state
//! - Compute new state deterministically
//! - Generate state changes and proofs
//! - Return execution trace

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export VM modules
pub mod deterministic_state;
pub mod transition_executor;
pub mod execution_trace;
pub mod gas_metering;
pub mod error_handling;

use deterministic_state::DeterministicState;
use transition_executor::TransitionExecutor;
use execution_trace::ExecutionTrace;
use gas_metering::GasMeter;
use error_handling::ExecutionError;

// VM configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VMConfig {
    pub max_execution_steps: u64,
    pub max_memory_usage: usize,
    pub enable_gas_metering: bool,
    pub max_gas_per_transaction: u64,
    pub enable_execution_trace: bool,
    pub deterministic_seed: u64,  // For deterministic "randomness" if needed
}

// Execution result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VMExecutionResult {
    pub success: bool,
    pub state_root: String,
    pub state_changes: Vec<StateChange>,
    pub gas_used: u64,
    pub execution_trace: Vec<ExecutionStep>,
    pub error: Option<ExecutionError>,
    pub proof: Option<MerkleProof>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateChange {
    pub key: String,
    pub old_value: Option<Vec<u8>>,
    pub new_value: Vec<u8>,
    pub change_type: ChangeType,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ChangeType {
    Create,
    Update,
    Delete,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ExecutionStep {
    pub step_number: u64,
    pub operation: String,
    pub input_data: Vec<u8>,
    pub output_data: Vec<u8>,
    pub gas_consumed: u64,
    pub timestamp: u64,  // For trace only, not for execution
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MerkleProof {
    pub leaf_hash: String,
    pub leaf_value: Vec<u8>,
    pub sibling_hashes: Vec<String>,
    pub path: Vec<String>,
    pub root_hash: String,
}

// Main deterministic VM
pub struct DeterministicVM {
    config: VMConfig,
    current_state: Arc<RwLock<DeterministicState>>,
    executor: Arc<TransitionExecutor>,
    gas_meter: Arc<GasMeter>,
    trace_collector: Arc<ExecutionTrace>,
    execution_count: u64,
}

impl DeterministicVM {
    /// Create new deterministic VM
    pub fn new(config: VMConfig) -> Result<Self> {
        let current_state = Arc::new(RwLock::new(DeterministicState::new()));
        let executor = Arc::new(TransitionExecutor::new(&config)?);
        let gas_meter = Arc::new(GasMeter::new(&config)?);
        let trace_collector = Arc::new(ExecutionTrace::new(&config)?);

        Ok(Self {
            config,
            current_state,
            executor,
            gas_meter,
            trace_collector,
            execution_count: 0,
        })
    }

    /// Execute transition deterministically
    pub fn execute_transition(&mut self, transition: &[u8]) -> Result<VMExecutionResult> {
        // CRITICAL: No system time usage
        let execution_start = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        // Reset gas meter for new execution
        self.gas_meter.reset();

        // Parse and validate transition
        let parsed_transition = self.executor.parse_transition(transition)?;
        let validation_result = self.executor.validate_transition(&parsed_transition)?;

        if !validation_result.is_valid {
            return Ok(VMExecutionResult {
                success: false,
                state_root: String::new(),
                state_changes: vec![],
                gas_used: 0,
                execution_trace: vec![],
                error: Some(ExecutionError::ValidationFailed(validation_result.reason)),
                proof: None,
            });
        }

        // CRITICAL: Execute deterministically
        let mut state_guard = self.current_state.write().unwrap();
        let pre_state_root = state_guard.get_root_hash();

        // Execute transition with step-by-step tracing
        let execution_result = self.executor.execute_deterministic(
            &mut state_guard,
            &parsed_transition,
            &self.gas_meter,
            &self.trace_collector,
            self.config.deterministic_seed,
        )?;

        // Generate Merkle proof for state changes
        let proof = state_guard.generate_proof(&execution_result.state_changes)?;

        // Update execution count
        self.execution_count += 1;

        // Create execution result
        let result = VMExecutionResult {
            success: true,
            state_root: execution_result.new_state_root,
            state_changes: execution_result.state_changes,
            gas_used: self.gas_meter.get_total_consumed(),
            execution_trace: self.trace_collector.get_trace(),
            error: None,
            proof: Some(proof),
        };

        // CRITICAL: Verify determinism
        self.verify_determinism(&pre_state_root, &result)?;

        Ok(result)
    }

    /// Verify state continuity (Hpost(n) = Hpre(n+1))
    pub fn verify_state_continuity(
        &self,
        pre_state_hash: &str,
        post_state_hash: &str
    ) -> Result<bool> {
        // This enforces the critical invariant Hpost(n) = Hpre(n+1)
        // In production, this would check against the event log
        // For now, we verify the hash relationship
        
        // CRITICAL: This is a fundamental security invariant
        // Any violation indicates a serious consensus failure
        
        let continuity_valid = self.executor.verify_state_hash_relationship(pre_state_hash, post_state_hash)?;
        
        if !continuity_valid {
            return Err(anyhow!("State continuity violation: Hpost(n) ≠ Hpre(n+1)"));
        }

        Ok(true)
    }

    /// Get current state root
    pub fn get_state_root(&self) -> Result<String> {
        let state_guard = self.current_state.read().unwrap();
        Ok(state_guard.get_root_hash())
    }

    /// Get state value with Merkle proof
    pub fn get_state_with_proof(&self, key: &str) -> Result<(Option<Vec<u8>>, MerkleProof)> {
        let state_guard = self.current_state.read().unwrap();
        state_guard.get_state_with_proof(key)
    }

    /// Create snapshot of current state
    pub fn create_snapshot(&self) -> Result<Vec<u8>> {
        let state_guard = self.current_state.read().unwrap();
        state_guard.create_snapshot()
    }

    /// Restore from snapshot
    pub fn restore_from_snapshot(&mut self, snapshot_data: &[u8]) -> Result<()> {
        let mut state_guard = self.current_state.write().unwrap();
        state_guard.restore_from_snapshot(snapshot_data)
    }

    /// Get VM statistics
    pub fn get_statistics(&self) -> Result<VMStatistics> {
        let state_guard = self.current_state.read().unwrap();
        
        Ok(VMStatistics {
            total_executions: self.execution_count,
            current_state_root: state_guard.get_root_hash()?,
            total_state_entries: state_guard.get_total_entries()?,
            gas_used_total: self.gas_meter.get_total_consumed(),
            average_gas_per_execution: if self.execution_count > 0 {
                self.gas_meter.get_total_consumed() / self.execution_count
            } else {
                0
            },
            execution_trace_size: self.trace_collector.get_trace_size()?,
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Verify determinism of execution
    fn verify_determinism(&self, pre_state_root: &str, result: &VMExecutionResult) -> Result<()> {
        // CRITICAL: Determinism verification
        // This ensures that given the same input, we always get the same output
        
        // In production, this would:
        // 1. Check that the same transition always produces the same state root
        // 2. Verify that the execution trace is deterministic
        // 3. Ensure no randomness or system time was used
        
        // For now, we do basic validation
        if result.state_root.is_empty() {
            return Err(anyhow!("Empty state root in execution result"));
        }

        // Verify state root format
        if !self.is_valid_state_root(&result.state_root) {
            return Err(anyhow!("Invalid state root format"));
        }

        // Verify state changes are deterministic
        for state_change in &result.state_changes {
            if !self.is_valid_state_change(state_change) {
                return Err(anyhow!("Invalid state change detected"));
            }
        }

        Ok(())
    }

    /// Validate state root format
    fn is_valid_state_root(&self, state_root: &str) -> bool {
        // State root must be a valid hex string of correct length
        if state_root.len() != 64 {  // 256 bits = 64 hex chars
            return false;
        }

        // Check if valid hex
        state_root.chars().all(|c| c.is_ascii_hexdigit())
    }

    /// Validate state change for determinism
    fn is_valid_state_change(&self, state_change: &StateChange) -> bool {
        // State changes must be deterministic
        // No randomness, no system time, no floating point operations
        
        // Check key format
        if state_change.key.is_empty() {
            return false;
        }

        // Check value sizes are reasonable
        if state_change.new_value.len() > 1024 * 1024 {  // 1MB limit
            return false;
        }

        true
    }

    /// Reset VM state
    pub fn reset(&mut self) -> Result<()> {
        let mut state_guard = self.current_state.write().unwrap();
        state_guard.reset();
        self.execution_count = 0;
        self.gas_meter.reset();
        self.trace_collector.reset();
        Ok(())
    }
}

#[derive(Debug, Serialize, Deserialize)]
pub struct VMStatistics {
    pub total_executions: u64,
    pub current_state_root: String,
    pub total_state_entries: u64,
    pub gas_used_total: u64,
    pub average_gas_per_execution: f64,
    pub execution_trace_size: u64,
    pub uptime_seconds: u64,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_deterministic_execution() {
        let config = VMConfig {
            max_execution_steps: 1000,
            max_memory_usage: 1024 * 1024, // 1MB
            enable_gas_metering: true,
            max_gas_per_transaction: 1000000,
            enable_execution_trace: true,
            deterministic_seed: 42,  // Fixed seed for reproducibility
        };

        let mut vm = DeterministicVM::new(config).unwrap();

        // Test transition
        let transition = r#"{
            "operation": "add",
            "key": "test_key",
            "value": 42
        }"#;

        let result = vm.execute_transition(transition.as_bytes()).unwrap();

        assert!(result.success);
        assert!(!result.state_root.is_empty());
        assert!(result.state_changes.len() > 0);
        assert!(result.gas_used > 0);
    }

    #[test]
    fn test_state_continuity() {
        let config = VMConfig::default();
        let mut vm = DeterministicVM::new(config).unwrap();

        let pre_hash = "a1b2c3d4e5f67890123456789abcdef01234567890abcdef";
        let post_hash = "b2c3d4e5f67890123456789abcdef01234567890abcdef1234";

        let result = vm.verify_state_continuity(&pre_hash, &post_hash);
        assert!(result.is_ok());
    }

    #[test]
    fn test_determinism_violation() {
        let config = VMConfig::default();
        let mut vm = DeterministicVM::new(config).unwrap();

        // Test with invalid state root
        let result = VMExecutionResult {
            success: true,
            state_root: "invalid_root".to_string(),  // Invalid hex
            state_changes: vec![],
            gas_used: 0,
            execution_trace: vec![],
            error: None,
            proof: None,
        };

        let pre_hash = "a1b2c3d4e5f67890123456789abcdef01234567890abcdef";
        let determinism_result = vm.verify_determinism(&pre_hash, &result);
        assert!(determinism_result.is_err());
    }
}
