"""
Failure Taxonomy

Formalizes all invalid reality patterns in the constrained mutation environment.

This provides a systematic classification of every way the system can fail,
enabling precise detection, analysis, and prevention of invalid states.

The taxonomy enables:
- Precise failure classification
- Systematic failure prevention
- Comprehensive failure analysis
- Predictive failure detection
"""

from enum import Enum
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)


class FailureCategory(Enum):
    """High-level failure categories."""
    STRUCTURAL = "structural"                    # System structure violations
    SEMANTIC = "semantic"                        # Meaning and definition violations
    TEMPORAL = "temporal"                        # Time and ordering violations
    CAUSAL = "causal"                           # Causality and dependency violations
    DETERMINISTIC = "deterministic"             # Determinism violations
    AUTHORITY = "authority"                     # Permission and domain violations
    INTEGRITY = "integrity"                     # Data integrity violations
    CONSISTENCY = "consistency"                 # State consistency violations


class FailureSeverity(Enum):
    """Severity levels for failures."""
    CRITICAL = "critical"                        # System collapse
    HIGH = "high"                              # Major functionality loss
    MEDIUM = "medium"                          # Partial functionality loss
    LOW = "low"                               # Minor issues
    INFO = "info"                             # Informational only


class FailureType(Enum):
    """Specific failure types within categories."""
    
    # Structural failures
    INVALID_CAPABILITY = "invalid_capability"
    UNKNOWN_TRANSITION = "unknown_transition"
    MALFORMED_SCHEMA = "malformed_schema"
    BROKEN_DEPENDENCY = "broken_dependency"
    
    # Semantic failures
    CONCEPT_DUPLICATION = "concept_duplication"
    SEMANTIC_DRIFT = "semantic_drift"
    ONTOLOGY_EXPANSION = "ontology_expansion"
    MEANING_CONFLATION = "meaning_conflation"
    
    # Temporal failures
    EPOCH_VIOLATION = "epoch_violation"
    TEMPORAL_INCONSISTENCY = "temporal_inconsistency"
    ORDERING_VIOLATION = "ordering_violation"
    TIMING_ATTACK = "timing_attack"
    
    # Causal failures
    CAUSAL_LOOP = "causal_loop"
    MISSING_DEPENDENCY = "missing_dependency"
    CIRCULAR_DEPENDENCY = "circular_dependency"
    BROKEN_CAUSALITY = "broken_causality"
    
    # Deterministic failures
    NON_DETERMINISTIC_EXECUTION = "non_deterministic_execution"
    REPLAY_FAILURE = "replay_failure"
    RANDOMNESS_INJECTION = "randomness_injection"
    STATE_DEPENDENT_EXECUTION = "state_dependent_execution"
    
    # Authority failures
    UNAUTHORIZED_EXECUTION = "unauthorized_execution"
    AUTHORITY_MISMATCH = "authority_mismatch"
    PERMISSION_VIOLATION = "permission_violation"
    DOMAIN_INFILTRATION = "domain_infiltration"
    
    # Integrity failures
    DATA_CORRUPTION = "data_corruption"
    HASH_TAMPERING = "hash_tampering"
    COMMITMENT_BROKEN = "commitment_broken"
    SIGNATURE_INVALID = "signature_invalid"
    
    # Consistency failures
    STATE_CONSISTENCY_VIOLATION = "state_consistency_violation"
    JOURNAL_INCONSISTENCY = "journal_inconsistency"
    COMMITMENT_INCONSISTENCY = "commitment_inconsistency"
    REPLAY_INCONSISTENCY = "replay_inconsistency"


@dataclass(frozen=True)
class FailurePattern:
    """Definition of a failure pattern."""
    failure_type: FailureType
    category: FailureCategory
    severity: FailureSeverity
    description: str
    detection_criteria: List[str]
    prevention_strategies: List[str]
    recovery_procedures: List[str]
    related_patterns: Set[FailureType]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'failure_type': self.failure_type.value,
            'category': self.category.value,
            'severity': self.severity.value,
            'description': self.description,
            'detection_criteria': self.detection_criteria,
            'prevention_strategies': self.prevention_strategies,
            'recovery_procedures': self.recovery_procedures,
            'related_patterns': [rp.value for rp in self.related_patterns]
        }


