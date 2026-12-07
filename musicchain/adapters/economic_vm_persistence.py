"""
Durable storage for economic VM proofs, signatures, checkpoints, validators, and QCs.

Uses portable SQLAlchemy text() DDL (SQLite-friendly) so adapters work with or without
Flask app context. In-memory caches remain as fallbacks when session is None.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from musicchain.adapters.proof_compression import (
    compress_json_payload,
    decompress_json_payload,
)


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _json_loads(raw: Any) -> Dict[str, Any]:
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        if raw.get("_compression"):
            return decompress_json_payload(raw)
        return raw
    parsed = json.loads(raw)
    if isinstance(parsed, dict) and parsed.get("_compression"):
        return decompress_json_payload(parsed)
    return parsed if isinstance(parsed, dict) else {}


logger = logging.getLogger(__name__)


def _parse_ts(raw: Any) -> datetime:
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


def ensure_economic_vm_tables(session: Any, auto_commit: bool = True) -> None:
    """Create all economic VM persistence tables if missing."""
    from sqlalchemy import text

    bind = session.get_bind()
    dialect_name = getattr(getattr(bind, "dialect", None), "name", "sqlite") if bind is not None else "sqlite"
    is_mysql = dialect_name in ("mysql", "mariadb")

    def _adapt_ddl(sql: str) -> str:
        if not is_mysql:
            return sql
        adapted = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "INT AUTO_INCREMENT PRIMARY KEY")
        adapted = adapted.replace("AUTOINCREMENT", "AUTO_INCREMENT")
        return adapted

    statements = [
        """
        CREATE TABLE IF NOT EXISTS state_transition_proofs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            edge_sequence INTEGER NOT NULL UNIQUE,
            pre_state_hash VARCHAR(128) NOT NULL,
            post_state_hash VARCHAR(128) NOT NULL,
            edge_hash VARCHAR(128) NOT NULL,
            transition_hash VARCHAR(128) NOT NULL,
            merkle_root VARCHAR(128),
            proof_data_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS snapshot_signatures (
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
        """,
        """
        CREATE TABLE IF NOT EXISTS economic_checkpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sequence_number INTEGER NOT NULL UNIQUE,
            checkpoint_hash VARCHAR(128) NOT NULL,
            state_hash VARCHAR(128) NOT NULL,
            merkle_root VARCHAR(128),
            chain_root VARCHAR(128),
            system_root VARCHAR(128),
            state_data_json TEXT,
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS validator_nodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validator_id VARCHAR(128) NOT NULL UNIQUE,
            public_key TEXT NOT NULL,
            private_key_pem TEXT,
            status VARCHAR(32) NOT NULL DEFAULT 'active',
            weight INTEGER NOT NULL DEFAULT 1,
            joined_epoch INTEGER NOT NULL DEFAULT 0,
            key_version VARCHAR(32) NOT NULL DEFAULT '1.0',
            active INTEGER NOT NULL DEFAULT 1,
            key_algorithm VARCHAR(64) NOT NULL DEFAULT 'ECDSA_SHA256',
            metadata_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS quorum_certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            epoch_id INTEGER NOT NULL,
            snapshot_hash VARCHAR(128) NOT NULL,
            system_root VARCHAR(128),
            validator_set_hash VARCHAR(128),
            validator_ids_json TEXT NOT NULL,
            signature_count INTEGER NOT NULL,
            threshold INTEGER NOT NULL,
            certificate_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(epoch_id, snapshot_hash)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS epoch_seals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            epoch_id INTEGER NOT NULL UNIQUE,
            snapshot_hash VARCHAR(128) NOT NULL,
            snapshot_root VARCHAR(128) NOT NULL,
            system_root VARCHAR(128) NOT NULL,
            transition_chain_root VARCHAR(128),
            quorum_certificate_hash VARCHAR(128),
            edge_sequence INTEGER NOT NULL,
            finalized INTEGER NOT NULL DEFAULT 0,
            finalized_at TEXT,
            seal_metadata_json TEXT,
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS validator_key_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validator_id VARCHAR(128) NOT NULL,
            public_key TEXT NOT NULL,
            key_version VARCHAR(32) NOT NULL,
            status VARCHAR(32) NOT NULL,
            rotated_at TEXT NOT NULL,
            metadata_json TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS validator_revocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validator_id VARCHAR(128) NOT NULL UNIQUE,
            revoked_at TEXT NOT NULL,
            reason TEXT,
            metadata_json TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS transition_chain_accumulator (
            edge_sequence INTEGER PRIMARY KEY,
            transition_hash VARCHAR(128) NOT NULL,
            running_chain_root VARCHAR(128) NOT NULL,
            chain_algorithm VARCHAR(32) NOT NULL DEFAULT '2.0-incremental',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS validator_slashing_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validator_id VARCHAR(128) NOT NULL,
            epoch_id INTEGER,
            offense_type VARCHAR(64) NOT NULL,
            evidence_hash VARCHAR(128) NOT NULL,
            proof_data_json TEXT NOT NULL,
            penalty_amount INTEGER NOT NULL,
            prior_stake INTEGER,
            new_stake INTEGER,
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS validator_fork_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validator_id VARCHAR(128) NOT NULL,
            epoch_id INTEGER NOT NULL,
            root_a VARCHAR(128) NOT NULL,
            root_b VARCHAR(128) NOT NULL,
            signature_a TEXT NOT NULL,
            signature_b TEXT NOT NULL,
            proof_hash VARCHAR(128) NOT NULL,
            snapshot_hash_a VARCHAR(128),
            snapshot_hash_b VARCHAR(128),
            detected_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
    ]
    for ddl in statements:
        session.execute(text(_adapt_ddl(ddl)))
    _ensure_validator_stake_columns(session)
    _ensure_signature_system_root_column(session)
    _ensure_checkpoint_delta_columns(session)
    _maybe_commit(session, auto_commit)


def _ensure_signature_system_root_column(session: Any) -> None:
    from sqlalchemy import text

    try:
        session.execute(
            text("ALTER TABLE snapshot_signatures ADD COLUMN system_root VARCHAR(128)")
        )
    except Exception:
        pass


def _ensure_checkpoint_delta_columns(session: Any) -> None:
    from sqlalchemy import text

    for col, typedef in (
        ("snapshot_kind", "VARCHAR(16) DEFAULT 'full'"),
        ("parent_sequence", "INTEGER"),
        ("state_compression", "VARCHAR(16)"),
    ):
        try:
            session.execute(
                text(f"ALTER TABLE economic_checkpoints ADD COLUMN {col} {typedef}")
            )
        except Exception:
            pass


def _ensure_validator_stake_columns(session: Any) -> None:
    from sqlalchemy import text

    for col, typedef in (
        ("stake", "INTEGER NOT NULL DEFAULT 1000"),
        ("reputation_score", "REAL NOT NULL DEFAULT 100.0"),
    ):
        try:
            session.execute(
                text(f"ALTER TABLE validator_nodes ADD COLUMN {col} {typedef}")
            )
        except Exception:
            pass


def _maybe_commit(session: Any, auto_commit: bool) -> None:
    if auto_commit:
        session.commit()


@dataclass
class PersistedTransitionProof:
    edge_sequence: int
    pre_state_hash: str
    post_state_hash: str
    edge_hash: str
    transition_hash: str
    merkle_root: str
    proof_data: Dict[str, Any]
    created_at: datetime


@dataclass
class PersistedEconomicCheckpoint:
    sequence_number: int
    state_hash: str
    checkpoint_hash: str
    merkle_root: str
    chain_root: str
    system_root: str
    state_data: Dict[str, Any]
    created_at: datetime


def persist_snapshot_signature(session: Any, record: Dict[str, Any], *, auto_commit: bool = True) -> None:
    from sqlalchemy import text
    import json as _json

    ensure_economic_vm_tables(session, auto_commit=False)
    system_root = record.get("system_root") or ""
    if not system_root:
        meta = record.get("signature_metadata")
        if isinstance(meta, str):
            try:
                meta = _json.loads(meta)
            except _json.JSONDecodeError:
                meta = {}
        if isinstance(meta, dict):
            system_root = str(meta.get("system_root") or "")

    session.execute(
        text("""
            DELETE FROM snapshot_signatures
            WHERE snapshot_hash = :snapshot_hash
              AND epoch_id = :epoch_id
              AND validator_id = :validator_id
        """),
        {
            "snapshot_hash": record["snapshot_hash"],
            "epoch_id": record["epoch_id"],
            "validator_id": record["validator_id"],
        },
    )
    session.execute(
        text("""
            INSERT INTO snapshot_signatures (
                snapshot_hash, epoch_id, validator_id, signature_algorithm,
                signature_value, public_key, signing_timestamp, signature_metadata,
                system_root
            ) VALUES (
                :snapshot_hash, :epoch_id, :validator_id, :signature_algorithm,
                :signature_value, :public_key, :signing_timestamp, :signature_metadata,
                :system_root
            )
        """),
        {**record, "system_root": system_root},
    )
    _maybe_commit(session, auto_commit)


def persist_transition_proof(
    session: Any, proof_row: Dict[str, Any], *, auto_commit: bool = True
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    stored_json, _compression = compress_json_payload(proof_row.get("proof_data", {}))
    session.execute(
        text("""
            DELETE FROM state_transition_proofs WHERE edge_sequence = :edge_sequence
        """),
        {"edge_sequence": proof_row["edge_sequence"]},
    )
    session.execute(
        text("""
            INSERT INTO state_transition_proofs (
                edge_sequence, pre_state_hash, post_state_hash, edge_hash,
                transition_hash, merkle_root, proof_data_json, created_at
            ) VALUES (
                :edge_sequence, :pre_state_hash, :post_state_hash, :edge_hash,
                :transition_hash, :merkle_root, :proof_data_json, :created_at
            )
        """),
        {
            "edge_sequence": proof_row["edge_sequence"],
            "pre_state_hash": proof_row["pre_state_hash"],
            "post_state_hash": proof_row["post_state_hash"],
            "edge_hash": proof_row["edge_hash"],
            "transition_hash": proof_row["transition_hash"],
            "merkle_root": proof_row.get("merkle_root") or "",
            "proof_data_json": stored_json,
            "created_at": now,
        },
    )
    _maybe_commit(session, auto_commit)


def load_transition_proof(session: Any, edge_sequence: int) -> Optional[PersistedTransitionProof]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session)
    row = session.execute(
        text("""
            SELECT edge_sequence, pre_state_hash, post_state_hash, edge_hash,
                   transition_hash, merkle_root, proof_data_json, created_at
            FROM state_transition_proofs
            WHERE edge_sequence = :edge_sequence
        """),
        {"edge_sequence": edge_sequence},
    ).fetchone()
    if not row:
        return None
    m = row._mapping if hasattr(row, "_mapping") else None
    if m:
        return PersistedTransitionProof(
            edge_sequence=int(m["edge_sequence"]),
            pre_state_hash=m["pre_state_hash"],
            post_state_hash=m["post_state_hash"],
            edge_hash=m["edge_hash"],
            transition_hash=m["transition_hash"],
            merkle_root=m.get("merkle_root") or "",
            proof_data=_json_loads(m["proof_data_json"]),
            created_at=_parse_ts(m["created_at"]),
        )
    return PersistedTransitionProof(
        edge_sequence=int(row[0]),
        pre_state_hash=row[1],
        post_state_hash=row[2],
        edge_hash=row[3],
        transition_hash=row[4],
        merkle_root=row[5] or "",
        proof_data=_json_loads(row[6]),
        created_at=_parse_ts(row[7]),
    )


def load_transition_proofs_range(
    session: Any, start_sequence: int, end_sequence: int
) -> List[PersistedTransitionProof]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session)
    rows = session.execute(
        text("""
            SELECT edge_sequence, pre_state_hash, post_state_hash, edge_hash,
                   transition_hash, merkle_root, proof_data_json, created_at
            FROM state_transition_proofs
            WHERE edge_sequence BETWEEN :start_seq AND :end_seq
            ORDER BY edge_sequence
        """),
        {"start_seq": start_sequence, "end_seq": end_sequence},
    ).fetchall()
    out: List[PersistedTransitionProof] = []
    for row in rows:
        m = row._mapping if hasattr(row, "_mapping") else None
        if m:
            out.append(
                PersistedTransitionProof(
                    edge_sequence=int(m["edge_sequence"]),
                    pre_state_hash=m["pre_state_hash"],
                    post_state_hash=m["post_state_hash"],
                    edge_hash=m["edge_hash"],
                    transition_hash=m["transition_hash"],
                    merkle_root=m.get("merkle_root") or "",
                    proof_data=_json_loads(m["proof_data_json"]),
                    created_at=_parse_ts(m["created_at"]),
                )
            )
        else:
            out.append(
                PersistedTransitionProof(
                    edge_sequence=int(row[0]),
                    pre_state_hash=row[1],
                    post_state_hash=row[2],
                    edge_hash=row[3],
                    transition_hash=row[4],
                    merkle_root=row[5] or "",
                    proof_data=_json_loads(row[6]),
                    created_at=_parse_ts(row[7]),
                )
            )
    return out


