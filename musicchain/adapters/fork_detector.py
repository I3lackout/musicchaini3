"""
Byzantine fork detection: same validator signing conflicting system roots at one epoch.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from musicchain.adapters.economic_vm_persistence import (
    ensure_economic_vm_tables,
    persist_fork_evidence,
)
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.adapters.validator_slashing import (
    DEFAULT_PENALTIES,
    OffenseType,
    SlashingEvidence,
    compute_evidence_hash,
    slash_validator,
)

logger = logging.getLogger(__name__)


@dataclass
class ForkEvidence:
    validator_id: str
    epoch_id: int
    root_a: str
    root_b: str
    signature_a: str
    signature_b: str
    proof_hash: str
    snapshot_hash_a: Optional[str] = None
    snapshot_hash_b: Optional[str] = None
    detected_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "validator_id": self.validator_id,
            "epoch_id": self.epoch_id,
            "root_a": self.root_a,
            "root_b": self.root_b,
            "signature_a": self.signature_a,
            "signature_b": self.signature_b,
            "proof_hash": self.proof_hash,
            "snapshot_hash_a": self.snapshot_hash_a,
            "snapshot_hash_b": self.snapshot_hash_b,
            "detected_at": self.detected_at,
        }


def compute_fork_proof_hash(evidence: ForkEvidence) -> str:
    body = {
        "validator_id": evidence.validator_id,
        "epoch_id": evidence.epoch_id,
        "root_a": evidence.root_a,
        "root_b": evidence.root_b,
        "signature_a": evidence.signature_a,
        "signature_b": evidence.signature_b,
    }
    return hashlib.sha256(_canonical_json_dumps(body).encode("utf-8")).hexdigest()


def _extract_system_root(metadata_raw: Any) -> str:
    if metadata_raw is None:
        return ""
    if isinstance(metadata_raw, dict):
        return str(metadata_raw.get("system_root") or "")
    try:
        parsed = json.loads(metadata_raw)
        if isinstance(parsed, dict):
            return str(parsed.get("system_root") or "")
    except (TypeError, json.JSONDecodeError):
        pass
    return ""


def detect_validator_forks(session: Any) -> List[ForkEvidence]:
    """
    Find validators that signed more than one distinct system_root for the same epoch.
    """
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)

    rows = session.execute(
        text("""
            SELECT validator_id, epoch_id, snapshot_hash, signature_value,
                   COALESCE(system_root, '') AS system_root,
                   signature_metadata
            FROM snapshot_signatures
            ORDER BY validator_id, epoch_id, snapshot_hash
        """)
    ).fetchall()

    grouped: Dict[Tuple[str, int], List[Dict[str, Any]]] = {}
    for row in rows:
        if hasattr(row, "_mapping"):
            m = row._mapping
            validator_id = m["validator_id"]
            epoch_id = int(m["epoch_id"])
            system_root = m.get("system_root") or _extract_system_root(m.get("signature_metadata"))
        else:
            validator_id = row[0]
            epoch_id = int(row[1])
            system_root = row[4] or _extract_system_root(row[5])

        if not system_root:
            continue

        key = (validator_id, epoch_id)
        grouped.setdefault(key, []).append({
            "snapshot_hash": row._mapping["snapshot_hash"] if hasattr(row, "_mapping") else row[2],
            "signature_value": row._mapping["signature_value"] if hasattr(row, "_mapping") else row[3],
            "system_root": system_root,
        })

    evidence: List[ForkEvidence] = []
    for (validator_id, epoch_id), entries in grouped.items():
        roots: Dict[str, Dict[str, str]] = {}
        for entry in entries:
            root = entry["system_root"]
            if root not in roots:
                roots[root] = entry

        if len(roots) < 2:
            continue

        root_list = sorted(roots.keys())
        a, b = root_list[0], root_list[1]
        ev = ForkEvidence(
            validator_id=validator_id,
            epoch_id=epoch_id,
            root_a=a,
            root_b=b,
            signature_a=roots[a]["signature_value"],
            signature_b=roots[b]["signature_value"],
            proof_hash="",
            snapshot_hash_a=roots[a]["snapshot_hash"],
            snapshot_hash_b=roots[b]["snapshot_hash"],
        )
        ev.proof_hash = compute_fork_proof_hash(ev)
        evidence.append(ev)

    return evidence


def run_fork_detection_and_slash(
    session: Any,
    *,
    auto_commit: bool = True,
    enter_safe_mode: bool = True,
) -> Dict[str, Any]:
    """
    Detect forks, persist evidence, slash offenders, optionally enter SAFE_MODE.
    """
    forks = detect_validator_forks(session)
    if not forks:
        return {"success": True, "forks_detected": 0, "slashes": []}

    slashes: List[Dict[str, Any]] = []
    for fork in forks:
        persist_fork_evidence(session, fork.to_dict(), auto_commit=False)
        evidence = SlashingEvidence(
            validator_id=fork.validator_id,
            offense_type=OffenseType.FORK_COMMIT,
            evidence_hash=fork.proof_hash,
            proof_data=fork.to_dict(),
            penalty_amount=DEFAULT_PENALTIES[OffenseType.FORK_COMMIT],
            epoch_id=fork.epoch_id,
        )
        evidence.evidence_hash = compute_evidence_hash(evidence)
        slashes.append(slash_validator(session, evidence, auto_commit=False))

    if auto_commit:
        session.commit()

    if enter_safe_mode:
        from musicchain.adapters.economic_vm_startup import _enter_safe_mode

        _enter_safe_mode({
            "success": False,
            "fork_detection": True,
            "forks_detected": len(forks),
            "forks": [f.to_dict() for f in forks],
        })

    logger.critical(
        "Byzantine fork detected: %s validator-epoch conflicts slashed",
        len(forks),
    )
    return {
        "success": False,
        "forks_detected": len(forks),
        "forks": [f.to_dict() for f in forks],
        "slashes": slashes,
    }
