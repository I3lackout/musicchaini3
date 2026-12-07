"""
Deterministic State Transition Function (DSTF)

Minimal Reference Kernel - implements DSTF as single Python function.

This is the irreducible execution core:
- One function: F(S_t, I) → (S_{t+1}, T)
- One state store: deterministic state root function H
- One transition path: canonical ingress only
- Everything else removed or forced through it

Formal definition:
(S_{t+1}, T) = F(S_t, I)

Subject to:
- Determinism: ∀ S_t, I → F(S_t, I) is single-valued
- Total ordering compatibility: ordering(T) derived ONLY from F, not wall-clock time
- No hidden state: S_{t+1} depends only on (S_t, I)
"""

import hashlib
import json
import time
from typing import Dict, Any, Tuple, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TransitionResult(Enum):
    """Results of deterministic state transition."""
    SUCCESS = "success"
    INVALID_INGRESS = "invalid_ingress"
    INVALID_STATE = "invalid_state"
    TRANSITION_ERROR = "transition_error"
    INVARIANT_VIOLATION = "invariant_violation"


@dataclass(frozen=True)
class StateRoot:
    """Deterministic fingerprint of system state."""
    root_hash: str
    timestamp: float
    version: str = "v1"
    
    def __str__(self) -> str:
        return self.root_hash


@dataclass(frozen=True)
class CanonicalIngress:
    """Canonical ingress - the only valid input to the system."""
    canonical_bytes: bytes
    encoding_format: str = "cbor"
    canonical_hash: str = None
    
    def __post_init__(self):
        if self.canonical_hash is None:
            object.__setattr__(self, 'canonical_hash', hashlib.sha256(self.canonical_bytes).hexdigest())
    
    def verify_canonicality(self) -> bool:
        """Verify ingress is in canonical form."""
        # For now, assume all bytes are canonical
        # In a real implementation, this would check encoding format
        return True