@dataclass
class ValidatorNodeRow:
    validator_id: str
    public_key: str
    private_key_pem: Optional[str]
    status: str
    weight: int
    joined_epoch: int
    key_version: str
    active: bool
    key_algorithm: str
    metadata: Dict[str, Any]


def persist_validator_node(session: Any, node: ValidatorNodeRow, *, auto_commit: bool = True) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("""
            DELETE FROM validator_nodes WHERE validator_id = :validator_id
        """),
        {"validator_id": node.validator_id},
    )
    session.execute(
        text("""
            INSERT INTO validator_nodes (
                validator_id, public_key, private_key_pem, status, weight,
                joined_epoch, key_version, active, key_algorithm, metadata_json,
                created_at, updated_at
            ) VALUES (
                :validator_id, :public_key, :private_key_pem, :status, :weight,
                :joined_epoch, :key_version, :active, :key_algorithm, :metadata_json,
                :created_at, :updated_at
            )
        """),
        {
            "validator_id": node.validator_id,
            "public_key": node.public_key,
            "private_key_pem": node.private_key_pem,
            "status": node.status,
            "weight": node.weight,
            "joined_epoch": node.joined_epoch,
            "key_version": node.key_version,
            "active": 1 if node.active else 0,
            "key_algorithm": node.key_algorithm,
            "metadata_json": _json_dumps(node.metadata),
            "created_at": now,
            "updated_at": now,
        },
    )
    _maybe_commit(session, auto_commit)


