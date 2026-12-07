"""
Parameter Sweep System

Phase B: Observation Layer

This system performs systematic parameter sweeps to explore phase space
and map parameter regions to emergent field behavior.

Purpose:
- Identify critical parameter thresholds
- Map phase space regions to emergent regimes
- Discover stability boundaries
- Build Emergence Atlas for parameter → behavior mapping
"""

from typing import Dict, List, Tuple, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
import numpy as np
import pandas as pd
import json
import logging

from musicchain.core.field_simulator import FieldSimulator, SimulationConfig
from musicchain.core.experiment_manifest import (
    ExperimentManifest, ExperimentManifestBuilder, ExperimentRegistry
)
from musicchain.core.field_observatory import FieldObservatory, EmergentRegime

logger = logging.getLogger(__name__)


@dataclass
class ParameterSweepConfig:
    """Configuration for parameter sweep."""
    sweep_name: str
    description: str
    
    # Parameter to sweep
    parameter_name: str  # 'drift_routing', 'diffusion_fuel', 'replay_weight', etc.
    parameter_range: Tuple[float, float]  # (min, max)
    num_steps: int
    
    # Base configuration
    base_config: SimulationConfig
    
    # Simulation parameters
    num_timesteps: int = 200
    snapshot_interval: int = 10
    
    # Reproducibility
    seed_base: int = 42


@dataclass
class SweepResult:
    """Result of a single parameter sweep step."""
    parameter_value: float
    experiment_id: str
    manifest: ExperimentManifest
    
    # Final state metrics
    final_projected: float
    final_active: float
    final_settled: float
    final_energy: float
    final_entropy: float
    final_attractors: int
    
    # Detected regimes
    regimes: List[str]
    
    # Critical transitions
    num_transitions: int
    transition_types: List[str]
    
    # Stability metrics
    stability_score: float  # 0-1, higher = more stable
    volatility_score: float  # 0-1, higher = more volatile
    
    def to_dict(self) -> Dict:
        return {
            'parameter_value': self.parameter_value,
            'experiment_id': self.experiment_id,
            'final_projected': self.final_projected,
            'final_active': self.final_active,
            'final_settled': self.final_settled,
            'final_energy': self.final_energy,
            'final_entropy': self.final_entropy,
            'final_attractors': self.final_attractors,
            'regimes': self.regimes,
            'num_transitions': self.num_transitions,
            'transition_types': self.transition_types,
            'stability_score': self.stability_score,
            'volatility_score': self.volatility_score
        }


@dataclass
class EmergenceAtlas:
    """
    Atlas mapping parameter regions to emergent behavior.
    
    Builds a comprehensive map of phase space showing:
    - Which parameter regions produce which regimes
    - Critical thresholds and phase boundaries
    - Stability zones
    - Metastable regions
    """
    sweep_name: str
    parameter_name: str
    parameter_range: Tuple[float, float]
    results: List[SweepResult]
    
    # Discovered regimes
    regime_regions: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    
    # Critical thresholds
    critical_thresholds: List[float] = field(default_factory=list)
    
    # Stability zones
    stable_regions: List[Tuple[float, float]] = field(default_factory=list)
    unstable_regions: List[Tuple[float, float]] = field(default_factory=list)
    
    def analyze_regime_regions(self) -> None:
        """Analyze results to identify regime regions."""
        # Group by regime
        regime_values: Dict[str, List[float]] = {}
        
        for result in self.results:
            for regime in result.regimes:
                if regime not in regime_values:
                    regime_values[regime] = []
                regime_values[regime].append(result.parameter_value)
        
        # Identify continuous regions for each regime
        for regime, values in regime_values.items():
            if len(values) >= 2:
                values_sorted = sorted(values)
                self.regime_regions[regime] = (values_sorted[0], values_sorted[-1])
    
    def analyze_stability(self) -> None:
        """Analyze stability zones."""
        stable_values = []
        unstable_values = []
        
        for result in self.results:
            if result.stability_score > 0.7:
                stable_values.append(result.parameter_value)
            elif result.stability_score < 0.3:
                unstable_values.append(result.parameter_value)
        
        # Identify continuous stable regions
        if stable_values:
            stable_values_sorted = sorted(stable_values)
            self.stable_regions = self._find_continuous_regions(stable_values_sorted)
        
        # Identify continuous unstable regions
        if unstable_values:
            unstable_values_sorted = sorted(unstable_values)
            self.unstable_regions = self._find_continuous_regions(unstable_values_sorted)
    
    def _find_continuous_regions(self, values: List[float], 
                                 gap_threshold: float = 0.1) -> List[Tuple[float, float]]:
        """Find continuous regions in sorted values."""
        if not values:
            return []
        
        regions = []
        current_region = [values[0]]
        
        for i in range(1, len(values)):
            if values[i] - values[i-1] <= gap_threshold:
                current_region.append(values[i])
            else:
                regions.append((current_region[0], current_region[-1]))
                current_region = [values[i]]
        
        if current_region:
            regions.append((current_region[0], current_region[-1]))
        
        return regions
    
    def detect_critical_thresholds(self) -> None:
        """Detect critical parameter thresholds where behavior changes."""
        # Look for sudden changes in metrics
        parameter_values = [r.parameter_value for r in self.results]
        stability_scores = [r.stability_score for r in self.results]
        attractor_counts = [r.final_attractors for r in self.results]
        
        # Detect stability drops
        for i in range(1, len(stability_scores)):
            if abs(stability_scores[i] - stability_scores[i-1]) > 0.3:
                self.critical_thresholds.append(parameter_values[i])
        
        # Detect attractor explosions
        for i in range(1, len(attractor_counts)):
            if abs(attractor_counts[i] - attractor_counts[i-1]) > 2:
                self.critical_thresholds.append(parameter_values[i])
        
        # Remove duplicates
        self.critical_thresholds = sorted(list(set(self.critical_thresholds)))
    
    def to_dict(self) -> Dict:
        """Convert atlas to dictionary."""
        return {
            'sweep_name': self.sweep_name,
            'parameter_name': self.parameter_name,
            'parameter_range': self.parameter_range,
            'num_results': len(self.results),
            'regime_regions': self.regime_regions,
            'critical_thresholds': self.critical_thresholds,
            'stable_regions': self.stable_regions,
            'unstable_regions': self.unstable_regions
        }
    
    def export_atlas(self, filepath: str) -> None:
        """Export atlas to JSON."""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info(f"🗺️ Emergence Atlas exported to {filepath}")


