"""
Economic Graph State Machine - Core Data Models
Transition from monolithic evaluator to temporal economic graph infrastructure.

This transforms MusicChain from:
event → compute_delta → return dict

To:
event → node → edges → state transitions → aggregated ledger → replayable history
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, Any, Optional, List, Union
from datetime import datetime, date
from enum import Enum


class NodeType(Enum):
    """Economic entity types in the graph."""
    USER = "user"
    TRACK = "track"
    CHAIN = "chain"
    SESSION = "session"
    CAMPAIGN = "campaign"
    AIA_POOL = "aia_pool"
    ADVERTISING = "advertising"


class EdgeType(Enum):
    """Economic interaction types."""
    LIKE = "like"
    BOOST = "boost"
    FOLLOW = "follow"
    DOWNLOAD = "download"
    COMMENT = "comment"
    PLAYTIME = "playtime"
    TIP = "tip"
    LOVE = "love"
    STALK = "stalk"
    HUGG = "hugg"
    PROMOTE = "promote"
    COLLAB_REQUEST = "collab_request"
    INSPIRE = "inspire"
    PROPOSE_TRADE = "propose_trade"
    FAVOURITE = "favourite"
    MENTOR = "mentor"
    SEND_GIFT = "send_gift"
    REMIX_REQUEST = "remix_request"
    MINDBLOWN = "mindblown"
    PEEK = "peek"
    AIA_EXCHANGE = "aia_exchange"
    AD_VIEW = "ad_view"


class EconomicMode(Enum):
    """Economic computation modes."""
    MIRROR = "mirror"  # activist + creator get same rewards
    TRIAD = "triad"   # activist/creator/chain get different rewards
    ACTIVIST = "activist"  # only activist gets rewards
    CREATOR = "creator"    # only creator gets rewards


@dataclass
class EconNode:
    """
    Economic entity node in the graph.
    
    Represents any participant in the economic system:
    - Users (activists, creators)
    - Content (tracks, sessions, campaigns)
    - System entities (chain, aia pool)
    """
    id: str
    type: NodeType
    tier: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Economic state
    balances: Dict[str, Decimal] = field(default_factory=lambda: {
        "mccc": Decimal("0"),
        "fuel": Decimal("0"),
        "gas": Decimal("0"),
        "itc": Decimal("0"),
    })
    
    # Activity metrics
    interaction_count: int = 0
    total_burn_contributed: Decimal = Decimal("0")
    last_activity: Optional[datetime] = None
    
    def __post_init__(self):
        """Ensure balances are Decimal objects."""
        for token, value in self.balances.items():
            if not isinstance(value, Decimal):
                self.balances[token] = Decimal(str(value))
    
    def update_balance(self, token: str, amount: Union[Decimal, float, str]):
        """Update token balance safely."""
        if token not in self.balances:
            self.balances[token] = Decimal("0")
        
        self.balances[token] += Decimal(str(amount))
        self.last_activity = datetime.utcnow()
    
    def get_balance(self, token: str) -> Decimal:
        """Get token balance safely."""
        return self.balances.get(token, Decimal("0"))
    
    def get_total_value(self) -> Decimal:
        """Calculate total economic value across all tokens."""
        return sum(self.balances.values())


@dataclass
class TemporalEconEdge:
    """
    Time-indexed economic interaction edge.
    
    This is the core unit that transforms the system from stateless
    to temporal replayable economics.
    """
    source: str  # source node id
    target: str  # target node id
    event_type: EdgeType
    category: str  # track_interactions, sia_interactions, etc.
    mode: EconomicMode
    
    count: int = 1
    timestamp: datetime = field(default_factory=datetime.utcnow)
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Economic metadata (computed at execution)
    burn_rate: Optional[Decimal] = None
    tier_multipliers: Dict[str, Any] = field(default_factory=dict)
    delta_result: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Ensure event_type is EdgeType enum."""
        if isinstance(self.event_type, str):
            self.event_type = EdgeType(self.event_type)
        if isinstance(self.mode, str):
            self.mode = EconomicMode(self.mode)
    
    def get_time_key(self, granularity: str = "day") -> str:
        """Get time index key for timeline storage."""
        if granularity == "day":
            return self.timestamp.strftime("%Y-%m-%d")
        elif granularity == "hour":
            return self.timestamp.strftime("%Y-%m-%d:%H")
        elif granularity == "month":
            return self.timestamp.strftime("%Y-%m")
        else:
            return self.timestamp.isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "source": self.source,
            "target": self.target,
            "event_type": self.event_type.value,
            "category": self.category,
            "mode": self.mode.value,
            "count": self.count,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context,
            "burn_rate": float(self.burn_rate) if self.burn_rate else None,
            "tier_multipliers": self.tier_multipliers,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemporalEconEdge":
        burn = data.get("burn_rate")
        return cls(
            source=data["source"],
            target=data["target"],
            event_type=EdgeType(data["event_type"]),
            category=data["category"],
            mode=EconomicMode(data["mode"]),
            count=int(data.get("count", 1)),
            timestamp=datetime.fromisoformat(str(data["timestamp"]).replace("Z", "+00:00")).replace(tzinfo=None),
            context=dict(data.get("context") or {}),
            burn_rate=Decimal(str(burn)) if burn is not None else None,
            tier_multipliers=dict(data.get("tier_multipliers") or {}),
        )