def load_active_validators(session: Any) -> List[ValidatorNodeRow]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session)
    rows = session.execute(
        text("""
            SELECT validator_id, public_key, private_key_pem, status, weight,
                   joined_epoch, key_version, active, key_algorithm, metadata_json
            FROM validator_nodes
            WHERE active = 1 AND status = 'active'
            ORDER BY validator_id
        """)
    ).fetchall()
    out: List[ValidatorNodeRow] = []
    for row in rows:
        m = row._mapping if hasattr(row, "_mapping") else None
        if m:
            out.append(
                ValidatorNodeRow(
                    validator_id=m["validator_id"],
                    public_key=m["public_key"],
                    private_key_pem=m.get("private_key_pem"),
                    status=m["status"],
                    weight=int(m["weight"]),
                    joined_epoch=int(m["joined_epoch"]),
                    key_version=m["key_version"],
                    active=bool(m["active"]),
                    key_algorithm=m["key_algorithm"],
                    metadata=_json_loads(m.get("metadata_json")),
                )
            )
        else:
            out.append(
                ValidatorNodeRow(
                    validator_id=row[0],
                    public_key=row[1],
                    private_key_pem=row[2],
                    status=row[3],
                    weight=int(row[4]),
                    joined_epoch=int(row[5]),
                    key_version=row[6],
                    active=bool(row[7]),
                    key_algorithm=row[8],
                    metadata=_json_loads(row[9]),
                )
            )
    return out


