"""
Quorum certificates (QC) — attest multisig threshold satisfaction for a sealed epoch.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from musicchain.adapters.economic_vm_persistence import (
    load_quorum_certificate,
    persist_quorum_certificate,
)

logger = logging.getLogger(__name__)


def build_quorum_certificate(
    epoch_id: int,
    snapshot_hash: str,
    validator_ids: List[str],
    signature_count: int,
    threshold: int,
    *,
    system_root: str = "",
    snapshot_root: str = "",
    validator_set_hash: str = "",
) -> Dict[str, Any]:
    return {
        "epoch": epoch_id,
        "epoch_id": epoch_id,
        "snapshot_hash": snapshot_hash,
        "snapshot_root": snapshot_root,
        "system_root": system_root,
        "validator_set_hash": validator_set_hash,
        "validators": sorted(validator_ids),
        "signature_count": signature_count,
        "threshold": threshold,
        "quorum_satisfied": signature_count >= threshold,
        "protocol": "musicchain-economic-vm",
        "version": "1.1",
        "created_at": datetime.utcnow().isoformat(),
    }


def verify_quorum_certificate(
    certificate: Dict[str, Any],
    *,
    expected_epoch_id: Optional[int] = None,
    expected_snapshot_hash: Optional[str] = None,
    expected_system_root: Optional[str] = None,
) -> Dict[str, Any]:
    sig_count = int(certificate.get("signature_count", 0))
    threshold = int(certificate.get("threshold", 1))
    quorum_ok = sig_count >= threshold

    epoch_ok = True
    if expected_epoch_id is not None:
        epoch_ok = int(certificate.get("epoch_id", certificate.get("epoch", -1))) == expected_epoch_id

    hash_ok = True
    if expected_snapshot_hash is not None:
        hash_ok = certificate.get("snapshot_hash") == expected_snapshot_hash

    system_ok = True
    if expected_system_root is not None and expected_system_root:
        system_ok = certificate.get("system_root") == expected_system_root

    validator_set_ok = True
    expected_vset = None  # optional future param

    return {
        "quorum_valid": quorum_ok and epoch_ok and hash_ok and system_ok and validator_set_ok,
        "quorum_satisfied": quorum_ok,
        "signature_count": sig_count,
        "threshold": threshold,
        "epoch_match": epoch_ok,
        "snapshot_hash_match": hash_ok,
        "system_root_match": system_ok,
    }


class QuorumCertificateStore:
    def save(self, session: Any, certificate: Dict[str, Any], *, auto_commit: bool = True) -> None:
        if session is None:
            return
        persist_quorum_certificate(session, certificate, auto_commit=auto_commit)

    def load(
        self, session: Any, epoch_id: int, snapshot_hash: str
    ) -> Optional[Dict[str, Any]]:
        if session is None:
            return None
        return load_quorum_certificate(session, epoch_id, snapshot_hash)
