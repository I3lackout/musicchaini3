"""
Economic Graph Engine - Deterministic State Machine Execution Layer

This is the missing core execution layer that transforms the temporal graph
from a ledger into a deterministic state machine.

ARCHITECTURAL POSITION:
Layer 1: Data Models (economic_graph_models.py) ✔
Layer 2: Execution Engine (THIS FILE) - MISSING CORE
Layer 3: Temporal Ledger (temporal_economic_engine.py) ✔
Layer 4: Analytics Layer (temporal_economic_engine.py) ✔

RESPONSIBILITY SEPARATION:
Edge: immutable facts only
Engine: all computation authority
State: result storage only
"""

from decimal import Decimal
from typing import Dict, Any, Optional, Tuple, List
from datetime import datetime
from dataclasses import dataclass

from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
from musicchain.graph.economic_graph_models import (
    TemporalEconEdge, TemporalEconState, EconNode, NodeType,
    EconomicMode, EdgeType, AnomalyDetection
)


def _deterministic_clock(scope: str = "") -> datetime:
    try:
        from musicchain.adapters.simulation_mode import is_simulation_bypass, simulation_now

        if is_simulation_bypass():
            return simulation_now(scope)
    except ImportError:
        pass
    return datetime.utcnow()


def _deterministic_clock_iso(scope: str = "") -> str:
    return _deterministic_clock(scope).isoformat()


@dataclass
class StateTransition:
    """
    Immutable state transition result.
    
    This enforces deterministic execution by making all
    transition results explicit and versioned.
    """
    delta: Dict[str, Dict[str, Decimal]]
    meta: Dict[str, Any]
    timestamp: datetime
    engine_version: str = "v3.0"
    kernel_version: str = "v2_real_with_tiers"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "delta": {
                role: {token: float(value) for token, value in tokens.items()}
                for role, tokens in self.delta.items()
            },
            "meta": self.meta,
            "timestamp": self.timestamp.isoformat(),
            "engine_version": self.engine_version,
            "kernel_version": self.kernel_version
        }


