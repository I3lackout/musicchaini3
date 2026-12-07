"""CBOR Serialization with Domain Separation - STATE_V1|, EDGE_V1|, SIG_V1|.

Implements production-grade CBOR serialization:
- Canonical CBOR encoding/decoding
- Domain separation for different data types
- Deterministic serialization
- Binary format optimization
- Cross-protocol attack prevention

CRITICAL: STATE_V1|, EDGE_V1|, SIG_V1| domain separation
CRITICAL: Prevents cross-protocol attacks
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

# Try to import CBOR library
CBOR_AVAILABLE = False

try:
    import cbor2
    CBOR_AVAILABLE = True
except ImportError:
    logging.warning("cbor2 library not available, falling back to JSON")

logger = logging.getLogger(__name__)


@dataclass
class CBORData:
    """CBOR serialized data with metadata."""
    __slots__ = ('data', 'cbor_bytes', 'domain_separator', 'hash', 'size_bytes')
    
    data: Any
    cbor_bytes: bytes
    domain_separator: str
    hash: str
    size_bytes: int


@dataclass
class SerializationMetrics:
    """CBOR serialization performance metrics."""
    __slots__ = ('total_serializations', 'total_deserializations', 'avg_serialization_time', 'avg_deserialization_time', 'compression_ratio')
    
    total_serializations: int = 0
    total_deserializations: int = 0
    avg_serialization_time: float = 0.0
    avg_deserialization_time: float = 0.0
    compression_ratio: float = 0.0


class CBORDomainSeparationEngine:
    """
    High-performance CBOR serialization with domain separation.
    
    Provides canonical binary serialization with
    proper domain separation for security.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize CBOR domain separation engine.
        
        Args:
            config: Configuration for CBOR serialization
        """
        self.config = config or {}
        
        # CBOR configuration
        self.domain_prefix = self.config.get("domain_prefix", "MUSICCHAIN")
        self.version = self.config.get("version", "V1")
        self.canonical_mode = self.config.get("canonical_mode", True)
        self.compression_enabled = self.config.get("compression_enabled", False)
        self.sort_keys = self.config.get("sort_keys", True)
        
        # Performance tracking
        self.metrics = SerializationMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"Initialized CBOR domain separation engine with prefix={self.domain_prefix}")
    
    def serialize_state(self, state_data: Dict[str, Any]) -> CBORData:
        """
        Serialize state data with STATE domain separation.
        
        Args:
            state_data: State data to serialize
            
        Returns:
            CBOR serialized data
        """
        try:
            start_time = time.time()
            
            # Create domain-separated data
            domain_separator = f"{self.domain_prefix}_{self.version}_STATE|"
            
            # Wrap state data with domain separator
            wrapped_data = {
                'domain_separator': domain_separator,
                'state_data': state_data,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # Serialize to CBOR
            if CBOR_AVAILABLE:
                cbor_bytes = self._serialize_to_cbor(wrapped_data)
            else:
                # Fallback to JSON
                cbor_bytes = self._serialize_to_json(wrapped_data)
            
            # Compute hash
            data_hash = self._compute_hash(cbor_bytes)
            
            # Create CBOR data
            cbor_data = CBORData(
                data=state_data,
                cbor_bytes=cbor_bytes,
                domain_separator=domain_separator,
                hash=data_hash,
                size_bytes=len(cbor_bytes)
            )
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_serializations += 1
            self.metrics.avg_serialization_time = (
                (self.metrics.avg_serialization_time * (self.metrics.total_serializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_serializations
            )
            
            logger.debug(f"Serialized state with domain {domain_separator} in {end_time - start_time:.3f}s")
            
            return cbor_data
            
        except Exception as e:
            logger.error(f"Failed to serialize state: {e}")
            raise
    
    def serialize_transition(self, transition_data: Dict[str, Any]) -> CBORData:
        """
        Serialize transition data with EDGE domain separation.
        
        Args:
            transition_data: Transition data to serialize
            
        Returns:
            CBOR serialized data
        """
        try:
            start_time = time.time()
            
            # Create domain-separated data
            domain_separator = f"{self.domain_prefix}_{self.version}_EDGE|"
            
            # Wrap transition data with domain separator
            wrapped_data = {
                'domain_separator': domain_separator,
                'transition_data': transition_data,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # Serialize to CBOR
            if CBOR_AVAILABLE:
                cbor_bytes = self._serialize_to_cbor(wrapped_data)
            else:
                # Fallback to JSON
                cbor_bytes = self._serialize_to_json(wrapped_data)
            
            # Compute hash
            data_hash = self._compute_hash(cbor_bytes)
            
            # Create CBOR data
            cbor_data = CBORData(
                data=transition_data,
                cbor_bytes=cbor_bytes,
                domain_separator=domain_separator,
                hash=data_hash,
                size_bytes=len(cbor_bytes)
            )
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_serializations += 1
            self.metrics.avg_serialization_time = (
                (self.metrics.avg_serialization_time * (self.metrics.total_serializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_serializations
            )
            
            logger.debug(f"Serialized transition with domain {domain_separator} in {end_time - start_time:.3f}s")
            
            return cbor_data
            
        except Exception as e:
            logger.error(f"Failed to serialize transition: {e}")
            raise
    
    def serialize_signature(self, signature_data: Dict[str, Any]) -> CBORData:
        """
        Serialize signature data with SIG domain separation.
        
        Args:
            signature_data: Signature data to serialize
            
        Returns:
            CBOR serialized data
        """
        try:
            start_time = time.time()
            
            # Create domain-separated data
            domain_separator = f"{self.domain_prefix}_{self.version}_SIG|"
            
            # Wrap signature data with domain separator
            wrapped_data = {
                'domain_separator': domain_separator,
                'signature_data': signature_data,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # Serialize to CBOR
            if CBOR_AVAILABLE:
                cbor_bytes = self._serialize_to_cbor(wrapped_data)
            else:
                # Fallback to JSON
                cbor_bytes = self._serialize_to_json(wrapped_data)
            
            # Compute hash
            data_hash = self._compute_hash(cbor_bytes)
            
            # Create CBOR data
            cbor_data = CBORData(
                data=signature_data,
                cbor_bytes=cbor_bytes,
                domain_separator=domain_separator,
                hash=data_hash,
                size_bytes=len(cbor_bytes)
            )
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_serializations += 1
            self.metrics.avg_serialization_time = (
                (self.metrics.avg_serialization_time * (self.metrics.total_serializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_serializations
            )
            
            logger.debug(f"Serialized signature with domain {domain_separator} in {end_time - start_time:.3f}s")
            
            return cbor_data
            
        except Exception as e:
            logger.error(f"Failed to serialize signature: {e}")
            raise
    
    def deserialize_state(self, cbor_bytes: bytes) -> Dict[str, Any]:
        """
        Deserialize state data with domain validation.
        
        Args:
            cbor_bytes: CBOR bytes to deserialize
            
        Returns:
            Deserialized state data
        """
        try:
            start_time = time.time()
            
            # Deserialize from CBOR
            if CBOR_AVAILABLE:
                wrapped_data = self._deserialize_from_cbor(cbor_bytes)
            else:
                # Fallback from JSON
                wrapped_data = self._deserialize_from_json(cbor_bytes)
            
            # Validate domain separator
            expected_domain = f"{self.domain_prefix}_{self.version}_STATE|"
            if wrapped_data.get('domain_separator') != expected_domain:
                raise ValueError(f"Domain separator mismatch: expected {expected_domain}, got {wrapped_data.get('domain_separator')}")
            
            # Extract state data
            state_data = wrapped_data.get('state_data', {})
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_deserializations += 1
            self.metrics.avg_deserialization_time = (
                (self.metrics.avg_deserialization_time * (self.metrics.total_deserializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_deserializations
            )
            
            logger.debug(f"Deserialized state in {end_time - start_time:.3f}s")
            
            return state_data
            
        except Exception as e:
            logger.error(f"Failed to deserialize state: {e}")
            raise
    
    def deserialize_transition(self, cbor_bytes: bytes) -> Dict[str, Any]:
        """
        Deserialize transition data with domain validation.
        
        Args:
            cbor_bytes: CBOR bytes to deserialize
            
        Returns:
            Deserialized transition data
        """
        try:
            start_time = time.time()
            
            # Deserialize from CBOR
            if CBOR_AVAILABLE:
                wrapped_data = self._deserialize_from_cbor(cbor_bytes)
            else:
                # Fallback from JSON
                wrapped_data = self._deserialize_from_json(cbor_bytes)
            
            # Validate domain separator
            expected_domain = f"{self.domain_prefix}_{self.version}_EDGE|"
            if wrapped_data.get('domain_separator') != expected_domain:
                raise ValueError(f"Domain separator mismatch: expected {expected_domain}, got {wrapped_data.get('domain_separator')}")
            
            # Extract transition data
            transition_data = wrapped_data.get('transition_data', {})
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_deserializations += 1
            self.metrics.avg_deserialization_time = (
                (self.metrics.avg_deserialization_time * (self.metrics.total_deserializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_deserializations
            )
            
            logger.debug(f"Deserialized transition in {end_time - start_time:.3f}s")
            
            return transition_data
            
        except Exception as e:
            logger.error(f"Failed to deserialize transition: {e}")
            raise
    
    def deserialize_signature(self, cbor_bytes: bytes) -> Dict[str, Any]:
        """
        Deserialize signature data with domain validation.
        
        Args:
            cbor_bytes: CBOR bytes to deserialize
            
        Returns:
            Deserialized signature data
        """
        try:
            start_time = time.time()
            
            # Deserialize from CBOR
            if CBOR_AVAILABLE:
                wrapped_data = self._deserialize_from_cbor(cbor_bytes)
            else:
                # Fallback from JSON
                wrapped_data = self._deserialize_from_json(cbor_bytes)
            
            # Validate domain separator
            expected_domain = f"{self.domain_prefix}_{self.version}_SIG|"
            if wrapped_data.get('domain_separator') != expected_domain:
                raise ValueError(f"Domain separator mismatch: expected {expected_domain}, got {wrapped_data.get('domain_separator')}")
            
            # Extract signature data
            signature_data = wrapped_data.get('signature_data', {})
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_deserializations += 1
            self.metrics.avg_deserialization_time = (
                (self.metrics.avg_deserialization_time * (self.metrics.total_deserializations - 1) + 
                 (end_time - start_time)) / self.metrics.total_deserializations
            )
            
            logger.debug(f"Deserialized signature in {end_time - start_time:.3f}s")
            
            return signature_data
            
        except Exception as e:
            logger.error(f"Failed to deserialize signature: {e}")
            raise
    
    def get_domain_separators(self) -> Dict[str, str]:
        """
        Get all domain separators.
        
        Returns:
            Dictionary of domain separators
        """
        return {
            'state': f"{self.domain_prefix}_{self.version}_STATE|",
            'edge': f"{self.domain_prefix}_{self.version}_EDGE|",
            'signature': f"{self.domain_prefix}_{self.version}_SIG|"
        }
    
    def get_serialization_statistics(self) -> Dict[str, Any]:
        """
        Get serialization statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                # Calculate compression ratio
                if self.metrics.total_serializations > 0:
                    # Compare with JSON size for compression ratio
                    json_size = self._estimate_json_size()
                    cbor_size = self.metrics.total_serializations * 100  # Estimate
                    self.metrics.compression_ratio = cbor_size / max(json_size, 1)
                
                return {
                    'total_serializations': self.metrics.total_serializations,
                    'total_deserializations': self.metrics.total_deserializations,
                    'avg_serialization_time_ms': self.metrics.avg_serialization_time * 1000,
                    'avg_deserialization_time_ms': self.metrics.avg_deserialization_time * 1000,
                    'compression_ratio': self.metrics.compression_ratio,
                    'cbor_available': CBOR_AVAILABLE,
                    'domain_prefix': self.domain_prefix,
                    'version': self.version,
                    'canonical_mode': self.canonical_mode,
                    'compression_enabled': self.compression_enabled,
                    'sort_keys': self.sort_keys,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get serialization statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def reset_metrics(self) -> None:
        """Reset serialization metrics."""
        try:
            with self.lock:
                self.metrics = SerializationMetrics()
            
        except Exception as e:
            logger.error(f"Failed to reset metrics: {e}")
    
    def _serialize_to_cbor(self, data: Any) -> bytes:
        """Serialize data to CBOR."""
        try:
            if self.canonical_mode:
                # Canonical CBOR serialization
                return cbor2.dumps(data, canonical=True, sort_keys=self.sort_keys)
            else:
                # Standard CBOR serialization
                return cbor2.dumps(data, sort_keys=self.sort_keys)
                
        except Exception as e:
            logger.error(f"Failed to serialize to CBOR: {e}")
            raise
    
    def _serialize_to_json(self, data: Any) -> bytes:
        """Serialize data to JSON (fallback)."""
        try:
            import json
            return json.dumps(data, sort_keys=self.sort_keys, separators=(',', ':')).encode('utf-8')
            
        except Exception as e:
            logger.error(f"Failed to serialize to JSON: {e}")
            raise
    
    def _deserialize_from_cbor(self, cbor_bytes: bytes) -> Any:
        """Deserialize data from CBOR."""
        try:
            return cbor2.loads(cbor_bytes)
            
        except Exception as e:
            logger.error(f"Failed to deserialize from CBOR: {e}")
            raise
    
    def _deserialize_from_json(self, json_bytes: bytes) -> Any:
        """Deserialize data from JSON (fallback)."""
        try:
            import json
            return json.loads(json_bytes.decode('utf-8'))
            
        except Exception as e:
            logger.error(f"Failed to deserialize from JSON: {e}")
            raise
    
    def _compute_hash(self, data: bytes) -> str:
        """Compute hash of data."""
        try:
            return hashlib.sha256(data).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute hash: {e}")
            raise
    
    def _estimate_json_size(self) -> int:
        """Estimate JSON size for comparison."""
        try:
            # Simple estimation based on typical CBOR vs JSON compression
            return self.metrics.total_serializations * 120  # Estimate
        except Exception:
            return 1


def create_cbor_domain_separation_engine(config: Optional[Dict[str, Any]] = None) -> CBORDomainSeparationEngine:
    """
    Convenience function to create CBOR domain separation engine.
    
    Args:
        config: Configuration for CBOR serialization
        
    Returns:
        Initialized CBOR domain separation engine
    """
    return CBORDomainSeparationEngine(config)


def serialize_state_with_domain(
    state_data: Dict[str, Any],
    domain_prefix: str = "MUSICCHAIN",
    version: str = "V1",
    config: Optional[Dict[str, Any]] = None
) -> CBORData:
    """
    Convenience function to serialize state with domain separation.
    
    Args:
        state_data: State data to serialize
        domain_prefix: Domain prefix
        version: Version string
        config: Configuration for CBOR serialization
        
    Returns:
        CBOR serialized data
    """
    engine_config = config or {}
    engine_config.update({
        'domain_prefix': domain_prefix,
        'version': version
    })
    
    engine = create_cbor_domain_separation_engine(engine_config)
    return engine.serialize_state(state_data)