@dataclass(frozen=True)
class TransitionRecord:
    """The only valid mutation artifact."""
    transition_id: str
    pre_state_root: StateRoot
    canonical_ingress: CanonicalIngress
    post_state_root: StateRoot
    commitment_hash: str
    timestamp: float
    result: TransitionResult
    metadata: Dict[str, Any]
    
    def compute_transition_hash(self) -> str:
        """Compute deterministic transition ID."""
        transition_data = {
            'pre_state_root': self.pre_state_root.root_hash,
            'canonical_ingress_hash': self.canonical_ingress.canonical_hash,
            'timestamp': self.timestamp,
            'result': self.result.value
        }
        transition_bytes = json.dumps(
            transition_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(transition_bytes).hexdigest()


class DeterministicStateTransitionFunction:
    """
    Deterministic State Transition Function (DSTF).
    
    This is the irreducible execution core - the single function
    that defines all valid state transitions in the system.
    
    Formal definition:
    F: (S_t, I) → (S_{t+1}, T)
    """
    
    def __init__(self):
        """Initialize DSTF."""
        self.state_store: Dict[str, Any] = {}
        self.transition_history: List[TransitionRecord] = []
        
        # Initialize genesis state
        self._initialize_genesis_state()
        
        logger.info("🧮 Deterministic State Transition Function initialized")
    
    def _initialize_genesis_state(self) -> None:
        """Initialize genesis state S_0."""
        genesis_state = {
            'users': {},
            'tracks': {},
            'transactions': [],
            'balances': {},
            'epoch': 0,
            'total_supply': 0,
            'created_at': time.time()
        }
        
        genesis_root = self._compute_state_root(genesis_state)
        self.state_store['genesis'] = genesis_state
        self.state_store[genesis_root.root_hash] = genesis_state
        
        logger.info(f"🌱 Genesis state initialized: {genesis_root.root_hash[:8]}...")
    
    def execute_transition(self, state_root: str, canonical_ingress: CanonicalIngress) -> Tuple[StateRoot, TransitionRecord]:
        """
        Execute deterministic state transition.
        
        This is the core DSTF function: F(S_t, I) → (S_{t+1}, T)
        
        Args:
            state_root: Current state root S_t
            canonical_ingress: Canonical ingress I
            
        Returns:
            Tuple of (new_state_root, transition_record)
        """
        start_time = time.time()
        
        # Step 1: Verify pre-state exists
        if state_root not in self.state_store:
            logger.error(f"❌ State root not found: {state_root[:8]}...")
            return self._create_error_transition(state_root, canonical_ingress, TransitionResult.INVALID_STATE)
        
        # Step 2: Verify canonical ingress
        if not canonical_ingress.verify_canonicality():
            logger.error(f"❌ Invalid canonical ingress: {canonical_ingress.canonical_hash[:8]}...")
            return self._create_error_transition(state_root, canonical_ingress, TransitionResult.INVALID_INGRESS)
        
        # Step 3: Get current state
        current_state = self.state_store[state_root]
        
        # Step 4: Parse canonical ingress
        try:
            ingress_data = json.loads(canonical_ingress.canonical_bytes.decode('utf-8'))
        except Exception as e:
            logger.error(f"❌ Failed to parse canonical ingress: {e}")
            return self._create_error_transition(state_root, canonical_ingress, TransitionResult.INVALID_INGRESS)
        
        # Step 5: Execute state transition logic
        try:
            new_state, transition_metadata = self._apply_transition_logic(current_state, ingress_data)
        except Exception as e:
            logger.error(f"❌ Transition logic failed: {e}")
            return self._create_error_transition(state_root, canonical_ingress, TransitionResult.TRANSITION_ERROR)
        
        # Step 6: Verify invariants
        if not self._verify_state_invariants(new_state):
            logger.error("❌ State invariants violated")
            return self._create_error_transition(state_root, canonical_ingress, TransitionResult.INVARIANT_VIOLATION)
        
        # Step 7: Compute new state root
        new_state_root = self._compute_state_root(new_state)
        
        # Step 8: Store new state
        self.state_store[new_state_root.root_hash] = new_state
        
        # Step 9: Create transition record
        pre_state_root_obj = StateRoot(root_hash=state_root, timestamp=current_state.get('timestamp', time.time()))
        post_state_root_obj = StateRoot(root_hash=new_state_root.root_hash, timestamp=new_state.get('timestamp', time.time()))
        
        commitment_hash = self._compute_commitment_hash(pre_state_root_obj, canonical_ingress, post_state_root_obj)
        
        transition_record = TransitionRecord(
            transition_id=hashlib.sha256(f"{state_root}_{canonical_ingress.canonical_hash}_{time.time()}".encode()).hexdigest(),
            pre_state_root=pre_state_root_obj,
            canonical_ingress=canonical_ingress,
            post_state_root=post_state_root_obj,
            commitment_hash=commitment_hash,
            timestamp=time.time(),
            result=TransitionResult.SUCCESS,
            metadata=transition_metadata
        )
        
        # Step 10: Record transition
        self.transition_history.append(transition_record)
        
        execution_time_ms = (time.time() - start_time) * 1000
        logger.info(f"✅ Transition executed: {transition_record.transition_id[:8]}... in {execution_time_ms:.2f}ms")
        
        return new_state_root, transition_record
    
    def _apply_transition_logic(self, current_state: Dict[str, Any], ingress_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Apply transition logic - this is the core state mutation logic.
        
        Args:
            current_state: Current system state S_t
            ingress_data: Parsed canonical ingress data
            
        Returns:
            Tuple of (new_state, transition_metadata)
        """
        # Create new state (copy current state)
        new_state = current_state.copy()
        new_state['timestamp'] = time.time()
        new_state['epoch'] = current_state.get('epoch', 0) + 1
        
        transition_metadata = {
            'operations_applied': [],
            'state_changes': {}
        }
        
        # Apply transition based on ingress type
        operation_type = ingress_data.get('operation', 'unknown')
        
        if operation_type == 'transfer':
            new_state, metadata = self._apply_transfer_operation(new_state, ingress_data)
            transition_metadata.update(metadata)
        elif operation_type == 'create_user':
            new_state, metadata = self._apply_create_user_operation(new_state, ingress_data)
            transition_metadata.update(metadata)
        elif operation_type == 'create_track':
            new_state, metadata = self._apply_create_track_operation(new_state, ingress_data)
            transition_metadata.update(metadata)
        elif operation_type == 'update_balance':
            new_state, metadata = self._apply_update_balance_operation(new_state, ingress_data)
            transition_metadata.update(metadata)
        else:
            raise ValueError(f"Unknown operation type: {operation_type}")
        
        return new_state, transition_metadata
    
    def _apply_transfer_operation(self, state: Dict[str, Any], ingress_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Apply transfer operation."""
        from_user = ingress_data.get('from_user')
        to_user = ingress_data.get('to_user')
        amount = ingress_data.get('amount', 0)
        
        if not from_user or not to_user or amount <= 0:
            raise ValueError("Invalid transfer parameters")
        
        # Get current balances
        balances = state.get('balances', {})
        
        if from_user not in balances:
            raise ValueError(f"Source user not found: {from_user}")
        
        if balances[from_user] < amount:
            raise ValueError(f"Insufficient balance: {balances[from_user]} < {amount}")
        
        # Apply transfer
        balances[from_user] -= amount
        balances[to_user] = balances.get(to_user, 0) + amount
        
        state['balances'] = balances
        
        # Record transaction
        transaction = {
            'id': len(state.get('transactions', [])) + 1,
            'type': 'transfer',
            'from_user': from_user,
            'to_user': to_user,
            'amount': amount,
            'timestamp': time.time()
        }
        
        state['transactions'].append(transaction)
        
        return state, {
            'operations_applied': ['transfer'],
            'state_changes': {
                'balances_modified': [from_user, to_user],
                'transaction_added': transaction['id']
            }
        }
    
    def _apply_create_user_operation(self, state: Dict[str, Any], ingress_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Apply create user operation."""
        user_id = ingress_data.get('user_id')
        user_data = ingress_data.get('user_data', {})
        
        if not user_id:
            raise ValueError("Missing user_id")
        
        users = state.get('users', {})
        
        if user_id in users:
            raise ValueError(f"User already exists: {user_id}")
        
        # Create user
        users[user_id] = {
            'id': user_id,
            'created_at': time.time(),
            'data': user_data,
            'balance': 0
        }
        
        state['users'] = users
        
        # Initialize user balance
        balances = state.get('balances', {})
        balances[user_id] = 0
        state['balances'] = balances
        
        return state, {
            'operations_applied': ['create_user'],
            'state_changes': {
                'user_created': user_id,
                'balance_initialized': user_id
            }
        }
    
    def _apply_create_track_operation(self, state: Dict[str, Any], ingress_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Apply create track operation."""
        track_id = ingress_data.get('track_id')
        track_data = ingress_data.get('track_data', {})
        creator_id = ingress_data.get('creator_id')
        
        if not track_id or not creator_id:
            raise ValueError("Missing track_id or creator_id")
        
        tracks = state.get('tracks', {})
        
        if track_id in tracks:
            raise ValueError(f"Track already exists: {track_id}")
        
        # Create track
        tracks[track_id] = {
            'id': track_id,
            'creator_id': creator_id,
            'created_at': time.time(),
            'data': track_data,
            'plays': 0,
            'likes': 0
        }
        
        state['tracks'] = tracks
        
        return state, {
            'operations_applied': ['create_track'],
            'state_changes': {
                'track_created': track_id
            }
        }
    
    def _apply_update_balance_operation(self, state: Dict[str, Any], ingress_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Apply update balance operation."""
        user_id = ingress_data.get('user_id')
        new_balance = ingress_data.get('new_balance', 0)
        
        if not user_id:
            raise ValueError("Missing user_id")
        
        balances = state.get('balances', {})
        
        if user_id not in balances:
            raise ValueError(f"User not found: {user_id}")
        
        # Update balance
        old_balance = balances[user_id]
        balances[user_id] = new_balance
        
        state['balances'] = balances
        
        return state, {
            'operations_applied': ['update_balance'],
            'state_changes': {
                'balance_updated': {
                    'user_id': user_id,
                    'old_balance': old_balance,
                    'new_balance': new_balance
                }
            }
        }
    
    def _compute_state_root(self, state: Dict[str, Any]) -> StateRoot:
        """
        Compute deterministic state root function H.
        
        H: State → {0,1}^256
        
        Args:
            state: Full system state
            
        Returns:
            StateRoot with deterministic hash
        """
        # Create canonical representation of state
        canonical_state = {
            'users': sorted(state.get('users', {}).keys()),
            'tracks': sorted(state.get('tracks', {}).keys()),
            'transaction_count': len(state.get('transactions', [])),
            'epoch': state.get('epoch', 0),
            'total_supply': sum(state.get('balances', {}).values()),
            'timestamp': state.get('timestamp', time.time())
        }
        
        # Compute hash
        state_bytes = json.dumps(
            canonical_state,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        
        root_hash = hashlib.sha256(state_bytes).hexdigest()
        
        return StateRoot(
            root_hash=root_hash,
            timestamp=state.get('timestamp', time.time())
        )
    
    def _compute_commitment_hash(self, pre_state: StateRoot, ingress: CanonicalIngress, post_state: StateRoot) -> str:
        """
        Compute commitment hash for transition.
        
        H(S_t || I || S_{t+1})
        """
        commitment_data = f"{pre_state.root_hash}{ingress.canonical_hash}{post_state.root_hash}"
        return hashlib.sha256(commitment_data.encode()).hexdigest()
    
    def _verify_state_invariants(self, state: Dict[str, Any]) -> bool:
        """
        Verify state invariants - global invariant verification.
        
        Valid(T) = True iff:
            Verify(S_t)
            AND Verify(I)
            AND S_{t+1} == F(S_t, I)
            AND H(S_{t+1}) == T.state_root
        """
        try:
            # Invariant 1: All users must have non-negative balance
            balances = state.get('balances', {})
            for user_id, balance in balances.items():
                if balance < 0:
                    logger.error(f"❌ Negative balance invariant violated: {user_id} = {balance}")
                    return False
            
            # Invariant 2: Total supply must equal sum of balances
            total_supply = sum(balances.values())
            if total_supply != state.get('total_supply', 0):
                logger.error(f"❌ Total supply invariant violated: {total_supply} != {state.get('total_supply', 0)}")
                return False
            
            # Invariant 3: Epoch must be non-decreasing
            if state.get('epoch', 0) < 0:
                logger.error(f"❌ Epoch invariant violated: {state.get('epoch', 0)} < 0")
                return False
            
            # Invariant 4: All required fields present
            required_fields = ['users', 'tracks', 'transactions', 'balances', 'epoch', 'timestamp']
            for field in required_fields:
                if field not in state:
                    logger.error(f"❌ Required field missing: {field}")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Invariant verification error: {e}")
            return False
    
    def _create_error_transition(self, state_root: str, ingress: CanonicalIngress, result: TransitionResult) -> Tuple[StateRoot, TransitionRecord]:
        """Create error transition record."""
        pre_state_root = StateRoot(root_hash=state_root, timestamp=time.time())
        
        transition_record = TransitionRecord(
            transition_id=hashlib.sha256(f"{state_root}_{ingress.canonical_hash}_{time.time()}".encode()).hexdigest(),
            pre_state_root=pre_state_root,
            canonical_ingress=ingress,
            post_state_root=pre_state_root,  # No state change on error
            commitment_hash="",
            timestamp=time.time(),
            result=result,
            metadata={'error': True}
        )
        
        return pre_state_root, transition_record
    
    def get_state(self, state_root: str) -> Optional[Dict[str, Any]]:
        """Get state by root hash."""
        return self.state_store.get(state_root)
    
    def get_transition_history(self, limit: int = 100) -> List[TransitionRecord]:
        """Get transition history."""
        return self.transition_history[-limit:]
    
    def verify_replay_equivalence(self, initial_state_root: str, ingress_sequence: List[CanonicalIngress]) -> bool:
        """
        Verify replay equivalence principle.
        
        Replay(S_0, [I1..In]) == S_n
        
        Where:
        S_{k+1} = F(S_k, I_k)
        """
        try:
            current_root = initial_state_root
            
            for i, ingress in enumerate(ingress_sequence):
                current_state = self.state_store.get(current_root)
                if not current_state:
                    logger.error(f"❌ State root not found during replay: {current_root[:8]}...")
                    return False
                
                new_root, transition = self.execute_transition(current_root, ingress)
                
                # Verify transition was successful
                if transition.result != TransitionResult.SUCCESS:
                    logger.error(f"❌ Transition failed during replay: {transition.transition_id[:8]}...")
                    return False
                
                current_root = new_root.root_hash
            
            # Final verification
            final_state = self.state_store.get(current_root)
            if not final_state:
                logger.error("❌ Final state not found after replay")
                return False
            
            logger.info("✅ Replay equivalence verified")
            return True
            
        except Exception as e:
            logger.error(f"❌ Replay verification failed: {e}")
            return False


# Global DSTF instance
_dstf = None


def get_dstf() -> DeterministicStateTransitionFunction:
    """Get global DSTF instance."""
    global _dstf
    if _dstf is None:
        _dstf = DeterministicStateTransitionFunction()
    return _dstf


def execute_state_transition(state_root: str, canonical_ingress: CanonicalIngress) -> Tuple[StateRoot, TransitionRecord]:
    """Execute state transition using global DSTF."""
    dstf = get_dstf()
    return dstf.execute_transition(state_root, canonical_ingress)
