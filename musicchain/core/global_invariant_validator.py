"""
Global Invariant Validator - Reality Validator

Enforces invariants across all existing layers to prevent semantic drift.

Every TransitionInstance must satisfy:
- exists in capability definition
- has valid canonical ingress
- has state_root consistency
- replay = deterministic OR flagged

This stops abstraction growth > enforcement strength → system entropy explosion
"""

import hashlib
import json
import time
from typing import Dict, Any, List, Optional, Tuple, Set
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class InvariantType(Enum):
    """Types of invariants to validate."""
    CAPABILITY_DEFINITION = "capability_definition"
    CANONICAL_INGRESS = "canonical_ingress"
    STATE_ROOT_CONSISTENCY = "state_root_consistency"
    REPLAY_DETERMINISM = "replay_determinism"
    AUTHORITY_PERMISSIONS = "authority_permissions"
    EPOCH_ORDERING = "epoch_ordering"
    COMMITMENT_INTEGRITY = "commitment_integrity"
    JOURNAL_CHAIN_INTEGRITY = "journal_chain_integrity"


class InvariantSeverity(Enum):
    """Severity levels for invariant violations."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True)
class InvariantViolation:
    """Record of invariant violation."""
    invariant_type: InvariantType
    severity: InvariantSeverity
    transition_instance_id: str
    description: str
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    timestamp: float = None
    context: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


@dataclass(frozen=True)
class ValidationResult:
    """Result of invariant validation."""
    is_valid: bool
    violations: List[InvariantViolation]
    total_checks: int
    passed_checks: int
    validation_time_ms: float
    
    @property
    def has_critical_violations(self) -> bool:
        """Check if any critical violations exist."""
        return any(v.severity == InvariantSeverity.CRITICAL for v in self.violations)
    
    @property
    def has_errors(self) -> bool:
        """Check if any error-level violations exist."""
        return any(v.severity in [InvariantSeverity.ERROR, InvariantSeverity.CRITICAL] for v in self.violations)


class GlobalInvariantValidator:
    """
    Global invariant validator across all system layers.
    
    This enforces reality constraints to prevent semantic drift
    and ensure system integrity across the entire universe.
    """
    
    def __init__(self):
        """Initialize global invariant validator."""
        self.validation_history: List[ValidationResult] = []
        self.invariant_checkers = self._initialize_checkers()
        
        logger.info("🛡️ Global Invariant Validator initialized")
    
    def validate_transition_instance(
        self,
        transition_instance_id: str,
        transition_id: str,
        caused_by_capability: str,
        execution_epoch: int,
        canonical_input_hash: str,
        canonical_output_hash: Optional[str],
        commitment_hash: str,
        authority: str,
        status: str,
        additional_data: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """
        Validate all invariants for a transition instance.
        
        This is the core "Reality Validator" that ensures
        every transition satisfies system invariants.
        
        Args:
            transition_instance_id: ID of transition instance
            transition_id: Type of transition
            caused_by_capability: Capability that caused transition
            execution_epoch: Execution epoch
            canonical_input_hash: Hash of canonical input
            canonical_output_hash: Hash of canonical output
            commitment_hash: Hash of commitment
            authority: Authority that executed transition
            status: Status of transition
            additional_data: Additional context data
            
        Returns:
            ValidationResult with all violations
        """
        start_time = time.time()
        violations = []
        total_checks = 0
        passed_checks = 0
        
        logger.info(f"🔍 Validating invariants for transition {transition_instance_id[:8]}...")
        
        # Create transition context for validation
        context = {
            'transition_instance_id': transition_instance_id,
            'transition_id': transition_id,
            'caused_by_capability': caused_by_capability,
            'execution_epoch': execution_epoch,
            'canonical_input_hash': canonical_input_hash,
            'canonical_output_hash': canonical_output_hash,
            'commitment_hash': commitment_hash,
            'authority': authority,
            'status': status,
            'additional_data': additional_data or {}
        }
        
        # Run all invariant checks
        for invariant_type, checker in self.invariant_checkers.items():
            try:
                check_result = checker(context)
                violations.extend(check_result.violations)
                total_checks += check_result.total_checks
                passed_checks += check_result.passed_checks
                
            except Exception as e:
                logger.error(f"❌ Invariant checker {invariant_type.value} failed: {e}")
                violations.append(InvariantViolation(
                    invariant_type=invariant_type,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=transition_instance_id,
                    description=f"Invariant checker failed: {str(e)}"
                ))
                total_checks += 1
        
        validation_time_ms = (time.time() - start_time) * 1000
        is_valid = len(violations) == 0
        
        result = ValidationResult(
            is_valid=is_valid,
            violations=violations,
            total_checks=total_checks,
            passed_checks=passed_checks,
            validation_time_ms=validation_time_ms
        )
        
        # Store validation result
        self.validation_history.append(result)
        
        # Log results
        if is_valid:
            logger.info(f"✅ All invariants passed for {transition_instance_id[:8]}... ({validation_time_ms:.2f}ms)")
        else:
            logger.warning(f"⚠️ {len(violations)} invariant violations for {transition_instance_id[:8]}...")
            for violation in violations:
                logger.warning(f"  {violation.severity.value.upper()}: {violation.description}")
        
        return result
    
    def validate_system_state(self) -> ValidationResult:
        """
        Validate invariants for entire system state.
        
        This checks global invariants across all layers:
        - Journal chain integrity
        - State root consistency
        - Authority permission matrix
        - Epoch ordering
        """
        start_time = time.time()
        violations = []
        total_checks = 0
        passed_checks = 0
        
        logger.info("🌍 Validating global system invariants...")
        
        # Check journal chain integrity
        try:
            from .append_only_journal import get_journal
            journal = get_journal()
            is_valid, errors = journal.verify_journal_integrity()
            
            if not is_valid:
                for error in errors:
                    violations.append(InvariantViolation(
                        invariant_type=InvariantType.JOURNAL_CHAIN_INTEGRITY,
                        severity=InvariantSeverity.CRITICAL,
                        transition_instance_id="system",
                        description=f"Journal chain integrity violation: {error}"
                    ))
            
            total_checks += 1
            if is_valid:
                passed_checks += 1
                
        except Exception as e:
            logger.error(f"❌ Journal integrity check failed: {e}")
            violations.append(InvariantViolation(
                invariant_type=InvariantType.JOURNAL_CHAIN_INTEGRITY,
                severity=InvariantSeverity.ERROR,
                transition_instance_id="system",
                description=f"Journal integrity check failed: {str(e)}"
            ))
            total_checks += 1
        
        # Check authority permission matrix consistency
        try:
            from .authority_domains import get_authority_registry
            registry = get_authority_registry()
            permission_matrix = registry.get_permission_matrix()
            
            # Validate permission matrix is complete
            domains = list(registry.authorities.keys())
            for from_domain in domains:
                for to_domain in domains:
                    if (from_domain not in permission_matrix or 
                        to_domain not in permission_matrix[from_domain]):
                        violations.append(InvariantViolation(
                            invariant_type=InvariantType.AUTHORITY_PERMISSIONS,
                            severity=InvariantSeverity.ERROR,
                            transition_instance_id="system",
                            description=f"Missing permission entry: {from_domain.value} → {to_domain.value}"
                        ))
            
            total_checks += 1
            if len([v for v in violations if v.invariant_type == InvariantType.AUTHORITY_PERMISSIONS]) == 0:
                passed_checks += 1
                
        except Exception as e:
            logger.error(f"❌ Authority permission check failed: {e}")
            violations.append(InvariantViolation(
                invariant_type=InvariantType.AUTHORITY_PERMISSIONS,
                severity=InvariantSeverity.ERROR,
                transition_instance_id="system",
                description=f"Authority permission check failed: {str(e)}"
            ))
            total_checks += 1
        
        validation_time_ms = (time.time() - start_time) * 1000
        is_valid = len(violations) == 0
        
        result = ValidationResult(
            is_valid=is_valid,
            violations=violations,
            total_checks=total_checks,
            passed_checks=passed_checks,
            validation_time_ms=validation_time_ms
        )
        
        self.validation_history.append(result)
        
        if is_valid:
            logger.info(f"✅ All global invariants passed ({validation_time_ms:.2f}ms)")
        else:
            logger.warning(f"⚠️ {len(violations)} global invariant violations")
        
        return result
    
    def _initialize_checkers(self) -> Dict[InvariantType, callable]:
        """Initialize all invariant checkers."""
        return {
            InvariantType.CAPABILITY_DEFINITION: self._check_capability_definition,
            InvariantType.CANONICAL_INGRESS: self._check_canonical_ingress,
            InvariantType.STATE_ROOT_CONSISTENCY: self._check_state_root_consistency,
            InvariantType.REPLAY_DETERMINISM: self._check_replay_determinism,
            InvariantType.AUTHORITY_PERMISSIONS: self._check_authority_permissions,
            InvariantType.EPOCH_ORDERING: self._check_epoch_ordering,
            InvariantType.COMMITMENT_INTEGRITY: self._check_commitment_integrity
        }
    
    def _check_capability_definition(self, context: Dict[str, Any]) -> ValidationResult:
        """Check if capability exists in definitions."""
        violations = []
        
        try:
            from routes import _CAPABILITY_DEFINITIONS
            
            capability_id = context['caused_by_capability']
            if capability_id not in _CAPABILITY_DEFINITIONS:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.CAPABILITY_DEFINITION,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description=f"Capability {capability_id} not found in definitions",
                    expected_value="known capability",
                    actual_value=capability_id
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.CAPABILITY_DEFINITION,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check capability definition: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_canonical_ingress(self, context: Dict[str, Any]) -> ValidationResult:
        """Check canonical ingress hash integrity."""
        violations = []
        
        try:
            # Verify canonical input hash format
            input_hash = context['canonical_input_hash']
            if not isinstance(input_hash, str) or len(input_hash) != 64:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.CANONICAL_INGRESS,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description="Invalid canonical input hash format",
                    expected_value="64-character hex string",
                    actual_value=str(input_hash)
                ))
            
            # Verify canonical output hash format if present
            output_hash = context.get('canonical_output_hash')
            if output_hash and (not isinstance(output_hash, str) or len(output_hash) != 64):
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.CANONICAL_INGRESS,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description="Invalid canonical output hash format",
                    expected_value="64-character hex string",
                    actual_value=str(output_hash)
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.CANONICAL_INGRESS,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check canonical ingress: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_state_root_consistency(self, context: Dict[str, Any]) -> ValidationResult:
        """Check state root consistency."""
        violations = []
        
        try:
            # For now, check if state root would be consistent
            # TODO: Implement actual state root verification
            execution_epoch = context['execution_epoch']
            if not isinstance(execution_epoch, int) or execution_epoch < 0:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.STATE_ROOT_CONSISTENCY,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description="Invalid execution epoch for state root",
                    expected_value="non-negative integer",
                    actual_value=str(execution_epoch)
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.STATE_ROOT_CONSISTENCY,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check state root consistency: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_replay_determinism(self, context: Dict[str, Any]) -> ValidationResult:
        """Check replay determinism or proper flagging."""
        violations = []
        
        try:
            # Check if transition is properly flagged for non-determinism
            additional_data = context.get('additional_data', {})
            is_deterministic = additional_data.get('deterministic', True)
            
            if not is_deterministic:
                # Should be flagged as non-deterministic
                if not additional_data.get('non_deterministic_reason'):
                    violations.append(InvariantViolation(
                        invariant_type=InvariantType.REPLAY_DETERMINISM,
                        severity=InvariantSeverity.WARNING,
                        transition_instance_id=context['transition_instance_id'],
                        description="Non-deterministic transition without reason flag",
                        expected_value="non_deterministic_reason field",
                        actual_value="missing"
                    ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.REPLAY_DETERMINISM,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check replay determinism: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_authority_permissions(self, context: Dict[str, Any]) -> ValidationResult:
        """Check authority has proper permissions."""
        violations = []
        
        try:
            from .authority_domains import get_authority_registry, AuthorityDomain
            
            registry = get_authority_registry()
            authority_name = context['authority']
            
            # Convert string to AuthorityDomain
            authority_domain = None
            for domain in AuthorityDomain:
                if domain.value == authority_name:
                    authority_domain = domain
                    break
            
            if not authority_domain:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.AUTHORITY_PERMISSIONS,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description=f"Unknown authority domain: {authority_name}",
                    expected_value="known authority domain",
                    actual_value=authority_name
                ))
                return ValidationResult(
                    is_valid=False,
                    violations=violations,
                    total_checks=1,
                    passed_checks=0,
                    validation_time_ms=0
                )
            
            # Check if authority can execute the capability
            capability_id = context['caused_by_capability']
            can_execute, reason = registry.can_execute_capability(capability_id, authority_domain)
            
            if not can_execute:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.AUTHORITY_PERMISSIONS,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description=f"Authority {authority_name} cannot execute capability {capability_id}",
                    expected_value="authorized capability",
                    actual_value=f"unauthorized: {reason}"
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.AUTHORITY_PERMISSIONS,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check authority permissions: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_epoch_ordering(self, context: Dict[str, Any]) -> ValidationResult:
        """Check epoch ordering consistency."""
        violations = []
        
        try:
            execution_epoch = context['execution_epoch']
            
            # Check epoch is reasonable
            current_time = time.time()
            max_reasonable_epoch = int(current_time) + 3600  # 1 hour in future
            
            if execution_epoch > max_reasonable_epoch:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.EPOCH_ORDERING,
                    severity=InvariantSeverity.WARNING,
                    transition_instance_id=context['transition_instance_id'],
                    description="Execution epoch too far in future",
                    expected_value=f"≤ {max_reasonable_epoch}",
                    actual_value=str(execution_epoch)
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.EPOCH_ORDERING,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check epoch ordering: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def _check_commitment_integrity(self, context: Dict[str, Any]) -> ValidationResult:
        """Check commitment hash integrity."""
        violations = []
        
        try:
            commitment_hash = context['commitment_hash']
            
            # Verify commitment hash format
            if not isinstance(commitment_hash, str) or len(commitment_hash) != 64:
                violations.append(InvariantViolation(
                    invariant_type=InvariantType.COMMITMENT_INTEGRITY,
                    severity=InvariantSeverity.ERROR,
                    transition_instance_id=context['transition_instance_id'],
                    description="Invalid commitment hash format",
                    expected_value="64-character hex string",
                    actual_value=str(commitment_hash)
                ))
            
        except Exception as e:
            violations.append(InvariantViolation(
                invariant_type=InvariantType.COMMITMENT_INTEGRITY,
                severity=InvariantSeverity.WARNING,
                transition_instance_id=context['transition_instance_id'],
                description=f"Failed to check commitment integrity: {str(e)}"
            ))
        
        return ValidationResult(
            is_valid=len(violations) == 0,
            violations=violations,
            total_checks=1,
            passed_checks=1 if len(violations) == 0 else 0,
            validation_time_ms=0
        )
    
    def get_validation_statistics(self) -> Dict[str, Any]:
        """Get statistics about validation history."""
        if not self.validation_history:
            return {
                'total_validations': 0,
                'successful_validations': 0,
                'failed_validations': 0,
                'total_violations': 0,
                'violation_types': {},
                'average_validation_time_ms': 0
            }
        
        total_validations = len(self.validation_history)
        successful_validations = sum(1 for v in self.validation_history if v.is_valid)
        failed_validations = total_validations - successful_validations
        total_violations = sum(len(v.violations) for v in self.validation_history)
        
        # Count violation types
        violation_types = {}
        for validation in self.validation_history:
            for violation in validation.violations:
                vtype = violation.invariant_type.value
                violation_types[vtype] = violation_types.get(vtype, 0) + 1
        
        average_validation_time = sum(v.validation_time_ms for v in self.validation_history) / total_validations
        
        return {
            'total_validations': total_validations,
            'successful_validations': successful_validations,
            'failed_validations': failed_validations,
            'total_violations': total_violations,
            'violation_types': violation_types,
            'average_validation_time_ms': average_validation_time,
            'last_validation_time': self.validation_history[-1].validation_time_ms
        }


# Global invariant validator
_invariant_validator = GlobalInvariantValidator()


def get_invariant_validator() -> GlobalInvariantValidator:
    """Get global invariant validator."""
    return _invariant_validator


def validate_transition_instance(
    transition_instance_id: str,
    transition_id: str,
    caused_by_capability: str,
    execution_epoch: int,
    canonical_input_hash: str,
    canonical_output_hash: Optional[str],
    commitment_hash: str,
    authority: str,
    status: str,
    additional_data: Optional[Dict[str, Any]] = None
) -> ValidationResult:
    """Validate transition instance using global validator."""
    return _invariant_validator.validate_transition_instance(
        transition_instance_id, transition_id, caused_by_capability,
        execution_epoch, canonical_input_hash, canonical_output_hash,
        commitment_hash, authority, status, additional_data
    )


def validate_system_state() -> ValidationResult:
    """Validate system state using global validator."""
    return _invariant_validator.validate_system_state()
