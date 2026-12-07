"""
Intrinsic Rewrite Geometry

Eliminate serialization ontology - replace JSON/dicts with canonical term geometry.

This achieves post-symbolic object universe where O := canonical term geometry
replaces dict/list/string/int structures with intrinsic canonical forms.

Formal definition:
- Term(symbol, children) - intrinsic term structure
- Hyperedge(source, target, label) - intrinsic rewrite structure
- RewriteContext(attractors, constraints) - intrinsic computational structure
- O := canonical term geometry - objects as intrinsic geometric structures

This eliminates JSON/dicts/lists as hidden semantic substrate and makes
the substrate itself canonical.
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union, FrozenSet
from dataclasses import dataclass
import hashlib
import logging

logger = logging.getLogger(__name__)


class TermSymbol:
    """
    Symbol in canonical term geometry.
    
    Replaces string keys with intrinsic symbolic structure.
    """
    
    def __init__(self, symbol_name: str, symbol_type: str = "atomic"):
        """
        Initialize term symbol.
        
        Args:
            symbol_name: Name of symbol
            symbol_type: Type classification
        """
        self._name = symbol_name
        self._type = symbol_type
        self._symbol_hash = None
    
    def get_name(self) -> str:
        """Get symbol name."""
        return self._name
    
    def get_type(self) -> str:
        """Get symbol type."""
        return self._type
    
    def get_symbol_hash(self) -> str:
        """Get symbol hash."""
        if self._symbol_hash is None:
            symbol_data = f"{self._name}:{self._type}"
            self._symbol_hash = hashlib.sha256(symbol_data.encode()).hexdigest()
        return self._symbol_hash
    
    def is_atomic(self) -> bool:
        """Check if symbol is atomic."""
        return self._type == "atomic"
    
    def is_composite(self) -> bool:
        """Check if symbol is composite."""
        return self._type == "composite"
    
    def __str__(self) -> str:
        """String representation."""
        return f"Symbol({self._name}:{self._type})"
    
    def __eq__(self, other) -> bool:
        """Equality based on hash."""
        if not isinstance(other, TermSymbol):
            return False
        return self.get_symbol_hash() == other.get_symbol_hash()
    
    def __hash__(self) -> int:
        """Hash based on symbol hash."""
        return hash(self.get_symbol_hash())


class Term:
    """
    Canonical term in intrinsic rewrite geometry.
    
    Replaces dict/list structures with intrinsic term geometry.
    """
    
    def __init__(self, symbol: TermSymbol, children: List['Term'] = None):
        """
        Initialize canonical term.
        
        Args:
            symbol: Term symbol
            children: Child terms
        """
        self._symbol = symbol
        self._children = tuple(children or [])  # Immutable tuple
        self._term_hash = None
        self._arity = len(self._children)
    
    def get_symbol(self) -> TermSymbol:
        """Get term symbol."""
        return self._symbol
    
    def get_children(self) -> Tuple['Term', ...]:
        """Get child terms."""
        return self._children
    
    def get_arity(self) -> int:
        """Get term arity."""
        return self._arity
    
    def is_atomic(self) -> bool:
        """Check if term is atomic."""
        return self._arity == 0
    
    def is_composite(self) -> bool:
        """Check if term is composite."""
        return self._arity > 0
    
    def get_term_hash(self) -> str:
        """Get term hash."""
        if self._term_hash is None:
            # Compute canonical hash from symbol and children
            components = [self._symbol.get_symbol_hash()]
            for child in self._children:
                components.append(child.get_term_hash())
            
            combined = ":".join(components)
            self._term_hash = hashlib.sha256(combined.encode()).hexdigest()
        return self._term_hash
    
    def get_canonical_form(self) -> bytes:
        """Get canonical form bytes."""
        if self.is_atomic():
            return f"ATOM:{self._symbol.get_name()}".encode()
        else:
            child_forms = [child.get_canonical_form().decode() for child in self._children]
            return f"COMP:{self._symbol.get_name()}({','.join(child_forms)})".encode()
    
    def substitute(self, variable: Term, replacement: Term) -> 'Term':
        """
        Substitute variable with replacement.
        
        Args:
            variable: Variable term to substitute
            replacement: Replacement term
            
        Returns:
            Term after substitution
        """
        if self.get_term_hash() == variable.get_term_hash():
            return replacement
        
        if self.is_atomic():
            return self
        
        # Recursively substitute in children
        new_children = []
        for child in self._children:
            new_children.append(child.substitute(variable, replacement))
        
        return Term(self._symbol, new_children)
    
    def __str__(self) -> str:
        """String representation."""
        if self.is_atomic():
            return str(self._symbol)
        else:
            child_strs = [str(child) for child in self._children]
            return f"{self._symbol}({','.join(child_strs)})"
    
    def __eq__(self, other) -> bool:
        """Equality based on term hash."""
        if not isinstance(other, Term):
            return False
        return self.get_term_hash() == other.get_term_hash()
    
    def __hash__(self) -> int:
        """Hash based on term hash."""
        return hash(self.get_term_hash())


class Hyperedge:
    """
    Hyperedge in intrinsic rewrite geometry.
    
    Replaces function-like morphisms with intrinsic rewrite structure.
    """
    
    def __init__(self, source_term: Term, target_term: Term, edge_label: TermSymbol = None):
        """
        Initialize hyperedge.
        
        Args:
            source_term: Source term
            target_term: Target term
            edge_label: Edge label symbol
        """
        self._source = source_term
        self._target = target_term
        self._label = edge_label or TermSymbol("rewrite", "edge")
        self._hyperedge_hash = None
    
    def get_source(self) -> Term:
        """Get source term."""
        return self._source
    
    def get_target(self) -> Term:
        """Get target term."""
        return self._target
    
    def get_label(self) -> TermSymbol:
        """Get edge label."""
        return self._label
    
    def get_hyperedge_hash(self) -> str:
        """Get hyperedge hash."""
        if self._hyperedge_hash is None:
            components = [
                self._source.get_term_hash(),
                self._target.get_term_hash(),
                self._label.get_symbol_hash()
            ]
            combined = ":".join(components)
            self._hyperedge_hash = hashlib.sha256(combined.encode()).hexdigest()
        return self._hyperedge_hash
    
    def is_applicable_to(self, input_term: Term) -> bool:
        """
        Check if hyperedge is applicable to input term.
        
        Args:
            input_term: Input term
            
        Returns:
            True if applicable
        """
        return self._source.get_term_hash() == input_term.get_term_hash()
    
    def apply(self, input_term: Term) -> Optional[Term]:
        """
        Apply hyperedge to input term.
        
        Args:
            input_term: Input term
            
        Returns:
            Resulting term if applicable
        """
        if not self.is_applicable_to(input_term):
            return None
        
        # Simplified application - return target
        # In formal system would perform pattern matching and substitution
        return self._target
    
    def __str__(self) -> str:
        """String representation."""
        return f"{self._source} --{self._label}--> {self._target}"
    
    def __eq__(self, other) -> bool:
        """Equality based on hyperedge hash."""
        if not isinstance(other, Hyperedge):
            return False
        return self.get_hyperedge_hash() == other.get_hyperedge_hash()
    
    def __hash__(self) -> int:
        """Hash based on hyperedge hash."""
        return hash(self.get_hyperedge_hash())


class RewriteContext:
    """
    Rewrite context in intrinsic geometry.
    
    Replaces procedural execution with constraint field saturation.
    """
    
    def __init__(self, context_id: str = "rewrite_context_v1"):
        """
        Initialize rewrite context.
        
        Args:
            context_id: Context identifier
        """
        self.context_id = context_id
        self._terms: Dict[str, Term] = {}  # term_hash -> term
        self._hyperedges: Dict[str, Hyperedge] = {}  # hyperedge_hash -> hyperedge
        self._attractors: Set[str] = set()  # term hashes that are attractors
        self._constraints: Set[str] = set()  # constraint identifiers
        self._saturation_field: Dict[str, float] = {}  # term_hash -> saturation value
    
    def add_term(self, term: Term) -> str:
        """
        Add term to context.
        
        Args:
            term: Term to add
            
        Returns:
            Term hash
        """
        term_hash = term.get_term_hash()
        self._terms[term_hash] = term
        return term_hash
    
    def add_hyperedge(self, hyperedge: Hyperedge) -> str:
        """
        Add hyperedge to context.
        
        Args:
            hyperedge: Hyperedge to add
            
        Returns:
            Hyperedge hash
        """
        hyperedge_hash = hyperedge.get_hyperedge_hash()
        self._hyperedges[hyperedge_hash] = hyperedge
        
        # Add source and target terms
        self.add_term(hyperedge.get_source())
        self.add_term(hyperedge.get_target())
        
        return hyperedge_hash
    
    def add_attractor(self, term: Term) -> str:
        """
        Add attractor term.
        
        Args:
            term: Attractor term
            
        Returns:
            Term hash
        """
        term_hash = self.add_term(term)
        self._attractors.add(term_hash)
        return term_hash
    
    def add_constraint(self, constraint_id: str) -> None:
        """
        Add constraint to context.
        
        Args:
            constraint_id: Constraint identifier
        """
        self._constraints.add(constraint_id)
    
    def is_attractor(self, term: Term) -> bool:
        """
        Check if term is attractor.
        
        Args:
            term: Term to check
            
        Returns:
            True if attractor
        """
        return term.get_term_hash() in self._attractors
    
    def get_applicable_hyperedges(self, term: Term) -> List[Hyperedge]:
        """
        Get hyperedges applicable to term.
        
        Args:
            term: Input term
            
        Returns:
            List of applicable hyperedges
        """
        applicable = []
        for hyperedge in self._hyperedges.values():
            if hyperedge.is_applicable_to(term):
                applicable.append(hyperedge)
        return applicable
    
    def compute_saturation_field(self, term: Term) -> float:
        """
        Compute saturation field value for term.
        
        Args:
            term: Term to evaluate
            
        Returns:
            Saturation value (0.0 to 1.0)
        """
        term_hash = term.get_term_hash()
        
        if term_hash in self._saturation_field:
            return self._saturation_field[term_hash]
        
        # Simplified saturation computation
        # In formal system would use constraint field dynamics
        
        base_saturation = 0.5
        
        # Increase saturation near attractors
        if self.is_attractor(term):
            base_saturation += 0.3
        
        # Increase saturation based on applicable hyperedges
        applicable_count = len(self.get_applicable_hyperedges(term))
        saturation_boost = min(0.2, applicable_count * 0.05)
        
        saturation = min(1.0, base_saturation + saturation_boost)
        self._saturation_field[term_hash] = saturation
        
        return saturation
    
    def converge_to_attractor(self, initial_term: Term, max_iterations: int = 100) -> Term:
        """
        Converge term to attractor through field dynamics.
        
        Args:
            initial_term: Starting term
            max_iterations: Maximum convergence iterations
            
        Returns:
            Converged term
        """
        current_term = initial_term
        
        for iteration in range(max_iterations):
            # Check if current term is attractor
            if self.is_attractor(current_term):
                break
            
            # Get applicable hyperedges
            applicable_hyperedges = self.get_applicable_hyperedges(current_term)
            
            if not applicable_hyperedges:
                break
            
            # Choose hyperedge with highest saturation target
            best_hyperedge = None
            best_saturation = 0.0
            
            for hyperedge in applicable_hyperedges:
                target_term = hyperedge.get_target()
                target_saturation = self.compute_saturation_field(target_term)
                
                if target_saturation > best_saturation:
                    best_saturation = target_saturation
                    best_hyperedge = hyperedge
            
            if best_hyperedge:
                current_term = best_hyperedge.apply(current_term)
            else:
                break
        
        return current_term
    
    def get_context_statistics(self) -> Dict[str, Any]:
        """Get context statistics."""
        return {
            'context_id': self.context_id,
            'term_count': len(self._terms),
            'hyperedge_count': len(self._hyperedges),
            'attractor_count': len(self._attractors),
            'constraint_count': len(self._constraints),
            'average_saturation': sum(self._saturation_field.values()) / len(self._saturation_field) if self._saturation_field else 0.0
        }


class IntrinsicRewriteGeometry:
    """
    Intrinsic rewrite geometry - post-symbolic object universe.
    
    Implements O := canonical term geometry where objects are intrinsic
    geometric structures rather than serialized representations.
    """
    
    def __init__(self, geometry_id: str = "intrinsic_rewrite_geometry_v1"):
        """
        Initialize intrinsic rewrite geometry.
        
        Args:
            geometry_id: Unique identifier for this geometry
        """
        self.geometry_id = geometry_id
        self.global_context = RewriteContext(f"{geometry_id}_global")
        self.term_registry: Dict[str, Term] = {}  # term_hash -> term
        self.hyperedge_registry: Dict[str, Hyperedge] = {}  # hyperedge_hash -> hyperedge
        
        logger.info(f"🌐 Intrinsic Rewrite Geometry initialized: {geometry_id}")
    
    def create_atomic_term(self, symbol_name: str, symbol_type: str = "atomic") -> Term:
        """
        Create atomic term.
        
        Args:
            symbol_name: Symbol name
            symbol_type: Symbol type
            
        Returns:
            Atomic term
        """
        symbol = TermSymbol(symbol_name, symbol_type)
        term = Term(symbol)
        
        self.term_registry[term.get_term_hash()] = term
        self.global_context.add_term(term)
        
        return term
    
    def create_composite_term(self, symbol_name: str, children: List[Term]) -> Term:
        """
        Create composite term.
        
        Args:
            symbol_name: Symbol name
            children: Child terms
            
        Returns:
            Composite term
        """
        symbol = TermSymbol(symbol_name, "composite")
        term = Term(symbol, children)
        
        self.term_registry[term.get_term_hash()] = term
        self.global_context.add_term(term)
        
        return term
    
    def create_hyperedge(self, source_term: Term, target_term: Term, 
                        edge_label: str = "rewrite") -> Hyperedge:
        """
        Create hyperedge.
        
        Args:
            source_term: Source term
            target_term: Target term
            edge_label: Edge label
            
        Returns:
            Hyperedge
        """
        label_symbol = TermSymbol(edge_label, "edge")
        hyperedge = Hyperedge(source_term, target_term, label_symbol)
        
        self.hyperedge_registry[hyperedge.get_hyperedge_hash()] = hyperedge
        self.global_context.add_hyperedge(hyperedge)
        
        return hyperedge
    
    def create_attractor(self, term: Term) -> Term:
        """
        Create attractor term.
        
        Args:
            term: Term to make attractor
            
        Returns:
            Attractor term
        """
        self.global_context.add_attractor(term)
        return term
    
    def compute_geometry(self, initial_term: Term) -> Dict[str, Any]:
        """
        Compute geometry dynamics for term.
        
        Args:
            initial_term: Initial term
            
        Returns:
            Geometry computation results
        """
        # Converge to attractor
        converged_term = self.global_context.converge_to_attractor(initial_term)
        
        # Compute saturation values
        initial_saturation = self.global_context.compute_saturation_field(initial_term)
        converged_saturation = self.global_context.compute_saturation_field(converged_term)
        
        # Get applicable hyperedges
        applicable_hyperedges = self.global_context.get_applicable_hyperedges(initial_term)
        
        return {
            'initial_term_hash': initial_term.get_term_hash(),
            'converged_term_hash': converged_term.get_term_hash(),
            'converged_to_attractor': self.global_context.is_attractor(converged_term),
            'initial_saturation': initial_saturation,
            'converged_saturation': converged_saturation,
            'saturation_change': converged_saturation - initial_saturation,
            'applicable_hyperedges': len(applicable_hyperedges),
            'convergence_path': f"{initial_term.get_term_hash()} → {converged_term.get_term_hash()}"
        }
    
    def get_geometry_statistics(self) -> Dict[str, Any]:
        """Get geometry statistics."""
        return {
            'geometry_id': self.geometry_id,
            'term_registry_size': len(self.term_registry),
            'hyperedge_registry_size': len(self.hyperedge_registry),
            'global_context_stats': self.global_context.get_context_statistics()
        }


# Global intrinsic rewrite geometry
_intrinsic_rewrite_geometry = None


def get_intrinsic_rewrite_geometry(geometry_id: str = "intrinsic_rewrite_geometry_v1") -> IntrinsicRewriteGeometry:
    """Get global intrinsic rewrite geometry."""
    global _intrinsic_rewrite_geometry
    if _intrinsic_rewrite_geometry is None:
        _intrinsic_rewrite_geometry = IntrinsicRewriteGeometry(geometry_id)
    return _intrinsic_rewrite_geometry


def create_atomic_term(symbol_name: str, symbol_type: str = "atomic") -> Term:
    """Create atomic term using global geometry."""
    geometry = get_intrinsic_rewrite_geometry()
    return geometry.create_atomic_term(symbol_name, symbol_type)


def create_composite_term(symbol_name: str, children: List[Term]) -> Term:
    """Create composite term using global geometry."""
    geometry = get_intrinsic_rewrite_geometry()
    return geometry.create_composite_term(symbol_name, children)


def create_rewrite_hyperedge(source_term: Term, target_term: Term, 
                           edge_label: str = "rewrite") -> Hyperedge:
    """Create rewrite hyperedge using global geometry."""
    geometry = get_intrinsic_rewrite_geometry()
    return geometry.create_hyperedge(source_term, target_term, edge_label)


def compute_term_geometry(initial_term: Term) -> Dict[str, Any]:
    """Compute geometry for term using global geometry."""
    geometry = get_intrinsic_rewrite_geometry()
    return geometry.compute_geometry(initial_term)
