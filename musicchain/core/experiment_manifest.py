"""
Experiment Manifest System

Phase B: Observation & Reproducibility

This system provides reproducible experiment tracking for field simulation scenarios.
Each experiment is fully documented with all parameters for exact reproduction.

Purpose:
- Exact reproducibility of simulation runs
- Comparison between different parameter sets
- Identification of emergent regimes
- Scientific documentation of field behavior
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime
import json
import hashlib
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GraphConfig:
    """Graph topology configuration."""
    graph_type: str  # 'random', 'clustered', 'scale_free'
    num_nodes: int
    num_edges: int
    edge_weight_mean: float
    edge_weight_std: float
    num_clusters: Optional[int] = None  # For clustered graphs
    inter_cluster_prob: Optional[float] = None  # For clustered graphs
    exponent: Optional[float] = None  # For scale-free graphs


@dataclass(frozen=True, slots=True)
class DiffusionConfig:
    """Diffusion parameters configuration."""
    mccc_diffusion: float
    fuel_diffusion: float
    gas_diffusion: float
    potential_diffusion: float
    active_diffusion: float
    settled_diffusion: float


@dataclass(frozen=True, slots=True)
class DriftConfig:
    """Drift velocity configuration."""
    routing_weight: float
    replay_weight: float
    semantic_weight: float
    influence_weight: float
    cluster_weight: float


@dataclass(frozen=True, slots=True)
class ResourceConfig:
    """Initial resource configuration."""
    mccc_mean: float
    fuel_mean: float
    gas_mean: float


@dataclass(frozen=True, slots=True)
class NumericalConfig:
    """Numerical stability configuration."""
    dt: float
    adaptive_dt: bool
    max_dt: float
    min_dt: float
    cfl_safety_factor: float


@dataclass(frozen=True, slots=True)
class ScenarioConfig:
    """Scenario-specific configuration."""
    scenario_name: str
    description: str
    viral_node: Optional[int] = None  # For viral spike
    viral_multiplier: Optional[float] = None  # For viral spike
    niche_cluster: Optional[int] = None  # For replay niche
    niche_multiplier: Optional[float] = None  # For replay niche
    bot_nodes: Optional[List[int]] = None  # For bot wave
    frozen_cluster: Optional[int] = None  # For frozen attractor


@dataclass(frozen=True, slots=True)
class ExperimentManifest:
    """
    Complete experiment manifest for reproducibility.
    
    This contains all parameters needed to exactly reproduce a simulation run.
    """
    # Metadata
    experiment_id: str
    timestamp: datetime
    scenario: ScenarioConfig
    
    # Configuration
    graph: GraphConfig
    diffusion: DiffusionConfig
    drift: DriftConfig
    resources: ResourceConfig
    numerical: NumericalConfig
    
    # Simulation parameters
    num_timesteps: int
    snapshot_interval: int
    random_seed: int
    
    # Results (filled after simulation)
    final_state: Optional[Dict[str, Any]] = None
    emergent_phenomena: Optional[List[str]] = None
    anomalies: Optional[List[str]] = None
    
    def get_hash(self) -> str:
        """Get unique hash of experiment configuration."""
        config_dict = {
            'scenario': asdict(self.scenario),
            'graph': asdict(self.graph),
            'diffusion': asdict(self.diffusion),
            'drift': asdict(self.drift),
            'resources': asdict(self.resources),
            'numerical': asdict(self.numerical),
            'num_timesteps': self.num_timesteps,
            'snapshot_interval': self.snapshot_interval,
            'random_seed': self.random_seed
        }
        config_str = json.dumps(config_dict, sort_keys=True)
        return hashlib.sha256(config_str.encode()).hexdigest()[:16]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert manifest to dictionary."""
        return {
            'experiment_id': self.experiment_id,
            'timestamp': self.timestamp.isoformat(),
            'hash': self.get_hash(),
            'scenario': asdict(self.scenario),
            'graph': asdict(self.graph),
            'diffusion': asdict(self.diffusion),
            'drift': asdict(self.drift),
            'resources': asdict(self.resources),
            'numerical': asdict(self.numerical),
            'num_timesteps': self.num_timesteps,
            'snapshot_interval': self.snapshot_interval,
            'random_seed': self.random_seed,
            'final_state': self.final_state,
            'emergent_phenomena': self.emergent_phenomena,
            'anomalies': self.anomalies
        }
    
    def save_json(self, filepath: str) -> None:
        """Save manifest to JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info(f"💾 Saved experiment manifest to {filepath}")


class ExperimentManifestBuilder:
    """
    Builder for creating experiment manifests.
    
    Provides fluent interface for configuring experiments.
    """
    
    def __init__(self):
        """Initialize builder with defaults."""
        self._scenario = ScenarioConfig(
            scenario_name="default",
            description="Default simulation"
        )
        
        self._graph = GraphConfig(
            graph_type="random",
            num_nodes=100,
            num_edges=300,
            edge_weight_mean=0.5,
            edge_weight_std=0.2
        )
        
        self._diffusion = DiffusionConfig(
            mccc_diffusion=0.01,
            fuel_diffusion=0.1,
            gas_diffusion=0.05,
            potential_diffusion=1.0,
            active_diffusion=1.0,
            settled_diffusion=0.0
        )
        
        self._drift = DriftConfig(
            routing_weight=0.3,
            replay_weight=0.3,
            semantic_weight=0.2,
            influence_weight=0.1,
            cluster_weight=0.1
        )
        
        self._resources = ResourceConfig(
            mccc_mean=0.001,
            fuel_mean=0.001,
            gas_mean=0.001
        )
        
        self._numerical = NumericalConfig(
            dt=0.1,
            adaptive_dt=True,
            max_dt=0.5,
            min_dt=0.01,
            cfl_safety_factor=0.8
        )
        
        self._num_timesteps = 100
        self._snapshot_interval = 10
        self._random_seed = 42
    
    def with_scenario(self, scenario_name: str, description: str,
                     **kwargs) -> 'ExperimentManifestBuilder':
        """Set scenario configuration."""
        self._scenario = ScenarioConfig(
            scenario_name=scenario_name,
            description=description,
            **kwargs
        )
        return self
    
    def with_graph(self, graph_type: str, num_nodes: int, num_edges: int,
                   edge_weight_mean: float = 0.5, edge_weight_std: float = 0.2,
                   **kwargs) -> 'ExperimentManifestBuilder':
        """Set graph configuration."""
        self._graph = GraphConfig(
            graph_type=graph_type,
            num_nodes=num_nodes,
            num_edges=num_edges,
            edge_weight_mean=edge_weight_mean,
            edge_weight_std=edge_weight_std,
            **kwargs
        )
        return self
    
    def with_diffusion(self, mccc: float, fuel: float, gas: float,
                      potential: float = 1.0, active: float = 1.0,
                      settled: float = 0.0) -> 'ExperimentManifestBuilder':
        """Set diffusion configuration."""
        self._diffusion = DiffusionConfig(
            mccc_diffusion=mccc,
            fuel_diffusion=fuel,
            gas_diffusion=gas,
            potential_diffusion=potential,
            active_diffusion=active,
            settled_diffusion=settled
        )
        return self
    
    def with_drift(self, routing: float, replay: float, semantic: float,
                  influence: float = 0.1, cluster: float = 0.1) -> 'ExperimentManifestBuilder':
        """Set drift configuration."""
        self._drift = DriftConfig(
            routing_weight=routing,
            replay_weight=replay,
            semantic_weight=semantic,
            influence_weight=influence,
            cluster_weight=cluster
        )
        return self
    
    def with_resources(self, mccc: float, fuel: float, gas: float) -> 'ExperimentManifestBuilder':
        """Set initial resource configuration."""
        self._resources = ResourceConfig(
            mccc_mean=mccc,
            fuel_mean=fuel,
            gas_mean=gas
        )
        return self
    
    def with_numerical(self, dt: float, adaptive_dt: bool = True,
                      max_dt: float = 0.5, min_dt: float = 0.01,
                      cfl_safety_factor: float = 0.8) -> 'ExperimentManifestBuilder':
        """Set numerical configuration."""
        self._numerical = NumericalConfig(
            dt=dt,
            adaptive_dt=adaptive_dt,
            max_dt=max_dt,
            min_dt=min_dt,
            cfl_safety_factor=cfl_safety_factor
        )
        return self
    
    def with_simulation(self, num_timesteps: int, snapshot_interval: int = 10,
                       random_seed: int = 42) -> 'ExperimentManifestBuilder':
        """Set simulation parameters."""
        self._num_timesteps = num_timesteps
        self._snapshot_interval = snapshot_interval
        self._random_seed = random_seed
        return self
    
    def build(self) -> ExperimentManifest:
        """Build experiment manifest."""
        experiment_id = f"{self._scenario.scenario_name}_{self._random_seed}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        return ExperimentManifest(
            experiment_id=experiment_id,
            timestamp=datetime.now(),
            scenario=self._scenario,
            graph=self._graph,
            diffusion=self._diffusion,
            drift=self._drift,
            resources=self._resources,
            numerical=self._numerical,
            num_timesteps=self._num_timesteps,
            snapshot_interval=self._snapshot_interval,
            random_seed=self._random_seed
        )


class ExperimentRegistry:
    """
    Registry for tracking and comparing experiments.
    
    Maintains a database of experiment manifests for analysis.
    """
    
    def __init__(self):
        """Initialize registry."""
        self.experiments: Dict[str, ExperimentManifest] = {}
    
    def register(self, manifest: ExperimentManifest) -> None:
        """Register experiment manifest."""
        self.experiments[manifest.experiment_id] = manifest
        logger.info(f"📋 Registered experiment: {manifest.experiment_id}")
    
    def get(self, experiment_id: str) -> Optional[ExperimentManifest]:
        """Get experiment by ID."""
        return self.experiments.get(experiment_id)
    
    def list_by_scenario(self, scenario_name: str) -> List[ExperimentManifest]:
        """List all experiments for a scenario."""
        return [m for m in self.experiments.values() if m.scenario.scenario_name == scenario_name]
    
    def compare(self, experiment_id_1: str, experiment_id_2: str) -> Dict[str, Any]:
        """Compare two experiments."""
        exp1 = self.get(experiment_id_1)
        exp2 = self.get(experiment_id_2)
        
        if not exp1 or not exp2:
            raise ValueError("One or both experiments not found")
        
        return {
            'experiment_1': exp1.to_dict(),
            'experiment_2': exp2.to_dict(),
            'config_diff': self._diff_configs(exp1, exp2),
            'hash_match': exp1.get_hash() == exp2.get_hash()
        }
    
    def _diff_configs(self, exp1: ExperimentManifest, exp2: ExperimentManifest) -> Dict[str, Any]:
        """Compute configuration differences."""
        diff = {}
        
        # Compare numerical parameters
        if exp1.numerical != exp2.numerical:
            diff['numerical'] = {
                'exp1': asdict(exp1.numerical),
                'exp2': asdict(exp2.numerical)
            }
        
        # Compare diffusion parameters
        if exp1.diffusion != exp2.diffusion:
            diff['diffusion'] = {
                'exp1': asdict(exp1.diffusion),
                'exp2': asdict(exp2.diffusion)
            }
        
        # Compare drift parameters
        if exp1.drift != exp2.drift:
            diff['drift'] = {
                'exp1': asdict(exp1.drift),
                'exp2': asdict(exp2.drift)
            }
        
        return diff
    
    def export_registry(self, filepath: str) -> None:
        """Export registry to JSON."""
        data = {
            'num_experiments': len(self.experiments),
            'experiments': [m.to_dict() for m in self.experiments.values()]
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"💾 Exported registry with {len(self.experiments)} experiments to {filepath}")


# Predefined experiment manifests for common scenarios
def create_viral_spike_manifest(seed: int = 42) -> ExperimentManifest:
    """Create manifest for viral spike scenario."""
    return (ExperimentManifestBuilder()
            .with_scenario("viral_spike", "High resonance/visibility, low stability")
            .with_graph("random", num_nodes=100, num_edges=300)
            .with_simulation(num_timesteps=200, random_seed=seed)
            .build())


def create_replay_niche_manifest(seed: int = 42) -> ExperimentManifest:
    """Create manifest for replay niche scenario."""
    return (ExperimentManifestBuilder()
            .with_scenario("replay_niche", "High replay persistence, low visibility")
            .with_graph("clustered", num_nodes=100, num_edges=300,
                       num_clusters=3, inter_cluster_prob=0.05)
            .with_simulation(num_timesteps=200, random_seed=seed)
            .build())


def create_bot_wave_manifest(seed: int = 42) -> ExperimentManifest:
    """Create manifest for bot wave scenario."""
    return (ExperimentManifestBuilder()
            .with_scenario("bot_wave", "High routing exposure, low coherence")
            .with_graph("scale_free", num_nodes=200, num_edges=600, exponent=2.5)
            .with_simulation(num_timesteps=200, random_seed=seed)
            .build())


def create_frozen_attractor_manifest(seed: int = 42) -> ExperimentManifest:
    """Create manifest for frozen attractor scenario."""
    return (ExperimentManifestBuilder()
            .with_scenario("frozen_attractor", "Large settled cluster")
            .with_graph("clustered", num_nodes=100, num_edges=300,
                       num_clusters=2, inter_cluster_prob=0.1)
            .with_simulation(num_timesteps=200, random_seed=seed)
            .build())


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🔬 Experiment Manifest System")
    print("=" * 60)
    
    # Create example manifests
    viral_manifest = create_viral_spike_manifest(seed=42)
    replay_manifest = create_replay_niche_manifest(seed=43)
    
    print(f"\nViral Spike ID: {viral_manifest.experiment_id}")
    print(f"Hash: {viral_manifest.get_hash()}")
    
    print(f"\nReplay Niche ID: {replay_manifest.experiment_id}")
    print(f"Hash: {replay_manifest.get_hash()}")
    
    # Register in registry
    registry = ExperimentRegistry()
    registry.register(viral_manifest)
    registry.register(replay_manifest)
    
    # Compare
    comparison = registry.compare(viral_manifest.experiment_id, replay_manifest.experiment_id)
    print(f"\nHash match: {comparison['hash_match']}")
    print(f"Config differences: {list(comparison['config_diff'].keys())}")
    
    # Export
    viral_manifest.save_json("viral_spike_manifest.json")
    registry.export_registry("experiment_registry.json")
    
    print("\n✅ Manifest system working correctly")
