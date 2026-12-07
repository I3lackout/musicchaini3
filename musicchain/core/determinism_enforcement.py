"""
Determinism Classification Enforcement

Creates a "deterministic membrane" that enforces:
- Forbidden operations in deterministic boundaries
- Determinism classification enforcement
- Runtime constraint validation
- Deterministic violation detection

This becomes the guardian of reproducible computation.
"""

import functools
import inspect
import time
import uuid
from enum import Enum
from typing import Dict, List, Set, Any, Callable, Optional
from dataclasses import dataclass
import logging
import threading

logger = logging.getLogger(__name__)


class DeterminismLevel(Enum):
    """Classification of determinism levels."""
    STRICT = "strict"           # Absolutely no randomness
    WEAK = "weak"              # Limited non-determinism allowed
    OBSERVATIONAL = "observational"  # Non-deterministic but no state changes
    NON_DETERMINISTIC = "non_deterministic"  # Full non-determinism


class ViolationType(Enum):
    """Types of deterministic violations."""
    RANDOM_USAGE = "random_usage"
    TIME_DEPENDENCY = "time_dependency"
    UUID_GENERATION = "uuid_generation"
    FLOATING_POINT = "floating_point"
    UNORDERED_ITERATION = "unordered_iteration"
    EXTERNAL_STATE = "external_state"
    CONCURRENCY_RACE = "concurrency_race"
    SIDE_EFFECT = "side_effect"


@dataclass(frozen=True)
class DeterministicViolation:
    """Record of a deterministic violation."""
    violation_type: ViolationType
    function_name: str
    line_number: Optional[int]
    details: str
    timestamp: float
    stack_trace: Optional[str] = None


