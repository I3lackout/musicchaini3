"""
Capability Execution Gateway

This is the membrane that enforces ONLY legal mutation ingress.

Instead of routes executing mutations directly:
Flask Route → Capability Gateway → Contract Validation → Transition Execution → Commitment Construction → Persistence → Replay Journal

This eliminates "god-mode" leaks and makes the membrane unavoidable.
"""

import logging
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, asdict
from enum import Enum
import time
import json

from .determinism_enforcement import deterministic, DeterminismLevel, DeterministicContext
from .commitment_construction import construct_commitment
from .epoch_clock import next_epoch
from .transition_lifecycle import TransitionLifecyclePolicy
from .semantic_separation import get_semantic_registry
from .canonical_ingress import (
    create_canonical_ingress_bytes, create_canonical_envelope,
    IngressSchemaType, CanonicalIngressEnvelope
)
from .global_invariant_validator import (
    get_invariant_validator, validate_transition_instance
)
from .single_mutation_surface import (
    get_mutation_surface, execute_state_mutation, enforce_single_mutation_surface
)

logger = logging.getLogger(__name__)


class ExecutionResult(Enum):
    """Results of capability execution."""
    SUCCESS = "success"
    CONTRACT_VIOLATION = "contract_violation"
    AUTHORIZATION_FAILED = "authorization_failed"
    DETERMINISTIC_VIOLATION = "deterministic_violation"
    TRANSITION_FAILED = "transition_failed"
    COMMITMENT_FAILED = "commitment_failed"


@dataclass(frozen=True)
class ExecutionEnvelope:
    """Immutable execution envelope for capability execution."""
    capability_id: str
    ingress_bytes: bytes
    user_id: Optional[str] = None
    authority: Optional[str] = None
    execution_epoch: Optional[int] = None
    state_root: Optional[str] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


@dataclass(frozen=True)
class ExecutionOutcome:
    """Result of capability execution with full audit trail."""
    execution_result: ExecutionResult
    transition_instance_id: str
    canonical_output_hash: Optional[str]
    commitment_hash: Optional[str]
    execution_time_ms: float
    violation_details: Optional[Dict[str, Any]] = None
    audit_trail: Optional[Dict[str, Any]] = None