def persist_quorum_certificate(
    session: Any, certificate: Dict[str, Any], *, auto_commit: bool = True
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("""
            DELETE FROM quorum_certificates
            WHERE epoch_id = :epoch_id AND snapshot_hash = :snapshot_hash
        """),
        {
            "epoch_id": certificate["epoch_id"],
            "snapshot_hash": certificate["snapshot_hash"],
        },
    )
    session.execute(
        text("""
            INSERT INTO quorum_certificates (
                epoch_id, snapshot_hash, system_root, validator_set_hash, validator_ids_json,
                signature_count, threshold, certificate_json, created_at
            ) VALUES (
                :epoch_id, :snapshot_hash, :system_root, :validator_set_hash, :validator_ids_json,
                :signature_count, :threshold, :certificate_json, :created_at
            )
        """),
        {
            "epoch_id": certificate["epoch_id"],
            "snapshot_hash": certificate["snapshot_hash"],
            "system_root": certificate.get("system_root") or "",
            "validator_set_hash": certificate.get("validator_set_hash") or "",
            "validator_ids_json": _json_dumps(certificate.get("validators", [])),
            "signature_count": certificate.get("signature_count", 0),
            "threshold": certificate.get("threshold", 1),
            "certificate_json": _json_dumps(certificate),
            "created_at": now,
        },
    )
    _maybe_commit(session, auto_commit)