class FailureTaxonomy:
    """
    Comprehensive taxonomy of system failure patterns.
    
    This provides systematic classification and analysis of all
    possible failure modes in the constrained mutation environment.
    """
    
    def __init__(self):
        """Initialize failure taxonomy."""
        self.patterns: Dict[FailureType, FailurePattern] = {}
        self._initialize_patterns()
        
        logger.info("📋 Failure Taxonomy initialized - systematic failure classification")
    
    def _initialize_patterns(self) -> None:
        """Initialize all failure patterns."""
        
        # Structural failures
        self.patterns[FailureType.INVALID_CAPABILITY] = FailurePattern(
            failure_type=FailureType.INVALID_CAPABILITY,
            category=FailureCategory.STRUCTURAL,
            severity=FailureSeverity.HIGH,
            description="Attempt to execute unknown or invalid capability",
            detection_criteria=[
                "capability_id not found in definitions",
                "capability_id has invalid format",
                "capability_id references non-existent domain"
            ],
            prevention_strategies=[
                "Validate capability definitions at startup",
                "Use capability registry with strict validation",
                "Implement capability whitelisting"
            ],
            recovery_procedures=[
                "Reject execution with clear error",
                "Log violation for security analysis",
                "Return to safe state"
            ],
            related_patterns={FailureType.UNAUTHORIZED_EXECUTION, FailureType.MALFORMED_SCHEMA}
        )
        
        self.patterns[FailureType.UNKNOWN_TRANSITION] = FailurePattern(
            failure_type=FailureType.UNKNOWN_TRANSITION,
            category=FailureCategory.STRUCTURAL,
            severity=FailureSeverity.HIGH,
            description="Attempt to execute undefined transition",
            detection_criteria=[
                "transition_id not found in transition definitions",
                "transition references non-existent capability",
                "transition has invalid parameters"
            ],
            prevention_strategies=[
                "Validate all transitions at system startup",
                "Maintain strict transition registry",
                "Implement transition type checking"
            ],
            recovery_procedures=[
                "Reject transition execution",
                "Log structural violation",
                "Maintain system integrity"
            ],
            related_patterns={FailureType.INVALID_CAPABILITY, FailureType.BROKEN_DEPENDENCY}
        )
        
        self.patterns[FailureType.MALFORMED_SCHEMA] = FailurePattern(
            failure_type=FailureType.MALFORMED_SCHEMA,
            category=FailureCategory.STRUCTURAL,
            severity=FailureSeverity.MEDIUM,
            description="Ingress data violates expected schema",
            detection_criteria=[
                "Required fields missing",
                "Field types mismatch expected schema",
                "Data format validation failure",
                "Schema version mismatch"
            ],
            prevention_strategies=[
                "Strict schema validation",
                "Canonical data normalization",
                "Schema version compatibility checking"
            ],
            recovery_procedures=[
                "Reject malformed ingress",
                "Return schema validation error",
                "Log schema violations for analysis"
            ],
            related_patterns={FailureType.DATA_CORRUPTION, FailureType.INVALID_CAPABILITY}
        )
        
        # Semantic failures
        self.patterns[FailureType.CONCEPT_DUPLICATION] = FailurePattern(
            failure_type=FailureType.CONCEPT_DUPLICATION,
            category=FailureCategory.SEMANTIC,
            severity=FailureSeverity.MEDIUM,
            description="Creation of duplicate semantic concepts",
            detection_criteria=[
                "New capability duplicates existing functionality",
                "Multiple concepts represent same meaning",
                "Semantic overlap detected in definitions"
            ],
            prevention_strategies=[
                "Semantic analysis of new concepts",
                "Hard boundary enforcement during stabilization",
                "Concept registry with uniqueness checking"
            ],
            recovery_procedures=[
                "Reject duplicate concept creation",
                "Merge overlapping concepts if appropriate",
                "Maintain semantic clarity"
            ],
            related_patterns={FailureType.SEMANTIC_DRIFT, FailureType.ONTOLOGY_EXPANSION}
        )
        
        self.patterns[FailureType.SEMANTIC_DRIFT] = FailurePattern(
            failure_type=FailureType.SEMANTIC_DRIFT,
            category=FailureCategory.SEMANTIC,
            severity=FailureSeverity.MEDIUM,
            description="Gradual shift in meaning of existing concepts",
            detection_criteria=[
                "Concept usage diverges from original definition",
                "Semantic boundaries become blurred",
                "Meaning conflation across domains"
            ],
            prevention_strategies=[
                "Regular semantic audit",
                "Strict boundary enforcement",
                "Concept definition versioning"
            ],
            recovery_procedures=[
                "Re-establish clear semantic boundaries",
                "Update concept definitions",
                "Educate on proper usage"
            ],
            related_patterns={FailureType.CONCEPT_DUPLICATION, FailureType.MEANING_CONFLATION}
        )
        
        # Temporal failures
        self.patterns[FailureType.EPOCH_VIOLATION] = FailurePattern(
            failure_type=FailureType.EPOCH_VIOLATION,
            category=FailureCategory.TEMPORAL,
            severity=FailureSeverity.HIGH,
            description="Invalid or inconsistent epoch usage",
            detection_criteria=[
                "Epoch values outside valid range",
                "Epoch ordering violations",
                "Epoch synchronization failures"
            ],
            prevention_strategies=[
                "Epoch validation at execution",
                "Centralized epoch management",
                "Epoch ordering enforcement"
            ],
            recovery_procedures=[
                "Reject invalid epoch usage",
                "Resynchronize epoch if possible",
                "Log temporal violations"
            ],
            related_patterns={FailureType.TEMPORAL_INCONSISTENCY, FailureType.ORDERING_VIOLATION}
        )
        
        self.patterns[FailureType.TEMPORAL_INCONSISTENCY] = FailurePattern(
            failure_type=FailureType.TEMPORAL_INCONSISTENCY,
            category=FailureCategory.TEMPORAL,
            severity=FailureSeverity.MEDIUM,
            description="Inconsistent temporal relationships",
            detection_criteria=[
                "Timestamps out of expected order",
                "Temporal dependency violations",
                "Time-based logic inconsistencies"
            ],
            prevention_strategies=[
                "Timestamp validation",
                "Temporal dependency checking",
                "Consistent time source usage"
            ],
            recovery_procedures=[
                "Correct temporal inconsistencies",
                "Reorder events if possible",
                "Log temporal violations"
            ],
            related_patterns={FailureType.EPOCH_VIOLATION, FailureType.ORDERING_VIOLATION}
        )
        
        # Causal failures
        self.patterns[FailureType.CAUSAL_LOOP] = FailurePattern(
            failure_type=FailureType.CAUSAL_LOOP,
            category=FailureCategory.CAUSAL,
            severity=FailureSeverity.CRITICAL,
            description="Circular causality creating infinite loops",
            detection_criteria=[
                "Transition depends on its own output",
                "Circular dependency chain detected",
                "Unbounded recursive execution"
            ],
            prevention_strategies=[
                "Dependency graph analysis",
                "Circular dependency detection",
                "Execution depth limiting"
            ],
            recovery_procedures=[
                "Break causal loops immediately",
                "Terminate problematic execution",
                "Log causal violation for analysis"
            ],
            related_patterns={FailureType.CIRCULAR_DEPENDENCY, FailureType.BROKEN_CAUSALITY}
        )
        
        self.patterns[FailureType.MISSING_DEPENDENCY] = FailurePattern(
            failure_type=FailureType.MISSING_DEPENDENCY,
            category=FailureCategory.CAUSAL,
            severity=FailureSeverity.HIGH,
            description="Required causal dependency not satisfied",
            detection_criteria=[
                "Required predecessor transition not executed",
                "State dependency not available",
                "Causal prerequisite missing"
            ],
            prevention_strategies=[
                "Dependency validation before execution",
                "Causal graph maintenance",
                "Prerequisite checking"
            ],
            recovery_procedures=[
                "Reject execution with missing dependencies",
                "Execute missing dependencies if possible",
                "Log dependency violations"
            ],
            related_patterns={FailureType.BROKEN_CAUSALITY, FailureType.BROKEN_DEPENDENCY}
        )
        
        # Deterministic failures
        self.patterns[FailureType.NON_DETERMINISTIC_EXECUTION] = FailurePattern(
            failure_type=FailureType.NON_DETERMINISTIC_EXECUTION,
            category=FailureCategory.DETERMINISTIC,
            severity=FailureSeverity.HIGH,
            description="Execution produces different results for same inputs",
            detection_criteria=[
                "Same ingress produces different outputs",
                "Random values used in deterministic context",
                "External state influences deterministic execution"
            ],
            prevention_strategies=[
                "Deterministic execution enforcement",
                "Randomness detection and blocking",
                "State isolation for deterministic operations"
            ],
            recovery_procedures=[
                "Flag non-deterministic execution",
                "Retry with deterministic enforcement",
                "Log determinism violations"
            ],
            related_patterns={FailureType.REPLAY_FAILURE, FailureType.RANDOMNESS_INJECTION}
        )
        
        self.patterns[FailureType.REPLAY_FAILURE] = FailurePattern(
            failure_type=FailureType.REPLAY_FAILURE,
            category=FailureCategory.DETERMINISTIC,
            severity=FailureSeverity.HIGH,
            description="Replay execution produces different results",
            detection_criteria=[
                "Replay output differs from original",
                "Replay commitment hash mismatch",
                "Replay state inconsistency"
            ],
            prevention_strategies=[
                "Comprehensive replay testing",
                "State snapshot management",
                "Deterministic replay enforcement"
            ],
            recovery_procedures=[
                "Investigate replay inconsistency",
                "Correct state if possible",
                "Log replay failures"
            ],
            related_patterns={FailureType.NON_DETERMINISTIC_EXECUTION, FailureType.STATE_DEPENDENT_EXECUTION}
        )
        
        # Authority failures
        self.patterns[FailureType.UNAUTHORIZED_EXECUTION] = FailurePattern(
            failure_type=FailureType.UNAUTHORIZED_EXECUTION,
            category=FailureCategory.AUTHORITY,
            severity=FailureSeverity.HIGH,
            description="Execution without proper authority",
            detection_criteria=[
                "Authority domain lacks execution permission",
                "Capability not authorized for domain",
                "Permission level insufficient"
            ],
            prevention_strategies=[
                "Authority permission validation",
                "Capability authorization checking",
                "Permission level enforcement"
            ],
            recovery_procedures=[
                "Reject unauthorized execution",
                "Log security violation",
                "Maintain authority boundaries"
            ],
            related_patterns={FailureType.AUTHORITY_MISMATCH, FailureType.PERMISSION_VIOLATION}
        )
        
        self.patterns[FailureType.AUTHORITY_MISMATCH] = FailurePattern(
            failure_type=FailureType.AUTHORITY_MISMATCH,
            category=FailureCategory.AUTHORITY,
            severity=FailureSeverity.MEDIUM,
            description="Authority domain doesn't match expected context",
            detection_criteria=[
                "Wrong authority for operation type",
                "Authority domain boundary violation",
                "Cross-authority operation without permission"
            ],
            prevention_strategies=[
                "Authority context validation",
                "Domain boundary enforcement",
                "Cross-authority permission checking"
            ],
            recovery_procedures=[
                "Reject mismatched authority usage",
                "Log authority violations",
                "Maintain domain integrity"
            ],
            related_patterns={FailureType.UNAUTHORIZED_EXECUTION, FailureType.DOMAIN_INFILTRATION}
        )
        
        # Integrity failures
        self.patterns[FailureType.DATA_CORRUPTION] = FailurePattern(
            failure_type=FailureType.DATA_CORRUPTION,
            category=FailureCategory.INTEGRITY,
            severity=FailureSeverity.CRITICAL,
            description="Data integrity violations",
            detection_criteria=[
                "Hash verification failures",
                "Data format corruption",
                "Unexpected data modifications"
            ],
            prevention_strategies=[
                "Cryptographic integrity checking",
                "Immutable data structures",
                "Regular integrity verification"
            ],
            recovery_procedures=[
                "Reject corrupted data",
                "Restore from backup if available",
                "Log integrity violations"
            ],
            related_patterns={FailureType.HASH_TAMPERING, FailureType.COMMITMENT_BROKEN}
        )
        
        self.patterns[FailureType.HASH_TAMPERING] = FailurePattern(
            failure_type=FailureType.HASH_TAMPERING,
            category=FailureCategory.INTEGRITY,
            severity=FailureSeverity.CRITICAL,
            description="Hash values have been tampered with",
            detection_criteria=[
                "Hash verification failures",
                "Inconsistent hash values",
                "Hash format violations"
            ],
            prevention_strategies=[
                "Cryptographic hash verification",
                "Hash chain integrity checking",
                "Secure hash computation"
            ],
            recovery_procedures=[
                "Reject tampered hashes",
                "Recompute correct hashes",
                "Log tampering attempts"
            ],
            related_patterns={FailureType.DATA_CORRUPTION, FailureType.COMMITMENT_BROKEN}
        )
        
        # Consistency failures
        self.patterns[FailureType.STATE_CONSISTENCY_VIOLATION] = FailurePattern(
            failure_type=FailureType.STATE_CONSISTENCY_VIOLATION,
            category=FailureCategory.CONSISTENCY,
            severity=FailureSeverity.HIGH,
            description="State consistency violations",
            detection_criteria=[
                "State invariant violations",
                "Inconsistent state transitions",
                "State dependency violations"
            ],
            prevention_strategies=[
                "State invariant validation",
                "Consistent state transitions",
                "State dependency checking"
            ],
            recovery_procedures=[
                "Reject inconsistent state",
                "Rollback to consistent state",
                "Log consistency violations"
            ],
            related_patterns={FailureType.JOURNAL_INCONSISTENCY, FailureType.COMMITMENT_INCONSISTENCY}
        )
        
        self.patterns[FailureType.JOURNAL_INCONSISTENCY] = FailurePattern(
            failure_type=FailureType.JOURNAL_INCONSISTENCY,
            category=FailureCategory.CONSISTENCY,
            severity=FailureSeverity.HIGH,
            description="Journal consistency violations",
            detection_criteria=[
                "Journal chain broken",
                "Missing journal entries",
                "Journal integrity verification failures"
            ],
            prevention_strategies=[
                "Journal integrity verification",
                "Append-only journal enforcement",
                "Regular journal consistency checks"
            ],
            recovery_procedures=[
                "Repair journal if possible",
                "Rebuild journal from sources",
                "Log journal inconsistencies"
            ],
            related_patterns={FailureType.STATE_CONSISTENCY_VIOLATION, FailureType.COMMITMENT_INCONSISTENCY}
        )
        
        logger.info(f"📊 Initialized {len(self.patterns)} failure patterns")
    
    def classify_failure(self, failure_data: Dict[str, Any]) -> Optional[FailurePattern]:
        """
        Classify a failure based on observed data.
        
        Args:
            failure_data: Observed failure characteristics
            
        Returns:
            Matching failure pattern or None
        """
        # Simple pattern matching based on failure data
        for pattern in self.patterns.values():
            if self._matches_pattern(failure_data, pattern):
                return pattern
        
        return None
    
    def _matches_pattern(self, failure_data: Dict[str, Any], pattern: FailurePattern) -> bool:
        """Check if failure data matches a pattern."""
        # Simple keyword-based matching
        description_lower = failure_data.get('description', '').lower()
        error_lower = failure_data.get('error', '').lower()
        
        # Check detection criteria
        for criterion in pattern.detection_criteria:
            criterion_lower = criterion.lower()
            if criterion_lower in description_lower or criterion_lower in error_lower:
                return True
        
        return False
    
    def get_patterns_by_category(self, category: FailureCategory) -> List[FailurePattern]:
        """Get all patterns in a specific category."""
        return [pattern for pattern in self.patterns.values() if pattern.category == category]
    
    def get_patterns_by_severity(self, severity: FailureSeverity) -> List[FailurePattern]:
        """Get all patterns with specific severity."""
        return [pattern for pattern in self.patterns.values() if pattern.severity == severity]
    
    def get_related_patterns(self, failure_type: FailureType) -> List[FailurePattern]:
        """Get patterns related to a specific failure type."""
        pattern = self.patterns.get(failure_type)
        if not pattern:
            return []
        
        related = []
        for related_type in pattern.related_patterns:
            related_pattern = self.patterns.get(related_type)
            if related_pattern:
                related.append(related_pattern)
        
        return related
    
    def get_prevention_strategies(self, failure_type: FailureType) -> List[str]:
        """Get prevention strategies for a specific failure type."""
        pattern = self.patterns.get(failure_type)
        return pattern.prevention_strategies if pattern else []
    
    def get_recovery_procedures(self, failure_type: FailureType) -> List[str]:
        """Get recovery procedures for a specific failure type."""
        pattern = self.patterns.get(failure_type)
        return pattern.recovery_procedures if pattern else []
    
    def analyze_failure_cascade(self, initial_failure: FailureType) -> List[FailurePattern]:
        """
        Analyze potential failure cascade from initial failure.
        
        Args:
            initial_failure: Initial failure type
            
        Returns:
            List of potentially related failure patterns
        """
        cascade = [self.patterns.get(initial_failure)]
        visited = set()
        
        if cascade[0]:
            visited.add(initial_failure)
            queue = list(cascade[0].related_patterns)
            
            while queue:
                current_type = queue.pop(0)
                if current_type not in visited:
                    visited.add(current_type)
                    pattern = self.patterns.get(current_type)
                    if pattern:
                        cascade.append(pattern)
                        queue.extend(pattern.related_patterns - visited)
        
        return [p for p in cascade if p is not None]
    
    def get_taxonomy_summary(self) -> Dict[str, Any]:
        """Get comprehensive taxonomy summary."""
        category_counts = {}
        severity_counts = {}
        
        for pattern in self.patterns.values():
            category = pattern.category.value
            severity = pattern.severity.value
            
            category_counts[category] = category_counts.get(category, 0) + 1
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
        
        return {
            'total_patterns': len(self.patterns),
            'categories': category_counts,
            'severities': severity_counts,
            'failure_types': [ft.value for ft in self.patterns.keys()],
            'critical_patterns': len([p for p in self.patterns.values() if p.severity == FailureSeverity.CRITICAL]),
            'high_severity_patterns': len([p for p in self.patterns.values() if p.severity == FailureSeverity.HIGH])
        }
    
    def export_taxonomy(self, filepath: str) -> bool:
        """Export complete taxonomy to file."""
        try:
            export_data = {
                'taxonomy_summary': self.get_taxonomy_summary(),
                'patterns': {ft.value: pattern.to_dict() for ft, pattern in self.patterns.items()},
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            import json
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Failure taxonomy exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export taxonomy: {e}")
            return False


# Global failure taxonomy
_failure_taxonomy = FailureTaxonomy()


def get_failure_taxonomy() -> FailureTaxonomy:
    """Get global failure taxonomy."""
    return _failure_taxonomy


def classify_failure(failure_data: Dict[str, Any]) -> Optional[FailurePattern]:
    """Classify failure using global taxonomy."""
    return _failure_taxonomy.classify_failure(failure_data)


def analyze_failure_cascade(initial_failure: FailureType) -> List[FailurePattern]:
    """Analyze failure cascade using global taxonomy."""
    return _failure_taxonomy.analyze_failure_cascade(initial_failure)


# Required import for timestamp
import time
