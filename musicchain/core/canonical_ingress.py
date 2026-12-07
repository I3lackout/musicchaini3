"""
Canonical Ingress Schemas

Implements canonical_ingress_bytes as the actual execution source.

This removes massive ambiguity by ensuring:
- HTTP JSON → normalize → canonical encode → immutable ingress envelope → execute
- Execution NEVER runs directly from Flask JSON
- canonical_ingress_bytes becomes: execution source, replay source, commitment source

This is the foundation for true deterministic replay.
"""

import json
import hashlib
import time
from typing import Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class IngressSchemaType(Enum):
    """Types of ingress schemas."""
    CANONICAL_TX_ENVELOPE = "CanonicalTxEnvelope"
    TRACK_LIKE_ENVELOPE = "TrackLikeEnvelope"
    TRACK_BOOST_ENVELOPE = "TrackBoostEnvelope"
    USER_FOLLOW_ENVELOPE = "UserFollowEnvelope"
    ADVERTISING_VIEW_ENVELOPE = "AdvertisingViewEnvelope"
    OBSERVATION_ENVELOPE = "ObservationEnvelope"


@dataclass(frozen=True)
class CanonicalIngressEnvelope:
    """Immutable canonical ingress envelope."""
    schema_type: str
    version: str
    timestamp: float
    nonce: int
    user_id: str
    capability_id: str
    authority: str
    payload_hash: str
    payload: Dict[str, Any]
    signature: Optional[str] = None
    
    def to_canonical_bytes(self) -> bytes:
        """Convert to canonical byte representation."""
        envelope_dict = asdict(self)
        
        # Remove signature for canonical representation (added separately)
        canonical_dict = {k: v for k, v in envelope_dict.items() if k != 'signature'}
        
        try:
            import cbor2
            return cbor2.dumps(
                canonical_dict,
                canonical=True,
                sort_keys=True
            )
        except ImportError:
            # Fallback to JSON
            return json.dumps(
                canonical_dict,
                sort_keys=True,
                separators=(',', ':'),
                ensure_ascii=False
            ).encode('utf-8')
    
    def compute_payload_hash(self) -> str:
        """Compute hash of payload."""
        try:
            import cbor2
            payload_bytes = cbor2.dumps(
                self.payload,
                canonical=True,
                sort_keys=True
            )
        except ImportError:
            payload_bytes = json.dumps(
                self.payload,
                sort_keys=True,
                separators=(',', ':'),
                ensure_ascii=False
            ).encode('utf-8')
        
        return hashlib.sha256(payload_bytes).hexdigest()
    
    def verify_payload_integrity(self) -> bool:
        """Verify that payload_hash matches actual payload."""
        return self.payload_hash == self.compute_payload_hash()


