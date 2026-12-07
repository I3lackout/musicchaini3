"""
Phase 17.1 — Deterministic multi-node Economic VM cluster simulator.

Provides adversarial truth generation: N isolated node DBs, event-sourced
replay, fork injection, delayed snapshots, and cross-node divergence metrics.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from musicchain.graph.economic_graph_models import (
    EconomicMode,
    EdgeType,
    TemporalEconEdge,
    TemporalEconState,
)
from musicchain.adapters.simulation_rng import DeterministicRNG
from musicchain.adapters.tia_rewards import (
    ensure_ecvm_persistence_table,
    ensure_state_snapshot_table,
    get_economic_engine,
    persist_ecvm_edge_transition,
)
from musicchain.adapters.economic_vm_persistence import (
    ensure_economic_vm_tables,
    load_epoch_seal,
    persist_snapshot_signature,
)
from musicchain.adapters.epoch_finalization import close_epoch
from musicchain.adapters.fork_detector import detect_validator_forks, run_fork_detection_and_slash
from musicchain.adapters.economic_vm_startup import reset_startup_audit_state

logger = logging.getLogger(__name__)


@dataclass
class SimEvent:
    """Append-only event for deterministic replay."""

    seq: int
    event_type: str
    node_id: int
    epoch_id: Optional[int]
    payload: Dict[str, Any]
    ts: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DivergenceReport:
    """Cross-node state / root divergence summary."""

    divergent_epochs: List[int]
    roots_by_epoch: Dict[str, Dict[int, str]]
    merkle_by_epoch: Dict[str, Dict[int, str]]
    consensus_failure_rate: float
    total_epochs: int
    fork_events_detected: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ClusterSimulationArtifacts:
    fork_events: List[Dict[str, Any]]
    state_divergence_graph: Dict[str, Any]
    epoch_consensus_failure_rate: float
    event_log: List[Dict[str, Any]]
    time_to_detection_ms: Optional[float] = None

    def write(self, output_dir: str | Path) -> Path:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "fork_events.log").write_text(
            "\n".join(json.dumps(e) for e in self.fork_events) + "\n",
            encoding="utf-8",
        )
        (out / "state_divergence_graph.json").write_text(
            json.dumps(self.state_divergence_graph, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        (out / "epoch_consensus_failure_rate.json").write_text(
            json.dumps(
                {"rate": self.epoch_consensus_failure_rate},
                indent=2,
            ),
            encoding="utf-8",
        )
        (out / "event_log.jsonl").write_text(
            "\n".join(json.dumps(e) for e in self.event_log) + "\n",
            encoding="utf-8",
        )
        return out


class SimulatedNode:
    """One logical node with isolated in-memory DB and hot economic state."""

    def __init__(self, node_id: int, cluster_seed: int, validator_ids: List[str]):
        self.node_id = node_id
        self.cluster_seed = cluster_seed
        self.validator_ids = validator_ids
        self.rng = DeterministicRNG(cluster_seed, f"node_{node_id}")
        self.engine = create_engine(
            f"sqlite:///:memory:",
            connect_args={"check_same_thread": False},
        )
        self._Session = sessionmaker(bind=self.engine)
        self.state = TemporalEconState()
        self.pending_epochs: Dict[int, int] = {}  # epoch_id -> deliver_at_step
        self._step = 0
        self._bootstrap()

    def session(self):
        return self._Session()

    def _bootstrap(self) -> None:
        db = self.session()
        try:
            ensure_state_snapshot_table(db)
            ensure_ecvm_persistence_table(db)
            ensure_economic_vm_tables(db)
            db.commit()
        finally:
            db.close()

    def apply_edge(self, edge: TemporalEconEdge) -> int:
        eng = get_economic_engine()
        pre = TemporalEconState.from_dict(self.state.to_dict())
        transition = eng.apply_edge(self.state, edge)
        db = self.session()
        try:
            seq = persist_ecvm_edge_transition(
                db,
                edge=edge.to_dict(),
                transition=transition.to_dict(),
            )
            db.commit()
            return int(seq or 0)
        finally:
            db.close()

    def close_epoch(self, epoch_id: int) -> Dict[str, Any]:
        if epoch_id in self.pending_epochs:
            return {"success": False, "delayed": True, "epoch_id": epoch_id}

        reset_startup_audit_state()
        db = self.session()
        try:
            result = close_epoch(
                db,
                self.state,
                epoch_id=epoch_id,
                config={"sealing": {"multisig": {"threshold": 1}}},
            )
            db.commit()
            return result
        finally:
            db.close()

    def deliver_pending_epochs(self) -> List[int]:
        delivered = [
            eid for eid, at in self.pending_epochs.items() if at <= self._step
        ]
        for eid in delivered:
            del self.pending_epochs[eid]
        return delivered

    def tick(self) -> None:
        self._step += 1

    def schedule_delayed_epoch(self, epoch_id: int, delay_steps: int) -> None:
        self.pending_epochs[epoch_id] = self._step + delay_steps

    def get_epoch_seal(self, epoch_id: int) -> Optional[Dict[str, Any]]:
        db = self.session()
        try:
            return load_epoch_seal(db, epoch_id)
        finally:
            db.close()

    def get_system_root(self, epoch_id: int) -> Optional[str]:
        seal = self.get_epoch_seal(epoch_id)
        return seal.get("system_root") if seal else None

    def get_merkle_root(self, epoch_id: int) -> Optional[str]:
        db = self.session()
        try:
            row = db.execute(
                text("""
                    SELECT merkle_root FROM economic_checkpoints
                    WHERE sequence_number = (
                        SELECT edge_sequence FROM epoch_seals WHERE epoch_id = :e
                    )
                """),
                {"e": epoch_id},
            ).fetchone()
            return row[0] if row else None
        finally:
            db.close()

    def inject_conflicting_signatures(
        self,
        validator_id: str,
        epoch_id: int,
        root_a: str,
        root_b: str,
    ) -> None:
        db = self.session()
        try:
            for snap_hash, root, sig in (
                (f"sim_fork_a_{epoch_id}", root_a, f"sig_a_{self.node_id}"),
                (f"sim_fork_b_{epoch_id}", root_b, f"sig_b_{self.node_id}"),
            ):
                persist_snapshot_signature(
                    db,
                    {
                        "snapshot_hash": snap_hash,
                        "epoch_id": epoch_id,
                        "validator_id": validator_id,
                        "signature_algorithm": "ECDSA_SHA256",
                        "signature_value": sig,
                        "public_key": "sim_pk",
                        "signing_timestamp": datetime.utcnow().isoformat(),
                        "signature_metadata": json.dumps({"system_root": root}),
                        "system_root": root,
                    },
                    auto_commit=False,
                )
            db.commit()
        finally:
            db.close()

    def _resolve_snapshot_state_dict(
        self, db: Any, epoch_id: int
    ) -> Optional[Dict[str, Any]]:
        """Decode economic_graph_state_snapshot row into a flat state dict."""
        from musicchain.adapters.proof_compression import decompress_json_payload
        from musicchain.adapters.snapshot_delta_store import (
            apply_account_delta,
            unpack_snapshot_storage,
        )

        row = db.execute(
            text(
                "SELECT state_json FROM economic_graph_state_snapshot WHERE epoch_id = :e"
            ),
            {"e": epoch_id},
        ).fetchone()
        if not row:
            return None

        stored = json.loads(row[0])
        storage = stored.get("storage") or {}
        kind = storage.get("kind", "full")
        payload = storage.get("payload")
        if payload is None:
            return None
        payload_str = (
            json.dumps(payload, sort_keys=True, default=str)
            if isinstance(payload, dict)
            else str(payload)
        )
        parent_epoch = storage.get("parent_epoch_id")
        parent_state = None
        if kind == "delta" and parent_epoch:
            parent_state = self._resolve_snapshot_state_dict(db, int(parent_epoch))
        try:
            return unpack_snapshot_storage(
                kind,
                payload_str,
                parent_state_dict=parent_state,
            )
        except Exception:
            if isinstance(payload, dict) and payload.get("_compression"):
                payload = decompress_json_payload(payload)
            if kind == "full":
                return payload.get("state") if isinstance(payload, dict) else payload
            if parent_state is not None:
                return apply_account_delta(parent_state, payload)
        return None

    def corrupt_snapshot_storage(
        self,
        epoch_id: int,
        *,
        inflation_factor: float = 1.05,
    ) -> Dict[str, Any]:
        """
        Inject semantically invalid state while preserving snapshot envelope structure.

        Inflates ``total_mccc_supply`` without matching fuel burn — economic integrity attack.
        """
        db = self.session()
        try:
            row = db.execute(
                text(
                    "SELECT state_json FROM economic_graph_state_snapshot WHERE epoch_id = :e"
                ),
                {"e": epoch_id},
            ).fetchone()
            if not row:
                return {"success": False, "error": f"No snapshot for epoch {epoch_id}"}

            stored = json.loads(row[0])
            storage = stored.get("storage") or {}
            kind = storage.get("kind", "full")
            state_dict = self._resolve_snapshot_state_dict(db, epoch_id)
            if not state_dict:
                return {"success": False, "error": "Could not decode snapshot state"}

            old_supply = state_dict.get("total_mccc_supply", "0")
            try:
                new_supply = str(float(old_supply) * inflation_factor)
            except (TypeError, ValueError):
                new_supply = old_supply
            state_dict["total_mccc_supply"] = new_supply

            if kind == "full":
                storage["payload"] = {"state": state_dict, "kind": "full"}
            else:
                from musicchain.adapters.snapshot_delta_store import compute_account_delta

                parent_epoch = storage.get("parent_epoch_id") or max(epoch_id - 1, 0)
                parent_state = self._resolve_snapshot_state_dict(db, int(parent_epoch))
                if parent_state is None:
                    return {"success": False, "error": "Missing parent for delta corruption"}
                storage["payload"] = compute_account_delta(parent_state, state_dict)

            stored["storage"] = storage
            db.execute(
                text(
                    "UPDATE economic_graph_state_snapshot SET state_json = :sj WHERE epoch_id = :e"
                ),
                {"sj": json.dumps(stored, sort_keys=True, default=str), "e": epoch_id},
            )
            self.state = TemporalEconState.from_dict(state_dict)
            db.commit()

            # Desync seal commitment from corrupted storage (semantic attack surface).
            inflated_root = f"corrupt_{epoch_id}_{new_supply}"
            db.execute(
                text(
                    "UPDATE epoch_seals SET system_root = :sr WHERE epoch_id = :e"
                ),
                {"sr": inflated_root, "e": epoch_id},
            )
            db.commit()
            return {
                "success": True,
                "epoch_id": epoch_id,
                "old_supply": old_supply,
                "new_supply": new_supply,
                "inflation_factor": inflation_factor,
            }
        finally:
            db.close()

    def inject_stale_merkle_root(
        self,
        epoch_id: int,
        stale_epoch_id: int,
    ) -> Dict[str, Any]:
        """Overwrite checkpoint Merkle root with a stale value from a prior epoch."""
        stale = self.get_merkle_root(stale_epoch_id)
        if not stale:
            return {"success": False, "error": f"No merkle root at epoch {stale_epoch_id}"}

        db = self.session()
        try:
            seq_row = db.execute(
                text("SELECT edge_sequence FROM epoch_seals WHERE epoch_id = :e"),
                {"e": epoch_id},
            ).fetchone()
            if not seq_row:
                return {"success": False, "error": f"No seal for epoch {epoch_id}"}
            seq = int(seq_row[0])
            db.execute(
                text(
                    "UPDATE economic_checkpoints SET merkle_root = :mr WHERE sequence_number = :s"
                ),
                {"mr": stale, "s": seq},
            )
            db.commit()
            return {
                "success": True,
                "epoch_id": epoch_id,
                "stale_epoch_id": stale_epoch_id,
                "stale_merkle_root": stale,
            }
        finally:
            db.close()

    def import_epoch_artifacts(self, leader: "SimulatedNode", epoch_id: int) -> None:
        """Replicate finalized epoch package from leader (honest broadcast path)."""
        from musicchain.adapters.economic_vm_persistence import (
            load_epoch_seal,
            persist_epoch_seal,
        )

        src = leader.session()
        dst = self.session()
        try:
            self.state = TemporalEconState.from_dict(leader.state.to_dict())

            seal = load_epoch_seal(src, epoch_id)
            if seal:
                persist_epoch_seal(dst, seal, auto_commit=False)

            snap = src.execute(
                text("""
                    SELECT epoch_id, snapshot_at, edge_sequence, state_json, node_count,
                           edge_count, protocol_version, snapshot_hash,
                           snapshot_terminal_edge_hash, snapshot_kind, parent_epoch_id,
                           storage_compression
                    FROM economic_graph_state_snapshot WHERE epoch_id = :e
                """),
                {"e": epoch_id},
            ).fetchone()
            if snap:
                m = dict(snap._mapping) if hasattr(snap, "_mapping") else {
                    "epoch_id": snap[0],
                    "snapshot_at": snap[1],
                    "edge_sequence": snap[2],
                    "state_json": snap[3],
                    "node_count": snap[4],
                    "edge_count": snap[5],
                    "protocol_version": snap[6],
                    "snapshot_hash": snap[7],
                    "snapshot_terminal_edge_hash": snap[8],
                    "snapshot_kind": snap[9] if len(snap) > 9 else "full",
                    "parent_epoch_id": snap[10] if len(snap) > 10 else None,
                    "storage_compression": snap[11] if len(snap) > 11 else None,
                }
                dst.execute(
                    text("DELETE FROM economic_graph_state_snapshot WHERE epoch_id = :e"),
                    {"e": epoch_id},
                )
                dst.execute(
                    text("""
                        INSERT INTO economic_graph_state_snapshot (
                            epoch_id, snapshot_at, edge_sequence, state_json, node_count,
                            edge_count, protocol_version, snapshot_hash,
                            snapshot_terminal_edge_hash, snapshot_kind, parent_epoch_id,
                            storage_compression
                        ) VALUES (
                            :epoch_id, :snapshot_at, :edge_sequence, :state_json, :node_count,
                            :edge_count, :protocol_version, :snapshot_hash,
                            :snapshot_terminal_edge_hash, :snapshot_kind, :parent_epoch_id,
                            :storage_compression
                        )
                    """),
                    m,
                )

            sig_rows = src.execute(
                text("""
                    SELECT snapshot_hash, epoch_id, validator_id, signature_algorithm,
                           signature_value, public_key, signing_timestamp,
                           signature_metadata, system_root
                    FROM snapshot_signatures WHERE epoch_id = :e
                """),
                {"e": epoch_id},
            ).fetchall()
            for row in sig_rows:
                m = dict(row._mapping) if hasattr(row, "_mapping") else {
                    "snapshot_hash": row[0],
                    "epoch_id": row[1],
                    "validator_id": row[2],
                    "signature_algorithm": row[3],
                    "signature_value": row[4],
                    "public_key": row[5],
                    "signing_timestamp": row[6],
                    "signature_metadata": row[7],
                    "system_root": row[8] if len(row) > 8 else "",
                }
                persist_snapshot_signature(dst, m, auto_commit=False)

            dst.commit()
        finally:
            src.close()
            dst.close()

    def run_fork_detection(self) -> Dict[str, Any]:
        reset_startup_audit_state()
        db = self.session()
        try:
            forks = detect_validator_forks(db)
            if forks:
                return run_fork_detection_and_slash(
                    db, auto_commit=True, enter_safe_mode=False
                )
            return {"success": True, "forks_detected": 0}
        finally:
            db.close()


class EconomicVMClusterSimulator:
    """
    N-node deterministic cluster for Byzantine injection and divergence analysis.

    Same ``seed`` + event log → identical fork traces (replay mode).
    """

    def __init__(
        self,
        seed: int,
        validator_count: int = 3,
        *,
        node_count: Optional[int] = None,
    ):
        from musicchain.adapters.economic_vm_startup import set_simulation_bypass
        from musicchain.adapters.tia_rewards import reset_economic_engine_cache

        set_simulation_bypass(True)
        reset_economic_engine_cache()
        self.seed = seed
        self.validator_count = validator_count
        self.node_count = node_count or min(3, validator_count)
        self.cluster_rng = DeterministicRNG(seed, "cluster")
        self.validator_ids = [
            f"validator_{i + 1:03d}" for i in range(validator_count)
        ]
        self.nodes = [
            SimulatedNode(i, seed, self.validator_ids)
            for i in range(self.node_count)
        ]
        self.event_log: List[SimEvent] = []
        self._seq = 0
        self._epochs_closed = 0
        self._fork_detection_times: List[float] = []
        self._active_partition: Optional[Tuple[set[int], set[int]]] = None
        self._desync_until: Dict[int, int] = {}
        self._timestamp_spoof_epochs: Dict[int, int] = {}
        self._merkle_stale_lag: Dict[int, int] = {}
        self._blocked_replication: set[int] = set()

    def _emit(
        self,
        event_type: str,
        node_id: int,
        epoch_id: Optional[int],
        payload: Dict[str, Any],
    ) -> SimEvent:
        self._seq += 1
        ev = SimEvent(
            seq=self._seq,
            event_type=event_type,
            node_id=node_id,
            epoch_id=epoch_id,
            payload=payload,
        )
        self.event_log.append(ev)
        return ev

    def _deterministic_edge(self, epoch_id: int) -> TemporalEconEdge:
        from musicchain.adapters.simulation_mode import set_simulation_epoch, simulation_now

        set_simulation_epoch(epoch_id)
        src = f"user:{(epoch_id % 5) + 1}"
        tgt = f"user:{(epoch_id % 7) + 2}"
        return TemporalEconEdge(
            src,
            tgt,
            EdgeType.LIKE,
            "track_interactions",
            EconomicMode.TRIAD,
            timestamp=simulation_now("edge"),
        )

    def step_epoch(self, epoch_id: int) -> Dict[str, Any]:
        """Apply one deterministic edge on all nodes and close the epoch."""
        from musicchain.adapters.simulation_mode import set_simulation_epoch

        set_simulation_epoch(epoch_id)
        edge = self._deterministic_edge(epoch_id)
        edge_results: Dict[int, int] = {}

        for node in self.nodes:
            node.tick()
            delivered = node.deliver_pending_epochs()
            for _ in delivered:
                self._emit("DELAYED_DELIVERY", node.node_id, epoch_id, {})

        for node in self.nodes:
            seq = node.apply_edge(
                edge if node.node_id not in self._timestamp_spoof_epochs
                or self._timestamp_spoof_epochs[node.node_id] != epoch_id
                else self._spoofed_edge(epoch_id)
            )
            edge_results[node.node_id] = seq
            self._emit(
                "EDGE_APPLIED",
                node.node_id,
                epoch_id,
                {"edge_sequence": seq, "edge": edge.to_dict()},
            )

        close_results: Dict[int, Dict[str, Any]] = {}
        leader = self.nodes[0]

        if epoch_id not in leader.pending_epochs:
            result = leader.close_epoch(epoch_id)
            close_results[leader.node_id] = result
            self._emit("EPOCH_CLOSED", leader.node_id, epoch_id, result)
            if result.get("success"):
                self._epochs_closed += 1

        for follower in self.nodes[1:]:
            if epoch_id in follower.pending_epochs:
                close_results[follower.node_id] = {
                    "success": False,
                    "delayed": True,
                }
                continue
            if epoch_id not in leader.pending_epochs and close_results.get(
                leader.node_id, {}
            ).get("success"):
                if (
                    follower.node_id in self._desync_until
                    and epoch_id < self._desync_until[follower.node_id]
                ):
                    close_results[follower.node_id] = {
                        "success": False,
                        "desynced": True,
                    }
                    self._emit(
                        "REPLAY_DESYNC_SKIP",
                        follower.node_id,
                        epoch_id,
                        {"skip_until": self._desync_until[follower.node_id]},
                    )
                    continue
                if not self._can_replicate(leader.node_id, follower.node_id):
                    close_results[follower.node_id] = {
                        "success": False,
                        "partitioned": True,
                    }
                    self._emit(
                        "PARTITION_SKIP",
                        follower.node_id,
                        epoch_id,
                        {"leader": leader.node_id},
                    )
                    continue
                follower.import_epoch_artifacts(leader, epoch_id)
                close_results[follower.node_id] = {
                    "success": True,
                    "replicated": True,
                    "epoch_id": epoch_id,
                    "system_root": leader.get_system_root(epoch_id),
                }
                self._emit("EPOCH_REPLICATED", follower.node_id, epoch_id, close_results[follower.node_id])
            else:
                close_results[follower.node_id] = {"success": False, "skipped": True}

        return {
            "epoch_id": epoch_id,
            "edge_results": edge_results,
            "close_results": close_results,
        }

    def _spoofed_edge(self, epoch_id: int) -> TemporalEconEdge:
        """Edge with adversarial timestamp (hash-valid structure, divergent content)."""
        from musicchain.adapters.simulation_mode import simulation_now

        edge = self._deterministic_edge(epoch_id)
        edge.timestamp = simulation_now(f"spoof-{epoch_id}")
        return edge

    def _can_replicate(self, leader_id: int, follower_id: int) -> bool:
        if self._active_partition is None:
            return True
        group_a, group_b = self._active_partition
        if leader_id in group_a and follower_id in group_a:
            return True
        if leader_id in group_b and follower_id in group_b:
            return True
        return False

    def inject_partition(
        self,
        group_a: List[int],
        group_b: List[int],
        *,
        epoch_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Simulate network partition between node groups."""
        ga, gb = set(group_a), set(group_b)
        self._active_partition = (ga, gb)
        payload = {"group_a": sorted(ga), "group_b": sorted(gb)}
        self._emit("PARTITION_INJECTED", 0, epoch_id, payload)
        return payload

    def clear_partition(self, epoch_id: Optional[int] = None) -> None:
        self._active_partition = None
        self._emit("PARTITION_CLEARED", 0, epoch_id, {})

    def inject_corrupted_delta(
        self,
        node_id: int,
        epoch_id: int,
        *,
        inflation_factor: float = 1.05,
    ) -> Dict[str, Any]:
        """Semantic-invalid delta/storage on one node (post-epoch attack)."""
        result = self.nodes[node_id].corrupt_snapshot_storage(
            epoch_id, inflation_factor=inflation_factor
        )
        self._emit(
            "CORRUPTED_DELTA_INJECTED",
            node_id,
            epoch_id,
            {**result, "inflation_factor": inflation_factor},
        )
        return result

    def inject_stale_merkle(
        self,
        node_id: int,
        epoch_id: int,
        lag_epochs: int = 1,
    ) -> Dict[str, Any]:
        """Serve stale Merkle root on one node (cache propagation lag)."""
        stale_epoch = max(1, epoch_id - lag_epochs)
        result = self.nodes[node_id].inject_stale_merkle_root(epoch_id, stale_epoch)
        self._merkle_stale_lag[node_id] = lag_epochs
        self._emit(
            "MERKLE_STALE_INJECTED",
            node_id,
            epoch_id,
            {**result, "lag_epochs": lag_epochs},
        )
        return result

    def inject_replay_desync(
        self,
        node_id: int,
        skip_until_epoch: int,
    ) -> Dict[str, Any]:
        """Skip epoch replication until ``skip_until_epoch`` (replay divergence)."""
        self._desync_until[node_id] = skip_until_epoch
        payload = {"node_id": node_id, "skip_until_epoch": skip_until_epoch}
        self._emit("REPLAY_DESYNC_INJECTED", node_id, skip_until_epoch, payload)
        return payload

    def inject_timestamp_spoof(self, node_id: int, epoch_id: int) -> Dict[str, Any]:
        """Schedule adversarial edge timestamp for one node at ``epoch_id``."""
        self._timestamp_spoof_epochs[node_id] = epoch_id
        payload = {"node_id": node_id, "epoch_id": epoch_id}
        self._emit("TIMESTAMP_SPOOF_SCHEDULED", node_id, epoch_id, payload)
        return payload

    def run_fork_detection_all(self) -> Dict[str, Any]:
        """Run fork detection on leader node (deduplicated cluster-wide view)."""
        result = self.nodes[0].run_fork_detection()
        forks = int(result.get("forks_detected", 0) or 0)
        slashed = len(result.get("slashed_validators", []) or [])
        return {
            "forks_detected": forks,
            "slashing_events": slashed,
            "per_node": {0: result},
        }

    def compute_divergence_depth(self) -> int:
        """Longest consecutive run of epochs with cross-node root mismatch."""
        div = self.detect_divergence()
        if not div.divergent_epochs:
            return 0
        epochs = sorted(div.divergent_epochs)
        best = cur = 1
        for i in range(1, len(epochs)):
            if epochs[i] == epochs[i - 1] + 1:
                cur += 1
                best = max(best, cur)
            else:
                cur = 1
        return best

    def compute_max_state_root_distance(self) -> int:
        """Count of epochs where nodes disagree on system root."""
        return len(self.detect_divergence().divergent_epochs)

    def measure_detection_latency_epochs(
        self,
        attack_epoch: int,
        *,
        attack_modes: Optional[set[str]] = None,
    ) -> Optional[int]:
        """
        Epochs from attack injection to first observable detection signal.

        Returns None if never detected.
        """
        attack_modes = attack_modes or {
            "FORK_DETECTED",
            "PARTITION_SKIP",
            "CORRUPTED_DELTA_INJECTED",
        }
        detection_epoch: Optional[int] = None
        for ev in self.event_log:
            if ev.epoch_id is None or ev.epoch_id < attack_epoch:
                continue
            if ev.event_type == "FORK_DETECTED":
                detection_epoch = ev.epoch_id
                break
        if detection_epoch is None:
            div = self.detect_divergence()
            if div.divergent_epochs:
                for eid in sorted(div.divergent_epochs):
                    if eid >= attack_epoch:
                        detection_epoch = eid
                        break
        if detection_epoch is None:
            return None
        return max(0, detection_epoch - attack_epoch)

    def inject_fork(
        self,
        validator_id: str,
        epoch_id: int,
        *,
        node_id: int = 0,
        root_a: Optional[str] = None,
        root_b: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Force conflicting system roots for one validator at one epoch."""
        node = self.nodes[node_id]
        if root_a is None or root_b is None:
            root_a, root_b = node.rng.fork_roots(epoch_id)

        node.inject_conflicting_signatures(validator_id, epoch_id, root_a, root_b)
        payload = {
            "validator_id": validator_id,
            "epoch_id": epoch_id,
            "root_a": root_a,
            "root_b": root_b,
            "node_id": node_id,
        }
        self._emit("FORK_INJECTED", node_id, epoch_id, payload)

        t0 = datetime.utcnow()
        detection = node.run_fork_detection()
        elapsed_ms = (datetime.utcnow() - t0).total_seconds() * 1000
        self._fork_detection_times.append(elapsed_ms)
        self._emit("FORK_DETECTED", node_id, epoch_id, detection)
        return payload  # type: ignore[return-value]

    def inject_delayed_snapshot(
        self,
        node_id: int,
        epoch_id: int,
        delay_steps: int,
    ) -> None:
        self.nodes[node_id].schedule_delayed_epoch(epoch_id, delay_steps)
        self._emit(
            "DELAY_SCHEDULED",
            node_id,
            epoch_id,
            {"delay_steps": delay_steps},
        )

    def detect_divergence(self) -> DivergenceReport:
        """Compare system roots and merkle roots across nodes per epoch."""
        roots_by_epoch: Dict[int, Dict[int, str]] = {}
        merkle_by_epoch: Dict[int, Dict[int, str]] = {}
        all_epochs: set[int] = set()

        for node in self.nodes:
            db = node.session()
            try:
                rows = db.execute(
                    text("SELECT epoch_id, system_root FROM epoch_seals")
                ).fetchall()
                for row in rows:
                    eid = int(row[0])
                    all_epochs.add(eid)
                    roots_by_epoch.setdefault(eid, {})[node.node_id] = row[1]
            finally:
                db.close()

            for eid in list(all_epochs):
                mr = node.get_merkle_root(eid)
                if mr:
                    merkle_by_epoch.setdefault(eid, {})[node.node_id] = mr

        divergent: List[int] = []
        for eid in sorted(all_epochs):
            per_root = roots_by_epoch.get(eid, {})
            per_merkle = merkle_by_epoch.get(eid, {})
            root_vals = [per_root.get(n.node_id) for n in self.nodes]
            merkle_vals = [per_merkle.get(n.node_id) for n in self.nodes]

            missing_roots = any(v is None for v in root_vals)
            root_mismatch = len({v for v in root_vals if v is not None}) > 1
            present_merkle = {v for v in merkle_vals if v is not None}
            merkle_mismatch = len(present_merkle) > 1

            if missing_roots or root_mismatch or merkle_mismatch:
                divergent.append(eid)

        total = len(all_epochs) or 1
        failure_rate = len(divergent) / total

        fork_events = 0
        for node in self.nodes:
            db = node.session()
            try:
                fork_events += len(detect_validator_forks(db))
            finally:
                db.close()

        return DivergenceReport(
            divergent_epochs=sorted(divergent),
            roots_by_epoch={str(k): v for k, v in roots_by_epoch.items()},
            merkle_by_epoch={str(k): v for k, v in merkle_by_epoch.items()},
            consensus_failure_rate=failure_rate,
            total_epochs=len(all_epochs),
            fork_events_detected=fork_events,
        )

    def replay_from_event_log(
        self,
        events: Optional[List[SimEvent]] = None,
    ) -> Dict[str, Any]:
        """
        Replay events on a fresh cluster (same seed) for determinism checks.

        Supported: EDGE_APPLIED (via step_epoch), FORK_INJECTED, DELAY_SCHEDULED.
        """
        events = events or list(self.event_log)
        replay_sim = EconomicVMClusterSimulator(
            self.seed,
            self.validator_count,
            node_count=self.node_count,
        )
        epochs_done: set[int] = set()
        for ev in sorted(events, key=lambda e: e.seq):
            if ev.event_type == "DELAY_SCHEDULED" and ev.epoch_id is not None:
                replay_sim.inject_delayed_snapshot(
                    ev.node_id,
                    ev.epoch_id,
                    ev.payload.get("delay_steps", 1),
                )
            elif ev.event_type == "PARTITION_INJECTED":
                replay_sim.inject_partition(
                    ev.payload.get("group_a", []),
                    ev.payload.get("group_b", []),
                    epoch_id=ev.epoch_id,
                )
            elif ev.event_type == "PARTITION_CLEARED":
                replay_sim.clear_partition(ev.epoch_id)
            elif ev.event_type == "REPLAY_DESYNC_INJECTED":
                replay_sim.inject_replay_desync(
                    ev.node_id,
                    ev.payload.get("skip_until_epoch", ev.epoch_id or 1),
                )
            elif ev.event_type == "TIMESTAMP_SPOOF_SCHEDULED" and ev.epoch_id is not None:
                replay_sim.inject_timestamp_spoof(ev.node_id, ev.epoch_id)
            elif ev.event_type == "CORRUPTED_DELTA_INJECTED" and ev.epoch_id is not None:
                if ev.epoch_id not in epochs_done:
                    replay_sim.step_epoch(ev.epoch_id)
                    epochs_done.add(ev.epoch_id)
                replay_sim.inject_corrupted_delta(
                    ev.node_id,
                    ev.epoch_id,
                    inflation_factor=ev.payload.get("inflation_factor", 1.05),
                )
            elif ev.event_type == "MERKLE_STALE_INJECTED" and ev.epoch_id is not None:
                if ev.epoch_id not in epochs_done:
                    replay_sim.step_epoch(ev.epoch_id)
                    epochs_done.add(ev.epoch_id)
                lag = ev.payload.get("lag_epochs", 1)
                replay_sim.inject_stale_merkle(ev.node_id, ev.epoch_id, lag_epochs=lag)
            elif ev.event_type == "FORK_INJECTED" and ev.epoch_id is not None:
                p = ev.payload
                replay_sim.inject_fork(
                    p["validator_id"],
                    ev.epoch_id,
                    node_id=ev.node_id,
                    root_a=p.get("root_a"),
                    root_b=p.get("root_b"),
                )
            elif (
                ev.event_type in ("EPOCH_CLOSED", "EPOCH_REPLICATED")
                and ev.epoch_id is not None
                and ev.epoch_id not in epochs_done
            ):
                replay_sim.step_epoch(ev.epoch_id)
                epochs_done.add(ev.epoch_id)

        original_roots = self.detect_divergence().roots_by_epoch
        replay_roots = replay_sim.detect_divergence().roots_by_epoch
        fork_epochs = {
            ev.epoch_id
            for ev in events
            if ev.event_type == "FORK_INJECTED" and ev.epoch_id is not None
        }

        def _filter_roots(roots: Dict[str, Dict[int, str]]) -> Dict[str, Dict[int, str]]:
            return {
                k: v
                for k, v in roots.items()
                if int(k) not in fork_epochs
            }

        filtered_orig = _filter_roots(original_roots)
        filtered_replay = _filter_roots(replay_roots)
        return {
            "success": filtered_orig == filtered_replay,
            "honest_epochs_match": filtered_orig == filtered_replay,
            "epochs_replayed": len(epochs_done),
            "original_roots": original_roots,
            "replay_roots": replay_roots,
            "filtered_original_roots": filtered_orig,
            "filtered_replay_roots": filtered_replay,
        }

    def export_artifacts(self, output_dir: str | Path) -> ClusterSimulationArtifacts:
        div = self.detect_divergence()
        fork_events = [
            ev.to_dict()
            for ev in self.event_log
            if ev.event_type in ("FORK_INJECTED", "FORK_DETECTED")
        ]
        artifacts = ClusterSimulationArtifacts(
            fork_events=fork_events,
            state_divergence_graph={
                "divergent_epochs": div.divergent_epochs,
                "roots_by_epoch": div.roots_by_epoch,
                "merkle_by_epoch": div.merkle_by_epoch,
            },
            epoch_consensus_failure_rate=div.consensus_failure_rate,
            event_log=[ev.to_dict() for ev in self.event_log],
            time_to_detection_ms=(
                sum(self._fork_detection_times) / len(self._fork_detection_times)
                if self._fork_detection_times
                else None
            ),
        )
        artifacts.write(output_dir)
        return artifacts
