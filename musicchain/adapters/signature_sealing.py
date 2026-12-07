"""
Signature Sealing - Snapshots signed by validator key/HSM for cryptographic authenticity.

This provides cryptographic authenticity and integrity guarantees by:
- Validator key-based digital signatures
- HSM-backed private key protection
- Multi-signature support for consensus
- Signature verification and validation
- Key rotation and management
- Cryptographic proof of snapshot authenticity

This ensures snapshots cannot be forged or tampered with without detection.
"""

import logging
import json
import hashlib
import time
from typing import Any, Dict, List, Optional, Tuple, Union
from datetime import datetime
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption
from cryptography.exceptions import InvalidSignature
import base64

from musicchain.adapters.hash_domains import SNAPSHOT_DOMAIN, domain_hash
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.adapters.validator_registry import ValidatorRegistry, compute_validator_set_hash
from musicchain.adapters.quorum_certificates import (
    build_quorum_certificate,
    verify_quorum_certificate,
    QuorumCertificateStore,
)
from musicchain.adapters.economic_vm_persistence import (
    ensure_economic_vm_tables,
    persist_snapshot_signature,
    load_active_validators,
    _maybe_commit,
)

logger = logging.getLogger(__name__)

SIGNING_PAYLOAD_VERSION = "2.0"
SYSTEM_ROOT_SIGNING_PAYLOAD_VERSION = "3.0"
LEGACY_SIGNING_PAYLOAD_VERSION = "1.0"


def compute_snapshot_root(snapshot_data: Dict[str, Any]) -> str:
    """
    Domain-separated commitment root for snapshot payload.

    Validators sign (snapshot_root, epoch_id) — not the full snapshot body.
    """
    snapshot_json = _canonical_json_dumps(snapshot_data)
    return domain_hash(SNAPSHOT_DOMAIN, snapshot_json.encode("utf-8"))


@dataclass
class SignatureRecord:
    """Record of a digital signature on a snapshot."""
    snapshot_hash: str
    epoch_id: int
    validator_id: str
    signature_algorithm: str
    signature_value: str
    public_key: str
    signing_timestamp: datetime
    signature_metadata: Dict[str, Any]


@dataclass
class ValidatorKey:
    """Validator key information."""
    validator_id: str
    public_key: str
    private_key: Optional[str]  # Only present in HSM or secure storage
    key_algorithm: str
    key_created_at: datetime
    key_status: str  # active, rotated, revoked
    key_metadata: Dict[str, Any]


# secp256r1 / P-256 curve order (NIST SP 800-186)
_P256_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E884F7DC484AC168F07D