@dataclass
class TemporalEconState:
    """
    Complete economic graph state with temporal indexing.
    
    This is the core data structure that enables:
    - Time-indexed edge storage
    - Replay capability
    - State reconstruction
    - Fraud detection
    """
    # Node registry
    nodes: Dict[str, EconNode] = field(default_factory=dict)
    
    # Time-indexed edge storage (key: date -> edges)
    timeline: Dict[str, List[TemporalEconEdge]] = field(default_factory=dict)
    
    # Complete edge history (for full replay)
    edges: List[TemporalEconEdge] = field(default_factory=list)
    
    # Global economic metrics
    total_mccc_supply: Decimal = Decimal("0")
    total_fuel_supply: Decimal = Decimal("0")
    total_gas_supply: Decimal = Decimal("0")
    total_burn_collected: Decimal = Decimal("0")
    
    # System metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_edge(self, edge: TemporalEconEdge):
        """Add edge to timeline and complete history."""
        time_key = edge.get_time_key()
        
        if time_key not in self.timeline:
            self.timeline[time_key] = []
        
        self.timeline[time_key].append(edge)
        self.edges.append(edge)
    
    def get_edges_by_date(self, date_str: str) -> List[TemporalEconEdge]:
        """Get all edges for a specific date."""
        return self.timeline.get(date_str, [])
    
    def get_edges_by_date_range(self, start_date: str, end_date: str) -> List[TemporalEconEdge]:
        """Get all edges within a date range."""
        edges = []
        for date_str in sorted(self.timeline.keys()):
            if start_date <= date_str <= end_date:
                edges.extend(self.timeline[date_str])
        return edges
    
    def get_node(self, node_id: str) -> Optional[EconNode]:
        """Get node by ID, create if doesn't exist."""
        if node_id not in self.nodes:
            return None
        return self.nodes[node_id]
    
    def ensure_node(self, node_id: str, node_type: NodeType, tier: str = "Iron") -> EconNode:
        """Ensure node exists, create if needed."""
        if node_id not in self.nodes:
            self.nodes[node_id] = EconNode(
                id=node_id,
                type=node_type,
                tier=tier
            )
        return self.nodes[node_id]
    
    def get_daily_summary(self, date_str: str) -> Dict[str, Any]:
        """Get economic summary for a specific day."""
        edges = self.get_edges_by_date(date_str)
        
        summary = {
            "date": date_str,
            "edge_count": len(edges),
            "interaction_types": {},
            "total_burn": Decimal("0"),
            "unique_nodes": set(),
            "tier_distribution": {},
        }
        
        for edge in edges:
            # Count interaction types
            event_type = edge.event_type.value
            summary["interaction_types"][event_type] = summary["interaction_types"].get(event_type, 0) + 1
            
            # Accumulate burn
            if edge.burn_rate:
                if edge.delta_result:
                    burn_amount = abs(edge.delta_result.get("chain", {}).get("mccc", Decimal("0")))
                    summary["total_burn"] += burn_amount
            
            # Track unique nodes
            summary["unique_nodes"].add(edge.source)
            summary["unique_nodes"].add(edge.target)
        
        summary["unique_nodes"] = len(summary["unique_nodes"])
        summary["total_burn"] = float(summary["total_burn"])
        
        return summary
    
    def get_global_metrics(self) -> Dict[str, Any]:
        """Get global economic metrics."""
        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "date_range": {
                "start": min(self.timeline.keys()) if self.timeline else None,
                "end": max(self.timeline.keys()) if self.timeline else None,
            },
            "total_mccc_supply": float(self.total_mccc_supply),
            "total_fuel_supply": float(self.total_fuel_supply),
            "total_gas_supply": float(self.total_gas_supply),
            "total_burn_collected": float(self.total_burn_collected),
        }

    def to_dict(self) -> Dict[str, Any]:
        """Canonical dict for deterministic state hashing and replay proofs."""
        return {
            "metadata": self.metadata,
            "total_mccc_supply": str(self.total_mccc_supply),
            "total_fuel_supply": str(self.total_fuel_supply),
            "total_gas_supply": str(self.total_gas_supply),
            "total_burn_collected": str(self.total_burn_collected),
            "nodes": {
                nid: {
                    "id": node.id,
                    "type": node.type.value,
                    "tier": node.tier,
                    "balances": {k: str(v) for k, v in sorted(node.balances.items())},
                    "metadata": node.metadata,
                }
                for nid, node in sorted(self.nodes.items())
            },
            "edges": [edge.to_dict() for edge in self.edges],
            "timeline": {
                day: [edge.to_dict() for edge in edges]
                for day, edges in sorted(self.timeline.items())
            },
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemporalEconState":
        """Restore state from canonical dict (checkpoint / replay)."""
        state = cls(
            metadata=dict(data.get("metadata") or {}),
            total_mccc_supply=Decimal(str(data.get("total_mccc_supply", "0"))),
            total_fuel_supply=Decimal(str(data.get("total_fuel_supply", "0"))),
            total_gas_supply=Decimal(str(data.get("total_gas_supply", "0"))),
            total_burn_collected=Decimal(str(data.get("total_burn_collected", "0"))),
        )
        for nid, node_data in sorted((data.get("nodes") or {}).items()):
            state.nodes[nid] = EconNode(
                id=node_data["id"],
                type=NodeType(node_data["type"]),
                tier=node_data.get("tier"),
                metadata=dict(node_data.get("metadata") or {}),
                balances={
                    k: Decimal(str(v))
                    for k, v in (node_data.get("balances") or {}).items()
                },
            )
        for edge_data in data.get("edges") or []:
            state.edges.append(TemporalEconEdge.from_dict(edge_data))
        for day, edge_list in sorted((data.get("timeline") or {}).items()):
            state.timeline[day] = [TemporalEconEdge.from_dict(e) for e in edge_list]
        return state


@dataclass
class GraphQueryResult:
    """Result of a graph query operation."""
    nodes: List[EconNode]
    edges: List[TemporalEconEdge]
    metrics: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AnomalyDetection:
    """Anomaly detection result for economic graph analysis."""
    anomaly_type: str
    severity: str  # low, medium, high, critical
    description: str
    affected_nodes: List[str]
    affected_edges: List[str]
    timestamp: datetime
    confidence_score: float
    recommended_action: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "anomaly_type": self.anomaly_type,
            "severity": self.severity,
            "description": self.description,
            "affected_nodes": self.affected_nodes,
            "affected_edges": self.affected_edges,
            "timestamp": self.timestamp.isoformat(),
            "confidence_score": self.confidence_score,
            "recommended_action": self.recommended_action,
        }


