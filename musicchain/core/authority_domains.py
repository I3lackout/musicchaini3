"""
Multi-Authority Domains

Implements validation/execution/observation/transport authorities.

This enables system to reason about:
- Which domain is legally allowed to mutate which reality layer
- Separation of concerns across authority types
- Domain-specific validation and enforcement
- Cross-authority communication protocols

This becomes VERY powerful for complex governance.
"""

import hashlib
import time
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class AuthorityType(Enum):
    """Types of authority domains."""
    VALIDATION = "validation"        # Schema validation, data integrity
    EXECUTION = "execution"          # State mutations, transitions
    OBSERVATION = "observation"      # Read-only queries, monitoring
    TRANSPORT = "transport"          # Ingress/egress, message passing
    CONSENSUS = "consensus"          # Agreement, finality, ordering
    GOVERNANCE = "governance"        # Rules, parameters, upgrades
    AUDIT = "audit"               # Forensics, compliance, verification


class AuthorityDomain(Enum):
    """Specific authority domains."""
    RUST_RUNTIME = "rust_runtime"
    PYTHON_RUNTIME = "python_runtime"
    JAVASCRIPT_RUNTIME = "js_runtime"
    SMART_CONTRACT = "smart_contract"
    ORACLE = "oracle"
    BRIDGE = "bridge"
    RELAY = "relayer"
    VALIDATOR = "validator"
    GOVERNOR = "governor"


class PermissionLevel(Enum):
    """Permission levels for authorities."""
    NONE = "none"              # No permissions
    READ = "read"               # Read-only access
    WRITE = "write"             # Write access
    EXECUTE = "execute"         # Execute capabilities
    ADMIN = "admin"             # Administrative access
    SUPER_ADMIN = "super_admin"   # Full system control


@dataclass(frozen=True)
class Authority:
    """Authority definition with permissions and constraints."""
    domain: AuthorityDomain
    authority_type: AuthorityType
    permission_level: PermissionLevel
    allowed_capabilities: Set[str]
    allowed_state_layers: Set[str]
    max_execution_epoch: Optional[int] = None
    requires_signature: bool = False
    requires_consensus: bool = False
    peer_authorities: Set[AuthorityDomain] = None
    created_at: float = None
    
    def __post_init__(self):
        if self.created_at is None:
            object.__setattr__(self, 'created_at', time.time())


