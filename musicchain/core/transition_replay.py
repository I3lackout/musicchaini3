"""
Transition Replay Verification System

This is the first "real protocol" milestone that proves:
"reality is reproducible."

The replay_transition function:
- Loads canonical ingress
- Executes deterministically  
- Recomputes output hash
- Compares commitments

If hashes mismatch → deterministic violation

This is the foundation of:
- Merkleization
- Proofs  
- Replay verification
- Canonical lineage
"""

import logging
import time
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, asdict

from .commitment_construction import (
    construct_commitment, verify_commitment, 
    get_commitment_constructor, CanonicalCommitment
)
from .epoch_clock import get_epoch_clock, EpochInfo

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReplayResult:
    """Result of transition replay verification."""
    transition_instance_id: str
    replay_successful: bool
    deterministic_violation: bool
    original_commitment_hash: str
    recomputed_commitment_hash: str
    original_output_hash: str
    recomputed_output_hash: str
    execution_time_ms: float
    verification_details: Dict[str, Any]
    error_message: Optional[str] = None


@dataclass(frozen=True) 
class ReplayVerificationReport:
    """Complete report of replay verification."""
    total_transitions: int
    successful_replays: int
    deterministic_violations: int
    replay_results: List[ReplayResult]
    verification_time_ms: float
    overall_status: str  # "VERIFIED", "VIOLATIONS_DETECTED", "FAILED"