# Utility functions for graph operations
def create_user_node(user_id: int, tier: str = "Iron") -> EconNode:
    """Create a user node with proper ID format."""
    return EconNode(
        id=f"user:{user_id}",
        type=NodeType.USER,
        tier=tier,
        metadata={"user_id": user_id}
    )


def create_track_node(track_id: int, creator_id: int) -> EconNode:
    """Create a track node with proper metadata."""
    return EconNode(
        id=f"track:{track_id}",
        type=NodeType.TRACK,
        metadata={"track_id": track_id, "creator_id": creator_id}
    )


def create_chain_node() -> EconNode:
    """Create the system chain node."""
    return EconNode(
        id="chain:system",
        type=NodeType.CHAIN,
        metadata={"system": True}
    )


def create_edge_from_interaction(
    source_id: str,
    target_id: str,
    event_type: str,
    category: str,
    mode: str = "triad",
    count: int = 1,
    timestamp: Optional[datetime] = None,
    context: Optional[Dict[str, Any]] = None
) -> TemporalEconEdge:
    """Create an edge from interaction parameters."""
    return TemporalEconEdge(
        source=source_id,
        target=target_id,
        event_type=EdgeType(event_type),
        category=category,
        mode=EconomicMode(mode),
        count=count,
        timestamp=timestamp or datetime.utcnow(),
        context=context or {}
    )


