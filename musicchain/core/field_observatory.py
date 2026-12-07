"""
Field Observatory - Scientific Visualization System

Phase B: Observation Layer

This system provides scientific visualization for observing emergent field behavior.
Focus on understanding natural dynamics rather than building features.

Visualization Components:
- Timeline Dashboard: Time series of global field metrics
- Graph Animation: Dynamic visualization of field topology
- Basin Mapping: Attractor regions and flow corridors
- Stability Phase Diagram: Parameter space analysis

Purpose:
- Visual recognition of emergent regimes
- Intuitive understanding of field dynamics
- Documentation of anomalous behavior
- Scientific observation before interpretation
"""

from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.gridspec import GridSpec
import logging

from musicchain.core.field_simulator import FieldSnapshot, FieldSimulator

logger = logging.getLogger(__name__)


@dataclass
class EmergentRegime:
    """
    Classification of emergent field behavior.
    
    Taxonomy of observed regimes:
    - Collapse Basin: Local energy falls to 0
    - Drift Highway: Permanent directed flow
    - Sedimentary Lock: Settled binds everything
    - Metastable Replay Loop: Replay stabilizes small clusters
    - Thermodynamic Desert: No activation
    - Viral Flash: Short energy peak with rapid decay
    - Resonance Bloom: Slow collective amplification
    - Turbulent Gas Front: Chaotic drift propagation
    """
    name: str
    description: str
    characteristics: List[str]
    confidence: float
    first_observed: datetime
    
    def to_dict(self) -> Dict:
        return {
            'name': self.name,
            'description': self.description,
            'characteristics': self.characteristics,
            'confidence': self.confidence,
            'first_observed': self.first_observed.isoformat()
        }


@dataclass
class CriticalTransition:
    """
    Detection of critical phase transitions in field dynamics.
    
    Critical transitions are sudden, often irreversible changes in system behavior.
    These can indicate:
    - Phase transitions (cultural lock-ins, network collapse)
    - Emergent centralization
    - Stability regime shifts
    """
    transition_type: str  # 'entropy_collapse', 'attractor_explosion', 'settlement_runaway', 'drift_synchronization'
    timestep: int
    before_value: float
    after_value: float
    magnitude: float
    timestamp: datetime
    
    def to_dict(self) -> Dict:
        return {
            'transition_type': self.transition_type,
            'timestep': self.timestep,
            'before_value': self.before_value,
            'after_value': self.after_value,
            'magnitude': self.magnitude,
            'timestamp': self.timestamp.isoformat()
        }


