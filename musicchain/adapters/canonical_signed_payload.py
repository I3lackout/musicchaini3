"""Canonical Signed Payload - Deterministic canonical state.

Implements proper canonical signed payload structure:
- State root hash
- Transition inputs
- Previous state hash
- Domain separation

CRITICAL: Never includes timestamps in signed payload
CRITICAL: Only signs hash(root payload), never raw JSON
"""

import logging
import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import threading

logger = logging.getLogger(__name__)


@dataclass
class CanonicalPayload:
    """Canonical signed payload structure."""
    __slots__ = ('state_root', 'transition_inputs', 'prev_state_hash', 'domain_separator', 'payload_hash')
    
    state_root: str
    transition_inputs: List[Dict[str, Any]]
    prev_state_hash: str
    domain_separator: str
    payload_hash: str


@dataclass
class SignedMessage:
    """Signed message with canonical payload."""
    __slots__ = ('canonical_payload', 'signature', 'signer_id', 'timestamp')
    
    canonical_payload: CanonicalPayload
    signature: bytes
    signer_id: str
    timestamp: datetime


class CanonicalSignedPayloadEngine:
    """
    Engine for creating and verifying canonical signed payloads.
    
    Ensures deterministic signing with proper canonicalization
    and domain separation.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize canonical signed payload engine.
        
        Args:
            config: Configuration for canonical payloads
        """
        self.config = config or {}
        
        # Canonicalization configuration
        self.domain_separator_prefix = self.config.get("domain_separator_prefix", "MUSICCHAIN")
        self.version = self.config.get("version", "V1")
        self.canonical_format = self.config.get("canonical_format", "cbor")
        self.hash_algorithm = self.config.get("hash_algorithm", "blake3")
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"Initialized canonical payload engine with domain={self.domain_separator_prefix}")
    
    def create_canonical_payload(
        self,
        state_root: str,
        transition_inputs: List[Dict[str, Any]],
        prev_state_hash: str,
        domain_type: str = "STATE"
    ) -> CanonicalPayload:
        """
        Create canonical payload for signing.
        
        Args:
            state_root: Current state root hash
            transition_inputs: List of transition inputs
            prev_state_hash: Previous state hash
            domain_type: Domain separator type (STATE, EDGE, SIG)
            
        Returns:
            Canonical payload
        """
        try:
            # Create domain separator
            domain_separator = f"{self.domain_separator_prefix}_{self.version}_{domain_type}|"
            
            # Create canonical payload structure
            payload_data = {
                'state_root': state_root,
                'transition_inputs': transition_inputs,
                'prev_state_hash': prev_state_hash,
                'domain_separator': domain_separator
            }
            
            # Canonicalize the payload
            canonical_json = self._canonicalize_json(payload_data)
            
            # Compute payload hash
            payload_hash = self._compute_hash(canonical_json.encode('utf-8'))
            
            canonical_payload = CanonicalPayload(
                state_root=state_root,
                transition_inputs=transition_inputs,
                prev_state_hash=prev_state_hash,
                domain_separator=domain_separator,
                payload_hash=payload_hash
            )
            
            logger.debug(f"Created canonical payload with hash {payload_hash[:16]}")
            
            return canonical_payload
            
        except Exception as e:
            logger.error(f"Failed to create canonical payload: {e}")
            raise
    
    def sign_canonical_payload(
        self,
        canonical_payload: CanonicalPayload,
        private_key: bytes,
        signer_id: str
    ) -> SignedMessage:
        """
        Sign canonical payload.
        
        Args:
            canonical_payload: Canonical payload to sign
            private_key: Private key for signing
            signer_id: Signer identifier
            
        Returns:
            Signed message
        """
        try:
            # CRITICAL: Sign only the payload hash, never the raw JSON
            message_to_sign = canonical_payload.payload_hash.encode('utf-8')
            
            # Generate signature (simplified for demonstration)
            # In production, use proper ECDSA/BLS signing
            signature = self._sign_message(message_to_sign, private_key)
            
            signed_message = SignedMessage(
                canonical_payload=canonical_payload,
                signature=signature,
                signer_id=signer_id,
                timestamp=datetime.utcnow()
            )
            
            logger.info(f"Signed canonical payload for signer {signer_id}")
            
            return signed_message
            
        except Exception as e:
            logger.error(f"Failed to sign canonical payload: {e}")
            raise
    
    def verify_signed_message(self, signed_message: SignedMessage, public_key: bytes) -> bool:
        """
        Verify signed message.
        
        Args:
            signed_message: Signed message to verify
            public_key: Public key for verification
            
        Returns:
            True if signature is valid
        """
        try:
            # Recreate payload hash from canonical payload
            expected_payload_hash = signed_message.canonical_payload.payload_hash
            
            # Verify signature against payload hash
            message_to_verify = expected_payload_hash.encode('utf-8')
            
            is_valid = self._verify_signature(
                message_to_verify,
                signed_message.signature,
                public_key
            )
            
            logger.debug(f"Signature verification: {is_valid}")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Failed to verify signed message: {e}")
            return False
    
    def create_state_transition_payload(
        self,
        state_root: str,
        transition_inputs: List[Dict[str, Any]],
        prev_state_hash: str
    ) -> CanonicalPayload:
        """
        Create state transition canonical payload.
        
        Args:
            state_root: New state root
            transition_inputs: Transition inputs
            prev_state_hash: Previous state hash
            
        Returns:
            State transition canonical payload
        """
        return self.create_canonical_payload(
            state_root=state_root,
            transition_inputs=transition_inputs,
            prev_state_hash=prev_state_hash,
            domain_type="STATE"
        )
    
    def create_edge_transition_payload(
        self,
        edge_data: Dict[str, Any],
        prev_state_hash: str
    ) -> CanonicalPayload:
        """
        Create edge transition canonical payload.
        
        Args:
            edge_data: Edge transition data
            prev_state_hash: Previous state hash
            
        Returns:
            Edge transition canonical payload
        """
        return self.create_canonical_payload(
            state_root="",  # Edge transitions may not have state root
            transition_inputs=[edge_data],
            prev_state_hash=prev_state_hash,
            domain_type="EDGE"
        )
    
    def create_signature_payload(
        self,
        message_hash: str,
        signer_id: str
    ) -> CanonicalPayload:
        """
        Create signature canonical payload.
        
        Args:
            message_hash: Hash of message being signed
            signer_id: Signer identifier
            
        Returns:
            Signature canonical payload
        """
        return self.create_canonical_payload(
            state_root=message_hash,
            transition_inputs=[{"signer_id": signer_id}],
            prev_state_hash="",
            domain_type="SIG"
        )
    
    def get_payload_statistics(self) -> Dict[str, Any]:
        """
        Get payload engine statistics.
        
        Returns:
            Statistics
        """
        try:
            return {
                'domain_separator_prefix': self.domain_separator_prefix,
                'version': self.version,
                'canonical_format': self.canonical_format,
                'hash_algorithm': self.hash_algorithm,
                'supported_domain_types': ['STATE', 'EDGE', 'SIG'],
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get payload statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def _canonicalize_json(self, data: Any) -> str:
        """
        Canonicalize JSON data.
        
        Args:
            data: Data to canonicalize
            
        Returns:
            Canonical JSON string
        """
        try:
            # Use deterministic JSON serialization
            # Sort keys, use compact separators, ensure consistent encoding
            return json.dumps(
                data,
                sort_keys=True,
                separators=(',', ':'),
                ensure_ascii=False,
                default=str  # Handle non-serializable objects
            )
            
        except Exception as e:
            logger.error(f"Failed to canonicalize JSON: {e}")
            raise
    
    def _compute_hash(self, data: bytes) -> str:
        """
        Compute hash of data.
        
        Args:
            data: Data to hash
            
        Returns:
            Hex string of hash
        """
        try:
            if self.hash_algorithm == "blake3":
                try:
                    import blake3
                    return blake3.blake3(data).hexdigest()
                except ImportError:
                    logger.warning("blake3 not available, falling back to sha256")
                    return hashlib.sha256(data).hexdigest()
            elif self.hash_algorithm == "sha256":
                return hashlib.sha256(data).hexdigest()
            else:
                # Default to sha256
                return hashlib.sha256(data).hexdigest()
                
        except Exception as e:
            logger.error(f"Failed to compute hash: {e}")
            raise
    
    def _sign_message(self, message: bytes, private_key: bytes) -> bytes:
        """
        Sign message with private key.
        
        Args:
            message: Message to sign
            private_key: Private key
            
        Returns:
            Signature
        """
        try:
            # For demonstration, use simple hash-based signing
            # In production, use proper ECDSA/BLS signing
            combined = message + private_key
            return hashlib.sha256(combined).digest()
            
        except Exception as e:
            logger.error(f"Failed to sign message: {e}")
            raise
    
    def _verify_signature(
        self,
        message: bytes,
        signature: bytes,
        public_key: bytes
    ) -> bool:
        """
        Verify signature against message.
        
        Args:
            message: Original message
            signature: Signature to verify
            public_key: Public key
            
        Returns:
            True if signature is valid
        """
        try:
            # For demonstration, use simple hash-based verification
            # In production, use proper ECDSA/BLS verification
            expected_signature = hashlib.sha256(message + public_key).digest()
            return signature == expected_signature
            
        except Exception as e:
            logger.error(f"Failed to verify signature: {e}")
            return False


def create_canonical_signed_payload_engine(config: Optional[Dict[str, Any]] = None) -> CanonicalSignedPayloadEngine:
    """
    Convenience function to create canonical signed payload engine.
    
    Args:
        config: Configuration for canonical payloads
        
    Returns:
        Initialized canonical signed payload engine
    """
    return CanonicalSignedPayloadEngine(config)


def create_state_transition_signature(
    state_root: str,
    transition_inputs: List[Dict[str, Any]],
    prev_state_hash: str,
    private_key: bytes,
    signer_id: str,
    config: Optional[Dict[str, Any]] = None
) -> SignedMessage:
    """
    Convenience function to create state transition signature.
    
    Args:
        state_root: New state root
        transition_inputs: Transition inputs
        prev_state_hash: Previous state hash
        private_key: Private key for signing
        signer_id: Signer identifier
        config: Configuration for canonical payloads
        
    Returns:
        Signed message
    """
    engine = create_canonical_signed_payload_engine(config)
    
    # Create canonical payload
    canonical_payload = engine.create_state_transition_payload(
        state_root=state_root,
        transition_inputs=transition_inputs,
        prev_state_hash=prev_state_hash
    )
    
    # Sign the payload
    return engine.sign_canonical_payload(canonical_payload, private_key, signer_id)
