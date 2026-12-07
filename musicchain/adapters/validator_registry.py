"""
Persistent validator registry — chain entities, not ephemeral startup keys.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from musicchain.adapters.economic_vm_persistence import (
    ValidatorNodeRow,
    load_active_validators,
    persist_validator_node,
)
from musicchain.adapters.hash_domains import VALIDATOR_SET_DOMAIN, domain_hash
from musicchain.adapters.tia_rewards import _canonical_json_dumps

logger = logging.getLogger(__name__)

_P256_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E884F7DC484AC168F07D

DEFAULT_GENESIS_VALIDATORS = (
    "validator_001",
    "validator_002",
    "validator_003",
)


def compute_validator_set_hash(validators: List[ValidatorNodeRow]) -> str:
    """Commitment over active validator identities + keys + weights."""
    body = {
        "validators": [
            {
                "validator_id": v.validator_id,
                "public_key": v.public_key,
                "weight": v.weight,
                "key_version": v.key_version,
                "status": v.status,
            }
            for v in sorted(validators, key=lambda x: x.validator_id)
        ],
        "version": "1.0",
    }
    return domain_hash(VALIDATOR_SET_DOMAIN, _canonical_json_dumps(body).encode("utf-8"))


def reputation_multiplier(reputation_score: float) -> float:
    """Map reputation 0–100 to voting weight multiplier (100 -> 1.0x)."""
    clamped = max(0.0, min(100.0, float(reputation_score)))
    return clamped / 100.0


def effective_voting_weight(stake: int, reputation_score: float) -> float:
    """Effective validator weight = stake * reputation multiplier."""
    return float(stake) * reputation_multiplier(reputation_score)


def derive_deterministic_keypair(validator_id: str) -> Tuple[str, str]:
    """
    Deterministic dev/test keypair per validator_id.

    Production validators should register hardware-backed keys instead.
    """
    seed = hashlib.sha256(f"mc_validator_genesis_{validator_id}".encode()).digest()
    private_value = int.from_bytes(seed[:32], "big") % _P256_ORDER
    if private_value == 0:
        private_value = 1
    private_key = ec.derive_private_key(private_value, ec.SECP256R1())
    private_pem = private_key.private_bytes(
        Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()
    ).decode("utf-8")
    public_pem = private_key.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")
    return private_pem, public_pem


class ValidatorRegistry:
    """Load and bootstrap validators from durable storage."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.genesis_validators = list(
            self.config.get("genesis_validators", DEFAULT_GENESIS_VALIDATORS)
        )
        self.default_weight = int(self.config.get("default_weight", 1))
        self.store_private_keys = bool(self.config.get("store_private_keys", True))

    def load_or_bootstrap(self, session: Any) -> List[ValidatorNodeRow]:
        if session is None:
            return self._bootstrap_memory_validators()

        existing = load_active_validators(session)
        if existing:
            logger.info("Loaded %d validators from registry", len(existing))
            return existing

        logger.info("Bootstrapping genesis validator registry")
        from sqlalchemy import text

        nodes: List[ValidatorNodeRow] = []
        for i, validator_id in enumerate(self.genesis_validators):
            private_pem, public_pem = derive_deterministic_keypair(validator_id)
            node = ValidatorNodeRow(
                validator_id=validator_id,
                public_key=public_pem,
                private_key_pem=private_pem if self.store_private_keys else None,
                status="active",
                weight=self.default_weight,
                joined_epoch=0,
                key_version="1.0",
                active=True,
                key_algorithm="ECDSA_SHA256",
                metadata={"genesis": True, "bootstrap_index": i},
            )
            persist_validator_node(session, node)
            session.execute(
                text("""
                    UPDATE validator_nodes
                    SET stake = :stake
                    WHERE validator_id = :validator_id
                """),
                {
                    "validator_id": validator_id,
                    "stake": self.default_weight * 1000,
                },
            )
            nodes.append(node)
        return nodes

    def _bootstrap_memory_validators(self) -> List[ValidatorNodeRow]:
        nodes: List[ValidatorNodeRow] = []
        for i, validator_id in enumerate(self.genesis_validators):
            private_pem, public_pem = derive_deterministic_keypair(validator_id)
            nodes.append(
                ValidatorNodeRow(
                    validator_id=validator_id,
                    public_key=public_pem,
                    private_key_pem=private_pem,
                    status="active",
                    weight=self.default_weight,
                    joined_epoch=0,
                    key_version="1.0",
                    active=True,
                    key_algorithm="ECDSA_SHA256",
                    metadata={"genesis": True, "memory_only": True, "bootstrap_index": i},
                )
            )
        return nodes

    def register_validator(
        self,
        session: Any,
        validator_id: str,
        public_key: str,
        *,
        weight: int = 1,
        joined_epoch: int = 0,
        private_key_pem: Optional[str] = None,
    ) -> ValidatorNodeRow:
        node = ValidatorNodeRow(
            validator_id=validator_id,
            public_key=public_key,
            private_key_pem=private_key_pem,
            status="active",
            weight=weight,
            joined_epoch=joined_epoch,
            key_version="1.0",
            active=True,
            key_algorithm="ECDSA_SHA256",
            metadata={"registered_at": datetime.utcnow().isoformat()},
        )
        if session is not None:
            persist_validator_node(session, node)
        return node
