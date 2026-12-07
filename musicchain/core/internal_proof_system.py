"""
Internal Proof System

Make proof system internal - proofs become semantic objects with cryptographic identity.

This transforms proofs from runtime artifacts to semantic objects that:
- Have cryptographic identity
- Can be validated
- Can reference other proofs
- Can be stored and retrieved
- Have admissible derivations

Formal definition:
Proof ∈ StateSpace
Meaning proofs are semantic values that can themselves be validated,
referenced, and have their admissibility derived.
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib
import logging

logger = logging.getLogger(__name__)


class ProofType(Enum):
    """Types of internal proofs."""
    TRANSITION_PROOF = "transition_proof"
    INVARIANT_PROOF = "invariant_proof"
    AXIOM_PROOF = "axiom_proof"
    CONSISTENCY_PROOF = "consistency_proof"
    DERIVATION_PROOF = "derivation_proof"
    REFERENCE_PROOF = "reference_proof"


class ProofStatus(Enum):
    """Status of internal proofs."""
    VALID = "valid"
    INVALID = "invalid"
    INCOMPLETE = "incomplete"
    CONTRADICTORY = "contradictory"
    PENDING = "pending"
    REFERENCED = "referenced"


class AdmissibilityStatus(Enum):
    """Admissibility status of proofs."""
    ADMISSIBLE = "admissible"
    INADMISSIBLE = "inadmissible"
    CONDITIONALLY_ADMISSIBLE = "conditionally_admissible"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class SemanticProof:
    """
    Semantic proof object with cryptographic identity.
    
    Proofs become semantic objects that can be validated,
    referenced, and have admissible derivations.
    """
    proof_id: str
    proof_type: ProofType
    proof_content: bytes  # Canonical proof data
    cryptographic_hash: str
    referenced_proofs: List[str]  # Hashes of referenced proofs
    derivation_rules: List[str]  # Rules used in derivation
    admissibility_status: AdmissibilityStatus
    proof_status: ProofStatus
    validation_timestamp: float
    proof_metadata: Dict[str, Any]
    
    def __str__(self) -> str:
        return f"SemanticProof({self.proof_type.value}:{self.cryptographic_hash[:8]}...)"
    
    def is_valid(self) -> bool:
        """Check if proof is valid."""
        return self.proof_status == ProofStatus.VALID
    
    def is_admissible(self) -> bool:
        """Check if proof is admissible."""
        return self.admissibility_status == AdmissibilityStatus.ADMISSIBLE
    
    def has_references(self) -> bool:
        """Check if proof references other proofs."""
        return len(self.referenced_proofs) > 0
    
    def verify_integrity(self) -> bool:
        """Verify proof integrity."""
        computed_hash = hashlib.sha256(self.proof_content).hexdigest()
        return computed_hash == self.cryptographic_hash


@dataclass(frozen=True, slots=True)
class ProofReference:
    """Reference between proofs."""
    referencing_proof_id: str
    referenced_proof_id: str
    reference_type: str
    reference_context: Dict[str, Any]
    reference_hash: str
    
    def __str__(self) -> str:
        return f"ProofReference({self.referencing_proof_id[:8]}... → {self.referenced_proof_id[:8]}...)"


@dataclass(frozen=True, slots=True)
class ProofValidation:
    """Validation result for a proof."""
    proof_id: str
    validation_result: bool
    validation_errors: List[str]
    validation_timestamp: float
    validator_id: str
    validation_metadata: Dict[str, Any]
    
    def is_successful(self) -> bool:
        """Check if validation was successful."""
        return self.validation_result and len(self.validation_errors) == 0


class InternalProofSystem:
    """
    Internal proof system where proofs become semantic objects.
    
    This transforms proofs from runtime artifacts to semantic objects
    with cryptographic identity and internal validation capabilities.
    """
    
    def __init__(self, system_id: str = "internal_proof_system_v1"):
        """
        Initialize internal proof system.
        
        Args:
            system_id: Unique identifier for this proof system
        """
        self.system_id = system_id
        self.proof_store: Dict[str, SemanticProof] = {}
        self.reference_graph: Dict[str, List[str]] = {}  # proof_id -> referenced_proof_ids
        self.validation_cache: Dict[str, ProofValidation] = {}
        self.admissibility_cache: Dict[str, AdmissibilityStatus] = {}
        
        logger.info(f"🔍 Internal Proof System initialized: {system_id}")
    
    def create_semantic_proof(self, proof_type: ProofType, proof_content: bytes,
                            referenced_proofs: List[str] = None,
                            derivation_rules: List[str] = None,
                            proof_metadata: Dict[str, Any] = None) -> SemanticProof:
        """
        Create semantic proof with cryptographic identity.
        
        Args:
            proof_type: Type of proof
            proof_content: Canonical proof data
            referenced_proofs: List of referenced proof hashes
            derivation_rules: Rules used in derivation
            proof_metadata: Additional metadata
            
        Returns:
            Semantic proof object with cryptographic identity
        """
        # Compute cryptographic hash
        cryptographic_hash = hashlib.sha256(proof_content).hexdigest()
        
        # Generate proof ID
        proof_id = f"{proof_type.value}_{cryptographic_hash[:16]}"
        
        # Create semantic proof
        proof = SemanticProof(
            proof_id=proof_id,
            proof_type=proof_type,
            proof_content=proof_content,
            cryptographic_hash=cryptographic_hash,
            referenced_proofs=referenced_proofs or [],
            derivation_rules=derivation_rules or [],
            admissibility_status=AdmissibilityStatus.UNKNOWN,
            proof_status=ProofStatus.PENDING,
            validation_timestamp=0.0,
            proof_metadata=proof_metadata or {}
        )
        
        # Store proof
        self.proof_store[proof_id] = proof
        
        # Update reference graph
        if referenced_proofs:
            self.reference_graph[proof_id] = referenced_proofs
            for ref_proof_id in referenced_proofs:
                if ref_proof_id not in self.reference_graph:
                    self.reference_graph[ref_proof_id] = []
        
        logger.info(f"🔍 Created semantic proof: {proof}")
        return proof
    
    def validate_proof(self, proof_id: str, validator_id: str = "default_validator") -> ProofValidation:
        """
        Validate semantic proof internally.
        
        Args:
            proof_id: ID of proof to validate
            validator_id: ID of validator performing validation
            
        Returns:
            Validation result
        """
        if proof_id not in self.proof_store:
            return ProofValidation(
                proof_id=proof_id,
                validation_result=False,
                validation_errors=["Proof not found"],
                validation_timestamp=__import__('time').time(),
                validator_id=validator_id,
                validation_metadata={}
            )
        
        proof = self.proof_store[proof_id]
        validation_errors = []
        
        # Check cryptographic integrity
        if not proof.verify_integrity():
            validation_errors.append("Cryptographic integrity check failed")
        
        # Check referenced proofs exist
        for ref_proof_id in proof.referenced_proofs:
            if ref_proof_id not in self.proof_store:
                validation_errors.append(f"Referenced proof not found: {ref_proof_id}")
        
        # Check derivation rules are valid
        for rule in proof.derivation_rules:
            if not self._is_valid_derivation_rule(rule):
                validation_errors.append(f"Invalid derivation rule: {rule}")
        
        # Check proof content structure
        try:
            content_data = __import__('json').loads(proof.proof_content.decode('utf-8'))
            if not isinstance(content_data, dict):
                validation_errors.append("Proof content must be JSON object")
        except:
            validation_errors.append("Proof content is not valid JSON")
        
        validation_result = len(validation_errors) == 0
        
        # Create validation result
        validation = ProofValidation(
            proof_id=proof_id,
            validation_result=validation_result,
            validation_errors=validation_errors,
            validation_timestamp=__import__('time').time(),
            validator_id=validator_id,
            validation_metadata={
                'proof_type': proof.proof_type.value,
                'reference_count': len(proof.referenced_proofs),
                'derivation_rule_count': len(proof.derivation_rules)
            }
        )
        
        # Cache validation result
        self.validation_cache[proof_id] = validation
        
        # Update proof status
        if validation_result:
            # Create updated proof with VALID status
            updated_proof = SemanticProof(
                proof_id=proof.proof_id,
                proof_type=proof.proof_type,
                proof_content=proof.proof_content,
                cryptographic_hash=proof.cryptographic_hash,
                referenced_proofs=proof.referenced_proofs,
                derivation_rules=proof.derivation_rules,
                admissibility_status=proof.admissibility_status,
                proof_status=ProofStatus.VALID,
                validation_timestamp=validation.validation_timestamp,
                proof_metadata=proof.proof_metadata
            )
            self.proof_store[proof_id] = updated_proof
        else:
            # Create updated proof with INVALID status
            updated_proof = SemanticProof(
                proof_id=proof.proof_id,
                proof_type=proof.proof_type,
                proof_content=proof.proof_content,
                cryptographic_hash=proof.cryptographic_hash,
                referenced_proofs=proof.referenced_proofs,
                derivation_rules=proof.derivation_rules,
                admissibility_status=AdmissibilityStatus.INADMISSIBLE,
                proof_status=ProofStatus.INVALID,
                validation_timestamp=validation.validation_timestamp,
                proof_metadata=proof.proof_metadata
            )
            self.proof_store[proof_id] = updated_proof
        
        logger.info(f"🔍 Proof validation {'succeeded' if validation_result else 'failed'}: {proof_id}")
        return validation
    
    def determine_admissibility(self, proof_id: str) -> AdmissibilityStatus:
        """
        Determine admissibility of proof.
        
        Args:
            proof_id: ID of proof to check
            
        Returns:
            Admissibility status
        """
        if proof_id not in self.proof_store:
            return AdmissibilityStatus.UNKNOWN
        
        # Check cache first
        if proof_id in self.admissibility_cache:
            return self.admissibility_cache[proof_id]
        
        proof = self.proof_store[proof_id]
        
        # Proof must be valid to be admissible
        if proof.proof_status != ProofStatus.VALID:
            self.admissibility_cache[proof_id] = AdmissibilityStatus.INADMISSIBLE
            return AdmissibilityStatus.INADMISSIBLE
        
        # Check referenced proofs are admissible
        for ref_proof_id in proof.referenced_proofs:
            ref_admissibility = self.determine_admissibility(ref_proof_id)
            if ref_admissibility == AdmissibilityStatus.INADMISSIBLE:
                self.admissibility_cache[proof_id] = AdmissibilityStatus.INADMISSIBLE
                return AdmissibilityStatus.INADMISSIBLE
            elif ref_admissibility == AdmissibilityStatus.UNKNOWN:
                self.admissibility_cache[proof_id] = AdmissibilityStatus.CONDITIONALLY_ADMISSIBLE
                return AdmissibilityStatus.CONDITIONALLY_ADMISSIBLE
        
        # Check derivation rules are admissible
        for rule in proof.derivation_rules:
            if not self._is_admissible_derivation_rule(rule):
                self.admissibility_cache[proof_id] = AdmissibilityStatus.INADMISSIBLE
                return AdmissibilityStatus.INADMISSIBLE
        
        # All checks passed - admissible
        self.admissibility_cache[proof_id] = AdmissibilityStatus.ADMISSIBLE
        return AdmissibilityStatus.ADMISSIBLE
    
    def create_proof_reference(self, referencing_proof_id: str, referenced_proof_id: str,
                             reference_type: str, reference_context: Dict[str, Any] = None) -> ProofReference:
        """
        Create reference between proofs.
        
        Args:
            referencing_proof_id: ID of referencing proof
            referenced_proof_id: ID of referenced proof
            reference_type: Type of reference
            reference_context: Additional context
            
        Returns:
            Proof reference object
        """
        reference_data = {
            'referencing_proof_id': referencing_proof_id,
            'referenced_proof_id': referenced_proof_id,
            'reference_type': reference_type,
            'reference_context': reference_context or {}
        }
        
        reference_bytes = __import__('json').dumps(
            reference_data, sort_keys=True, separators=(',', ':')
        ).encode('utf-8')
        
        reference_hash = hashlib.sha256(reference_bytes).hexdigest()
        
        reference = ProofReference(
            referencing_proof_id=referencing_proof_id,
            referenced_proof_id=referenced_proof_id,
            reference_type=reference_type,
            reference_context=reference_context or {},
            reference_hash=reference_hash
        )
        
        # Update reference graph
        if referencing_proof_id not in self.reference_graph:
            self.reference_graph[referencing_proof_id] = []
        self.reference_graph[referencing_proof_id].append(referenced_proof_id)
        
        logger.info(f"🔍 Created proof reference: {reference}")
        return reference
    
    def get_proof_references(self, proof_id: str) -> List[ProofReference]:
        """
        Get all references for a proof.
        
        Args:
            proof_id: ID of proof
            
        Returns:
            List of proof references
        """
        references = []
        
        if proof_id in self.reference_graph:
            for ref_proof_id in self.reference_graph[proof_id]:
                reference = ProofReference(
                    referencing_proof_id=proof_id,
                    referenced_proof_id=ref_proof_id,
                    reference_type="semantic_reference",
                    reference_context={},
                    reference_hash=hashlib.sha256(
                        f"{proof_id}_{ref_proof_id}".encode()
                    ).hexdigest()
                )
                references.append(reference)
        
        return references
    
    def trace_proof_dependencies(self, proof_id: str) -> List[str]:
        """
        Trace all dependencies of a proof.
        
        Args:
            proof_id: ID of proof to trace
            
        Returns:
            List of all dependent proof IDs
        """
        dependencies = []
        visited = set()
        
        def _trace_recursive(current_proof_id: str):
            if current_proof_id in visited:
                return
            
            visited.add(current_proof_id)
            
            if current_proof_id in self.reference_graph:
                for ref_proof_id in self.reference_graph[current_proof_id]:
                    dependencies.append(ref_proof_id)
                    _trace_recursive(ref_proof_id)
        
        _trace_recursive(proof_id)
        return dependencies
    
    def _is_valid_derivation_rule(self, rule: str) -> bool:
        """Check if derivation rule is valid."""
        valid_rules = [
            "axiom_introduction",
            "invariant_derivation",
            "rule_generalization",
            "consistency_check",
            "derivation_composition",
            "transfer_rule",
            "create_user_rule",
            "create_track_rule",
            "update_balance_rule"
        ]
        return rule in valid_rules
    
    def _is_admissible_derivation_rule(self, rule: str) -> bool:
        """Check if derivation rule is admissible."""
        # For now, all valid rules are admissible
        return self._is_valid_derivation_rule(rule)
    
    def get_proof_statistics(self) -> Dict[str, Any]:
        """Get proof system statistics."""
        total_proofs = len(self.proof_store)
        valid_proofs = sum(1 for p in self.proof_store.values() if p.proof_status == ProofStatus.VALID)
        admissible_proofs = sum(1 for pid in self.proof_store.keys() 
                             if self.determine_admissibility(pid) == AdmissibilityStatus.ADMISSIBLE)
        
        proof_type_counts = {}
        for proof in self.proof_store.values():
            proof_type_counts[proof.proof_type.value] = proof_type_counts.get(proof.proof_type.value, 0) + 1
        
        return {
            'system_id': self.system_id,
            'total_proofs': total_proofs,
            'valid_proofs': valid_proofs,
            'admissible_proofs': admissible_proofs,
            'proof_type_counts': proof_type_counts,
            'reference_graph_size': len(self.reference_graph),
            'validation_cache_size': len(self.validation_cache),
            'admissibility_cache_size': len(self.admissibility_cache)
        }
    
    def export_proof_system(self, filepath: str) -> bool:
        """
        Export proof system state to file.
        
        Args:
            filepath: Path to export file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            export_data = {
                'system_id': self.system_id,
                'proofs': {pid: asdict(proof) for pid, proof in self.proof_store.items()},
                'reference_graph': self.reference_graph,
                'validation_cache': {pid: asdict(val) for pid, val in self.validation_cache.items()},
                'admissibility_cache': self.admissibility_cache,
                'export_timestamp': __import__('time').time(),
                'version': '1.0'
            }
            
            with open(filepath, 'w') as f:
                __import__('json').dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"🔍 Proof system exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export proof system: {e}")
            return False