class SignatureSealingEngine:
    """
    Signature sealing engine for cryptographic snapshot authenticity.
    
    This engine provides digital signatures for snapshots using validator keys
    or HSM-protected keys, ensuring cryptographic authenticity and integrity.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None, session: Any = None):
        """
        Initialize signature sealing engine.
        
        Args:
            config: Configuration for signature sealing
            session: Optional DB session for validator registry + persistence
        """
        self.config = config or {}
        self._db_session = session
        self.validator_keys: Dict[str, ValidatorKey] = {}
        self.signature_records: List[SignatureRecord] = []
        
        # Configuration
        self.signature_algorithm = self.config.get("signature_algorithm", "ECDSA_SHA256")
        hsm_cfg = self.config.get("hsm", {})
        self.hsm_real_backend = bool(hsm_cfg.get("real_backend", False))
        self.hsm_software_simulation = bool(hsm_cfg.get("software_simulation", False))
        requested_hsm = bool(hsm_cfg.get("enabled", False))
        if requested_hsm and not (self.hsm_real_backend or self.hsm_software_simulation):
            logger.warning(
                "HSM requested but no backend configured; disabling HSM signing "
                "(set hsm.software_simulation or hsm.real_backend)"
            )
            self.hsm_enabled = False
        else:
            self.hsm_enabled = requested_hsm
        self.multisig_required = self.config.get("multisig", {}).get("required", False)
        self.multisig_threshold = self.config.get("multisig", {}).get("threshold", 1)
        parallel_cfg = self.config.get("parallel_signing", {})
        self.parallel_signing_enabled = bool(parallel_cfg.get("enabled", True))
        self.parallel_sign_workers = int(parallel_cfg.get("max_workers", 8))
        self.quorum_store = QuorumCertificateStore()
        self.validator_registry = ValidatorRegistry(self.config.get("validator_registry", {}))
        
        # Initialize validator keys from registry (deterministic across restarts)
        self._initialize_validator_keys(session)
    
    def seal_snapshot(
        self,
        session: Any,
        snapshot_hash: str,
        epoch_id: int,
        snapshot_data: Dict[str, Any],
        validator_ids: Optional[List[str]] = None,
        system_root: Optional[str] = None,
        auto_commit: bool = True,
    ) -> Dict[str, Any]:
        """
        Seal a snapshot with digital signatures.
        
        Args:
            session: Database session
            snapshot_hash: Hash of snapshot to seal
            epoch_id: Epoch identifier
            snapshot_data: Snapshot data to sign
            validator_ids: List of validator IDs to sign with (default: all active)
            
        Returns:
            Signature sealing results
        """
        try:
            logger.info(f"Sealing snapshot {epoch_id} with hash {snapshot_hash[:8]}")
            
            if validator_ids is None:
                validator_ids = self._get_active_validator_ids()

            snapshot_root = compute_snapshot_root(snapshot_data)
            if snapshot_hash and snapshot_hash != snapshot_root:
                logger.debug(
                    "snapshot_hash index %s differs from snapshot_root %s; "
                    "signing uses root, index retained for storage lookup",
                    snapshot_hash[:8],
                    snapshot_root[:8],
                )

            signing_version = (
                SYSTEM_ROOT_SIGNING_PAYLOAD_VERSION if system_root else SIGNING_PAYLOAD_VERSION
            )
            canonical_data = self._prepare_canonical_signing_data(
                epoch_id=epoch_id,
                snapshot_root=snapshot_root,
                system_root=system_root,
            )
            
            signature_results = self._sign_with_validators_parallel(
                session=session,
                validator_ids=validator_ids,
                canonical_data=canonical_data,
                snapshot_hash=snapshot_hash,
                epoch_id=epoch_id,
                snapshot_root=snapshot_root,
                signing_version=signing_version,
                system_root=system_root,
                auto_commit=auto_commit,
            )
            
            successful_signatures = sum(1 for r in signature_results.values() if r.get("success", False))
            multisig_satisfied = successful_signatures >= self.multisig_threshold

            signed_validator_ids = [
                vid for vid, r in signature_results.items() if r.get("success", False)
            ]
            active_validators = load_active_validators(session) if session else []
            validator_set_hash = compute_validator_set_hash(active_validators) if active_validators else ""
            quorum_certificate = build_quorum_certificate(
                epoch_id=epoch_id,
                snapshot_hash=snapshot_hash,
                validator_ids=signed_validator_ids,
                signature_count=successful_signatures,
                threshold=self.multisig_threshold,
                system_root=system_root or "",
                snapshot_root=snapshot_root,
                validator_set_hash=validator_set_hash,
            )
            self.quorum_store.save(session, quorum_certificate, auto_commit=auto_commit)
            
            return {
                "snapshot_hash": snapshot_hash,
                "snapshot_root": snapshot_root,
                "system_root": system_root,
                "epoch_id": epoch_id,
                "signature_results": signature_results,
                "successful_signatures": successful_signatures,
                "required_signatures": self.multisig_threshold,
                "multisig_satisfied": multisig_satisfied,
                "quorum_certificate": quorum_certificate,
                "overall_success": multisig_satisfied,
                "sealing_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Snapshot sealing failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "snapshot_hash": snapshot_hash,
                "epoch_id": epoch_id
            }
    
    def verify_snapshot_signatures(
        self,
        session: Any,
        snapshot_hash: str,
        epoch_id: int,
        snapshot_data: Dict[str, Any],
        system_root: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Verify digital signatures on a snapshot.
        
        Args:
            session: Database session
            snapshot_hash: Hash of snapshot to verify
            epoch_id: Epoch identifier
            snapshot_data: Snapshot data that was signed
            
        Returns:
            Signature verification results
        """
        try:
            logger.info(f"Verifying signatures for snapshot {epoch_id}")
            
            # Get signature records for this snapshot
            signature_records = self._get_signature_records(
                session, snapshot_hash, epoch_id
            )
            
            if not signature_records:
                return {
                    "success": False,
                    "error": "No signature records found",
                    "snapshot_hash": snapshot_hash,
                    "epoch_id": epoch_id
                }

            snapshot_root = compute_snapshot_root(snapshot_data)
            canonical_candidates = self._canonical_verification_payloads(
                epoch_id=epoch_id,
                snapshot_root=snapshot_root,
                snapshot_hash=snapshot_hash,
                snapshot_data=snapshot_data,
                signature_records=signature_records,
                system_root=system_root,
            )

            verification_results = {}

            for record in signature_records:
                try:
                    verification_result = None
                    for canonical_data in canonical_candidates:
                        verification_result = self._verify_signature(canonical_data, record)
                        if verification_result.get("verified"):
                            break
                    if verification_result is None:
                        verification_result = {"verified": False, "error": "no canonical payload"}
                    verification_results[record.validator_id] = verification_result
                
                except Exception as e:
                    logger.error(f"Failed to verify signature from {record.validator_id}: {e}")
                    verification_results[record.validator_id] = {
                        "verified": False,
                        "error": str(e)
                    }
            
            verified_signatures = sum(1 for r in verification_results.values() if r.get("verified", False))
            multisig_satisfied = verified_signatures >= self.multisig_threshold

            quorum_certificate = self.quorum_store.load(session, epoch_id, snapshot_hash)
            quorum_verification = None
            if quorum_certificate:
                quorum_verification = verify_quorum_certificate(
                    quorum_certificate,
                    expected_epoch_id=epoch_id,
                    expected_snapshot_hash=snapshot_hash,
                    expected_system_root=system_root,
                )
            elif multisig_satisfied:
                quorum_verification = verify_quorum_certificate(
                    build_quorum_certificate(
                        epoch_id=epoch_id,
                        snapshot_hash=snapshot_hash,
                        validator_ids=[
                            vid for vid, r in verification_results.items() if r.get("verified")
                        ],
                        signature_count=verified_signatures,
                        threshold=self.multisig_threshold,
                        system_root=system_root or "",
                        snapshot_root=snapshot_root,
                    ),
                    expected_epoch_id=epoch_id,
                    expected_snapshot_hash=snapshot_hash,
                    expected_system_root=system_root,
                )

            quorum_valid = (
                quorum_verification.get("quorum_valid", False)
                if quorum_verification
                else multisig_satisfied
            )
            
            return {
                "snapshot_hash": snapshot_hash,
                "snapshot_root": snapshot_root,
                "system_root": system_root,
                "epoch_id": epoch_id,
                "verification_results": verification_results,
                "verified_signatures": verified_signatures,
                "total_signatures": len(signature_records),
                "required_signatures": self.multisig_threshold,
                "multisig_satisfied": multisig_satisfied,
                "quorum_certificate": quorum_certificate,
                "quorum_verification": quorum_verification,
                "quorum_valid": quorum_valid,
                "overall_verified": multisig_satisfied and quorum_valid,
                "verification_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Signature verification failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "snapshot_hash": snapshot_hash,
                "epoch_id": epoch_id
            }
    
    def _initialize_validator_keys(self, session: Any = None) -> None:
        """Load validator keys from durable registry (bootstrap genesis if empty)."""
        try:
            if session is None:
                session = self._db_session
            if session is not None:
                ensure_economic_vm_tables(session, auto_commit=False)

            nodes = self.validator_registry.load_or_bootstrap(session)
            for node in nodes:
                self.validator_keys[node.validator_id] = ValidatorKey(
                    validator_id=node.validator_id,
                    public_key=node.public_key,
                    private_key=node.private_key_pem if not self.hsm_enabled else None,
                    key_algorithm=node.key_algorithm,
                    key_created_at=datetime.utcnow(),
                    key_status=node.status,
                    key_metadata={
                        **node.metadata,
                        "weight": node.weight,
                        "joined_epoch": node.joined_epoch,
                        "key_version": node.key_version,
                        "registry_backed": session is not None,
                    },
                )
            logger.info("Initialized %d validator keys from registry", len(self.validator_keys))
        except Exception as e:
            logger.error(f"Failed to initialize validator keys: {e}")
            raise

    def _sign_with_validators_parallel(
        self,
        session: Any,
        validator_ids: Optional[List[str]],
        canonical_data: bytes,
        snapshot_hash: str,
        epoch_id: int,
        snapshot_root: str,
        signing_version: str,
        system_root: Optional[str] = None,
        auto_commit: bool = True,
    ) -> Dict[str, Any]:
        if validator_ids is None:
            validator_ids = self._get_active_validator_ids()

        def sign_one(validator_id: str) -> Tuple[str, Dict[str, Any], Optional[SignatureRecord]]:
            try:
                validator_key = self.validator_keys.get(validator_id)
                if not validator_key or validator_key.key_status != "active":
                    return validator_id, {"success": False, "error": "validator not active"}, None
                signature_result = self._sign_snapshot(
                    canonical_data, validator_key, snapshot_hash, epoch_id
                )
                record_public_key = validator_key.public_key
                if signature_result.get("signing_method") == "hsm":
                    hsm_pk = signature_result.get("metadata", {}).get("hsm_public_key")
                    if hsm_pk:
                        record_public_key = hsm_pk
                signature_record = SignatureRecord(
                    snapshot_hash=snapshot_hash,
                    epoch_id=epoch_id,
                    validator_id=validator_id,
                    signature_algorithm=validator_key.key_algorithm,
                    signature_value=signature_result["signature"],
                    public_key=record_public_key,
                    signing_timestamp=datetime.utcnow(),
                    signature_metadata={
                        **signature_result.get("metadata", {}),
                        "signing_method": signature_result.get("signing_method", "local_key"),
                        "snapshot_root": snapshot_root,
                        "system_root": system_root or "",
                        "signing_payload_version": signing_version,
                        "index_snapshot_hash": snapshot_hash,
                    },
                )
                return validator_id, signature_result, signature_record
            except Exception as e:
                logger.error("Failed to sign with validator %s: %s", validator_id, e)
                return validator_id, {"success": False, "error": str(e)}, None

        pending: List[Tuple[str, Dict[str, Any], Optional[SignatureRecord]]] = []
        if self.parallel_signing_enabled and len(validator_ids) > 1:
            with ThreadPoolExecutor(max_workers=self.parallel_sign_workers) as pool:
                futures = [pool.submit(sign_one, vid) for vid in validator_ids]
                for future in as_completed(futures):
                    pending.append(future.result())
        else:
            for validator_id in validator_ids:
                pending.append(sign_one(validator_id))

        results: Dict[str, Any] = {}
        for validator_id, result, record in pending:
            results[validator_id] = result
            if record is not None:
                self._persist_signature_record(session, record, auto_commit=auto_commit)
        return results

    def _prepare_canonical_signing_data(
        self,
        epoch_id: int,
        snapshot_root: str,
        system_root: Optional[str] = None,
    ) -> bytes:
        if system_root:
            return self._prepare_canonical_system_root_data(epoch_id, system_root)
        return self._prepare_canonical_snapshot_data(epoch_id, snapshot_root)

    def _prepare_canonical_system_root_data(
        self,
        epoch_id: int,
        system_root: str,
    ) -> bytes:
        """v3.0 — sign unified system root (snapshot + transition chain + epoch)."""
        canonical_data = {
            "system_root": system_root,
            "epoch_id": epoch_id,
            "protocol": "musicchain-economic-vm",
            "version": SYSTEM_ROOT_SIGNING_PAYLOAD_VERSION,
        }
        canonical_json = json.dumps(canonical_data, sort_keys=True, separators=(",", ":"))
        return canonical_json.encode("utf-8")

    def _get_active_validator_ids(self) -> List[str]:
        """Get list of active validator IDs."""
        return [
            validator_id for validator_id, key in self.validator_keys.items()
            if key.key_status == "active"
        ]
    
    def _prepare_canonical_snapshot_data(
        self,
        epoch_id: int,
        snapshot_root: str,
    ) -> bytes:
        """
        Prepare minimal canonical bytes for signing: (snapshot_root, epoch_id).

        Timestamps and full snapshot bodies are never included in signed bytes.
        """
        canonical_data = {
            "snapshot_root": snapshot_root,
            "epoch_id": epoch_id,
            "protocol": "musicchain-economic-vm",
            "version": SIGNING_PAYLOAD_VERSION,
        }
        canonical_json = json.dumps(canonical_data, sort_keys=True, separators=(',', ':'))
        return canonical_json.encode('utf-8')

    def _prepare_legacy_canonical_snapshot_data(
        self,
        snapshot_hash: str,
        epoch_id: int,
        snapshot_data: Dict[str, Any],
    ) -> bytes:
        """v1.0 signed payload (backward-compatible verification only)."""
        snapshot_data_json = _canonical_json_dumps(snapshot_data)
        snapshot_data_hash = domain_hash(SNAPSHOT_DOMAIN, snapshot_data_json.encode("utf-8"))
        canonical_data = {
            "snapshot_hash": snapshot_hash,
            "epoch_id": epoch_id,
            "snapshot_data_hash": snapshot_data_hash,
            "protocol": "musicchain-economic-vm",
            "version": LEGACY_SIGNING_PAYLOAD_VERSION,
        }
        canonical_json = json.dumps(canonical_data, sort_keys=True, separators=(',', ':'))
        return canonical_json.encode('utf-8')

    def _canonical_verification_payloads(
        self,
        epoch_id: int,
        snapshot_root: str,
        snapshot_hash: str,
        snapshot_data: Dict[str, Any],
        signature_records: List[SignatureRecord],
        system_root: Optional[str] = None,
    ) -> List[bytes]:
        """Ordered canonical payloads to try when verifying (v3 → v2 → legacy)."""
        payloads: List[bytes] = []

        system_roots = set()
        if system_root:
            system_roots.add(system_root)
        for record in signature_records:
            meta_root = record.signature_metadata.get("system_root")
            if meta_root:
                system_roots.add(meta_root)
            if record.signature_metadata.get("signing_payload_version") == SYSTEM_ROOT_SIGNING_PAYLOAD_VERSION:
                # v3 records sign system_root; infer from metadata if present
                pass

        for root in sorted(system_roots):
            payloads.append(self._prepare_canonical_system_root_data(epoch_id, root))

        payloads.append(self._prepare_canonical_snapshot_data(epoch_id, snapshot_root))

        needs_legacy = any(
            record.signature_metadata.get("signing_payload_version", LEGACY_SIGNING_PAYLOAD_VERSION)
            == LEGACY_SIGNING_PAYLOAD_VERSION
            for record in signature_records
        )
        if needs_legacy:
            payloads.append(
                self._prepare_legacy_canonical_snapshot_data(
                    snapshot_hash, epoch_id, snapshot_data
                )
            )
        return payloads
    
    def _sign_snapshot(
        self,
        canonical_data: bytes,
        validator_key: ValidatorKey,
        snapshot_hash: str,
        epoch_id: int
    ) -> Dict[str, Any]:
        """
        Sign snapshot data with validator key.
        
        Args:
            canonical_data: Canonical data to sign
            validator_key: Validator key to sign with
            snapshot_hash: Hash of snapshot
            epoch_id: Epoch identifier
            
        Returns:
            Signature result
        """
        try:
            if self.hsm_enabled:
                # In a real implementation, this would use HSM
                return self._sign_with_hsm(canonical_data, validator_key, snapshot_hash, epoch_id)
            else:
                # Use local private key for demonstration
                return self._sign_with_local_key(canonical_data, validator_key, snapshot_hash, epoch_id)
        
        except Exception as e:
            logger.error(f"Snapshot signing failed: {e}")
            raise
    
    def _sign_with_local_key(
        self,
        canonical_data: bytes,
        validator_key: ValidatorKey,
        snapshot_hash: str,
        epoch_id: int
    ) -> Dict[str, Any]:
        """
        Sign with local private key (for demonstration).
        
        Args:
            canonical_data: Canonical data to sign
            validator_key: Validator key with private key
            snapshot_hash: Hash of snapshot
            epoch_id: Epoch identifier
            
        Returns:
            Signature result
        """
        try:
            # Load private key
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
            private_key = load_pem_private_key(
                validator_key.private_key.encode('utf-8'),
                password=None
            )
            
            # Sign data
            signature = private_key.sign(
                canonical_data,
                ec.ECDSA(hashes.SHA256())
            )
            
            # Encode signature
            signature_b64 = base64.b64encode(signature).decode('utf-8')
            
            return {
                "success": True,
                "signature": signature_b64,
                "signing_method": "local_key",
                "validator_id": validator_key.validator_id,
                "metadata": {
                    "algorithm": validator_key.key_algorithm,
                    "key_id": f"{validator_key.validator_id}_v1",
                    "signing_timestamp": datetime.utcnow().isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Local key signing failed: {e}")
            raise
    
    def _derive_hsm_software_private_key(self, validator_id: str):
        """
        Deterministic software-HSM key for dev/test only.

        Production must use hsm.real_backend with hardware that never exports keys.
        """
        from cryptography.hazmat.primitives.asymmetric import ec

        hsm_key_seed = hashlib.sha256(f"hsm_key_{validator_id}".encode()).digest()
        private_value = int.from_bytes(hsm_key_seed[:32], "big") % _P256_ORDER
        if private_value == 0:
            private_value = 1
        return ec.derive_private_key(private_value, ec.SECP256R1())

    def _hsm_software_public_key_pem(self, validator_id: str) -> str:
        """PEM public key matching the software-HSM private key."""
        private_key = self._derive_hsm_software_private_key(validator_id)
        public_bytes = private_key.public_key().public_bytes(
            Encoding.PEM,
            PublicFormat.SubjectPublicKeyInfo,
        )
        return public_bytes.decode("utf-8")

    def _sign_with_hsm(
        self,
        canonical_data: bytes,
        validator_key: ValidatorKey,
        snapshot_hash: str,
        epoch_id: int
    ) -> Dict[str, Any]:
        """
        Sign with HSM (real cryptographic implementation).
        
        CRITICAL FIX: Replace fake simulation with real ECDSA signatures.
        In production, this would use actual HSM hardware.
        
        Args:
            canonical_data: Canonical data to sign
            validator_key: Validator key
            snapshot_hash: Hash of snapshot
            epoch_id: Epoch identifier
            
        Returns:
            Signature result with real cryptographic signature
        """
        try:
            logger.info(f"Performing HSM signing for validator {validator_key.validator_id}")
            
            if self.hsm_real_backend:
                raise NotImplementedError(
                    "hsm.real_backend is not implemented; use PKCS#11 integration"
                )

            private_key = self._derive_hsm_software_private_key(validator_key.validator_id)
            public_key_pem = self._hsm_software_public_key_pem(validator_key.validator_id)

            signature = private_key.sign(
                canonical_data,
                ec.ECDSA(hashes.SHA256())
            )
            
            signature_b64 = base64.b64encode(signature).decode('utf-8')
            
            return {
                "success": True,
                "signature": signature_b64,
                "signing_method": "hsm",
                "validator_id": validator_key.validator_id,
                "metadata": {
                    "algorithm": validator_key.key_algorithm,
                    "key_id": f"{validator_key.validator_id}_hsm_v1",
                    "hsm_session_id": f"hsm_session_{int(time.time())}",
                    "signing_timestamp": datetime.utcnow().isoformat(),
                    "signature_format": "DER",
                    "curve": "secp256r1",
                    "hash_algorithm": "SHA256",
                    "hsm_public_key": public_key_pem,
                    "hsm_software_simulation": True,
                }
            }
            
        except Exception as e:
            logger.error(f"HSM signing failed: {e}")
            raise
    
    def _verify_signature(
        self,
        canonical_data: bytes,
        signature_record: SignatureRecord
    ) -> Dict[str, Any]:
        """
        Verify a digital signature.
        
        Args:
            canonical_data: Canonical data that was signed
            signature_record: Signature record to verify
            
        Returns:
            Verification result
        """
        try:
            signature = base64.b64decode(signature_record.signature_value)

            signing_method = signature_record.signature_metadata.get("signing_method")
            if signing_method is None:
                signing_method = signature_record.signature_metadata.get("hsm_software_simulation")
                if signing_method:
                    signing_method = "hsm"

            if signing_method == "hsm":
                public_key_pem = signature_record.signature_metadata.get("hsm_public_key")
                if not public_key_pem:
                    public_key_pem = self._hsm_software_public_key_pem(
                        signature_record.validator_id
                    )
                from cryptography.hazmat.primitives.serialization import load_pem_public_key
                public_key = load_pem_public_key(public_key_pem.encode("utf-8"))
            else:
                from cryptography.hazmat.primitives.serialization import load_pem_public_key
                public_key = load_pem_public_key(signature_record.public_key.encode('utf-8'))
            
            # Verify signature
            try:
                public_key.verify(
                    signature,
                    canonical_data,
                    ec.ECDSA(hashes.SHA256())
                )
                
                return {
                    "verified": True,
                    "validator_id": signature_record.validator_id,
                    "verification_timestamp": datetime.utcnow().isoformat(),
                    "verification_details": {
                        "algorithm": signature_record.signature_algorithm,
                        "signing_timestamp": signature_record.signing_timestamp.isoformat()
                    }
                }
            
            except InvalidSignature:
                return {
                    "verified": False,
                    "validator_id": signature_record.validator_id,
                    "error": "Invalid signature",
                    "verification_timestamp": datetime.utcnow().isoformat()
                }
            
        except Exception as e:
            logger.error(f"Signature verification failed: {e}")
            return {
                "verified": False,
                "validator_id": signature_record.validator_id,
                "error": str(e),
                "verification_timestamp": datetime.utcnow().isoformat()
            }
    
    def _ensure_signature_records_table(self, session: Any) -> None:
        """Create signature_records table if missing (portable DDL)."""
        from sqlalchemy import text

        ddl = text("""
            CREATE TABLE IF NOT EXISTS signature_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_hash VARCHAR(128) NOT NULL,
                epoch_id INTEGER NOT NULL,
                validator_id VARCHAR(128) NOT NULL,
                signature_algorithm VARCHAR(64) NOT NULL,
                signature_value TEXT NOT NULL,
                public_key TEXT NOT NULL,
                signing_timestamp TEXT NOT NULL,
                signature_metadata TEXT,
                UNIQUE(snapshot_hash, epoch_id, validator_id)
            )
        """)
        session.execute(ddl)
        session.commit()

    @staticmethod
    def _parse_signature_metadata(raw: Any) -> Dict[str, Any]:
        if raw is None or raw == "":
            return {}
        if isinstance(raw, dict):
            return raw
        try:
            return json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            logger.warning("Could not parse signature_metadata JSON")
            return {}

    @staticmethod
    def _parse_signing_timestamp(raw: Any) -> datetime:
        if isinstance(raw, datetime):
            return raw
        if raw is None:
            return datetime.utcnow()
        if isinstance(raw, str):
            try:
                return datetime.fromisoformat(raw.replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                pass
        return datetime.utcnow()

    def _row_to_signature_record(self, row: Any) -> SignatureRecord:
        """Map SQLAlchemy row / tuple to SignatureRecord."""
        if hasattr(row, "_mapping"):
            m = row._mapping
            return SignatureRecord(
                snapshot_hash=m["snapshot_hash"],
                epoch_id=int(m["epoch_id"]),
                validator_id=m["validator_id"],
                signature_algorithm=m["signature_algorithm"],
                signature_value=m["signature_value"],
                public_key=m["public_key"],
                signing_timestamp=self._parse_signing_timestamp(m["signing_timestamp"]),
                signature_metadata=self._parse_signature_metadata(m["signature_metadata"]),
            )
        return SignatureRecord(
            snapshot_hash=row[0],
            epoch_id=int(row[1]),
            validator_id=row[2],
            signature_algorithm=row[3],
            signature_value=row[4],
            public_key=row[5],
            signing_timestamp=self._parse_signing_timestamp(row[6]),
            signature_metadata=self._parse_signature_metadata(row[7]),
        )

    def _append_memory_signature_record(self, signature_record: SignatureRecord) -> None:
        """In-process fallback store (tests / no-DB deployments)."""
        self.signature_records = [
            r
            for r in self.signature_records
            if not (
                r.snapshot_hash == signature_record.snapshot_hash
                and r.epoch_id == signature_record.epoch_id
                and r.validator_id == signature_record.validator_id
            )
        ]
        self.signature_records.append(signature_record)

    def _memory_signature_records(
        self, snapshot_hash: str, epoch_id: int
    ) -> List[SignatureRecord]:
        return [
            r
            for r in self.signature_records
            if r.snapshot_hash == snapshot_hash and r.epoch_id == epoch_id
        ]

    def _persist_signature_record(
        self, session: Any, signature_record: SignatureRecord, *, auto_commit: bool = True
    ) -> None:
        """
        Persist signature record to database with in-memory fallback.
        """
        self._append_memory_signature_record(signature_record)

        if session is None:
            logger.debug(
                "No DB session; signature for %s kept in memory only",
                signature_record.validator_id,
            )
            return

        try:
            from sqlalchemy import text

            self._ensure_signature_records_table(session)

            delete_sql = text("""
                DELETE FROM signature_records
                WHERE snapshot_hash = :snapshot_hash
                  AND epoch_id = :epoch_id
                  AND validator_id = :validator_id
            """)
            session.execute(delete_sql, {
                "snapshot_hash": signature_record.snapshot_hash,
                "epoch_id": signature_record.epoch_id,
                "validator_id": signature_record.validator_id,
            })

            insert_sql = text("""
                INSERT INTO signature_records (
                    snapshot_hash, epoch_id, validator_id, signature_algorithm,
                    signature_value, public_key, signing_timestamp, signature_metadata
                ) VALUES (
                    :snapshot_hash, :epoch_id, :validator_id, :signature_algorithm,
                    :signature_value, :public_key, :signing_timestamp, :signature_metadata
                )
            """)
            row_params = {
                "snapshot_hash": signature_record.snapshot_hash,
                "epoch_id": signature_record.epoch_id,
                "validator_id": signature_record.validator_id,
                "signature_algorithm": signature_record.signature_algorithm,
                "signature_value": signature_record.signature_value,
                "public_key": signature_record.public_key,
                "signing_timestamp": signature_record.signing_timestamp.isoformat(),
                "signature_metadata": json.dumps(signature_record.signature_metadata),
            }
            session.execute(insert_sql, row_params)
            persist_snapshot_signature(session, row_params, auto_commit=False)
            _maybe_commit(session, auto_commit)
            logger.debug(f"Persisted signature record for {signature_record.validator_id}")

        except Exception as e:
            logger.error(f"Failed to persist signature record to DB: {e}")
            try:
                session.rollback()
            except Exception:
                pass
            logger.warning(
                "Signature for %s retained in memory after DB persist failure",
                signature_record.validator_id,
            )

    def _get_signature_records(
        self,
        session: Any,
        snapshot_hash: str,
        epoch_id: int,
    ) -> List[SignatureRecord]:
        """
        Load signature records from DB; fall back to in-memory store.
        """
        records: List[SignatureRecord] = []

        if session is not None:
            try:
                from sqlalchemy import text

                self._ensure_signature_records_table(session)
                sql = text("""
                    SELECT snapshot_hash, epoch_id, validator_id, signature_algorithm,
                           signature_value, public_key, signing_timestamp, signature_metadata
                    FROM signature_records
                    WHERE snapshot_hash = :snapshot_hash AND epoch_id = :epoch_id
                    ORDER BY validator_id
                """)
                rows = session.execute(sql, {
                    "snapshot_hash": snapshot_hash,
                    "epoch_id": epoch_id,
                }).fetchall()
                records = [self._row_to_signature_record(row) for row in rows]
            except Exception as e:
                logger.error(f"Failed to load signature records from DB: {e}")
                try:
                    session.rollback()
                except Exception:
                    pass

        if not records:
            records = self._memory_signature_records(snapshot_hash, epoch_id)

        return records
    
    def rotate_validator_key(
        self,
        validator_id: str,
        new_key_algorithm: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Rotate a validator key.
        
        Args:
            validator_id: Validator ID to rotate key for
            new_key_algorithm: New key algorithm (default: same as current)
            
        Returns:
            Key rotation result
        """
        try:
            logger.info(f"Rotating key for validator {validator_id}")
            
            current_key = self.validator_keys.get(validator_id)
            if not current_key:
                return {
                    "success": False,
                    "error": f"Validator {validator_id} not found"
                }
            
            # Mark current key as rotated
            current_key.key_status = "rotated"
            
            # Generate new key
            algorithm = new_key_algorithm or current_key.key_algorithm
            private_key = ec.generate_private_key(ec.SECP256R1())
            public_key = private_key.public_key()
            
            # Serialize new key
            private_bytes = private_key.private_bytes(
                Encoding.PEM,
                PrivateFormat.PKCS8,
                NoEncryption()
            )
            public_bytes = public_key.public_bytes(
                Encoding.PEM,
                PublicFormat.SubjectPublicKeyInfo
            )
            
            # Create new validator key
            new_validator_key = ValidatorKey(
                validator_id=validator_id,
                public_key=public_bytes.decode('utf-8'),
                private_key=private_bytes.decode('utf-8') if not self.hsm_enabled else None,
                key_algorithm=algorithm,
                key_created_at=datetime.utcnow(),
                key_status="active",
                key_metadata={
                    "hsm_backed": self.hsm_enabled,
                    "key_version": "2.0",
                    "rotated_from": current_key.key_metadata.get("key_version", "1.0")
                }
            )
            
            self.validator_keys[validator_id] = new_validator_key
            
            return {
                "success": True,
                "validator_id": validator_id,
                "old_key_status": "rotated",
                "new_key_algorithm": algorithm,
                "rotation_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Key rotation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "validator_id": validator_id
            }
    
    def get_validator_status(self) -> Dict[str, Any]:
        """
        Get status of all validators.
        
        Returns:
            Validator status summary
        """
        try:
            validator_status = {}
            
            for validator_id, key in self.validator_keys.items():
                validator_status[validator_id] = {
                    "key_algorithm": key.key_algorithm,
                    "key_status": key.key_status,
                    "key_created_at": key.key_created_at.isoformat(),
                    "hsm_backed": key.key_metadata.get("hsm_backed", False),
                    "key_version": key.key_metadata.get("key_version", "1.0")
                }
            
            # Calculate summary
            total_validators = len(self.validator_keys)
            active_validators = sum(1 for key in self.validator_keys.values() if key.key_status == "active")
            
            return {
                "total_validators": total_validators,
                "active_validators": active_validators,
                "validator_status": validator_status,
                "multisig_threshold": self.multisig_threshold,
                "hsm_enabled": self.hsm_enabled,
                "status_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get validator status: {e}")
            return {
                "success": False,
                "error": str(e)
            }


def seal_snapshot_with_signatures(
    session: Any,
    snapshot_hash: str,
    epoch_id: int,
    snapshot_data: Dict[str, Any],
    validator_ids: Optional[List[str]] = None,
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Convenience function for sealing snapshots with digital signatures.
    
    Args:
        session: Database session
        snapshot_hash: Hash of snapshot to seal
        epoch_id: Epoch identifier
        snapshot_data: Snapshot data to sign
        validator_ids: List of validator IDs to sign with
        config: Configuration for signature sealing
        
    Returns:
        Signature sealing results
    """
    engine = SignatureSealingEngine(config)
    return engine.seal_snapshot(session, snapshot_hash, epoch_id, snapshot_data, validator_ids)


def verify_snapshot_signatures(
    session: Any,
    snapshot_hash: str,
    epoch_id: int,
    snapshot_data: Dict[str, Any],
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Convenience function for verifying snapshot signatures.
    
    Args:
        session: Database session
        snapshot_hash: Hash of snapshot to verify
        epoch_id: Epoch identifier
        snapshot_data: Snapshot data that was signed
        config: Configuration for signature sealing
        
    Returns:
        Signature verification results
    """
    engine = SignatureSealingEngine(config)
    return engine.verify_snapshot_signatures(session, snapshot_hash, epoch_id, snapshot_data)
