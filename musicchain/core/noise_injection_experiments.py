"""
Noise Injection Experiments

Phase B: Observation Layer

This system injects controlled noise into field simulations to test resilience
and observe system response to perturbations.

Purpose:
- Test field resilience to random perturbations
- Identify fragile vs robust regimes
- Detect chaotic sensitivity to initial conditions
- Observe lock-in behavior under disturbance
- Measure recovery dynamics after shocks
"""

from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
import numpy as np
import pandas as pd
import logging

from musicchain.core.field_simulator import FieldSimulator, SimulationConfig

logger = logging.getLogger(__name__)


@dataclass
class NoiseInjectionConfig:
    """Configuration for noise injection experiments."""
    experiment_name: str
    description: str
    
    # Base simulation
    base_config: SimulationConfig
    num_timesteps: int = 500
    
    # Noise parameters
    noise_type: str  # 'random_perturbation', 'entropy_reinjection', 'drift_disturbance'
    noise_magnitude: float = 0.1
    injection_interval: int = 50  # Inject noise every N timesteps
    
    # Perturbation types
    perturb_resources: bool = True
    perturb_drift: bool = True
    perturb_topology: bool = False
    
    # Recovery observation
    observe_recovery: bool = True
    recovery_window: int = 100  # Timesteps to observe after injection
    
    # Reproducibility
    random_seed: int = 42


@dataclass
class NoiseInjectionResult:
    """Result of noise injection experiment."""
    experiment_name: str
    config: NoiseInjectionConfig
    
    # Timing
    start_time: datetime
    end_time: datetime
    
    # Injection events
    num_injections: int
    injection_timesteps: List[int]
    
    # Resilience metrics
    resilience_score: float  # 0-1, higher = more resilient
    recovery_time: float  # Average timesteps to recover
    volatility_increase: float  # How much volatility increased
    
    # Classification
    system_response: str  # 'resilient', 'fragile', 'chaotic', 'lock_in'
    
    # Detailed metrics
    pre_noise_stability: float
    post_noise_stability: float
    recovery_rate: float
    
    def to_dict(self) -> Dict:
        return {
            'experiment_name': self.experiment_name,
            'noise_type': self.config.noise_type,
            'noise_magnitude': self.config.noise_magnitude,
            'num_injections': self.num_injections,
            'resilience_score': self.resilience_score,
            'recovery_time': self.recovery_time,
            'volatility_increase': self.volatility_increase,
            'system_response': self.system_response,
            'pre_noise_stability': self.pre_noise_stability,
            'post_noise_stability': self.post_noise_stability,
            'recovery_rate': self.recovery_rate
        }