# Global internal proof system
_internal_proof_system = None


def get_internal_proof_system(system_id: str = "internal_proof_system_v1") -> InternalProofSystem:
    """Get global internal proof system."""
    global _internal_proof_system
    if _internal_proof_system is None:
        _internal_proof_system = InternalProofSystem(system_id)
    return _internal_proof_system


def create_semantic_proof(proof_type: ProofType, proof_content: bytes,
                        referenced_proofs: List[str] = None,
                        derivation_rules: List[str] = None,
                        proof_metadata: Dict[str, Any] = None) -> SemanticProof:
    """Create semantic proof using global system."""
    system = get_internal_proof_system()
    return system.create_semantic_proof(proof_type, proof_content, referenced_proofs, derivation_rules, proof_metadata)


def validate_semantic_proof(proof_id: str, validator_id: str = "default_validator") -> ProofValidation:
    """Validate semantic proof using global system."""
    system = get_internal_proof_system()
    return system.validate_proof(proof_id, validator_id)


def determine_proof_admissibility(proof_id: str) -> AdmissibilityStatus:
    """Determine admissibility of proof using global system."""
    system = get_internal_proof_system()
    return system.determine_admissibility(proof_id)


def create_proof_reference(referencing_proof_id: str, referenced_proof_id: str,
                         reference_type: str, reference_context: Dict[str, Any] = None) -> ProofReference:
    """Create proof reference using global system."""
    system = get_internal_proof_system()
    return system.create_proof_reference(referencing_proof_id, referenced_proof_id, reference_type, reference_context)
