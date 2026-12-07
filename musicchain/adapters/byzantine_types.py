"""
Canonical Byzantine adversarial event algebra for the Economic VM stress oracle.

Scenarios are sequences over ``AdversarialEvent``; traces are replayable artifacts.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class ByzantineMode(str, Enum):
    EQUIVOCATION = "equivocation"
    DELAYED_SNAPSHOT = "delayed_snapshot"
    CORRUPTED_DELTA = "corrupted_delta"
    PARTITIONED_QUORUM = "partitioned_quorum"
    REPLAY_DESYNC = "replay_desync"
    MERKLE_STALE_PROPAGATION = "merkle_stale_propagation"
    TIMESTAMP_SPOOF = "timestamp_spoof"


class ConsensusOutcome(str, Enum):
    SLASH = "SLASH"
    SAFE_MODE = "SAFE_MODE"
    SOFT_REJECT = "SOFT_REJECT"
    RECONCILE = "RECONCILE"
    NONE = "NONE"


@dataclass(frozen=True)
class AdversarialEvent:
    """Single typed attack in the adversarial event algebra."""

    epoch: int
    mode: ByzantineMode
    payload: Dict[str, Any]
    expected_effect: str
    phase: str = "pre"
    attack_id: str = ""
    node_id: int = 0
    validator_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["mode"] = self.mode.value
        return d

    @classmethod
    def from_attack_log_entry(cls, entry: Dict[str, Any]) -> "AdversarialEvent":
        return cls(
            epoch=int(entry["epoch"]),
            mode=ByzantineMode(entry["mode"]),
            payload={
                "phase": entry.get("phase"),
                "intensity": entry.get("intensity"),
                "result": entry.get("result"),
                "node_id": entry.get("node_id"),
                "validator_id": entry.get("validator_id"),
            },
            expected_effect=entry.get("expected_effect", ""),
            phase=entry.get("phase", "pre"),
            attack_id=entry.get("attack_id", ""),
            node_id=int(entry.get("node_id", 0)),
            validator_id=str(entry.get("validator_id", "")),
        )


@dataclass
class DetectionSignal:
    """
    Pass-1 raw observation only — no layer, mode, or outcome attribution.

    Semantic interpretation is exclusively Pass-2 responsibility.
    """

    signal_id: str
    epoch: int
    signal_type: str
    node_id: Optional[int] = None
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DetectionEvent:
    """Pass-2 attributed detection (subsystem + outcome)."""

    epoch: int
    detection_layer: str
    detection_mechanism: str
    attack_id: Optional[str] = None
    mode: Optional[str] = None
    outcome: str = ""
    signal_ids: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AttackEvaluation:
    """Pass-2 correctness verdict for one injected attack."""

    attack_id: str
    mode: str
    epoch: int
    expected_layer: str
    actual_layer: Optional[str]
    expected_outcome: str
    actual_outcome: str
    detected: bool
    layer_match: bool
    outcome_match: bool
    correct: bool
    invariants_violated: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionTrace:
    """Pass-1 execution trace (decoupled from evaluation)."""

    scenario: str
    seed: int
    attack_events: List[Dict[str, Any]] = field(default_factory=list)
    detection_signals: List[Dict[str, Any]] = field(default_factory=list)
    detection_events: List[Dict[str, Any]] = field(default_factory=list)
    epoch_roots: List[Dict[str, Any]] = field(default_factory=list)
    state_diff_log: List[Dict[str, Any]] = field(default_factory=list)
    replay_result: Dict[str, Any] = field(default_factory=dict)
    sim_event_log: List[Dict[str, Any]] = field(default_factory=list)
    fork_detection_summary: Dict[str, Any] = field(default_factory=dict)
    divergence_summary: Dict[str, Any] = field(default_factory=dict)

    def write(self, trace_dir: str | Path) -> Path:
        out = Path(trace_dir)
        out.mkdir(parents=True, exist_ok=True)

        def _write_jsonl(name: str, rows: List[Dict[str, Any]]) -> None:
            path = out / name
            path.write_text(
                "\n".join(json.dumps(r, sort_keys=True) for r in rows) + ("\n" if rows else ""),
                encoding="utf-8",
            )

        _write_jsonl("attack_log.jsonl", self.attack_events)
        _write_jsonl("detection_signals.jsonl", self.detection_signals)
        _write_jsonl("detection_events.jsonl", self.detection_events)
        _write_jsonl("epoch_roots.jsonl", self.epoch_roots)
        _write_jsonl("state_diff_log.jsonl", self.state_diff_log)
        (out / "replay_result.json").write_text(
            json.dumps(self.replay_result, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        (out / "trace_meta.json").write_text(
            json.dumps(
                {
                    "scenario": self.scenario,
                    "seed": self.seed,
                    "fork_detection_summary": self.fork_detection_summary,
                    "divergence_summary": self.divergence_summary,
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        return out

    @classmethod
    def load(cls, trace_dir: str | Path) -> "ExecutionTrace":
        out = Path(trace_dir)

        def _read_jsonl(name: str) -> List[Dict[str, Any]]:
            path = out / name
            if not path.exists():
                return []
            lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            return [json.loads(ln) for ln in lines]

        meta = json.loads((out / "trace_meta.json").read_text(encoding="utf-8"))
        replay = {}
        replay_path = out / "replay_result.json"
        if replay_path.exists():
            replay = json.loads(replay_path.read_text(encoding="utf-8"))

        signals = _read_jsonl("detection_signals.jsonl")
        if not signals:
            signals = _read_jsonl("detection_events.jsonl")

        return cls(
            scenario=meta.get("scenario", ""),
            seed=int(meta.get("seed", 0)),
            attack_events=_read_jsonl("attack_log.jsonl"),
            detection_signals=signals,
            detection_events=_read_jsonl("detection_events.jsonl"),
            epoch_roots=_read_jsonl("epoch_roots.jsonl"),
            state_diff_log=_read_jsonl("state_diff_log.jsonl"),
            replay_result=replay,
            fork_detection_summary=meta.get("fork_detection_summary", {}),
            divergence_summary=meta.get("divergence_summary", {}),
        )