class TransitionReplayEngine:
    """
    Engine for deterministic transition replay verification.
    
    This is the core system that proves the protocol's
    claim that "reality is reproducible."
    """
    
    def __init__(self):
        """Initialize replay engine."""
        self.commitment_constructor = get_commitment_constructor()
        self.epoch_clock = get_epoch_clock()
        
        logger.info("TransitionReplayEngine initialized")
    
    def replay_transition(
        self,
        transition_instance_id: str,
        canonical_input: Dict[str, Any],
        original_commitment_hash: str,
        original_output_hash: str,
        transition_id: str,
        execution_epoch: int,
        authority: str
    ) -> ReplayResult:
        """
        Replay a single transition and verify deterministic behavior.
        
        This is the critical function that proves "reality is reproducible."
        
        Args:
            transition_instance_id: ID of transition to replay
            canonical_input: Original canonical input data
            original_commitment_hash: Original commitment hash
            original_output_hash: Original output hash
            transition_id: Type of transition
            execution_epoch: Original execution epoch
            authority: Authority that executed transition
            
        Returns:
            ReplayResult with verification outcome
        """
        start_time = time.time()
        
        try:
            logger.info(f"Replaying transition {transition_instance_id}")
            
            # Step 1: Execute transition deterministically
            recomputed_output, execution_success = self._execute_deterministic_transition(
                canonical_input, transition_id, authority
            )
            
            if not execution_success:
                return ReplayResult(
                    transition_instance_id=transition_instance_id,
                    replay_successful=False,
                    deterministic_violation=False,
                    original_commitment_hash=original_commitment_hash,
                    recomputed_commitment_hash="",
                    original_output_hash=original_output_hash,
                    recomputed_output_hash="",
                    execution_time_ms=(time.time() - start_time) * 1000,
                    verification_details={
                        "stage": "deterministic_execution",
                        "error": "Failed to execute transition deterministically"
                    },
                    error_message="Deterministic execution failed"
                )
            
            # Step 2: Recompute output hash
            recomputed_output_hash = self._compute_output_hash(recomputed_output)
            
            # Step 3: Recompute commitment hash
            recomputed_commitment = self._recompute_commitment(
                transition_id=transition_id,
                input_hash=self._compute_input_hash(canonical_input),
                output_hash=recomputed_output_hash,
                epoch=execution_epoch,
                authority=authority
            )
            
            # Step 4: Compare hashes for deterministic verification
            output_hash_match = (original_output_hash == recomputed_output_hash)
            commitment_hash_match = (original_commitment_hash == recomputed_commitment.commitment_hash)
            
            deterministic_violation = not (output_hash_match and commitment_hash_match)
            
            execution_time_ms = (time.time() - start_time) * 1000
            
            verification_details = {
                "stage": "hash_comparison",
                "output_hash_match": output_hash_match,
                "commitment_hash_match": commitment_hash_match,
                "deterministic_violation": deterministic_violation,
                "execution_time_ms": execution_time_ms,
                "recomputed_commitment_valid": self.commitment_constructor.verify_commitment(recomputed_commitment)
            }
            
            if deterministic_violation:
                logger.critical(f"DETERMINISTIC VIOLATION in transition {transition_instance_id}")
                logger.critical(f"Original output hash: {original_output_hash}")
                logger.critical(f"Recomputed output hash: {recomputed_output_hash}")
                logger.critical(f"Original commitment hash: {original_commitment_hash}")
                logger.critical(f"Recomputed commitment hash: {recomputed_commitment.commitment_hash}")
            
            return ReplayResult(
                transition_instance_id=transition_instance_id,
                replay_successful=not deterministic_violation,
                deterministic_violation=deterministic_violation,
                original_commitment_hash=original_commitment_hash,
                recomputed_commitment_hash=recomputed_commitment.commitment_hash,
                original_output_hash=original_output_hash,
                recomputed_output_hash=recomputed_output_hash,
                execution_time_ms=execution_time_ms,
                verification_details=verification_details
            )
            
        except Exception as e:
            logger.error(f"Failed to replay transition {transition_instance_id}: {e}")
            return ReplayResult(
                transition_instance_id=transition_instance_id,
                replay_successful=False,
                deterministic_violation=False,
                original_commitment_hash=original_commitment_hash,
                recomputed_commitment_hash="",
                original_output_hash=original_output_hash,
                recomputed_output_hash="",
                execution_time_ms=(time.time() - start_time) * 1000,
                verification_details={
                    "stage": "error",
                    "error": str(e)
                },
                error_message=str(e)
            )
    
    def replay_transition_sequence(
        self,
        transition_data: List[Dict[str, Any]]
    ) -> ReplayVerificationReport:
        """
        Replay a sequence of transitions and verify deterministic behavior.
        
        Args:
            transition_data: List of transition data to replay
            
        Returns:
            Complete replay verification report
        """
        start_time = time.time()
        
        logger.info(f"Starting replay verification of {len(transition_data)} transitions")
        
        replay_results = []
        successful_replays = 0
        deterministic_violations = 0
        
        for i, transition in enumerate(transition_data):
            logger.debug(f"Replaying transition {i+1}/{len(transition_data)}")
            
            result = self.replay_transition(
                transition_instance_id=transition.get('transition_instance_id', f'transition_{i}'),
                canonical_input=transition.get('canonical_input', {}),
                original_commitment_hash=transition.get('commitment_hash', ''),
                original_output_hash=transition.get('canonical_output_hash', ''),
                transition_id=transition.get('transition_id', ''),
                execution_epoch=transition.get('execution_epoch', 0),
                authority=transition.get('authority', '')
            )
            
            replay_results.append(result)
            
            if result.replay_successful:
                successful_replays += 1
            elif result.deterministic_violation:
                deterministic_violations += 1
        
        verification_time_ms = (time.time() - start_time) * 1000
        
        # Determine overall status
        if deterministic_violations > 0:
            overall_status = "VIOLATIONS_DETECTED"
        elif successful_replays == len(transition_data):
            overall_status = "VERIFIED"
        else:
            overall_status = "FAILED"
        
        logger.info(f"Replay verification completed: {overall_status}")
        logger.info(f"Successful: {successful_replays}, Violations: {deterministic_violations}")
        
        return ReplayVerificationReport(
            total_transitions=len(transition_data),
            successful_replays=successful_replays,
            deterministic_violations=deterministic_violations,
            replay_results=replay_results,
            verification_time_ms=verification_time_ms,
            overall_status=overall_status
        )
    
    def verify_commitment_chain(
        self,
        commitment_chain: List[CanonicalCommitment]
    ) -> Dict[str, Any]:
        """
        Verify a chain of commitments for consistency.
        
        Args:
            commitment_chain: List of commitments to verify
            
        Returns:
            Chain verification results
        """
        try:
            logger.info(f"Verifying commitment chain of {len(commitment_chain)} commitments")
            
            # Use commitment constructor to verify chain
            chain_info = self.commitment_constructor.create_commitment_chain(commitment_chain)
            
            # Additional verification: replay each commitment
            replay_results = []
            for commitment in commitment_chain:
                # This would require the original input data
                # For now, just verify the commitment structure
                is_valid = self.commitment_constructor.verify_commitment(commitment)
                replay_results.append({
                    "commitment_hash": commitment.commitment_hash,
                    "is_valid": is_valid,
                    "epoch": commitment.commitment_material.epoch,
                    "transition_id": commitment.commitment_material.transition_id
                })
            
            chain_info["individual_verifications"] = replay_results
            
            return chain_info
            
        except Exception as e:
            logger.error(f"Failed to verify commitment chain: {e}")
            return {
                "chain_valid": False,
                "error": str(e)
            }
    
    def _execute_deterministic_transition(
        self,
        canonical_input: Dict[str, Any],
        transition_id: str,
        authority: str
    ) -> Tuple[Dict[str, Any], bool]:
        """
        Execute transition deterministically.
        
        In a real implementation, this would:
        1. Load the exact state at execution epoch
        2. Apply the transition with deterministic rules
        3. Return the exact output
        
        For demo purposes, we simulate this.
        """
        try:
            # Simulate deterministic execution
            # In production, this would use the actual transition logic
            if transition_id == "AppendCanonicalTransaction":
                # Simulate transaction processing
                output = {
                    "status": "success",
                    "processed_at": time.time(),
                    "authority": authority,
                    "input_hash": self._compute_input_hash(canonical_input),
                    "state_changes": {
                        "balances_updated": True,
                        "nonce_incremented": True,
                        "gas_consumed": canonical_input.get("amount", 0) * 0.001  # Mock gas calculation
                    }
                }
                return output, True
            else:
                return {"error": f"Unknown transition type: {transition_id}"}, False
                
        except Exception as e:
            logger.error(f"Deterministic execution failed: {e}")
            return {"error": str(e)}, False
    
    def _compute_output_hash(self, output: Dict[str, Any]) -> str:
        """Compute hash of output data."""
        try:
            import json
            import hashlib
            
            # Sort keys for canonical representation
            canonical_output = json.dumps(output, sort_keys=True, separators=(',', ':'))
            
            # Use SHA-256 for consistency (could use BLAKE3 if available)
            return hashlib.sha256(canonical_output.encode()).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute output hash: {e}")
            return ""
    
    def _compute_input_hash(self, input_data: Dict[str, Any]) -> str:
        """Compute hash of input data."""
        try:
            import json
            import hashlib
            
            # Sort keys for canonical representation
            canonical_input = json.dumps(input_data, sort_keys=True, separators=(',', ':'))
            
            # Use SHA-256 for consistency
            return hashlib.sha256(canonical_input.encode()).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute input hash: {e}")
            return ""
    
    def _recompute_commitment(
        self,
        transition_id: str,
        input_hash: str,
        output_hash: str,
        epoch: int,
        authority: str
    ) -> CanonicalCommitment:
        """Recompute commitment from components."""
        return self.commitment_constructor.construct_commitment(
            transition_id=transition_id,
            input_hash=input_hash,
            output_hash=output_hash,
            epoch=epoch,
            authority=authority
        )