def load_quorum_certificate(
    session: Any, epoch_id: int, snapshot_hash: str
) -> Optional[Dict[str, Any]]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session)
    row = session.execute(
        text("""
            SELECT certificate_json FROM quorum_certificates
            WHERE epoch_id = :epoch_id AND snapshot_hash = :snapshot_hash
        """),
        {"epoch_id": epoch_id, "snapshot_hash": snapshot_hash},
    ).fetchone()
    if not row:
        return None
    raw = row[0] if not hasattr(row, "_mapping") else row._mapping["certificate_json"]
    return _json_loads(raw)


def persist_economic_checkpoint(
    session: Any, row: Dict[str, Any], *, auto_commit: bool = True
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("DELETE FROM economic_checkpoints WHERE sequence_number = :seq"),
        {"seq": row["sequence_number"]},
    )
    session.execute(
        text("""
            INSERT INTO economic_checkpoints (
                sequence_number, checkpoint_hash, state_hash, merkle_root,
                chain_root, system_root, state_data_json, created_at,
                snapshot_kind, parent_sequence, state_compression
            ) VALUES (
                :sequence_number, :checkpoint_hash, :state_hash, :merkle_root,
                :chain_root, :system_root, :state_data_json, :created_at,
                :snapshot_kind, :parent_sequence, :state_compression
            )
        """),
        {
            "sequence_number": row["sequence_number"],
            "checkpoint_hash": row.get("checkpoint_hash", row["state_hash"]),
            "state_hash": row["state_hash"],
            "merkle_root": row.get("merkle_root") or "",
            "chain_root": row.get("chain_root") or "",
            "system_root": row.get("system_root") or "",
            "state_data_json": row.get("state_data_json") or _json_dumps(row.get("state_data", {})),
            "created_at": now,
            "snapshot_kind": row.get("snapshot_kind", "full"),
            "parent_sequence": row.get("parent_sequence"),
            "state_compression": row.get("state_compression"),
        },
    )
    _maybe_commit(session, auto_commit)


def persist_epoch_seal(session: Any, seal: Dict[str, Any], *, auto_commit: bool = True) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("DELETE FROM epoch_seals WHERE epoch_id = :epoch_id"),
        {"epoch_id": seal["epoch_id"]},
    )
    session.execute(
        text("""
            INSERT INTO epoch_seals (
                epoch_id, snapshot_hash, snapshot_root, system_root,
                transition_chain_root, quorum_certificate_hash, edge_sequence,
                finalized, finalized_at, seal_metadata_json, created_at
            ) VALUES (
                :epoch_id, :snapshot_hash, :snapshot_root, :system_root,
                :transition_chain_root, :quorum_certificate_hash, :edge_sequence,
                :finalized, :finalized_at, :seal_metadata_json, :created_at
            )
        """),
        {
            "epoch_id": seal["epoch_id"],
            "snapshot_hash": seal["snapshot_hash"],
            "snapshot_root": seal["snapshot_root"],
            "system_root": seal["system_root"],
            "transition_chain_root": seal.get("transition_chain_root") or "",
            "quorum_certificate_hash": seal.get("quorum_certificate_hash") or "",
            "edge_sequence": seal["edge_sequence"],
            "finalized": 1 if seal.get("finalized") else 0,
            "finalized_at": seal.get("finalized_at") or now,
            "seal_metadata_json": _json_dumps(seal.get("metadata", {})),
            "created_at": now,
        },
    )
    _maybe_commit(session, auto_commit)