class CapabilityExecutionGateway:
    """
    The membrane that enforces ONLY legal mutation ingress.
    
    This is the single point where mutations can enter the system.
    All other paths are blocked.
    """
    
    def __init__(self):
        """Initialize the capability execution gateway."""
        self.semantic_registry = get_semantic_registry()
        self.lifecycle_policy = TransitionLifecyclePolicy()
        
        logger.info("🔧 Capability Execution Gateway initialized")
    
    def execute_capability(
        self,
        capability_id: str,
        ingress_data: Dict[str, Any],
        user_id: Optional[str] = None,
        authority: Optional[str] = None
    ) -> ExecutionOutcome:
        """
        Execute a capability through the gateway membrane.
        
        This is the ONLY legal way to mutate system state.
        
        Args:
            capability_id: ID of capability to execute
            ingress_data: Raw ingress data from transport layer
            user_id: User requesting execution
            authority: Authority domain for execution
            
        Returns:
            ExecutionOutcome with full audit trail
        """
        start_time = time.time()
        
        try:
            logger.info(f"🚀 Executing capability {capability_id} via gateway")
            
            # Step 1: Validate capability exists
            semantic_id = self.semantic_registry.get_capability_semantic(capability_id)
            if not semantic_id:
                return ExecutionOutcome(
                    execution_result=ExecutionResult.AUTHORIZATION_FAILED,
                    transition_instance_id="",
                    canonical_output_hash=None,
                    commitment_hash=None,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    violation_details={"error": f"Unknown capability: {capability_id}"}
                )
            
            # Step 2: Create canonical ingress envelope
            envelope = self._create_canonical_envelope(
                capability_id, ingress_data, user_id, authority
            )
            
            # Step 3: Validate contract constraints
            contract_violation = self._validate_capability_contract(
                capability_id, envelope
            )
            if contract_violation:
                return ExecutionOutcome(
                    execution_result=ExecutionResult.CONTRACT_VIOLATION,
                    transition_instance_id="",
                    canonical_output_hash=None,
                    commitment_hash=None,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    violation_details=contract_violation
                )
            
            # Step 4: Execute transition with deterministic enforcement
            with DeterministicContext(f"capability_{capability_id}", DeterminismLevel.STRICT):
                transition_result = self._execute_transition(
                    capability_id, envelope, semantic_id
                )
            
            if not transition_result["success"]:
                return ExecutionOutcome(
                    execution_result=ExecutionResult.TRANSITION_FAILED,
                    transition_instance_id="",
                    canonical_output_hash=None,
                    commitment_hash=None,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    violation_details=transition_result.get("error")
                )
            
            # Step 5: Construct commitment
            commitment = self._construct_commitment(
                capability_id, envelope, transition_result
            )
            
            # Step 6: Submit mutation proposal to external service
            proposal_result = self._submit_mutation_proposal(
                capability_id, envelope, transition_result, commitment
            )
            
            if not proposal_result['success']:
                return ExecutionOutcome(
                    execution_result=ExecutionResult.PROPOSAL_FAILED,
                    transition_instance_id="",
                    canonical_output_hash=None,
                    commitment_hash=None,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    violation_details={
                        "proposal_failure": proposal_result.get('error', 'Unknown error')
                    }
                )
            
            # Step 7: Persist transition instance
            transition_instance_id = self._persist_transition_instance(
                capability_id, envelope, transition_result, commitment
            )
            
            # Step 7: Validate invariants (CRITICAL - prevents semantic drift)
            invariant_validation = validate_transition_instance(
                transition_instance_id=transition_instance_id,
                transition_id=self.semantic_registry.get_capability_semantic(capability_id).to_transition_id(),
                caused_by_capability=capability_id,
                execution_epoch=envelope.execution_epoch,
                canonical_input_hash=hashlib.sha256(envelope.ingress_bytes).hexdigest(),
                canonical_output_hash=transition_result.get("output_hash"),
                commitment_hash=commitment.commitment_hash if commitment else "",
                authority=envelope.authority,
                status="committed",
                additional_data={
                    "execution_time_ms": (time.time() - start_time) * 1000,
                    "deterministic": True,
                    "gateway_execution": True
                }
            )
            
            # Check for critical violations
            if invariant_validation.has_critical_violations:
                logger.error(f"🚨 CRITICAL INVARIANT VIOLATIONS for {capability_id}")
                for violation in invariant_validation.violations:
                    logger.error(f"  {violation.invariant_type.value}: {violation.description}")
                
                return ExecutionOutcome(
                    execution_result=ExecutionResult.CONTRACT_VIOLATION,
                    transition_instance_id=transition_instance_id,
                    canonical_output_hash=transition_result.get("output_hash"),
                    commitment_hash=commitment.commitment_hash if commitment else None,
                    execution_time_ms=(time.time() - start_time) * 1000,
                    violation_details={
                        "critical_invariant_violations": [asdict(v) for v in invariant_validation.violations]
                    }
                )
            
            # Step 8: Create audit trail
            audit_trail = self._create_audit_trail(
                capability_id, envelope, transition_result, commitment
            )
            
            execution_time_ms = (time.time() - start_time) * 1000
            
            logger.info(f"✅ Capability {capability_id} executed successfully in {execution_time_ms:.2f}ms")
            if not invariant_validation.is_valid:
                logger.warning(f"⚠️ {len(invariant_validation.violations)} non-critical invariant violations")
            
            return ExecutionOutcome(
                execution_result=ExecutionResult.SUCCESS,
                transition_instance_id=transition_instance_id,
                canonical_output_hash=transition_result["output_hash"],
                commitment_hash=commitment.commitment_hash,
                execution_time_ms=execution_time_ms,
                audit_trail=audit_trail,
                violation_details={
                    "invariant_violations": [asdict(v) for v in invariant_validation.violations]
                } if not invariant_validation.is_valid else None
            )
            
        except Exception as e:
            logger.error(f"❌ Capability execution failed: {e}")
            return ExecutionOutcome(
                execution_result=ExecutionResult.TRANSITION_FAILED,
                transition_instance_id="",
                canonical_output_hash=None,
                commitment_hash=None,
                execution_time_ms=(time.time() - start_time) * 1000,
                violation_details={"error": str(e)}
            )
    
    def _create_canonical_envelope(
        self,
        capability_id: str,
        ingress_data: Dict[str, Any],
        user_id: Optional[str],
        authority: Optional[str]
    ) -> ExecutionEnvelope:
        """Create canonical execution envelope using Canonical Ingress Schemas."""
        
        # Determine schema type based on capability
        schema_type = self._get_schema_type_for_capability(capability_id)
        
        # Create canonical ingress bytes - this is the actual execution source
        canonical_bytes, error = create_canonical_ingress_bytes(
            raw_data=ingress_data,
            schema_type=schema_type,
            user_id=user_id or "",
            capability_id=capability_id,
            authority=authority or "python"
        )
        
        if error or not canonical_bytes:
            raise ValueError(f"Failed to create canonical ingress: {error}")
        
        # Get execution epoch
        execution_epoch = next_epoch({
            'capability_id': capability_id,
            'user_id': user_id,
            'authority': authority,
            'operation': 'capability_execution'
        })
        
        return ExecutionEnvelope(
            capability_id=capability_id,
            ingress_bytes=canonical_bytes,
            user_id=user_id,
            authority=authority or "python",
            execution_epoch=execution_epoch,
            state_root=None,  # TODO: Implement state snapshots
            timestamp=time.time()
        )
    
    def _normalize_ingress_data(self, ingress_data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize ingress data to canonical form."""
        # Remove Flask-specific artifacts
        normalized = {}
        
        for key, value in ingress_data.items():
            if key.startswith('_'):  # Skip private fields
                continue
            
            # Normalize strings to NFC
            if isinstance(value, str):
                import unicodedata
                normalized[key] = unicodedata.normalize('NFC', value)
            elif isinstance(value, dict):
                normalized[key] = self._normalize_ingress_data(value)
            elif isinstance(value, list):
                normalized[key] = [
                    self._normalize_ingress_data(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                normalized[key] = value
        
        return normalized
    
    def _get_schema_type_for_capability(self, capability_id: str) -> IngressSchemaType:
        """Map capability ID to schema type."""
        mapping = {
            "consensus.transaction": IngressSchemaType.CANONICAL_TX_ENVELOPE,
            "transport.track.like_async": IngressSchemaType.TRACK_LIKE_ENVELOPE,
            "transport.track.boost_async": IngressSchemaType.TRACK_BOOST_ENVELOPE,
            "transport.user.follow_async": IngressSchemaType.USER_FOLLOW_ENVELOPE,
            "transport.advertising.view_async": IngressSchemaType.ADVERTISING_VIEW_ENVELOPE,
            "observation.async_event_status": IngressSchemaType.OBSERVATION_ENVELOPE,
            "observation.track_stats_realtime": IngressSchemaType.OBSERVATION_ENVELOPE,
        }
        return mapping.get(capability_id, IngressSchemaType.CANONICAL_TX_ENVELOPE)
    
    def _validate_capability_contract(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope
    ) -> Optional[Dict[str, Any]]:
        """Validate capability contract constraints."""
        try:
            from routes import _CAPABILITY_CONTRACTS
            
            contract = _CAPABILITY_CONTRACTS.get(capability_id)
            if not contract:
                return {"error": f"No contract found for capability: {capability_id}"}
            
            # Validate input schema
            if contract.input_schema:
                validation_result = self._validate_schema(
                    envelope.ingress_bytes, contract.input_schema
                )
                if not validation_result["valid"]:
                    return {
                        "error": "Input schema violation",
                        "details": validation_result["errors"]
                    }
            
            # Validate determinism requirements
            if contract.determinism:
                # Check for non-deterministic patterns
                ingress_str = envelope.ingress_bytes.decode('utf-8', errors='ignore')
                if 'random' in ingress_str or 'time' in ingress_str:
                    return {
                        "error": "Deterministic contract violation",
                        "details": "Non-deterministic input detected"
                    }
            
            return None  # No violation
            
        except Exception as e:
            return {"error": f"Contract validation failed: {str(e)}"}
    
    def _validate_schema(self, data: bytes, schema: str) -> Dict[str, Any]:
        """Validate data against schema."""
        # TODO: Implement proper schema validation
        # For now, basic validation
        try:
            if len(data) == 0:
                return {"valid": False, "errors": ["Empty ingress data"]}
            return {"valid": True, "errors": []}
        except Exception as e:
            return {"valid": False, "errors": [str(e)]}
    
    @deterministic(level=DeterminismLevel.STRICT)
    def _execute_transition(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope,
        semantic_id
    ) -> Dict[str, Any]:
        """Execute the actual transition with deterministic enforcement."""
        try:
            # Decode canonical ingress
            try:
                import cbor2
                ingress_data = cbor2.loads(envelope.ingress_bytes)
            except ImportError:
                ingress_data = json.loads(envelope.ingress_bytes.decode('utf-8'))
            
            # Route to appropriate transition
            transition_id = semantic_id.to_transition_id()
            
            if transition_id == "AppendTrackLike":
                return self._execute_track_like(ingress_data)
            elif transition_id == "AppendTrackBoost":
                return self._execute_track_boost(ingress_data)
            elif transition_id == "AppendCanonicalTransaction":
                return self._execute_canonical_transaction(ingress_data)
            else:
                return {
                    "success": False,
                    "error": f"Unknown transition: {transition_id}"
                }
                
        except Exception as e:
            return {
                "success": False,
                "error": f"Transition execution failed: {str(e)}"
            }
    
    def _execute_track_like(self, ingress_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute track like transition."""
        # TODO: Implement actual track like logic
        output_hash = f"track_like_{hash(str(ingress_data))}"
        return {
            "success": True,
            "output": {"status": "liked", "track_id": ingress_data.get("track_id")},
            "output_hash": output_hash
        }
    
    def _execute_track_boost(self, ingress_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute track boost transition."""
        # TODO: Implement actual track boost logic
        output_hash = f"track_boost_{hash(str(ingress_data))}"
        return {
            "success": True,
            "output": {"status": "boosted", "track_id": ingress_data.get("track_id")},
            "output_hash": output_hash
        }
    
    def _execute_canonical_transaction(self, ingress_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute canonical transaction transition."""
        # TODO: Implement actual transaction logic
        output_hash = f"canonical_tx_{hash(str(ingress_data))}"
        return {
            "success": True,
            "output": {"status": "processed", "tx_data": ingress_data},
            "output_hash": output_hash
        }
    
    def _construct_commitment(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope,
        transition_result: Dict[str, Any]
    ):
        """Construct commitment for the transition."""
        if not transition_result["success"]:
            return None
        
        # Get input hash
        import hashlib
        input_hash = hashlib.sha256(envelope.ingress_bytes).hexdigest()
        
        return construct_commitment(
            transition_id=self.semantic_registry.get_capability_semantic(capability_id).to_transition_id(),
            input_hash=input_hash,
            output_hash=transition_result["output_hash"],
            epoch=envelope.execution_epoch,
            authority=envelope.authority
        )
    
    def _persist_transition_instance(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope,
        transition_result: Dict[str, Any],
        commitment
    ) -> str:
        """Persist transition instance to database."""
        try:
            from routes import record_transition_instance, TransitionInstance
            import hashlib
            
            # Generate transition instance ID
            instance_id = hashlib.sha256(
                f"{capability_id}_{envelope.execution_epoch}_{envelope.timestamp}".encode()
            ).hexdigest()
            
            # Create transition instance
            instance = TransitionInstance(
                transition_instance_id=instance_id,
                transition_id=self.semantic_registry.get_capability_semantic(capability_id).to_transition_id(),
                caused_by_capability=capability_id,
                execution_epoch=envelope.execution_epoch,
                canonical_input_hash=hashlib.sha256(envelope.ingress_bytes).hexdigest(),
                canonical_output_hash=transition_result.get("output_hash"),
                authority=envelope.authority,
                commitment_hash=commitment.commitment_hash if commitment else "",
                status="committed"
            )
            
            # Record to persistent storage
            record_transition_instance(instance)
            
            return instance_id
            
        except Exception as e:
            logger.error(f"Failed to persist transition instance: {e}")
            return ""
    
    def _submit_mutation_proposal(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope,
        transition_result: Dict[str, Any],
        commitment
    ):
        """Submit mutation proposal to external service."""
        try:
            # Import proposal bus
            from .mutation_proposal_bus import propose_mutation
            
            # Prepare canonical ingress bytes
            canonical_ingress_bytes = envelope.ingress_bytes.decode('utf-8') if isinstance(envelope.ingress_bytes, bytes) else envelope.ingress_bytes
            
            # Submit proposal to external service
            proposal_result = propose_mutation(
                capability=capability_id,
                canonical_ingress_bytes=canonical_ingress_bytes,
                authority=envelope.authority,
                proposer="capability_gateway",
                state_snapshot_ref=envelope.state_root_ref,
                metadata={
                    'execution_epoch': envelope.execution_epoch,
                    'commitment_hash': commitment.commitment_hash if commitment else None,
                    'transition_output': transition_result
                }
            )
            
            return proposal_result
            
        except Exception as e:
            logger.error(f"❌ Mutation proposal submission failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'proposal_id': None
            }
    
    def _create_audit_trail(
        self,
        capability_id: str,
        envelope: ExecutionEnvelope,
        transition_result: Dict[str, Any],
        commitment
    ) -> Dict[str, Any]:
        """Create comprehensive audit trail."""
        return {
            "capability_id": capability_id,
            "execution_epoch": envelope.execution_epoch,
            "authority": envelope.authority,
            "user_id": envelope.user_id,
            "ingress_size": len(envelope.ingress_bytes),
            "transition_result": transition_result,
            "commitment_hash": commitment.commitment_hash if commitment else None,
            "execution_timestamp": envelope.timestamp,
            "audit_version": "1.0"
        }


# Global gateway instance
_gateway = CapabilityExecutionGateway()


def get_capability_gateway() -> CapabilityExecutionGateway:
    """Get the global capability execution gateway."""
    return _gateway


def execute_capability(
    capability_id: str,
    ingress_data: Dict[str, Any],
    user_id: Optional[str] = None,
    authority: Optional[str] = None
) -> ExecutionOutcome:
    """
    Execute a capability through the gateway membrane.
    
    This is the ONLY legal way to mutate system state.
    """
    return _gateway.execute_capability(capability_id, ingress_data, user_id, authority)