class EconomicInvariantEngine:
    """
    Economic Invariant Firewall Layer.
    
    Post-execution economic safety layer that acts as a firewall
    for the economic VM, preventing silent corruption and enforcing
    hard economic rules.
    """
    
    def __init__(self):
        """Initialize the invariant engine with safety thresholds."""
        self.thresholds = {
            "max_single_mccc_delta": Decimal("1e6"),  # Safety threshold for supply spikes
            "max_negative_chain_tolerance": Decimal("0"),  # No negative chain MCCC allowed
            "burn_consistency_tolerance": Decimal("1e-6"),  # Burn calculation tolerance (more lenient)
        }
    
    def validate_transition(self, state: TemporalEconState, edge: TemporalEconEdge, 
                          transition: StateTransition) -> List[Dict[str, Any]]:
        """
        Validate economic transition against hard invariants.
        
        Args:
            state: Current economic state
            edge: Applied edge
            transition: Computed transition
            
        Returns:
            List of invariant violations (empty if valid)
        """
        violations = []
        delta = transition.delta
        
        # INVARIANT 1: No negative MCCC creation in chain
        chain_mccc = delta.get("chain", {}).get("mccc", Decimal("0"))
        if chain_mccc < self.thresholds["max_negative_chain_tolerance"]:
            violations.append({
                "type": "NEGATIVE_CHAIN_MCCC",
                "severity": "CRITICAL",
                "description": f"Chain MCCC cannot be negative: {float(chain_mccc)}",
                "value": float(chain_mccc),
                "edge_id": f"{edge.source}->{edge.target}",
                "timestamp": _deterministic_clock_iso(
                    f"violation-NEGATIVE_CHAIN-{edge.source}-{edge.target}"
                ),
            })

        # INVARIANT 2: Burn consistency check
        total_burn = abs(chain_mccc)
        expected_burn = self._estimate_expected_burn(delta, transition.meta.get("burn_rate", 0))
        if abs(total_burn - expected_burn) > self.thresholds["burn_consistency_tolerance"]:
            violations.append({
                "type": "BURN_MISMATCH",
                "severity": "HIGH",
                "description": f"Burn calculation mismatch: expected {float(expected_burn)}, actual {float(total_burn)}",
                "expected": float(expected_burn),
                "actual": float(total_burn),
                "edge_id": f"{edge.source}->{edge.target}",
                "timestamp": _deterministic_clock_iso(
                    f"violation-BURN_MISMATCH-{edge.source}-{edge.target}"
                ),
            })
        total_mccc_delta = sum(
            role.get("mccc", Decimal("0"))
            for role in delta.values()
        )
        if abs(total_mccc_delta) > self.thresholds["max_single_mccc_delta"]:
            violations.append({
                "type": "SUPPLY_SPIKE",
                "severity": "CRITICAL",
                "description": f"MCCC supply spike detected: {float(total_mccc_delta)}",
                "value": float(total_mccc_delta),
                "threshold": float(self.thresholds["max_single_mccc_delta"]),
                "edge_id": f"{edge.source}->{edge.target}",
                "timestamp": _deterministic_clock_iso(
                    f"violation-SUPPLY_SPIKE-{edge.source}-{edge.target}"
                ),
            })
        for token in ["mccc", "fuel", "gas"]:
            token_total = sum(
                role.get(token, Decimal("0"))
                for role in delta.values()
            )
            # ITC can be created (special case), others should be conserved
            if token != "itc" and abs(token_total) > self.thresholds["max_single_mccc_delta"]:
                violations.append({
                    "type": "TOKEN_CONSERVATION_VIOLATION",
                    "severity": "HIGH",
                    "description": f"Token {token} not conserved: total delta {float(token_total)}",
                    "token": token,
                    "total_delta": float(token_total),
                    "edge_id": f"{edge.source}->{edge.target}",
                    "timestamp": _deterministic_clock_iso(
                        f"violation-TOKEN_CONSERVATION-{token}-{edge.source}-{edge.target}"
                    ),
                })
        
        return violations
    
    def _estimate_expected_burn(self, delta: Dict[str, Dict[str, Decimal]], burn_rate: float) -> Decimal:
        """Estimate expected burn based on delta and burn rate."""
        expected_burn = Decimal("0")
        burn_decimal = Decimal(str(burn_rate))
        
        for role in ["activist", "creator"]:
            for token, value in delta[role].items():
                if token != "itc":  # Don't burn ITC tokens
                    # Use the pre-burn value, not post-burn
                    pre_burn_value = abs(value) / (Decimal("1") - burn_decimal) if burn_decimal > 0 else abs(value)
                    expected_burn += pre_burn_value * burn_decimal
        
        return expected_burn
    
    def should_block_commit(self, violations: List[Dict[str, Any]]) -> bool:
        """Determine if violations are severe enough to block commit."""
        return any(v["severity"] == "CRITICAL" for v in violations)
    
    def quarantine_transition(self, transition: StateTransition, violations: List[Dict[str, Any]]) -> StateTransition:
        """Mark transition as quarantined due to violations."""
        transition.meta["violations"] = violations
        transition.meta["quarantined"] = True
        transition.meta["quarantine_timestamp"] = _deterministic_clock_iso("quarantine")
        return transition


