"""BLS Aggregation for Validator Scaling.

Implements production-grade BLS signature aggregation:
- BLS key pair generation
- Individual BLS signing
- Signature aggregation (N→1)
- Aggregate signature verification
- Validator set management

CRITICAL: BLS aggregation provides N→1 signature compression
CRITICAL: Essential for scaling to hundreds of validators
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

# Try to import BLS library
BLS_AVAILABLE = False

try:
    import blst
    BLS_AVAILABLE = True
except ImportError:
    logging.warning("blst library not available, BLS aggregation disabled")

logger = logging.getLogger(__name__)


@dataclass
class BLSKeyPair:
    """BLS key pair."""
    __slots__ = ('key_id', 'secret_key', 'public_key', 'created_at', 'key_handle')
    
    key_id: str
    secret_key: bytes
    public_key: bytes
    created_at: datetime
    key_handle: Optional[Any]  # BLS secret key handle


@dataclass
class BLSSignature:
    """Individual BLS signature."""
    __slots__ = ('signature', 'public_key', 'message_hash', 'signer_id', 'timestamp')
    
    signature: bytes
    public_key: bytes
    message_hash: str
    signer_id: str
    timestamp: datetime


@dataclass
class BLSAggregate:
    """BLS aggregated signature."""
    __slots__ = ('aggregate_signature', 'participating_keys', 'aggregate_public_key', 'message_hash', 'participant_count')
    
    aggregate_signature: bytes
    participating_keys: List[bytes]
    aggregate_public_key: bytes
    message_hash: str
    participant_count: int


@dataclass
class BLSMetrics:
    """BLS aggregation performance metrics."""
    __slots__ = ('total_signatures', 'total_aggregations', 'avg_signing_time', 'avg_aggregation_time', 'compression_ratio')
    
    total_signatures: int = 0
    total_aggregations: int = 0
    avg_signing_time: float = 0.0
    avg_aggregation_time: float = 0.0
    compression_ratio: float = 0.0


class BLSValidatorAggregationEngine:
    """
    High-performance BLS validator aggregation engine.
    
    Provides N→1 signature compression for
    scaling to hundreds of validators.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize BLS aggregation engine.
        
        Args:
            config: Configuration for BLS aggregation
        """
        self.config = config or {}
        
        # BLS configuration
        self.max_validators = self.config.get("max_validators", 1000)
        self.aggregation_threshold = self.config.get("aggregation_threshold", 3)  # Min signatures for aggregation
        self.signature_verification = self.config.get("signature_verification", True)
        self.key_derivation_path = self.config.get("key_derivation_path", "m/12381")
        
        # Key management
        self.validator_keys: Dict[str, BLSKeyPair] = {}  # validator_id -> key pair
        self.current_validator_set: Set[str] = set()
        
        # Aggregation cache
        self.signature_cache: Dict[str, BLSSignature] = {}  # message_hash -> signature
        self.aggregate_cache: Dict[str, BLSAggregate] = {}  # message_hash + key_set -> aggregate
        
        # Performance tracking
        self.metrics = BLSMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"Initialized BLS aggregation engine with max_validators={self.max_validators}")
    
    def generate_validator_key_pair(self, validator_id: str) -> BLSKeyPair:
        """
        Generate BLS key pair for validator.
        
        Args:
            validator_id: Unique validator identifier
            
        Returns:
            Generated BLS key pair
        """
        try:
            if not BLS_AVAILABLE:
                raise RuntimeError("BLS library not available")
            
            # Generate BLS key pair
            sk = blst.SecretKey.from_key_gen(self.key_derivation_path.encode())
            pk = sk.public_key()
            
            # Create key pair
            key_pair = BLSKeyPair(
                key_id=validator_id,
                secret_key=sk.serialize(),
                public_key=pk.serialize(),
                created_at=datetime.utcnow(),
                key_handle=sk
            )
            
            # Store key pair
            with self.lock:
                self.validator_keys[validator_id] = key_pair
                self.current_validator_set.add(validator_id)
            
            logger.info(f"Generated BLS key pair for validator {validator_id}")
            
            return key_pair
            
        except Exception as e:
            logger.error(f"Failed to generate BLS key pair: {e}")
            raise
    
    def sign_message(self, validator_id: str, message_hash: str) -> BLSSignature:
        """
        Sign message with BLS.
        
        Args:
            validator_id: Validator identifier
            message_hash: Hash of message to sign
            
        Returns:
            BLS signature
        """
        try:
            start_time = time.time()
            
            # Get validator key
            key_pair = self.validator_keys.get(validator_id)
            if not key_pair:
                raise ValueError(f"Validator {validator_id} not found")
            
            # Sign message
            message_bytes = message_hash.encode('utf-8')
            signature = key_pair.key_handle.sign(message_bytes)
            
            # Create BLS signature
            bls_signature = BLSSignature(
                signature=signature.serialize(),
                public_key=key_pair.public_key,
                message_hash=message_hash,
                signer_id=validator_id,
                timestamp=datetime.utcnow()
            )
            
            # Cache signature
            with self.lock:
                self.signature_cache[message_hash] = bls_signature
                self.metrics.total_signatures += 1
                self.metrics.avg_signing_time = (
                    (self.metrics.avg_signing_time * (self.metrics.total_signatures - 1) + 
                     (time.time() - start_time)) / self.metrics.total_signatures
                )
            
            logger.debug(f"Signed message with BLS for validator {validator_id}")
            
            return bls_signature
            
        except Exception as e:
            logger.error(f"Failed to sign message with BLS: {e}")
            raise
    
    def aggregate_signatures(
        self,
        message_hash: str,
        validator_ids: List[str]
    ) -> BLSAggregate:
        """
        Aggregate BLS signatures.
        
        Args:
            message_hash: Original message hash
            validator_ids: List of validator IDs
            
        Returns:
            BLS aggregate signature
        """
        try:
            start_time = time.time()
            
            # Get signatures for validators
            signatures = []
            participating_keys = []
            
            for validator_id in validator_ids:
                signature = self.signature_cache.get(message_hash)
                if signature and signature.signer_id in validator_ids:
                    signatures.append(signature.signature)
                    participating_keys.append(signature.public_key)
            
            # Check threshold
            if len(signatures) < self.aggregation_threshold:
                raise ValueError(f"Insufficient signatures: {len(signatures)} < {self.aggregation_threshold}")
            
            # Aggregate signatures
            if not BLS_AVAILABLE:
                raise RuntimeError("BLS library not available")
            
            # Create aggregate signature
            blst_signatures = [blst.Signature(sig) for sig in signatures]
            blst_keys = [blst.PK(key) for key in participating_keys]
            
            aggregate_signature = blst.Signature.aggregate(blst_signatures)
            
            # Create aggregate public key
            aggregate_public_key = blst.PK.aggregate(blst_keys)
            
            # Create BLS aggregate
            bls_aggregate = BLSAggregate(
                aggregate_signature=aggregate_signature.serialize(),
                participating_keys=participating_keys,
                aggregate_public_key=aggregate_public_key.serialize(),
                message_hash=message_hash,
                participant_count=len(signatures)
            )
            
            # Cache aggregate
            cache_key = f"{message_hash}:{','.join(sorted(validator_ids))}"
            with self.lock:
                self.aggregate_cache[cache_key] = bls_aggregate
                self.metrics.total_aggregations += 1
                self.metrics.avg_aggregation_time = (
                    (self.metrics.avg_aggregation_time * (self.metrics.total_aggregations - 1) + 
                     (time.time() - start_time)) / self.metrics.total_aggregations
                )
                
                # Calculate compression ratio
                individual_size = len(b''.join(signatures))
                aggregate_size = len(bls_aggregate.aggregate_signature)
                self.metrics.compression_ratio = aggregate_size / max(individual_size, 1)
            
            logger.info(f"Aggregated {len(signatures)} BLS signatures, compression: {self.metrics.compression_ratio:.2f}x")
            
            return bls_aggregate
            
        except Exception as e:
            logger.error(f"Failed to aggregate BLS signatures: {e}")
            raise
    
    def verify_aggregate_signature(
        self,
        message_hash: str,
        aggregate: BLSAggregate,
        validator_ids: List[str]
    ) -> bool:
        """
        Verify BLS aggregate signature.
        
        Args:
            message_hash: Original message hash
            aggregate: BLS aggregate signature
            validator_ids: List of validator IDs
            
        Returns:
            True if aggregate signature is valid
        """
        try:
            if not self.signature_verification:
                return True
            
            if not BLS_AVAILABLE:
                raise RuntimeError("BLS library not available")
            
            # Verify aggregate signature
            message_bytes = message_hash.encode('utf-8')
            aggregate_sig = blst.Signature(aggregate.aggregate_signature)
            aggregate_pk = blst.PK(aggregate.aggregate_public_key)
            
            is_valid = aggregate_sig.verify(message_bytes, aggregate_pk)
            
            if is_valid:
                logger.debug(f"BLS aggregate signature verified for {len(validator_ids)} validators")
            else:
                logger.warning(f"BLS aggregate signature verification failed for {len(validator_ids)} validators")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Failed to verify BLS aggregate signature: {e}")
            return False
    
    def verify_individual_signature(
        self,
        message_hash: str,
        signature: BLSSignature
    ) -> bool:
        """
        Verify individual BLS signature.
        
        Args:
            message_hash: Original message hash
            signature: BLS signature to verify
            
        Returns:
            True if signature is valid
        """
        try:
            if not self.signature_verification:
                return True
            
            if not BLS_AVAILABLE:
                raise RuntimeError("BLS library not available")
            
            # Verify signature
            message_bytes = message_hash.encode('utf-8')
            blst_signature = blst.Signature(signature.signature)
            blst_public_key = blst.PK(signature.public_key)
            
            is_valid = blst_signature.verify(message_bytes, blst_public_key)
            
            if is_valid:
                logger.debug(f"BLS signature verified for validator {signature.signer_id}")
            else:
                logger.warning(f"BLS signature verification failed for validator {signature.signer_id}")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Failed to verify BLS signature: {e}")
            return False
    
    def get_validator_info(self, validator_id: str) -> Optional[Dict[str, Any]]:
        """
        Get validator information.
        
        Args:
            validator_id: Validator identifier
            
        Returns:
            Validator information or None
        """
        try:
            with self.lock:
                key_pair = self.validator_keys.get(validator_id)
                if not key_pair:
                    return None
                
                return {
                    'validator_id': validator_id,
                    'public_key': key_pair.public_key.hex(),
                    'created_at': key_pair.created_at.isoformat(),
                    'is_active': validator_id in self.current_validator_set,
                    'total_signatures': len([
                        sig for sig in self.signature_cache.values()
                        if sig.signer_id == validator_id
                    ])
                }
                
        except Exception as e:
            logger.error(f"Failed to get validator info: {e}")
            return None
    
    def get_aggregation_statistics(self) -> Dict[str, Any]:
        """
        Get BLS aggregation statistics.
        
        Returns:
            Statistics
        """
        try:
            with self.lock:
                return {
                    'total_validators': len(self.validator_keys),
                    'active_validators': len(self.current_validator_set),
                    'total_signatures': self.metrics.total_signatures,
                    'total_aggregations': self.metrics.total_aggregations,
                    'avg_signing_time_ms': self.metrics.avg_signing_time * 1000,
                    'avg_aggregation_time_ms': self.metrics.avg_aggregation_time * 1000,
                    'compression_ratio': self.metrics.compression_ratio,
                    'aggregation_threshold': self.aggregation_threshold,
                    'signature_cache_size': len(self.signature_cache),
                    'aggregate_cache_size': len(self.aggregate_cache),
                    'bls_available': BLS_AVAILABLE,
                    'key_derivation_path': self.key_derivation_path,
                    'signature_verification': self.signature_verification,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get aggregation statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def cleanup_expired_cache(self, ttl_hours: int = 24) -> int:
        """
        Clean up expired cache entries.
        
        Args:
            ttl_hours: Time to live in hours
            
        Returns:
            Number of entries cleaned up
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=ttl_hours)
            
            with self.lock:
                # Clean signature cache
                expired_signatures = [
                    key for key, sig in self.signature_cache.items()
                    if sig.timestamp < cutoff_time
                ]
                
                for key in expired_signatures:
                    del self.signature_cache[key]
                
                # Clean aggregate cache
                expired_aggregates = [
                    key for key, agg in self.aggregate_cache.items()
                    if agg.participant_count == 0  # Simple cleanup for demo
                ]
                
                for key in expired_aggregates:
                    del self.aggregate_cache[key]
            
            logger.info(f"Cleaned up {len(expired_signatures) + len(expired_aggregates)} expired cache entries")
            
            return len(expired_signatures) + len(expired_aggregates)
            
        except Exception as e:
            logger.error(f"Failed to cleanup expired cache: {e}")
            return 0
    
    def reset_metrics(self) -> None:
        """Reset BLS aggregation metrics."""
        try:
            with self.lock:
                self.metrics = BLSMetrics()
            
        except Exception as e:
            logger.error(f"Failed to reset metrics: {e}")


def create_bls_validator_aggregation_engine(config: Optional[Dict[str, Any]] = None) -> BLSValidatorAggregationEngine:
    """
    Convenience function to create BLS validator aggregation engine.
    
    Args:
        config: Configuration for BLS aggregation
        
    Returns:
        Initialized BLS aggregation engine
    """
    return BLSValidatorAggregationEngine(config)


def aggregate_validator_signatures(
    message_hash: str,
    validator_ids: List[str],
    validator_keys: Dict[str, BLSKeyPair],
    config: Optional[Dict[str, Any]] = None
) -> BLSAggregate:
    """
    Convenience function to aggregate validator signatures.
    
    Args:
        message_hash: Original message hash
        validator_ids: List of validator IDs
        validator_keys: Validator key pairs
        config: Configuration for BLS aggregation
        
    Returns:
        BLS aggregate signature
    """
    engine = create_bls_validator_aggregation_engine(config)
    
    # Load validator keys
    for validator_id, key_pair in validator_keys.items():
        engine.validator_keys[validator_id] = key_pair
        engine.current_validator_set.add(validator_id)
    
    return engine.aggregate_signatures(message_hash, validator_ids)
