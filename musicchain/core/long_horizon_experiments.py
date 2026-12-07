"""
Long-Horizon Experiments

Phase B: Observation Layer

This system runs simulations over extended time horizons (10k+ timesteps)
to observe slow-emerging field behaviors that only manifest over long timescales.

Purpose:
- Observe late stabilization dynamics
- Detect delayed collapse phenomena
- Study slow sedimentation processes
- Identify asymptotic field behavior
- Discover long-term attractor evolution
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
class LongHorizonConfig:
    """Configuration for long-horizon experiments."""
    experiment_name: str
    description: str
    
    # Simulation parameters
    base_config: SimulationConfig
    num_timesteps: int = 10000  # Extended horizon
    snapshot_interval: int = 100  # Less frequent snapshots for long runs
    
    # Checkpointing
    checkpoint_interval: int = 1000  # Save progress periodically
    checkpoint_dir: str = "long_horizon_checkpoints"
    
    # Early stopping conditions
    early_stopping_enabled: bool = True
    convergence_threshold: float = 1e-6
    max_stagnation_steps: int = 500
    
    # Reproducibility
    random_seed: int = 42


@dataclass
class LongHorizonResult:
    """Result of long-horizon experiment."""
    experiment_name: str
    config: LongHorizonConfig
    
    # Timing
    start_time: datetime
    end_time: datetime
    total_duration_seconds: float
    
    # Simulation metrics
    timesteps_completed: int
    early_stopped: bool
    early_stop_reason: Optional[str]
    
    # Final state
    final_projected: float
    final_active: float
    final_settled: float
    final_energy: float
    final_entropy: float
    final_attractors: int
    
    # Long-term trends
    asymptotic_regime: str
    convergence_rate: float
    sedimentation_rate: float
    
    # Checkpoint data
    checkpoints: List[Dict]
    
    def to_dict(self) -> Dict:
        return {
            'experiment_name': self.experiment_name,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'total_duration_seconds': self.total_duration_seconds,
            'timesteps_completed': self.timesteps_completed,
            'early_stopped': self.early_stopped,
            'early_stop_reason': self.early_stop_reason,
            'final_projected': self.final_projected,
            'final_active': self.final_active,
            'final_settled': self.final_settled,
            'final_energy': self.final_energy,
            'final_entropy': self.final_entropy,
            'final_attractors': self.final_attractors,
            'asymptotic_regime': self.asymptotic_regime,
            'convergence_rate': self.convergence_rate,
            'sedimentation_rate': self.sedimentation_rate,
            'num_checkpoints': len(self.checkpoints)
        }


class LongHorizonRunner:
    """
    Runner for long-horizon field experiments.
    
    Manages extended simulations with checkpointing, early stopping,
    and progress monitoring for observing slow-emerging behaviors.
    """
    
    def __init__(self, config: LongHorizonConfig):
        """Initialize long-horizon runner."""
        self.config = config
        self.simulator: Optional[FieldSimulator] = None
        self.checkpoints: List[Dict] = []
    
    def run_experiment(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> LongHorizonResult:
        """
        Run long-horizon experiment.
        
        Args:
            progress_callback: Optional callback (current_timestep, total_timesteps)
        
        Returns:
            LongHorizonResult with experiment outcomes
        """
        import os
        import time
        from pathlib import Path
        
        logger.info(f"🚀 Starting long-horizon experiment: {self.config.experiment_name}")
        logger.info(f"Target timesteps: {self.config.num_timesteps}")
        
        # Create checkpoint directory
        Path(self.config.checkpoint_dir).mkdir(parents=True, exist_ok=True)
        
        # Create simulator with extended config
        extended_config = SimulationConfig(
            num_nodes=self.config.base_config.num_nodes,
            num_edges=self.config.base_config.num_edges,
            num_timesteps=self.config.num_timesteps,
            dt=self.config.base_config.dt,
            random_seed=self.config.random_seed,
            edge_weight_mean=self.config.base_config.edge_weight_mean,
            edge_weight_std=self.config.base_config.edge_weight_std,
            initial_mccc_mean=self.config.base_config.initial_mccc_mean,
            initial_fuel_mean=self.config.base_config.initial_fuel_mean,
            initial_gas_mean=self.config.base_config.initial_gas_mean,
            drift_routing_weight=self.config.base_config.drift_routing_weight,
            drift_replay_weight=self.config.base_config.drift_replay_weight,
            drift_semantic_weight=self.config.base_config.drift_semantic_weight,
            drift_influence_weight=self.config.base_config.drift_influence_weight,
            drift_cluster_weight=self.config.base_config.drift_cluster_weight,
            snapshot_interval=self.config.snapshot_interval,
            adaptive_dt=self.config.base_config.adaptive_dt,
            max_dt=self.config.base_config.max_dt,
            min_dt=self.config.base_config.min_dt,
            cfl_safety_factor=self.config.base_config.cfl_safety_factor
        )
        
        self.simulator = FieldSimulator(extended_config)
        
        # Initialize
        from musicchain.core.field_simulator import SyntheticGraphGenerator
        node_ids = list(range(extended_config.num_nodes))
        edges = SyntheticGraphGenerator.generate_random_graph(
            extended_config.num_nodes, extended_config.num_edges,
            extended_config.edge_weight_mean, extended_config.edge_weight_std
        )
        
        self.simulator.initialize_topology(node_ids, edges)
        self.simulator.initialize_resources()
        self.simulator.initialize_drift_velocities()
        
        # Run simulation with monitoring
        start_time = datetime.now()
        early_stopped = False
        early_stop_reason = None
        stagnation_counter = 0
        prev_energy = 0.0
        
        for timestep in range(self.config.num_timesteps):
            # Run single step
            self.simulator.simulate_step()
            
            # Checkpoint periodically
            if timestep % self.config.checkpoint_interval == 0:
                checkpoint = self._create_checkpoint(timestep)
                self.checkpoints.append(checkpoint)
                logger.info(f"📍 Checkpoint at t={timestep}")
            
            # Progress callback
            if progress_callback:
                progress_callback(timestep, self.config.num_timesteps)
            
            # Early stopping check
            if self.config.early_stopping_enabled:
                current_snapshot = self.simulator.snapshots[-1]
                current_energy = current_snapshot.dirichlet_energy
                
                # Check convergence
                energy_change = abs(current_energy - prev_energy)
                if energy_change < self.config.convergence_threshold:
                    stagnation_counter += 1
                else:
                    stagnation_counter = 0
                
                prev_energy = current_energy
                
                # Early stop if converged
                if stagnation_counter >= self.config.max_stagnation_steps:
                    early_stopped = True
                    early_stop_reason = "convergence"
                    logger.info(f"⏹️ Early stop at t={timestep}: converged")
                    break
        
        end_time = datetime.now()
        total_duration = (end_time - start_time).total_seconds()
        
        # Get final state
        final_snapshot = self.simulator.snapshots[-1]
        
        # Analyze long-term trends
        asymptotic_regime = self._classify_asymptotic_regime(final_snapshot)
        convergence_rate = self._compute_convergence_rate()
        sedimentation_rate = self._compute_sedimentation_rate()
        
        # Create result
        result = LongHorizonResult(
            experiment_name=self.config.experiment_name,
            config=self.config,
            start_time=start_time,
            end_time=end_time,
            total_duration_seconds=total_duration,
            timesteps_completed=self.simulator.current_timestep,
            early_stopped=early_stopped,
            early_stop_reason=early_stop_reason,
            final_projected=final_snapshot.total_projected,
            final_active=final_snapshot.total_active,
            final_settled=final_snapshot.total_settled,
            final_energy=final_snapshot.dirichlet_energy,
            final_entropy=final_snapshot.entropy_pressure,
            final_attractors=final_snapshot.num_attractors,
            asymptotic_regime=asymptotic_regime,
            convergence_rate=convergence_rate,
            sedimentation_rate=sedimentation_rate,
            checkpoints=self.checkpoints
        )
        
        logger.info(f"✅ Long-horizon experiment complete: {result.timesteps_completed} timesteps")
        logger.info(f"   Duration: {total_duration:.2f}s")
        logger.info(f"   Asymptotic regime: {asymptotic_regime}")
        
        return result
    
    def _create_checkpoint(self, timestep: int) -> Dict:
        """Create checkpoint data."""
        snapshot = self.simulator.snapshots[-1]
        
        return {
            'timestep': timestep,
            'total_projected': snapshot.total_projected,
            'total_active': snapshot.total_active,
            'total_settled': snapshot.total_settled,
            'dirichlet_energy': snapshot.dirichlet_energy,
            'entropy_pressure': snapshot.entropy_pressure,
            'num_attractors': snapshot.num_attractors
        }
    
    def _classify_asymptotic_regime(self, snapshot) -> str:
        """Classify asymptotic regime based on final state."""
        if snapshot.total_settled > 0.8 * (snapshot.total_projected + snapshot.total_active):
            return 'sedimentary_lock'
        elif snapshot.total_active < 1e-6:
            return 'thermodynamic_desert'
        elif snapshot.num_attractors == 1:
            return 'single_attractor'
        elif snapshot.num_attractors > 5:
            return 'multi_attractor'
        elif snapshot.dirichlet_energy < 1e-6:
            return 'equilibrium'
        else:
            return 'dynamic'
    
    def _compute_convergence_rate(self) -> float:
        """Compute convergence rate from checkpoints."""
        if len(self.checkpoints) < 2:
            return 0.0
        
        # Use energy as convergence metric
        energies = [c['dirichlet_energy'] for c in self.checkpoints]
        
        # Compute exponential decay rate
        if len(energies) > 1:
            log_energies = np.log(np.array(energies) + 1e-10)
            rate = -np.polyfit(range(len(log_energies)), log_energies, 1)[0]
            return max(0.0, rate)
        
        return 0.0
    
    def _compute_sedimentation_rate(self) -> float:
        """Compute sedimentation rate from checkpoints."""
        if len(self.checkpoints) < 2:
            return 0.0
        
        # Use settled fraction as sedimentation metric
        settled_fractions = []
        for c in self.checkpoints:
            total = c['total_projected'] + c['total_active'] + c['total_settled']
            if total > 0:
                settled_fractions.append(c['total_settled'] / total)
        
        if len(settled_fractions) > 1:
            # Linear fit to get rate
            rate = np.polyfit(range(len(settled_fractions)), settled_fractions, 1)[0]
            return rate
        
        return 0.0
    
    def export_result(self, result: LongHorizonResult, filepath: str) -> None:
        """Export result to JSON."""
        import json
        
        with open(filepath, 'w') as f:
            json.dump(result.to_dict(), f, indent=2)
        
        logger.info(f"📊 Long-horizon result exported to {filepath}")


# Predefined long-horizon experiment configurations
def create_baseline_long_horizon() -> LongHorizonConfig:
    """Create baseline long-horizon experiment."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=10000,
        dt=0.1,
        random_seed=42
    )
    
    return LongHorizonConfig(
        experiment_name="baseline_long_horizon",
        description="Baseline long-horizon experiment to observe asymptotic behavior",
        base_config=base_config,
        num_timesteps=10000,
        snapshot_interval=100,
        checkpoint_interval=1000,
        random_seed=42
    )


def create_high_replay_long_horizon() -> LongHorizonConfig:
    """Create high replay persistence long-horizon experiment."""
    base_config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=10000,
        dt=0.1,
        drift_replay_weight=0.8,
        random_seed=42
    )
    
    return LongHorizonConfig(
        experiment_name="high_replay_long_horizon",
        description="High replay persistence to observe sedimentation dynamics",
        base_config=base_config,
        num_timesteps=10000,
        snapshot_interval=100,
        checkpoint_interval=1000,
        random_seed=42
    )


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🚀 Long-Horizon Experiments")
    print("=" * 60)
    print("Extended simulation runs for slow-emerging field behavior")
    print("=" * 60)