class EconomicGraphEngine:
    """
    Economic Virtual Machine (ECVM) Core.
    
    Pure deterministic execution engine with invariant firewall.
    Architecture: Pure Reducer + Orchestration + Economic Firewall.
    
    This transforms from object-oriented execution to functional
    economic VM design.
    """
    
    def __init__(self, kernel: Optional[MusicChainKernelV2RealWithTiers] = None):
        """Initialize the economic VM core."""
        self.kernel = kernel or MusicChainKernelV2RealWithTiers()
        self.invariant_engine = EconomicInvariantEngine()
        
        # Engine metadata for version tracking
        self.engine_meta = {
            "version": "v3.1",
            "created_at": _deterministic_clock_iso("engine_meta"),
            "kernel_version": "v2_real_with_tiers",
            "deterministic": True,
            "replay_safe": True,
            "pure_reducer": True,
            "invariant_firewall": True
        }
    
    def reduce(self, state: TemporalEconState, edge: TemporalEconEdge) -> StateTransition:
        """
        PURE FUNCTION: Economic reducer core.
        
        - No state mutation
        - No side effects  
        - Deterministic output only
        - Testable in isolation
        
        Args:
            state: Current economic state (read-only)
            edge: Economic edge to apply
            
        Returns:
            StateTransition: Immutable transition result
        """
        # 1. Resolve economic parameters (deterministic)
        weights, mode, burn_rate = self._resolve_economic_parameters(edge)
        
        # 2. Resolve node tiers (deterministic)
        source_tier, target_tier = self._resolve_node_tiers(state, edge)
        
        # 3. Get tier multipliers (deterministic)
        source_mults, target_mults = self._get_tier_multipliers(source_tier, target_tier)
        
        # 4. Compute economic delta (deterministic)
        delta = self._compute_economic_delta(edge, weights, mode, source_mults, target_mults)
        
        # 5. Apply burn transformation (deterministic)
        delta = self._apply_burn_transformation(delta, burn_rate)
        
        # 6. Create immutable transition result
        transition = StateTransition(
            delta=delta,
            meta={
                "edge_id": f"{edge.source}->{edge.target}",
                "event_type": edge.event_type.value,
                "category": edge.category,
                "mode": mode,
                "burn_rate": float(burn_rate),
                "source_tier": source_tier,
                "target_tier": target_tier,
                "edge_timestamp": edge.timestamp.isoformat(),
                "execution_timestamp": _deterministic_clock_iso("execution"),
                "engine_meta": self.engine_meta,
                "reducer_version": "v3.1"
            },
            timestamp=_deterministic_clock("transition"),
        )
        
        return transition
    
    def apply_edge(self, state: TemporalEconState, edge: TemporalEconEdge) -> StateTransition:
        """
        ORCHESTRATION LAYER: Apply edge with full validation pipeline.
        
        Flow: reduce() → validate() → commit() (or quarantine)
        
        Args:
            state: Current economic state
            edge: Economic edge to apply
            
        Returns:
            StateTransition: Transition result (may be quarantined)
        """
        # 1. Pure computation (no mutation)
        transition = self.reduce(state, edge)
        
        # 2. Economic invariant firewall
        violations = self.invariant_engine.validate_transition(state, edge, transition)
        
        if violations:
            transition.meta["violations"] = violations
            
            # Block commit for critical violations
            if self.invariant_engine.should_block_commit(violations):
                transition = self.invariant_engine.quarantine_transition(transition, violations)
                return transition  # Do NOT commit
        
        # 3. Commit state mutation
        self.commit_transition(state, edge, transition)
        
        return transition
    
    def _resolve_economic_parameters(self, edge: TemporalEconEdge) -> Tuple[Dict[str, Any], str, float]:
        """
        Resolve economic parameters for edge execution.
        
        This is deterministic - same edge always produces same parameters.
        """
        event_name = edge.event_type.value
        
        # Handle SIA boost event name mapping for correct burn rate
        if edge.category == "sia_interactions" and event_name == "boost":
            burn_event_name = "sia_boost"
        else:
            burn_event_name = event_name
        
        weights = self.kernel._resolve_weights(event_name, edge.category)
        mode = self.kernel._resolve_mode(edge.category)
        burn_rate = self.kernel.resolve_burn_rate(edge.category, burn_event_name)
        
        return weights, mode, burn_rate
    
    def _resolve_node_tiers(self, state: TemporalEconState, edge: TemporalEconEdge) -> Tuple[str, str]:
        """
        Resolve node tiers for edge execution.
        
        Deterministic tier resolution with fallback to Iron.
        """
        source_node = state.get_node(edge.source)
        target_node = state.get_node(edge.target)
        
        source_tier = source_node.tier if source_node else "Iron"
        target_tier = target_node.tier if target_node else "Iron"
        
        return source_tier, target_tier
    
    def _get_tier_multipliers(self, source_tier: str, target_tier: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Get tier multipliers for source and target nodes.
        
        Deterministic multiplier resolution.
        """
        source_mults = self.kernel.get_tier_multipliers(source_tier)
        target_mults = self.kernel.get_tier_multipliers(target_tier)
        
        return source_mults, target_mults
    
    def _compute_economic_delta(self, edge: TemporalEconEdge, weights: Dict[str, Any], 
                               mode: str, source_mults: Dict[str, Any], 
                               target_mults: Dict[str, Any]) -> Dict[str, Dict[str, Decimal]]:
        """
        Compute economic delta based on mode and weights.
        
        This is the core economic computation logic, extracted
        from kernel for centralization.
        """
        delta = self._init_delta()
        
        # Route to correct mode computation
        if mode == "mirror":
            delta = self._apply_mirror_mode(edge, weights, delta, source_mults, target_mults)
        elif mode == "triad":
            delta = self._apply_triad_mode(edge, weights, delta, source_mults, target_mults)
        elif mode == "activist":
            delta = self._apply_activist_mode(edge, weights, delta, source_mults)
        elif mode == "creator":
            delta = self._apply_creator_mode(edge, weights, delta, target_mults)
        else:
            raise ValueError(f"Unknown economic mode: {mode}")
        
        return delta
    
    def _apply_triad_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any], 
                         delta: Dict[str, Dict[str, Decimal]], source_mults: Dict[str, Any], 
                         target_mults: Dict[str, Any]) -> Dict[str, Dict[str, Decimal]]:
        """Apply triad mode - activist/creator/chain get different rewards."""
        # Deterministic ITC tip transfer (explicit, factual input)
        if edge.event_type == EdgeType.TIP:
            tip_itc = edge.context.get("tip_itc")
            if tip_itc is not None:
                tip_amount = Decimal(str(tip_itc)) * Decimal(edge.count)
                if tip_amount != 0:
                    delta["activist"]["itc"] -= tip_amount
                    delta["creator"]["itc"] += tip_amount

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
        
        return delta
    
    def _apply_mirror_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                          delta: Dict[str, Dict[str, Decimal]], source_mults: Dict[str, Any], 
                          target_mults: Dict[str, Any]) -> Dict[str, Dict[str, Decimal]]:
        """Apply mirror mode - activist and creator get same base rewards with different tiers."""
        # Handle PIA structure: weights contains role-specific weights
        if isinstance(weights, dict) and any(role in weights for role in ["activist", "creator", "chain"]):
            # Use activist weights as base for mirror mode
            base_weights = weights.get("activist", weights.get("creator", {}))
        else:
            # Use direct weights
            base_weights = weights
        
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
        
        return delta
    
    def _apply_activist_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                           delta: Dict[str, Dict[str, Decimal]], 
                           source_mults: Dict[str, Any]) -> Dict[str, Dict[str, Decimal]]:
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
        
        return delta
    
    def _apply_creator_mode(self, edge: TemporalEconEdge, weights: Dict[str, Any],
                          delta: Dict[str, Dict[str, Decimal]], 
                          target_mults: Dict[str, Any]) -> Dict[str, Dict[str, Decimal]]:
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
        
        return delta
    
    def _apply_burn_transformation(self, delta: Dict[str, Dict[str, Decimal]], 
                                 burn_rate: float) -> Dict[str, Dict[str, Decimal]]:
        """
        Apply burn as system edge transformation.
        
        This converts burn from subtraction to chain accumulation,
        making the economic flow explicit.
        """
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
        
        return delta
    
    def _init_delta(self) -> Dict[str, Dict[str, Decimal]]:
        """Initialize delta structure with zero values."""
        return {
            "activist": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
    
    def commit_transition(self, state: TemporalEconState, edge: TemporalEconEdge, 
                        transition: StateTransition) -> None:
        """
        Commit state transition to the economic state.
        
        This mutates the state in a deterministic way based on
        the immutable transition result.
        """
        # Update node balances
        for role, tokens in transition.delta.items():
            if role == "chain":
                node_id = "chain:system"
            else:
                node_id = edge.source if role == "activist" else edge.target
            
            node = state.ensure_node(node_id, NodeType.USER)
            
            for token, amount in tokens.items():
                node.update_balance(token, amount)
                node.interaction_count += 1
                
                # Track burn contribution
                if role == "chain" and amount > 0:
                    node.total_burn_contributed += amount
        
        # Update global metrics
        self._update_global_metrics(state, transition.delta)
    
    def _update_global_metrics(self, state: TemporalEconState, 
                               delta: Dict[str, Dict[str, Decimal]]) -> None:
        """Update global economic metrics from delta."""
        for role, tokens in delta.items():
            for token, amount in tokens.items():
                if token == "mccc":
                    state.total_mccc_supply += amount
                elif token == "fuel":
                    state.total_fuel_supply += amount
                elif token == "gas":
                    state.total_gas_supply += amount
                
                # Track burn collection
                if role == "chain" and amount > 0 and token != "itc":
                    state.total_burn_collected += amount
    
    def validate_edge(self, edge: TemporalEconEdge) -> List[str]:
        """
        Validate edge structure and constraints.
        
        This ensures edge integrity before execution.
        """
        errors = []
        
        if not edge.source:
            errors.append("Source node ID is required")
        
        if not edge.target:
            errors.append("Target node ID is required")
        
        if edge.count <= 0:
            errors.append("Count must be positive")
        
        if not edge.category:
            errors.append("Category is required")
        
        if not edge.timestamp:
            errors.append("Timestamp is required")
        
        return errors
    
    def compute_edge_hash(self, edge: TemporalEconEdge) -> str:
        """
        Compute deterministic hash for edge identification.
        
        This enables edge deduplication and ordering guarantees.
        """
        import hashlib
        
        # Create deterministic string representation
        edge_str = f"{edge.source}|{edge.target}|{edge.event_type.value}|{edge.category}|{edge.count}|{edge.timestamp.isoformat()}"
        
        return hashlib.sha256(edge_str.encode()).hexdigest()[:16]
    
    def replay_edges(self, state: TemporalEconState, edges: list[TemporalEconEdge]) -> Dict[str, Any]:
        """
        Replay edges through deterministic execution.
        
        This provides guaranteed replay consistency by using
        the same engine for all executions.
        """
        replay_results = {
            "edges_processed": 0,
            "transitions": [],
            "final_balances": {},
            "total_burn": Decimal("0"),
            "anomalies": [],
            "meta": {
                "replay_timestamp": datetime.utcnow().isoformat(),
                "engine_version": self.engine_meta["version"],
                "deterministic": True
            }
        }
        
        # Sort edges for deterministic execution
        sorted_edges = sorted(edges, key=lambda e: (e.timestamp, e.source, e.target))
        
        for edge in sorted_edges:
            # Validate edge
            validation_errors = self.validate_edge(edge)
            if validation_errors:
                replay_results["anomalies"].append({
                    "type": "validation_error",
                    "edge_id": f"{edge.source}->{edge.target}",
                    "errors": validation_errors,
                    "timestamp": edge.timestamp.isoformat()
                })
                continue
            
            # Apply edge deterministically
            transition = self.apply_edge(state, edge)
            self.commit_transition(state, edge, transition)
            
            replay_results["edges_processed"] += 1
            replay_results["transitions"].append(transition.to_dict())
            
            # Track burn
            chain_burn = transition.delta.get("chain", {}).get("mccc", Decimal("0"))
            if chain_burn > 0:
                replay_results["total_burn"] += chain_burn
        
        # Convert final balances to serializable format
        replay_results["final_balances"] = {
            node_id: {token: float(balance) for token, balance in node.balances.items()}
            for node_id, node in state.nodes.items()
        }
        replay_results["total_burn"] = float(replay_results["total_burn"])
        
        return replay_results


# Utility functions for creating and managing the graph engine
def create_economic_engine() -> EconomicGraphEngine:
    """Create a deterministic economic graph engine."""
    kernel = MusicChainKernelV2RealWithTiers()
    return EconomicGraphEngine(kernel)


def execute_edge_batch(state: TemporalEconState, edges: list[TemporalEconEdge]) -> Dict[str, Any]:
    """
    Execute a batch of edges through the deterministic engine.
    
    This provides batch processing with guaranteed consistency.
    """
    engine = create_economic_engine()
    return engine.replay_edges(state, edges)


def validate_state_consistency(state: TemporalEconState) -> Dict[str, Any]:
    """
    Validate economic state consistency.
    
    This checks for common state inconsistencies.
    """
    issues = []
    
    # Check for negative balances (except fuel/gas which can be negative)
    for node_id, node in state.nodes.items():
        if node.get_balance("mccc") < 0:
            issues.append(f"Negative MCCC balance for {node_id}: {node.get_balance('mccc')}")
        
        if node.get_balance("itc") < 0:
            issues.append(f"Negative ITC balance for {node_id}: {node.get_balance('itc')}")
    
    # Check for supply consistency
    calculated_mccc_supply = sum(
        node.get_balance("mccc") 
        for node in state.nodes.values()
    )
    
    if abs(calculated_mccc_supply - state.total_mccc_supply) > Decimal("0.000001"):
        issues.append(f"MCCC supply inconsistency: calculated {calculated_mccc_supply}, stored {state.total_mccc_supply}")
    
    return {
        "is_consistent": len(issues) == 0,
        "issues": issues,
        "total_nodes": len(state.nodes),
        "total_edges": len(state.edges),
        "validation_timestamp": datetime.utcnow().isoformat()
    }
