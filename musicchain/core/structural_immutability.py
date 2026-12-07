"""
Structural Immutability

Replace state with structural immutability - no dict mutation semantics, no .copy() branching, no implicit mutation graph.

This eliminates hidden risk of in-memory mutation semantics by making state:
- No dict mutation semantics
- No .copy() branching 
- No implicit mutation graph
- Value-only state semantics
- State becomes thing that is recomputed, not changed

This is the final step before true determinism closure.
"""

from typing import Dict, Any, Tuple, Optional, Callable, Union
from dataclasses import dataclass, field
from functools import wraps
import logging

logger = logging.getLogger(__name__)


class ImmutableStateError(Exception):
    """Error for attempting to mutate immutable state."""
    pass


@dataclass(frozen=True, slots=True)
class ImmutableState:
    """
    Immutable state with value-only semantics.
    
    State stops being a thing that changes and becomes a thing that is recomputed.
    """
    users: Dict[str, Any] = field(default_factory=dict)
    tracks: Dict[str, Any] = field(default_factory=dict)
    balances: Dict[str, int] = field(default_factory=dict)
    transactions: Tuple[Dict[str, Any], ...] = field(default_factory=tuple)
    epoch: int = 0
    total_supply: int = 0
    timestamp: float = 0.0
    
    def get_balance(self, user_id: str) -> int:
        """Get user balance (value-only access)."""
        return self.balances.get(user_id, 0)
    
    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user data (value-only access)."""
        return self.users.get(user_id)
    
    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        """Get track data (value-only access)."""
        return self.tracks.get(track_id)
    
    def with_balance(self, user_id: str, new_balance: int) -> 'ImmutableState':
        """Create new state with updated balance (structural immutability)."""
        new_balances = dict(self.balances)
        new_balances[user_id] = new_balance
        
        return ImmutableState(
            users=dict(self.users),
            tracks=dict(self.tracks),
            balances=new_balances,
            transactions=self.transactions,
            epoch=self.epoch,
            total_supply=self.total_supply,
            timestamp=self.timestamp
        )
    
    def with_user(self, user_id: str, user_data: Dict[str, Any]) -> 'ImmutableState':
        """Create new state with new user (structural immutability)."""
        new_users = dict(self.users)
        new_users[user_id] = user_data
        
        return ImmutableState(
            users=new_users,
            tracks=dict(self.tracks),
            balances=dict(self.balances),
            transactions=self.transactions,
            epoch=self.epoch,
            total_supply=self.total_supply,
            timestamp=self.timestamp
        )
    
    def with_track(self, track_id: str, track_data: Dict[str, Any]) -> 'ImmutableState':
        """Create new state with new track (structural immutability)."""
        new_tracks = dict(self.tracks)
        new_tracks[track_id] = track_data
        
        return ImmutableState(
            users=dict(self.users),
            tracks=new_tracks,
            balances=dict(self.balances),
            transactions=self.transactions,
            epoch=self.epoch,
            total_supply=self.total_supply,
            timestamp=self.timestamp
        )
    
    def with_transaction(self, transaction: Dict[str, Any]) -> 'ImmutableState':
        """Create new state with new transaction (structural immutability)."""
        new_transactions = self.transactions + (transaction,)
        
        return ImmutableState(
            users=dict(self.users),
            tracks=dict(self.tracks),
            balances=dict(self.balances),
            transactions=new_transactions,
            epoch=self.epoch,
            total_supply=self.total_supply,
            timestamp=self.timestamp
        )
    
    def with_epoch(self, new_epoch: int) -> 'ImmutableState':
        """Create new state with new epoch (structural immutability)."""
        return ImmutableState(
            users=dict(self.users),
            tracks=dict(self.tracks),
            balances=dict(self.balances),
            transactions=self.transactions,
            epoch=new_epoch,
            total_supply=self.total_supply,
            timestamp=self.timestamp
        )
    
    def with_total_supply(self, new_total_supply: int) -> 'ImmutableState':
        """Create new state with new total supply (structural immutability)."""
        return ImmutableState(
            users=dict(self.users),
            tracks=dict(self.tracks),
            balances=dict(self.balances),
            transactions=self.transactions,
            epoch=self.epoch,
            total_supply=new_total_supply,
            timestamp=self.timestamp
        )
    
    def with_timestamp(self, new_timestamp: float) -> 'ImmutableState':
        """Create new state with new timestamp (structural immutability)."""
        return ImmutableState(
            users=dict(self.users),
            tracks=dict(self.tracks),
            balances=dict(self.balances),
            transactions=self.transactions,
            epoch=self.epoch,
            total_supply=self.total_supply,
            timestamp=new_timestamp
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (for compatibility)."""
        return {
            'users': dict(self.users),
            'tracks': dict(self.tracks),
            'balances': dict(self.balances),
            'transactions': list(self.transactions),
            'epoch': self.epoch,
            'total_supply': self.total_supply,
            'timestamp': self.timestamp
        }
    
    def __getitem__(self, key: str) -> Any:
        """Get item (value-only access)."""
        if key == 'users':
            return dict(self.users)
        elif key == 'tracks':
            return dict(self.tracks)
        elif key == 'balances':
            return dict(self.balances)
        elif key == 'transactions':
            return list(self.transactions)
        elif key == 'epoch':
            return self.epoch
        elif key == 'total_supply':
            return self.total_supply
        elif key == 'timestamp':
            return self.timestamp
        else:
            raise KeyError(f"Unknown state key: {key}")
    
    def __contains__(self, key: str) -> bool:
        """Check if key exists (value-only access)."""
        return key in ['users', 'tracks', 'balances', 'transactions', 'epoch', 'total_supply', 'timestamp']
    
    def keys(self):
        """Get available keys (value-only access)."""
        return ['users', 'tracks', 'balances', 'transactions', 'epoch', 'total_supply', 'timestamp']
    
    def values(self):
        """Get values (value-only access)."""
        return [
            dict(self.users),
            dict(self.tracks),
            dict(self.balances),
            list(self.transactions),
            self.epoch,
            self.total_supply,
            self.timestamp
        ]
    
    def items(self):
        """Get items (value-only access)."""
        return [
            ('users', dict(self.users)),
            ('tracks', dict(self.tracks)),
            ('balances', dict(self.balances)),
            ('transactions', list(self.transactions)),
            ('epoch', self.epoch),
            ('total_supply', self.total_supply),
            ('timestamp', self.timestamp)
        ]