class NoiseInjectionRunner:
    """
    Runner for noise injection experiments.
    
    Injects controlled perturbations to test field resilience and
    observe system response dynamics.
    """
    
    def __init__(self, config: NoiseInjectionConfig):
        """Initialize noise injection runner."""
        self.config = config
        self.simulator: Optional[FieldSimulator] = None
        self.injection_events: List[Dict] = []
    
    def run_experiment(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> NoiseInjectionResult:
        """
        Run noise injection experiment.
        
        Args:
            progress_callback: Optional callback (current_timestep, total_timesteps)
        
        Returns:
            NoiseInjectionResult with resilience metrics
        """
        import time
        
        logger.info(f"🎲 Starting noise injection experiment: {self.config.experiment_name}")
        logger.info(f"Noise type: {self.config.noise_type}")
        logger.info(f"Noise magnitude: {self.config.noise_magnitude}")
        
        # Create simulator
        self.simulator = FieldSimulator(self.config.base_config)
        
        # Initialize
        from musicchain.core.field_simulator import SyntheticGraphGenerator
        node_ids = list(range(self.config.base_config.num_nodes))
        edges = SyntheticGraphGenerator.generate_random_graph(
            self.config.base_config.num_nodes, self.config.base_config.num_edges,
            self.config.base_config.edge_weight_mean, self.config.base_config.edge_weight_std
        )
        
        self.simulator.initialize_topology(node_ids, edges)
        self.simulator.initialize_resources()
        self.simulator.initialize_drift_velocities()
        
        # Run simulation with noise injection
        start_time = datetime.now()
        
        # Measure pre-noise stability
        pre_noise_metrics = []
        for _ in range(min(50, self.config.injection_interval)):
            self.simulator.simulate_step()
            pre_noise_metrics.append(self._compute_stability_metric())
        
        pre_noise_stability = np.mean(pre_noise_metrics)
        
        # Main simulation with noise injection
        for timestep in range(self.config.injection_interval, self.config.num_timesteps):
            # Check if it's time to inject noise
            if timestep % self.config.injection_interval == 0:
                self._inject_noise(timestep)
            
            # Run step
            self.simulator.simulate_step()
            
            # Progress callback
            if progress_callback:
                progress_callback(timestep, self.config.num_timesteps)
        
        end_time = datetime.now()
        
        # Compute resilience metrics
        resilience_score = self._compute_resilience_score()
        recovery_time = self._compute_recovery_time()
        volatility_increase = self._compute_volatility_increase()
        system_response = self._classify_system_response()
        
        # Compute post-noise stability
        post_noise_metrics = []
        for _ in range(min(50, len(self.simulator.snapshots))):
            snapshot = self.simulator.snapshots[-(50 - _)] if len(self.simulator.snapshots) >= 50 else self.simulator.snapshots[_]
            post_noise_metrics.append(self._compute_stability_metric_from_snapshot(snapshot))
        
        post_noise_stability = np.mean(post_noise_metrics) if post_noise_metrics else 0.0
        
        recovery_rate = self._compute_recovery_rate()
        
        # Create result
        result = NoiseInjectionResult(
            experiment_name=self.config.experiment_name,
            config=self.config,
            start_time=start_time,
            end_time=end_time,
            num_injections=len(self.injection_events),
            injection_timesteps=[e['timestep'] for e in self.injection_events],
            resilience_score=resilience_score,
            recovery_time=recovery_time,
            volatility_increase=volatility_increase,
            system_response=system_response,
            pre_noise_stability=pre_noise_stability,
            post_noise_stability=post_noise_stability,
            recovery_rate=recovery_rate
        )
        
        logger.info(f"✅ Noise injection experiment complete")
        logger.info(f"   System response: {system_response}")
        logger.info(f"   Resilience score: {resilience_score:.3f}")
        
        return result
    
    def _inject_noise(self, timestep: int) -> None:
        """Inject noise into the system."""
        event = {
            'timestep': timestep,
            'noise_type': self.config.noise_type,
            'magnitude': self.config.noise_magnitude
        }
        
        if self.config.noise_type == 'random_perturbation':
            self._inject_random_perturbation()
        elif self.config.noise_type == 'entropy_reinjection':
            self._inject_entropy_reinjection()
        elif self.config.noise_type == 'drift_disturbance':
            self._inject_drift_disturbance()
        
        self.injection_events.append(event)
        logger.info(f"🎲 Noise injected at t={timestep}")
    
    def _inject_random_perturbation(self) -> None:
        """Inject random perturbation to resources."""
        for node_id in self.simulator.topology.nodes:
            # Add random noise to fuel resources
            for phase in ['potential', 'active', 'settled']:
                current = self.simulator.topology.get_node_resource(node_id, 'fuel', phase)
                noise = np.random.normal(0, self.config.noise_magnitude * 0.01)
                new_value = max(0.0, current + noise)
                self.simulator.topology.set_node_resource(node_id, 'fuel', phase, new_value)
    
    def _inject_entropy_reinjection(self) -> None:
        """Inject entropy by randomizing phase distribution."""
        for node_id in self.simulator.topology.nodes:
            # Randomize phase distribution while preserving total
            total = (self.simulator.topology.get_node_resource(node_id, 'fuel', 'potential') +
                    self.simulator.topology.get_node_resource(node_id, 'fuel', 'active') +
                    self.simulator.topology.get_node_resource(node_id, 'fuel', 'settled'))
            
            # Redistribute randomly
            random_split = np.random.dirichlet([1, 1, 1])
            self.simulator.topology.set_node_resource(node_id, 'fuel', 'potential', total * random_split[0])
            self.simulator.topology.set_node_resource(node_id, 'fuel', 'active', total * random_split[1])
            self.simulator.topology.set_node_resource(node_id, 'fuel', 'settled', total * random_split[2])
    
    def _inject_drift_disturbance(self) -> None:
        """Inject disturbance to drift velocities."""
        for (source, target), drift in self.simulator.topology.drift_velocities.items():
            # Add random noise to drift velocity
            noise = np.random.normal(0, self.config.noise_magnitude)
            new_velocity = max(0.0, drift.velocity + noise)
            drift.velocity = new_velocity
    
    def _compute_stability_metric(self) -> float:
        """Compute stability metric from current state."""
        snapshot = self.simulator.snapshots[-1]
        
        # Stability = inverse of normalized variance
        projected = snapshot.total_projected
        active = snapshot.total_active
        settled = snapshot.total_settled
        
        total = projected + active + settled
        if total == 0:
            return 0.0
        
        # Compute balance
        balance = 1.0 - (abs(projected - active) + abs(active - settled)) / (2 * total)
        return max(0.0, balance)
    
    def _compute_stability_metric_from_snapshot(self, snapshot) -> float:
        """Compute stability metric from snapshot."""
        projected = snapshot.total_projected
        active = snapshot.total_active
        settled = snapshot.total_settled
        
        total = projected + active + settled
        if total == 0:
            return 0.0
        
        balance = 1.0 - (abs(projected - active) + abs(active - settled)) / (2 * total)
        return max(0.0, balance)
    
    def _compute_resilience_score(self) -> float:
        """Compute resilience score (0-1, higher = more resilient)."""
        if not self.injection_events:
            return 1.0
        
        # Compare pre and post stability
        pre_stability = self._compute_average_stability_before_first_injection()
        post_stability = self._compute_average_stability_after_last_injection()
        
        # Resilience = how well stability recovered
        if pre_stability > 0:
            recovery_ratio = post_stability / pre_stability
            return min(1.0, recovery_ratio)
        
        return 0.0
    
    def _compute_average_stability_before_first_injection(self) -> float:
        """Compute average stability before first injection."""
        if not self.injection_events:
            return 0.0
        
        first_injection = self.injection_events[0]['timestep']
        snapshots_before = [s for s in self.simulator.snapshots if s.timestep < first_injection]
        
        if not snapshots_before:
            return 0.0
        
        stabilities = [self._compute_stability_metric_from_snapshot(s) for s in snapshots_before]
        return np.mean(stabilities)
    
    def _compute_average_stability_after_last_injection(self) -> float:
        """Compute average stability after last injection."""
        if not self.injection_events:
            return 0.0
        
        last_injection = self.injection_events[-1]['timestep']
        snapshots_after = [s for s in self.simulator.snapshots if s.timestep > last_injection]
        
        if not snapshots_after:
            return 0.0
        
        stabilities = [self._compute_stability_metric_from_snapshot(s) for s in snapshots_after]
        return np.mean(stabilities)
    
    def _compute_recovery_time(self) -> float:
        """Compute average recovery time after injections."""
        if not self.injection_events:
            return 0.0
        
        recovery_times = []
        
        for event in self.injection_events:
            injection_timestep = event['timestep']
            
            # Find when stability recovers to 90% of pre-injection level
            pre_stability = self._compute_stability_at_timestep(injection_timestep - 1)
            target_stability = 0.9 * pre_stability
            
            recovered = False
            for i in range(injection_timestep, min(injection_timestep + self.config.recovery_window, len(self.simulator.snapshots))):
                snapshot = self.simulator.snapshots[i]
                current_stability = self._compute_stability_metric_from_snapshot(snapshot)
                
                if current_stability >= target_stability:
                    recovery_times.append(i - injection_timestep)
                    recovered = True
                    break
            
            if not recovered:
                recovery_times.append(self.config.recovery_window)
        
        return np.mean(recovery_times) if recovery_times else 0.0
    
    def _compute_stability_at_timestep(self, timestep: int) -> float:
        """Compute stability at specific timestep."""
        if timestep < len(self.simulator.snapshots):
            snapshot = self.simulator.snapshots[timestep]
            return self._compute_stability_metric_from_snapshot(snapshot)
        return 0.0
    
    def _compute_volatility_increase(self) -> float:
        """Compute how much volatility increased due to noise."""
        if not self.injection_events:
            return 0.0
        
        # Compute volatility before and after injections
        pre_volatility = self._compute_volatility_before_first_injection()
        post_volatility = self._compute_volatility_after_last_injection()
        
        if pre_volatility > 0:
            return (post_volatility - pre_volatility) / pre_volatility
        
        return 0.0
    
    def _compute_volatility_before_first_injection(self) -> float:
        """Compute volatility before first injection."""
        if not self.injection_events:
            return 0.0
        
        first_injection = self.injection_events[0]['timestep']
        snapshots_before = [s for s in self.simulator.snapshots if s.timestep < first_injection]
        
        if len(snapshots_before) < 2:
            return 0.0
        
        values = [s.total_projected for s in snapshots_before]
        return np.std(values) / (np.mean(values) + 1e-6)
    
    def _compute_volatility_after_last_injection(self) -> float:
        """Compute volatility after last injection."""
        if not self.injection_events:
            return 0.0
        
        last_injection = self.injection_events[-1]['timestep']
        snapshots_after = [s for s in self.simulator.snapshots if s.timestep > last_injection]
        
        if len(snapshots_after) < 2:
            return 0.0
        
        values = [s.total_projected for s in snapshots_after]
        return np.std(values) / (np.mean(values) + 1e-6)
    
    def _classify_system_response(self) -> str:
        """Classify system response to noise."""
        resilience = self._compute_resilience_score()
        volatility_increase = self._compute_volatility_increase()
        
        if resilience > 0.8 and volatility_increase < 0.2:
            return 'resilient'
        elif resilience < 0.3:
            return 'fragile'
        elif volatility_increase > 1.0:
            return 'chaotic'
        else:
            return 'lock_in'
    
    def _compute_recovery_rate(self) -> float:
        """Compute recovery rate (stability recovery per timestep)."""
        recovery_time = self._compute_recovery_time()
        if recovery_time > 0:
            return 1.0 / recovery_time
        return 0.0
    
    def export_result(self, result: NoiseInjectionResult, filepath: str) -> None:
        """Export result to JSON."""
        import json
        
        with open(filepath, 'w') as f:
            json.dump(result.to_dict(), f, indent=2)
        
        logger.info(f"📊 Noise injection result exported to {filepath}")


# Predefined noise injection configurations
def create_random_perturbation_experiment() -> NoiseInjectionConfig:
    """Create random perturbation noise injection experiment."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=500,
        dt=0.1,
        random_seed=42
    )
    
    return NoiseInjectionConfig(
        experiment_name="random_perturbation_resilience",
        description="Test resilience to random resource perturbations",
        base_config=base_config,
        noise_type='random_perturbation',
        noise_magnitude=0.1,
        injection_interval=50,
        random_seed=42
    )


def create_entropy_reinjection_experiment() -> NoiseInjectionConfig:
    """Create entropy reinjection noise injection experiment."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=500,
        dt=0.1,
        random_seed=42
    )
    
    return NoiseInjectionConfig(
        experiment_name="entropy_reinjection_resilience",
        description="Test resilience to entropy reinjections",
        base_config=base_config,
        noise_type='entropy_reinjection',
        noise_magnitude=0.1,
        injection_interval=50,
        random_seed=42
    )


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🎲 Noise Injection Experiments")
    print("=" * 60)
    print("Resilience testing through controlled perturbations")
    print("=" * 60)
