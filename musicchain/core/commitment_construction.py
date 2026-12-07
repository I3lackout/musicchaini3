"""
Commitment Construction - Canonical CBOR Encoding

This implements proper commitment construction for MusicChain protocol:
- Mutation edge representation (not merely ingress)
- Merkleization foundation
- Proof generation support
- Replay verification base
- Canonical lineage tracking

Upgrades from: commitment_hash = tx_hash
To: canonical_commitment = blake3(canonical_cbor(commitment_material))
"""

import hashlib
import json
import time
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass, asdict
import logging

try:
    import cbor2
    CBOR_AVAILABLE = True
except ImportError:
    CBOR_AVAILABLE = False
    logging.warning("cbor2 not available, falling back to JSON encoding")

try:
    import blake3
    BLAKE3_AVAILABLE = True
except ImportError:
    BLAKE3_AVAILABLE = False
    logging.warning("blake3 not available, falling back to SHA-256")

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CommitmentMaterial:
    """Material for constructing canonical commitments."""
    transition_id: str
    input_hash: str
    output_hash: str
    epoch: int
    authority: str
    timestamp: float
    previous_commitment_hash: Optional[str] = None
    additional_data: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class CanonicalCommitment:
    """Canonical commitment with hash and material."""
    commitment_hash: str
    commitment_material: CommitmentMaterial
    canonical_encoding: bytes
    encoding_method: str
    hash_method: str


class CommitmentConstructor:
    """
    Constructs canonical commitments for MusicChain protocol.
    
    Provides deterministic commitment construction that represents
    mutation edges rather than just ingress transactions.
    """
    
    def __init__(self, use_blake3: bool = True, use_cbor: bool = True):
        """
        Initialize commitment constructor.
        
        Args:
            use_blake3: Use BLAKE3 hashing if available
            use_cbor: Use CBOR encoding if available
        """
        self.use_blake3 = use_blake3 and BLAKE3_AVAILABLE
        self.use_cbor = use_cbor and CBOR_AVAILABLE
        
        if self.use_blake3:
            logger.info("Using BLAKE3 for commitment hashing")
        else:
            logger.info("Using SHA-256 for commitment hashing")
            
        if self.use_cbor:
            logger.info("Using CBOR for canonical encoding")
        else:
            logger.info("Using JSON for canonical encoding")
    
    def construct_commitment(
        self,
        transition_id: str,
        input_hash: str,
        output_hash: str,
        epoch: int,
        authority: str,
        previous_commitment_hash: Optional[str] = None,
        additional_data: Optional[Dict[str, Any]] = None
    ) -> CanonicalCommitment:
        """
        Construct a canonical commitment.
        
        Args:
            transition_id: ID of the transition
            input_hash: Hash of canonical input
            output_hash: Hash of canonical output
            epoch: Symbolic execution epoch
            authority: Authority that executed the transition
            previous_commitment_hash: Hash of previous commitment in chain
            additional_data: Optional additional data to include
            
        Returns:
            CanonicalCommitment object
        """
        try:
            # Create commitment material
            material = CommitmentMaterial(
                transition_id=transition_id,
                input_hash=input_hash,
                output_hash=output_hash,
                epoch=epoch,
                authority=authority,
                timestamp=time.time(),
                previous_commitment_hash=previous_commitment_hash,
                additional_data=additional_data
            )
            
            # Create canonical encoding
            canonical_encoding = self._create_canonical_encoding(material)
            
            # Compute commitment hash
            commitment_hash = self._compute_commitment_hash(canonical_encoding)
            
            return CanonicalCommitment(
                commitment_hash=commitment_hash,
                commitment_material=material,
                canonical_encoding=canonical_encoding,
                encoding_method="cbor" if self.use_cbor else "json",
                hash_method="blake3" if self.use_blake3 else "sha256"
            )
            
        except Exception as e:
            logger.error(f"Failed to construct commitment: {e}")
            raise
    
    def verify_commitment(
        self,
        commitment: CanonicalCommitment
    ) -> bool:
        """
        Verify a canonical commitment.
        
        Args:
            commitment: The commitment to verify
            
        Returns:
            True if commitment is valid, False otherwise
        """
        try:
            # Recompute canonical encoding
            expected_encoding = self._create_canonical_encoding(commitment.commitment_material)
            
            # Recompute commitment hash
            expected_hash = self._compute_commitment_hash(expected_encoding)
            
            # Verify encoding matches
            if expected_encoding != commitment.canonical_encoding:
                logger.warning("Canonical encoding mismatch")
                return False
            
            # Verify hash matches
            if expected_hash != commitment.commitment_hash:
                logger.warning("Commitment hash mismatch")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify commitment: {e}")
            return False
    
    def create_commitment_chain(
        self,
        commitments: list[CanonicalCommitment]
    ) -> Dict[str, Any]:
        """
        Create a chain of commitments with verification.
        
        Args:
            commitments: List of commitments to chain
            
        Returns:
            Chain information with verification status
        """
        try:
            chain_info = {
                "total_commitments": len(commitments),
                "chain_valid": True,
                "commitments": [],
                "chain_hash": None
            }
            
            previous_hash = None
            
            for i, commitment in enumerate(commitments):
                # Verify each commitment
                is_valid = self.verify_commitment(commitment)
                
                # Check previous hash linkage
                if previous_hash is not None:
                    expected_previous = commitment.commitment_material.previous_commitment_hash
                    if expected_previous != previous_hash:
                        chain_info["chain_valid"] = False
                        logger.warning(f"Commitment {i} has incorrect previous hash")
                
                commitment_info = {
                    "index": i,
                    "commitment_hash": commitment.commitment_hash,
                    "transition_id": commitment.commitment_material.transition_id,
                    "epoch": commitment.commitment_material.epoch,
                    "authority": commitment.commitment_material.authority,
                    "is_valid": is_valid,
                    "previous_hash": commitment.commitment_material.previous_commitment_hash
                }
                
                chain_info["commitments"].append(commitment_info)
                previous_hash = commitment.commitment_hash
            
            # Compute chain hash (hash of all commitment hashes concatenated)
            if commitments:
                all_hashes = "".join(c.commitment_hash for c in commitments)
                if self.use_blake3:
                    chain_info["chain_hash"] = blake3.blake3(all_hashes.encode()).hexdigest()
                else:
                    chain_info["chain_hash"] = hashlib.sha256(all_hashes.encode()).hexdigest()
            
            return chain_info
            
        except Exception as e:
            logger.error(f"Failed to create commitment chain: {e}")
            return {
                "total_commitments": len(commitments),
                "chain_valid": False,
                "error": str(e)
            }
    
    def _create_canonical_encoding(self, material: CommitmentMaterial) -> bytes:
        """Create canonical encoding of commitment material."""
        try:
            # Convert to dictionary for encoding
            material_dict = asdict(material)
            
            # Sort dictionary keys for canonical ordering
            if self.use_cbor:
                # CBOR with canonical ordering
                return cbor2.dumps(
                    material_dict,
                    canonical=True,
                    sort_keys=True
                )
            else:
                # JSON with sorted keys as fallback
                return json.dumps(
                    material_dict,
                    sort_keys=True,
                    separators=(',', ':'),
                    ensure_ascii=False
                ).encode('utf-8')
                
        except Exception as e:
            logger.error(f"Failed to create canonical encoding: {e}")
            raise
    
    def _compute_commitment_hash(self, canonical_encoding: bytes) -> str:
        """Compute commitment hash from canonical encoding."""
        try:
            if self.use_blake3:
                return blake3.blake3(canonical_encoding).hexdigest()
            else:
                return hashlib.sha256(canonical_encoding).hexdigest()
                
        except Exception as e:
            logger.error(f"Failed to compute commitment hash: {e}")
            raise