def load_epoch_seal(session: Any, epoch_id: int) -> Optional[Dict[str, Any]]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    row = session.execute(
        text("""
            SELECT epoch_id, snapshot_hash, snapshot_root, system_root,
                   transition_chain_root, quorum_certificate_hash, edge_sequence,
                   finalized, finalized_at, seal_metadata_json
            FROM epoch_seals WHERE epoch_id = :epoch_id
        """),
        {"epoch_id": epoch_id},
    ).fetchone()
    if not row:
        return None
    m = row._mapping if hasattr(row, "_mapping") else None
    if m:
        return {
            "epoch_id": int(m["epoch_id"]),
            "snapshot_hash": m["snapshot_hash"],
            "snapshot_root": m["snapshot_root"],
            "system_root": m["system_root"],
            "transition_chain_root": m.get("transition_chain_root") or "",
            "quorum_certificate_hash": m.get("quorum_certificate_hash") or "",
            "edge_sequence": int(m["edge_sequence"]),
            "finalized": bool(m["finalized"]),
            "finalized_at": m.get("finalized_at"),
            "metadata": _json_loads(m.get("seal_metadata_json")),
        }
    return {
        "epoch_id": int(row[0]),
        "snapshot_hash": row[1],
        "snapshot_root": row[2],
        "system_root": row[3],
        "transition_chain_root": row[4] or "",
        "quorum_certificate_hash": row[5] or "",
        "edge_sequence": int(row[6]),
        "finalized": bool(row[7]),
        "finalized_at": row[8],
        "metadata": _json_loads(row[9]),
    }