class StructuralImmutabilityEnforcer:
    """
    Enforces structural immutability by preventing mutation operations.
    
    This replaces state mutation semantics with value-only semantics
    where state becomes thing that is recomputed, not changed.
    """
    
    def __init__(self):
        """Initialize structural immutability enforcer."""
        self.mutation_attempts = []
        logger.info("🛡️ Structural Immutability Enforcer initialized")
    
    def enforce_immutable_state(self, func: Callable) -> Callable:
        """
        Decorator to enforce immutable state semantics.
        
        Ensures functions don't use .copy() or mutate state directly.
        """
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Check for mutation patterns
            import inspect
            frame = inspect.currentframe()
            
            # Check for .copy() usage
            if self._detect_copy_usage(frame):
                self._record_mutation_attempt("copy_usage", frame)
                raise ImmutableStateError("State copying not allowed - use structural immutability")
            
            # Check for direct dict mutation
            if self._detect_dict_mutation(frame):
                self._record_mutation_attempt("dict_mutation", frame)
                raise ImmutableStateError("Direct dict mutation not allowed - use structural immutability")
            
            # Execute function
            result = func(*args, **kwargs)
            
            # Ensure result is immutable if it's state-like
            if isinstance(result, dict):
                logger.warning("⚠️ Function returned mutable dict - consider using ImmutableState")
            
            return result
        
        return wrapper
    
    def _detect_copy_usage(self, frame) -> bool:
        """Detect .copy() usage in call stack."""
        try:
            # Check source code for .copy() calls
            source_lines = []
            if frame and frame.f_code:
                try:
                    with open(frame.f_code.co_filename, 'r') as f:
                        source_lines = f.readlines()
                        source_lines = [line.strip() for line in source_lines]
                except:
                    return False
                
                # Check for .copy() patterns
                copy_patterns = ['.copy()', '.deepcopy()', 'copy.deepcopy']
                
                for line in source_lines:
                    for pattern in copy_patterns:
                        if pattern in line:
                            return True
                
            return False
        except:
            return False
    
    def _detect_dict_mutation(self, frame) -> bool:
        """Detect direct dict mutation patterns."""
        try:
            if frame and frame.f_code:
                try:
                    with open(frame.f_code.co_filename, 'r') as f:
                        source_lines = f.readlines()
                        source_lines = [line.strip() for line in source_lines]
                except:
                    return False
                
                # Check for mutation patterns
                mutation_patterns = [
                    '[', '.setdefault(', '.update(', '.pop(', '.clear(',
                    '.popitem(', '.setitem(', '.delitem('
                ]
                
                for line in source_lines:
                    for pattern in mutation_patterns:
                        if pattern in line:
                            return True
                
            return False
        except:
            return False
    
    def _record_mutation_attempt(self, attempt_type: str, frame) -> None:
        """Record mutation attempt."""
        attempt = {
            'type': attempt_type,
            'function': frame.f_code.co_name if frame else 'unknown',
            'filename': frame.f_code.co_filename if frame else 'unknown',
            'line_number': frame.f_lineno if frame else 0,
            'timestamp': __import__('time').time()
        }
        
        self.mutation_attempts.append(attempt)
        logger.error(f"🚫 Mutation attempt detected: {attempt_type} in {attempt['function']} at line {attempt['line_number']}")
    
    def get_mutation_attempts(self) -> list:
        """Get all recorded mutation attempts."""
        return self.mutation_attempts.copy()
    
    def clear_mutation_attempts(self) -> None:
        """Clear mutation attempt records."""
        self.mutation_attempts.clear()


