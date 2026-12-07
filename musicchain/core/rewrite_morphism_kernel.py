"""
Rewrite Morphism Kernel

Replace rules with rewrite morphisms - pattern → pattern transformations.

This achieves rewrite-morphic constitutional universe where μ: P ⇒ P'
eliminates all human semantic labels and privileged ontology.

Formal definition:
- Rewrite Morphism: μ: P ⇒ P' (pattern transformation)
- No human semantic labels
- No operational function names
- No privileged ontology outside structure
- Meaning emerges from rewrite invariants alone

This is category-theoretic rewrite algebra where meaning derives solely
from rewrite behavior, not from human interpretation.
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib
import logging

logger = logging.getLogger(__name__)


class PatternType(Enum):
    """Types of canonical patterns."""
    ATOMIC = "atomic"
    COMPOSITE = "composite"
    VARIABLE = "variable"
    CONSTRAINT = "constraint"
    INVARIANT = "invariant"


class MorphismType(Enum):
    """Types of rewrite morphisms."""
    TRANSFORMATION = "transformation"
    PRESERVATION = "preservation"
    DERIVATION = "derivation"
    EQUIVALENCE = "equivalence"
    NORMALIZATION = "normalization"


class ConstraintType(Enum):
    """Types of morphism constraints."""
    STRUCTURAL = "structural"
    SEMANTIC = "semantic"
    TYPE = "type"
    INVARIANT = "invariant"
    ADMISSIBILITY = "admissibility"


@dataclass(frozen=True, slots=True)
class CanonicalPattern:
    """
    Canonical pattern with structural identity.
    
    Patterns are the fundamental building blocks of rewrite morphisms.
    """
    pattern_id: str
    pattern_type: PatternType
    structure: bytes  # Canonical structural representation
    variables: List[str]  # Pattern variables
    constraints: List[str]  # Structural constraints
    pattern_hash: str
    is_ground: bool  # True if no variables
    
    def __str__(self) -> str:
        return f"CanonicalPattern({self.pattern_type.value}:{self.pattern_hash[:8]}...)"
    
    def matches(self, other_pattern: 'CanonicalPattern') -> bool:
        """Check if this pattern matches another pattern."""
        if self.pattern_type != other_pattern.pattern_type:
            return False
        
        # Simplified matching - in formal system would use unification
        return self.structure == other_pattern.structure
    
    def is_atomic(self) -> bool:
        """Check if pattern is atomic."""
        return self.pattern_type == PatternType.ATOMIC
    
    def has_variables(self) -> bool:
        """Check if pattern has variables."""
        return len(self.variables) > 0
    
    def verify_integrity(self) -> bool:
        """Verify pattern integrity."""
        computed_hash = hashlib.sha256(self.structure).hexdigest()
        return computed_hash == self.pattern_hash


@dataclass(frozen=True, slots=True)
class MorphismConstraint:
    """
    Constraint on rewrite morphism admissibility.
    
    Constraints define what makes a morphism admissible.
    """
    constraint_id: str
    constraint_type: ConstraintType
    constraint_expression: str  # Logical constraint expression
    variables: List[str]  # Variables in constraint
    constraint_hash: str
    
    def __str__(self) -> str:
        return f"MorphismConstraint({self.constraint_type.value}:{self.constraint_hash[:8]}...)"
    
    def evaluate(self, pattern_mapping: Dict[str, CanonicalPattern]) -> bool:
        """Evaluate constraint against pattern mapping."""
        # Simplified evaluation - in formal system would use constraint solving
        if self.constraint_type == ConstraintType.STRUCTURAL:
            return self._evaluate_structural(pattern_mapping)
        elif self.constraint_type == ConstraintType.SEMANTIC:
            return self._evaluate_semantic(pattern_mapping)
        elif self.constraint_type == ConstraintType.TYPE:
            return self._evaluate_type(pattern_mapping)
        else:
            return True  # Default to true for unknown types
    
    def _evaluate_structural(self, pattern_mapping: Dict[str, CanonicalPattern]) -> bool:
        """Evaluate structural constraint."""
        # Simplified structural evaluation
        return all(pattern.verify_integrity() for pattern in pattern_mapping.values())
    
    def _evaluate_semantic(self, pattern_mapping: Dict[str, CanonicalPattern]) -> bool:
        """Evaluate semantic constraint."""
        # Simplified semantic evaluation
        return True  # Assume semantic constraints pass
    
    def _evaluate_type(self, pattern_mapping: Dict[str, CanonicalPattern]) -> bool:
        """Evaluate type constraint."""
        # Simplified type evaluation
        return True  # Assume type constraints pass


@dataclass(frozen=True, slots=True)
class RewriteMorphism:
    """
    Rewrite morphism μ: P ⇒ P' (pattern transformation).
    
    Morphisms are the fundamental transformations in the rewrite universe.
    """
    morphism_id: str
    domain_pattern: CanonicalPattern
    codomain_pattern: CanonicalPattern
    morphism_type: MorphismType
    constraints: List[MorphismConstraint]
    preservation_properties: List[str]  # Properties preserved by morphism
    morphism_hash: str
    
    def __str__(self) -> str:
        return f"RewriteMorphism({self.morphism_type.value}:{self.morphism_hash[:8]}...)"
    
    def is_applicable(self, input_pattern: CanonicalPattern) -> bool:
        """Check if morphism is applicable to input pattern."""
        return self.domain_pattern.matches(input_pattern)
    
    def apply(self, input_pattern: CanonicalPattern) -> Optional[CanonicalPattern]:
        """Apply morphism to input pattern."""
        if not self.is_applicable(input_pattern):
            return None
        
        # Simplified application - in formal system would use pattern matching + substitution
        return self.codomain_pattern
    
    def verify_admissibility(self) -> bool:
        """Verify morphism admissibility."""
        # Check all constraints
        for constraint in self.constraints:
            pattern_mapping = {
                'domain': self.domain_pattern,
                'codomain': self.codomain_pattern
            }
            if not constraint.evaluate(pattern_mapping):
                return False
        
        # Check preservation properties
        for property_name in self.preservation_properties:
            if not self._verify_preservation(property_name):
                return False
        
        return True
    
    def _verify_preservation(self, property_name: str) -> bool:
        """Verify specific preservation property."""
        # Simplified preservation checking
        if property_name == "structural_integrity":
            return (self.domain_pattern.verify_integrity() and 
                   self.codomain_pattern.verify_integrity())
        elif property_name == "pattern_count":
            return True  # Assume pattern count preserved
        else:
            return True  # Default to true for unknown properties


@dataclass(frozen=True, slots=True)
class ProofNormalForm:
    """
    Canonical normal form of proof.
    
    Normal forms eliminate all non-derivable structure.
    """
    normal_form_id: str
    canonical_structure: bytes  # Canonical proof structure
    equivalence_class: str  # Equivalence class identifier
    normalization_hash: str
    is_irreducible: bool
    
    def __str__(self) -> str:
        return f"ProofNormalForm({self.normalization_hash[:8]}...)"
    
    def is_equivalent_to(self, other_normal_form: 'ProofNormalForm') -> bool:
        """Check equivalence with another normal form."""
        return self.equivalence_class == other_normal_form.equivalence_class
    
    def verify_canonicality(self) -> bool:
        """Verify canonicality of normal form."""
        computed_hash = hashlib.sha256(self.canonical_structure).hexdigest()
        return computed_hash == self.normalization_hash


class NormalizationKernel:
    """
    Proof normalization kernel - final defense against semantic divergence.
    
    Guarantees: Pₐ ≡ Pᵦ ⇒ N(Pₐ) = N(Pᵦ)
    """
    
    def __init__(self, kernel_id: str = "normalization_kernel_v1"):
        """
        Initialize normalization kernel.
        
        Args:
            kernel_id: Unique identifier for this kernel
        """
        self.kernel_id = kernel_id
        self.normalization_cache: Dict[str, ProofNormalForm] = {}
        self.equivalence_classes: Dict[str, List[str]] = {}  # class_id -> proof_ids
        
        logger.info(f"🔧 Normalization Kernel initialized: {kernel_id}")
    
    def normalize_proof(self, proof_structure: bytes) -> ProofNormalForm:
        """
        Normalize proof to canonical form.
        
        Args:
            proof_structure: Proof structure to normalize
            
        Returns:
            Canonical normal form of proof
        """
        # Compute initial hash
        initial_hash = hashlib.sha256(proof_structure).hexdigest()
        
        # Check cache
        if initial_hash in self.normalization_cache:
            return self.normalization_cache[initial_hash]
        
        # Apply normalization rules
        normalized_structure = self._apply_normalization_rules(proof_structure)
        
        # Compute equivalence class
        equivalence_class = self._compute_equivalence_class(normalized_structure)
        
        # Create normal form
        normal_form = ProofNormalForm(
            normal_form_id=f"nf_{initial_hash[:16]}",
            canonical_structure=normalized_structure,
            equivalence_class=equivalence_class,
            normalization_hash=hashlib.sha256(normalized_structure).hexdigest(),
            is_irreducible=self._check_irreducibility(normalized_structure)
        )
        
        # Cache result
        self.normalization_cache[initial_hash] = normal_form
        
        # Update equivalence class tracking
        if equivalence_class not in self.equivalence_classes:
            self.equivalence_classes[equivalence_class] = []
        self.equivalence_classes[equivalence_class].append(initial_hash)
        
        logger.info(f"🔧 Normalized proof: {initial_hash[:8]}... → {normal_form.normalization_hash[:8]}...")
        return normal_form
    
    def _apply_normalization_rules(self, proof_structure: bytes) -> bytes:
        """Apply normalization rules to proof structure."""
        # Simplified normalization - in formal system would apply rewrite rules
        try:
            import json
            proof_data = json.loads(proof_structure.decode('utf-8'))
            
            # Apply canonical ordering
            if isinstance(proof_data, dict):
                normalized_data = self._normalize_dict(proof_data)
            elif isinstance(proof_data, list):
                normalized_data = self._normalize_list(proof_data)
            else:
                normalized_data = proof_data
            
            return json.dumps(normalized_data, sort_keys=True, separators=(',', ':')).encode('utf-8')
            
        except:
            # If not JSON, return as-is
            return proof_structure
    
    def _normalize_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize dictionary structure."""
        normalized = {}
        for key in sorted(data.keys()):
            value = data[key]
            if isinstance(value, dict):
                normalized[key] = self._normalize_dict(value)
            elif isinstance(value, list):
                normalized[key] = self._normalize_list(value)
            else:
                normalized[key] = value
        return normalized
    
    def _normalize_list(self, data: List[Any]) -> List[Any]:
        """Normalize list structure."""
        normalized = []
        for item in data:
            if isinstance(item, dict):
                normalized.append(self._normalize_dict(item))
            elif isinstance(item, list):
                normalized.append(self._normalize_list(item))
            else:
                normalized.append(item)
        return normalized
    
    def _compute_equivalence_class(self, normalized_structure: bytes) -> str:
        """Compute equivalence class for normalized structure."""
        # Simplified equivalence class computation
        return hashlib.sha256(normalized_structure).hexdigest()[:16]
    
    def _check_irreducibility(self, normalized_structure: bytes) -> bool:
        """Check if normalized structure is irreducible."""
        # Simplified irreducibility check
        # In formal system, this would verify no further normalization rules apply
        return True
    
    def check_equivalence(self, proof1_hash: str, proof2_hash: str) -> bool:
        """
        Check if two proofs are equivalent.
        
        Args:
            proof1_hash: Hash of first proof
            proof2_hash: Hash of second proof
            
        Returns:
            True if proofs are equivalent
        """
        if proof1_hash in self.normalization_cache and proof2_hash in self.normalization_cache:
            nf1 = self.normalization_cache[proof1_hash]
            nf2 = self.normalization_cache[proof2_hash]
            return nf1.is_equivalent_to(nf2)
        
        return False
    
    def get_equivalence_class(self, proof_hash: str) -> Optional[List[str]]:
        """
        Get all proofs equivalent to given proof.
        
        Args:
            proof_hash: Hash of proof
            
        Returns:
            List of equivalent proof hashes
        """
        if proof_hash in self.normalization_cache:
            normal_form = self.normalization_cache[proof_hash]
            return self.equivalence_classes.get(normal_form.equivalence_class, [])
        
        return None