@dataclass(frozen=True)
class AuthorityMessage:
    """Message between authority domains."""
    from_domain: AuthorityDomain
    to_domain: AuthorityDomain
    message_type: str
    payload: Dict[str, Any]
    timestamp: float
    signature: Optional[str] = None
    message_id: str = None
    
    def compute_message_hash(self) -> str:
        """Compute hash of authority message."""
        message_data = {
            'from_domain': self.from_domain.value,
            'to_domain': self.to_domain.value,
            'message_type': self.message_type,
            'payload': self.payload,
            'timestamp': self.timestamp
        }
        message_bytes = json.dumps(
            message_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(message_bytes).hexdigest()


class AuthorityRegistry:
    """
    Registry and manager for multi-authority domains.
    
    This enables the system to reason about and enforce
    cross-authority permissions and communication.
    """
    
    def __init__(self):
        """Initialize authority registry."""
        self.authorities: Dict[AuthorityDomain, Authority] = {}
        self.message_history: List[AuthorityMessage] = []
        self.permission_matrix: Dict[AuthorityDomain, Dict[AuthorityDomain, PermissionLevel]] = {}
        
        # Initialize default authorities
        self._initialize_default_authorities()
        
        logger.info("🏛️ Authority Registry initialized")
    
    def _initialize_default_authorities(self) -> None:
        """Initialize default authority domains."""
        # Rust Runtime Authority (highest trust)
        self.authorities[AuthorityDomain.RUST_RUNTIME] = Authority(
            domain=AuthorityDomain.RUST_RUNTIME,
            authority_type=AuthorityType.EXECUTION,
            permission_level=PermissionLevel.EXECUTE,
            allowed_capabilities={
                'consensus.transaction',
                'canonical_tx_append',
                'block_mining',
                'state_commitment'
            },
            allowed_state_layers={'canonical', 'committed', 'finalized'},
            requires_signature=True,
            requires_consensus=True
        )
        
        # Python Runtime Authority
        self.authorities[AuthorityDomain.PYTHON_RUNTIME] = Authority(
            domain=AuthorityDomain.PYTHON_RUNTIME,
            authority_type=AuthorityType.EXECUTION,
            permission_level=PermissionLevel.EXECUTE,
            allowed_capabilities={
                'transport.track.like_async',
                'transport.track.boost_async',
                'transport.user.follow_async',
                'transport.advertising.view_async',
                'observation.async_event_status',
                'observation.track_stats_realtime'
            },
            allowed_state_layers={'transient', 'processing'},
            requires_signature=False,
            requires_consensus=False
        )
        
        # JavaScript Runtime Authority
        self.authorities[AuthorityDomain.JAVASCRIPT_RUNTIME] = Authority(
            domain=AuthorityDomain.JAVASCRIPT_RUNTIME,
            authority_type=AuthorityType.OBSERVATION,
            permission_level=PermissionLevel.READ,
            allowed_capabilities={
                'ui.render',
                'client_side_validation',
                'local_storage_access'
            },
            allowed_state_layers={'client_side', 'cache'},
            requires_signature=False,
            requires_consensus=False
        )
        
        # Smart Contract Authority
        self.authorities[AuthorityDomain.SMART_CONTRACT] = Authority(
            domain=AuthorityDomain.SMART_CONTRACT,
            authority_type=AuthorityType.EXECUTION,
            permission_level=PermissionLevel.EXECUTE,
            allowed_capabilities={
                'contract_execution',
                'token_transfer',
                'state_query'
            },
            allowed_state_layers={'contract_state', 'blockchain_state'},
            requires_signature=True,
            requires_consensus=True
        )
        
        # Oracle Authority
        self.authorities[AuthorityDomain.ORACLE] = Authority(
            domain=AuthorityDomain.ORACLE,
            authority_type=AuthorityType.OBSERVATION,
            permission_level=PermissionLevel.READ,
            allowed_capabilities={
                'price_feed',
                'external_data',
                'verification'
            },
            allowed_state_layers={'oracle_state', 'verified_data'},
            requires_signature=False,
            requires_consensus=False
        )
        
        # Validator Authority
        self.authorities[AuthorityDomain.VALIDATOR] = Authority(
            domain=AuthorityDomain.VALIDATOR,
            authority_type=AuthorityType.CONSENSUS,
            permission_level=PermissionLevel.ADMIN,
            allowed_capabilities={
                'block_validation',
                'transaction_validation',
                'consensus_participation'
            },
            allowed_state_layers={'pending_blocks', 'validated_state'},
            requires_signature=True,
            requires_consensus=True
        )
        
        # Initialize permission matrix
        self._initialize_permission_matrix()
    
    def _initialize_permission_matrix(self) -> None:
        """Initialize cross-authority permission matrix."""
        domains = list(AuthorityDomain)
        
        for from_domain in domains:
            self.permission_matrix[from_domain] = {}
            for to_domain in domains:
                self.permission_matrix[from_domain][to_domain] = self._compute_permission_level(
                    from_domain, to_domain
                )
    
    def _compute_permission_level(
        self,
        from_domain: AuthorityDomain,
        to_domain: AuthorityDomain
    ) -> PermissionLevel:
        """Compute permission level between authority domains."""
        from_auth = self.authorities.get(from_domain)
        to_auth = self.authorities.get(to_domain)
        
        if not from_auth or not to_auth:
            return PermissionLevel.NONE
        
        # Same domain - full permissions
        if from_domain == to_domain:
            return PermissionLevel.SUPER_ADMIN
        
        # Runtime to Runtime - high permissions
        if (from_auth.authority_type == AuthorityType.EXECUTION and 
            to_auth.authority_type == AuthorityType.EXECUTION):
            return PermissionLevel.EXECUTE
        
        # Runtime to Observation - read permissions
        if (from_auth.authority_type == AuthorityType.EXECUTION and 
            to_auth.authority_type == AuthorityType.OBSERVATION):
            return PermissionLevel.READ
        
        # Consensus to any - admin permissions
        if from_auth.authority_type == AuthorityType.CONSENSUS:
            return PermissionLevel.ADMIN
        
        # Default - no permissions
        return PermissionLevel.NONE
    
    def register_authority(self, authority: Authority) -> bool:
        """
        Register a new authority domain.
        
        Args:
            authority: Authority to register
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.authorities[authority.domain] = authority
            
            # Update permission matrix
            self._update_permission_matrix_for_domain(authority.domain)
            
            logger.info(f"📝 Registered authority: {authority.domain.value}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to register authority: {e}")
            return False
    
    def _update_permission_matrix_for_domain(self, domain: AuthorityDomain) -> None:
        """Update permission matrix for a specific domain."""
        domains = list(AuthorityDomain)
        
        # Update row for this domain
        self.permission_matrix[domain] = {}
        for other_domain in domains:
            self.permission_matrix[domain][other_domain] = self._compute_permission_level(
                domain, other_domain
            )
        
        # Update column for this domain
        for other_domain in domains:
            self.permission_matrix[other_domain][domain] = self._compute_permission_level(
                other_domain, domain
            )
    
    def can_execute_capability(
        self,
        capability_id: str,
        executing_domain: AuthorityDomain,
        target_state_layer: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if authority can execute specific capability.
        
        Args:
            capability_id: Capability to execute
            executing_domain: Domain attempting execution
            target_state_layer: Target state layer to modify
            
        Returns:
            Tuple of (can_execute, reason)
        """
        authority = self.authorities.get(executing_domain)
        if not authority:
            return False, f"Unknown authority domain: {executing_domain.value}"
        
        # Check if capability is allowed
        if capability_id not in authority.allowed_capabilities:
            return False, f"Capability {capability_id} not allowed for {executing_domain.value}"
        
        # Check permission level
        if authority.permission_level not in [PermissionLevel.EXECUTE, PermissionLevel.ADMIN, PermissionLevel.SUPER_ADMIN]:
            return False, f"Authority {executing_domain.value} lacks execution permissions"
        
        # Check state layer permissions
        if target_state_layer and target_state_layer not in authority.allowed_state_layers:
            return False, f"State layer {target_state_layer} not accessible to {executing_domain.value}"
        
        # Check epoch constraints
        if authority.max_execution_epoch:
            current_epoch = time.time() // 1000  # Simplified epoch calculation
            if current_epoch > authority.max_execution_epoch:
                return False, f"Authority {executing_domain.value} exceeded max epoch {authority.max_execution_epoch}"
        
        # Check signature requirements
        if authority.requires_signature:
            # TODO: Implement signature verification
            logger.warning(f"⚠️ Signature required for {executing_domain.value} but not implemented")
        
        # Check consensus requirements
        if authority.requires_consensus:
            # TODO: Implement consensus verification
            logger.warning(f"⚠️ Consensus required for {executing_domain.value} but not implemented")
        
        return True, None
    
    def can_access_state_layer(
        self,
        state_layer: str,
        accessing_domain: AuthorityDomain
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if authority can access state layer.
        
        Args:
            state_layer: State layer to access
            accessing_domain: Domain attempting access
            
        Returns:
            Tuple of (can_access, reason)
        """
        authority = self.authorities.get(accessing_domain)
        if not authority:
            return False, f"Unknown authority domain: {accessing_domain.value}"
        
        # Check if state layer is allowed
        if state_layer not in authority.allowed_state_layers:
            return False, f"State layer {state_layer} not accessible to {accessing_domain.value}"
        
        # Check permission level
        if authority.permission_level not in [PermissionLevel.READ, PermissionLevel.EXECUTE, PermissionLevel.ADMIN, PermissionLevel.SUPER_ADMIN]:
            return False, f"Authority {accessing_domain.value} lacks state access permissions"
        
        return True, None
    
    def send_authority_message(
        self,
        from_domain: AuthorityDomain,
        to_domain: AuthorityDomain,
        message_type: str,
        payload: Dict[str, Any],
        signature: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Send message between authority domains.
        
        Args:
            from_domain: Source authority domain
            to_domain: Target authority domain
            message_type: Type of message
            payload: Message payload
            signature: Optional signature
            
        Returns:
            Tuple of (success, error_message)
        """
        try:
            # Check permission to send message
            permission_level = self.permission_matrix.get(from_domain, {}).get(to_domain)
            if permission_level == PermissionLevel.NONE:
                return False, f"No permission from {from_domain.value} to {to_domain.value}"
            
            # Create message
            message = AuthorityMessage(
                from_domain=from_domain,
                to_domain=to_domain,
                message_type=message_type,
                payload=payload,
                timestamp=time.time(),
                signature=signature
            )
            
            # Generate message ID
            message.message_id = hashlib.sha256(
                f"{from_domain.value}_{to_domain.value}_{message_type}_{time.time()}".encode()
            ).hexdigest()
            
            # Add to history
            self.message_history.append(message)
            
            logger.info(f"📨 Authority message: {from_domain.value} → {to_domain.value}: {message_type}")
            return True, None
            
        except Exception as e:
            logger.error(f"❌ Failed to send authority message: {e}")
            return False, str(e)
    
    def get_authority_info(self, domain: AuthorityDomain) -> Optional[Authority]:
        """Get authority information for domain."""
        return self.authorities.get(domain)
    
    def get_permission_matrix(self) -> Dict[AuthorityDomain, Dict[AuthorityDomain, PermissionLevel]]:
        """Get complete permission matrix."""
        return self.permission_matrix.copy()
    
    def get_authority_domains_by_type(self, authority_type: AuthorityType) -> List[AuthorityDomain]:
        """Get all authority domains of specific type."""
        return [
            domain for domain, auth in self.authorities.items()
            if auth.authority_type == authority_type
        ]
    
    def validate_cross_authority_operation(
        self,
        operation: str,
        involved_domains: List[AuthorityDomain],
        required_permission: PermissionLevel
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate operation involving multiple authority domains.
        
        Args:
            operation: Description of operation
            involved_domains: All domains involved in operation
            required_permission: Minimum permission level required
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check all domains exist
        for domain in involved_domains:
            if domain not in self.authorities:
                return False, f"Unknown authority domain: {domain.value}"
        
        # Check permissions between all pairs
        for i, from_domain in enumerate(involved_domains):
            for to_domain in involved_domains[i+1:]:
                permission = self.permission_matrix.get(from_domain, {}).get(to_domain)
                if (permission is None or 
                    self._permission_level_satisfies(permission, required_permission) is False):
                    return False, f"Insufficient permission from {from_domain.value} to {to_domain.value}"
        
        return True, None
    
    def _permission_level_satisfies(
        self,
        current_level: PermissionLevel,
        required_level: PermissionLevel
    ) -> bool:
        """Check if current permission level satisfies required level."""
        level_hierarchy = {
            PermissionLevel.NONE: 0,
            PermissionLevel.READ: 1,
            PermissionLevel.WRITE: 2,
            PermissionLevel.EXECUTE: 3,
            PermissionLevel.ADMIN: 4,
            PermissionLevel.SUPER_ADMIN: 5
        }
        
        current_value = level_hierarchy.get(current_level, 0)
        required_value = level_hierarchy.get(required_level, 999)
        
        return current_value >= required_value
    
    def get_authority_statistics(self) -> Dict[str, Any]:
        """Get statistics about authority domains."""
        domains_by_type = {}
        for auth in self.authorities.values():
            auth_type = auth.authority_type.value
            if auth_type not in domains_by_type:
                domains_by_type[auth_type] = []
            domains_by_type[auth_type].append(auth.domain.value)
        
        permission_counts = {}
        for row in self.permission_matrix.values():
            for permission in row.values():
                perm_name = permission.value
                permission_counts[perm_name] = permission_counts.get(perm_name, 0) + 1
        
        return {
            'total_authorities': len(self.authorities),
            'domains_by_type': domains_by_type,
            'permission_distribution': permission_counts,
            'total_messages': len(self.message_history),
            'registered_at': time.time()
        }


# Global authority registry
_authority_registry = AuthorityRegistry()


def get_authority_registry() -> AuthorityRegistry:
    """Get global authority registry."""
    return _authority_registry


def can_execute_capability(
    capability_id: str,
    executing_domain: AuthorityDomain,
    target_state_layer: Optional[str] = None
) -> Tuple[bool, Optional[str]]:
    """Check capability execution using global registry."""
    return _authority_registry.can_execute_capability(
        capability_id, executing_domain, target_state_layer
    )


def can_access_state_layer(
    state_layer: str,
    accessing_domain: AuthorityDomain
) -> Tuple[bool, Optional[str]]:
    """Check state layer access using global registry."""
    return _authority_registry.can_access_state_layer(state_layer, accessing_domain)


def register_authority(authority: Authority) -> bool:
    """Register authority using global registry."""
    return _authority_registry.register_authority(authority)