class ParameterSweep:
    """
    Parameter sweep executor for systematic phase space exploration.
    
    Performs controlled parameter variations to map emergent behavior.
    """
    
    def __init__(self, config: ParameterSweepConfig):
        """Initialize parameter sweep."""
        self.config = config
        self.results: List[SweepResult] = []
        self.registry = ExperimentRegistry()
    
    def execute_sweep(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> EmergenceAtlas:
        """
        Execute parameter sweep.
        
        Args:
            progress_callback: Optional callback (current_step, total_steps)
        
        Returns:
            EmergenceAtlas with results
        """
        logger.info(f"🔬 Starting parameter sweep: {self.config.sweep_name}")
        logger.info(f"Parameter: {self.config.parameter_name}")
        logger.info(f"Range: {self.config.parameter_range[0]} → {self.config.parameter_range[1]}")
        logger.info(f"Steps: {self.config.num_steps}")
        
        # Generate parameter values
        param_values = np.linspace(
            self.config.parameter_range[0],
            self.config.parameter_range[1],
            self.config.num_steps
        )
        
        # Execute sweep
        for i, param_value in enumerate(param_values):
            logger.info(f"📍 Step {i+1}/{self.config.num_steps}: {self.config.parameter_name} = {param_value:.4f}")
            
            # Create modified config
            sweep_config = self._create_sweep_config(param_value)
            
            # Run simulation
            result = self._run_single_sweep(param_value, sweep_config, i)
            self.results.append(result)
            
            # Progress callback
            if progress_callback:
                progress_callback(i + 1, self.config.num_steps)
        
        # Build atlas
        atlas = EmergenceAtlas(
            sweep_name=self.config.sweep_name,
            parameter_name=self.config.parameter_name,
            parameter_range=self.config.parameter_range,
            results=self.results
        )
        
        # Analyze atlas
        atlas.analyze_regime_regions()
        atlas.analyze_stability()
        atlas.detect_critical_thresholds()
        
        logger.info(f"✅ Parameter sweep complete: {len(self.results)} results")
        
        return atlas
    
    def _create_sweep_config(self, param_value: float) -> SimulationConfig:
        """Create simulation config with modified parameter."""
        # Start with base config
        base_dict = {
            'num_nodes': self.config.base_config.num_nodes,
            'num_edges': self.config.base_config.num_edges,
            'num_timesteps': self.config.num_timesteps,
            'dt': self.config.base_config.dt,
            'random_seed': self.config.seed_base,
            'edge_weight_mean': self.config.base_config.edge_weight_mean,
            'edge_weight_std': self.config.base_config.edge_weight_std,
            'initial_mccc_mean': self.config.base_config.initial_mccc_mean,
            'initial_fuel_mean': self.config.base_config.initial_fuel_mean,
            'initial_gas_mean': self.config.base_config.initial_gas_mean,
            'drift_routing_weight': self.config.base_config.drift_routing_weight,
            'drift_replay_weight': self.config.base_config.drift_replay_weight,
            'drift_semantic_weight': self.config.base_config.drift_semantic_weight,
            'drift_influence_weight': self.config.base_config.drift_influence_weight,
            'drift_cluster_weight': self.config.base_config.drift_cluster_weight,
            'snapshot_interval': self.config.snapshot_interval,
            'adaptive_dt': self.config.base_config.adaptive_dt,
            'max_dt': self.config.base_config.max_dt,
            'min_dt': self.config.base_config.min_dt,
            'cfl_safety_factor': self.config.base_config.cfl_safety_factor
        }
        
        # Modify swept parameter
        param_name = self.config.parameter_name
        if param_name == 'drift_routing':
            base_dict['drift_routing_weight'] = param_value
        elif param_name == 'drift_replay':
            base_dict['drift_replay_weight'] = param_value
        elif param_name == 'drift_semantic':
            base_dict['drift_semantic_weight'] = param_value
        elif param_name == 'diffusion_fuel':
            # This would need to be handled differently in the simulator
            # For now, we'll store it as a custom parameter
            pass
        
        return SimulationConfig(**base_dict)
    
    def _run_single_sweep(self, param_value: float, config: SimulationConfig, 
                         step_index: int) -> SweepResult:
        """Run a single sweep step."""
        # Create simulator
        simulator = FieldSimulator(config)
        
        # Generate graph
        from musicchain.core.field_simulator import SyntheticGraphGenerator
        node_ids = list(range(config.num_nodes))
        edges = SyntheticGraphGenerator.generate_random_graph(
            config.num_nodes, config.num_edges,
            config.edge_weight_mean, config.edge_weight_std
        )
        
        # Initialize
        simulator.initialize_topology(node_ids, edges)
        simulator.initialize_resources()
        simulator.initialize_drift_velocities()
        
        # Run simulation
        simulator.run_simulation()
        
        # Create observatory
        observatory = FieldObservatory(simulator)
        
        # Get final state
        final_snapshot = simulator.snapshots[-1]
        
        # Get regimes
        regimes = observatory.timeline.detect_regimes()
        regime_names = [r.name for r in regimes]
        
        # Get transitions
        transitions = observatory.timeline.detect_critical_transitions()
        transition_types = list(set([t.transition_type for t in transitions]))
        
        # Compute stability score (inverse of volatility)
        # Higher stability = fewer transitions, smoother metrics
        stability_score = 1.0 - min(1.0, len(transitions) / 10.0)
        
        # Compute volatility score (variation in metrics)
        if len(simulator.snapshots) > 1:
            projected_values = [s.total_projected for s in simulator.snapshots]
            volatility_score = np.std(projected_values) / (np.mean(projected_values) + 1e-6)
            volatility_score = min(1.0, volatility_score)
        else:
            volatility_score = 0.0
        
        # Create result
        result = SweepResult(
            parameter_value=param_value,
            experiment_id=f"{self.config.sweep_name}_step{step_index}",
            manifest=None,  # Could create full manifest if needed
            final_projected=final_snapshot.total_projected,
            final_active=final_snapshot.total_active,
            final_settled=final_snapshot.total_settled,
            final_energy=final_snapshot.dirichlet_energy,
            final_entropy=final_snapshot.entropy_pressure,
            final_attractors=final_snapshot.num_attractors,
            regimes=regime_names,
            num_transitions=len(transitions),
            transition_types=transition_types,
            stability_score=stability_score,
            volatility_score=volatility_score
        )
        
        return result
    
    def export_results_csv(self, filepath: str) -> None:
        """Export sweep results to CSV."""
        data = [r.to_dict() for r in self.results]
        df = pd.DataFrame(data)
        df.to_csv(filepath, index=False)
        logger.info(f"📊 Sweep results exported to {filepath}")


# Predefined sweep configurations
def create_drift_routing_sweep() -> ParameterSweepConfig:
    """Create drift routing weight sweep."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=200,
        dt=0.1,
        random_seed=42
    )
    
    return ParameterSweepConfig(
        sweep_name="drift_routing_sweep",
        description="Sweep drift routing weight to observe highway formation",
        parameter_name="drift_routing",
        parameter_range=(0.0, 1.0),
        num_steps=20,
        base_config=base_config,
        num_timesteps=200,
        snapshot_interval=10,
        seed_base=42
    )


def create_replay_persistence_sweep() -> ParameterSweepConfig:
    """Create replay persistence sweep."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=200,
        dt=0.1,
        random_seed=42
    )
    
    return ParameterSweepConfig(
        sweep_name="replay_persistence_sweep",
        description="Sweep replay persistence to observe sedimentation",
        parameter_name="drift_replay",
        parameter_range=(0.0, 1.0),
        num_steps=20,
        base_config=base_config,
        num_timesteps=200,
        snapshot_interval=10,
        seed_base=42
    )


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🔬 Parameter Sweep System")
    print("=" * 60)
    print("Phase space exploration for emergent field behavior")
    print("=" * 60)
