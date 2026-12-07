"""
Scenario Runner

Phase B: Observation Layer

This system runs multiple simulation scenarios to collect comprehensive data
for emergent regime discovery and scientific analysis.

Purpose:
- Execute 10-20 diverse simulation scenarios
- Collect snapshots, metrics, events, and transitions
- Export data to CSV/JSON for analysis
- Generate comparative reports
- Identify emergent regime patterns
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import numpy as np
import pandas as pd
import logging
import json
from pathlib import Path

from musicchain.core.field_simulator import FieldSimulator, SimulationConfig
from musicchain.core.experiment_manifest import ExperimentManifest, ExperimentRegistry
from musicchain.core.field_observatory import (
    FieldObservatory, RegimePersistenceAnalysis, BasinGenealogy,
    EventDetector, BasinColoring
)

logger = logging.getLogger(__name__)


@dataclass
class ScenarioConfig:
    """Configuration for a simulation scenario."""
    name: str
    description: str
    config: SimulationConfig
    expected_regime: Optional[str] = None


class ScenarioRunner:
    """
    Runner for multiple simulation scenarios.
    
    Executes diverse scenarios to collect comprehensive data for
    emergent regime discovery and scientific analysis.
    """
    
    def __init__(self, output_dir: str = "scenario_results"):
        """Initialize scenario runner."""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.scenario_results: List[Dict] = []
        self.registry = ExperimentRegistry()
    
    def run_scenarios(self, scenarios: List[ScenarioConfig]) -> None:
        """
        Run all scenarios and collect data.
        
        Args:
            scenarios: List of scenario configurations
        """
        logger.info(f"🚀 Running {len(scenarios)} simulation scenarios")
        
        for i, scenario in enumerate(scenarios, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Scenario {i}/{len(scenarios)}: {scenario.name}")
            logger.info(f"{'='*60}")
            
            try:
                result = self._run_single_scenario(scenario)
                self.scenario_results.append(result)
                logger.info(f"✅ Scenario {scenario.name} completed")
            except Exception as e:
                logger.error(f"❌ Scenario {scenario.name} failed: {e}")
                self.scenario_results.append({
                    'name': scenario.name,
                    'status': 'failed',
                    'error': str(e)
                })
        
        # Generate summary report
        self._generate_summary_report()
        
        logger.info(f"\n🎉 All scenarios complete. Results saved to {self.output_dir}")
    
    def _run_single_scenario(self, scenario: ScenarioConfig) -> Dict:
        """Run a single scenario and collect all data."""
        # Create simulator
        simulator = FieldSimulator(scenario.config)
        
        # Initialize
        from musicchain.core.field_simulator import SyntheticGraphGenerator
        node_ids = list(range(scenario.config.num_nodes))
        edges = SyntheticGraphGenerator.generate_random_graph(
            scenario.config.num_nodes, scenario.config.num_edges,
            scenario.config.edge_weight_mean, scenario.config.edge_weight_std
        )
        
        simulator.initialize_topology(node_ids, edges)
        simulator.initialize_resources()
        simulator.initialize_drift_velocities()
        
        # Run simulation
        logger.info(f"Running simulation for {scenario.config.num_timesteps} timesteps")
        simulator.simulate()
        
        # Create experiment manifest
        manifest = ExperimentManifest(
            name=scenario.name,
            description=scenario.description,
            num_nodes=scenario.config.num_nodes,
            num_edges=scenario.config.num_edges,
            num_timesteps=scenario.config.num_timesteps,
            dt=scenario.config.dt,
            drift_routing_weight=scenario.config.drift_routing_weight,
            drift_replay_weight=scenario.config.drift_replay_weight,
            drift_semantic_weight=scenario.config.drift_semantic_weight,
            drift_influence_weight=scenario.config.drift_influence_weight,
            drift_cluster_weight=scenario.config.drift_cluster_weight,
            random_seed=scenario.config.random_seed
        )
        
        # Register manifest
        self.registry.register(manifest)
        
        # Collect observatory data
        observatory = FieldObservatory(simulator)
        
        # Regime persistence analysis
        persistence = RegimePersistenceAnalysis(simulator)
        regimes = persistence.analyze_regime_persistence()
        
        # Basin genealogy
        genealogy = BasinGenealogy(simulator)
        genealogy.track_attractor_evolution()
        
        # Event detection
        event_detector = EventDetector(simulator)
        events = event_detector.detect_all_events()
        
        # Export data
        scenario_dir = self.output_dir / scenario.name
        scenario_dir.mkdir(exist_ok=True)
        
        # Export snapshots
        csv_path = scenario_dir / "snapshots.csv"
        simulator.export_snapshots_to_csv(str(csv_path))
        
        # Export events
        events_path = scenario_dir / "events.json"
        event_detector.export_events(str(events_path))
        
        # Export manifest
        manifest_path = scenario_dir / "manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(manifest.to_dict(), f, indent=2)
        
        # Collect final metrics
        final_snapshot = simulator.snapshots[-1]
        
        return {
            'name': scenario.name,
            'status': 'success',
            'manifest': manifest.to_dict(),
            'final_metrics': {
                'total_projected': final_snapshot.total_projected,
                'total_active': final_snapshot.total_active,
                'total_settled': final_snapshot.total_settled,
                'dirichlet_energy': final_snapshot.dirichlet_energy,
                'entropy_pressure': final_snapshot.entropy_pressure,
                'num_attractors': final_snapshot.num_attractors,
                'largest_basin_size': final_snapshot.largest_basin_size
            },
            'regime_persistence': regimes,
            'genealogy_summary': genealogy.get_genealogy_summary(),
            'event_summary': event_detector.get_event_summary(),
            'expected_regime': scenario.expected_regime,
            'output_dir': str(scenario_dir)
        }
    
    def _generate_summary_report(self) -> None:
        """Generate summary report of all scenarios."""
        # Create summary DataFrame
        summary_data = []
        
        for result in self.scenario_results:
            if result['status'] == 'success':
                summary_data.append({
                    'name': result['name'],
                    'status': result['status'],
                    'total_projected': result['final_metrics']['total_projected'],
                    'total_active': result['final_metrics']['total_active'],
                    'total_settled': result['final_metrics']['total_settled'],
                    'dirichlet_energy': result['final_metrics']['dirichlet_energy'],
                    'entropy_pressure': result['final_metrics']['entropy_pressure'],
                    'num_attractors': result['final_metrics']['num_attractors'],
                    'num_regimes': len(result['regime_persistence']),
                    'num_events': result['event_summary']['total_events'],
                    'expected_regime': result['expected_regime']
                })
            else:
                summary_data.append({
                    'name': result['name'],
                    'status': result['status'],
                    'error': result.get('error', 'Unknown')
                })
        
        # Export summary CSV
        summary_df = pd.DataFrame(summary_data)
        summary_path = self.output_dir / "scenario_summary.csv"
        summary_df.to_csv(summary_path, index=False)
        
        # Export summary JSON
        summary_json_path = self.output_dir / "scenario_summary.json"
        with open(summary_json_path, 'w') as f:
            json.dump(self.scenario_results, f, indent=2)
        
        logger.info(f"📊 Summary report saved to {summary_path}")
        logger.info(f"📋 JSON summary saved to {summary_json_path}")


# Predefined scenarios
def create_default_scenarios() -> List[ScenarioConfig]:
    """Create default set of diverse scenarios."""
    scenarios = []
    
    # Scenario 1: Baseline
    scenarios.append(ScenarioConfig(
        name="baseline",
        description="Baseline scenario with default parameters",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            random_seed=42
        ),
        expected_regime="dynamic"
    ))
    
    # Scenario 2: High replay persistence
    scenarios.append(ScenarioConfig(
        name="high_replay",
        description="High replay persistence to observe sedimentation",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_replay_weight=0.8,
            random_seed=43
        ),
        expected_regime="sedimentary_lock"
    ))
    
    # Scenario 3: High drift routing
    scenarios.append(ScenarioConfig(
        name="high_routing",
        description="High drift routing to observe flow dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_routing_weight=0.8,
            random_seed=44
        ),
        expected_regime="drift_highway"
    ))
    
    # Scenario 4: High semantic drift
    scenarios.append(ScenarioConfig(
        name="high_semantic",
        description="High semantic drift to observe resonance",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_semantic_weight=0.8,
            random_seed=45
        ),
        expected_regime="resonance_bloom"
    ))
    
    # Scenario 5: High influence drift
    scenarios.append(ScenarioConfig(
        name="high_influence",
        description="High influence drift to observe cascade dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_influence_weight=0.8,
            random_seed=46
        ),
        expected_regime="cascade"
    ))
    
    # Scenario 6: High cluster drift
    scenarios.append(ScenarioConfig(
        name="high_cluster",
        description="High cluster drift to observe community dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_cluster_weight=0.8,
            random_seed=47
        ),
        expected_regime="community_lock"
    ))
    
    # Scenario 7: Low diffusion
    scenarios.append(ScenarioConfig(
        name="low_diffusion",
        description="Low diffusion to observe localization",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            diffusion_coefficient=0.01,
            random_seed=48
        ),
        expected_regime="localized"
    ))
    
    # Scenario 8: High diffusion
    scenarios.append(ScenarioConfig(
        name="high_diffusion",
        description="High diffusion to observe homogenization",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            diffusion_coefficient=0.5,
            random_seed=49
        ),
        expected_regime="homogenized"
    ))
    
    # Scenario 9: Sparse graph
    scenarios.append(ScenarioConfig(
        name="sparse_graph",
        description="Sparse graph to observe fragmentation",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=100,
            num_timesteps=500,
            dt=0.1,
            random_seed=50
        ),
        expected_regime="fragmented"
    ))
    
    # Scenario 10: Dense graph
    scenarios.append(ScenarioConfig(
        name="dense_graph",
        description="Dense graph to observe integration",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=500,
            num_timesteps=500,
            dt=0.1,
            random_seed=51
        ),
        expected_regime="integrated"
    ))
    
    # Scenario 11: Large network
    scenarios.append(ScenarioConfig(
        name="large_network",
        description="Large network to observe scaling behavior",
        config=SimulationConfig(
            num_nodes=200,
            num_edges=600,
            num_timesteps=500,
            dt=0.1,
            random_seed=52
        ),
        expected_regime="scale_free"
    ))
    
    # Scenario 12: Small network
    scenarios.append(ScenarioConfig(
        name="small_network",
        description="Small network to observe finite-size effects",
        config=SimulationConfig(
            num_nodes=50,
            num_edges=150,
            num_timesteps=500,
            dt=0.1,
            random_seed=53
        ),
        expected_regime="finite_size"
    ))
    
    # Scenario 13: Mixed drift
    scenarios.append(ScenarioConfig(
        name="mixed_drift",
        description="Balanced drift weights to observe complex dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.1,
            drift_routing_weight=0.5,
            drift_replay_weight=0.5,
            drift_semantic_weight=0.5,
            drift_influence_weight=0.5,
            drift_cluster_weight=0.5,
            random_seed=54
        ),
        expected_regime="complex"
    ))
    
    # Scenario 14: High reaction rate
    scenarios.append(ScenarioConfig(
        name="high_reaction",
        description="High reaction rate to observe rapid dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.05,
            reaction_rate=2.0,
            random_seed=55
        ),
        expected_regime="fast_dynamics"
    ))
    
    # Scenario 15: Low reaction rate
    scenarios.append(ScenarioConfig(
        name="low_reaction",
        description="Low reaction rate to observe slow dynamics",
        config=SimulationConfig(
            num_nodes=100,
            num_edges=300,
            num_timesteps=500,
            dt=0.2,
            reaction_rate=0.5,
            random_seed=56
        ),
        expected_regime="slow_dynamics"
    ))
    
    return scenarios


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🚀 Scenario Runner")
    print("=" * 60)
    print("Running multiple simulation scenarios for data collection")
    print("=" * 60)
    
    # Create and run scenarios
    runner = ScenarioRunner()
    scenarios = create_default_scenarios()
    runner.run_scenarios(scenarios)
