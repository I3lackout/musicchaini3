"""
Delta-based state transitions — store only account-level resource changes.

Instead of persisting full pre/post state bodies per edge, record compact deltas:

    { "account": "user:42", "mccc_delta": 500, "fuel_delta": -10, "gas_delta": 2 }

Replay folds deltas onto a checkpoint state; proofs still commit to
pre_state_hash / post_state_hash for cryptographic continuity.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, asdict
from decimal import Decimal
from typing import Any, Dict, List, Optional

from musicchain.graph.economic_graph_models import EconNode, TemporalEconState, NodeType
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.adapters.hash_domains import DELTA_DOMAIN, domain_hash

__all__ = [
    "AccountResourceDelta",
    "DeltaTransitionRecord",
    "compute_deltas_from_states",
    "apply_delta_record",
    "replay_state_with_deltas",
    "delta_record_hash",
    "delta_record_to_dict",
    "delta_record_from_dict",
]

_RESOURCE_TOKENS = ("mccc", "fuel", "gas")
_SUPPLY_FIELDS = (
    ("total_mccc_supply", "mccc"),
    ("total_fuel_supply", "fuel"),
    ("total_gas_supply", "gas"),
    ("total_burn_collected", "burn"),
)


def _dec_str(value: Decimal) -> str:
    return format(value, "f")


def _parse_dec(value: Any) -> Decimal:
    return Decimal(str(value))


@dataclass
class AccountResourceDelta:
    account: str
    mccc_delta: str = "0"
    fuel_delta: str = "0"
    gas_delta: str = "0"

    def has_change(self) -> bool:
        return any(
            _parse_dec(getattr(self, f"{t}_delta")) != 0 for t in _RESOURCE_TOKENS
        )

    def to_dict(self) -> Dict[str, str]:
        return {
            "account": self.account,
            "mccc_delta": self.mccc_delta,
            "fuel_delta": self.fuel_delta,
            "gas_delta": self.gas_delta,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "AccountResourceDelta":
        return cls(
            account=str(raw["account"]),
            mccc_delta=str(raw.get("mccc_delta", "0")),
            fuel_delta=str(raw.get("fuel_delta", "0")),
            gas_delta=str(raw.get("gas_delta", "0")),
        )


@dataclass
class DeltaTransitionRecord:
    edge_sequence: int
    account_deltas: List[AccountResourceDelta] = field(default_factory=list)
    global_supply_deltas: Dict[str, str] = field(default_factory=dict)
    edge_hash: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "edge_sequence": self.edge_sequence,
            "account_deltas": [d.to_dict() for d in self.account_deltas],
            "global_supply_deltas": dict(self.global_supply_deltas),
            "edge_hash": self.edge_hash,
            "metadata": self.metadata,
            "format": "delta_v1",
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "DeltaTransitionRecord":
        return cls(
            edge_sequence=int(raw["edge_sequence"]),
            account_deltas=[
                AccountResourceDelta.from_dict(d) for d in raw.get("account_deltas", [])
            ],
            global_supply_deltas={
                str(k): str(v) for k, v in (raw.get("global_supply_deltas") or {}).items()
            },
            edge_hash=str(raw.get("edge_hash", "")),
            metadata=dict(raw.get("metadata") or {}),
        )


def compute_deltas_from_states(
    pre_state: TemporalEconState,
    post_state: TemporalEconState,
) -> List[AccountResourceDelta]:
    """Diff account balances between two states; omit zero-change accounts."""
    all_accounts = set(pre_state.nodes.keys()) | set(post_state.nodes.keys())
    deltas: List[AccountResourceDelta] = []

    for account in sorted(all_accounts):
        pre_node = pre_state.nodes.get(account)
        post_node = post_state.nodes.get(account)
        row = AccountResourceDelta(account=account)
        changed = False
        for token in _RESOURCE_TOKENS:
            pre_bal = pre_node.get_balance(token) if pre_node else Decimal("0")
            post_bal = post_node.get_balance(token) if post_node else Decimal("0")
            diff = post_bal - pre_bal
            setattr(row, f"{token}_delta", _dec_str(diff))
            if diff != 0:
                changed = True
        if changed:
            deltas.append(row)
    return deltas


def compute_global_supply_deltas(
    pre_state: TemporalEconState,
    post_state: TemporalEconState,
) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for field_name, _ in _SUPPLY_FIELDS:
        pre_v = getattr(pre_state, field_name, Decimal("0"))
        post_v = getattr(post_state, field_name, Decimal("0"))
        diff = _parse_dec(post_v) - _parse_dec(pre_v)
        if diff != 0:
            out[field_name] = _dec_str(diff)
    return out


def build_delta_record(
    edge_sequence: int,
    pre_state: TemporalEconState,
    post_state: TemporalEconState,
    edge_hash: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> DeltaTransitionRecord:
    return DeltaTransitionRecord(
        edge_sequence=edge_sequence,
        account_deltas=compute_deltas_from_states(pre_state, post_state),
        global_supply_deltas=compute_global_supply_deltas(pre_state, post_state),
        edge_hash=edge_hash,
        metadata=metadata or {},
    )


def delta_record_hash(record: DeltaTransitionRecord) -> str:
    canonical = _canonical_json_dumps(record.to_dict())
    return domain_hash(DELTA_DOMAIN, canonical.encode("utf-8"))


def delta_record_to_dict(record: DeltaTransitionRecord) -> Dict[str, Any]:
    return record.to_dict()


def delta_record_from_dict(raw: Dict[str, Any]) -> DeltaTransitionRecord:
    return DeltaTransitionRecord.from_dict(raw)


def apply_delta_record(
    state: TemporalEconState,
    record: DeltaTransitionRecord,
    *,
    in_place: bool = True,
) -> TemporalEconState:
    """Apply one delta record to state (creates copy unless in_place=True)."""
    target = state if in_place else copy.deepcopy(state)

    for row in record.account_deltas:
        node = target.nodes.get(row.account)
        if node is None:
            node = EconNode(id=row.account, type=NodeType.USER)
            target.nodes[row.account] = node
        for token in _RESOURCE_TOKENS:
            delta = _parse_dec(getattr(row, f"{token}_delta"))
            if delta != 0:
                node.update_balance(token, delta)

    for field_name, _ in _SUPPLY_FIELDS:
        if field_name in record.global_supply_deltas:
            current = _parse_dec(getattr(target, field_name, Decimal("0")))
            setattr(target, field_name, current + _parse_dec(record.global_supply_deltas[field_name]))

    return target


def replay_state_with_deltas(
    initial_state: TemporalEconState,
    records: List[DeltaTransitionRecord],
) -> TemporalEconState:
    """Fold an ordered list of delta records onto a checkpoint state."""
    state = copy.deepcopy(initial_state)
    for record in sorted(records, key=lambda r: r.edge_sequence):
        apply_delta_record(state, record, in_place=True)
    return state


def deltas_match(
    computed: List[AccountResourceDelta],
    stored: List[AccountResourceDelta],
) -> bool:
    def _key(d: AccountResourceDelta) -> str:
        return d.account

    comp_map = {_key(d): d.to_dict() for d in computed}
    stor_map = {_key(d): d.to_dict() for d in stored}
    return comp_map == stor_map