class CanonicalIngressProcessor:
    """
    Processes raw HTTP JSON into canonical ingress envelopes.
    
    This is the membrane between transport layer and execution layer.
    """
    
    def __init__(self):
        """Initialize canonical ingress processor."""
        self.schema_validators = self._initialize_schema_validators()
        logger.info("🔧 Canonical Ingress Processor initialized")
    
    def create_canonical_envelope(
        self,
        raw_data: Dict[str, Any],
        schema_type: IngressSchemaType,
        user_id: str,
        capability_id: str,
        authority: str = "python"
    ) -> Tuple[Optional[CanonicalIngressEnvelope], Optional[str]]:
        """
        Create canonical ingress envelope from raw HTTP JSON data.
        
        Args:
            raw_data: Raw HTTP JSON data
            schema_type: Type of schema to validate against
            user_id: User making the request
            capability_id: Capability being invoked
            authority: Authority domain
            
        Returns:
            Tuple of (envelope, error_message)
        """
        try:
            # Step 1: Normalize raw data
            normalized_data = self._normalize_ingress_data(raw_data)
            
            # Step 2: Validate against schema
            validation_error = self._validate_schema(normalized_data, schema_type)
            if validation_error:
                return None, validation_error
            
            # Step 3: Extract payload
            payload = self._extract_payload(normalized_data, schema_type)
            
            # Step 4: Compute payload hash
            payload_hash = hashlib.sha256(
                json.dumps(payload, sort_keys=True).encode('utf-8')
            ).hexdigest()
            
            # Step 5: Create canonical envelope
            envelope = CanonicalIngressEnvelope(
                schema_type=schema_type.value,
                version="1.0",
                timestamp=time.time(),
                nonce=normalized_data.get('nonce', 0),
                user_id=user_id,
                capability_id=capability_id,
                authority=authority,
                payload_hash=payload_hash,
                payload=payload
            )
            
            # Step 6: Verify envelope integrity
            if not envelope.verify_payload_integrity():
                return None, "Payload integrity verification failed"
            
            logger.info(f"✅ Created canonical envelope for {capability_id}")
            return envelope, None
            
        except Exception as e:
            logger.error(f"❌ Failed to create canonical envelope: {e}")
            return None, str(e)
    
    def create_canonical_ingress_bytes(
        self,
        raw_data: Dict[str, Any],
        schema_type: IngressSchemaType,
        user_id: str,
        capability_id: str,
        authority: str = "python"
    ) -> Tuple[Optional[bytes], Optional[str]]:
        """
        Create canonical ingress bytes from raw HTTP JSON.
        
        This is the primary interface - converts HTTP JSON to immutable bytes.
        
        Returns:
            Tuple of (canonical_bytes, error_message)
        """
        envelope, error = self.create_canonical_envelope(
            raw_data, schema_type, user_id, capability_id, authority
        )
        
        if error or not envelope:
            return None, error
        
        try:
            canonical_bytes = envelope.to_canonical_bytes()
            logger.info(f"🔒 Created {len(canonical_bytes)} bytes of canonical ingress")
            return canonical_bytes, None
            
        except Exception as e:
            logger.error(f"❌ Failed to create canonical bytes: {e}")
            return None, str(e)
    
    def _normalize_ingress_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize ingress data to canonical form."""
        normalized = {}
        
        for key, value in raw_data.items():
            # Skip private fields
            if key.startswith('_'):
                continue
            
            # Normalize strings to NFC
            if isinstance(value, str):
                import unicodedata
                normalized[key] = unicodedata.normalize('NFC', value)
            # Recursively normalize nested structures
            elif isinstance(value, dict):
                normalized[key] = self._normalize_ingress_data(value)
            elif isinstance(value, list):
                normalized[key] = [
                    self._normalize_ingress_data(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                normalized[key] = value
        
        return normalized
    
    def _validate_schema(
        self,
        data: Dict[str, Any],
        schema_type: IngressSchemaType
    ) -> Optional[str]:
        """Validate data against schema type."""
        validator = self.schema_validators.get(schema_type)
        if not validator:
            return f"Unknown schema type: {schema_type.value}"
        
        return validator(data)
    
    def _extract_payload(
        self,
        data: Dict[str, Any],
        schema_type: IngressSchemaType
    ) -> Dict[str, Any]:
        """Extract payload based on schema type."""
        if schema_type == IngressSchemaType.CANONICAL_TX_ENVELOPE:
            return {
                'operation_type': data.get('tx_type'),
                'sender': data.get('from_user'),
                'recipient': data.get('to_user'),
                'amount': data.get('amount'),
                'user_id': data.get('user_id'),
                'data': data.get('data', {})
            }
        elif schema_type == IngressSchemaType.TRACK_LIKE_ENVELOPE:
            return {
                'track_id': data.get('track_id'),
                'user_id': data.get('user_id'),
                'timestamp': data.get('timestamp')
            }
        elif schema_type == IngressSchemaType.TRACK_BOOST_ENVELOPE:
            return {
                'track_id': data.get('track_id'),
                'user_id': data.get('user_id'),
                'amount': data.get('amount'),
                'timestamp': data.get('timestamp')
            }
        elif schema_type == IngressSchemaType.USER_FOLLOW_ENVELOPE:
            return {
                'follower_id': data.get('follower_id'),
                'following_id': data.get('following_id'),
                'timestamp': data.get('timestamp')
            }
        elif schema_type == IngressSchemaType.ADVERTISING_VIEW_ENVELOPE:
            return {
                'ad_id': data.get('ad_id'),
                'user_id': data.get('user_id'),
                'timestamp': data.get('timestamp'),
                'duration': data.get('duration')
            }
        elif schema_type == IngressSchemaType.OBSERVATION_ENVELOPE:
            return data.get('payload', {})
        else:
            return {}
    
    def _initialize_schema_validators(self) -> Dict[IngressSchemaType, callable]:
        """Initialize schema validators."""
        return {
            IngressSchemaType.CANONICAL_TX_ENVELOPE: self._validate_canonical_tx,
            IngressSchemaType.TRACK_LIKE_ENVELOPE: self._validate_track_like,
            IngressSchemaType.TRACK_BOOST_ENVELOPE: self._validate_track_boost,
            IngressSchemaType.USER_FOLLOW_ENVELOPE: self._validate_user_follow,
            IngressSchemaType.ADVERTISING_VIEW_ENVELOPE: self._validate_advertising_view,
            IngressSchemaType.OBSERVATION_ENVELOPE: self._validate_observation
        }
    
    def _validate_canonical_tx(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate canonical transaction envelope."""
        required_fields = ['tx_type', 'from_user', 'to_user', 'amount']
        
        for field in required_fields:
            if field not in data:
                return f"Missing required field: {field}"
        
        # Validate amount is non-negative integer
        amount = data.get('amount')
        if not isinstance(amount, int) or amount < 0:
            return "Amount must be non-negative integer"
        
        # Validate tx_type
        tx_type = data.get('tx_type')
        valid_types = ['transfer', 'mint', 'burn']
        if tx_type not in valid_types:
            return f"Invalid transaction type: {tx_type}"
        
        return None
    
    def _validate_track_like(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate track like envelope."""
        if 'track_id' not in data:
            return "Missing track_id"
        
        track_id = data.get('track_id')
        if not isinstance(track_id, str) or len(track_id) == 0:
            return "Invalid track_id"
        
        return None
    
    def _validate_track_boost(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate track boost envelope."""
        errors = []
        
        if 'track_id' not in data:
            errors.append("Missing track_id")
        if 'amount' not in data:
            errors.append("Missing amount")
        
        amount = data.get('amount')
        if amount is not None and (not isinstance(amount, int) or amount <= 0):
            errors.append("Amount must be positive integer")
        
        return "; ".join(errors) if errors else None
    
    def _validate_user_follow(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate user follow envelope."""
        required_fields = ['follower_id', 'following_id']
        
        for field in required_fields:
            if field not in data:
                return f"Missing required field: {field}"
        
        return None
    
    def _validate_advertising_view(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate advertising view envelope."""
        if 'ad_id' not in data:
            return "Missing ad_id"
        
        duration = data.get('duration')
        if duration is not None and (not isinstance(duration, (int, float)) or duration <= 0):
            return "Duration must be positive number"
        
        return None
    
    def _validate_observation(self, data: Dict[str, Any]) -> Optional[str]:
        """Validate observation envelope."""
        # Observation envelopes are flexible - minimal validation
        if 'payload' not in data:
            return "Missing payload"
        
        return None


# Global processor instance
_ingress_processor = CanonicalIngressProcessor()


def get_ingress_processor() -> CanonicalIngressProcessor:
    """Get global canonical ingress processor."""
    return _ingress_processor


def create_canonical_ingress_bytes(
    raw_data: Dict[str, Any],
    schema_type: IngressSchemaType,
    user_id: str,
    capability_id: str,
    authority: str = "python"
) -> Tuple[Optional[bytes], Optional[str]]:
    """
    Create canonical ingress bytes using global processor.
    
    This is the primary interface for converting HTTP JSON to immutable bytes.
    """
    return _ingress_processor.create_canonical_ingress_bytes(
        raw_data, schema_type, user_id, capability_id, authority
    )


def create_canonical_envelope(
    raw_data: Dict[str, Any],
    schema_type: IngressSchemaType,
    user_id: str,
    capability_id: str,
    authority: str = "python"
) -> Tuple[Optional[CanonicalIngressEnvelope], Optional[str]]:
    """
    Create canonical envelope using global processor.
    """
    return _ingress_processor.create_canonical_envelope(
        raw_data, schema_type, user_id, capability_id, authority
    )
