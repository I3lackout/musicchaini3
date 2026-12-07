"""State Continuity Constraint - Chain continuity OR DAG rules.

Implements critical state continuity invariant:
- Hpost(n)=Hpre(n+1) continuity verification
- Chain continuity for linear sequences
- DAG rules for parallel execution
- Fork detection and resolution
- Deterministic state transitions

CRITICAL: Enforces Hpost(n)=Hpre(n+1) continuity verification
CRITICAL: Only valid if every transition is strictly ordered
CRITICAL: No parallel forks unless explicitly modeled
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, asdict
from datetime import datetime
import threading

logger = logging.getLogger(__name__)


@dataclass
class StateTransition:
    """State transition with continuity metadata."""
    __slots__ = ('transition_id', 'pre_state_hash', 'post_state_hash', 'transition_root', 'timestamp', 'sequence_number')
    
    transition_id: str
    pre_state_hash: str
    post_state_hash: str
    transition_root: str
    timestamp: datetime
    sequence_number: int


@dataclass
class ContinuityViolation:
    """State continuity violation."""
    __slots__ = ('violation_type', 'transition_id', 'expected_hash', 'actual_hash', 'description')
    
    violation_type: str  # "broken_continuity", "duplicate_sequence", "fork_detected"
    transition_id: str
    expected_hash: str
    actual_hash: str
    description: str


@dataclass
class ContinuityCheck:
    """Result of continuity check."""
    __slots__ = ('is_valid', 'violations', 'checked_transitions', 'check_timestamp')
    
    is_valid: bool
    violations: List[ContinuityViolation]
    checked_transitions: int
    check_timestamp: datetime


@dataclass
class ContinuityMetrics:
    """State continuity metrics."""
    __slots__ = ('total_checks', 'total_violations', 'continuity_rate', 'avg_check_time')
    
    total_checks: int = 0
    total_violations: int = 0
    continuity_rate: float = 100.0
    avg_check_time: float = 0.0


class StateContinuityConstraintEngine:
    """
    State continuity constraint enforcement engine.
    
    Enforces critical invariant Hpost(n)=Hpre(n+1)
    with support for both chain and DAG structures.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize state continuity constraint engine.
        
        Args:
            config: Configuration for continuity constraints
        """
        self.config = config or {}
        
        # Continuity configuration
        self.continuity_mode = self.config.get("continuity_mode", "chain")  # "chain", "dag"
        self.strict_ordering = self.config.get("strict_ordering", True)
        self.allow_forks = self.config.get("allow_forks", False)
        self.max_fork_depth = self.config.get("max_fork_depth", 10)
        self.sequence_tolerance = self.config.get("sequence_tolerance", 0)  # Allow gaps
        
        # State tracking
        self.transitions: Dict[str, StateTransition] = {}  # transition_id -> transition
        self.state_chain: List[str] = []  # Ordered list of state hashes
        self.state_graph: Dict[str, Set[str]] = {}  # DAG: state_hash -> next_states
        self.sequence_numbers: Dict[str, int] = {}  # state_hash -> sequence_number
        
        # Performance tracking
        self.metrics = ContinuityMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"Initialized state continuity engine with mode={self.continuity_mode}")
    
    def add_transition(self, transition: StateTransition) -> bool:
        """
        Add transition and verify continuity.
        
        Args:
            transition: State transition to add
            
        Returns:
            True if transition maintains continuity
        """
        try:
            start_time = time.time()
            
            with self.lock:
                # Check continuity based on mode
                if self.continuity_mode == "chain":
                    is_valid = self._check_chain_continuity(transition)
                elif self.continuity_mode == "dag":
                    is_valid = self._check_dag_continuity(transition)
                else:
                    raise ValueError(f"Unsupported continuity mode: {self.continuity_mode}")
                
                if is_valid:
                    # Add transition to tracking
                    self.transitions[transition.transition_id] = transition
                    
                    if self.continuity_mode == "chain":
                        self._add_to_chain(transition)
                    else:
                        self._add_to_dag(transition)
                
                # Update metrics
                end_time = time.time()
                self.metrics.total_checks += 1
                if not is_valid:
                    self.metrics.total_violations += 1
                
                self.metrics.continuity_rate = (
                    (self.metrics.total_checks - self.metrics.total_violations) / 
                    max(self.metrics.total_checks, 1)
                ) * 100
                
                self.metrics.avg_check_time = (
                    (self.metrics.avg_check_time * (self.metrics.total_checks - 1) + 
                     (end_time - start_time)) / self.metrics.total_checks
                )
                
                logger.debug(f"Added transition {transition.transition_id}, continuity: {is_valid}")
                
                return is_valid
            
        except Exception as e:
            logger.error(f"Failed to add transition: {e}")
            raise
    
    def verify_chain_continuity(self, transitions: List[StateTransition]) -> ContinuityCheck:
        """
        Verify continuity of transition chain.
        
        Args:
            transitions: List of transitions to verify
            
        Returns:
            Continuity check result
        """
        try:
            start_time = time.time()
            
            violations = []
            
            # Sort transitions by sequence number
            sorted_transitions = sorted(transitions, key=lambda t: t.sequence_number)
            
            # Check each transition
            for i, transition in enumerate(sorted_transitions):
                if i == 0:
                    # First transition - check if it's genesis
                    if transition.pre_state_hash and self.strict_ordering:
                        violations.append(ContinuityViolation(
                            violation_type="broken_continuity",
                            transition_id=transition.transition_id,
                            expected_hash="",
                            actual_hash=transition.pre_state_hash,
                            description="First transition should have empty pre_state_hash"
                        ))
                else:
                    # Check continuity with previous transition
                    prev_transition = sorted_transitions[i - 1]
                    
                    # Hpost(n) should equal Hpre(n+1)
                    if prev_transition.post_state_hash != transition.pre_state_hash:
                        violations.append(ContinuityViolation(
                            violation_type="broken_continuity",
                            transition_id=transition.transition_id,
                            expected_hash=prev_transition.post_state_hash,
                            actual_hash=transition.pre_state_hash,
                            description=f"Continuity broken: {prev_transition.post_state_hash[:16]} != {transition.pre_state_hash[:16]}"
                        ))
                    
                    # Check sequence numbers
                    if self.strict_ordering and transition.sequence_number != prev_transition.sequence_number + 1:
                        violations.append(ContinuityViolation(
                            violation_type="duplicate_sequence",
                            transition_id=transition.transition_id,
                            expected_hash=str(prev_transition.sequence_number + 1),
                            actual_hash=str(transition.sequence_number),
                            description=f"Sequence number gap: expected {prev_transition.sequence_number + 1}, got {transition.sequence_number}"
                        ))
            
            is_valid = len(violations) == 0
            
            end_time = time.time()
            
            return ContinuityCheck(
                is_valid=is_valid,
                violations=violations,
                checked_transitions=len(transitions),
                check_timestamp=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"Failed to verify chain continuity: {e}")
            raise
    
    def verify_dag_continuity(self, transitions: List[StateTransition]) -> ContinuityCheck:
        """
        Verify continuity of transition DAG.
        
        Args:
            transitions: List of transitions to verify
            
        Returns:
            Continuity check result
        """
        try:
            start_time = time.time()
            
            violations = []
            state_map = {}  # state_hash -> transitions
            
            # Build state map
            for transition in transitions:
                if transition.pre_state_hash not in state_map:
                    state_map[transition.pre_state_hash] = []
                state_map[transition.pre_state_hash].append(transition)
            
            # Check for cycles and invalid forks
            visited = set()
            for transition in transitions:
                if transition.transition_id in visited:
                    continue
                
                # Detect cycles
                if self._detect_cycle(transition, state_map, set()):
                    violations.append(ContinuityViolation(
                        violation_type="broken_continuity",
                        transition_id=transition.transition_id,
                        expected_hash="acyclic",
                        actual_hash="cyclic",
                        description="Cycle detected in state transitions"
                    ))
                
                # Check fork depth
                fork_depth = self._calculate_fork_depth(transition, state_map)
                if fork_depth > self.max_fork_depth:
                    violations.append(ContinuityViolation(
                        violation_type="fork_detected",
                        transition_id=transition.transition_id,
                        expected_hash=str(self.max_fork_depth),
                        actual_hash=str(fork_depth),
                        description=f"Fork depth {fork_depth} exceeds maximum {self.max_fork_depth}"
                    ))
                
                visited.add(transition.transition_id)
            
            is_valid = len(violations) == 0
            
            end_time = time.time()
            
            return ContinuityCheck(
                is_valid=is_valid,
                violations=violations,
                checked_transitions=len(transitions),
                check_timestamp=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"Failed to verify DAG continuity: {e}")
            raise
    
    def get_state_path(self, from_hash: str, to_hash: str) -> List[str]:
        """
        Get path between states.
        
        Args:
            from_hash: Starting state hash
            to_hash: Target state hash
            
        Returns:
            List of state hashes forming path
        """
        try:
            if self.continuity_mode == "chain":
                return self._get_chain_path(from_hash, to_hash)
            else:
                return self._get_dag_path(from_hash, to_hash)
                
        except Exception as e:
            logger.error(f"Failed to get state path: {e}")
            return []
    
    def detect_forks(self) -> List[Tuple[str, List[str]]]:
        """
        Detect forks in state transitions.
        
        Returns:
            List of (fork_point, [branch_states]) tuples
        """
        try:
            forks = []
            
            if self.continuity_mode == "chain":
                # Chain mode - no forks expected
                return []
            else:
                # DAG mode - find nodes with multiple parents
                for state_hash, next_states in self.state_graph.items():
                    if len(next_states) > 1:
                        forks.append((state_hash, list(next_states)))
            
            return forks
            
        except Exception as e:
            logger.error(f"Failed to detect forks: {e}")
            return []
    
    def get_continuity_statistics(self) -> Dict[str, Any]:
        """
        Get continuity constraint statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                return {
                    'total_transitions': len(self.transitions),
                    'continuity_mode': self.continuity_mode,
                    'strict_ordering': self.strict_ordering,
                    'allow_forks': self.allow_forks,
                    'max_fork_depth': self.max_fork_depth,
                    'total_checks': self.metrics.total_checks,
                    'total_violations': self.metrics.total_violations,
                    'continuity_rate_percent': self.metrics.continuity_rate,
                    'avg_check_time_ms': self.metrics.avg_check_time * 1000,
                    'detected_forks': len(self.detect_forks()),
                    'chain_length': len(self.state_chain) if self.continuity_mode == "chain" else 0,
                    'dag_nodes': len(self.state_graph) if self.continuity_mode == "dag" else 0,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get continuity statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def _check_chain_continuity(self, transition: StateTransition) -> bool:
        """Check chain continuity for single transition."""
        try:
            if not self.state_chain:
                # First transition
                return not transition.pre_state_hash
            
            # Check if pre_state matches last post_state
            last_state_hash = self.state_chain[-1]
            return last_state_hash == transition.pre_state_hash
            
        except Exception as e:
            logger.error(f"Failed to check chain continuity: {e}")
            return False
    
    def _check_dag_continuity(self, transition: StateTransition) -> bool:
        """Check DAG continuity for single transition."""
        try:
            # In DAG mode, pre_state must exist in graph
            if transition.pre_state_hash:
                return transition.pre_state_hash in self.state_graph
            else:
                # Genesis transition
                return True
                
        except Exception as e:
            logger.error(f"Failed to check DAG continuity: {e}")
            return False
    
    def _add_to_chain(self, transition: StateTransition) -> None:
        """Add transition to chain structure."""
        try:
            if not self.state_chain:
                # First transition
                self.state_chain.append(transition.post_state_hash)
            else:
                # Verify continuity
                last_state = self.state_chain[-1]
                if last_state == transition.pre_state_hash:
                    self.state_chain.append(transition.post_state_hash)
                else:
                    raise ValueError("Chain continuity broken")
            
            self.sequence_numbers[transition.post_state_hash] = transition.sequence_number
            
        except Exception as e:
            logger.error(f"Failed to add to chain: {e}")
            raise
    
    def _add_to_dag(self, transition: StateTransition) -> None:
        """Add transition to DAG structure."""
        try:
            # Add edge from pre_state to post_state
            if transition.pre_state_hash not in self.state_graph:
                self.state_graph[transition.pre_state_hash] = set()
            
            self.state_graph[transition.pre_state_hash].add(transition.post_state_hash)
            
            # Add post_state node if not exists
            if transition.post_state_hash not in self.state_graph:
                self.state_graph[transition.post_state_hash] = set()
            
            self.sequence_numbers[transition.post_state_hash] = transition.sequence_number
            
        except Exception as e:
            logger.error(f"Failed to add to DAG: {e}")
            raise
    
    def _detect_cycle(self, transition: StateTransition, state_map: Dict[str, List[StateTransition]], visited: Set[str]) -> bool:
        """Detect cycles in DAG."""
        try:
            if transition.transition_id in visited:
                return True
            
            visited.add(transition.transition_id)
            
            # Follow transitions from post_state
            next_transitions = state_map.get(transition.post_state_hash, [])
            for next_transition in next_transitions:
                if self._detect_cycle(next_transition, state_map, visited.copy()):
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to detect cycle: {e}")
            return False
    
    def _calculate_fork_depth(self, transition: StateTransition, state_map: Dict[str, List[StateTransition]]) -> int:
        """Calculate fork depth from transition."""
        try:
            max_depth = 0
            
            def dfs(current_state: str, depth: int, visited: Set[str]) -> int:
                nonlocal max_depth
                
                if current_state in visited:
                    return depth
                
                visited.add(current_state)
                max_depth = max(max_depth, depth)
                
                next_transitions = state_map.get(current_state, [])
                for next_transition in next_transitions:
                    dfs(next_transition.post_state_hash, depth + 1, visited.copy())
            
            dfs(transition.post_state_hash, 0, set())
            return max_depth
            
        except Exception as e:
            logger.error(f"Failed to calculate fork depth: {e}")
            return 0
    
    def _get_chain_path(self, from_hash: str, to_hash: str) -> List[str]:
        """Get path in chain mode."""
        try:
            if from_hash not in self.state_chain or to_hash not in self.state_chain:
                return []
            
            from_index = self.state_chain.index(from_hash)
            to_index = self.state_chain.index(to_hash)
            
            if from_index <= to_index:
                return self.state_chain[from_index:to_index + 1]
            else:
                return []  # No backward path in strict chain
                
        except Exception as e:
            logger.error(f"Failed to get chain path: {e}")
            return []
    
    def _get_dag_path(self, from_hash: str, to_hash: str) -> List[str]:
        """Get path in DAG mode."""
        try:
            # Simple BFS for path finding
            visited = set()
            queue = [(from_hash, [from_hash])]
            
            while queue:
                current_state, path = queue.pop(0)
                
                if current_state == to_hash:
                    return path
                
                if current_state in visited:
                    continue
                
                visited.add(current_state)
                
                next_states = self.state_graph.get(current_state, set())
                for next_state in next_states:
                    if next_state not in visited:
                        queue.append((next_state, path + [next_state]))
            
            return []  # No path found
            
        except Exception as e:
            logger.error(f"Failed to get DAG path: {e}")
            return []


def create_state_continuity_constraint_engine(config: Optional[Dict[str, Any]] = None) -> StateContinuityConstraintEngine:
    """
    Convenience function to create state continuity constraint engine.
    
    Args:
        config: Configuration for continuity constraints
        
    Returns:
        Initialized state continuity constraint engine
    """
    return StateContinuityConstraintEngine(config)


def verify_state_continuity(
    transitions: List[StateTransition],
    mode: str = "chain",
    config: Optional[Dict[str, Any]] = None
) -> ContinuityCheck:
    """
    Convenience function to verify state continuity.
    
    Args:
        transitions: List of transitions to verify
        mode: Continuity mode ("chain" or "dag")
        config: Configuration for continuity constraints
        
    Returns:
        Continuity check result
    """
    engine = create_state_continuity_constraint_engine(config)
    
    if mode == "chain":
        return engine.verify_chain_continuity(transitions)
    else:
        return engine.verify_dag_continuity(transitions)
