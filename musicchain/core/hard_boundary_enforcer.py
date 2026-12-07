"""
Hard Boundary Enforcer

Prevents new abstraction types for 1 cycle to stop semantic drift.

This enforces:
abstraction growth ≤ enforcement strength

Without this, system entropy explosion occurs from:
- "fixing syntax while expanding ontology" (danger sign)
- accidental duplication of meaning across layers
- concept proliferation without invariant enforcement

This is the "freezing" mechanism that stabilizes the universe.
"""

import time
import hashlib
from typing import Dict, Any, Set, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class AbstractionType(Enum):
    """Types of abstractions currently allowed."""
    CAPABILITY = "capability"
    TRANSITION = "transition"
    AUTHORITY = "authority"
    STATE = "state"
    COMMITMENT = "commitment"
    INGRESS = "ingress"
    JOURNAL = "journal"
    INVARIANT = "invariant"
    SEMANTIC = "semantic"
    EPOCH = "epoch"


class BoundaryViolation(Enum):
    """Types of boundary violations."""
    NEW_ABSTRACTION_TYPE = "new_abstraction_type"
    CONCEPT_DUPLICATION = "concept_duplication"
    ONTOLOGY_EXPANSION = "ontology_expansion"
    SEMANTIC_DRIFT = "semantic_drift"
    UNAUTHORIZED_ABSTRACTION = "unauthorized_abstraction"


@dataclass(frozen=True)
class BoundaryEnforcement:
    """Definition of boundary enforcement."""
    allowed_abstraction_types: Set[AbstractionType]
    max_new_concepts_per_cycle: int
    current_cycle_start: float
    cycle_duration_hours: int
    new_concepts_this_cycle: Set[str]
    enforcement_active: bool = True
    
    def __post_init__(self):
        if self.current_cycle_start == 0:
            object.__setattr__(self, 'current_cycle_start', time.time())


@dataclass(frozen=True)
class BoundaryViolationRecord:
    """Record of boundary violation."""
    violation_type: BoundaryViolation
    attempted_abstraction: str
    reason: str
    timestamp: float
    context: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