class TimelineDashboard:
    """
    Timeline Dashboard for time series visualization.
    
    Plots global field metrics over time to identify emergent regimes.
    """
    
    def __init__(self, snapshots: List[FieldSnapshot]):
        """Initialize dashboard with snapshot data."""
        self.snapshots = snapshots
        self.df = self._snapshots_to_dataframe()
    
    def _snapshots_to_dataframe(self) -> pd.DataFrame:
        """Convert snapshots to pandas DataFrame for analysis."""
        data = []
        
        for snapshot in self.snapshots:
            row = {
                'timestep': snapshot.timestep,
                'timestamp': snapshot.timestamp,
                'total_projected': snapshot.total_projected,
                'total_active': snapshot.total_active,
                'total_settled': snapshot.total_settled,
                'total_dissipated': snapshot.total_dissipated,
                'dirichlet_energy': snapshot.dirichlet_energy,
                'mean_laplacian': snapshot.mean_laplacian,
                'max_gradient': snapshot.max_gradient,
                'entropy_pressure': snapshot.entropy_pressure,
                'total_diffusion_flux': snapshot.total_diffusion_flux,
                'total_drift_flux': snapshot.total_drift_flux,
                'settlement_efficiency': snapshot.settlement_efficiency,
                'num_attractors': snapshot.num_attractors,
                'largest_basin_size': snapshot.largest_basin_size,
                'cluster_fragmentation': snapshot.cluster_fragmentation
            }
            data.append(row)
        
        return pd.DataFrame(data)
    
    def plot_global_totals(self, save_path: Optional[str] = None) -> None:
        """
        Plot global resource totals over time.
        
        Shows: projected, active, settled, dissipated
        """
        fig, ax = plt.subplots(figsize=(12, 6))
        
        ax.plot(self.df['timestep'], self.df['total_projected'], 
                label='Projected', color='blue', alpha=0.7)
        ax.plot(self.df['timestep'], self.df['total_active'], 
                label='Active', color='green', alpha=0.7)
        ax.plot(self.df['timestep'], self.df['total_settled'], 
                label='Settled', color='red', alpha=0.7)
        ax.plot(self.df['timestep'], self.df['total_dissipated'], 
                label='Dissipated', color='gray', alpha=0.5, linestyle='--')
        
        ax.set_xlabel('Timestep')
        ax.set_ylabel('Resource Total')
        ax.set_title('Global Resource Totals Over Time')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Saved global totals plot to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_energetics(self, save_path: Optional[str] = None) -> None:
        """
        Plot energetic metrics over time.
        
        Shows: Dirichlet energy, entropy pressure, mean Laplacian
        """
        fig, axes = plt.subplots(3, 1, figsize=(12, 10))
        
        # Dirichlet energy
        axes[0].plot(self.df['timestep'], self.df['dirichlet_energy'], 
                     color='purple', alpha=0.7)
        axes[0].set_ylabel('Dirichlet Energy')
        axes[0].set_title('Field Energetics Over Time')
        axes[0].grid(True, alpha=0.3)
        
        # Entropy pressure
        axes[1].plot(self.df['timestep'], self.df['entropy_pressure'], 
                     color='orange', alpha=0.7)
        axes[1].set_ylabel('Entropy Pressure')
        axes[1].grid(True, alpha=0.3)
        
        # Mean Laplacian
        axes[2].plot(self.df['timestep'], self.df['mean_laplacian'], 
                     color='brown', alpha=0.7)
        axes[2].set_ylabel('Mean Laplacian')
        axes[2].set_xlabel('Timestep')
        axes[2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Saved energetics plot to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_dynamics(self, save_path: Optional[str] = None) -> None:
        """
        Plot dynamic flux metrics over time.
        
        Shows: diffusion flux, drift flux, settlement efficiency
        """
        fig, axes = plt.subplots(3, 1, figsize=(12, 10))
        
        # Diffusion flux
        axes[0].plot(self.df['timestep'], self.df['total_diffusion_flux'], 
                     color='cyan', alpha=0.7)
        axes[0].set_ylabel('Diffusion Flux')
        axes[0].set_title('Field Dynamics Over Time')
        axes[0].grid(True, alpha=0.3)
        
        # Drift flux
        axes[1].plot(self.df['timestep'], self.df['total_drift_flux'], 
                     color='magenta', alpha=0.7)
        axes[1].set_ylabel('Drift Flux')
        axes[1].grid(True, alpha=0.3)
        
        # Settlement efficiency
        axes[2].plot(self.df['timestep'], self.df['settlement_efficiency'], 
                     color='red', alpha=0.7)
        axes[2].set_ylabel('Settlement Efficiency')
        axes[2].set_xlabel('Timestep')
        axes[2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Saved dynamics plot to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_topology(self, save_path: Optional[str] = None) -> None:
        """
        Plot topology metrics over time.
        
        Shows: attractor count, basin size, cluster fragmentation
        """
        fig, axes = plt.subplots(3, 1, figsize=(12, 10))
        
        # Attractor count
        axes[0].plot(self.df['timestep'], self.df['num_attractors'], 
                     color='darkblue', alpha=0.7)
        axes[0].set_ylabel('Attractor Count')
        axes[0].set_title('Topology Evolution Over Time')
        axes[0].grid(True, alpha=0.3)
        
        # Basin size
        axes[1].plot(self.df['timestep'], self.df['largest_basin_size'], 
                     color='darkgreen', alpha=0.7)
        axes[1].set_ylabel('Largest Basin Size')
        axes[1].grid(True, alpha=0.3)
        
        # Cluster fragmentation
        axes[2].plot(self.df['timestep'], self.df['cluster_fragmentation'], 
                     color='darkred', alpha=0.7)
        axes[2].set_ylabel('Cluster Fragmentation')
        axes[2].set_xlabel('Timestep')
        axes[2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Saved topology plot to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_comprehensive_dashboard(self, save_path: Optional[str] = None) -> None:
        """
        Plot comprehensive dashboard with all metrics.
        
        Multi-panel view for complete field observation.
        """
        fig = plt.figure(figsize=(16, 12))
        gs = GridSpec(3, 3, figure=fig)
        
        # Global totals
        ax1 = fig.add_subplot(gs[0, :])
        ax1.plot(self.df['timestep'], self.df['total_projected'], 
                label='Projected', color='blue', alpha=0.7)
        ax1.plot(self.df['timestep'], self.df['total_active'], 
                label='Active', color='green', alpha=0.7)
        ax1.plot(self.df['timestep'], self.df['total_settled'], 
                label='Settled', color='red', alpha=0.7)
        ax1.set_ylabel('Resources')
        ax1.set_title('Global Resource Totals')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Energetics
        ax2 = fig.add_subplot(gs[1, 0])
        ax2.plot(self.df['timestep'], self.df['dirichlet_energy'], 
                color='purple', alpha=0.7)
        ax2.set_ylabel('Dirichlet Energy')
        ax2.set_title('Energetics')
        ax2.grid(True, alpha=0.3)
        
        ax3 = fig.add_subplot(gs[1, 1])
        ax3.plot(self.df['timestep'], self.df['entropy_pressure'], 
                color='orange', alpha=0.7)
        ax3.set_ylabel('Entropy Pressure')
        ax3.set_title('Entropy')
        ax3.grid(True, alpha=0.3)
        
        ax4 = fig.add_subplot(gs[1, 2])
        ax4.plot(self.df['timestep'], self.df['mean_laplacian'], 
                color='brown', alpha=0.7)
        ax4.set_ylabel('Mean Laplacian')
        ax4.set_title('Laplacian')
        ax4.grid(True, alpha=0.3)
        
        # Dynamics
        ax5 = fig.add_subplot(gs[2, 0])
        ax5.plot(self.df['timestep'], self.df['total_diffusion_flux'], 
                color='cyan', alpha=0.7)
        ax5.set_ylabel('Diffusion Flux')
        ax5.set_xlabel('Timestep')
        ax5.set_title('Diffusion')
        ax5.grid(True, alpha=0.3)
        
        ax6 = fig.add_subplot(gs[2, 1])
        ax6.plot(self.df['timestep'], self.df['total_drift_flux'], 
                color='magenta', alpha=0.7)
        ax6.set_ylabel('Drift Flux')
        ax6.set_xlabel('Timestep')
        ax6.set_title('Drift')
        ax6.grid(True, alpha=0.3)
        
        # Topology
        ax7 = fig.add_subplot(gs[2, 2])
        ax7.plot(self.df['timestep'], self.df['num_attractors'], 
                color='darkblue', alpha=0.7)
        ax7.set_ylabel('Attractor Count')
        ax7.set_xlabel('Timestep')
        ax7.set_title('Topology')
        ax7.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Saved comprehensive dashboard to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def detect_regimes(self) -> List[EmergentRegime]:
        """
        Detect emergent regimes from time series data.
        
        Analyzes patterns to classify field behavior.
        """
        regimes = []
        
        # Detect Collapse Basin
        if self.df['total_projected'].iloc[-1] < 1e-6:
            regimes.append(EmergentRegime(
                name="Collapse Basin",
                description="Local energy falls to 0",
                characteristics=["projected → 0", "no activation"],
                confidence=0.9,
                first_observed=datetime.now()
            ))
        
        # Detect Sedimentary Lock
        if self.df['total_settled'].iloc[-1] > 0.8 * self.df['total_projected'].iloc[-1]:
            regimes.append(EmergentRegime(
                name="Sedimentary Lock",
                description="Settled binds everything",
                characteristics=["settled >> projected", "low mobility"],
                confidence=0.8,
                first_observed=datetime.now()
            ))
        
        # Detect Thermodynamic Desert
        if self.df['total_active'].iloc[-1] < 1e-6:
            regimes.append(EmergentRegime(
                name="Thermodynamic Desert",
                description="No activation",
                characteristics=["active → 0", "no dynamics"],
                confidence=0.9,
                first_observed=datetime.now()
            ))
        
        # Detect Viral Flash
        projected_peak = self.df['total_projected'].max()
        projected_final = self.df['total_projected'].iloc[-1]
        if projected_peak > 10 * projected_final and projected_peak > 1e-6:
            regimes.append(EmergentRegime(
                name="Viral Flash",
                description="Short energy peak with rapid decay",
                characteristics=["high peak", "rapid decay"],
                confidence=0.7,
                first_observed=datetime.now()
            ))
        
        # Detect Resonance Bloom
        if len(self.df) > 10:
            projected_growth = (self.df['total_projected'].iloc[-1] - 
                              self.df['total_projected'].iloc[0])
            if projected_growth > 0 and self.df['dirichlet_energy'].mean() > 0.001:
                regimes.append(EmergentRegime(
                    name="Resonance Bloom",
                    description="Slow collective amplification",
                    characteristics=["steady growth", "high energy"],
                    confidence=0.6,
                    first_observed=datetime.now()
                ))
        
        return regimes
    
    def detect_critical_transitions(self, threshold: float = 3.0) -> List[CriticalTransition]:
        """
        Detect critical phase transitions in field dynamics.
        
        Uses statistical change point detection to identify sudden regime shifts.
        Threshold: Number of standard deviations for significant change.
        
        Detects:
        - Entropy collapse: Sudden drop in entropy pressure
        - Attractor explosion: Sudden increase in attractor count
        - Settlement runaway: Sudden increase in settlement rate
        - Drift synchronization: Sudden alignment of drift fluxes
        """
        transitions = []
        
        # Entropy collapse detection
        entropy_values = self.df['entropy_pressure'].values
        entropy_mean = np.mean(entropy_values)
        entropy_std = np.std(entropy_values)
        
        for i in range(1, len(entropy_values)):
            change = abs(entropy_values[i] - entropy_values[i-1])
            if change > threshold * entropy_std and entropy_values[i] < entropy_values[i-1]:
                transitions.append(CriticalTransition(
                    transition_type='entropy_collapse',
                    timestep=self.df['timestep'].iloc[i],
                    before_value=entropy_values[i-1],
                    after_value=entropy_values[i],
                    magnitude=change,
                    timestamp=self.df['timestamp'].iloc[i]
                ))
        
        # Attractor explosion detection
        attractor_values = self.df['num_attractors'].values
        attractor_mean = np.mean(attractor_values)
        attractor_std = np.std(attractor_values)
        
        for i in range(1, len(attractor_values)):
            change = attractor_values[i] - attractor_values[i-1]
            if change > threshold * attractor_std:
                transitions.append(CriticalTransition(
                    transition_type='attractor_explosion',
                    timestep=self.df['timestep'].iloc[i],
                    before_value=attractor_values[i-1],
                    after_value=attractor_values[i],
                    magnitude=change,
                    timestamp=self.df['timestamp'].iloc[i]
                ))
        
        # Settlement runaway detection
        settlement_values = self.df['total_settled'].values
        settlement_rate = np.diff(settlement_values)
        rate_mean = np.mean(settlement_rate)
        rate_std = np.std(settlement_rate)
        
        for i in range(len(settlement_rate)):
            if settlement_rate[i] > threshold * rate_std:
                transitions.append(CriticalTransition(
                    transition_type='settlement_runaway',
                    timestep=self.df['timestep'].iloc[i+1],
                    before_value=settlement_values[i],
                    after_value=settlement_values[i+1],
                    magnitude=settlement_rate[i],
                    timestamp=self.df['timestamp'].iloc[i+1]
                ))
        
        # Drift synchronization detection (sudden alignment)
        drift_values = self.df['total_drift_flux'].values
        drift_mean = np.mean(drift_values)
        drift_std = np.std(drift_values)
        
        for i in range(1, len(drift_values)):
            change = abs(drift_values[i] - drift_values[i-1])
            if change > threshold * drift_std and drift_values[i] > drift_mean:
                transitions.append(CriticalTransition(
                    transition_type='drift_synchronization',
                    timestep=self.df['timestep'].iloc[i],
                    before_value=drift_values[i-1],
                    after_value=drift_values[i],
                    magnitude=change,
                    timestamp=self.df['timestamp'].iloc[i]
                ))
        
        # Sort by timestep
        transitions.sort(key=lambda t: t.timestep)
        
        return transitions


class FieldObservatory:
    """
    Main observatory for field visualization and analysis.
    
    Coordinates all visualization components for comprehensive observation.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize observatory with simulator."""
        self.simulator = simulator
        self.timeline = TimelineDashboard(simulator.snapshots)
        self.regimes: List[EmergentRegime] = []
        self.transitions: List[CriticalTransition] = []
    
    def generate_all_plots(self, output_dir: str = "observatory_output") -> None:
        """
        Generate all visualization plots.
        
        Args:
            output_dir: Directory to save plots
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        logger.info(f"🔭 Generating observatory plots in {output_dir}")
        
        # Generate individual plots
        self.timeline.plot_global_totals(
            save_path=f"{output_dir}/global_totals.png"
        )
        self.timeline.plot_energetics(
            save_path=f"{output_dir}/energetics.png"
        )
        self.timeline.plot_dynamics(
            save_path=f"{output_dir}/dynamics.png"
        )
        self.timeline.plot_topology(
            save_path=f"{output_dir}/topology.png"
        )
        self.timeline.plot_comprehensive_dashboard(
            save_path=f"{output_dir}/comprehensive_dashboard.png"
        )
        
        # Detect regimes
        self.regimes = self.timeline.detect_regimes()
        
        # Detect critical transitions
        self.transitions = self.timeline.detect_critical_transitions()
        
        # Export regime report
        self._export_regime_report(f"{output_dir}/regime_report.json")
        
        # Export transition report
        self._export_transition_report(f"{output_dir}/transition_report.json")
        
        logger.info(f"✅ Observatory plots generated in {output_dir}")
    
    def _export_regime_report(self, filepath: str) -> None:
        """Export regime detection report."""
        import json
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'num_regimes_detected': len(self.regimes),
            'regimes': [r.to_dict() for r in self.regimes]
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📋 Regime report exported to {filepath}")
    
    def _export_transition_report(self, filepath: str) -> None:
        """Export critical transition report."""
        import json
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'num_transitions_detected': len(self.transitions),
            'transitions': [t.to_dict() for t in self.transitions]
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📋 Transition report exported to {filepath}")
    
    def print_summary(self) -> None:
        """Print observatory summary."""
        print("\n" + "=" * 60)
        print("🔭 Field Observatory Summary")
        print("=" * 60)
        
        print(f"\nSnapshots: {len(self.simulator.snapshots)}")
        print(f"Timesteps: {self.simulator.current_timestep}")
        
        if self.regimes:
            print(f"\nDetected Regimes: {len(self.regimes)}")
            for regime in self.regimes:
                print(f"  - {regime.name} (confidence: {regime.confidence:.2f})")
        else:
            print("\nNo regimes detected")
        
        if self.transitions:
            print(f"\nCritical Transitions: {len(self.transitions)}")
            for transition in self.transitions:
                print(f"  - {transition.transition_type} at t={transition.timestep} "
                      f"(magnitude: {transition.magnitude:.4f})")
        else:
            print("\nNo critical transitions detected")
        
        print("=" * 60)


class AnimatedFieldPlayback:
    """
    Animated field playback for dynamic graph visualization.
    
    Visualizes field evolution over time with:
    - Node size = resource magnitude
    - Node color = dominant phase
    - Edge brightness = flux magnitude
    - Drift arrows = flow direction
    
    This is likely the biggest insight gain for understanding emergent behavior.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize animated playback with simulator."""
        self.simulator = simulator
        self.snapshots = simulator.snapshots
        
    def create_animation(self, output_path: str = "field_animation.mp4",
                       fps: int = 10) -> None:
        """
        Create animated field playback.
        
        Args:
            output_path: Path to save animation
            fps: Frames per second
        """
        import networkx as nx
        import matplotlib.pyplot as plt
        import matplotlib.animation as animation
        
        logger.info(f"🎬 Creating field animation with {len(self.snapshots)} frames")
        
        # Create graph layout (fixed for consistency)
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        # Setup figure
        fig, ax = plt.subplots(figsize=(12, 8))
        
        def update(frame):
            ax.clear()
            
            snapshot = self.snapshots[frame]
            
            # Update node colors based on dominant phase
            node_colors = self._get_node_colors(snapshot)
            
            # Update node sizes based on resource magnitude
            node_sizes = self._get_node_sizes(snapshot)
            
            # Update edge colors based on flux
            edge_colors = self._get_edge_colors(snapshot)
            
            # Draw graph
            nx.draw(G, pos, ax=ax,
                   node_color=node_colors,
                   node_size=node_sizes,
                   edge_color=edge_colors,
                   width=2,
                   with_labels=False,
                   cmap='viridis')
            
            ax.set_title(f"Field Evolution - Timestep {snapshot.timestep}")
            ax.set_xlabel(f"Projected: {snapshot.total_projected:.4f} | "
                        f"Active: {snapshot.total_active:.4f} | "
                        f"Settled: {snapshot.total_settled:.4f}")
            ax.set_ylabel(f"Attractors: {snapshot.num_attractors} | "
                        f"Energy: {snapshot.dirichlet_energy:.4f}")
        
        # Create animation
        anim = animation.FuncAnimation(fig, update, frames=len(self.snapshots),
                                       interval=1000/fps, repeat=False)
        
        # Save animation
        anim.save(output_path, writer='ffmpeg', fps=fps)
        logger.info(f"🎬 Animation saved to {output_path}")
        
        plt.close()
    
    def _build_networkx_graph(self):
        """Build NetworkX graph from simulator topology."""
        import networkx as nx
        
        G = nx.Graph()
        
        # Add nodes
        for node_id in self.simulator.topology.nodes:
            G.add_node(node_id)
        
        # Add edges
        for (source, target), edge in self.simulator.topology.edges.items():
            G.add_edge(source, target, weight=edge.weight)
        
        return G
    
    def _get_node_colors(self, snapshot: FieldSnapshot) -> List:
        """Get node colors based on dominant phase."""
        colors = []
        
        for node_id in self.simulator.topology.nodes:
            projected = self.simulator.topology.get_node_resource(node_id, 'fuel', 'potential')
            active = self.simulator.topology.get_node_resource(node_id, 'fuel', 'active')
            settled = self.simulator.topology.get_node_resource(node_id, 'fuel', 'settled')
            
            # Determine dominant phase
            if settled > active and settled > projected:
                colors.append(0.8)  # Red for settled
            elif active > projected:
                colors.append(0.5)  # Green for active
            else:
                colors.append(0.2)  # Blue for projected
        
        return colors
    
    def _get_node_sizes(self, snapshot: FieldSnapshot) -> List:
        """Get node sizes based on resource magnitude."""
        sizes = []
        
        for node_id in self.simulator.topology.nodes:
            projected = self.simulator.topology.get_node_resource(node_id, 'fuel', 'potential')
            active = self.simulator.topology.get_node_resource(node_id, 'fuel', 'active')
            settled = self.simulator.topology.get_node_resource(node_id, 'fuel', 'settled')
            
            total = projected + active + settled
            sizes.append(max(100, total * 10000))
        
        return sizes
    
    def _get_edge_colors(self, snapshot: FieldSnapshot) -> List:
        """Get edge colors based on flux magnitude."""
        colors = []
        
        for (source, target) in self.simulator.topology.edges.keys():
            # Simplified: use edge weight as proxy for flux
            edge = self.simulator.topology.edges[(source, target)]
            colors.append(edge.weight)
        
        return colors


class FluxVectorVisualization:
    """
    Flux vector visualization for drift dynamics.
    
    Visualizes drift velocity fields to reveal:
    - Drift highways (permanent directed flow)
    - Vortices (rotating structures)
    - Circulation loops (recirculating clusters)
    - Sink regions (convergence zones)
    - Source regions (divergence zones)
    
    This can reveal surprising emergent structures in field dynamics.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize flux visualization with simulator."""
        self.simulator = simulator
        self.topology = simulator.topology
    
    def plot_drift_field(self, snapshot_index: int = -1, 
                        save_path: Optional[str] = None) -> None:
        """
        Plot drift velocity field as vector field.
        
        Args:
            snapshot_index: Index of snapshot to visualize (-1 for latest)
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import numpy as np
        
        # Get node positions (use spring layout for visualization)
        import networkx as nx
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        # Get drift velocities
        node_positions = np.array([pos[node] for node in self.topology.nodes])
        
        # Compute drift vectors at each node
        drift_vectors = self._compute_node_drift_vectors()
        
        # Create plot
        fig, ax = plt.subplots(figsize=(12, 10))
        
        # Plot vector field
        ax.quiver(node_positions[:, 0], node_positions[:, 1],
                 drift_vectors[:, 0], drift_vectors[:, 1],
                 angles='xy', scale_units='xy', scale=1,
                 color='blue', alpha=0.6, width=0.005)
        
        # Plot graph structure
        nx.draw(G, pos, ax=ax, node_color='lightgray',
               node_size=50, edge_color='gray', width=0.5,
               with_labels=False, alpha=0.3)
        
        ax.set_title('Drift Velocity Field')
        ax.set_xlabel('X Position')
        ax.set_ylabel('Y Position')
        ax.set_aspect('equal')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Drift field plot saved to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def detect_circulation_patterns(self) -> List[Dict]:
        """
        Detect circulation patterns in drift field.
        
        Returns:
            List of detected circulation patterns
        """
        patterns = []
        
        # Compute curl (rotation) at each node
        curl_field = self._compute_curl_field()
        
        # Identify regions with high curl (potential vortices)
        import numpy as np
        high_curl_nodes = [(node, curl) for node, curl in curl_field.items() 
                          if abs(curl) > 0.5]
        
        if high_curl_nodes:
            patterns.append({
                'type': 'vortex',
                'description': f'Detected {len(high_curl_nodes)} nodes with high curl',
                'nodes': [node for node, _ in high_curl_nodes],
                'avg_curl': np.mean([curl for _, curl in high_curl_nodes])
            })
        
        # Detect sink regions (convergence)
        divergence_field = self._compute_divergence_field()
        sink_nodes = [(node, div) for node, div in divergence_field.items() 
                     if div < -0.5]
        
        if sink_nodes:
            patterns.append({
                'type': 'sink',
                'description': f'Detected {len(sink_nodes)} sink regions',
                'nodes': [node for node, _ in sink_nodes],
                'avg_divergence': np.mean([div for _, div in sink_nodes])
            })
        
        # Detect source regions (divergence)
        source_nodes = [(node, div) for node, div in divergence_field.items() 
                      if div > 0.5]
        
        if source_nodes:
            patterns.append({
                'type': 'source',
                'description': f'Detected {len(source_nodes)} source regions',
                'nodes': [node for node, _ in source_nodes],
                'avg_divergence': np.mean([div for _, div in source_nodes])
            })
        
        return patterns
    
    def _build_networkx_graph(self):
        """Build NetworkX graph from topology."""
        import networkx as nx
        
        G = nx.Graph()
        
        for node_id in self.topology.nodes:
            G.add_node(node_id)
        
        for (source, target), edge in self.topology.edges.items():
            G.add_edge(source, target, weight=edge.weight)
        
        return G
    
    def _compute_node_drift_vectors(self) -> np.ndarray:
        """Compute drift velocity vectors at each node."""
        import numpy as np
        
        # Get node positions
        import networkx as nx
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        # Compute drift vectors
        vectors = []
        
        for node_id in self.topology.nodes:
            # Sum drift from all edges
            drift_x = 0.0
            drift_y = 0.0
            
            for neighbor_id in self.topology.adjacency[node_id]:
                edge_key = (node_id, neighbor_id)
                if edge_key not in self.topology.drift_velocities:
                    edge_key = (neighbor_id, node_id)
                
                if edge_key in self.topology.drift_velocities:
                    drift = self.topology.drift_velocities[edge_key]
                    
                    # Get edge direction
                    node_pos = np.array(pos[node_id])
                    neighbor_pos = np.array(pos[neighbor_id])
                    edge_dir = neighbor_pos - node_pos
                    edge_dir = edge_dir / (np.linalg.norm(edge_dir) + 1e-6)
                    
                    # Add drift contribution
                    drift_x += drift.velocity * edge_dir[0]
                    drift_y += drift.velocity * edge_dir[1]
            
            vectors.append([drift_x, drift_y])
        
        return np.array(vectors)
    
    def _compute_curl_field(self) -> Dict[int, float]:
        """Compute curl (rotation) at each node."""
        import numpy as np
        import networkx as nx
        
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        curl_field = {}
        
        for node_id in self.topology.nodes:
            # Compute circulation around node
            circulation = 0.0
            
            for neighbor_id in self.topology.adjacency[node_id]:
                edge_key = (node_id, neighbor_id)
                if edge_key not in self.topology.drift_velocities:
                    edge_key = (neighbor_id, node_id)
                
                if edge_key in self.topology.drift_velocities:
                    drift = self.topology.drift_velocities[edge_key]
                    
                    # Get edge direction
                    node_pos = np.array(pos[node_id])
                    neighbor_pos = np.array(pos[neighbor_id])
                    edge_dir = neighbor_pos - node_pos
                    
                    # Cross product (2D curl)
                    circulation += drift.velocity * edge_dir[1]
            
            curl_field[node_id] = circulation
        
        return curl_field
    
    def _compute_divergence_field(self) -> Dict[int, float]:
        """Compute divergence at each node."""
        import numpy as np
        import networkx as nx
        
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        divergence_field = {}
        
        for node_id in self.topology.nodes:
            # Compute net flux at node
            net_flux = 0.0
            
            for neighbor_id in self.topology.adjacency[node_id]:
                edge_key = (node_id, neighbor_id)
                if edge_key not in self.topology.drift_velocities:
                    edge_key = (neighbor_id, node_id)
                
                if edge_key in self.topology.drift_velocities:
                    drift = self.topology.drift_velocities[edge_key]
                    net_flux += drift.velocity
            
            divergence_field[node_id] = net_flux
        
        return divergence_field


class RegimePersistenceAnalysis:
    """
    Regime persistence analysis for distinguishing noise from genuine field regimes.
    
    Measures how long systems remain in specific states to identify:
    - Genuine regimes (long-lived stable states)
    - Transient noise (short-lived fluctuations)
    - Metastable states (intermediate stability)
    - Lock-in transitions (irreversible regime changes)
    
    This separates meaningful field behavior from random fluctuations.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize regime persistence analysis with simulator."""
        self.simulator = simulator
        self.snapshots = simulator.snapshots
    
    def analyze_regime_persistence(self, stability_threshold: float = 0.8,
                                   min_duration: int = 5) -> List[Dict]:
        """
        Analyze regime persistence over time.
        
        Args:
            stability_threshold: Threshold for considering a state stable (0-1)
            min_duration: Minimum timesteps to consider a regime genuine
        
        Returns:
            List of detected regimes with persistence metrics
        """
        regimes = []
        
        # Compute regime states over time
        regime_sequence = self._compute_regime_sequence()
        
        # Identify continuous regime periods
        current_regime = regime_sequence[0] if regime_sequence else None
        regime_start = 0
        
        for i, regime in enumerate(regime_sequence):
            if regime != current_regime:
                # Regime ended
                if current_regime and (i - regime_start) >= min_duration:
                    regimes.append({
                        'regime_type': current_regime,
                        'start_timestep': regime_start,
                        'end_timestep': i,
                        'duration': i - regime_start,
                        'stability': self._compute_regime_stability(regime_start, i)
                    })
                
                current_regime = regime
                regime_start = i
        
        # Handle final regime
        if current_regime and (len(regime_sequence) - regime_start) >= min_duration:
            regimes.append({
                'regime_type': current_regime,
                'start_timestep': regime_start,
                'end_timestep': len(regime_sequence),
                'duration': len(regime_sequence) - regime_start,
                'stability': self._compute_regime_stability(regime_start, len(regime_sequence))
            })
        
        return regimes
    
    def _compute_regime_sequence(self) -> List[str]:
        """Compute sequence of regime states over time."""
        regime_sequence = []
        
        for snapshot in self.snapshots:
            # Determine regime based on field state
            regime = self._classify_regime(snapshot)
            regime_sequence.append(regime)
        
        return regime_sequence
    
    def _classify_regime(self, snapshot: FieldSnapshot) -> str:
        """Classify snapshot into regime type."""
        # Simple classification based on dominant characteristics
        if snapshot.total_settled > 0.7 * (snapshot.total_projected + snapshot.total_active):
            return 'sedimentary_lock'
        elif snapshot.total_active < 1e-6:
            return 'thermodynamic_desert'
        elif snapshot.num_attractors > 5:
            return 'multi_attractor'
        elif snapshot.dirichlet_energy > 0.01:
            return 'high_energy'
        else:
            return 'baseline'
    
    def _compute_regime_stability(self, start_idx: int, end_idx: int) -> float:
        """Compute stability score for regime period."""
        if end_idx - start_idx < 2:
            return 0.0
        
        # Compute variance of key metrics during regime
        projected_values = [self.snapshots[i].total_projected 
                          for i in range(start_idx, end_idx)]
        active_values = [self.snapshots[i].total_active 
                       for i in range(start_idx, end_idx)]
        
        # Stability = inverse of normalized variance
        projected_var = np.var(projected_values) / (np.mean(projected_values) + 1e-6)
        active_var = np.var(active_values) / (np.mean(active_values) + 1e-6)
        
        stability = 1.0 - min(1.0, (projected_var + active_var) / 2.0)
        
        return stability
    
    def detect_lock_in_transitions(self) -> List[Dict]:
        """
        Detect lock-in transitions (irreversible regime changes).
        
        Returns:
            List of lock-in transitions
        """
        lock_ins = []
        
        regime_sequence = self._compute_regime_sequence()
        
        # Look for transitions to sedimentary lock that persist
        for i in range(1, len(regime_sequence)):
            if (regime_sequence[i] == 'sedimentary_lock' and 
                regime_sequence[i-1] != 'sedimentary_lock'):
                
                # Check if this persists
                persists = all(r == 'sedimentary_lock' for r in regime_sequence[i:])
                
                if persists:
                    lock_ins.append({
                        'transition_type': 'sedimentary_lock_in',
                        'timestep': i,
                        'irreversible': True,
                        'duration': len(regime_sequence) - i
                    })
        
        return lock_ins
    
    def plot_regime_timeline(self, save_path: Optional[str] = None) -> None:
        """
        Plot regime timeline visualization.
        
        Args:
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        
        regime_sequence = self._compute_regime_sequence()
        regime_colors = {
            'sedimentary_lock': 'red',
            'thermodynamic_desert': 'gray',
            'multi_attractor': 'purple',
            'high_energy': 'orange',
            'baseline': 'blue'
        }
        
        fig, ax = plt.subplots(figsize=(14, 4))
        
        # Plot regime sequence
        for i, regime in enumerate(regime_sequence):
            ax.add_patch(mpatches.Rectangle((i, 0), 1, 1, 
                                          facecolor=regime_colors.get(regime, 'blue'),
                                          alpha=0.7))
        
        ax.set_xlim(0, len(regime_sequence))
        ax.set_ylim(0, 1)
        ax.set_xlabel('Timestep')
        ax.set_yticks([])
        ax.set_title('Regime Timeline')
        
        # Add legend
        legend_patches = [mpatches.Patch(color=color, label=regime) 
                         for regime, color in regime_colors.items()]
        ax.legend(handles=legend_patches, loc='upper right')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Regime timeline plot saved to {save_path}")
        else:
            plt.show()
        
        plt.close()


class BasinGenealogy:
    """
    Basin genealogy tracking for attractor evolution over time.
    
    Tracks attractor birth, merge, split, and death events to reveal:
    - Attractor lifecycle dynamics
    - Basin formation and dissolution
    - Topological restructuring events
    - Emergent stability patterns
    
    This reveals the evolutionary history of field topology.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize basin genealogy with simulator."""
        self.simulator = simulator
        self.snapshots = simulator.snapshots
        self.attractor_history: List[Dict] = []
        self.genealogy_events: List[Dict] = []
    
    def track_attractor_evolution(self) -> None:
        """Track attractor evolution across all timesteps."""
        logger.info(f"🧬 Tracking attractor evolution across {len(self.snapshots)} timesteps")
        
        # Build attractor history
        for i, snapshot in enumerate(self.snapshots):
            attractors = self._extract_attractors(snapshot)
            self.attractor_history.append({
                'timestep': i,
                'attractors': attractors,
                'num_attractors': len(attractors)
            })
        
        # Detect genealogy events
        self._detect_genealogy_events()
        
        logger.info(f"🧬 Detected {len(self.genealogy_events)} genealogy events")
    
    def _extract_attractors(self, snapshot: FieldSnapshot) -> List[Dict]:
        """Extract attractor information from snapshot."""
        # Simplified: use attractor basin information from snapshot
        # In a full implementation, this would extract basin centers, sizes, etc.
        attractors = []
        
        # For now, create placeholder attractor data
        # In practice, this would use the topology's attractor detection
        num_attractors = snapshot.num_attractors
        
        for i in range(num_attractors):
            attractors.append({
                'id': f"a_{snapshot.timestep}_{i}",
                'size': snapshot.largest_basin_size / (num_attractors + 1),
                'stability': 0.8  # Placeholder
            })
        
        return attractors
    
    def _detect_genealogy_events(self) -> None:
        """Detect attractor birth, merge, split, and death events."""
        for i in range(1, len(self.attractor_history)):
            prev_attractors = self.attractor_history[i-1]['attractors']
            curr_attractors = self.attractor_history[i]['attractors']
            
            prev_count = len(prev_attractors)
            curr_count = len(curr_attractors)
            
            # Detect birth (increase in attractor count)
            if curr_count > prev_count:
                self.genealogy_events.append({
                    'event_type': 'birth',
                    'timestep': i,
                    'prev_count': prev_count,
                    'curr_count': curr_count,
                    'description': f"Attractor birth: {prev_count} → {curr_count}"
                })
            
            # Detect death (decrease in attractor count)
            elif curr_count < prev_count:
                self.genealogy_events.append({
                    'event_type': 'death',
                    'timestep': i,
                    'prev_count': prev_count,
                    'curr_count': curr_count,
                    'description': f"Attractor death: {prev_count} → {curr_count}"
                })
            
            # Detect potential merge (decrease with basin size increase)
            elif curr_count < prev_count:
                # Check if basin sizes suggest merge
                prev_total_size = sum(a['size'] for a in prev_attractors)
                curr_total_size = sum(a['size'] for a in curr_attractors)
                
                if curr_total_size > prev_total_size * 1.1:
                    self.genealogy_events.append({
                        'event_type': 'merge',
                        'timestep': i,
                        'prev_count': prev_count,
                        'curr_count': curr_count,
                        'description': f"Attractor merge: {prev_count} → {curr_count}"
                    })
            
            # Detect potential split (increase with basin size decrease)
            elif curr_count > prev_count:
                prev_total_size = sum(a['size'] for a in prev_attractors)
                curr_total_size = sum(a['size'] for a in curr_attractors)
                
                if curr_total_size < prev_total_size * 0.9:
                    self.genealogy_events.append({
                        'event_type': 'split',
                        'timestep': i,
                        'prev_count': prev_count,
                        'curr_count': curr_count,
                        'description': f"Attractor split: {prev_count} → {curr_count}"
                    })
    
    def plot_attractor_count_timeline(self, save_path: Optional[str] = None) -> None:
        """
        Plot attractor count over time.
        
        Args:
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        
        timesteps = [h['timestep'] for h in self.attractor_history]
        counts = [h['num_attractors'] for h in self.attractor_history]
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        ax.plot(timesteps, counts, 'b-', linewidth=2, label='Attractor Count')
        
        # Mark genealogy events
        for event in self.genealogy_events:
            color = {
                'birth': 'green',
                'death': 'red',
                'merge': 'orange',
                'split': 'purple'
            }.get(event['event_type'], 'gray')
            
            ax.axvline(x=event['timestep'], color=color, linestyle='--', alpha=0.5)
            ax.text(event['timestep'], max(counts), event['event_type'],
                   rotation=90, verticalalignment='bottom', fontsize=8)
        
        ax.set_xlabel('Timestep')
        ax.set_ylabel('Number of Attractors')
        ax.set_title('Attractor Count Timeline with Genealogy Events')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Attractor count timeline saved to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def plot_genealogy_tree(self, save_path: Optional[str] = None) -> None:
        """
        Plot attractor genealogy tree.
        
        Args:
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import networkx as nx
        
        # Build genealogy graph
        G = nx.DiGraph()
        
        # Add nodes for each attractor at each timestep
        for history in self.attractor_history:
            timestep = history['timestep']
            for attractor in history['attractors']:
                node_id = attractor['id']
                G.add_node(node_id, timestep=timestep)
        
        # Add edges for genealogy events
        for event in self.genealogy_events:
            timestep = event['timestep']
            event_type = event['event_type']
            
            # Simplified: connect attractors across timesteps
            # In a full implementation, this would track specific attractor IDs
            if event_type == 'birth':
                G.add_edge(f"birth_{timestep}", f"state_{timestep}")
            elif event_type == 'death':
                G.add_edge(f"state_{timestep-1}", f"death_{timestep}")
        
        # Plot
        fig, ax = plt.subplots(figsize=(14, 8))
        
        pos = nx.spring_layout(G, seed=42)
        nx.draw(G, pos, ax=ax, with_labels=True, node_color='lightblue',
               node_size=500, edge_color='gray', arrows=True)
        
        ax.set_title('Attractor Genealogy Tree')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Genealogy tree saved to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def get_genealogy_summary(self) -> Dict:
        """Get summary of genealogy events."""
        event_counts = {}
        for event in self.genealogy_events:
            event_type = event['event_type']
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        return {
            'total_events': len(self.genealogy_events),
            'event_counts': event_counts,
            'max_attractors': max(h['num_attractors'] for h in self.attractor_history),
            'min_attractors': min(h['num_attractors'] for h in self.attractor_history),
            'final_attractors': self.attractor_history[-1]['num_attractors']
        }


class BasinColoring:
    """
    Basin coloring for visualizing attractor zones.
    
    Colors nodes based on which attractor basin they belong to, revealing:
    - Attractor regions and capture basins
    - Flow corridors between basins
    - Basin boundaries and separatrices
    - Basin depth and stability
    
    This makes the topological structure of the field visible.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize basin coloring with simulator."""
        self.simulator = simulator
        self.topology = simulator.topology
    
    def plot_basin_map(self, snapshot_index: int = -1, 
                      save_path: Optional[str] = None) -> None:
        """
        Plot basin map with colored attractor zones.
        
        Args:
            snapshot_index: Index of snapshot to visualize (-1 for latest)
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import networkx as nx
        import numpy as np
        
        # Get graph layout
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        # Compute basin assignments
        basin_assignments = self._compute_basin_assignments()
        
        # Create colormap
        num_basins = len(set(basin_assignments.values()))
        colors = plt.cm.tab20(np.linspace(0, 1, num_basins))
        
        # Map basin IDs to colors
        basin_colors = {}
        for i, basin_id in enumerate(sorted(set(basin_assignments.values()))):
            basin_colors[basin_id] = colors[i]
        
        # Get node colors
        node_colors = [basin_colors[basin_assignments[node]] for node in G.nodes()]
        
        # Get node sizes based on resource magnitude
        node_sizes = self._get_node_sizes()
        
        # Create plot
        fig, ax = plt.subplots(figsize=(14, 10))
        
        # Draw graph with basin coloring
        nx.draw(G, pos, ax=ax,
               node_color=node_colors,
               node_size=node_sizes,
               edge_color='gray',
               width=0.5,
               with_labels=False,
               alpha=0.8)
        
        # Add legend
        legend_elements = []
        for basin_id, color in basin_colors.items():
            legend_elements.append(plt.Rectangle((0, 0), 1, 1, 
                                                facecolor=color, 
                                                label=f'Basin {basin_id}'))
        ax.legend(handles=legend_elements, loc='upper right')
        
        ax.set_title('Attractor Basin Map')
        ax.set_aspect('equal')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Basin map saved to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def _build_networkx_graph(self):
        """Build NetworkX graph from topology."""
        import networkx as nx
        
        G = nx.Graph()
        
        for node_id in self.topology.nodes:
            G.add_node(node_id)
        
        for (source, target), edge in self.topology.edges.items():
            G.add_edge(source, target, weight=edge.weight)
        
        return G
    
    def _compute_basin_assignments(self) -> Dict[int, int]:
        """Compute basin assignment for each node."""
        assignments = {}
        
        # Simplified: assign nodes to basins based on resource gradients
        # In a full implementation, this would use gradient flow to find attractors
        
        # Group nodes by resource magnitude
        resource_values = []
        for node_id in self.topology.nodes:
            total = (self.topology.get_node_resource(node_id, 'fuel', 'potential') +
                    self.topology.get_node_resource(node_id, 'fuel', 'active') +
                    self.topology.get_node_resource(node_id, 'fuel', 'settled'))
            resource_values.append((node_id, total))
        
        # Sort by resource value
        resource_values.sort(key=lambda x: x[1], reverse=True)
        
        # Assign to basins (simplified: top nodes are attractors)
        num_basins = min(5, len(resource_values))
        for i, (node_id, _) in enumerate(resource_values):
            basin_id = i % num_basins
            assignments[node_id] = basin_id
        
        return assignments
    
    def _get_node_sizes(self) -> List:
        """Get node sizes based on resource magnitude."""
        sizes = []
        
        for node_id in self.topology.nodes:
            total = (self.topology.get_node_resource(node_id, 'fuel', 'potential') +
                    self.topology.get_node_resource(node_id, 'fuel', 'active') +
                    self.topology.get_node_resource(node_id, 'fuel', 'settled'))
            sizes.append(max(100, total * 10000))
        
        return sizes
    
    def plot_flow_corridors(self, save_path: Optional[str] = None) -> None:
        """
        Plot flow corridors between basins.
        
        Args:
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import networkx as nx
        
        # Get graph layout
        G = self._build_networkx_graph()
        pos = nx.spring_layout(G, seed=42)
        
        # Compute basin assignments
        basin_assignments = self._compute_basin_assignments()
        
        # Identify inter-basin edges (flow corridors)
        inter_basin_edges = []
        for (source, target) in G.edges():
            if basin_assignments[source] != basin_assignments[target]:
                inter_basin_edges.append((source, target))
        
        # Create plot
        fig, ax = plt.subplots(figsize=(14, 10))
        
        # Draw all edges
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color='lightgray', width=0.5)
        
        # Highlight flow corridors
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=inter_basin_edges,
                             edge_color='red', width=2.0, alpha=0.7)
        
        # Draw nodes
        node_colors = [basin_assignments[node] for node in G.nodes()]
        nx.draw_networkx_nodes(G, pos, ax=ax, node_color=node_colors,
                             node_size=200, cmap='tab20')
        
        ax.set_title('Flow Corridors Between Attractor Basins')
        ax.set_aspect('equal')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Flow corridors plot saved to {save_path}")
        else:
            plt.show()
        
        plt.close()


class EventDetector:
    """
    Automatic event detector for critical field events.
    
    Automatically detects and marks critical events such as:
    - Entropy collapse
    - Attractor explosion
    - Settlement runaway
    - Drift synchronization
    - Phase transitions
    - Topology restructuring
    
    Provides automatic markers for scientific observation.
    """
    
    def __init__(self, simulator: FieldSimulator):
        """Initialize event detector with simulator."""
        self.simulator = simulator
        self.snapshots = simulator.snapshots
        self.detected_events: List[Dict] = []
    
    def detect_all_events(self, threshold: float = 3.0) -> List[Dict]:
        """
        Detect all critical events in simulation.
        
        Args:
            threshold: Statistical threshold for event detection
        
        Returns:
            List of detected events
        """
        logger.info(f"🔍 Detecting critical events across {len(self.snapshots)} timesteps")
        
        # Detect various event types
        self._detect_entropy_collapse_events(threshold)
        self._detect_attractor_explosion_events(threshold)
        self._detect_settlement_runaway_events(threshold)
        self._detect_drift_synchronization_events(threshold)
        self._detect_phase_transition_events(threshold)
        self._detect_topology_restructuring_events(threshold)
        
        # Sort events by timestep
        self.detected_events.sort(key=lambda e: e['timestep'])
        
        logger.info(f"🔍 Detected {len(self.detected_events)} critical events")
        
        return self.detected_events
    
    def _detect_entropy_collapse_events(self, threshold: float) -> None:
        """Detect entropy collapse events."""
        entropy_values = [s.entropy_pressure for s in self.snapshots]
        entropy_mean = np.mean(entropy_values)
        entropy_std = np.std(entropy_values)
        
        for i in range(1, len(entropy_values)):
            change = abs(entropy_values[i] - entropy_values[i-1])
            if change > threshold * entropy_std and entropy_values[i] < entropy_values[i-1]:
                self.detected_events.append({
                    'event_type': 'entropy_collapse',
                    'timestep': i,
                    'magnitude': change,
                    'before_value': entropy_values[i-1],
                    'after_value': entropy_values[i],
                    'description': f"Entropy collapse at t={i}: {entropy_values[i-1]:.4f} → {entropy_values[i]:.4f}"
                })
    
    def _detect_attractor_explosion_events(self, threshold: float) -> None:
        """Detect attractor explosion events."""
        attractor_values = [s.num_attractors for s in self.snapshots]
        attractor_mean = np.mean(attractor_values)
        attractor_std = np.std(attractor_values)
        
        for i in range(1, len(attractor_values)):
            change = attractor_values[i] - attractor_values[i-1]
            if change > threshold * attractor_std:
                self.detected_events.append({
                    'event_type': 'attractor_explosion',
                    'timestep': i,
                    'magnitude': change,
                    'before_value': attractor_values[i-1],
                    'after_value': attractor_values[i],
                    'description': f"Attractor explosion at t={i}: {attractor_values[i-1]} → {attractor_values[i]}"
                })
    
    def _detect_settlement_runaway_events(self, threshold: float) -> None:
        """Detect settlement runaway events."""
        settlement_values = [s.total_settled for s in self.snapshots]
        settlement_rate = np.diff(settlement_values)
        rate_mean = np.mean(settlement_rate)
        rate_std = np.std(settlement_rate)
        
        for i in range(len(settlement_rate)):
            if settlement_rate[i] > threshold * rate_std:
                self.detected_events.append({
                    'event_type': 'settlement_runaway',
                    'timestep': i+1,
                    'magnitude': settlement_rate[i],
                    'before_value': settlement_values[i],
                    'after_value': settlement_values[i+1],
                    'description': f"Settlement runaway at t={i+1}: rate {settlement_rate[i]:.4f}"
                })
    
    def _detect_drift_synchronization_events(self, threshold: float) -> None:
        """Detect drift synchronization events."""
        drift_values = [s.total_drift_flux for s in self.snapshots]
        drift_mean = np.mean(drift_values)
        drift_std = np.std(drift_values)
        
        for i in range(1, len(drift_values)):
            change = abs(drift_values[i] - drift_values[i-1])
            if change > threshold * drift_std and drift_values[i] > drift_mean:
                self.detected_events.append({
                    'event_type': 'drift_synchronization',
                    'timestep': i,
                    'magnitude': change,
                    'before_value': drift_values[i-1],
                    'after_value': drift_values[i],
                    'description': f"Drift synchronization at t={i}: {drift_values[i-1]:.4f} → {drift_values[i]:.4f}"
                })
    
    def _detect_phase_transition_events(self, threshold: float) -> None:
        """Detect phase transition events."""
        # Detect transitions between dominant phases
        for i in range(1, len(self.snapshots)):
            prev_snapshot = self.snapshots[i-1]
            curr_snapshot = self.snapshots[i]
            
            # Determine dominant phase
            prev_dominant = self._get_dominant_phase(prev_snapshot)
            curr_dominant = self._get_dominant_phase(curr_snapshot)
            
            if prev_dominant != curr_dominant:
                self.detected_events.append({
                    'event_type': 'phase_transition',
                    'timestep': i,
                    'magnitude': 1.0,
                    'before_phase': prev_dominant,
                    'after_phase': curr_dominant,
                    'description': f"Phase transition at t={i}: {prev_dominant} → {curr_dominant}"
                })
    
    def _get_dominant_phase(self, snapshot) -> str:
        """Get dominant phase from snapshot."""
        projected = snapshot.total_projected
        active = snapshot.total_active
        settled = snapshot.total_settled
        
        if settled > active and settled > projected:
            return 'settled'
        elif active > projected:
            return 'active'
        else:
            return 'projected'
    
    def _detect_topology_restructuring_events(self, threshold: float) -> None:
        """Detect topology restructuring events."""
        # Detect sudden changes in cluster fragmentation
        fragmentation_values = [s.cluster_fragmentation for s in self.snapshots]
        frag_mean = np.mean(fragmentation_values)
        frag_std = np.std(fragmentation_values)
        
        for i in range(1, len(fragmentation_values)):
            change = abs(fragmentation_values[i] - fragmentation_values[i-1])
            if change > threshold * frag_std:
                self.detected_events.append({
                    'event_type': 'topology_restructuring',
                    'timestep': i,
                    'magnitude': change,
                    'before_value': fragmentation_values[i-1],
                    'after_value': fragmentation_values[i],
                    'description': f"Topology restructuring at t={i}: fragmentation {fragmentation_values[i-1]:.4f} → {fragmentation_values[i]:.4f}"
                })
    
    def plot_event_timeline(self, save_path: Optional[str] = None) -> None:
        """
        Plot event timeline with markers.
        
        Args:
            save_path: Path to save plot
        """
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        
        # Get event types and colors
        event_types = list(set(e['event_type'] for e in self.detected_events))
        event_colors = {
            'entropy_collapse': 'red',
            'attractor_explosion': 'orange',
            'settlement_runaway': 'purple',
            'drift_synchronization': 'blue',
            'phase_transition': 'green',
            'topology_restructuring': 'brown'
        }
        
        # Create timeline visualization
        fig, ax = plt.subplots(figsize=(16, 6))
        
        # Plot timeline
        for event in self.detected_events:
            color = event_colors.get(event['event_type'], 'gray')
            ax.axvline(x=event['timestep'], color=color, linestyle='-', linewidth=2, alpha=0.7)
            ax.text(event['timestep'], 0.5, event['event_type'],
                   rotation=90, verticalalignment='center', fontsize=8,
                   bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        
        ax.set_xlim(0, len(self.snapshots))
        ax.set_ylim(0, 1)
        ax.set_xlabel('Timestep')
        ax.set_yticks([])
        ax.set_title('Critical Event Timeline')
        
        # Add legend
        legend_elements = [mpatches.Patch(color=color, label=event_type)
                         for event_type, color in event_colors.items()
                         if event_type in event_types]
        ax.legend(handles=legend_elements, loc='upper right')
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"📊 Event timeline plot saved to {save_path}")
        else:
            plt.show()
        
        plt.close()
    
    def export_events(self, filepath: str) -> None:
        """Export detected events to JSON."""
        import json
        
        with open(filepath, 'w') as f:
            json.dump(self.detected_events, f, indent=2)
        
        logger.info(f"📋 Events exported to {filepath}")
    
    def get_event_summary(self) -> Dict:
        """Get summary of detected events."""
        event_counts = {}
        for event in self.detected_events:
            event_type = event['event_type']
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        return {
            'total_events': len(self.detected_events),
            'event_counts': event_counts,
            'first_event_timestep': min(e['timestep'] for e in self.detected_events) if self.detected_events else None,
            'last_event_timestep': max(e['timestep'] for e in self.detected_events) if self.detected_events else None
        }


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🔭 Field Observatory")
    print("=" * 60)
    print("Visualization system for emergent field behavior")
    print("=" * 60)
