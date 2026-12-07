"""
Economic Telemetry Engine - Observability layer for edge velocity, balance drift, reward entropy.

This transforms the economic system from just a ledger into a live observable economy by providing:
- Edge velocity metrics
- Balance drift tracking  
- Reward distribution entropy
- Chain gas consumption profiling
- Per-node economic heat
- Per-edge-type flow rate
- System inflation/deflation index
- Economic stability score

This is what turns it into a live economy, not just a ledger.
"""

import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
from collections import defaultdict, deque
import statistics
import math

from musicchain.graph.economic_graph_models import TemporalEconState
from musicchain.adapters.tia_rewards import (
    get_economic_engine,
    get_computed_edge_count,
    _get_last_edge_hash
)

logger = logging.getLogger(__name__)


class TelemetryMetrics:
    """Container for economic telemetry metrics."""
    
    def __init__(self):
        self.edge_velocity: Dict[str, float] = {}
        self.balance_drift: Dict[str, Decimal] = {}
        self.reward_entropy: float = 0.0
        self.node_heat: Dict[str, float] = {}
        self.edge_flow_rates: Dict[str, float] = {}
        self.inflation_rate: float = 0.0
        self.economic_stability_score: float = 1.0
        self.gas_consumption: Dict[str, float] = {}
        self.timestamp: datetime = datetime.utcnow()
        self.total_nodes: int = 0
        self.total_edges: int = 0
        self.active_nodes: int = 0
        self.quarantined_edges: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary for serialization."""
        return {
            "edge_velocity": self.edge_velocity,
            "balance_drift": {k: str(v) for k, v in self.balance_drift.items()},
            "reward_entropy": self.reward_entropy,
            "node_heat": self.node_heat,
            "edge_flow_rates": self.edge_flow_rates,
            "inflation_rate": self.inflation_rate,
            "economic_stability_score": self.economic_stability_score,
            "gas_consumption": self.gas_consumption,
            "timestamp": self.timestamp.isoformat(),
            "total_nodes": self.total_nodes,
            "total_edges": self.total_edges,
            "active_nodes": self.active_nodes,
            "quarantined_edges": self.quarantined_edges
        }


class EconomicTelemetryEngine:
    """Observability engine for economic graph metrics and analysis."""
    
    def __init__(self, window_size: int = 1000, update_interval_seconds: int = 60):
        """
        Initialize telemetry engine.
        
        Args:
            window_size: Size of sliding window for metrics (default: 1000)
            update_interval_seconds: How often to update metrics (default: 1 minute)
        """
        self.window_size = window_size
        self.update_interval_seconds = update_interval_seconds
        self.engine = get_economic_engine()
        
        # Sliding windows for time-series metrics
        self.edge_window: deque = deque(maxlen=window_size)
        self.balance_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self.reward_history: deque = deque(maxlen=window_size)
        
        # Current state snapshot
        self.current_metrics = TelemetryMetrics()
        self.previous_metrics = TelemetryMetrics()
        
        # Monitoring control
        self._monitoring_active: bool = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._last_update_time: Optional[datetime] = None
        self._update_count: int = 0
    
    def start_monitoring(self) -> None:
        """Start continuous telemetry monitoring."""
        if self._monitoring_active:
            logger.warning("Telemetry monitoring already active")
            return
        
        self._monitoring_active = True
        self._monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._monitor_thread.start()
        logger.info(f"Started economic telemetry monitoring (interval: {self.update_interval_seconds}s)")
    
    def stop_monitoring(self) -> None:
        """Stop continuous telemetry monitoring."""
        if not self._monitoring_active:
            return
        
        self._monitoring_active = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=10)
        
        logger.info("Stopped economic telemetry monitoring")
    
    def compute_current_metrics(self, session: Any) -> TelemetryMetrics:
        """
        Compute current economic metrics from state.
        
        Args:
            session: Database session
            
        Returns:
            Current TelemetryMetrics
        """
        try:
            # Get current state
            from musicchain.adapters.tia_rewards import get_hot_state
            current_state = get_hot_state(session)
            
            # Basic counts
            total_nodes = len(current_state.nodes)
            total_edges = get_computed_edge_count(session)
            
            # Count active nodes (nodes with recent activity)
            active_nodes = self._count_active_nodes(current_state)
            
            # Compute edge velocity (edges per time window)
            edge_velocity = self._compute_edge_velocity(session)
            
            # Compute balance drift (changes in node balances)
            balance_drift = self._compute_balance_drift(current_state)
            
            # Compute reward entropy (distribution irregularity)
            reward_entropy = self._compute_reward_entropy(current_state)
            
            # Compute node heat (activity intensity)
            node_heat = self._compute_node_heat(current_state, edge_velocity)
            
            # Compute edge flow rates (by edge type)
            edge_flow_rates = self._compute_edge_flow_rates(session, edge_velocity)
            
            # Compute inflation rate (token supply changes)
            inflation_rate = self._compute_inflation_rate(current_state)
            
            # Compute economic stability score
            stability_score = self._compute_economic_stability(
                edge_velocity, balance_drift, reward_entropy
            )
            
            # Compute gas consumption (if applicable)
            gas_consumption = self._compute_gas_consumption(current_state)
            
            # Count quarantined edges
            quarantined_edges = self._count_quarantined_edges(current_state)
            
            # Create metrics object
            metrics = TelemetryMetrics()
            metrics.edge_velocity = edge_velocity
            metrics.balance_drift = balance_drift
            metrics.reward_entropy = reward_entropy
            metrics.node_heat = node_heat
            metrics.edge_flow_rates = edge_flow_rates
            metrics.inflation_rate = inflation_rate
            metrics.economic_stability_score = stability_score
            metrics.gas_consumption = gas_consumption
            metrics.total_nodes = total_nodes
            metrics.total_edges = total_edges
            metrics.active_nodes = active_nodes
            metrics.quarantined_edges = quarantined_edges
            metrics.timestamp = datetime.utcnow()
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to compute current metrics: {e}")
            return TelemetryMetrics()
    
    def get_telemetry_summary(self, hours: int = 24) -> Dict[str, Any]:
        """
        Get telemetry summary for specified time period.
        
        Args:
            hours: Number of hours to summarize (default: 24)
            
        Returns:
            Telemetry summary with trends and analysis
        """
        try:
            # This would integrate with time-series storage
            # For now, return current metrics with basic analysis
            current = self.current_metrics.to_dict()
            
            # Add trend analysis
            if self.previous_metrics.timestamp:
                time_diff = (self.current_metrics.timestamp - self.previous_metrics.timestamp).total_seconds()
                if time_diff > 0:
                    # Compute rate of change
                    edge_velocity_change = self._compute_rate_change(
                        self.current_metrics.edge_velocity,
                        self.previous_metrics.edge_velocity,
                        time_diff
                    )
                    
                    current["trends"] = {
                        "edge_velocity_change_per_hour": edge_velocity_change,
                        "stability_trend": "improving" if self.current_metrics.economic_stability_score > self.previous_metrics.economic_stability_score else "declining"
                    }
            
            # Add economic health assessment
            current["economic_health"] = self._assess_economic_health()
            
            # Add recommendations
            current["recommendations"] = self._generate_recommendations()
            
            return current
            
        except Exception as e:
            logger.error(f"Failed to generate telemetry summary: {e}")
            return {"error": str(e)}
    
    def _monitoring_loop(self) -> None:
        """Background monitoring loop for continuous telemetry."""
        logger.info("Economic telemetry monitoring loop started")
        
        while self._monitoring_active:
            try:
                # Create database session for this update
                from musicchain.adapters.tia_rewards import get_session
                session = get_session()
                
                try:
                    # Store previous metrics
                    self.previous_metrics = self.current_metrics
                    
                    # Compute current metrics
                    self.current_metrics = self.compute_current_metrics(session)
                    
                    # Add to time series windows
                    self._add_to_time_series()
                    
                    # Log significant changes
                    self._log_significant_changes()
                    
                    # Update statistics
                    self._update_count += 1
                    self._last_update_time = datetime.now()
                    
                    # Log periodic summary
                    if self._update_count % 10 == 0:
                        logger.info(f"Telemetry update #{self._update_count}: {self.current_metrics.total_nodes} nodes, {self.current_metrics.total_edges} edges, stability={self.current_metrics.economic_stability_score:.3f}")
                
                finally:
                    session.close()
                
            except Exception as e:
                logger.error(f"Telemetry monitoring loop error: {e}")
            
            # Sleep until next update
            for _ in range(self.update_interval_seconds):
                if not self._monitoring_active:
                    break
                time.sleep(1)
        
        logger.info("Economic telemetry monitoring loop ended")
    
    def _count_active_nodes(self, state: TemporalEconState) -> int:
        """Count nodes with recent activity (last hour)."""
        active_count = 0
        current_time = datetime.utcnow()
        one_hour_ago = current_time - timedelta(hours=1)
        
        for node in state.nodes.values():
            # Check if node has recent activity (this would need activity timestamps)
            # For now, count nodes with non-zero balances as active
            total_balance = sum(abs(v) for v in node.balances.values())
            if total_balance > 0:
                active_count += 1
        
        return active_count
    
    def _compute_edge_velocity(self, session: Any) -> Dict[str, float]:
        """Compute edge velocity (edges per time window)."""
        try:
            # Get recent edge count changes
            current_count = get_computed_edge_count(session)
            
            # Add to sliding window
            self.edge_window.append(current_count)
            
            if len(self.edge_window) < 2:
                return {"overall": 0.0}
            
            # Compute velocity as edges per hour
            time_span_hours = len(self.edge_window) * (self.update_interval_seconds / 3600)
            if time_span_hours > 0:
                edge_change = self.edge_window[-1] - self.edge_window[0]
                velocity = edge_change / time_span_hours
            else:
                velocity = 0.0
            
            return {"overall": velocity}
            
        except Exception as e:
            logger.error(f"Failed to compute edge velocity: {e}")
            return {"overall": 0.0}
    
    def _compute_balance_drift(self, state: TemporalEconState) -> Dict[str, Decimal]:
        """Compute balance drift (changes in node balances)."""
        drift = {}
        
        # This would compare with historical balances
        # For now, compute balance volatility as drift indicator
        for node_id, node in state.nodes.items():
            balances = list(node.balances.values())
            if balances:
                # Use standard deviation as drift measure
                if len(balances) > 1:
                    balance_volatility = Decimal(str(statistics.stdev([float(b) for b in balances])))
                    drift[node_id] = balance_volatility
                else:
                    drift[node_id] = Decimal("0")
        
        return drift
    
    def _compute_reward_entropy(self, state: TemporalEconState) -> float:
        """Compute reward distribution entropy (irregularity)."""
        try:
            # Collect all reward values from recent transitions
            rewards = []
            for node in state.nodes.values():
                for balance in node.balances.values():
                    if balance != 0:
                        rewards.append(abs(float(balance)))
            
            if not rewards:
                return 0.0
            
            # Compute Shannon entropy
            total_rewards = sum(rewards)
            if total_rewards == 0:
                return 0.0
            
            probabilities = [r / total_rewards for r in rewards]
            entropy = -sum(p * math.log2(p) for p in probabilities if p > 0)
            
            return entropy
            
        except Exception as e:
            logger.error(f"Failed to compute reward entropy: {e}")
            return 0.0
    
    def _compute_node_heat(self, state: TemporalEconState, edge_velocity: Dict[str, float]) -> Dict[str, float]:
        """Compute node heat (activity intensity)."""
        heat = {}
        
        # Base heat on balance magnitude and edge velocity
        for node_id, node in state.nodes.items():
            total_balance = sum(abs(v) for v in node.balances.values())
            
            # Normalize to 0-1 scale
            max_possible_balance = 1000000  # This would be configurable
            normalized_balance = min(total_balance / max_possible_balance, 1.0)
            
            # Combine with edge velocity
            velocity_factor = abs(edge_velocity.get("overall", 0.0)) / 100  # Normalize velocity
            heat_score = (normalized_balance + velocity_factor) / 2
            
            heat[node_id] = heat_score
        
        return heat
    
    def _compute_edge_flow_rates(self, session: Any, edge_velocity: Dict[str, float]) -> Dict[str, float]:
        """Compute edge flow rates by edge type."""
        # This would query edge log by type
        # For now, return overall velocity as flow rate
        return {"overall_flow": edge_velocity.get("overall", 0.0)}
    
    def _compute_inflation_rate(self, state: TemporalEconState) -> float:
        """Compute inflation rate (token supply changes)."""
        # This would track total token supply over time
        # For now, return 0 as placeholder
        return 0.0
    
    def _compute_economic_stability(
        self,
        edge_velocity: Dict[str, float],
        balance_drift: Dict[str, Decimal],
        reward_entropy: float
    ) -> float:
        """Compute overall economic stability score."""
        try:
            # Normalize individual components
            velocity_score = min(abs(edge_velocity.get("overall", 0.0)) / 10, 1.0)  # 10 edges/hour as baseline
            drift_score = min(sum(abs(v) for v in balance_drift.values()) / len(balance_drift) / 100, 1.0)  # 100 tokens as baseline
            entropy_score = min(reward_entropy / 10, 1.0)  # 10 bits as baseline
            
            # Weighted average (can be tuned)
            stability = (velocity_score * 0.4 + drift_score * 0.4 + entropy_score * 0.2)
            
            return max(0.0, min(1.0, stability))
            
        except Exception as e:
            logger.error(f"Failed to compute economic stability: {e}")
            return 0.0
    
    def _compute_gas_consumption(self, state: TemporalEconState) -> Dict[str, float]:
        """Compute gas consumption (if applicable)."""
        # This would track actual gas usage
        # For now, return placeholder
        return {"total": 0.0}
    
    def _count_quarantined_edges(self, state: TemporalEconState) -> int:
        """Count quarantined edges in state."""
        # This would check transition metadata
        # For now, return 0 as placeholder
        return 0
    
    def _add_to_time_series(self) -> None:
        """Add current metrics to time series windows."""
        self.reward_history.append(self.current_metrics.reward_entropy)
        
        # Add balance history for each node
        for node_id, drift in self.current_metrics.balance_drift.items():
            self.balance_history[node_id].append(drift)
    
    def _log_significant_changes(self) -> None:
        """Log significant changes in metrics."""
        if not self.previous_metrics.timestamp:
            return
        
        # Check for significant changes
        changes = []
        
        # Node count change
        node_change = self.current_metrics.total_nodes - self.previous_metrics.total_nodes
        if abs(node_change) > 10:  # 10% change threshold
            changes.append(f"Node count changed by {node_change}")
        
        # Edge velocity change
        vel_change = self.current_metrics.edge_velocity.get("overall", 0.0) - self.previous_metrics.edge_velocity.get("overall", 0.0)
        if abs(vel_change) > 5.0:  # 5 edges/hour change threshold
            changes.append(f"Edge velocity changed by {vel_change:.2f}/hour")
        
        # Stability score change
        stability_change = self.current_metrics.economic_stability_score - self.previous_metrics.economic_stability_score
        if abs(stability_change) > 0.1:  # 10% stability change
            changes.append(f"Stability score changed by {stability_change:.3f}")
        
        if changes:
            logger.warning(f"Significant economic changes detected: {'; '.join(changes)}")
    
    def _compute_rate_change(self, current: Dict[str, float], previous: Dict[str, float], time_seconds: float) -> float:
        """Compute rate of change for metric."""
        if not current or not previous:
            return 0.0
        
        current_val = current.get("overall", 0.0)
        previous_val = previous.get("overall", 0.0)
        
        change = current_val - previous_val
        hours = time_seconds / 3600
        
        return change / hours if hours > 0 else 0.0
    
    def _assess_economic_health(self) -> Dict[str, Any]:
        """Assess overall economic health."""
        stability = self.current_metrics.economic_stability_score
        
        if stability > 0.8:
            status = "excellent"
            color = "green"
        elif stability > 0.6:
            status = "good"
            color = "blue"
        elif stability > 0.4:
            status = "fair"
            color = "yellow"
        else:
            status = "poor"
            color = "red"
        
        return {
            "status": status,
            "color": color,
            "score": stability,
            "issues": self._identify_economic_issues()
        }
    
    def _identify_economic_issues(self) -> List[str]:
        """Identify potential economic issues."""
        issues = []
        
        # Check for high entropy (unusual distribution)
        if self.current_metrics.reward_entropy > 8.0:
            issues.append("High reward entropy detected")
        
        # Check for high balance drift
        avg_drift = sum(abs(v) for v in self.current_metrics.balance_drift.values()) / len(self.current_metrics.balance_drift) if self.current_metrics.balance_drift else 0
        if avg_drift > 50:
            issues.append("High balance volatility detected")
        
        # Check for low activity
        activity_ratio = self.current_metrics.active_nodes / max(self.current_metrics.total_nodes, 1)
        if activity_ratio < 0.1:
            issues.append("Low network activity")
        
        # Check for high edge velocity
        if abs(self.current_metrics.edge_velocity.get("overall", 0.0)) > 50:
            issues.append("High edge velocity detected")
        
        return issues
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on current metrics."""
        recommendations = []
        
        # Low activity recommendations
        activity_ratio = self.current_metrics.active_nodes / max(self.current_metrics.total_nodes, 1)
        if activity_ratio < 0.1:
            recommendations.append("Consider user engagement incentives")
        
        # High volatility recommendations
        if self.current_metrics.reward_entropy > 8.0:
            recommendations.append("Review reward distribution mechanisms")
        
        # Stability recommendations
        if self.current_metrics.economic_stability_score < 0.5:
            recommendations.append("Implement economic stabilization measures")
        
        return recommendations