# Global replay engine
_replay_engine = TransitionReplayEngine()


def get_replay_engine() -> TransitionReplayEngine:
    """Get global replay engine instance."""
    return _replay_engine


def replay_transition(
    transition_instance_id: str,
    canonical_input: Dict[str, Any],
    original_commitment_hash: str,
    original_output_hash: str,
    transition_id: str,
    execution_epoch: int,
    authority: str
) -> ReplayResult:
    """
    Replay a single transition using global engine.
    
    This is the critical function that proves "reality is reproducible."
    """
    return _replay_engine.replay_transition(
        transition_instance_id=transition_instance_id,
        canonical_input=canonical_input,
        original_commitment_hash=original_commitment_hash,
        original_output_hash=original_output_hash,
        transition_id=transition_id,
        execution_epoch=execution_epoch,
        authority=authority
    )


def replay_transition_sequence(transition_data: List[Dict[str, Any]]) -> ReplayVerificationReport:
    """Replay a sequence of transitions using global engine."""
    return _replay_engine.replay_transition_sequence(transition_data)


def verify_commitment_chain(commitment_chain: List[CanonicalCommitment]) -> Dict[str, Any]:
    """Verify a commitment chain using global engine."""
    return _replay_engine.verify_commitment_chain(commitment_chain)
