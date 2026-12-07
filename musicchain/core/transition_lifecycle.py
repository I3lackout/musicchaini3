"""
Transition Lifecycle Policy

Enforces legal status transitions for transition instances.
This prevents the causal history from becoming semantically impossible.

Valid transitions:
pending → committed
pending → rejected
committed → rolled_back

Invalid transitions:
rejected → committed
rolled_back → committed
pending → pending (no-op)
etc.

This is VERY high leverage for causal integrity.
"""

from enum import Enum
from typing import Dict, List, Set, Optional
import logging

logger = logging.getLogger(__name__)


class TransitionStatus(Enum):
    """Valid transition instance statuses."""
    PENDING = "pending"
    COMMITTED = "committed"
    REJECTED = "rejected"
    ROLLED_BACK = "rolled_back"


class TransitionLifecyclePolicy:
    """
    Enforces transition status lifecycle invariants.
    
    This is the guardian of causal history semantics.
    Without this enforcement, the universe could become
    semantically impossible.
    """
    
    # Define legal status transitions
    _LEGAL_TRANSITIONS: Dict[TransitionStatus, Set[TransitionStatus]] = {
        TransitionStatus.PENDING: {
            TransitionStatus.COMMITTED,
            TransitionStatus.REJECTED,
        },
        TransitionStatus.COMMITTED: {
            TransitionStatus.ROLLED_BACK,
        },
        TransitionStatus.REJECTED: {
            # No legal transitions from rejected
            # Rejected is terminal
        },
        TransitionStatus.ROLLED_BACK: {
            # No legal transitions from rolled_back
            # Rolled back is terminal
        }
    }
    
    # Define terminal states
    _TERMINAL_STATES: Set[TransitionStatus] = {
        TransitionStatus.REJECTED,
        TransitionStatus.ROLLED_BACK,
    }
    
    # Define initial state
    _INITIAL_STATE: TransitionStatus = TransitionStatus.PENDING
    
    @classmethod
    def is_valid_transition(cls, from_status: str, to_status: str) -> bool:
        """
        Check if a status transition is legal.
        
        Args:
            from_status: Current status string
            to_status: Target status string
            
        Returns:
            True if transition is legal, False otherwise
        """
        try:
            from_enum = TransitionStatus(from_status.lower())
            to_enum = TransitionStatus(to_status.lower())
            
            # Check if this is a legal transition
            legal_targets = cls._LEGAL_TRANSITIONS.get(from_enum, set())
            return to_enum in legal_targets
            
        except (ValueError, KeyError):
            # Invalid status strings
            logger.warning(f"Invalid status transition: {from_status} → {to_status}")
            return False
    
    @classmethod
    def get_legal_transitions(cls, from_status: str) -> List[str]:
        """
        Get all legal target statuses from a given status.
        
        Args:
            from_status: Current status string
            
        Returns:
            List of legal target status strings
        """
        try:
            from_enum = TransitionStatus(from_status.lower())
            legal_targets = cls._LEGAL_TRANSITIONS.get(from_enum, set())
            return [status.value for status in legal_targets]
            
        except (ValueError, KeyError):
            return []
    
    @classmethod
    def is_terminal_state(cls, status: str) -> bool:
        """
        Check if a status is terminal (no further transitions allowed).
        
        Args:
            status: Status string to check
            
        Returns:
            True if terminal, False otherwise
        """
        try:
            status_enum = TransitionStatus(status.lower())
            return status_enum in cls._TERMINAL_STATES
            
        except (ValueError, KeyError):
            return False
    
    @classmethod
    def get_initial_state(cls) -> str:
        """Get the initial state for new transitions."""
        return cls._INITIAL_STATE.value
    
    @classmethod
    def validate_status_sequence(cls, status_sequence: List[str]) -> bool:
        """
        Validate a complete sequence of status transitions.
        
        Args:
            status_sequence: List of status strings in order
            
        Returns:
            True if sequence is valid, False otherwise
        """
        if not status_sequence:
            return True
        
        # Check that first status is initial state
        if status_sequence[0].lower() != cls._INITIAL_STATE.value:
            logger.warning(f"Status sequence must start with {cls._INITIAL_STATE.value}")
            return False
        
        # Check each transition in sequence
        for i in range(len(status_sequence) - 1):
            from_status = status_sequence[i]
            to_status = status_sequence[i + 1]
            
            if not cls.is_valid_transition(from_status, to_status):
                logger.warning(f"Invalid transition in sequence: {from_status} → {to_status}")
                return False
        
        return True
    
    @classmethod
    def get_transition_graph(cls) -> Dict[str, List[str]]:
        """
        Get the complete transition graph for visualization.
        
        Returns:
            Dictionary mapping status to list of legal next statuses
        """
        graph = {}
        for status, targets in cls._LEGAL_TRANSITIONS.items():
            graph[status.value] = [target.value for target in targets]
        return graph
    
    @classmethod
    def get_status_statistics(cls, status_counts: Dict[str, int]) -> Dict[str, any]:
        """
        Analyze status distribution with lifecycle context.
        
        Args:
            status_counts: Dictionary of status → count
            
        Returns:
            Analysis with lifecycle insights
        """
        total = sum(status_counts.values())
        
        analysis = {
            "total_transitions": total,
            "status_distribution": status_counts.copy(),
            "terminal_percentage": 0,
            "active_percentage": 0,
            "lifecycle_health": "unknown"
        }
        
        if total == 0:
            return analysis
        
        # Calculate percentages
        terminal_count = sum(
            count for status, count in status_counts.items()
            if cls.is_terminal_state(status)
        )
        
        analysis["terminal_percentage"] = (terminal_count / total) * 100
        analysis["active_percentage"] = 100 - analysis["terminal_percentage"]
        
        # Determine lifecycle health
        committed_count = status_counts.get("committed", 0)
        rejected_count = status_counts.get("rejected", 0)
        rolled_back_count = status_counts.get("rolled_back", 0)
        pending_count = status_counts.get("pending", 0)
        
        if rejected_count > committed_count:
            analysis["lifecycle_health"] = "high_rejection_rate"
        elif rolled_back_count > committed_count * 0.1:
            analysis["lifecycle_health"] = "high_rollback_rate"
        elif pending_count > total * 0.5:
            analysis["lifecycle_health"] = "high_pending_rate"
        else:
            analysis["lifecycle_health"] = "healthy"
        
        return analysis
    
    @classmethod
    def enforce_transition(cls, from_status: str, to_status: str) -> tuple[bool, str]:
        """
        Enforce a status transition with detailed error reporting.
        
        Args:
            from_status: Current status string
            to_status: Target status string
            
        Returns:
            Tuple of (success, error_message)
        """
        # Validate input statuses
        try:
            from_enum = TransitionStatus(from_status.lower())
            to_enum = TransitionStatus(to_status.lower())
        except ValueError as e:
            return False, f"Invalid status: {str(e)}"
        
        # Check if transition is legal
        if not cls.is_valid_transition(from_status, to_status):
            legal_targets = cls.get_legal_transitions(from_status)
            return (
                False,
                f"Illegal transition: {from_status} → {to_status}. "
                f"Legal targets from {from_status}: {legal_targets}"
            )
        
        # Check if from_status is terminal
        if cls.is_terminal_state(from_status):
            return (
                False,
                f"Cannot transition from terminal state: {from_status}"
            )
        
        return True, "Transition is legal"
    
    @classmethod
    def create_transition_path(cls, target_status: str) -> Optional[List[str]]:
        """
        Create a legal path from initial state to target status.
        
        Args:
            target_status: Desired final status
            
        Returns:
            List of statuses in path, or None if no path exists
        """
        try:
            target_enum = TransitionStatus(target_status.lower())
            
            # Simple path construction for current lifecycle
            if target_enum == TransitionStatus.PENDING:
                return [TransitionStatus.PENDING.value]
            elif target_enum == TransitionStatus.COMMITTED:
                return [TransitionStatus.PENDING.value, TransitionStatus.COMMITTED.value]
            elif target_enum == TransitionStatus.REJECTED:
                return [TransitionStatus.PENDING.value, TransitionStatus.REJECTED.value]
            elif target_enum == TransitionStatus.ROLLED_BACK:
                return [
                    TransitionStatus.PENDING.value,
                    TransitionStatus.COMMITTED.value,
                    TransitionStatus.ROLLED_BACK.value
                ]
            else:
                return None
                
        except ValueError:
            return None


# Global policy instance
_lifecycle_policy = TransitionLifecyclePolicy()


def get_lifecycle_policy() -> TransitionLifecyclePolicy:
    """Get the global lifecycle policy instance."""
    return _lifecycle_policy


def is_valid_transition(from_status: str, to_status: str) -> bool:
    """Check if a status transition is legal using global policy."""
    return _lifecycle_policy.is_valid_transition(from_status, to_status)


def enforce_transition(from_status: str, to_status: str) -> tuple[bool, str]:
    """Enforce a status transition using global policy."""
    return _lifecycle_policy.enforce_transition(from_status, to_status)