# Global commitment constructor
_commitment_constructor = CommitmentConstructor()


def get_commitment_constructor() -> CommitmentConstructor:
    """Get global commitment constructor instance."""
    return _commitment_constructor


def construct_commitment(
    transition_id: str,
    input_hash: str,
    output_hash: str,
    epoch: int,
    authority: str,
    previous_commitment_hash: Optional[str] = None,
    additional_data: Optional[Dict[str, Any]] = None
) -> CanonicalCommitment:
    """
    Construct a canonical commitment using global constructor.
    
    Args:
        transition_id: ID of the transition
        input_hash: Hash of canonical input
        output_hash: Hash of canonical output
        epoch: Symbolic execution epoch
        authority: Authority that executed the transition
        previous_commitment_hash: Hash of previous commitment in chain
        additional_data: Optional additional data to include
        
    Returns:
        CanonicalCommitment object
    """
    return _commitment_constructor.construct_commitment(
        transition_id=transition_id,
        input_hash=input_hash,
        output_hash=output_hash,
        epoch=epoch,
        authority=authority,
        previous_commitment_hash=previous_commitment_hash,
        additional_data=additional_data
    )


def verify_commitment(commitment: CanonicalCommitment) -> bool:
    """Verify a canonical commitment using global constructor."""
    return _commitment_constructor.verify_commitment(commitment)


def create_commitment_chain(commitments: list[CanonicalCommitment]) -> Dict[str, Any]:
    """Create a chain of commitments using global constructor."""
    return _commitment_constructor.create_commitment_chain(commitments)