def load_all_finalized_epoch_seals(session: Any) -> List[Dict[str, Any]]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    rows = session.execute(
        text("""
            SELECT epoch_id
            FROM epoch_seals
            WHERE finalized = 1
            ORDER BY epoch_id ASC
        """)
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for row in rows:
        epoch_id = int(row[0] if not hasattr(row, "_mapping") else row._mapping["epoch_id"])
        seal = load_epoch_seal(session, epoch_id)
        if seal:
            out.append(seal)
    return out


def persist_chain_accumulator_step(
    session: Any,
    edge_sequence: int,
    transition_hash: str,
    running_chain_root: str,
    *,
    chain_algorithm: str = "2.0-incremental",
    auto_commit: bool = True,
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("DELETE FROM transition_chain_accumulator WHERE edge_sequence = :edge_sequence"),
        {"edge_sequence": edge_sequence},
    )
    session.execute(
        text("""
            INSERT INTO transition_chain_accumulator (
                edge_sequence, transition_hash, running_chain_root,
                chain_algorithm, created_at
            ) VALUES (
                :edge_sequence, :transition_hash, :running_chain_root,
                :chain_algorithm, :created_at
            )
        """),
        {
            "edge_sequence": edge_sequence,
            "transition_hash": transition_hash,
            "running_chain_root": running_chain_root,
            "chain_algorithm": chain_algorithm,
            "created_at": now,
        },
    )
    _maybe_commit(session, auto_commit)


def load_running_chain_root(session: Any, edge_sequence: int) -> Optional[str]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    row = session.execute(
        text("""
            SELECT running_chain_root
            FROM transition_chain_accumulator
            WHERE edge_sequence = :edge_sequence
        """),
        {"edge_sequence": edge_sequence},
    ).fetchone()
    if not row:
        return None
    return row[0] if not hasattr(row, "_mapping") else row._mapping["running_chain_root"]


def load_latest_chain_accumulator(session: Any) -> Optional[Dict[str, Any]]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    row = session.execute(
        text("""
            SELECT edge_sequence, transition_hash, running_chain_root, chain_algorithm
            FROM transition_chain_accumulator
            ORDER BY edge_sequence DESC
            LIMIT 1
        """)
    ).fetchone()
    if not row:
        return None
    if hasattr(row, "_mapping"):
        m = row._mapping
        return {
            "edge_sequence": int(m["edge_sequence"]),
            "transition_hash": m["transition_hash"],
            "running_chain_root": m["running_chain_root"],
            "chain_algorithm": m.get("chain_algorithm") or "2.0-incremental",
        }
    return {
        "edge_sequence": int(row[0]),
        "transition_hash": row[1],
        "running_chain_root": row[2],
        "chain_algorithm": row[3] or "2.0-incremental",
    }


def load_validator_node(session: Any, validator_id: str) -> Optional[Dict[str, Any]]:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    row = session.execute(
        text("""
            SELECT validator_id, public_key, status, weight, stake, reputation_score
            FROM validator_nodes
            WHERE validator_id = :validator_id
        """),
        {"validator_id": validator_id},
    ).fetchone()
    if not row:
        return None
    if hasattr(row, "_mapping"):
        m = row._mapping
        weight = int(m.get("weight") or 1)
        return {
            "validator_id": m["validator_id"],
            "public_key": m["public_key"],
            "status": m["status"],
            "weight": weight,
            "stake": int(m.get("stake") or weight * 1000),
            "reputation_score": float(m.get("reputation_score") or 100.0),
        }
    weight = int(row[3] or 1)
    return {
        "validator_id": row[0],
        "public_key": row[1],
        "status": row[2],
        "weight": weight,
        "stake": int(row[4] if len(row) > 4 and row[4] is not None else weight * 1000),
        "reputation_score": float(row[5] if len(row) > 5 and row[5] is not None else 100.0),
    }


def update_validator_stake(
    session: Any,
    validator_id: str,
    *,
    stake: int,
    status: str,
    reputation_delta: float = -2.5,
    auto_commit: bool = True,
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    session.execute(
        text("""
            UPDATE validator_nodes
            SET stake = :stake,
                status = :status,
                reputation_score = MAX(0, COALESCE(reputation_score, 100.0) + :reputation_delta),
                updated_at = :updated_at
            WHERE validator_id = :validator_id
        """),
        {
            "validator_id": validator_id,
            "stake": stake,
            "status": status,
            "reputation_delta": reputation_delta,
            "updated_at": datetime.utcnow().isoformat(),
        },
    )
    _maybe_commit(session, auto_commit)


def persist_slashing_event(
    session: Any,
    event: Dict[str, Any],
    *,
    auto_commit: bool = True,
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    session.execute(
        text("""
            INSERT INTO validator_slashing_events (
                validator_id, epoch_id, offense_type, evidence_hash,
                proof_data_json, penalty_amount, prior_stake, new_stake, created_at
            ) VALUES (
                :validator_id, :epoch_id, :offense_type, :evidence_hash,
                :proof_data_json, :penalty_amount, :prior_stake, :new_stake, :created_at
            )
        """),
        {
            "validator_id": event["validator_id"],
            "epoch_id": event.get("epoch_id"),
            "offense_type": event["offense_type"],
            "evidence_hash": event["evidence_hash"],
            "proof_data_json": _json_dumps(event.get("proof_data", {})),
            "penalty_amount": event["penalty_amount"],
            "prior_stake": event.get("prior_stake"),
            "new_stake": event.get("new_stake"),
            "created_at": event.get("created_at", datetime.utcnow().isoformat()),
        },
    )
    _maybe_commit(session, auto_commit)


def persist_fork_evidence(
    session: Any,
    fork: Dict[str, Any],
    *,
    auto_commit: bool = True,
) -> None:
    from sqlalchemy import text

    ensure_economic_vm_tables(session, auto_commit=False)
    now = datetime.utcnow().isoformat()
    session.execute(
        text("""
            INSERT INTO validator_fork_evidence (
                validator_id, epoch_id, root_a, root_b, signature_a, signature_b,
                proof_hash, snapshot_hash_a, snapshot_hash_b, detected_at, created_at
            ) VALUES (
                :validator_id, :epoch_id, :root_a, :root_b, :signature_a, :signature_b,
                :proof_hash, :snapshot_hash_a, :snapshot_hash_b, :detected_at, :created_at
            )
        """),
        {
            "validator_id": fork["validator_id"],
            "epoch_id": fork["epoch_id"],
            "root_a": fork["root_a"],
            "root_b": fork["root_b"],
            "signature_a": fork["signature_a"],
            "signature_b": fork["signature_b"],
            "proof_hash": fork["proof_hash"],
            "snapshot_hash_a": fork.get("snapshot_hash_a"),
            "snapshot_hash_b": fork.get("snapshot_hash_b"),
            "detected_at": fork.get("detected_at", now),
            "created_at": now,
        },
    )
    _maybe_commit(session, auto_commit)
