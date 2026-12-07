"""
Discrete topological gradients for scalar slices of R(k, p, t) on a graph.

Continuum target (informal):

    ∇R(k, p, x, t)  over latent topology x

Here we only assume a finite graph (nodes = basins / users / tracks / regions).
For a fixed (kind, phase), f_i := R_{k,p}(node_i). Then:

  - edge gradient:    g_{i→j} = w_ij · (f_j - f_i)
  - nodal imbalance:  (Lf)_i = Σ_j w_ij · (f_i - f_j)   (weighted graph Laplacian)

(Lf)_i is the discrete analog of negative divergence of a gradient flux emanating
from i: positive (Lf)_i means i sits above its weighted neighborhood (local
"hill" / semantic overpressure); negative means local "well" / suction.

This module is intentionally tiny: it does not import Flask/SQLAlchemy. Callers
supply node ids and nonnegative edge weights from the club / latent graph.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping, MutableMapping, Tuple

__all__ = [
    "WeightedEdge",
    "edge_gradients",
    "graph_laplacian",
    "dirichlet_energy_from_field",
    "scalar_field_from_phase_slice",
]


@dataclass(frozen=True, slots=True)
class WeightedEdge:
    """Undirected semantic: store both endpoints; w >= 0."""

    u: str
    v: str
    w: float

    def __post_init__(self) -> None:
        if float(self.w) < 0.0:
            raise ValueError("edge weight must be nonnegative")
        if self.u == self.v:
            raise ValueError("self-loop not supported in this minimal kernel")


def scalar_field_from_phase_slice(
    tensors_by_node: Mapping[str, Any],
    kind: Any,
    phase: Any,
) -> Dict[str, float]:
    """
    Extract f_i = R_{k,p}(node_i) from per-node ResourcePhaseTensor-like objects.

    kind / phase should be ResourceKind / ThermodynamicPhase enums; typed as Any
    to keep this module free of heavy imports.
    """
    out: Dict[str, float] = {}
    for nid, tensor in tensors_by_node.items():
        getter = getattr(tensor, "get", None)
        if getter is None:
            continue
        out[str(nid)] = float(getter(kind, phase))
    return out


def edge_gradients(
    node_values: Mapping[str, float],
    edges: Iterable[WeightedEdge],
) -> Dict[Tuple[str, str], float]:
    """Directed edge keys (u,v) -> w * (f_v - f_u)."""
    grad: Dict[Tuple[str, str], float] = {}
    f = {str(k): float(v) for k, v in node_values.items()}
    for e in edges:
        fu = f.get(e.u, 0.0)
        fv = f.get(e.v, 0.0)
        grad[(e.u, e.v)] = float(e.w) * (fv - fu)
        grad[(e.v, e.u)] = float(e.w) * (fu - fv)
    return grad


def graph_laplacian(
    node_values: Mapping[str, float],
    edges: Iterable[WeightedEdge],
) -> Dict[str, float]:
    """
    (Lf)_i = Σ_j w_ij (f_i - f_j) for each node appearing in values or edges.
    """
    f: MutableMapping[str, float] = {str(k): float(v) for k, v in node_values.items()}
    acc: Dict[str, float] = {k: 0.0 for k in f}

    for e in edges:
        u, v, w = e.u, e.v, float(e.w)
        if u not in f:
            f[u] = 0.0
            acc[u] = 0.0
        if v not in f:
            f[v] = 0.0
            acc[v] = 0.0
        acc[u] += w * (f[u] - f[v])
        acc[v] += w * (f[v] - f[u])

    return acc


def dirichlet_energy_from_field(
    node_values: Mapping[str, float],
    edges: Iterable[WeightedEdge],
) -> float:
    """Σ_e w_e (f_v - f_u)² — scalar measure of spatial variation of one R(k,p) slice."""
    f = {str(k): float(v) for k, v in node_values.items()}
    s = 0.0
    for e in edges:
        fu = f.get(e.u, 0.0)
        fv = f.get(e.v, 0.0)
        s += float(e.w) * (fv - fu) ** 2
    return s