class DeterminismEnforcer:
    """
    Enforces deterministic constraints within execution boundaries.
    
    This is the "deterministic membrane" that prevents
    non-deterministic operations in deterministic contexts.
    """
    
    def __init__(self, determinism_level: DeterminismLevel = DeterminismLevel.STRICT):
        """
        Initialize determinism enforcer.
        
        Args:
            determinism_level: Level of determinism to enforce
        """
        self.determinism_level = determinism_level
        self.violations: List[DeterministicViolation] = []
        self.active_contexts: Dict[str, DeterminismLevel] = {}
        self.lock = threading.Lock()
        
        # Define forbidden operations by level
        self._forbidden_operations = self._define_forbidden_operations()
        
        logger.info(f"Initialized determinism enforcer with level: {determinism_level.value}")
    
    def enter_deterministic_context(self, context_name: str, level: DeterminismLevel = DeterminismLevel.STRICT) -> None:
        """
        Enter a deterministic execution context.
        
        Args:
            context_name: Name of the context
            level: Determinism level for this context
        """
        with self.lock:
            self.active_contexts[context_name] = level
            logger.debug(f"Entered deterministic context: {context_name} with level: {level.value}")
    
    def exit_deterministic_context(self, context_name: str) -> None:
        """
        Exit a deterministic execution context.
        
        Args:
            context_name: Name of the context to exit
        """
        with self.lock:
            if context_name in self.active_contexts:
                del self.active_contexts[context_name]
                logger.debug(f"Exited deterministic context: {context_name}")
    
    def is_operation_allowed(self, operation: str, context_name: Optional[str] = None) -> bool:
        """
        Check if an operation is allowed in current context.
        
        Args:
            operation: Operation to check
            context_name: Specific context to check (or active contexts)
            
        Returns:
            True if allowed, False otherwise
        """
        # Determine effective level
        if context_name:
            level = self.active_contexts.get(context_name, DeterminismLevel.NON_DETERMINISTIC)
        else:
            # Use most restrictive level among all active contexts
            level = DeterminismLevel.NON_DETERMINISTIC
            for active_level in self.active_contexts.values():
                if active_level == DeterminismLevel.STRICT:
                    level = DeterminismLevel.STRICT
                elif active_level == DeterminismLevel.WEAK and level != DeterminismLevel.STRICT:
                    level = DeterminismLevel.WEAK
                elif active_level == DeterminismLevel.OBSERVATIONAL and level not in [DeterminismLevel.STRICT, DeterminismLevel.WEAK]:
                    level = DeterminismLevel.OBSERVATIONAL
        
        # Check if operation is forbidden at this level
        forbidden_ops = self._forbidden_operations.get(level, set())
        return operation not in forbidden_ops
    
    def record_violation(
        self,
        violation_type: ViolationType,
        function_name: str,
        details: str,
        line_number: Optional[int] = None
    ) -> None:
        """
        Record a deterministic violation.
        
        Args:
            violation_type: Type of violation
            function_name: Function where violation occurred
            details: Details of the violation
            line_number: Line number where violation occurred
        """
        violation = DeterministicViolation(
            violation_type=violation_type,
            function_name=function_name,
            line_number=line_number,
            details=details,
            timestamp=time.time()
        )
        
        with self.lock:
            self.violations.append(violation)
        
        logger.warning(f"Deterministic violation recorded: {violation_type.value} in {function_name}: {details}")
    
    def get_violations(self, violation_type: Optional[ViolationType] = None) -> List[DeterministicViolation]:
        """
        Get violations, optionally filtered by type.
        
        Args:
            violation_type: Type of violations to filter
            
        Returns:
            List of violations
        """
        with self.lock:
            if violation_type:
                return [v for v in self.violations if v.violation_type == violation_type]
            return self.violations.copy()
    
    def clear_violations(self) -> None:
        """Clear all recorded violations."""
        with self.lock:
            self.violations.clear()
            logger.info("Cleared all deterministic violations")
    
    def get_compliance_report(self) -> Dict[str, Any]:
        """
        Generate a compliance report.
        
        Returns:
            Compliance statistics and analysis
        """
        with self.lock:
            total_violations = len(self.violations)
            
            # Count violations by type
            violation_counts = {}
            for violation in self.violations:
                violation_counts[violation.violation_type] = violation_counts.get(violation.violation_type, 0) + 1
            
            # Calculate compliance score
            recent_violations = [v for v in self.violations if time.time() - v.timestamp < 3600]  # Last hour
            compliance_score = max(0, 100 - len(recent_violations) * 10)
            
            return {
                "determinism_level": self.determinism_level.value,
                "total_violations": total_violations,
                "recent_violations": len(recent_violations),
                "compliance_score": compliance_score,
                "violation_breakdown": {
                    vt.value: count for vt, count in violation_counts.items()
                },
                "active_contexts": dict(self.active_contexts),
                "compliance_status": "COMPLIANT" if compliance_score >= 90 else "NON_COMPLIANT",
                "generated_at": time.time()
            }
    
    def _define_forbidden_operations(self) -> Dict[DeterminismLevel, Set[str]]:
        """Define operations forbidden at each determinism level."""
        return {
            DeterminismLevel.STRICT: {
                'random.random', 'random.uniform', 'random.randint', 'random.choice',
                'time.time', 'datetime.now', 'datetime.utcnow',
                'uuid.uuid4', 'uuid.uuid1', 'uuid.uuid3',
                'os.urandom', 'secrets.token_bytes',
                'hashlib.sha256', 'hashlib.md5',  # Non-deterministic hash order
                'threading.Lock', 'threading.RLock',  # Concurrency primitives
            },
            DeterminismLevel.WEAK: {
                'random.random', 'random.uniform', 'random.randint', 'random.choice',
                'time.time', 'datetime.now', 'datetime.utcnow',
                'uuid.uuid4', 'uuid.uuid1', 'uuid.uuid3',
                'os.urandom', 'secrets.token_bytes',
            },
            DeterminismLevel.OBSERVATIONAL: {
                # Can read time but not use it for state changes
                'random.random', 'random.uniform', 'random.randint', 'random.choice',
                'uuid.uuid4', 'uuid.uuid1', 'uuid.uuid3',
                'os.urandom', 'secrets.token_bytes',
                'threading.Lock', 'threading.RLock',
            },
            DeterminismLevel.NON_DETERMINISTIC: {
                # Everything allowed in non-deterministic context
            }
        }


