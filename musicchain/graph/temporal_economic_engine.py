"""
Temporal Economic Graph Engine - Core Execution Engine
Transforms MusicChain from monolithic evaluator to replayable economic state machine.

This replaces the compute_delta system with:
- Time-indexed edge execution
- Graph-based state transitions  
- Replay capability
- Fraud detection
- Economic audit trails
"""

from decimal import Decimal
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, date
from collections import defaultdict

from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
from musicchain.graph.economic_graph_models import (
    TemporalEconEdge, TemporalEconState, EconNode, NodeType,
    EconomicMode, EdgeType, AnomalyDetection,
    create_user_node, create_track_node, create_chain_node,
    analyze_node_connectivity, detect_anomalous_patterns
)


class TemporalEconomicStateMachine:
    """
    Core temporal economic graph engine.
    
    Replaces monolithic compute_delta with:
    - Graph-based edge execution
    - Time-indexed state storage
    - Replayable economic history
    - Anomaly detection
    """
    
    def __init__(self, kernel: Optional[MusicChainKernelV2RealWithTiers] = None):
        """Initialize the temporal economic state machine."""
        self.kernel = kernel or MusicChainKernelV2RealWithTiers()
        
        self.state = TemporalEconState(
            nodes={},
            timeline={},
            edges=[],
            metadata={
                "engine_version": "v3.0",
                "created_at": datetime.utcnow().isoformat(),
                "kernel_version": "v2_real_with_tiers"
            }
        )
        
        # Initialize system nodes
        self._initialize_system_nodes()
    
    def _initialize_system_nodes(self):
        """Create essential system nodes."""
        # Create chain node
        chain_node = create_chain_node()
        self.state.nodes[chain_node.id] = chain_node
    
    def apply_event(self, edge: TemporalEconEdge) -> Dict[str, Any]:
        """
        Apply a temporal economic event to the graph state.
        
        This is the core method that replaces compute_delta.
        """
        # Ensure timestamp
        if edge.timestamp is None:
            edge.timestamp = datetime.utcnow()
        
        # Store in timeline
        self.state.add_edge(edge)
        
        # Execute economic transition
        delta = self._execute_edge(edge)
        
        # Store result in edge for replay
        edge.delta_result = delta
        
        # Update global metrics
        self._update_global_metrics(delta)
        
        # Detect anomalies
        anomalies = self._detect_edge_anomalies(edge)
        if anomalies:
            edge.context["anomalies"] = [a.to_dict() for a in anomalies]
        
        return delta
    
    def _execute_edge(self, edge: TemporalEconEdge) -> Dict[str, Any]:
        """Execute the economic logic for an edge."""
        # Resolve economic parameters
        event_name = edge.event_type.value
        
        # Handle SIA boost event name mapping for correct burn rate
        if edge.category == "sia_interactions" and event_name == "boost":
            burn_event_name = "sia_boost"
        else:
            burn_event_name = event_name
        
        weights = self.kernel._resolve_weights(event_name, edge.category)
        mode = self.kernel._resolve_mode(edge.category)
        burn_rate = self.kernel.resolve_burn_rate(edge.category, burn_event_name)
        
        # Store in edge for replay
        edge.burn_rate = Decimal(str(burn_rate))
        
        # Get node tiers
        source_node = self.state.ensure_node(edge.source, NodeType.USER)
        target_node = self.state.ensure_node(edge.target, NodeType.USER)
        
        source_tier = source_node.tier or "Iron"
        target_tier = target_node.tier or "Iron"
        
        # Get tier multipliers
        source_mults = self.kernel.get_tier_multipliers(source_tier)
        target_mults = self.kernel.get_tier_multipliers(target_tier)
        
        edge.tier_multipliers = {
            "source_tier": source_tier,
            "target_tier": target_tier,
            "source_mults": source_mults,
            "target_mults": target_mults
        }
        
        # Initialize delta structure
        delta = self._init_delta()
        
        # Route to correct mode engine
        if mode == "mirror":
            self._apply_mirror_mode(edge, weights, delta, source_mults, target_mults)
        elif mode == "triad":
            self._apply_triad_mode(edge, weights, delta, source_mults, target_mults)
        elif mode == "activist":
            self._apply_activist_mode(edge, weights, delta, source_mults)
        elif mode == "creator":
            self._apply_creator_mode(edge, weights, delta, target_mults)
        else:
            raise ValueError(f"Unknown economic mode: {mode}")
        
        # Apply burn as system edge transformation
        self._apply_burn_transformation(delta, burn_rate)
        
        # Commit to graph state
        self._commit_edge_to_state(edge, delta)
        
        # Add meta information
        delta["meta"] = {
            "edge_id": f"{edge.source}->{edge.target}",
            "event_type": edge.event_type.value,
            "category": edge.category,
            "mode": mode,
            "burn_rate": burn_rate,
            "timestamp": edge.timestamp.isoformat(),
            "source_tier": source_tier,
            "target_tier": target_tier
        }
        
        return delta
    
    def _apply_triad_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any], 
                         delta: Dict[str, Any], source_mults: Dict, target_mults: Dict):
        """Apply triad mode - activist/creator/chain get different rewards."""
        for role in ["activist", "creator", "chain"]:
            role_weights = weights.get(role, {})
            
            for token, value in role_weights.items():
                base_value = Decimal(str(value)) * edge.count
                
                # Apply tier multipliers
                if role == "activist":
                    if token == "mccc":
                        base_value *= Decimal(str(source_mults["mccc_gain"]))
                    else:
                        base_value = Decimal(str(self.kernel.apply_mult(
                            float(base_value),
                            source_mults[f"{token}_gain"],
                            source_mults[f"{token}_cost"]
                        )))
                elif role == "creator":
                    if token == "mccc":
                        base_value *= Decimal(str(target_mults["mccc_gain"]))
                    else:
                        base_value = Decimal(str(self.kernel.apply_mult(
                            float(base_value),
                            target_mults[f"{token}_gain"],
                            target_mults[f"{token}_cost"]
                        )))
                # Chain doesn't get tier multipliers
                
                delta[role][token] += base_value
    
    def _apply_mirror_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                          delta: Dict[str, Any], source_mults: Dict, target_mults: Dict):
        """Apply mirror mode - activist and creator get same base rewards with different tiers."""
        # Use activist weights as base for mirror mode
        base_weights = weights.get("activist", weights.get("creator", {}))
        
        for token, value in base_weights.items():
            base_value = Decimal(str(value)) * edge.count
            
            # Apply activist's tier multipliers
            if token == "mccc":
                activist_value = base_value * Decimal(str(source_mults["mccc_gain"]))
            else:
                activist_value = Decimal(str(self.kernel.apply_mult(
                    float(base_value),
                    source_mults[f"{token}_gain"],
                    source_mults[f"{token}_cost"]
                )))
            
            # Apply creator's tier multipliers (same base value)
            if token == "mccc":
                creator_value = base_value * Decimal(str(target_mults["mccc_gain"]))
            else:
                creator_value = Decimal(str(self.kernel.apply_mult(
                    float(base_value),
                    target_mults[f"{token}_gain"],
                    target_mults[f"{token}_cost"]
                )))
            
            delta["activist"][token] += activist_value
            delta["creator"][token] += creator_value
    
    def _apply_activist_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                           delta: Dict[str, Any], source_mults: Dict):
        """Apply activist mode - only activist gets rewards."""
        for token, value in weights.items():
            base_value = Decimal(str(value)) * edge.count
            
            if token == "mccc":
                activist_value = base_value * Decimal(str(source_mults["mccc_gain"]))
            else:
                activist_value = Decimal(str(self.kernel.apply_mult(
                    float(base_value),
                    source_mults[f"{token}_gain"],
                    source_mults[f"{token}_cost"]
                )))
            
            delta["activist"][token] += activist_value
    
    def _apply_creator_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                          delta: Dict[str, Any], target_mults: Dict):
        """Apply creator mode - only creator gets rewards."""
        for token, value in weights.items():
            base_value = Decimal(str(value)) * edge.count
            
            if token == "mccc":
                creator_value = base_value * Decimal(str(target_mults["mccc_gain"]))
            else:
                creator_value = Decimal(str(self.kernel.apply_mult(
                    float(base_value),
                    target_mults[f"{token}_gain"],
                    target_mults[f"{token}_cost"]
                )))
            
            delta["creator"][token] += creator_value
    
    def _apply_burn_transformation(self, delta: Dict[str, Any], burn_rate: float):
        """Apply burn as system edge transformation."""
        burn_decimal = Decimal(str(burn_rate))
        
        for role in ["activist", "creator"]:
            for token in delta[role]:
                if token != "itc":  # Don't burn ITC tokens
                    value = delta[role][token]
                    if value != 0:
                        # Calculate burn amount
                        burn_amount = abs(value) * burn_decimal
                        
                        # Transfer to chain (system accumulation)
                        delta["chain"][token] += burn_amount
                        
                        # Reduce original amount
                        delta[role][token] -= burn_amount
    
    def _commit_edge_to_state(self, edge: TemporalEconEdge, delta: Dict[str, Any]):
        """Commit edge delta to graph state."""
        # Update node balances
        for role, tokens in delta.items():
            if role == "chain":
                node_id = "chain:system"
            else:
                node_id = edge.source if role == "activist" else edge.target
            
            node = self.state.ensure_node(node_id, NodeType.USER)
            
            for token, amount in tokens.items():
                node.update_balance(token, amount)
                node.interaction_count += 1
                
                # Track burn contribution
                if role == "chain" and amount > 0:
                    node.total_burn_contributed += amount
    
    def _update_global_metrics(self, delta: Dict[str, Any]):
        """Update global economic metrics."""
        for role, tokens in delta.items():
            for token, amount in tokens.items():
                if token == "mccc":
                    self.state.total_mccc_supply += amount
                elif token == "fuel":
                    self.state.total_fuel_supply += amount
                elif token == "gas":
                    self.state.total_gas_supply += amount
                
                # Track burn collection
                if role == "chain" and amount > 0 and token != "itc":
                    self.state.total_burn_collected += amount
    
    def _detect_edge_anomalies(self, edge: TemporalEconEdge) -> List[AnomalyDetection]:
        """Detect anomalies for a specific edge."""
        anomalies = []
        
        # Detect unusually high count
        if edge.count > 100:
            anomalies.append(AnomalyDetection(
                anomaly_type="high_count_edge",
                severity="medium",
                description=f"Unusually high edge count: {edge.count}",
                affected_nodes=[edge.source, edge.target],
                affected_edges=[f"{edge.source}->{edge.target}"],
                timestamp=edge.timestamp,
                confidence_score=0.6,
                recommended_action="Review for potential automation"
            ))
        
        # Detect tier exploitation
        if edge.tier_multipliers:
            source_tier = edge.tier_multipliers.get("source_tier", "Iron")
            target_tier = edge.tier_multipliers.get("target_tier", "Iron")
            
            if source_tier in ["Pearl", "Saphir", "Diamond"] and edge.count > 50:
                anomalies.append(AnomalyDetection(
                    anomaly_type="high_tier_activity",
                    severity="low",
                    description=f"High activity from high-tier user: {source_tier}",
                    affected_nodes=[edge.source],
                    affected_edges=[f"{edge.source}->{edge.target}"],
                    timestamp=edge.timestamp,
                    confidence_score=0.5,
                    recommended_action="Monitor for tier exploitation"
                ))
        
        return anomalies
    
    def _init_delta(self) -> Dict[str, Dict[str, Decimal]]:
        """Initialize delta structure."""
        return {
            "activist": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
    
    # REPLAY SYSTEM METHODS
    
    def replay(self, start_date: str, end_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Reconstruct economic state from timeline.
        
        This is the core replay capability that enables:
        - Historical analysis
        - Fraud investigation  
        - Economic simulation
        - System debugging
        """
        replay_state = {
            "balances": defaultdict(lambda: {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")}),
            "edges_processed": 0,
            "anomalies_detected": 0,
            "burn_collected": Decimal("0"),
            "meta": {
                "replay_start": start_date,
                "replay_end": end_date,
                "replay_timestamp": datetime.utcnow().isoformat()
            }
        }
        
        edges_to_process = []
        
        for time_key in sorted(self.state.timeline.keys()):
            if time_key < start_date:
                continue
            if end_date and time_key > end_date:
                break
            
            edges_to_process.extend(self.state.timeline[time_key])
        
        # Process edges in chronological order
        for edge in edges_to_process:
            if edge.delta_result:
                self._apply_delta_to_replay(replay_state, edge.delta_result)
                replay_state["edges_processed"] += 1
                
                # Count anomalies
                if edge.context.get("anomalies"):
                    replay_state["anomalies_detected"] += len(edge.context["anomalies"])
                
                # Accumulate burn
                chain_burn = edge.delta_result.get("chain", {}).get("mccc", Decimal("0"))
                if chain_burn > 0:
                    replay_state["burn_collected"] += chain_burn
        
        # Convert defaultdict to regular dict for return
        replay_state["balances"] = {
            node: {token: float(value) for token, value in balances.items()}
            for node, balances in replay_state["balances"].items()
        }
        replay_state["burn_collected"] = float(replay_state["burn_collected"])
        
        return replay_state
    
    def _apply_delta_to_replay(self, replay_state: Dict[str, Any], delta: Dict[str, Any]):
        """Apply delta to replay state."""
        # Skip meta information
        for role, tokens in delta.items():
            if role == "meta":
                continue
                
            if role == "chain":
                node_id = "chain:system"
            else:
                # In replay, we may not have edge context, so use generic node IDs
                node_id = f"{role}_replay"
            
            for token, amount in tokens.items():
                replay_state["balances"][node_id][token] += amount
    
    # ANALYTICS METHODS
    
    def get_daily_summary(self, date_str: str) -> Dict[str, Any]:
        """Get comprehensive daily summary."""
        return self.state.get_daily_summary(date_str)
    
    def get_node_analytics(self, node_id: str) -> Dict[str, Any]:
        """Get comprehensive analytics for a specific node."""
        node = self.state.get_node(node_id)
        if not node:
            return {"error": f"Node {node_id} not found"}
        
        connectivity = analyze_node_connectivity(self.state, node_id)
        
        return {
            "node": {
                "id": node.id,
                "type": node.type.value,
                "tier": node.tier,
                "balances": {token: float(balance) for token, balance in node.balances.items()},
                "interaction_count": node.interaction_count,
                "total_burn_contributed": float(node.total_burn_contributed),
                "last_activity": node.last_activity.isoformat() if node.last_activity else None,
                "total_value": float(node.get_total_value())
            },
            "connectivity": connectivity,
            "economic_efficiency": self._calculate_economic_efficiency(node)
        }
    
    def _calculate_economic_efficiency(self, node: EconNode) -> Dict[str, float]:
        """Calculate economic efficiency metrics for a node."""
        if node.interaction_count == 0:
            return {"efficiency_score": 0.0, "burn_ratio": 0.0, "value_per_interaction": 0.0}
        
        total_value = float(node.get_total_value())
        total_burn = float(node.total_burn_contributed)
        
        efficiency_score = (total_value - total_burn) / max(total_value, 0.0001)
        burn_ratio = total_burn / max(total_value, 0.0001)
        value_per_interaction = total_value / node.interaction_count
        
        return {
            "efficiency_score": max(0.0, efficiency_score),
            "burn_ratio": burn_ratio,
            "value_per_interaction": value_per_interaction
        }
    
    def detect_global_anomalies(self, start_date: str, end_date: str) -> List[AnomalyDetection]:
        """Detect anomalies across the entire graph for a date range."""
        all_anomalies = []
        
        for date_str in sorted(self.state.timeline.keys()):
            if start_date <= date_str <= end_date:
                daily_anomalies = detect_anomalous_patterns(self.state, date_str)
                all_anomalies.extend(daily_anomalies)
        
        return all_anomalies
    
    def get_global_metrics(self) -> Dict[str, Any]:
        """Get comprehensive global metrics."""
        metrics = self.state.get_global_metrics()
        
        # Add additional analytics
        metrics.update({
            "average_edges_per_day": len(self.state.edges) / max(len(self.state.timeline), 1),
            "total_anomalies": len(self.detect_global_anomalies(
                min(self.state.timeline.keys()) if self.state.timeline else "2026-01-01",
                max(self.state.timeline.keys()) if self.state.timeline else "2026-12-31"
            )),
            "system_health": self._calculate_system_health()
        })
        
        return metrics
    
    def _calculate_system_health(self) -> Dict[str, Any]:
        """Calculate overall system health metrics."""
        if not self.state.edges:
            return {"health_score": 0.0, "status": "no_data"}
        
        # Calculate health based on various factors
        total_edges = len(self.state.edges)
        total_anomalies = len(self.detect_global_anomalies(
            min(self.state.timeline.keys()) if self.state.timeline else "2026-01-01",
            max(self.state.timeline.keys()) if self.state.timeline else "2026-12-31"
        ))
        
        anomaly_rate = total_anomalies / max(total_edges, 1)
        
        # Health score: 100% minus anomaly penalty
        health_score = max(0.0, 1.0 - anomaly_rate)
        
        status = "healthy"
        if health_score < 0.7:
            status = "warning"
        if health_score < 0.5:
            status = "critical"
        
        return {
            "health_score": health_score,
            "status": status,
            "anomaly_rate": anomaly_rate,
            "total_edges": total_edges,
            "total_anomalies": total_anomalies
        }


# Utility functions for creating and managing the temporal engine
def create_temporal_engine() -> TemporalEconomicStateMachine:
    """Create a temporal economic engine with default configuration."""
    kernel = MusicChainKernelV2RealWithTiers()
    return TemporalEconomicStateMachine(kernel)


def create_interaction_edge(
    source_user_id: int,
    target_user_id: int,
    event_type: str,
    category: str,
    count: int = 1,
    timestamp: Optional[datetime] = None
) -> TemporalEconEdge:
    """Create a user interaction edge."""
    return TemporalEconEdge(
        source=f"user:{source_user_id}",
        target=f"user:{target_user_id}",
        event_type=EdgeType(event_type),
        category=category,
        mode=EconomicMode.TRIAD,
        count=count,
        timestamp=timestamp or datetime.utcnow(),
        context={"interaction_type": event_type}
    )


def create_playtime_edge(
    user_id: int,
    track_id: int,
    seconds: float,
    category: str = "track_playtime",
    timestamp: Optional[datetime] = None
) -> TemporalEconEdge:
    """Create a playtime edge."""
    return TemporalEconEdge(
        source=f"user:{user_id}",
        target=f"track:{track_id}",
        event_type=EdgeType.PLAYTIME,
        category=category,
        mode=EconomicMode.TRIAD,
        count=int(seconds),  # Playtime edges use seconds as count
        timestamp=timestamp or datetime.utcnow(),
        context={"playtime_seconds": seconds}
    )