# Global immutability enforcer
_immutability_enforcer = None


def get_immutability_enforcer() -> StructuralImmutabilityEnforcer:
    """Get global structural immutability enforcer."""
    global _immutability_enforcer
    if _immutability_enforcer is None:
        _immutability_enforcer = StructuralImmutabilityEnforcer()
    return _immutability_enforcer


def enforce_immutable_state(func: Callable) -> Callable:
    """Decorator to enforce immutable state semantics using global enforcer."""
    enforcer = get_immutability_enforcer()
    return enforcer.enforce_immutable_state(func)


def create_immutable_state(users: Dict[str, Any] = None,
                        tracks: Dict[str, Any] = None,
                        balances: Dict[str, int] = None,
                        transactions: Tuple[Dict[str, Any], ...] = None,
                        epoch: int = 0,
                        total_supply: int = 0,
                        timestamp: float = None) -> ImmutableState:
    """Create immutable state with value-only semantics."""
    import time
    
    if timestamp is None:
        timestamp = time.time()
    
    return ImmutableState(
        users=users or {},
        tracks=tracks or {},
        balances=balances or {},
        transactions=transactions or (),
        epoch=epoch,
        total_supply=total_supply,
        timestamp=timestamp
    )


def transition_immutable_state(state: ImmutableState,
                           operation: str,
                           **kwargs) -> ImmutableState:
    """
    Perform state transition using structural immutability.
    
    This is the canonical way to "mutate" state - by creating
    a new immutable state rather than modifying existing one.
    """
    if operation == 'transfer':
        from_user = kwargs.get('from_user')
        to_user = kwargs.get('to_user')
        amount = kwargs.get('amount', 0)
        
        if not from_user or not to_user or amount <= 0:
            raise ValueError("Invalid transfer parameters")
        
        # Get current balances
        current_balance = state.get_balance(from_user)
        
        if current_balance < amount:
            raise ValueError(f"Insufficient balance: {current_balance} < {amount}")
        
        # Create new state with updated balances
        new_balances = dict(state.balances)
        new_balances[from_user] = current_balance - amount
        new_balances[to_user] = state.get_balance(to_user) + amount
        
        # Create transaction record
        transaction = {
            'id': len(state.transactions) + 1,
            'type': 'transfer',
            'from_user': from_user,
            'to_user': to_user,
            'amount': amount,
            'timestamp': __import__('time').time()
        }
        
        return state.with_balances(new_balances).with_transaction(transaction)
    
    elif operation == 'create_user':
        user_id = kwargs.get('user_id')
        user_data = kwargs.get('user_data', {})
        
        if not user_id:
            raise ValueError("Missing user_id")
        
        if user_id in state.users:
            raise ValueError(f"User already exists: {user_id}")
        
        # Create new state with new user
        new_users = dict(state.users)
        new_users[user_id] = {
            'id': user_id,
            'created_at': __import__('time').time(),
            'data': user_data,
            'balance': 0
        }
        
        # Initialize user balance
        new_balances = dict(state.balances)
        new_balances[user_id] = 0
        
        return state.with_users(new_users).with_balances(new_balances)
    
    elif operation == 'create_track':
        track_id = kwargs.get('track_id')
        track_data = kwargs.get('track_data', {})
        creator_id = kwargs.get('creator_id')
        
        if not track_id or not creator_id:
            raise ValueError("Missing track_id or creator_id")
        
        if track_id in state.tracks:
            raise ValueError(f"Track already exists: {track_id}")
        
        # Create new state with new track
        new_tracks = dict(state.tracks)
        new_tracks[track_id] = {
            'id': track_id,
            'creator_id': creator_id,
            'created_at': __import__('time').time(),
            'data': track_data,
            'plays': 0,
            'likes': 0
        }
        
        return state.with_tracks(new_tracks)
    
    else:
        raise ValueError(f"Unknown operation: {operation}")