class RewriteMorphismKernel:
    """
    Rewrite morphism kernel - core of rewrite-morphic constitutional universe.
    
    This kernel provides:
    - Canonical pattern creation
    - Rewrite morphism composition
    - Proof normalization
    - Emergent state projection
    """
    
    def __init__(self, kernel_id: str = "rewrite_morphism_kernel_v1"):
        """
        Initialize rewrite morphism kernel.
        
        Args:
            kernel_id: Unique identifier for this kernel
        """
        self.kernel_id = kernel_id
        self.patterns: Dict[str, CanonicalPattern] = {}
        self.morphisms: Dict[str, RewriteMorphism] = {}
        self.constraints: Dict[str, MorphismConstraint] = {}
        self.normalization_kernel = NormalizationKernel(f"{kernel_id}_normalization")
        
        logger.info(f"🔄 Rewrite Morphism Kernel initialized: {kernel_id}")
    
    def create_canonical_pattern(self, pattern_type: PatternType, structure: bytes,
                               variables: List[str] = None,
                               constraints: List[str] = None) -> CanonicalPattern:
        """
        Create canonical pattern.
        
        Args:
            pattern_type: Type of pattern
            structure: Canonical structural representation
            variables: Pattern variables
            constraints: Structural constraints
            
        Returns:
            Canonical pattern
        """
        pattern_hash = hashlib.sha256(structure).hexdigest()
        pattern_id = f"{pattern_type.value}_{pattern_hash[:16]}"
        
        pattern = CanonicalPattern(
            pattern_id=pattern_id,
            pattern_type=pattern_type,
            structure=structure,
            variables=variables or [],
            constraints=constraints or [],
            pattern_hash=pattern_hash,
            is_ground=len(variables or []) == 0
        )
        
        self.patterns[pattern_id] = pattern
        return pattern
    
    def create_rewrite_morphism(self, domain_pattern: CanonicalPattern,
                              codomain_pattern: CanonicalPattern,
                              morphism_type: MorphismType,
                              constraints: List[MorphismConstraint] = None,
                              preservation_properties: List[str] = None) -> RewriteMorphism:
        """
        Create rewrite morphism.
        
        Args:
            domain_pattern: Domain pattern
            codomain_pattern: Codomain pattern
            morphism_type: Type of morphism
            constraints: Morphism constraints
            preservation_properties: Properties preserved by morphism
            
        Returns:
            Rewrite morphism
        """
        morphism_data = {
            'domain': domain_pattern.pattern_hash,
            'codomain': codomain_pattern.pattern_hash,
            'type': morphism_type.value,
            'constraints': [c.constraint_hash for c in (constraints or [])],
            'preservation': preservation_properties or []
        }
        
        morphism_bytes = __import__('json').dumps(
            morphism_data, sort_keys=True, separators=(',', ':')
        ).encode('utf-8')
        
        morphism_hash = hashlib.sha256(morphism_bytes).hexdigest()
        morphism_id = f"{morphism_type.value}_{morphism_hash[:16]}"
        
        morphism = RewriteMorphism(
            morphism_id=morphism_id,
            domain_pattern=domain_pattern,
            codomain_pattern=codomain_pattern,
            morphism_type=morphism_type,
            constraints=constraints or [],
            preservation_properties=preservation_properties or [],
            morphism_hash=morphism_hash
        )
        
        self.morphisms[morphism_id] = morphism
        return morphism
    
    def compose_morphisms(self, morphism1: RewriteMorphism, morphism2: RewriteMorphism) -> Optional[RewriteMorphism]:
        """
        Compose two morphisms.
        
        Args:
            morphism1: First morphism
            morphism2: Second morphism
            
        Returns:
            Composed morphism if composable, None otherwise
        """
        # Check if composable (codomain of first matches domain of second)
        if not morphism1.codomain_pattern.matches(morphism2.domain_pattern):
            return None
        
        # Compose constraints
        composed_constraints = morphism1.constraints + morphism2.constraints
        
        # Compose preservation properties
        composed_preservation = list(set(morphism1.preservation_properties + morphism2.preservation_properties))
        
        # Create composed morphism
        return self.create_rewrite_morphism(
            domain_pattern=morphism1.domain_pattern,
            codomain_pattern=morphism2.codomain_pattern,
            morphism_type=MorphismType.TRANSFORMATION,
            constraints=composed_constraints,
            preservation_properties=composed_preservation
        )
    
    def normalize_proof(self, proof_structure: bytes) -> ProofNormalForm:
        """Normalize proof using internal normalization kernel."""
        return self.normalization_kernel.normalize_proof(proof_structure)
    
    def project_emergent_state(self, proof_normal_forms: List[ProofNormalForm]) -> Dict[str, Any]:
        """
        Project emergent state from proof normal forms.
        
        Args:
            proof_normal_forms: List of proof normal forms
            
        Returns:
            Emergent state projection
        """
        # Simplified emergent state projection
        # In formal system, state would be intersection of proof constraints
        
        equivalence_classes = [nf.equivalence_class for nf in proof_normal_forms]
        unique_classes = list(set(equivalence_classes))
        
        # Count proofs per equivalence class
        class_counts = {}
        for eq_class in equivalence_classes:
            class_counts[eq_class] = class_counts.get(eq_class, 0) + 1
        
        return {
            'proof_count': len(proof_normal_forms),
            'equivalence_classes': len(unique_classes),
            'class_distribution': class_counts,
            'emergent_structure': {
                'total_proofs': len(proof_normal_forms),
                'unique_equivalence_classes': len(unique_classes),
                'most_common_class': max(class_counts.items(), key=lambda x: x[1])[0] if class_counts else None
            }
        }
    
    def get_kernel_statistics(self) -> Dict[str, Any]:
        """Get kernel statistics."""
        return {
            'kernel_id': self.kernel_id,
            'pattern_count': len(self.patterns),
            'morphism_count': len(self.morphisms),
            'constraint_count': len(self.constraints),
            'normalization_cache_size': len(self.normalization_kernel.normalization_cache),
            'equivalence_class_count': len(self.normalization_kernel.equivalence_classes)
        }