# Global telemetry engine instance
_telemetry_engine: Optional[EconomicTelemetryEngine] = None


def get_telemetry_engine() -> EconomicTelemetryEngine:
    """Get cached telemetry engine instance or create new one."""
    global _telemetry_engine
    if _telemetry_engine is None:
        _telemetry_engine = EconomicTelemetryEngine()
    return _telemetry_engine


def start_telemetry_monitoring(window_size: int = 1000, update_interval_seconds: int = 60) -> None:
    """
    Start continuous economic telemetry monitoring.
    
    Args:
        window_size: Size of sliding window for metrics
        update_interval_seconds: How often to update metrics
    """
    engine = get_telemetry_engine()
    engine.start_monitoring()


def stop_telemetry_monitoring() -> None:
    """Stop continuous economic telemetry monitoring."""
    engine = get_telemetry_engine()
    engine.stop_monitoring()


def get_current_telemetry(session: Any) -> TelemetryMetrics:
    """
    Get current economic telemetry metrics.
    
    Args:
        session: Database session
        
    Returns:
        Current TelemetryMetrics
    """
    engine = get_telemetry_engine()
    return engine.compute_current_metrics(session)


def get_telemetry_summary(hours: int = 24) -> Dict[str, Any]:
    """
    Get economic telemetry summary.
    
    Args:
        hours: Number of hours to summarize
        
    Returns:
        Telemetry summary with trends and analysis
    """
    engine = get_telemetry_engine()
    return engine.get_telemetry_summary(hours)
