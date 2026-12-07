"""Deterministic State Engine - Strict ordering, no randomness, no wall-clock.

Implements production-grade deterministic state machine:
- Strict transaction ordering
- No randomness in execution
- No wall-clock dependencies
- Deterministic state transitions
- Reproducible execution results

CRITICAL: Determinism is required for consensus correctness
CRITICAL: All nodes must produce identical state given same inputs
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class DeterministicState:
    """Deterministic state representation."""
    __slots__ = ('state_root', 'state_data', 'version', 'timestamp', 'checksum')
    
    state_root: str
    state_data: Dict[str, Any]
    version: int
    timestamp: datetime  # For logging only, not execution
    checksum: str


@dataclass
class DeterministicTransition:
    """Deterministic transition."""
    __slots__ = ('transition_id', 'inputs', 'operation', 'nonce', 'deterministic_hash')
    
    transition_id: str
    inputs: Dict[str, Any]
    operation: str
    nonce: int  # Prevents replay attacks
    deterministic_hash: str


@dataclass
class ExecutionResult:
    """Result of deterministic execution."""
    __slots__ = ('success', 'new_state', 'state_changes', 'execution_trace', 'gas_used')
    
    success: bool
    new_state: DeterministicState
    state_changes: Dict[str, Any]
    execution_trace: List[str]
    gas_used: int


@dataclass
class DeterminismMetrics:
    """Determinism enforcement metrics."""
    __slots__ = ('total_executions', 'determinism_violations', 'avg_execution_time', 'state_size_bytes')
    
    total_executions: int = 0
    determinism_violations: int = 0
    avg_execution_time: float = 0.0
    state_size_bytes: int = 0


class DeterministicStateEngine:
    """
    Deterministic state machine engine.
    
    Enforces strict determinism for consensus
    with no randomness or wall-clock dependencies.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize deterministic state engine.
        
        Args:
            config: Configuration for deterministic execution
        """
        self.config = config or {}
        
        # Determinism configuration
        self.strict_ordering = self.config.get("strict_ordering", True)
        self.no_randomness = self.config.get("no_randomness", True)
        self.no_wall_clock = self.config.get("no_wall_clock", True)
        self.deterministic_seed = self.config.get("deterministic_seed", 0)
        self.max_state_size = self.config.get("max_state_size", 1048576)  # 1MB
        
        # State management
        self.current_state: Optional[DeterministicState] = None
        self.state_history: List[DeterministicState] = []
        self.transition_queue: List[DeterministicTransition] = []
        self.processed_nonces: set[int] = set()
        
        # Deterministic operations registry
        self.operations: Dict[str, Any] = {}
        
        # Performance tracking
        self.metrics = DeterminismMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Initialize deterministic operations
        self._initialize_deterministic_operations()
        
        logger.info(f"Initialized deterministic state engine with strict_ordering={self.strict_ordering}")
    
    def initialize_state(self, initial_state: Dict[str, Any]) -> DeterministicState:
        """
        Initialize deterministic state machine.
        
        Args:
            initial_state: Initial state data
            
        Returns:
            Initial deterministic state
        """
        try:
            with self.lock:
                # Create initial state
                state_root = self._compute_state_root(initial_state)
                
                deterministic_state = DeterministicState(
                    state_root=state_root,
                    state_data=initial_state.copy(),
                    version=1,
                    timestamp=datetime.utcnow(),  # For logging only
                    checksum=self._compute_state_checksum(initial_state)
                )
                
                self.current_state = deterministic_state
                self.state_history.append(deterministic_state)
                
                logger.info(f"Initialized deterministic state with root {state_root[:16]}")
                
                return deterministic_state
                
        except Exception as e:
            logger.error(f"Failed to initialize state: {e}")
            raise
    
    def apply_transition(self, transition: DeterministicTransition) -> ExecutionResult:
        """
        Apply deterministic transition.
        
        Args:
            transition: Transition to apply
            
        Returns:
            Execution result
        """
        try:
            start_time = time.time()
            
            with self.lock:
                # Validate determinism constraints
                self._validate_determinism_constraints(transition)
                
                # Check nonce
                if transition.nonce in self.processed_nonces:
                    raise ValueError(f"Nonce {transition.nonce} already processed")
                
                # Get operation handler
                operation_handler = self.operations.get(transition.operation)
                if not operation_handler:
                    raise ValueError(f"Unknown operation: {transition.operation}")
                
                # Execute transition deterministically
                new_state_data, state_changes, execution_trace = operation_handler(
                    self.current_state.state_data,
                    transition.inputs,
                    self.deterministic_seed
                )
                
                # Create new state
                new_state_root = self._compute_state_root(new_state_data)
                new_state = DeterministicState(
                    state_root=new_state_root,
                    state_data=new_state_data,
                    version=self.current_state.version + 1,
                    timestamp=datetime.utcnow(),  # For logging only
                    checksum=self._compute_state_checksum(new_state_data)
                )
                
                # Update state
                self.current_state = new_state
                self.state_history.append(new_state)
                self.processed_nonces.add(transition.nonce)
                
                # Create execution result
                execution_time = time.time() - start_time
                result = ExecutionResult(
                    success=True,
                    new_state=new_state,
                    state_changes=state_changes,
                    execution_trace=execution_trace,
                    gas_used=self._calculate_gas_used(state_changes)
                )
                
                # Update metrics
                self.metrics.total_executions += 1
                self.metrics.avg_execution_time = (
                    (self.metrics.avg_execution_time * (self.metrics.total_executions - 1) + 
                     execution_time) / self.metrics.total_executions
                )
                self.metrics.state_size_bytes = len(str(new_state_data).encode('utf-8'))
                
                logger.debug(f"Applied transition {transition.transition_id} in {execution_time:.3f}s")
                
                return result
                
        except Exception as e:
            logger.error(f"Failed to apply transition: {e}")
            
            # Create failed result
            return ExecutionResult(
                success=False,
                new_state=self.current_state or DeterministicState("", {}, 0, datetime.utcnow(), ""),
                state_changes={},
                execution_trace=[f"Error: {str(e)}"],
                gas_used=0
            )
    
    def verify_determinism(self, state_a: DeterministicState, state_b: DeterministicState) -> bool:
        """
        Verify two states are identical (determinism check).
        
        Args:
            state_a: First state
            state_b: Second state
            
        Returns:
            True if states are identical
        """
        try:
            # Compare state roots first (fast check)
            if state_a.state_root != state_b.state_root:
                logger.warning(f"State root mismatch: {state_a.state_root[:16]} != {state_b.state_root[:16]}")
                return False
            
            # Compare checksums
            if state_a.checksum != state_b.checksum:
                logger.warning(f"State checksum mismatch: {state_a.checksum[:16]} != {state_b.checksum[:16]}")
                return False
            
            # Deep compare state data
            if state_a.state_data != state_b.state_data:
                logger.warning("State data mismatch found")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify determinism: {e}")
            return False
    
    def replay_deterministically(self, transitions: List[DeterministicTransition]) -> List[ExecutionResult]:
        """
        Replay transitions deterministically.
        
        Args:
            transitions: List of transitions to replay
            
        Returns:
            List of execution results
        """
        try:
            start_time = time.time()
            
            with self.lock:
                # Sort transitions by nonce for strict ordering
                if self.strict_ordering:
                    sorted_transitions = sorted(transitions, key=lambda t: t.nonce)
                else:
                    sorted_transitions = transitions
                
                results = []
                
                for transition in sorted_transitions:
                    result = self.apply_transition(transition)
                    results.append(result)
                    
                    if not result.success:
                        logger.error(f"Transition {transition.transition_id} failed during replay")
                        break
                
                end_time = time.time()
                logger.info(f"Replayed {len(transitions)} transitions deterministically in {end_time - start_time:.3f}s")
                
                return results
                
        except Exception as e:
            logger.error(f"Failed to replay deterministically: {e}")
            raise
    
    def get_deterministic_hash(self, data: Any) -> str:
        """
        Get deterministic hash of data.
        
        Args:
            data: Data to hash
            
        Returns:
            Deterministic hash
        """
        try:
            # Use canonical JSON serialization
            import json
            canonical_json = json.dumps(data, sort_keys=True, separators=(',', ':'))
            return hashlib.sha256(canonical_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute deterministic hash: {e}")
            raise
    
    def get_state_at_version(self, version: int) -> Optional[DeterministicState]:
        """
        Get state at specific version.
        
        Args:
            version: State version
            
        Returns:
            State at version or None
        """
        try:
            with self.lock:
                for state in self.state_history:
                    if state.version == version:
                        return state
                
                return None
                
        except Exception as e:
            logger.error(f"Failed to get state at version: {e}")
            return None
    
    def get_determinism_statistics(self) -> Dict[str, Any]:
        """
        Get determinism engine statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                return {
                    'total_executions': self.metrics.total_executions,
                    'determinism_violations': self.metrics.determinism_violations,
                    'determinism_rate_percent': (
                        ((self.metrics.total_executions - self.metrics.determinism_violations) / 
                         max(self.metrics.total_executions, 1)) * 100
                    ),
                    'avg_execution_time_ms': self.metrics.avg_execution_time * 1000,
                    'state_size_bytes': self.metrics.state_size_bytes,
                    'current_state_version': self.current_state.version if self.current_state else 0,
                    'total_state_versions': len(self.state_history),
                    'processed_nonces': len(self.processed_nonces),
                    'registered_operations': len(self.operations),
                    'strict_ordering': self.strict_ordering,
                    'no_randomness': self.no_randomness,
                    'no_wall_clock': self.no_wall_clock,
                    'deterministic_seed': self.deterministic_seed,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get determinism statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def _validate_determinism_constraints(self, transition: DeterministicTransition) -> None:
        """Validate transition against determinism constraints."""
        try:
            # Check for randomness in inputs
            if self.no_randomness:
                self._check_no_randomness(transition.inputs)
            
            # Check for wall-clock dependencies
            if self.no_wall_clock:
                self._check_no_wall_clock(transition.inputs)
            
            # Validate deterministic hash
            computed_hash = self.get_deterministic_hash({
                'transition_id': transition.transition_id,
                'inputs': transition.inputs,
                'operation': transition.operation,
                'nonce': transition.nonce
            })
            
            if transition.deterministic_hash != computed_hash:
                raise ValueError(f"Transition hash mismatch: expected {computed_hash[:16]}, got {transition.deterministic_hash[:16]}")
                
        except Exception as e:
            logger.error(f"Determinism constraint validation failed: {e}")
            raise
    
    def _check_no_randomness(self, data: Any) -> None:
        """Check data contains no randomness."""
        try:
            import json
            data_str = json.dumps(data, sort_keys=True)
            
            # Check for common randomness indicators
            randomness_indicators = ['random', 'rand', 'uuid', 'timestamp', 'time()']
            
            for indicator in randomness_indicators:
                if indicator in data_str.lower():
                    raise ValueError(f"Randomness detected: {indicator} found in transition data")
                    
        except Exception as e:
            logger.error(f"Failed to check for randomness: {e}")
            raise
    
    def _check_no_wall_clock(self, data: Any) -> None:
        """Check data contains no wall-clock dependencies."""
        try:
            import json
            data_str = json.dumps(data, sort_keys=True)
            
            # Check for time-related fields (unless they're deterministic)
            time_indicators = ['current_time', 'now()', 'datetime.now', 'time.time']
            
            for indicator in time_indicators:
                if indicator in data_str.lower():
                    raise ValueError(f"Wall-clock dependency detected: {indicator} found in transition data")
                    
        except Exception as e:
            logger.error(f"Failed to check for wall-clock dependencies: {e}")
            raise
    
    def _compute_state_root(self, state_data: Dict[str, Any]) -> str:
        """Compute deterministic state root."""
        try:
            return self.get_deterministic_hash(state_data)
            
        except Exception as e:
            logger.error(f"Failed to compute state root: {e}")
            raise
    
    def _compute_state_checksum(self, state_data: Dict[str, Any]) -> str:
        """Compute state checksum for integrity verification."""
        try:
            import json
            state_json = json.dumps(state_data, sort_keys=True, separators=(',', ':'))
            return hashlib.sha256(state_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute state checksum: {e}")
            raise
    
    def _calculate_gas_used(self, state_changes: Dict[str, Any]) -> int:
        """Calculate gas used for state changes."""
        try:
            # Simple gas calculation based on state changes
            # In production, this would be more sophisticated
            return len(str(state_changes)) * 1  # 1 gas per byte
            
        except Exception as e:
            logger.error(f"Failed to calculate gas used: {e}")
            return 0
    
    def _initialize_deterministic_operations(self) -> None:
        """Initialize deterministic operation handlers."""
        try:
            # Register basic deterministic operations
            
            # Addition operation
            def deterministic_add(state: Dict[str, Any], inputs: Dict[str, Any], seed: int) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
                key = inputs.get('key')
                value = inputs.get('value', 0)
                
                if key is None:
                    raise ValueError("Add operation requires 'key' parameter")
                
                # Deterministic addition
                current_value = state.get(key, 0)
                new_value = current_value + value
                
                new_state = state.copy()
                new_state[key] = new_value
                
                changes = {key: new_value}
                trace = [f"ADD {key}: {current_value} + {value} = {new_value}"]
                
                return new_state, changes, trace
            
            # Subtraction operation
            def deterministic_subtract(state: Dict[str, Any], inputs: Dict[str, Any], seed: int) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
                key = inputs.get('key')
                value = inputs.get('value', 0)
                
                if key is None:
                    raise ValueError("Subtract operation requires 'key' parameter")
                
                # Deterministic subtraction
                current_value = state.get(key, 0)
                new_value = current_value - value
                
                new_state = state.copy()
                new_state[key] = new_value
                
                changes = {key: new_value}
                trace = [f"SUBTRACT {key}: {current_value} - {value} = {new_value}"]
                
                return new_state, changes, trace
            
            # Transfer operation
            def deterministic_transfer(state: Dict[str, Any], inputs: Dict[str, Any], seed: int) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
                from_key = inputs.get('from')
                to_key = inputs.get('to')
                amount = inputs.get('amount', 0)
                
                if from_key is None or to_key is None:
                    raise ValueError("Transfer operation requires 'from' and 'to' parameters")
                
                # Deterministic transfer
                from_balance = state.get(from_key, 0)
                to_balance = state.get(to_key, 0)
                
                if from_balance < amount:
                    raise ValueError(f"Insufficient balance: {from_balance} < {amount}")
                
                new_state = state.copy()
                new_state[from_key] = from_balance - amount
                new_state[to_key] = to_balance + amount
                
                changes = {
                    from_key: new_state[from_key],
                    to_key: new_state[to_key]
                }
                trace = [f"TRANSFER {amount}: {from_key} -> {to_key}"]
                
                return new_state, changes, trace
            
            # Register operations
            self.operations['add'] = deterministic_add
            self.operations['subtract'] = deterministic_subtract
            self.operations['transfer'] = deterministic_transfer
            
            logger.info(f"Initialized {len(self.operations)} deterministic operations")
            
        except Exception as e:
            logger.error(f"Failed to initialize deterministic operations: {e}")
            raise


def create_deterministic_state_engine(config: Optional[Dict[str, Any]] = None) -> DeterministicStateEngine:
    """
    Convenience function to create deterministic state engine.
    
    Args:
        config: Configuration for deterministic execution
        
    Returns:
        Initialized deterministic state engine
    """
    return DeterministicStateEngine(config)


def apply_deterministic_transition(
    state: DeterministicState,
    transition: DeterministicTransition,
    config: Optional[Dict[str, Any]] = None
) -> ExecutionResult:
    """
    Convenience function to apply deterministic transition.
    
    Args:
        state: Current deterministic state
        transition: Transition to apply
        config: Configuration for deterministic execution
        
    Returns:
        Execution result
    """
    engine = create_deterministic_state_engine(config)
    engine.initialize_state(state.state_data)
    return engine.apply_transition(transition)