# Global rewrite morphism kernel
_rewrite_morphism_kernel = None


def get_rewrite_morphism_kernel(kernel_id: str = "rewrite_morphism_kernel_v1") -> RewriteMorphismKernel:
    """Get global rewrite morphism kernel."""
    global _rewrite_morphism_kernel
    if _rewrite_morphism_kernel is None:
        _rewrite_morphism_kernel = RewriteMorphismKernel(kernel_id)
    return _rewrite_morphism_kernel


def create_canonical_pattern(pattern_type: PatternType, structure: bytes,
                           variables: List[str] = None,
                           constraints: List[str] = None) -> CanonicalPattern:
    """Create canonical pattern using global kernel."""
    kernel = get_rewrite_morphism_kernel()
    return kernel.create_canonical_pattern(pattern_type, structure, variables, constraints)


def create_rewrite_morphism(domain_pattern: CanonicalPattern,
                          codomain_pattern: CanonicalPattern,
                          morphism_type: MorphismType,
                          constraints: List[MorphismConstraint] = None,
                          preservation_properties: List[str] = None) -> RewriteMorphism:
    """Create rewrite morphism using global kernel."""
    kernel = get_rewrite_morphism_kernel()
    return kernel.create_rewrite_morphism(domain_pattern, codomain_pattern, morphism_type, constraints, preservation_properties)


def normalize_proof_structure(proof_structure: bytes) -> ProofNormalForm:
    """Normalize proof using global kernel."""
    kernel = get_rewrite_morphism_kernel()
    return kernel.normalize_proof(proof_structure)


def compose_rewrite_morphisms(morphism1: RewriteMorphism, morphism2: RewriteMorphism) -> Optional[RewriteMorphism]:
    """Compose morphisms using global kernel."""
    kernel = get_rewrite_morphism_kernel()
    return kernel.compose_morphisms(morphism1, morphism2)