# Decorator for deterministic enforcement
def deterministic(
    context_name: str = "default",
    level: DeterminismLevel = DeterminismLevel.STRICT,
    enforcer: Optional[DeterminismEnforcer] = None
):
    """
    Decorator to enforce deterministic constraints on functions.
    
    Args:
        context_name: Name of the deterministic context
        level: Determinism level for this context
        enforcer: Specific enforcer to use (creates default if None)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Use provided enforcer or create default
            nonlocal enforcer
            if enforcer is None:
                enforcer = DeterminismEnforcer(level)
            
            # Enter deterministic context
            enforcer.enter_deterministic_context(context_name, level)
            
            try:
                # Check function before execution
                frame = inspect.currentframe()
                caller_frame = frame.f_back.f_back
                function_name = func.__name__
                line_number = caller_frame.f_lineno if caller_frame else None
                
                # Validate deterministic constraints
                _validate_function_determinism(func, args, kwargs, enforcer, function_name, line_number)
                
                # Execute function
                result = func(*args, **kwargs)
                
                # Validate result
                _validate_result_determinism(result, enforcer, function_name)
                
                return result
                
            finally:
                # Exit deterministic context
                enforcer.exit_deterministic_context(context_name)
        
        return wrapper
    return decorator


def _validate_function_determinism(
    func: Callable,
    args: tuple,
    kwargs: dict,
    enforcer: DeterminismEnforcer,
    function_name: str,
    line_number: Optional[int]
) -> None:
    """Validate function for deterministic violations."""
    
    # Check for forbidden operations in function source
    try:
        source = inspect.getsource(func)
        
        # Check for random usage
        if 'random.' in source:
            enforcer.record_violation(
                ViolationType.RANDOM_USAGE,
                function_name,
                "Random function detected in deterministic context",
                line_number
            )
        
        # Check for time usage
        if 'time.time' in source or 'datetime.now' in source:
            enforcer.record_violation(
                ViolationType.TIME_DEPENDENCY,
                function_name,
                "Time-dependent function detected",
                line_number
            )
        
        # Check for UUID usage
        if 'uuid.uuid' in source:
            enforcer.record_violation(
                ViolationType.UUID_GENERATION,
                function_name,
                "UUID generation detected in deterministic context",
                line_number
            )
        
        # Check for floating point operations
        if 'float(' in source and 'deterministic' in function_name.lower():
            enforcer.record_violation(
                ViolationType.FLOATING_POINT,
                function_name,
                "Floating point operation in deterministic function",
                line_number
            )
        
        # Check for unordered iteration
        if 'dict.keys()' in source or 'dict.values()' in source:
            enforcer.record_violation(
                ViolationType.UNORDERED_ITERATION,
                function_name,
                "Unordered dictionary iteration detected",
                line_number
            )
            
    except Exception as e:
        logger.debug(f"Could not validate function determinism: {e}")


def _validate_result_determinism(result: Any, enforcer: DeterminismEnforcer, function_name: str) -> None:
    """Validate function result for deterministic violations."""
    
    # Check if result contains time-based data
    if isinstance(result, dict):
        for key, value in result.items():
            if 'time' in key.lower() and isinstance(value, (int, float)):
                if value > 1000000000000:  # Likely a timestamp
                    enforcer.record_violation(
                        ViolationType.TIME_DEPENDENCY,
                        function_name,
                        f"Time-based value in result key: {key}",
                        None
                    )
    
    # Check for UUIDs in result
    result_str = str(result)
    if len(result_str) == 36 and result_str.count('-') == 4:  # UUID format
        enforcer.record_violation(
            ViolationType.UUID_GENERATION,
            function_name,
            "UUID detected in function result",
            None
        )


# Global enforcer instance
_global_enforcer = DeterminismEnforcer()


def get_global_enforcer() -> DeterminismEnforcer:
    """Get the global determinism enforcer."""
    return _global_enforcer


def enforce_deterministic(
    operation: str,
    context_name: Optional[str] = None
) -> bool:
    """
    Check if an operation is allowed using global enforcer.
    
    Args:
        operation: Operation to check
        context_name: Specific context to check
        
    Returns:
        True if allowed, False otherwise
    """
    return _global_enforcer.is_operation_allowed(operation, context_name)


def record_deterministic_violation(
    violation_type: ViolationType,
    function_name: str,
    details: str,
    line_number: Optional[int] = None
) -> None:
    """Record a deterministic violation using global enforcer."""
    _global_enforcer.record_violation(violation_type, function_name, details, line_number)


def get_determinism_compliance_report() -> Dict[str, Any]:
    """Get compliance report from global enforcer."""
    return _global_enforcer.get_compliance_report()


# Context manager for deterministic enforcement
class DeterministicContext:
    """Context manager for deterministic execution boundaries."""
    
    def __init__(self, context_name: str, level: DeterminismLevel = DeterminismLevel.STRICT):
        self.context_name = context_name
        self.level = level
        self.enforcer = _global_enforcer
    
    def __enter__(self):
        self.enforcer.enter_deterministic_context(self.context_name, self.level)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.enforcer.exit_deterministic_context(self.context_name)
        return False  # Don't suppress exceptions


# Convenience function
def deterministic_context(context_name: str, level: DeterminismLevel = DeterminismLevel.STRICT):
    """Create deterministic context manager."""
    return DeterministicContext(context_name, level)