def create_interaction_edge(
    source_user_id: int,
    target_user_id: int,
    event_type: str,
    category: str,
    mode: str = "triad",
    count: int = 1,
    timestamp: Optional[datetime] = None,
    context: Optional[Dict[str, Any]] = None
) -> TemporalEconEdge:
    """Create a user interaction edge."""
    return TemporalEconEdge(
        source=f"user:{source_user_id}",
        target=f"user:{target_user_id}",
        event_type=EdgeType(event_type),
        category=category,
        mode=EconomicMode(mode),
        count=count,
        timestamp=timestamp or datetime.utcnow(),
        context=context or {}
    )


# Graph validation utilities
def validate_edge_structure(edge: TemporalEconEdge) -> List[str]:
    """Validate edge structure and return any errors."""
    errors = []
    
    if not edge.source:
        errors.append("Source node ID is required")
    
    if not edge.target:
        errors.append("Target node ID is required")
    
    if edge.count <= 0:
        errors.append("Count must be positive")
    
    if not edge.category:
        errors.append("Category is required")
    
    return errors


def calculate_edge_weight(edge: TemporalEconEdge) -> Decimal:
    """Calculate economic weight of an edge."""
    # Base weight is count * category multiplier
    category_multipliers = {
        "track_interactions": Decimal("1.0"),
        "sia_interactions": Decimal("1.5"),  # SIA interactions weighted higher
        "profile_interactions": Decimal("0.8"),
        "aia_exchange": Decimal("2.0"),  # AIA exchange weighted higher
        "session-playtime": Decimal("1.2"),
        "campaign_playtime": Decimal("1.1"),
        "advertising": Decimal("0.5"),
    }
    
    base_multiplier = category_multipliers.get(edge.category, Decimal("1.0"))
    return Decimal(edge.count) * base_multiplier


# Graph analytics utilities
def analyze_node_connectivity(state: TemporalEconState, node_id: str) -> Dict[str, Any]:
    """Analyze connectivity patterns for a specific node."""
    edges_in = [e for e in state.edges if e.target == node_id]
    edges_out = [e for e in state.edges if e.source == node_id]
    
    unique_sources = len(set(e.source for e in edges_in))
    unique_targets = len(set(e.target for e in edges_out))
    
    return {
        "node_id": node_id,
        "edges_in": len(edges_in),
        "edges_out": len(edges_out),
        "unique_sources": unique_sources,
        "unique_targets": unique_targets,
        "connectivity_score": unique_sources + unique_targets,
        "activity_frequency": len(edges_in) + len(edges_out),
    }


def detect_anomalous_patterns(state: TemporalEconState, date_str: str) -> List[AnomalyDetection]:
    """Detect anomalous patterns in economic graph for a specific day."""
    anomalies = []
    edges = state.get_edges_by_date(date_str)
    
    if not edges:
        return anomalies
    
    # Detect spikes in activity
    daily_avg = len(state.edges) / max(len(state.timeline), 1)
    if len(edges) > daily_avg * 3:  # 3x normal activity
        anomalies.append(AnomalyDetection(
            anomaly_type="activity_spike",
            severity="high",
            description=f"Unusual activity spike: {len(edges)} edges vs daily average {daily_avg:.1f}",
            affected_nodes=[e.source for e in edges] + [e.target for e in edges],
            affected_edges=[f"{e.source}->{e.target}" for e in edges],
            timestamp=datetime.utcnow(),
            confidence_score=0.8,
            recommended_action="Review for potential bot activity or viral content"
        ))
    
    # Detect burn rate anomalies
    total_burn = sum(
        abs(e.delta_result.get("chain", {}).get("mccc", Decimal("0")))
        for e in edges if e.delta_result
    )
    
    avg_burn = state.total_burn_collected / max(len(state.timeline), 1)
    if total_burn > avg_burn * 2:  # 2x normal burn
        anomalies.append(AnomalyDetection(
            anomaly_type="burn_anomaly",
            severity="medium",
            description=f"High burn rate detected: {total_burn:.6f} vs average {avg_burn:.6f}",
            affected_nodes=[e.source for e in edges],
            affected_edges=[f"{e.source}->{e.target}" for e in edges],
            timestamp=datetime.utcnow(),
            confidence_score=0.7,
            recommended_action="Monitor for economic instability"
        ))
    
    return anomalies
