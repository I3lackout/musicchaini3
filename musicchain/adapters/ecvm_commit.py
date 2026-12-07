from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

from musicchain.graph.economic_graph_engine import create_economic_engine
from musicchain.graph.economic_graph_models import EconomicMode, EdgeType, NodeType, TemporalEconEdge, TemporalEconState


def _to_decimal_dict(raw: Dict[str, Any]) -> Dict[str, Decimal]:
    return {
        "mccc": Decimal(str(raw.get("mccc", 0))),
        "fuel": Decimal(str(raw.get("fuel", 0))),
        "gas": Decimal(str(raw.get("gas", 0))),
        "itc": Decimal(str(raw.get("itc", 0))),
    }


def build_edge(
    *,
    source_user_id: int,
    target_user_id: int,
    edge_type: EdgeType,
    category: str,
    mode: EconomicMode,
    count: int = 1,
    context: Optional[Dict[str, Any]] = None,
) -> TemporalEconEdge:
    return TemporalEconEdge(
        source=f"user:{source_user_id}",
        target=f"user:{target_user_id}",
        event_type=edge_type,
        category=category,
        mode=mode,
        count=count,
        context=context or {},
    )


def compute_transition(
    *,
    listener: Any,
    creator: Any,
    edge: TemporalEconEdge,
) -> Tuple[Dict[str, Dict[str, Decimal]], Dict[str, Any], Dict[str, Any]]:
    state = TemporalEconState()

    source_node = state.ensure_node(edge.source, NodeType.USER)
    target_node = state.ensure_node(edge.target, NodeType.USER)
    source_node.tier = getattr(listener, "badge", None) or "Iron"
    target_node.tier = getattr(creator, "badge", None) or "Iron"

    engine = create_economic_engine()
    transition = engine.apply_edge(state, edge)

    if transition.meta.get("quarantined"):
        violations = transition.meta.get("violations")
        raise RuntimeError(f"ECVM transition quarantined: {violations}")

    delta = transition.delta
    rewards: Dict[str, Dict[str, Decimal]] = {
        "listener": _to_decimal_dict(delta.get("activist", {})),
        "creator": _to_decimal_dict(delta.get("creator", {})),
        "chain": _to_decimal_dict(delta.get("chain", {})),
    }

    return rewards, edge.to_dict(), transition.to_dict()