class HardBoundaryEnforcer:
    """
    Enforces hard boundaries to prevent abstraction explosion.
    
    This is the "freezing" mechanism that stabilizes the universe
    by preventing new abstraction types during the stabilization phase.
    """
    
    def __init__(self):
        """Initialize hard boundary enforcer."""
        self.enforcement = BoundaryEnforcement(
            allowed_abstraction_types={
                AbstractionType.CAPABILITY,
                AbstractionType.TRANSITION,
                AbstractionType.AUTHORITY,
                AbstractionType.STATE,
                AbstractionType.COMMITMENT,
                AbstractionType.INGRESS,
                AbstractionType.JOURNAL,
                AbstractionType.INVARIANT,
                AbstractionType.SEMANTIC,
                AbstractionType.EPOCH
            },
            max_new_concepts_per_cycle=0,  # FREEZE: no new concepts
            current_cycle_start=time.time(),
            cycle_duration_hours=24,  # 1 day cycles
            new_concepts_this_cycle=set(),
            enforcement_active=True
        )
        
        self.violations: List[BoundaryViolationRecord] = []
        
        logger.info("🧊 Hard Boundary Enforcer initialized - STABILIZATION PHASE ACTIVE")
        logger.info(f"🚫 MAX NEW CONCEPTS PER CYCLE: {self.enforcement.max_new_concepts_per_cycle}")
        logger.info(f"⏰ CYCLE DURATION: {self.enforcement.cycle_duration_hours} hours")
    
    def check_abstraction_allowed(
        self,
        abstraction_name: str,
        abstraction_type: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if abstraction is allowed under current boundary enforcement.
        
        Args:
            abstraction_name: Name of abstraction being created
            abstraction_type: Type of abstraction
            context: Additional context
            
        Returns:
            Tuple of (is_allowed, reason)
        """
        if not self.enforcement.enforcement_active:
            return True, None
        
        # Check if abstraction type is allowed
        try:
            ab_type = AbstractionType(abstraction_type)
            if ab_type not in self.enforcement.allowed_abstraction_types:
                violation = BoundaryViolationRecord(
                    violation_type=BoundaryViolation.NEW_ABSTRACTION_TYPE,
                    attempted_abstraction=abstraction_name,
                    reason=f"Abstraction type '{abstraction_type}' not allowed during stabilization phase",
                    context=context
                )
                self.violations.append(violation)
                
                logger.error(f"🚫 BOUNDARY VIOLATION: New abstraction type '{abstraction_type}' - {abstraction_name}")
                return False, f"Abstraction type '{abstraction_type}' not allowed during stabilization"
                
        except ValueError:
            violation = BoundaryViolationRecord(
                violation_type=BoundaryViolation.NEW_ABSTRACTION_TYPE,
                attempted_abstraction=abstraction_name,
                reason=f"Unknown abstraction type '{abstraction_type}'",
                context=context
            )
            self.violations.append(violation)
            
            logger.error(f"🚫 BOUNDARY VIOLATION: Unknown abstraction type '{abstraction_type}' - {abstraction_name}")
            return False, f"Unknown abstraction type '{abstraction_type}'"
        
        # Check concept limits
        if abstraction_name in self.enforcement.new_concepts_this_cycle:
            violation = BoundaryViolationRecord(
                violation_type=BoundaryViolation.CONCEPT_DUPLICATION,
                attempted_abstraction=abstraction_name,
                reason=f"Concept '{abstraction_name}' already created this cycle",
                context=context
            )
            self.violations.append(violation)
            
            logger.warning(f"⚠️ BOUNDARY WARNING: Concept duplication '{abstraction_name}'")
            return False, f"Concept '{abstraction_name}' already created this cycle"
        
        # Check if we're at concept limit for cycle
        if len(self.enforcement.new_concepts_this_cycle) >= self.enforcement.max_new_concepts_per_cycle:
            violation = BoundaryViolationRecord(
                violation_type=BoundaryViolation.ONTOLOGY_EXPANSION,
                attempted_abstraction=abstraction_name,
                reason=f"Maximum new concepts ({self.enforcement.max_new_concepts_per_cycle}) reached for this cycle",
                context=context
            )
            self.violations.append(violation)
            
            logger.error(f"🚫 BOUNDARY VIOLATION: Concept limit reached - {abstraction_name}")
            return False, f"Concept limit ({self.enforcement.max_new_concepts_per_cycle}) reached for this cycle"
        
        # Check for semantic drift (similar concepts)
        if self._detect_semantic_drift(abstraction_name):
            violation = BoundaryViolationRecord(
                violation_type=BoundaryViolation.SEMANTIC_DRIFT,
                attempted_abstraction=abstraction_name,
                reason=f"Concept '{abstraction_name}' appears to duplicate existing semantics",
                context=context
            )
            self.violations.append(violation)
            
            logger.warning(f"⚠️ BOUNDARY WARNING: Semantic drift detected - {abstraction_name}")
            return False, f"Semantic drift detected for '{abstraction_name}'"
        
        # If we get here, concept is allowed
        # Add to new concepts for this cycle
        new_concepts = set(self.enforcement.new_concepts_this_cycle)
        new_concepts.add(abstraction_name)
        
        # Update enforcement (create new object since frozen)
        object.__setattr__(self.enforcement, 'new_concepts_this_cycle', new_concepts)
        
        logger.info(f"✅ Abstraction allowed: {abstraction_name} ({abstraction_type})")
        return True, None
    
    def _detect_semantic_drift(self, abstraction_name: str) -> bool:
        """Detect if abstraction name indicates semantic drift."""
        # Check for common drift patterns
        drift_patterns = [
            "manager", "handler", "processor", "controller",
            "service", "factory", "builder", "creator",
            "adapter", "wrapper", "proxy", "decorator"
        ]
        
        abstraction_lower = abstraction_name.lower()
        
        # Check if name contains drift pattern AND is not already known
        for pattern in drift_patterns:
            if pattern in abstraction_lower:
                # This might be semantic drift - needs manual review
                return True
        
        return False
    
    def check_cycle_expired(self) -> bool:
        """Check if current enforcement cycle has expired."""
        cycle_end = self.enforcement.current_cycle_start + (self.enforcement.cycle_duration_hours * 3600)
        return time.time() >= cycle_end
    
    def start_new_cycle(self) -> None:
        """Start a new enforcement cycle."""
        object.__setattr__(self.enforcement, 'current_cycle_start', time.time())
        object.__setattr__(self.enforcement, 'new_concepts_this_cycle', set())
        
        logger.info("🔄 Started new boundary enforcement cycle")
        logger.info(f"📊 Previous cycle had {len(self.violations)} violations")
    
    def get_boundary_status(self) -> Dict[str, Any]:
        """Get current boundary enforcement status."""
        cycle_end = self.enforcement.current_cycle_start + (self.enforcement.cycle_duration_hours * 3600)
        time_remaining = max(0, cycle_end - time.time())
        
        return {
            'enforcement_active': self.enforcement.enforcement_active,
            'max_new_concepts_per_cycle': self.enforcement.max_new_concepts_per_cycle,
            'current_concepts_this_cycle': len(self.enforcement.new_concepts_this_cycle),
            'new_concepts_this_cycle': list(self.enforcement.new_concepts_this_cycle),
            'cycle_start': self.enforcement.current_cycle_start,
            'cycle_end': cycle_end,
            'time_remaining_hours': time_remaining / 3600,
            'total_violations': len(self.violations),
            'violation_types': {
                vt.value: len([v for v in self.violations if v.violation_type == vt])
                for vt in BoundaryViolation
            },
            'allowed_abstraction_types': [at.value for at in self.enforcement.allowed_abstraction_types]
        }
    
    def set_enforcement_active(self, active: bool) -> None:
        """Set enforcement active status."""
        object.__setattr__(self.enforcement, 'enforcement_active', active)
        
        if active:
            logger.info("🧊 Hard boundary enforcement ACTIVATED")
        else:
            logger.info("🔓 Hard boundary enforcement DEACTIVATED")
    
    def set_max_concepts_per_cycle(self, max_concepts: int) -> None:
        """Set maximum new concepts per cycle."""
        object.__setattr__(self.enforcement, 'max_new_concepts_per_cycle', max_concepts)
        logger.info(f"📊 Max concepts per cycle set to: {max_concepts}")
    
    def get_violations_by_type(self, violation_type: BoundaryViolation) -> List[BoundaryViolationRecord]:
        """Get violations by type."""
        return [v for v in self.violations if v.violation_type == violation_type]
    
    def clear_violations(self) -> None:
        """Clear violation history."""
        self.violations.clear()
        logger.info("🧹 Boundary violation history cleared")
    
    def export_enforcement_report(self, filepath: str) -> bool:
        """Export enforcement report to file."""
        try:
            report = {
                'boundary_status': self.get_boundary_status(),
                'violations': [asdict(v) for v in self.violations],
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            import json
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Boundary enforcement report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export enforcement report: {e}")
            return False


# Global boundary enforcer
_boundary_enforcer = HardBoundaryEnforcer()


def get_boundary_enforcer() -> HardBoundaryEnforcer:
    """Get global hard boundary enforcer."""
    return _boundary_enforcer


def check_abstraction_allowed(
    abstraction_name: str,
    abstraction_type: str,
    context: Optional[Dict[str, Any]] = None
) -> Tuple[bool, Optional[str]]:
    """Check if abstraction is allowed using global enforcer."""
    return _boundary_enforcer.check_abstraction_allowed(abstraction_name, abstraction_type, context)


def set_boundary_enforcement_active(active: bool) -> None:
    """Set boundary enforcement active status using global enforcer."""
    _boundary_enforcer.set_enforcement_active(active)


def get_boundary_status() -> Dict[str, Any]:
    """Get boundary status using global enforcer."""
    return _boundary_enforcer.get_boundary_status()
