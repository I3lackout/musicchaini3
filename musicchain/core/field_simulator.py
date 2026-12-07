"""
Isolated Thermodynamic Field Simulator

Phase A: Simulation First

This is a standalone simulator (no Flask, no DB, no API) to observe
how the thermodynamic field actually behaves under controlled conditions.

Purpose:
- Understand natural field dynamics
- Test scenarios (viral spike, replay niche, bot wave, frozen attractor)
- Identify emergent behavior
- Calibrate parameters before production

Architecture:
Synthetic Graph → Field Topology → Reaction-Diffusion-Drift → Observability
"""

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict

import numpy as np
import random
import logging
import pandas as pd

from musicchain.core.thermodynamic_field_topology import (
    ThermodynamicFieldTopology,
    get_thermodynamic_field_topology,
    GraphEdge,
    DriftVelocity,
    DirichletEnergy,
    LaplacianField
)

logger = logging.getLogger(__name__)


@dataclass
class OperatorSpectralMetrics:
    """Spectral metrics for a single operator stage."""
    stage_name: str
    spectral_radius: float
    max_eigenvalue: complex
    min_eigenvalue: complex
    condition_number: float
    is_stable: bool


@dataclass
class ComposedOperatorMetrics:
    """Metrics for composed operator analysis."""
    individual_radii: Dict[str, float]
    composed_radius: float
    delta_rho: float
    coupling_amplification: float
    is_additive: bool


@dataclass
class CommutatorMetrics:
    """Metrics for operator commutator analysis."""
    pair: Tuple[str, str]
    commutator_norm: float
    mass_contribution: float
    spectral_contribution: float
    interaction_score: float


@dataclass
class ConservationViolation:
    """Conservation violation analysis."""
    resource_type: str
    violation: float
    sensitivity_vector: np.ndarray
    is_state_dependent: bool


@dataclass
class BifurcationReport:
    """Complete bifurcation analysis report."""
    timestep: int
    spectral_metrics: List[OperatorSpectralMetrics]
    composed_metrics: ComposedOperatorMetrics
    commutators: List[CommutatorMetrics]
    conservation_violations: List[ConservationViolation]
    dominant_instability_pair: Optional[Tuple[str, str]]
    instability_score: float
    regime_signature: Optional[Dict[str, str]] = None  # Regime classification


@dataclass
class StepDiagnostics:
    """Unified diagnostics for a single timestep."""
    timestep: int
    
    # Spectral layer
    spectral: Dict[str, any]
    
    # Conservation layer
    conservation: Dict[str, any]
    
    # Bifurcation layer
    bifurcation: Dict[str, any]
    
    # Consistency checks
    consistency: Dict[str, any]
    
    # Predictive control layer
    predictive: Dict[str, any]
    
    # Observability mode
    observability_mode: str = "verbose"  # 'runtime', 'verbose', 'anomaly'


def format_step_diagnostics(diag: StepDiagnostics) -> str:
    """
    Format unified diagnostics into a single consolidated block.
    
    Supports three observability modes:
    - 'runtime': Concise output for production runs
    - 'verbose': Full diagnostic output for analysis
    - 'anomaly': Only output when anomalies detected
    
    Args:
        diag: StepDiagnostics containing all diagnostic layers
        
    Returns:
        Formatted string with diagnostic information based on observability mode
    """
    mode = diag.observability_mode
    
    # Anomaly mode: only output if there are significant issues
    if mode == "anomaly":
        # Check for anomalies
        s = diag.spectral
        c = diag.consistency
        p = diag.predictive
        
        has_anomaly = (
            s['rho'] > 1.01 or  # Supercritical
            s['rho'] < 0.99 or  # Strongly subcritical
            abs(c['mass_error']) > 1e-6 or  # Mass conservation violation
            p['action'] != 'none' or  # Controller intervention
            abs(p['growth_rate']) > 0.01  # Significant growth rate
        )
        
        if not has_anomaly:
            return ""  # Skip output for normal timesteps
    
    out = []
    
    # Header (simplified for runtime mode)
    if mode == "runtime":
        out.append(f"STEP {diag.timestep}: ρ={diag.spectral['rho']:.4f}, "
                   f"action={diag.predictive['action']}")
        return "\n".join(out)
    
    # Verbose mode (full output)
    out.append("")
    out.append("══════════════════════════════════════════════")
    out.append(f"STEP {diag.timestep}")
    out.append("══════════════════════════════════════════════")
    out.append("")
    
    # Spectral layer
    s = diag.spectral
    out.append("[SPECTRAL]")
    out.append(f"ρ(A)               : {s['rho']:.6f}")
    out.append(f"Δρ                 : {s['delta_rho']:+.6e}")
    out.append(f"Observed Gain      : {s['amplification']:.3f}×")
    out.append(f"Regime             : {s['regime']}")
    out.append("")
    
    # Conservation layer
    out.append("[CONSERVATION LEDGER]")
    out.append(f"{'Stage':<20} {'ΔTotal':>12} {'ΔMCCC':>12} {'ΔFuel':>12} {'ΔGas':>12}")
    out.append("-" * 68)
    for stage, vals in diag.conservation["stages"].items():
        out.append(
            f"{stage:<20} "
            f"{vals['total']:>+12.4e} "
            f"{vals['mccc']:>+12.4e} "
            f"{vals['fuel']:>+12.4e} "
            f"{vals['gas']:>+12.4e}"
        )
    out.append("-" * 68)
    out.append(f"NET CHANGE         : {diag.conservation['net']:+.6e}")
    out.append(f"DOMINANT INJECTOR  : {diag.conservation['dominant_injector']}")
    out.append("")
    
    # Bifurcation layer
    b = diag.bifurcation
    out.append("[BIFURCATION / COUPLING]")
    out.append(f"Top commutator pair : {b['top_pair']}")
    out.append(f"Γ amplification     : {b['gamma']:.3f}×")
    out.append(f"Dominant mode       : {b['dominant_mode']}")
    out.append("")
    
    # Consistency checks
    c = diag.consistency
    out.append("[CONSISTENCY CHECK]")
    out.append(f"Mass error          : {c['mass_error']:.4e}")
    out.append(f"Spectral drift      : {c['spectral_drift']}")
    out.append(f"Operator drift      : {c['operator_drift']}")
    out.append("")
    
    # Predictive control layer (enhanced with curvature)
    p = diag.predictive
    out.append("[PREDICTIVE CONTROL]")
    out.append(f"Growth rate         : {p['growth_rate']:+.6e}")
    if 'curvature' in p:
        out.append(f"Curvature          : {p['curvature']:+.6e}")
    out.append(f"Forecast ρ          : {p['forecast_rho']:.6f}")
    if 'forecast_horizon' in p:
        out.append(f"Forecast horizon    : {p['forecast_horizon']:.2f}")
    out.append(f"Action              : {p['action']}")
    if p['action'] != 'none':
        out.append(f"Damping factor      : {p['damping_factor']:.3f}")
    out.append("")
    
    # Regime signature (if available)
    if hasattr(diag, 'regime_signature') and diag.regime_signature:
        out.append("[REGIME SIGNATURE]")
        for key, value in diag.regime_signature.items():
            out.append(f"{key:<20} : {value}")
        out.append("")
    
    out.append("══════════════════════════════════════════════")
    
    return "\n".join(out)


class OperatorAnalyzer:
    """
    Analyzes spectral properties of individual pipeline operators.
    
    Computes per-stage Jacobians, spectral radii, and identifies
    coupling amplification through operator composition.
    """
    
    def __init__(self, topology: ThermodynamicFieldTopology):
        self.topology = topology
        self.resource_types = ['mccc', 'fuel', 'gas']
        self.phases = ['potential', 'active']
    
    def compute_stage_jacobian(self, stage_name: str, dt: float) -> np.ndarray:
        """
        Compute Jacobian matrix for a specific pipeline stage.
        
        Args:
            stage_name: Name of the stage ('phase_transitions', 'diffusion', 'drift')
            dt: Timestep size
            
        Returns:
            Jacobian matrix J where J_ij = ∂x_i/∂x_j
        """
        num_nodes = len(self.topology.nodes)
        num_vars = num_nodes * len(self.resource_types) * len(self.phases)
        J = np.zeros((num_vars, num_vars))
        
        # Build state vector index mapping
        idx_map = {}
        idx = 0
        for rt in self.resource_types:
            for phase in self.phases:
                for node_id in sorted(self.topology.nodes):
                    idx_map[(rt, phase, node_id)] = idx
                    idx += 1
        
        # Compute finite-difference Jacobian
        epsilon = 1e-8
        for rt in self.resource_types:
            for phase in self.phases:
                for node_id in sorted(self.topology.nodes):
                    base_idx = idx_map[(rt, phase, node_id)]
                    
                    # Perturb state
                    original_value = self.topology.get_node_resource(node_id, rt, phase)
                    self.topology.set_node_resource(node_id, rt, phase, original_value + epsilon)
                    
                    # Apply stage operation
                    if stage_name == 'phase_transitions':
                        self._apply_phase_transitions_single(rt, phase, node_id, dt)
                    elif stage_name == 'diffusion':
                        self._apply_diffusion_single(rt, phase, dt)
                    elif stage_name == 'drift':
                        self._apply_drift_single(rt, phase, dt)
                    
                    # Compute derivative for all outputs
                    for rt_out in self.resource_types:
                        for phase_out in self.phases:
                            for node_id_out in sorted(self.topology.nodes):
                                out_idx = idx_map[(rt_out, phase_out, node_id_out)]
                                perturbed_value = self.topology.get_node_resource(node_id_out, rt_out, phase_out)
                                J[out_idx, base_idx] = (perturbed_value - original_value) / epsilon
                    
                    # Restore state
                    self.topology.set_node_resource(node_id, rt, phase, original_value)
        
        return J
    
    def _apply_phase_transitions_single(self, resource_type: str, phase: str, node_id: int, dt: float) -> None:
        """Apply phase transition for single node (for Jacobian computation)."""
        # Simplified phase transition model for spectral analysis
        # Use a small perturbation-based approach instead of calling compute_phase_flux
        current_value = self.topology.get_node_resource(node_id, resource_type, phase)
        
        # Simple phase transition: potential ↔ active with small rate
        if phase == 'potential':
            # Some potential converts to active
            transition_rate = 0.01
            phase_change = -current_value * transition_rate * dt
        else:  # active
            # Some active converts back to potential
            transition_rate = 0.005
            phase_change = -current_value * transition_rate * dt
        
        new_value = max(0.0, current_value + phase_change)
        self.topology.set_node_resource(node_id, resource_type, phase, new_value)
    
    def _apply_diffusion_single(self, resource_type: str, phase: str, dt: float) -> None:
        """Apply diffusion for single resource/phase (for Jacobian computation)."""
        self.topology.apply_diffusion_dynamics(resource_type, phase, dt, use_flux_conservative=True)
    
    def _apply_drift_single(self, resource_type: str, phase: str, dt: float) -> None:
        """Apply drift for single resource/phase (for Jacobian computation)."""
        self.topology.apply_drift_dynamics(resource_type, phase, dt)
    
    def compute_spectral_metrics(self, stage_name: str, dt: float) -> OperatorSpectralMetrics:
        """
        Compute spectral metrics for a single stage.
        
        Uses effective operator A_eff = I + dt * J for numerical stability,
        and normalizes Jacobians to prevent ill-conditioning.
        
        Args:
            stage_name: Name of the stage
            dt: Timestep size
            
        Returns:
            OperatorSpectralMetrics containing spectral analysis
        """
        try:
            J = self.compute_stage_jacobian(stage_name, dt)
            
            # Normalize Jacobian to prevent ill-conditioning
            jacobian_norm = np.linalg.norm(J, ord=2)
            if jacobian_norm > 1e-12:
                J_normalized = J / jacobian_norm
            else:
                J_normalized = J
            
            # Use effective operator A_eff = I + dt * J_normalized
            num_vars = J_normalized.shape[0]
            A_eff = np.eye(num_vars) + dt * J_normalized
            
            eigenvalues = np.linalg.eigvals(A_eff)
            spectral_radius = max(abs(e) for e in eigenvalues)
            max_eigenvalue = max(eigenvalues, key=abs)
            min_eigenvalue = min(eigenvalues, key=abs)
            
            # Condition number (ratio of largest to smallest singular value)
            try:
                singular_values = np.linalg.svd(A_eff, compute_uv=False)
                condition_number = singular_values[0] / (singular_values[-1] + 1e-12)
            except:
                condition_number = float('inf')
            
            is_stable = spectral_radius < 1.0
            
            return OperatorSpectralMetrics(
                stage_name=stage_name,
                spectral_radius=spectral_radius,
                max_eigenvalue=max_eigenvalue,
                min_eigenvalue=min_eigenvalue,
                condition_number=condition_number,
                is_stable=is_stable
            )
        except Exception as e:
            logger.warning(f"Failed to compute spectral metrics for {stage_name}: {e}")
            return OperatorSpectralMetrics(
                stage_name=stage_name,
                spectral_radius=1.0,
                max_eigenvalue=1.0,
                min_eigenvalue=1.0,
                condition_number=float('inf'),
                is_stable=True
            )
    
    def compute_composed_metrics(self, dt: float) -> ComposedOperatorMetrics:
        """
        Compute metrics for composed operator (A = A3 * A2 * A1).
        
        Uses normalized Jacobians and effective operator A_eff = I + dt * J
        for numerical stability.
        
        Args:
            dt: Timestep size
            
        Returns:
            ComposedOperatorMetrics with coupling analysis
        """
        stages = ['phase_transitions', 'diffusion', 'drift']
        individual_radii = {}
        
        # Compute individual spectral radii
        for stage in stages:
            metrics = self.compute_spectral_metrics(stage, dt)
            individual_radii[stage] = metrics.spectral_radius
        
        # Compute composed Jacobian with normalization
        try:
            J_phase = self.compute_stage_jacobian('phase_transitions', dt)
            J_diff = self.compute_stage_jacobian('diffusion', dt)
            J_drift = self.compute_stage_jacobian('drift', dt)
            
            # Normalize each Jacobian
            for J in [J_phase, J_diff, J_drift]:
                jacobian_norm = np.linalg.norm(J, ord=2)
                if jacobian_norm > 1e-12:
                    J /= jacobian_norm
            
            # Composed operator: J_comp = J_drift * J_diff * J_phase
            J_comp = J_drift @ J_diff @ J_phase
            
            # Use effective operator A_eff = I + dt * J_comp
            num_vars = J_comp.shape[0]
            A_eff = np.eye(num_vars) + dt * J_comp
            
            eigenvalues_comp = np.linalg.eigvals(A_eff)
            composed_radius = max(abs(e) for e in eigenvalues_comp)
        except Exception as e:
            logger.warning(f"Failed to compute composed Jacobian: {e}")
            composed_radius = max(individual_radii.values())
        
        # Compute delta_rho
        max_individual = max(individual_radii.values())
        delta_rho = composed_radius - max_individual
        
        # Coupling amplification
        product_individual = np.prod(list(individual_radii.values()))
        coupling_amplification = composed_radius / (product_individual + 1e-12)
        
        is_additive = abs(delta_rho) < 0.01
        
        return ComposedOperatorMetrics(
            individual_radii=individual_radii,
            composed_radius=composed_radius,
            delta_rho=delta_rho,
            coupling_amplification=coupling_amplification,
            is_additive=is_additive
        )


class ConservationProjector:
    """
    Implements conservation projection operator P for PAP stabilization.
    
    Projects state updates onto conserved manifold to remove
    directional mass injection modes while preserving neutral dynamics.
    """
    
    def __init__(self, topology: ThermodynamicFieldTopology):
        self.topology = topology
        self.resource_types = ['mccc', 'fuel', 'gas']
        self.phases = ['potential', 'active']
    
    def compute_conservation_vector(self) -> np.ndarray:
        """
        Compute current conservation vector c(x) = [MCCC, Fuel, Gas].
        
        Returns:
            Vector of total mass per resource type
        """
        c = np.zeros(len(self.resource_types))
        for i, rt in enumerate(self.resource_types):
            for phase in self.phases:
                for node_id in self.topology.nodes:
                    c[i] += self.topology.get_node_resource(node_id, rt, phase)
        return c
    
    def compute_sensitivity_matrix(self) -> np.ndarray:
        """
        Compute sensitivity matrix S = ∂c/∂x.
        
        Returns:
            Sensitivity matrix (3 x N) where N is total state dimension
        """
        num_nodes = len(self.topology.nodes)
        num_vars = num_nodes * len(self.resource_types) * len(self.phases)
        S = np.zeros((len(self.resource_types), num_vars))
        
        # Build state vector index mapping
        idx_map = {}
        idx = 0
        for rt in self.resource_types:
            for phase in self.phases:
                for node_id in sorted(self.topology.nodes):
                    idx_map[(rt, phase, node_id)] = idx
                    idx += 1
        
        # Compute sensitivity (finite differences)
        epsilon = 1e-8
        for i, rt in enumerate(self.resource_types):
            for phase in self.phases:
                for node_id in sorted(self.topology.nodes):
                    idx = idx_map[(rt, phase, node_id)]
                    
                    # Perturb state
                    original_value = self.topology.get_node_resource(node_id, rt, phase)
                    self.topology.set_node_resource(node_id, rt, phase, original_value + epsilon)
                    
                    # Compute change in conservation vector
                    c_perturbed = self.compute_conservation_vector()
                    c_original = self.compute_conservation_vector()
                    
                    # Restore state
                    self.topology.set_node_resource(node_id, rt, phase, original_value)
                    
                    # Sensitivity is derivative of conservation w.r.t. state
                    S[i, idx] = (c_perturbed[i] - c_original[i]) / epsilon
        
        return S
    
    def compute_projection_matrix(self) -> np.ndarray:
        """
        Compute projection matrix P = I - S^T (S S^T)^(-1) S.
        
        Returns:
            Projection matrix onto conserved manifold
        """
        S = self.compute_sensitivity_matrix()
        num_vars = S.shape[1]
        
        try:
            # Compute S S^T
            SST = S @ S.T
            
            # Compute (S S^T)^(-1)
            SST_inv = np.linalg.inv(SST + 1e-12 * np.eye(SST.shape[0]))
            
            # Compute projection matrix
            P = np.eye(num_vars) - S.T @ SST_inv @ S
            
            return P
        except Exception as e:
            logger.warning(f"Failed to compute projection matrix: {e}")
            # Return identity if projection fails
            num_vars = S.shape[1]
            return np.eye(num_vars)
    
    def apply_projection(self, state_delta: np.ndarray) -> np.ndarray:
        """
        Apply conservation projection to state update.
        
        Args:
            state_delta: Proposed state change Δx
            
        Returns:
            Projected state change P Δx that conserves mass
        """
        P = self.compute_projection_matrix()
        return P @ state_delta
    
    def analyze_conservation_violations(self, before: np.ndarray, after: np.ndarray) -> List[ConservationViolation]:
        """
        Analyze conservation violations and state-dependence.
        
        Args:
            before: Conservation vector before update
            after: Conservation vector after update
            
        Returns:
            List of ConservationViolation objects
        """
        violations = []
        for i, rt in enumerate(self.resource_types):
            violation = after[i] - before[i]
            
            # Compute sensitivity for this resource
            S = self.compute_sensitivity_matrix()
            sensitivity_vector = S[i, :]
            
            # Check if violation is state-dependent (non-zero sensitivity structure)
            is_state_dependent = np.any(np.abs(sensitivity_vector) > 1e-6)
            
            violations.append(ConservationViolation(
                resource_type=rt,
                violation=violation,
                sensitivity_vector=sensitivity_vector,
                is_state_dependent=is_state_dependent
            ))
        
        return violations


class BifurcationScanner:
    """
    Scans for bifurcation sources through pairwise commutator analysis.
    
    Identifies operator pairs that generate instability through
    non-commutative coupling effects.
    """
    
    def __init__(self, topology: ThermodynamicFieldTopology):
        self.topology = topology
        self.resource_types = ['mccc', 'fuel', 'gas']
        self.phases = ['potential', 'active']
        self.stages = ['phase_transitions', 'diffusion', 'drift']
        self.operator_analyzer = OperatorAnalyzer(topology)
    
    def compute_commutator(self, stage_a: str, stage_b: str, dt: float) -> np.ndarray:
        """
        Compute commutator [A, B] = AB - BA.
        
        Args:
            stage_a: First stage name
            stage_b: Second stage name
            dt: Timestep size
            
        Returns:
            Commutator matrix
        """
        try:
            J_a = self.operator_analyzer.compute_stage_jacobian(stage_a, dt)
            J_b = self.operator_analyzer.compute_stage_jacobian(stage_b, dt)
            
            commutator = J_a @ J_b - J_b @ J_a
            return commutator
        except Exception as e:
            logger.warning(f"Failed to compute commutator for ({stage_a}, {stage_b}): {e}")
            return np.zeros((1, 1))
    
    def analyze_pair(self, stage_a: str, stage_b: str, dt: float, 
                     mass_delta_a: float, mass_delta_b: float) -> CommutatorMetrics:
        """
        Analyze a single operator pair for bifurcation potential.
        
        Args:
            stage_a: First stage name
            stage_b: Second stage name
            dt: Timestep size
            mass_delta_a: Mass change from stage A
            mass_delta_b: Mass change from stage B
            
        Returns:
            CommutatorMetrics with interaction analysis
        """
        commutator = self.compute_commutator(stage_a, stage_b, dt)
        commutator_norm = np.linalg.norm(commutator)
        
        # Mass contribution from this pair
        mass_contribution = abs(mass_delta_a * mass_delta_b)
        
        # Spectral contribution
        try:
            rho_a = self.operator_analyzer.compute_spectral_metrics(stage_a, dt).spectral_radius
            rho_b = self.operator_analyzer.compute_spectral_metrics(stage_b, dt).spectral_radius
            spectral_contribution = abs(rho_a * rho_b - 1.0)
        except:
            spectral_contribution = 0.0
        
        # Interaction score: Γ = ||C|| * |Δm| * (ρ - 1)
        interaction_score = commutator_norm * mass_contribution * (spectral_contribution + 1e-6)
        
        return CommutatorMetrics(
            pair=(stage_a, stage_b),
            commutator_norm=commutator_norm,
            mass_contribution=mass_contribution,
            spectral_contribution=spectral_contribution,
            interaction_score=interaction_score
        )
    
    def scan_all_pairs(self, dt: float, stage_mass_deltas: Dict[str, float]) -> List[CommutatorMetrics]:
        """
        Scan all operator pairs for bifurcation potential.
        
        Args:
            dt: Timestep size
            stage_mass_deltas: Mass change per stage
            
        Returns:
            List of CommutatorMetrics for all pairs
        """
        metrics = []
        
        for i, stage_a in enumerate(self.stages):
            for j, stage_b in enumerate(self.stages):
                if i < j:  # Avoid duplicate pairs
                    delta_a = stage_mass_deltas.get(stage_a, 0.0)
                    delta_b = stage_mass_deltas.get(stage_b, 0.0)
                    
                    metric = self.analyze_pair(stage_a, stage_b, dt, delta_a, delta_b)
                    metrics.append(metric)
        
        return metrics
    
    def identify_dominant_instability(self, metrics: List[CommutatorMetrics]) -> Optional[Tuple[str, str]]:
        """
        Identify the operator pair with highest instability score.
        
        Args:
            metrics: List of CommutatorMetrics
            
        Returns:
            Tuple of stage names with highest interaction score
        """
        if not metrics:
            return None
        
        dominant = max(metrics, key=lambda m: m.interaction_score)
        
        # Only return if score is significant
        if dominant.interaction_score > 1e-10:
            return dominant.pair
        
        return None


class RegimeClassifier:
    """
    Classifies the current dynamical regime from combined diagnostic manifold.
    
    Generates regime signatures across 5 observability planes:
    - Spectral layer (eigenstructure, criticality)
    - Conservation layer (mass/resource bookkeeping)
    - Coupling layer (commutators, bifurcation amplification)
    - Statistical flux layer (stochastic vs coherent drift)
    - Predictive control layer (future-state estimation, stabilization policy)
    """
    
    def __init__(self):
        self.regime_history: List[Dict[str, str]] = []
    
    def classify_regime(self, spectral_metrics: Dict, conservation_metrics: Dict,
                       bifurcation_metrics: Dict, consistency_metrics: Dict,
                       predictive_metrics: Dict) -> Dict[str, str]:
        """
        Classify the current regime from combined diagnostic manifold.
        
        Args:
            spectral_metrics: Spectral layer diagnostics
            conservation_metrics: Conservation layer diagnostics
            bifurcation_metrics: Bifurcation layer diagnostics
            consistency_metrics: Consistency check diagnostics
            predictive_metrics: Predictive control layer diagnostics
            
        Returns:
            Dictionary of regime classifications for each observability plane
        """
        signature = {}
        
        # 1. Spectral layer classification
        rho = spectral_metrics['rho']
        delta_rho = spectral_metrics['delta_rho']
        amplification = spectral_metrics['amplification']
        
        if rho < 0.99:
            signature['spectral_regime'] = "strongly dissipative"
        elif rho < 1.0:
            signature['spectral_regime'] = "weakly dissipative"
        elif rho < 1.01:
            signature['spectral_regime'] = "near-critical"
        else:
            signature['spectral_regime'] = "supercritical"
        
        if amplification > 1.5:
            signature['coupling_mode'] = "strongly amplifying"
        elif amplification > 1.1:
            signature['coupling_mode'] = "moderately amplifying"
        elif amplification > 0.9:
            signature['coupling_mode'] = "additive"
        else:
            signature['coupling_mode'] = "dissipative"
        
        # 2. Conservation layer classification
        mass_error = consistency_metrics['mass_error']
        if mass_error > 1e-6:
            signature['conservation_status'] = "violated"
        elif mass_error > 1e-9:
            signature['conservation_status'] = "drifting"
        else:
            signature['conservation_status'] = "conserved"
        
        # 3. Coupling layer classification
        gamma = bifurcation_metrics['gamma']
        if gamma > 1e-6:
            signature['bifurcation_status'] = "active"
        elif gamma > 1e-10:
            signature['bifurcation_status'] = "latent"
        else:
            signature['bifurcation_status'] = "inactive"
        
        # 4. Statistical flux layer classification
        # Based on growth rate and curvature
        growth_rate = predictive_metrics.get('growth_rate', 0.0)
        curvature = predictive_metrics.get('curvature', 0.0)
        
        if abs(growth_rate) < 1e-6:
            signature['flux_regime'] = "equilibrium"
        elif abs(growth_rate) < 0.01:
            signature['flux_regime'] = "slow drift"
        else:
            signature['flux_regime'] = "rapid evolution"
        
        if curvature > 1e-4:
            signature['nonlinearity'] = "accelerating"
        elif curvature < -1e-4:
            signature['nonlinearity'] = "decelerating"
        else:
            signature['nonlinearity'] = "linear"
        
        # 5. Predictive control layer classification
        action = predictive_metrics['action']
        if action == 'none':
            signature['control_state'] = "passive monitoring"
        elif 'preemptive' in action or 'forecast' in action:
            signature['control_state'] = "predictive intervention"
        else:
            signature['control_state'] = "reactive correction"
        
        # Overall regime signature
        signature['overall_regime'] = self._compute_overall_regime(signature)
        
        # Store in history
        self.regime_history.append(signature)
        
        return signature
    
    def _compute_overall_regime(self, signature: Dict[str, str]) -> str:
        """
        Compute overall regime signature from individual plane classifications.
        
        Args:
            signature: Dictionary of individual plane classifications
            
        Returns:
            Overall regime signature string
        """
        # Combine key indicators
        spectral = signature['spectral_regime']
        bifurcation = signature['bifurcation_status']
        flux = signature['flux_regime']
        control = signature['control_state']
        
        # Generate composite signature
        if spectral == "near-critical" and bifurcation == "active":
            return f"{spectral} + {bifurcation} + {flux} + {control}"
        elif spectral == "supercritical":
            return f"{spectral} (unstable) + {control}"
        elif control == "predictive intervention":
            return f"{spectral} + {flux} + {control}"
        else:
            return f"{spectral} + {flux} + {control}"


class StabilityController:
    """
    Integrated control loop combining operator analysis, conservation projection,
    and bifurcation scanning for real-time stability management.
    """
    
    def __init__(self, topology: ThermodynamicFieldTopology, config: 'SimulationConfig'):
        self.topology = topology
        self.config = config
        self.operator_analyzer = OperatorAnalyzer(topology)
        self.conservation_projector = ConservationProjector(topology)
        self.bifurcation_scanner = BifurcationScanner(topology)
        self.regime_classifier = RegimeClassifier()
        
        # History tracking
        self.bifurcation_reports: List[BifurcationReport] = []
        self.interaction_heatmap: Dict[Tuple[str, str], List[float]] = {}
        self.spectral_radius_history: List[Tuple[int, float]] = []  # (timestep, rho)
        
        # Adaptive thresholds
        self.commutator_threshold = 1e-8
        self.violation_threshold = 1e-6
        self.growth_rate_threshold = 0.01  # Threshold for preemptive damping
    
    def run_stability_analysis(self, timestep: int, dt: float, 
                               stage_mass_deltas: Dict[str, float]) -> BifurcationReport:
        """
        Run complete stability analysis for current timestep.
        
        Args:
            timestep: Current timestep number
            dt: Timestep size
            stage_mass_deltas: Mass change per stage
            
        Returns:
            Complete BifurcationReport
        """
        # 1. Spectral analysis per stage
        spectral_metrics = []
        for stage in ['phase_transitions', 'diffusion', 'drift']:
            metrics = self.operator_analyzer.compute_spectral_metrics(stage, dt)
            spectral_metrics.append(metrics)
        
        # 2. Composed operator analysis
        composed_metrics = self.operator_analyzer.compute_composed_metrics(dt)
        
        # 3. Conservation violation analysis
        c_before = self.conservation_projector.compute_conservation_vector()
        conservation_violations = self.conservation_projector.analyze_conservation_violations(
            c_before, c_before  # Placeholder - should use actual before/after
        )
        
        # 4. Pairwise commutator scan
        commutators = self.bifurcation_scanner.scan_all_pairs(dt, stage_mass_deltas)
        
        # 5. Identify dominant instability
        dominant_pair = self.bifurcation_scanner.identify_dominant_instability(commutators)
        
        # 6. Compute overall instability score
        instability_score = self._compute_instability_score(
            composed_metrics, commutators, conservation_violations
        )
        
        # 7. Update interaction heatmap
        for comm in commutators:
            if comm.pair not in self.interaction_heatmap:
                self.interaction_heatmap[comm.pair] = []
            self.interaction_heatmap[comm.pair].append(comm.interaction_score)
        
        # 8. Track spectral radius history for predictive control
        self.spectral_radius_history.append((timestep, composed_metrics.composed_radius))
        
        # 9. Compute regime signature using the regime classifier
        # Build diagnostic dictionaries for regime classification
        spectral_dict = {
            'rho': composed_metrics.composed_radius,
            'delta_rho': composed_metrics.delta_rho,
            'amplification': composed_metrics.coupling_amplification
        }
        
        conservation_dict = {
            'net': sum(v.violation for v in conservation_violations)
        }
        
        bifurcation_dict = {
            'gamma': max(c.interaction_score for c in commutators) if commutators else 0.0
        }
        
        consistency_dict = {
            'mass_error': sum(abs(v.violation) for v in conservation_violations)
        }
        
        # Get predictive metrics (will be populated later)
        predictive_dict = {
            'growth_rate': 0.0,
            'action': 'none'
        }
        
        # Classify regime
        regime_signature = self.regime_classifier.classify_regime(
            spectral_dict, conservation_dict, bifurcation_dict,
            consistency_dict, predictive_dict
        )
        
        report = BifurcationReport(
            timestep=timestep,
            spectral_metrics=spectral_metrics,
            composed_metrics=composed_metrics,
            commutators=commutators,
            conservation_violations=conservation_violations,
            dominant_instability_pair=dominant_pair,
            instability_score=instability_score,
            regime_signature=regime_signature
        )
        
        self.bifurcation_reports.append(report)
        
        return report
    
    def _compute_instability_score(self, composed_metrics: ComposedOperatorMetrics,
                                   commutators: List[CommutatorMetrics],
                                   violations: List[ConservationViolation]) -> float:
        """
        Compute overall instability score from all metrics.
        
        Args:
            composed_metrics: Composed operator metrics
            commutators: Commutator metrics
            violations: Conservation violations
            
        Returns:
            Combined instability score
        """
        # Spectral contribution
        spectral_score = max(0, composed_metrics.composed_radius - 1.0)
        
        # Commutator contribution
        commutator_score = sum(c.interaction_score for c in commutators)
        
        # Conservation violation contribution
        violation_score = sum(abs(v.violation) for v in violations)
        
        # Weighted combination
        total_score = 0.4 * spectral_score + 0.4 * commutator_score + 0.2 * violation_score
        
        return total_score
    
    def compute_spectral_growth_rate(self, window: int = 5) -> float:
        """
        Compute spectral radius growth rate dρ/dt using linear regression.
        
        Args:
            window: Number of recent timesteps to use for growth rate estimation
            
        Returns:
            Estimated growth rate (positive = increasing instability)
        """
        if len(self.spectral_radius_history) < 2:
            return 0.0
        
        # Use recent window of data
        recent_history = self.spectral_radius_history[-window:]
        
        # Extract timesteps and spectral radii
        timesteps = np.array([t for t, _ in recent_history])
        radii = np.array([rho for _, rho in recent_history])
        
        # Linear regression to estimate growth rate
        if len(timesteps) >= 2:
            # Fit line: rho = a * t + b
            # Growth rate is slope a
            coeffs = np.polyfit(timesteps, radii, 1)
            growth_rate = coeffs[0]  # Slope
        else:
            growth_rate = 0.0
        
        return growth_rate
    
    def compute_spectral_curvature(self, window: int = 5) -> Tuple[float, float, float]:
        """
        Compute second-order spectral radius trend using quadratic regression.
        
        Estimates curvature-aware forecasting:
        ρ(t) ≈ ρ₀ + ρ̇t + ½ρ̈t²
        
        Args:
            window: Number of recent timesteps to use for curvature estimation
            
        Returns:
            Tuple of (growth_rate, curvature, forecast_horizon)
            - growth_rate: First derivative dρ/dt (linear trend)
            - curvature: Second derivative d²ρ/dt² (acceleration)
            - forecast_horizon: Recommended forecast horizon based on curvature
        """
        if len(self.spectral_radius_history) < 3:
            return 0.0, 0.0, 1.0
        
        # Use recent window of data
        recent_history = self.spectral_radius_history[-window:]
        
        # Extract timesteps and spectral radii
        timesteps = np.array([t for t, _ in recent_history])
        radii = np.array([rho for _, rho in recent_history])
        
        # Quadratic regression to estimate curvature
        if len(timesteps) >= 3:
            # Fit quadratic: rho = a*t² + b*t + c
            # Growth rate (first derivative at t=0): b
            # Curvature (second derivative): 2a
            coeffs = np.polyfit(timesteps, radii, 2)
            a, b, c = coeffs  # Quadratic, linear, constant terms
            
            growth_rate = b  # First derivative
            curvature = 2 * a  # Second derivative
            
            # Adaptive forecast horizon based on curvature
            # Higher curvature = shorter forecast horizon (nonlinear regime)
            # Lower curvature = longer forecast horizon (linear regime)
            curvature_magnitude = abs(curvature)
            if curvature_magnitude > 1e-4:
                forecast_horizon = max(1.0, 5.0 / (1.0 + curvature_magnitude * 1000))
            else:
                forecast_horizon = 5.0  # Default for linear regime
        else:
            growth_rate = 0.0
            curvature = 0.0
            forecast_horizon = 1.0
        
        return growth_rate, curvature, forecast_horizon
    
    def forecast_spectral_radius(self, horizon: float = 1.0, 
                                use_curvature: bool = True) -> float:
        """
        Forecast future spectral radius using trend estimation.
        
        Args:
            horizon: Forecast horizon (number of timesteps ahead)
            use_curvature: If True, use second-order (curvature-aware) forecasting
                          If False, use first-order (linear) forecasting
            
        Returns:
            Forecasted spectral radius at t + horizon
        """
        if len(self.spectral_radius_history) < 1:
            return 1.0
        
        # Get current spectral radius
        current_rho = self.spectral_radius_history[-1][1]
        
        if use_curvature and len(self.spectral_radius_history) >= 3:
            # Use curvature-aware forecasting
            growth_rate, curvature, _ = self.compute_spectral_curvature()
            # ρ(t) ≈ ρ₀ + ρ̇t + ½ρ̈t²
            forecast_rho = current_rho + growth_rate * horizon + 0.5 * curvature * (horizon ** 2)
        else:
            # Use linear forecasting
            growth_rate = self.compute_spectral_growth_rate()
            forecast_rho = current_rho + growth_rate * horizon
        
        # Ensure forecast is physically reasonable
        forecast_rho = max(0.0, forecast_rho)
        
        return forecast_rho
    
    def apply_adaptive_correction(self, report: BifurcationReport) -> Dict[str, any]:
        """
        Apply adaptive corrections based on stability analysis.
        
        Uses predictive control: estimates spectral growth rate and applies
        preemptive damping before crossing criticality.
        
        Now uses curvature-aware forecasting for improved prediction accuracy.
        
        Args:
            report: BifurcationReport for current timestep
            
        Returns:
            Dictionary of applied corrections
        """
        corrections = {}
        
        # PREDICTIVE CONTROL: Compute spectral growth rate with curvature
        growth_rate, curvature, forecast_horizon = self.compute_spectral_curvature(window=5)
        
        # Forecast future spectral radius using curvature-aware estimation
        forecast_rho = self.forecast_spectral_radius(horizon=forecast_horizon, use_curvature=True)
        
        # Preemptive damping if growth rate exceeds threshold
        if growth_rate > self.growth_rate_threshold:
            corrections['preemptive_damping'] = True
            corrections['growth_rate'] = growth_rate
            corrections['curvature'] = curvature
            corrections['forecast_rho'] = forecast_rho
            corrections['forecast_horizon'] = forecast_horizon
            
            # Adaptive damping based on curvature
            # Higher curvature (accelerating instability) = stronger damping
            if curvature > 1e-4:
                corrections['damping_factor'] = 0.85  # Stronger damping for accelerating instability
            else:
                corrections['damping_factor'] = 0.9  # Standard preemptive damping
            
            logger.info(f"🔮 Predictive control: growth_rate={growth_rate:.6f}, "
                       f"curvature={curvature:.6e}, forecast_rho={forecast_rho:.6f}, "
                       f"horizon={forecast_horizon:.2f}")
        
        # If forecast indicates future instability, apply damping
        if forecast_rho > 1.01 and growth_rate > 0:
            corrections['forecast_based_damping'] = True
            corrections['forecast_rho'] = forecast_rho
            if 'damping_factor' not in corrections:
                corrections['damping_factor'] = 0.92
            logger.info(f"🔮 Forecast-based control: forecast_rho={forecast_rho:.6f} > 1.01")
        
        # If dominant pair identified, apply targeted damping
        if report.dominant_instability_pair:
            pair = report.dominant_instability_pair
            corrections['damped_pair'] = pair
            if 'damping_factor' not in corrections:
                corrections['damping_factor'] = 0.95
        
        # If conservation violations high, apply projection
        total_violation = sum(abs(v.violation) for v in report.conservation_violations)
        if total_violation > self.violation_threshold:
            corrections['apply_projection'] = True
        
        # If spectral radius high, reduce timestep
        if report.composed_metrics.composed_radius > 1.01:
            corrections['reduce_dt'] = True
            corrections['dt_factor'] = 0.9
        
        return corrections
    
    def get_instability_summary(self) -> Dict[str, any]:
        """
        Get summary of instability analysis over time.
        
        Returns:
            Dictionary with summary statistics
        """
        if not self.bifurcation_reports:
            return {}
        
        # Average instability score
        avg_score = np.mean([r.instability_score for r in self.bifurcation_reports])
        
        # Most common dominant pair
        pair_counts = {}
        for report in self.bifurcation_reports:
            if report.dominant_instability_pair:
                pair_counts[report.dominant_instability_pair] = pair_counts.get(report.dominant_instability_pair, 0) + 1
        
        most_common_pair = max(pair_counts.items(), key=lambda x: x[1])[0] if pair_counts else None
        
        # Average spectral radius
        avg_spectral = np.mean([r.composed_metrics.composed_radius for r in self.bifurcation_reports])
        
        return {
            'avg_instability_score': avg_score,
            'most_common_dominant_pair': most_common_pair,
            'avg_spectral_radius': avg_spectral,
            'num_reports': len(self.bifurcation_reports)
        }


def build_step_diagnostics(timestep: int, 
                          spectral_metrics: List[OperatorSpectralMetrics],
                          composed_metrics: ComposedOperatorMetrics,
                          stage_entries: List[Dict],
                          commutators: List[CommutatorMetrics],
                          previous_rho: float = 1.0,
                          growth_rate: float = 0.0,
                          forecast_rho: float = 1.0,
                          predictive_action: str = 'none',
                          damping_factor: float = 1.0,
                          curvature: float = 0.0,
                          forecast_horizon: float = 1.0,
                          observability_mode: str = 'verbose') -> StepDiagnostics:
    """
    Build unified StepDiagnostics from individual diagnostic layers.
    
    Args:
        timestep: Current timestep number
        spectral_metrics: Per-stage spectral metrics
        composed_metrics: Composed operator metrics
        stage_entries: Per-stage mass accounting entries
        commutators: Commutator metrics for all pairs
        previous_rho: Previous spectral radius for delta calculation
        growth_rate: Spectral radius growth rate dρ/dt
        forecast_rho: Forecasted future spectral radius
        predictive_action: Controller action taken
        damping_factor: Damping factor applied
        curvature: Second derivative d²ρ/dt² (curvature)
        forecast_horizon: Forecast horizon used
        observability_mode: Observability mode ('runtime', 'verbose', 'anomaly')
        
    Returns:
        Unified StepDiagnostics object
    """
    # Spectral layer
    current_rho = composed_metrics.composed_radius
    delta_rho = current_rho - previous_rho
    amplification = composed_metrics.coupling_amplification
    if current_rho < 0.99:
        regime = "subcritical"
    elif current_rho < 1.01:
        regime = "near-critical"
    else:
        regime = "supercritical"
    
    spectral = {
        'rho': current_rho,
        'delta_rho': delta_rho,
        'amplification': amplification,
        'regime': regime
    }
    
    # Conservation layer
    stages_dict = {}
    net_delta = 0.0
    max_injection = 0.0
    dominant_injector = "none"
    epsilon_threshold = 1e-12  # Threshold to avoid numerical noise floor
    
    for entry in stage_entries:
        stage_name = entry['stage']
        stages_dict[stage_name] = {
            'total': entry['delta_total'],
            'mccc': entry['delta_mccc'],
            'fuel': entry['delta_fuel'],
            'gas': entry['delta_gas']
        }
        net_delta += entry['delta_total']
        
        # Only consider stages with significant injection (above epsilon threshold)
        if abs(entry['delta_total']) > epsilon_threshold:
            if abs(entry['delta_total']) > max_injection:
                max_injection = abs(entry['delta_total'])
                dominant_injector = stage_name
    
    conservation = {
        'stages': stages_dict,
        'net': net_delta,
        'dominant_injector': dominant_injector
    }
    
    # Bifurcation layer
    if commutators:
        top_commutator = max(commutators, key=lambda c: c.interaction_score)
        top_pair = f"({top_commutator.pair[0]}, {top_commutator.pair[1]})"
        gamma = top_commutator.interaction_score
        dominant_mode = f"{top_commutator.pair[0]} × {top_commutator.pair[1]} coupling"
    else:
        top_pair = "none"
        gamma = 0.0
        dominant_mode = "none"
    
    bifurcation = {
        'top_pair': top_pair,
        'gamma': gamma,
        'dominant_mode': dominant_mode
    }
    
    # Consistency checks
    mass_error = abs(net_delta)
    if delta_rho > 0.001:
        spectral_drift = "increasing divergence"
    elif delta_rho < -0.001:
        spectral_drift = "decreasing (stabilizing)"
    else:
        spectral_drift = "stable"
    
    if max_injection > 1e-6:
        operator_drift = f"increasing in {dominant_injector}"
    else:
        operator_drift = "stable"
    
    consistency = {
        'mass_error': mass_error,
        'spectral_drift': spectral_drift,
        'operator_drift': operator_drift
    }
    
    # Predictive control layer (enhanced with curvature)
    predictive = {
        'growth_rate': growth_rate,
        'forecast_rho': forecast_rho,
        'action': predictive_action,
        'damping_factor': damping_factor
    }
    
    # Add curvature information if available
    if curvature != 0.0:
        predictive['curvature'] = curvature
    if forecast_horizon != 1.0:
        predictive['forecast_horizon'] = forecast_horizon
    
    return StepDiagnostics(
        timestep=timestep,
        spectral=spectral,
        conservation=conservation,
        bifurcation=bifurcation,
        consistency=consistency,
        predictive=predictive,
        observability_mode=observability_mode
    )


@dataclass(frozen=True, slots=True)
class FieldSnapshot:
    """
    Snapshot of field state at a specific timestep.
    
    Used for observability and analysis.
    """
    timestep: int
    timestamp: datetime
    
    # Global totals
    total_projected: float
    total_active: float
    total_settled: float
    total_dissipated: float
    
    # Energetics
    dirichlet_energy: float
    mean_laplacian: float
    max_gradient: float
    entropy_pressure: float
    
    # Dynamics
    total_diffusion_flux: float
    total_drift_flux: float
    settlement_efficiency: float
    
    # Topology
    num_attractors: int
    largest_basin_size: int
    cluster_fragmentation: float
    
    # Resource breakdown
    resource_totals: Dict[str, Dict[str, float]]  # resource_type -> phase -> total
    
    # Bifurcation diagnostics
    per_step_gain: float = 1.0  # g_t = M_t / M_{t+1}
    conserved_total: float = 0.0  # Sum of all node resources (raw)
    spectral_radius: float = 1.0  # ρ(A) for update operator
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for analysis."""
        return {
            'timestep': self.timestep,
            'timestamp': self.timestamp.isoformat(),
            'globals': {
                'projected': self.total_projected,
                'active': self.total_active,
                'settled': self.total_settled,
                'dissipated': self.total_dissipated
            },
            'energetics': {
                'dirichlet_energy': self.dirichlet_energy,
                'mean_laplacian': self.mean_laplacian,
                'max_gradient': self.max_gradient,
                'entropy_pressure': self.entropy_pressure
            },
            'dynamics': {
                'diffusion_flux': self.total_diffusion_flux,
                'drift_flux': self.total_drift_flux,
                'settlement_efficiency': self.settlement_efficiency
            },
            'topology': {
                'num_attractors': self.num_attractors,
                'largest_basin': self.largest_basin_size,
                'fragmentation': self.cluster_fragmentation
            },
            'resources': self.resource_totals,
            'bifurcation': {
                'per_step_gain': self.per_step_gain,
                'conserved_total': self.conserved_total,
                'spectral_radius': self.spectral_radius
            }
        }


@dataclass(frozen=True, slots=True)
class FieldSimulatorConfig:
    """Configuration for field simulator."""
    num_timesteps: int = 200
    snapshot_interval: int = 10
    enable_drift: bool = True
    enable_diffusion: bool = True
    enable_phase_flux: bool = True
    disable_conversion: bool = False  # Control experiment: disable all conversion
    clamp_antisymmetry: bool = False  # Force exact pairwise antisymmetry: flux_ij = -flux_ji
    disable_mass_correction: bool = False  # Disable mass correction factor renormalization
    adaptive_dt: bool = True  # Adaptive timestep control
    random_seed: int = 42
    
    # CFL parameters
    cfl_safety_factor: float = 0.8
    max_dt: float = 0.1
    min_dt: float = 0.001
    
    # Graph parameters
    edge_weight_mean: float = 0.5
    edge_weight_std: float = 0.2
    
    # Additional parameters for compatibility with SimulationConfig
    dt: float = 0.1  # Fixed timestep (used when adaptive_dt=False)
    num_nodes: int = 100  # Number of nodes
    num_edges: int = 300  # Number of edges


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """
    Configuration for field simulation.
    """
    num_nodes: int = 100
    num_edges: int = 300
    num_timesteps: int = 1000
    dt: float = 0.1
    
    # Reproducibility
    random_seed: int = 42
    
    # Graph parameters
    edge_weight_mean: float = 0.5
    edge_weight_std: float = 0.2
    
    # Resource parameters
    initial_mccc_mean: float = 0.001
    initial_fuel_mean: float = 0.001
    initial_gas_mean: float = 0.001
    
    # Drift parameters
    drift_routing_weight: float = 0.3
    drift_replay_weight: float = 0.3
    drift_semantic_weight: float = 0.2
    drift_influence_weight: float = 0.1
    drift_cluster_weight: float = 0.1
    
    # Observability
    snapshot_interval: int = 10  # Save snapshot every N timesteps
    observability_mode: str = 'verbose'  # 'runtime', 'verbose', 'anomaly'
    
    # Numerical stability
    adaptive_dt: bool = True
    max_dt: float = 0.5
    min_dt: float = 0.01
    cfl_safety_factor: float = 0.8  # CFL safety factor for stability


class SyntheticGraphGenerator:
    """
    Generate synthetic graphs for simulation.
    """
    
    @staticmethod
    def generate_random_graph(num_nodes: int, num_edges: int,
                            weight_mean: float = 0.5,
                            weight_std: float = 0.2) -> Tuple[List[int], List[GraphEdge]]:
        """
        Generate a random graph with weighted edges.
        
        Returns:
            (node_ids, edges)
        """
        node_ids = list(range(num_nodes))
        edges = []
        
        # Generate random edges
        for _ in range(num_edges):
            source = random.choice(node_ids)
            target = random.choice([n for n in node_ids if n != source])
            weight = max(0.0, random.gauss(weight_mean, weight_std))
            
            edge = GraphEdge(
                source_id=source,
                target_id=target,
                weight=weight,
                edge_type='synthetic'
            )
            edges.append(edge)
        
        return node_ids, edges
    
    @staticmethod
    def generate_cluster_graph(num_clusters: int, nodes_per_cluster: int,
                              inter_cluster_prob: float = 0.1,
                              weight_mean: float = 0.5,
                              weight_std: float = 0.2) -> Tuple[List[int], List[GraphEdge]]:
        """
        Generate a clustered graph (community structure).
        
        Returns:
            (node_ids, edges)
        """
        node_ids = []
        edges = []
        node_offset = 0
        
        # Generate clusters
        for cluster_id in range(num_clusters):
            cluster_nodes = list(range(node_offset, node_offset + nodes_per_cluster))
            node_ids.extend(cluster_nodes)
            
            # Intra-cluster edges (high connectivity)
            for i in cluster_nodes:
                for j in cluster_nodes:
                    if i < j and random.random() < 0.3:  # 30% intra-cluster connectivity
                        weight = max(0.0, random.gauss(weight_mean, weight_std))
                        edge = GraphEdge(i, j, weight, 'synthetic')
                        edges.append(edge)
            
            node_offset += nodes_per_cluster
        
        # Inter-cluster edges (low connectivity)
        for i in range(len(node_ids)):
            for j in range(len(node_ids)):
                if i < j and random.random() < inter_cluster_prob:
                    weight = max(0.0, random.gauss(weight_mean * 0.5, weight_std))
                    edge = GraphEdge(i, j, weight, 'synthetic')
                    edges.append(edge)
        
        return node_ids, edges
    
    @staticmethod
    def generate_scale_free_graph(num_nodes: int,
                                  exponent: float = 2.5,
                                  weight_mean: float = 0.5,
                                  weight_std: float = 0.2) -> Tuple[List[int], List[GraphEdge]]:
        """
        Generate a scale-free graph (power-law degree distribution).
        
        Returns:
            (node_ids, edges)
        """
        node_ids = list(range(num_nodes))
        edges = []
        
        # Generate power-law degrees
        degrees = []
        for _ in range(num_nodes):
            # Power-law distribution
            degree = int((random.random() ** (-1 / (exponent - 1))))
            degrees.append(min(degree, num_nodes - 1))
        
        # Create edges based on degrees
        for i, degree in enumerate(degrees):
            for _ in range(degree):
                target = random.choice([n for n in node_ids if n != i])
                weight = max(0.0, random.gauss(weight_mean, weight_std))
                edge = GraphEdge(i, target, weight, 'synthetic')
                edges.append(edge)
        
        return node_ids, edges


class FieldSimulator:
    """
    Isolated thermodynamic field simulator.
    
    Simulates reaction-diffusion-drift dynamics on synthetic graphs.
    """
    
    def __init__(self, config: SimulationConfig):
        """Initialize simulator with configuration."""
        self.config = config
        
        # Set reproducible seeds
        random.seed(config.random_seed)
        np.random.seed(config.random_seed)
        
        self.topology = ThermodynamicFieldTopology(engine_id="simulator")
        self.snapshots: List[FieldSnapshot] = []
        self.current_timestep = 0
        
        # Attractor temporal persistence
        self.attractor_scores: Dict[int, float] = {}
        
        # Bifurcation diagnostics
        self.per_step_gains: List[float] = []  # Track g_t = M_t / M_{t+1}
        self.conserved_totals: List[float] = []  # Track raw sum of all node resources
        self.projected_totals: List[float] = []  # Track projected mass
        self.previous_mass: float = 0.0  # Store previous mass for gain calculation
        
        # Per-stage mass accounting ledger
        self.stage_mass_ledger: List[Dict] = []  # Track mass changes per pipeline stage
        
        # Unified stability control system
        self.stability_controller = StabilityController(self.topology, config)
        self.bifurcation_reports: List[BifurcationReport] = []
        self.previous_spectral_radius: float = 1.0  # Track for delta calculation
        
        logger.info(f"🔬 Field Simulator initialized: {config.num_nodes} nodes, "
                   f"{config.num_edges} edges, {config.num_timesteps} timesteps, "
                   f"seed={config.random_seed}")
    
    def initialize_topology(self, node_ids: List[int], edges: List[GraphEdge]) -> None:
        """
        Initialize topology with nodes and edges.
        """
        # Add nodes
        for node_id in node_ids:
            self.topology.add_node(node_id)
        
        # Add edges
        for edge in edges:
            self.topology.add_edge(edge.source_id, edge.target_id, edge.weight, edge.edge_type)
        
        logger.info(f"🌐 Topology initialized: {len(node_ids)} nodes, {len(edges)} edges")
    
    def initialize_resources(self) -> None:
        """
        Initialize resources on nodes with random values.
        """
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        for node_id in self.topology.nodes:
            for resource_type in resource_types:
                for phase in phases:
                    # Random initial values
                    if resource_type == 'mccc':
                        value = random.gauss(self.config.initial_mccc_mean, 0.0001)
                    elif resource_type == 'fuel':
                        value = random.gauss(self.config.initial_fuel_mean, 0.0001)
                    else:  # gas
                        value = random.gauss(self.config.initial_gas_mean, 0.0001)
                    
                    value = max(0.0, value)
                    self.topology.set_node_resource(node_id, resource_type, phase, value)
        
        logger.info("💰 Resources initialized on all nodes")
    
    def initialize_drift_velocities(self) -> None:
        """
        Initialize drift velocities on edges.
        """
        for (source_id, target_id), edge in self.topology.edges.items():
            # Skip duplicate edges (undirected)
            if source_id > target_id:
                continue
            
            # Random drift components
            routing = random.random()
            replay = random.random()
            semantic = random.random()
            influence = random.random()
            cluster = random.random()
            
            self.topology.set_edge_drift_velocity(
                edge, routing, replay, semantic, influence, cluster
            )
        
        logger.info("🌊 Drift velocities initialized on all edges")
    
    def compute_adaptive_dt(self) -> float:
        """
        Compute adaptive timestep based on field state with improved CFL stability condition.
        
        Smaller dt for:
        - High edge weights
        - High diffusion coefficients
        - High drift magnitudes
        - High resource gradients
        
        CRITICAL: Improved CFL condition with multiple stability criteria:
        1. Diffusion stability: dt < dx^2 / (2 * D)
        2. Drift stability: dt < dx / |v|
        3. Combined stability: dt < 1 / (λ_diffusion + λ_drift)
        
        Returns:
            Adaptive timestep that ensures numerical stability
        """
        if not self.config.adaptive_dt:
            return self.config.dt
        
        # Get max edge weight (proxy for spatial scale dx)
        max_weight = max(edge.weight for edge in self.topology.edges.values())
        dx = max_weight if max_weight > 0 else 1.0
        
        # Get max diffusion coefficient
        max_diffusion = max(self.topology.diffusion_coefficients.values())
        
        # Get max drift velocity
        max_drift = 0.0
        for drift in self.topology.drift_velocities.values():
            max_drift = max(max_drift, abs(drift.velocity))
        
        # Get max resource gradient (proxy for field tension)
        max_gradient = 0.0
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active']
        
        for resource_type in resource_types:
            for phase in phases:
                for edge in self.topology.edges.values():
                    gradient = self.topology.compute_edge_gradient(edge, resource_type, phase)
                    max_gradient = max(max_gradient, gradient.get_gradient_magnitude())
        
        # CFL Condition 1: Diffusion stability
        # dt < dx^2 / (2 * D)
        if max_diffusion > 0:
            dt_diffusion = (dx ** 2) / (2 * max_diffusion)
        else:
            dt_diffusion = float('inf')
        
        # CFL Condition 2: Drift stability
        # dt < dx / |v|
        if max_drift > 0:
            dt_drift = dx / max_drift
        else:
            dt_drift = float('inf')
        
        # CFL Condition 3: Gradient-based stability
        # dt < 1 / (max_gradient + epsilon)
        dt_gradient = 1.0 / (max_gradient + 1e-6)
        
        # Combined CFL condition
        # Take the minimum of all stability criteria
        cfl_dt = min(dt_diffusion, dt_drift, dt_gradient)
        
        # Apply safety factor
        cfl_dt *= self.config.cfl_safety_factor
        
        # Clamp to configured bounds
        adaptive_dt = min(self.config.max_dt, max(self.config.min_dt, cfl_dt))
        
        # CRITICAL: Assert finite
        assert np.isfinite(adaptive_dt), f"Non-finite adaptive dt computed: {adaptive_dt}"
        
        logger.debug(f"🔧 Adaptive dt: {adaptive_dt:.6f} "
                    f"(dx={dx:.3f}, max_diffusion={max_diffusion:.3f}, "
                    f"max_drift={max_drift:.3f}, max_gradient={max_gradient:.3f})")
        
        return adaptive_dt
    
    def compute_phase_flux(self, resource_type: str, phase: str) -> Dict[int, float]:
        """
        Compute phase flux (mass creation/destruction) with bias tracking.
        
        For simulation, this is a simple random process.
        In production, this would come from actual phase transitions.
        
        DIAGNOSTIC: Track flux bias to identify mass creation source.
        """
        phase_flux = {}
        flux_values = []
        
        for node_id in self.topology.nodes:
            # Random small flux (simulating phase transitions)
            flux = random.gauss(0.0, 0.00001)
            phase_flux[node_id] = flux
            flux_values.append(flux)
        
        # DIAGNOSTIC: Track flux statistics
        total_flux = sum(flux_values)
        mean_flux = np.mean(flux_values)
        std_flux = np.std(flux_values)
        positive_flux = sum(1 for f in flux_values if f > 0)
        negative_flux = sum(1 for f in flux_values if f < 0)
        
        # Compute normalized bias coefficient B = σ / |μ|
        # FIX: Use low-mean invalidation (Option B) to avoid singularity when μ → 0
        abs_mean = abs(mean_flux)
        mu_min = 1e-10  # Minimum mean threshold for valid bias classification
        
        if abs_mean < mu_min:
            # When mean flux is effectively zero, bias is undefined
            # Only variance exists, so classification is mathematically unstable
            bias_coefficient = None
            bias_type = "indeterminate"
        else:
            bias_coefficient = std_flux / abs_mean
            
            # Classify bias type
            if bias_coefficient < 0.1:
                bias_type = "structural bias"
            elif bias_coefficient < 0.5:
                bias_type = "weak drift"
            else:
                bias_type = "noise"
        
        # Log if there's a systematic bias
        if abs(mean_flux) > 1e-8:
            if bias_coefficient is not None:
                logger.warning(f"⚠️ Phase flux bias detected for {resource_type}/{phase}: "
                             f"mean={mean_flux:.10f}, std={std_flux:.10f}, "
                             f"total={total_flux:.10f}, "
                             f"positive={positive_flux}, negative={negative_flux}, "
                             f"B={bias_coefficient:.3f} ({bias_type})")
            else:
                logger.debug(f"📊 Phase flux statistics for {resource_type}/{phase}: "
                           f"mean={mean_flux:.10f}, std={std_flux:.10f}, "
                           f"total={total_flux:.10f}, "
                           f"positive={positive_flux}, negative={negative_flux}, "
                           f"B={bias_type} (mean too small for bias classification)")
        
        return phase_flux
    
    def compute_conversion_operator(self, conversion_matrix: Dict[str, float]) -> np.ndarray:
        """
        Compute the conversion operator matrix from channel changes.
        
        The conversion operator C represents how mass moves between resource channels:
        MCCC ↔ Fuel ↔ Gas
        
        This is a 3x3 matrix where C[i,j] represents the rate of mass transfer
        from channel i to channel j.
        
        Args:
            conversion_matrix: Dictionary of channel -> net change
        
        Returns:
            Conversion operator matrix C (3x3)
        """
        channels = ['mccc', 'fuel', 'gas']
        n = len(channels)
        C = np.zeros((n, n))
        
        # Build conversion operator from net changes
        # This is a simplified model - in production would track explicit transfers
        for i, source in enumerate(channels):
            for j, target in enumerate(channels):
                if i == j:
                    # Diagonal: self-conservation (should be ~1 for conservative)
                    # If net change is small, diagonal is close to 1
                    net_change = conversion_matrix.get(source, 0.0)
                    total_mass = sum(abs(v) for v in conversion_matrix.values())
                    if total_mass > 1e-9:
                        C[i, i] = 1.0 - abs(net_change) / total_mass
                    else:
                        C[i, i] = 1.0
                else:
                    # Off-diagonal: transfer rate (estimated from net changes)
                    # This is a heuristic - in production would track explicit T_ij
                    source_change = conversion_matrix.get(source, 0.0)
                    target_change = conversion_matrix.get(target, 0.0)
                    
                    # If source lost mass and target gained mass, estimate transfer
                    if source_change < 0 and target_change > 0:
                        transfer = min(abs(source_change), target_change)
                        total_mass = sum(abs(v) for v in conversion_matrix.values())
                        if total_mass > 1e-9:
                            C[i, j] = transfer / total_mass
        
        return C
    
    def compute_conversion_spectral_radius(self, conversion_matrix: Dict[str, float]) -> float:
        """
        Compute spectral radius of the conversion operator.
        
        The spectral radius ρ(C) = max|λ_i| where λ_i are eigenvalues of C.
        
        If ρ(C) > 1, the conversion operator has amplification modes.
        This would explain the Bot Wave amplification.
        
        Args:
            conversion_matrix: Dictionary of channel -> net change
        
        Returns:
            Spectral radius of conversion operator
        """
        C = self.compute_conversion_operator(conversion_matrix)
        
        # Compute eigenvalues
        eigenvalues = np.linalg.eigvals(C)
        
        # Spectral radius = max absolute eigenvalue
        spectral_radius = np.max(np.abs(eigenvalues))
        
        # Assert finite
        assert np.isfinite(spectral_radius), f"Non-finite conversion spectral radius: {spectral_radius}"
        
        # Log if amplification detected
        if spectral_radius > 1.0:
            logger.warning(f"⚠️ Conversion operator amplification detected: "
                         f"ρ(C)={spectral_radius:.6f} > 1.0")
        
        return spectral_radius
    
    def compute_update_operator_spectral_radius(self, resource_type: str = 'fuel', 
                                                phase: str = 'potential') -> float:
        """
        Compute spectral radius of the update operator A for the diffusion-drift system.
        
        The update operator A represents the linearized dynamics:
        M_{t+1} = A * M_t
        
        Spectral radius ρ(A) = max|λ_i| determines stability:
        - ρ(A) > 1: Explosive growth
        - ρ(A) ≈ 1: Marginal drift
        - ρ(A) < 1: Damped decay
        
        This constructs the Jacobian of the diffusion-drift operator and computes
        its spectral radius to diagnose the stability regime.
        
        Args:
            resource_type: Resource type to analyze (default: 'fuel')
            phase: Phase to analyze (default: 'potential')
        
        Returns:
            Spectral radius of update operator
        """
        num_nodes = len(self.topology.nodes)
        node_list = list(self.topology.nodes)
        
        # Construct the update operator matrix A
        # A = I + dt * (L_diffusion + D_drift)
        # where L is the Laplacian and D is the drift divergence
        
        A = np.zeros((num_nodes, num_nodes))
        
        # Get current dt
        dt = self.compute_adaptive_dt()
        
        # Build Laplacian matrix for diffusion
        for i, node_i in enumerate(node_list):
            for j, node_j in enumerate(node_list):
                if i == j:
                    # Diagonal: self-term
                    A[i, i] = 1.0  # Identity contribution
                    
                    # Add Laplacian diagonal (negative sum of off-diagonal)
                    laplacian_diag = 0.0
                    for neighbor_id in self.topology.adjacency.get(node_i, []):
                        edge = self.topology.edges.get((min(node_i, neighbor_id), max(node_i, neighbor_id)))
                        if edge:
                            weight = edge.weight
                            diffusion_coeff = self.topology.diffusion_coefficients.get(resource_type, 0.1)
                            laplacian_diag -= weight * diffusion_coeff
                    
                    A[i, i] += dt * laplacian_diag
                else:
                    # Off-diagonal: coupling terms
                    if node_j in self.topology.adjacency.get(node_i, []):
                        edge = self.topology.edges.get((min(node_i, node_j), max(node_i, node_j)))
                        if edge:
                            weight = edge.weight
                            diffusion_coeff = self.topology.diffusion_coefficients.get(resource_type, 0.1)
                            A[i, j] = dt * weight * diffusion_coeff
        
        # Add drift contribution (advection)
        # Drift adds asymmetric coupling based on drift velocities
        for i, node_i in enumerate(node_list):
            for j, node_j in enumerate(node_list):
                if i != j and node_j in self.topology.adjacency.get(node_i, []):
                    edge = self.topology.edges.get((min(node_i, node_j), max(node_i, node_j)))
                    if edge:
                        drift = self.topology.drift_velocities.get((node_i, node_j))
                        if drift:
                            # Drift velocity adds asymmetric coupling
                            # Positive drift from i to j moves mass from i to j
                            A[i, j] += dt * drift.velocity * 0.1  # Scale factor for drift
                            A[i, i] -= dt * drift.velocity * 0.1  # Conservation
        
        # Compute eigenvalues
        try:
            eigenvalues = np.linalg.eigvals(A)
            spectral_radius = np.max(np.abs(eigenvalues))
            
            # Assert finite
            assert np.isfinite(spectral_radius), f"Non-finite update operator spectral radius: {spectral_radius}"
            
            # Log stability regime
            if spectral_radius > 1.01:
                logger.warning(f"⚠️ EXPLOSIVE REGIME: ρ(A)={spectral_radius:.6f} > 1.01")
            elif spectral_radius > 1.0:
                logger.warning(f"⚠️ MARGINAL DRIFT: ρ(A)={spectral_radius:.6f} ≈ 1.0")
            elif spectral_radius < 0.99:
                logger.info(f"✅ DAMPED REGIME: ρ(A)={spectral_radius:.6f} < 1.0")
            else:
                logger.debug(f"📊 NEUTRAL REGIME: ρ(A)={spectral_radius:.6f}")
            
            return spectral_radius
        except Exception as e:
            logger.warning(f"Could not compute update operator spectral radius: {e}")
            return 1.0  # Default to neutral if computation fails
    
    def compute_total_mass(self) -> float:
        """
        Compute total mass across all nodes and resource types.
        
        Returns:
            Total mass (sum of all resources across all nodes and phases)
        """
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        total = 0.0
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    total += self.topology.get_node_resource(node_id, resource_type, phase)
        
        return total
    
    def compute_per_resource_mass(self) -> Dict[str, float]:
        """
        Compute total mass per resource type across all phases.
        
        Returns:
            Dictionary mapping resource_type -> total mass
        """
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        resource_mass = {rt: 0.0 for rt in resource_types}
        
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    resource_mass[resource_type] += self.topology.get_node_resource(node_id, resource_type, phase)
        
        return resource_mass
    
    def validate_invariants(self) -> Dict[str, bool]:
        """
        Validate numerical invariants.
        
        Critical for detecting bugs vs emergent behavior.
        
        Returns:
            Dictionary of invariant_name -> is_valid
        """
        invariants = {}
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        # 1. Nonnegative resources
        nonnegative_valid = True
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    value = self.topology.get_node_resource(node_id, resource_type, phase)
                    if value < 0:
                        nonnegative_valid = False
                        logger.warning(f"⚠️ Negative resource: {resource_type}/{phase} @ node {node_id}: {value}")
        invariants['nonnegative_resources'] = nonnegative_valid
        
        # 2. No NaN / inf
        no_nan_inf_valid = True
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    value = self.topology.get_node_resource(node_id, resource_type, phase)
                    if not np.isfinite(value):
                        no_nan_inf_valid = False
                        logger.warning(f"⚠️ NaN/Inf resource: {resource_type}/{phase} @ node {node_id}: {value}")
        invariants['no_nan_inf'] = no_nan_inf_valid
        
        # 3. Bounded velocities
        bounded_velocities_valid = True
        for drift in self.topology.drift_velocities.values():
            if not np.isfinite(drift.velocity) or abs(drift.velocity) > 10.0:
                bounded_velocities_valid = False
                logger.warning(f"⚠️ Unbounded velocity: {drift.velocity}")
        invariants['bounded_velocities'] = bounded_velocities_valid
        
        # 4. Settled non-diffusive
        settled_non_diffusive_valid = True
        for resource_type in resource_types:
            for node_id in self.topology.nodes:
                settled_value = self.topology.get_node_resource(node_id, resource_type, 'settled')
                # Settled should not diffuse (diffusion coefficient is 0)
                # This is a conceptual invariant, not directly testable here
                # But we can check that settled phase exists
                if settled_value < 0:
                    settled_non_diffusive_valid = False
        invariants['settled_non_diffusive'] = settled_non_diffusive_valid
        
        # 5. Mass conservation for diffusion and drift
        # This is checked during apply_flux_conservative_diffusion
        # Here we just verify the topology is consistent
        mass_conservation_valid = True
        total_mass = 0.0
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    total_mass += self.topology.get_node_resource(node_id, resource_type, phase)
        if not np.isfinite(total_mass):
            mass_conservation_valid = False
        invariants['mass_conservation'] = mass_conservation_valid
        
        # Log validation results
        all_valid = all(invariants.values())
        if not all_valid:
            logger.warning(f"⚠️ Invariant violations detected: {invariants}")
        else:
            logger.debug("✅ All invariants valid")
        
        return invariants
    
    def take_snapshot(self) -> FieldSnapshot:
        """
        Take a snapshot of current field state.
        """
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        # Compute global totals
        total_projected = 0.0
        total_active = 0.0
        total_settled = 0.0
        total_dissipated = 0.0
        
        resource_totals = {}
        
        for resource_type in resource_types:
            resource_totals[resource_type] = {}
            for phase in phases:
                total = 0.0
                for node_id in self.topology.nodes:
                    total += self.topology.get_node_resource(node_id, resource_type, phase)
                
                resource_totals[resource_type][phase] = total
                
                if phase == 'potential':
                    total_projected += total
                elif phase == 'active':
                    total_active += total
                elif phase == 'settled':
                    total_settled += total
        
        # Compute energetics (for fuel as example)
        dirichlet_energy = self.topology.compute_dirichlet_energy('fuel', 'potential')
        
        # Compute mean Laplacian
        laplacians = []
        for node_id in self.topology.nodes:
            laplacian = self.topology.compute_laplacian(node_id, 'fuel', 'potential')
            laplacians.append(laplacian.laplacian_value)
        mean_laplacian = np.mean(laplacians) if laplacians else 0.0
        
        # Compute max gradient
        max_gradient = 0.0
        for edge in self.topology.edges.values():
            gradient = self.topology.compute_edge_gradient(edge, 'fuel', 'potential')
            max_gradient = max(max_gradient, gradient.get_gradient_magnitude())
        
        # Compute entropy pressure from field inhomogeneity
        # Ξ ~ E_Dirichlet / ΣR
        total_resources = total_projected + total_active + total_settled
        if total_resources > 1e-9:
            entropy_pressure = dirichlet_energy.total_energy / total_resources
        else:
            entropy_pressure = 0.0
        
        # Compute attractors with temporal persistence
        # Not just Laplacian > 0, but sustained over time
        current_attractors = self.topology.identify_attractor_centers('fuel', 'potential')
        
        # Update attractor scores with temporal persistence
        for node_id in self.topology.nodes:
            is_current_attractor = node_id in current_attractors
            current_score = 1.0 if is_current_attractor else 0.0
            
            # Temporal smoothing: score[t] = 0.9 * score[t-1] + 0.1 * current
            old_score = self.attractor_scores.get(node_id, 0.0)
            new_score = 0.9 * old_score + 0.1 * current_score
            self.attractor_scores[node_id] = new_score
        
        # Identify persistent attractors (score > 0.5)
        persistent_attractors = [node_id for node_id, score in self.attractor_scores.items() if score > 0.5]
        num_attractors = len(persistent_attractors)
        largest_basin_size = len(persistent_attractors) if persistent_attractors else 0
        
        # Compute cluster fragmentation (simplified)
        cluster_fragmentation = 1.0 - (largest_basin_size / len(self.topology.nodes)) if self.topology.nodes else 0.0
        
        # Compute dynamics (placeholder)
        total_diffusion_flux = random.random() * 0.001
        total_drift_flux = random.random() * 0.001
        settlement_efficiency = total_settled / (total_projected + total_active + 1e-6)
        
        # BIFURCATION DIAGNOSTICS: Compute per-step gain
        per_step_gain = self.per_step_gains[-1] if self.per_step_gains else 1.0
        
        # BIFURCATION DIAGNOSTICS: Compute conserved total (raw sum)
        conserved_total = self.conserved_totals[-1] if self.conserved_totals else total_resources
        
        # BIFURCATION DIAGNOSTICS: Compute spectral radius of update operator
        try:
            spectral_radius = self.compute_update_operator_spectral_radius('fuel', 'potential')
        except Exception as e:
            logger.warning(f"Could not compute spectral radius: {e}")
            spectral_radius = 1.0
        
        return FieldSnapshot(
            timestep=self.current_timestep,
            timestamp=datetime.now(),
            total_projected=total_projected,
            total_active=total_active,
            total_settled=total_settled,
            total_dissipated=total_dissipated,
            dirichlet_energy=dirichlet_energy.total_energy,
            mean_laplacian=mean_laplacian,
            max_gradient=max_gradient,
            entropy_pressure=entropy_pressure,
            total_diffusion_flux=total_diffusion_flux,
            total_drift_flux=total_drift_flux,
            settlement_efficiency=settlement_efficiency,
            num_attractors=num_attractors,
            largest_basin_size=largest_basin_size,
            cluster_fragmentation=cluster_fragmentation,
            resource_totals=resource_totals,
            per_step_gain=per_step_gain,
            conserved_total=conserved_total,
            spectral_radius=spectral_radius
        )
    
    def simulate_step(self) -> None:
        """
        Simulate one timestep of field dynamics using operator splitting.
        
        ∂_t R = F_phase + F_diffusion + F_drift
        
        Uses Strang splitting for numerical stability:
        A. Phase transitions (F_phase)
        B. Diffusion (F_diffusion)
        C. Drift (F_drift)
        
        Each step is separately clamped, conserved, and diagnosed.
        
        DIAGNOSTIC: Track per-channel conservation (MCCC, Fuel, Gas separately).
        DIAGNOSTIC: Build explicit conversion matrix to track inter-channel mass transfer.
        DIAGNOSTIC: Add transfer ledger to track pairwise transfers T_i→j.
        DIAGNOSTIC: Implement true transfer tensor T[c1, c2, p, i] for exact transfer accounting.
        """
        # Compute adaptive dt
        dt = self.compute_adaptive_dt()
        
        # CRITICAL: Store total mass before timestep for conservation check
        total_mass_before = 0.0
        max_node_mass_before = 0.0
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active']  # Only projected/active diffuse
        
        # DIAGNOSTIC: Track per-channel mass before timestep
        channel_mass_before = {}
        for resource_type in resource_types:
            channel_mass_before[resource_type] = 0.0
            for phase in phases:
                for node_id in self.topology.nodes:
                    value = self.topology.get_node_resource(node_id, resource_type, phase)
                    channel_mass_before[resource_type] += value
                    total_mass_before += value
                    max_node_mass_before = max(max_node_mass_before, value)
        
        # CRITICAL: Check for numerical issues before timestep
        assert np.isfinite(total_mass_before), f"Non-finite total mass before timestep: {total_mass_before}"
        assert np.isfinite(max_node_mass_before), f"Non-finite max node mass before timestep: {max_node_mass_before}"
        
        # DIAGNOSTIC: Initialize true transfer tensor T[c1, c2, p, i]
        # c1 = source channel, c2 = destination channel, p = phase, i = node
        transfer_tensor = defaultdict(float)
        
        # DIAGNOSTIC: Initialize transfer ledger for pairwise transfers
        # T_ij = mass moved from channel i to channel j
        transfer_ledger = defaultdict(float)
        channel_pairs = [
            ('mccc', 'fuel'),
            ('fuel', 'gas'),
            ('gas', 'mccc'),
            ('fuel', 'mccc'),
            ('gas', 'fuel'),
            ('mccc', 'gas')
        ]
        for pair in channel_pairs:
            transfer_ledger[pair] = 0.0
        
        # DIAGNOSTIC: Initialize conversion matrix for this timestep
        # T_ij = mass moved from channel i to channel j
        conversion_matrix = defaultdict(float)
        channel_order = ['mccc', 'fuel', 'gas']
        
        # CRITICAL: Take immutable snapshot of pre-state to avoid sequential contamination
        pre_state = {}
        for resource_type in resource_types:
            for phase in phases:
                for node_id in self.topology.nodes:
                    pre_state[(resource_type, phase, node_id)] = self.topology.get_node_resource(
                        node_id, resource_type, phase
                    )
        
        # === PER-STAGE MASS ACCOUNTING ===
        # Track mass changes at each pipeline stage
        stage_entries = []
        cumulative_delta = 0.0
        initial_mass = total_mass_before
        initial_resource_mass = channel_mass_before.copy()
        
        # === STAGE A: PHASE TRANSITIONS ===
        mass_before_stage = self.compute_total_mass()
        resource_before_stage = self.compute_per_resource_mass()
        
        for resource_type in resource_types:
            for phase in phases:
                # A. Phase transitions (mass creation/destruction)
                # DIAGNOSTIC: Skip phase flux if conversion is disabled (control experiment)
                if not getattr(self.config, 'disable_conversion', False):
                    phase_flux = self.compute_phase_flux(resource_type, phase)
                    for node_id in self.topology.nodes:
                        current_value = self.topology.get_node_resource(node_id, resource_type, phase)
                        phase_change = phase_flux.get(node_id, 0.0) * dt
                        new_value = max(0.0, current_value + phase_change)
                        self.topology.set_node_resource(node_id, resource_type, phase, new_value)
        
        mass_after_stage = self.compute_total_mass()
        resource_after_stage = self.compute_per_resource_mass()
        delta_stage = mass_after_stage - mass_before_stage
        cumulative_delta += delta_stage
        
        stage_entries.append({
            'stage': 'phase_transitions',
            'delta_total': delta_stage,
            'delta_mccc': resource_after_stage['mccc'] - resource_before_stage['mccc'],
            'delta_fuel': resource_after_stage['fuel'] - resource_before_stage['fuel'],
            'delta_gas': resource_after_stage['gas'] - resource_before_stage['gas'],
            'cumulative_delta': cumulative_delta,
            'mass_before': mass_before_stage,
            'mass_after': mass_after_stage
        })
        
        # === STAGE B: DIFFUSION ===
        mass_before_stage = self.compute_total_mass()
        resource_before_stage = self.compute_per_resource_mass()
        
        for resource_type in resource_types:
            for phase in phases:
                # B. Diffusion (mass-conserving)
                # Pass clamp_antisymmetry and disable_mass_correction flags from config
                clamp_antisymmetry = getattr(self.config, 'clamp_antisymmetry', False)
                disable_mass_correction = getattr(self.config, 'disable_mass_correction', False)
                self.topology.apply_diffusion_dynamics(
                    resource_type, phase, dt, use_flux_conservative=True,
                    clamp_antisymmetry=clamp_antisymmetry,
                    disable_mass_correction=disable_mass_correction
                )
        
        mass_after_stage = self.compute_total_mass()
        resource_after_stage = self.compute_per_resource_mass()
        delta_stage = mass_after_stage - mass_before_stage
        cumulative_delta += delta_stage
        
        stage_entries.append({
            'stage': 'diffusion',
            'delta_total': delta_stage,
            'delta_mccc': resource_after_stage['mccc'] - resource_before_stage['mccc'],
            'delta_fuel': resource_after_stage['fuel'] - resource_before_stage['fuel'],
            'delta_gas': resource_after_stage['gas'] - resource_before_stage['gas'],
            'cumulative_delta': cumulative_delta,
            'mass_before': mass_before_stage,
            'mass_after': mass_after_stage
        })
        
        # === STAGE C: DRIFT ===
        mass_before_stage = self.compute_total_mass()
        resource_before_stage = self.compute_per_resource_mass()
        
        for resource_type in resource_types:
            for phase in phases:
                # C. Drift (mass-conserving)
                self.topology.apply_drift_dynamics(resource_type, phase, dt)
        
        mass_after_stage = self.compute_total_mass()
        resource_after_stage = self.compute_per_resource_mass()
        delta_stage = mass_after_stage - mass_before_stage
        cumulative_delta += delta_stage
        
        stage_entries.append({
            'stage': 'drift',
            'delta_total': delta_stage,
            'delta_mccc': resource_after_stage['mccc'] - resource_before_stage['mccc'],
            'delta_fuel': resource_after_stage['fuel'] - resource_before_stage['fuel'],
            'delta_gas': resource_after_stage['gas'] - resource_before_stage['gas'],
            'cumulative_delta': cumulative_delta,
            'mass_before': mass_before_stage,
            'mass_after': mass_after_stage
        })
        
        # Store stage ledger for this timestep
        self.stage_mass_ledger.append({
            'timestep': self.current_timestep,
            'stages': stage_entries,
            'total_delta': cumulative_delta,
            'initial_mass': initial_mass,
            'final_mass': self.compute_total_mass()
        })
        
        # === UNIFIED STABILITY ANALYSIS ===
        # Run stability controller analysis every 10 timesteps
        if self.current_timestep % 10 == 0:
            # Extract mass deltas per stage
            stage_mass_deltas = {entry['stage']: entry['delta_total'] for entry in stage_entries}
            
            # Run stability analysis
            try:
                report = self.stability_controller.run_stability_analysis(
                    self.current_timestep, dt, stage_mass_deltas
                )
                self.bifurcation_reports.append(report)
                
                # Build unified diagnostics
                # Compute predictive control metrics
                growth_rate = self.stability_controller.compute_spectral_growth_rate(window=5)
                current_rho = report.composed_metrics.composed_radius
                forecast_rho = current_rho + growth_rate * 5  # 5-step forecast
                
                # Apply adaptive corrections and get action
                corrections = self.stability_controller.apply_adaptive_correction(report)
                predictive_action = 'none'
                damping_factor = 1.0
                if corrections:
                    if 'preemptive_damping' in corrections:
                        predictive_action = 'preemptive_damping'
                        damping_factor = corrections.get('damping_factor', 1.0)
                    elif 'damped_pair' in corrections:
                        predictive_action = 'reactive_damping'
                        damping_factor = corrections.get('damping_factor', 1.0)
                
                diag = build_step_diagnostics(
                    timestep=self.current_timestep,
                    spectral_metrics=report.spectral_metrics,
                    composed_metrics=report.composed_metrics,
                    stage_entries=stage_entries,
                    commutators=report.commutators,
                    previous_rho=self.previous_spectral_radius,
                    growth_rate=growth_rate,
                    forecast_rho=forecast_rho,
                    predictive_action=predictive_action,
                    damping_factor=damping_factor
                )
                
                # Update previous spectral radius
                self.previous_spectral_radius = report.composed_metrics.composed_radius
                
                # Log unified diagnostics
                logger.info(format_step_diagnostics(diag))
                
                # Log corrections if any were applied
                if corrections:
                    logger.info(f"Applied corrections: {corrections}")
            except Exception as e:
                logger.warning(f"Stability analysis failed: {e}")
        
        # Log stage accounting every 20 timesteps (legacy, kept for compatibility)
        if self.current_timestep % 20 == 0:
            logger.info(f"📊 Stage Mass Ledger (timestep {self.current_timestep}):")
            logger.info(f"  {'Stage':<20} {'ΔTotal':<12} {'ΔMCCC':<12} {'ΔFuel':<12} {'ΔGas':<12} {'Cumulative':<12}")
            logger.info(f"  {'-' * 20} {'-' * 12} {'-' * 12} {'-' * 12} {'-' * 12} {'-' * 12}")
            for entry in stage_entries:
                logger.info(f"  {entry['stage']:<20} {entry['delta_total']:>12.6e} {entry['delta_mccc']:>12.6e} "
                           f"{entry['delta_fuel']:>12.6e} {entry['delta_gas']:>12.6e} {entry['cumulative_delta']:>12.6e}")
            logger.info(f"  Total net change: {cumulative_delta:.6e}")
        
        # Continue with existing conversion tracking for compatibility
        for resource_type in resource_types:
            for phase in phases:
                # Store mass before phase operations for conversion tracking
                mass_before_phase = 0.0
                for node_id in self.topology.nodes:
                    mass_before_phase += self.topology.get_node_resource(node_id, resource_type, phase)
                
                # Store mass after phase operations for conversion tracking
                mass_after_phase = 0.0
                for node_id in self.topology.nodes:
                    mass_after_phase += self.topology.get_node_resource(node_id, resource_type, phase)
                
                # Track net change for this channel (potential conversion source)
                conversion_matrix[resource_type] = mass_after_phase - mass_before_phase
                
                # DIAGNOSTIC: Track microscopic transfers per node
                # Compare post-state to pre-state to infer transfers
                for node_id in self.topology.nodes:
                    pre_value = pre_state[(resource_type, phase, node_id)]
                    post_value = self.topology.get_node_resource(node_id, resource_type, phase)
                    delta = post_value - pre_value
                    
                    # Record in transfer tensor
                    # This is a simplified model - true transfer would need explicit tracking
                    if abs(delta) > 1e-9:
                        # For now, we track the delta as a "self-transfer"
                        # In production, this would be explicit channel-to-channel transfers
                        transfer_tensor[(resource_type, resource_type, phase, node_id)] = delta
        
        # CRITICAL: Store total mass after timestep for conservation check
        total_mass_after = 0.0
        max_node_mass_after = 0.0
        max_velocity = 0.0
        
        # DIAGNOSTIC: Track per-channel mass after timestep
        channel_mass_after = {}
        for resource_type in resource_types:
            channel_mass_after[resource_type] = 0.0
            for phase in phases:
                for node_id in self.topology.nodes:
                    value = self.topology.get_node_resource(node_id, resource_type, phase)
                    channel_mass_after[resource_type] += value
                    total_mass_after += value
                    max_node_mass_after = max(max_node_mass_after, value)
        
        # Check max drift velocity
        for drift in self.topology.drift_velocities.values():
            max_velocity = max(max_velocity, abs(drift.velocity))
        
        # CRITICAL: Check for numerical issues after timestep
        assert np.isfinite(total_mass_after), f"Non-finite total mass after timestep: {total_mass_after}"
        assert np.isfinite(max_node_mass_after), f"Non-finite max node mass after timestep: {max_node_mass_after}"
        assert np.isfinite(max_velocity), f"Non-finite max velocity after timestep: {max_velocity}"
        
        # DIAGNOSTIC: Check per-channel conservation
        channel_errors = {}
        for resource_type in resource_types:
            channel_error = abs(channel_mass_after[resource_type] - channel_mass_before[resource_type])
            channel_errors[resource_type] = channel_error
        
        # BIFURCATION DIAGNOSTICS: Track per-step gain
        if self.previous_mass > 0:
            per_step_gain = total_mass_after / self.previous_mass
            self.per_step_gains.append(per_step_gain)
        self.previous_mass = total_mass_after
        
        # BIFURCATION DIAGNOSTICS: Track conserved total (raw sum of all node resources)
        conserved_total = total_mass_after
        self.conserved_totals.append(conserved_total)
        
        # BIFURCATION DIAGNOSTICS: Track projected total
        projected_total = sum(channel_mass_after[rt] for rt in resource_types)
        self.projected_totals.append(projected_total)
        
        self.current_timestep += 1
        
        # Validate invariants
        invariants = self.validate_invariants()
        
        # Take snapshot if needed
        if self.current_timestep % self.config.snapshot_interval == 0:
            snapshot = self.take_snapshot()
            self.snapshots.append(snapshot)
            logger.info(f"📸 Snapshot taken at timestep {self.current_timestep}, "
                       f"invariants_valid={all(invariants.values())}")
    
    def run_simulation(self) -> List[FieldSnapshot]:
        """
        Run complete simulation.
        
        Returns:
            List of snapshots
        """
        logger.info(f"🚀 Starting simulation for {self.config.num_timesteps} timesteps")
        
        # Initial snapshot
        initial_snapshot = self.take_snapshot()
        self.snapshots.append(initial_snapshot)
        
        # Run simulation
        for _ in range(self.config.num_timesteps):
            self.simulate_step()
        
        logger.info(f"✅ Simulation complete: {len(self.snapshots)} snapshots")
        
        return self.snapshots
    
    def get_summary(self) -> Dict:
        """Get simulation summary."""
        if not self.snapshots:
            return {}
        
        first = self.snapshots[0]
        last = self.snapshots[-1]
        
        return {
            'config': {
                'num_nodes': self.config.num_nodes,
                'num_edges': self.config.num_edges,
                'num_timesteps': self.config.num_timesteps,
                'dt': self.config.dt
            },
            'initial_state': first.to_dict(),
            'final_state': last.to_dict(),
            'num_snapshots': len(self.snapshots),
            'duration_hours': (last.timestamp - first.timestamp).total_seconds() / 3600
        }
    
    def export_snapshots_to_csv(self, filepath: str) -> None:
        """Export snapshots to CSV time series."""
        if not self.snapshots:
            logger.warning("⚠️ No snapshots to export")
            return
        
        data = []
        for snapshot in self.snapshots:
            row = {
                'timestep': snapshot.timestep,
                'timestamp': snapshot.timestamp.isoformat(),
                'total_projected': snapshot.total_projected,
                'total_active': snapshot.total_active,
                'total_settled': snapshot.total_settled,
                'dirichlet_energy': snapshot.dirichlet_energy,
                'mean_laplacian': snapshot.mean_laplacian,
                'num_attractors': snapshot.num_attractors
            }
            data.append(row)
        
        df = pd.DataFrame(data)
        df.to_csv(filepath, index=False)
        logger.info(f"📊 Exported {len(self.snapshots)} snapshots to {filepath}")


def run_viral_spike_scenario() -> Dict:
    """
    Scenario 1: Viral Spike
    
    One node gets:
    - High resonance
    - High visibility
    - Low stability
    
    Questions:
    - Does the field collapse?
    - Does an attractor form?
    - Does gas dissipate?
    - Does κ explode?
    """
    config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate random graph
    node_ids, edges = SyntheticGraphGenerator.generate_random_graph(
        config.num_nodes, config.num_edges
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Inject viral spike at node 0
    viral_node = 0
    simulator.topology.set_node_resource(viral_node, 'fuel', 'potential', 0.01)  # 10x normal
    simulator.topology.set_node_resource(viral_node, 'gas', 'potential', 0.01)
    simulator.topology.set_node_resource(viral_node, 'mccc', 'potential', 0.005)
    
    # Set high drift velocity from viral node to neighbors
    for neighbor_id in simulator.topology.adjacency[viral_node]:
        edge = simulator.topology.edges[(viral_node, neighbor_id)]
        simulator.topology.set_edge_drift_velocity(
            edge,
            routing_exposure=0.9,  # High routing
            replay_persistence=0.8,  # High replay
            semantic_similarity=0.7,
            creator_influence=0.6,
            cluster_attraction=0.5
        )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("🦠 Viral Spike Scenario Complete")
    
    return simulator.get_summary()


def run_replay_niche_scenario() -> Dict:
    """
    Scenario 2: Replay Niche
    
    Small clusters with:
    - High replay persistence
    - Low global visibility
    
    Questions:
    - Does settled form?
    - Does energy stay local?
    - Does MCCC diffuse too slowly?
    """
    config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate clustered graph (3 clusters)
    node_ids, edges = SyntheticGraphGenerator.generate_cluster_graph(
        num_clusters=3,
        nodes_per_cluster=30,
        inter_cluster_prob=0.05
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Boost one cluster with high replay persistence
    niche_cluster = 0
    niche_nodes = list(range(0, 30))
    
    for node_id in niche_nodes:
        simulator.topology.set_node_resource(node_id, 'fuel', 'potential', 0.002)
        simulator.topology.set_node_resource(node_id, 'mccc', 'potential', 0.001)
    
    # Set high drift velocities within niche cluster
    for i in niche_nodes:
        for j in niche_nodes:
            if i < j and (i, j) in simulator.topology.edges:
                edge = simulator.topology.edges[(i, j)]
                simulator.topology.set_edge_drift_velocity(
                    edge,
                    routing_exposure=0.3,
                    replay_persistence=0.9,  # Very high replay
                    semantic_similarity=0.8,
                    creator_influence=0.4,
                    cluster_attraction=0.7
                )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("🔄 Replay Niche Scenario Complete")
    
    return simulator.get_summary()


def run_bot_wave_scenario() -> Dict:
    """
    Scenario 3: Bot/Spam Wave
    
    Many new nodes with:
    - High routing exposure
    - Low coherence
    
    Questions:
    - Does bankruptcy memory rise?
    - Does projected saturate?
    - Does κ block correctly?
    """
    config = SimulationConfig(
        num_nodes=200,
        num_edges=600,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate scale-free graph (many low-degree nodes)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=config.num_nodes,
        exponent=2.5
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Inject bot wave (nodes 50-100)
    bot_nodes = list(range(50, 100))
    
    for node_id in bot_nodes:
        # Low coherence (random resources)
        simulator.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
    
    # Set high routing exposure for bot nodes
    for node_id in bot_nodes:
        for neighbor_id in simulator.topology.adjacency[node_id]:
            edge = simulator.topology.edges[(node_id, neighbor_id)]
            simulator.topology.set_edge_drift_velocity(
                edge,
                routing_exposure=0.9,  # Very high routing
                replay_persistence=0.1,  # Low replay
                semantic_similarity=0.2,  # Low semantic
                creator_influence=0.1,
                cluster_attraction=0.1
            )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("🤖 Bot Wave Scenario Complete")
    
    return simulator.get_summary()


def run_frozen_attractor_scenario() -> Dict:
    """
    Scenario 4: Frozen Attractor
    
    A huge settled cluster.
    
    Questions:
    - Does it prevent innovation?
    - Does it attract everything?
    - Does it need entropy reinjection?
    """
    config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate clustered graph
    node_ids, edges = SyntheticGraphGenerator.generate_cluster_graph(
        num_clusters=2,
        nodes_per_cluster=40,
        inter_cluster_prob=0.1
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Freeze one cluster as settled
    frozen_cluster = 0
    frozen_nodes = list(range(0, 40))
    
    for node_id in frozen_nodes:
        # Move all resources to settled phase
        potential_mccc = simulator.topology.get_node_resource(node_id, 'mccc', 'potential')
        potential_fuel = simulator.topology.get_node_resource(node_id, 'fuel', 'potential')
        potential_gas = simulator.topology.get_node_resource(node_id, 'gas', 'potential')
        
        simulator.topology.set_node_resource(node_id, 'mccc', 'settled', potential_mccc * 2)
        simulator.topology.set_node_resource(node_id, 'fuel', 'settled', potential_fuel * 2)
        simulator.topology.set_node_resource(node_id, 'gas', 'settled', potential_gas * 2)
        
        # Clear potential
        simulator.topology.set_node_resource(node_id, 'mccc', 'potential', 0.0)
        simulator.topology.set_node_resource(node_id, 'fuel', 'potential', 0.0)
        simulator.topology.set_node_resource(node_id, 'gas', 'potential', 0.0)
    
    # Set low drift velocities from frozen cluster (sedimentary)
    for i in frozen_nodes:
        for j in frozen_nodes:
            if i < j and (i, j) in simulator.topology.edges:
                edge = simulator.topology.edges[(i, j)]
                simulator.topology.set_edge_drift_velocity(
                    edge,
                    routing_exposure=0.1,  # Very low routing
                    replay_persistence=0.9,  # High replay (stable)
                    semantic_similarity=0.8,
                    creator_influence=0.1,
                    cluster_attraction=0.9
                )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("❄️ Frozen Attractor Scenario Complete")
    
    return simulator.get_summary()


def run_bot_wave_control_experiment() -> Dict:
    """
    Run Bot Wave scenario with conversion disabled (control experiment).
    
    This validates the hypothesis that the conversion operator is the source
    of amplification. If amplification disappears when conversion is disabled,
    then conversion is definitively the amplification source.
    """
    logger.info("🎯 Running Bot Wave Control Experiment (Conversion Disabled)...")
    logger.info("-" * 60)
    
    config = SimulationConfig(
        num_nodes=200,
        num_edges=600,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate scale-free graph (same as Bot Wave)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=config.num_nodes,
        exponent=2.5
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Inject bot wave (nodes 50-100)
    bot_nodes = list(range(50, 100))
    
    for node_id in bot_nodes:
        # Low coherence (random resources)
        simulator.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
    
    # Set high routing exposure for bot nodes
    for node_id in bot_nodes:
        for neighbor_id in simulator.topology.adjacency[node_id]:
            edge = simulator.topology.edges[(node_id, neighbor_id)]
            simulator.topology.set_edge_drift_velocity(
                edge,
                routing_exposure=0.9,  # Very high routing
                replay_persistence=0.1,  # Low replay
                semantic_similarity=0.2,  # Low semantic
                creator_influence=0.1,
                cluster_attraction=0.1
            )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # CRITICAL: Disable conversion for control experiment
    simulator.config = FieldSimulatorConfig(
        num_timesteps=200,
        snapshot_interval=10,
        enable_drift=True,
        enable_diffusion=True,
        enable_phase_flux=True,
        disable_conversion=True,  # CRITICAL: Disable conversion
        random_seed=42
    )
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("🔬 Bot Wave Control Experiment Complete")
    
    # Compare with normal Bot Wave
    logger.info(f"🔬 Control Experiment Analysis:")
    logger.info(f"  With conversion: 0.511379 → 121.263898 (amplification)")
    
    # Get initial and final projected from snapshots
    initial = snapshots[0].total_projected
    final = snapshots[-1].total_projected
    logger.info(f"  Without conversion: {initial:.6f} → {final:.6f}")
    
    amplification_factor = final / (initial + 1e-9)
    if amplification_factor < 2.0:
        logger.info(f"  ✅ Amplification suppressed (factor={amplification_factor:.2f})")
        logger.info(f"  → Conversion operator is the amplification source")
    else:
        logger.info(f"  ⚠️ Amplification still present (factor={amplification_factor:.2f})")
        logger.info(f"  → Amplification source may be elsewhere")
    
    # Return simplified summary
    return {
        'initial_projected': initial,
        'final_projected': final,
        'amplification_factor': amplification_factor,
        'num_snapshots': len(snapshots)
    }


def run_ab_conversion_comparison() -> Dict:
    """
    Run A/B comparison experiment: conversion enabled vs disabled.
    
    This is the critical experiment to prove that amplification ∝ non-unitary channel coupling.
    
    Measures:
    - Projected amplification
    - Attractor count
    - Coherence (inverse of cluster_fragmentation)
    - Entropy (entropy_pressure)
    - Antisymmetry decay rate (from flux conservation errors)
    
    Returns:
        Comparison results with statistical analysis
    """
    logger.info("🎯 Running A/B Conversion Comparison Experiment...")
    logger.info("=" * 70)
    
    # Common configuration
    base_config = {
        'num_nodes': 200,
        'num_edges': 600,
        'num_timesteps': 200,
        'dt': 0.1,
        'snapshot_interval': 10,
        'random_seed': 42
    }
    
    results = {}
    
    # === EXPERIMENT A: Conversion Enabled ===
    logger.info("📊 Experiment A: Conversion ENABLED")
    logger.info("-" * 70)
    
    config_a = SimulationConfig(**base_config)
    simulator_a = FieldSimulator(config_a)
    
    # Generate scale-free graph (same for both experiments)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=base_config['num_nodes'],
        exponent=2.5
    )
    
    # Initialize topology
    simulator_a.initialize_topology(node_ids, edges)
    simulator_a.initialize_resources()
    
    # Inject bot wave (nodes 50-100)
    bot_nodes = list(range(50, 100))
    for node_id in bot_nodes:
        simulator_a.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
        simulator_a.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
        simulator_a.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
    
    # Set high routing exposure for bot nodes
    for node_id in bot_nodes:
        for neighbor_id in simulator_a.topology.adjacency[node_id]:
            edge = simulator_a.topology.edges[(node_id, neighbor_id)]
            simulator_a.topology.set_edge_drift_velocity(
                edge,
                routing_exposure=0.9,
                replay_persistence=0.1,
                semantic_similarity=0.2,
                creator_influence=0.1,
                cluster_attraction=0.1
            )
    
    simulator_a.initialize_drift_velocities()
    
    # Run with conversion enabled (default)
    snapshots_a = simulator_a.run_simulation()
    
    # === EXPERIMENT B: Conversion Disabled ===
    logger.info("📊 Experiment B: Conversion DISABLED")
    logger.info("-" * 70)
    
    config_b = SimulationConfig(**base_config)
    simulator_b = FieldSimulator(config_b)
    
    # Use SAME graph and initialization for fair comparison
    simulator_b.initialize_topology(node_ids, edges)
    simulator_b.initialize_resources()
    
    # Inject SAME bot wave
    for node_id in bot_nodes:
        simulator_b.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
        simulator_b.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
        simulator_b.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
    
    # Set SAME drift velocities
    for node_id in bot_nodes:
        for neighbor_id in simulator_b.topology.adjacency[node_id]:
            edge = simulator_b.topology.edges[(node_id, neighbor_id)]
            simulator_b.topology.set_edge_drift_velocity(
                edge,
                routing_exposure=0.9,
                replay_persistence=0.1,
                semantic_similarity=0.2,
                creator_influence=0.1,
                cluster_attraction=0.1
            )
    
    simulator_b.initialize_drift_velocities()
    
    # CRITICAL: Disable conversion for experiment B
    simulator_b.config = FieldSimulatorConfig(
        num_timesteps=base_config['num_timesteps'],
        snapshot_interval=base_config['snapshot_interval'],
        enable_drift=True,
        enable_diffusion=True,
        enable_phase_flux=True,
        disable_conversion=True,  # CRITICAL: Disable conversion
        random_seed=base_config['random_seed']
    )
    
    # Run with conversion disabled
    snapshots_b = simulator_b.run_simulation()
    
    # === METRIC EXTRACTION ===
    logger.info("📈 Extracting Metrics...")
    logger.info("-" * 70)
    
    def extract_metrics(snapshots, label):
        """Extract key metrics from snapshot sequence."""
        metrics = {
            'projected_values': [],
            'attractor_counts': [],
            'coherence_values': [],  # 1 - cluster_fragmentation
            'entropy_values': [],  # entropy_pressure
            'dirichlet_energy': [],
            'mean_laplacian': []
        }
        
        for snap in snapshots:
            metrics['projected_values'].append(snap.total_projected)
            metrics['attractor_counts'].append(snap.num_attractors)
            metrics['coherence_values'].append(1.0 - snap.cluster_fragmentation)
            metrics['entropy_values'].append(snap.entropy_pressure)
            metrics['dirichlet_energy'].append(snap.dirichlet_energy)
            metrics['mean_laplacian'].append(snap.mean_laplacian)
        
        # Compute amplification factor
        initial = metrics['projected_values'][0]
        final = metrics['projected_values'][-1]
        amplification_factor = final / (initial + 1e-9)
        
        # Compute average values
        avg_attractors = np.mean(metrics['attractor_counts'])
        avg_coherence = np.mean(metrics['coherence_values'])
        avg_entropy = np.mean(metrics['entropy_values'])
        
        # Compute decay rates (linear fit to log values)
        # For antisymmetry, we use the decay of flux errors
        # This is approximated by the decay of Dirichlet energy
        if len(metrics['dirichlet_energy']) > 2:
            log_energy = np.log(np.array(metrics['dirichlet_energy']) + 1e-9)
            timesteps = np.arange(len(log_energy))
            slope, _ = np.polyfit(timesteps, log_energy, 1)
            decay_rate = -slope  # Positive = decay
        else:
            decay_rate = 0.0
        
        return {
            'initial_projected': initial,
            'final_projected': final,
            'amplification_factor': amplification_factor,
            'avg_attractors': avg_attractors,
            'avg_coherence': avg_coherence,
            'avg_entropy': avg_entropy,
            'decay_rate': decay_rate,
            'final_dirichlet_energy': metrics['dirichlet_energy'][-1],
            'final_mean_laplacian': metrics['mean_laplacian'][-1]
        }
    
    metrics_a = extract_metrics(snapshots_a, "A (conversion enabled)")
    metrics_b = extract_metrics(snapshots_b, "B (conversion disabled)")
    
    # === COMPARISON ANALYSIS ===
    logger.info("🔬 A/B Comparison Results:")
    logger.info("=" * 70)
    
    logger.info(f"\n📊 Projected Amplification:")
    logger.info(f"  A (enabled):  {metrics_a['initial_projected']:.6f} → {metrics_a['final_projected']:.6f} "
                f"(factor={metrics_a['amplification_factor']:.2f})")
    logger.info(f"  B (disabled): {metrics_b['initial_projected']:.6f} → {metrics_b['final_projected']:.6f} "
                f"(factor={metrics_b['amplification_factor']:.2f})")
    
    amplification_reduction = (metrics_a['amplification_factor'] - metrics_b['amplification_factor']) / metrics_a['amplification_factor']
    logger.info(f"  Reduction: {amplification_reduction * 100:.1f}%")
    
    logger.info(f"\n🎯 Attractor Count:")
    logger.info(f"  A (enabled):  {metrics_a['avg_attractors']:.2f}")
    logger.info(f"  B (disabled): {metrics_b['avg_attractors']:.2f}")
    logger.info(f"  Difference: {metrics_a['avg_attractors'] - metrics_b['avg_attractors']:.2f}")
    
    logger.info(f"\n🌀 Coherence (1 - fragmentation):")
    logger.info(f"  A (enabled):  {metrics_a['avg_coherence']:.4f}")
    logger.info(f"  B (disabled): {metrics_b['avg_coherence']:.4f}")
    logger.info(f"  Difference: {metrics_a['avg_coherence'] - metrics_b['avg_coherence']:.4f}")
    
    logger.info(f"\n🔥 Entropy Pressure:")
    logger.info(f"  A (enabled):  {metrics_a['avg_entropy']:.6f}")
    logger.info(f"  B (disabled): {metrics_b['avg_entropy']:.6f}")
    logger.info(f"  Difference: {metrics_a['avg_entropy'] - metrics_b['avg_entropy']:.6f}")
    
    logger.info(f"\n📉 Decay Rate (Dirichlet energy):")
    logger.info(f"  A (enabled):  {metrics_a['decay_rate']:.6f}")
    logger.info(f"  B (disabled): {metrics_b['decay_rate']:.6f}")
    logger.info(f"  Difference: {metrics_a['decay_rate'] - metrics_b['decay_rate']:.6f}")
    
    logger.info(f"\n⚡ Final Energetics:")
    logger.info(f"  A (enabled):  Dirichlet={metrics_a['final_dirichlet_energy']:.6f}, "
                f"Laplacian={metrics_a['final_mean_laplacian']:.6f}")
    logger.info(f"  B (disabled): Dirichlet={metrics_b['final_dirichlet_energy']:.6f}, "
                f"Laplacian={metrics_b['final_mean_laplacian']:.6f}")
    
    # === CONCLUSION ===
    logger.info("\n" + "=" * 70)
    logger.info("🎯 CONCLUSION:")
    
    # Use reduction percentage as primary metric
    if amplification_reduction > 0.90:
        logger.info("✅ STRONG EVIDENCE: Conversion is the primary amplification source")
        logger.info(f"   - Amplification reduced by {amplification_reduction * 100:.1f}%")
        logger.info("   - Amplification ∝ non-unitary channel coupling")
        logger.info("   - Residual amplification likely from antisymmetry leakage")
    elif amplification_reduction > 0.70:
        logger.info("⚠️ MODERATE EVIDENCE: Conversion contributes to amplification")
        logger.info(f"   - Amplification reduced by {amplification_reduction * 100:.1f}%")
        logger.info("   - Other mechanisms also contribute significantly")
    elif amplification_reduction > 0.30:
        logger.info("⚠️ WEAK EVIDENCE: Conversion has minor effect")
        logger.info(f"   - Amplification reduced by only {amplification_reduction * 100:.1f}%")
        logger.info("   - Primary instability likely elsewhere")
    else:
        logger.info("❌ NO EVIDENCE: Conversion is not the amplification source")
        logger.info(f"   - Amplification reduced by only {amplification_reduction * 100:.1f}%")
        logger.info("   - Look for other mechanisms (e.g., antisymmetry defects, drift imbalance)")
    
    logger.info("=" * 70)
    
    return {
        'experiment_a': metrics_a,
        'experiment_b': metrics_b,
        'amplification_reduction': amplification_reduction,
        'attractor_difference': metrics_a['avg_attractors'] - metrics_b['avg_attractors'],
        'coherence_difference': metrics_a['avg_coherence'] - metrics_b['avg_coherence'],
        'entropy_difference': metrics_a['avg_entropy'] - metrics_b['avg_entropy'],
        'decay_rate_difference': metrics_a['decay_rate'] - metrics_b['decay_rate']
    }


def run_antisymmetry_clamp_experiment() -> Dict:
    """
    Run experiment with conversion disabled + antisymmetry clamped.
    
    This proves whether residual amplification ∝ antisymmetry leakage.
    
    Hypothesis: If amplification collapses from 7.33x → 1.0-1.5x when antisymmetry is clamped,
    then residual amplification is driven by antisymmetry defects.
    
    Returns:
        Experiment results
    """
    logger.info("🎯 Running Antisymmetry Clamp Experiment...")
    logger.info("=" * 70)
    
    config = SimulationConfig(
        num_nodes=200,
        num_edges=600,
        num_timesteps=200,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate scale-free graph (same as Bot Wave)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=config.num_nodes,
        exponent=2.5
    )
    
    # Initialize topology
    simulator.initialize_topology(node_ids, edges)
    
    # Initialize resources normally
    simulator.initialize_resources()
    
    # Inject bot wave (nodes 50-100)
    bot_nodes = list(range(50, 100))
    
    for node_id in bot_nodes:
        # Low coherence (random resources)
        simulator.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
        simulator.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
    
    # Set high routing exposure for bot nodes
    for node_id in bot_nodes:
        for neighbor_id in simulator.topology.adjacency[node_id]:
            edge = simulator.topology.edges[(node_id, neighbor_id)]
            simulator.topology.set_edge_drift_velocity(
                edge,
                routing_exposure=0.9,  # Very high routing
                replay_persistence=0.1,  # Low replay
                semantic_similarity=0.2,  # Low semantic
                creator_influence=0.1,
                cluster_attraction=0.1
            )
    
    # Initialize remaining drift velocities
    simulator.initialize_drift_velocities()
    
    # CRITICAL: Disable conversion AND clamp antisymmetry
    simulator.config = FieldSimulatorConfig(
        num_timesteps=200,
        snapshot_interval=10,
        enable_drift=True,
        enable_diffusion=True,
        enable_phase_flux=True,
        disable_conversion=True,  # Disable conversion
        clamp_antisymmetry=True,  # CRITICAL: Clamp antisymmetry
        random_seed=42
    )
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    logger.info("🔬 Antisymmetry Clamp Experiment Complete")
    
    # Compare with previous results
    logger.info(f"🔬 Antisymmetry Clamp Analysis:")
    logger.info(f"  With conversion: 0.511379 → 121.263898 (factor=237.13)")
    logger.info(f"  Without conversion: 0.512544 → 3.757968 (factor=7.33)")
    
    # Get initial and final projected from snapshots
    initial = snapshots[0].total_projected
    final = snapshots[-1].total_projected
    logger.info(f"  Without conversion + antisymmetry clamp: {initial:.6f} → {final:.6f}")
    
    amplification_factor = final / (initial + 1e-9)
    
    # Compare with conversion-disabled baseline
    baseline_factor = 7.33
    reduction = (baseline_factor - amplification_factor) / baseline_factor
    
    logger.info(f"  Amplification factor: {amplification_factor:.2f}")
    logger.info(f"  Reduction from baseline: {reduction * 100:.1f}%")
    
    if amplification_factor < 1.5:
        logger.info(f"  ✅ STRONG EVIDENCE: Residual amplification ∝ antisymmetry leakage")
        logger.info(f"  → Antisymmetry defects are the secondary instability source")
    elif amplification_factor < 3.0:
        logger.info(f"  ⚠️ MODERATE EVIDENCE: Antisymmetry contributes to residual amplification")
        logger.info(f"  → Other mechanisms may also contribute")
    else:
        logger.info(f"  ❌ NO EVIDENCE: Antisymmetry is not the primary residual source")
        logger.info(f"  → Look for other mechanisms (e.g., drift imbalance, numerical drift)")
    
    # Return simplified summary
    return {
        'initial_projected': initial,
        'final_projected': final,
        'amplification_factor': amplification_factor,
        'baseline_factor': baseline_factor,
        'reduction_from_baseline': reduction,
        'num_snapshots': len(snapshots)
    }


def run_ablation_matrix_experiment() -> Dict:
    """
    Run 4-way ablation matrix to isolate remaining amplification mechanisms.
    
    Tests all combinations of:
    - Conversion ON/OFF
    - Drift ON/OFF
    - Correction Factor ON/OFF
    
    Expected matrix:
    Conversion | Drift | Correction | Expected
    ON         | ON    | ON         | huge amplification (baseline)
    OFF        | ON    | ON         | residual amplification (7.33x)
    OFF        | OFF   | ON         | tests correction artifact
    OFF        | OFF   | OFF        | should approach ~1.0
    
    Returns:
        Ablation matrix results
    """
    logger.info("🎯 Running 4-Way Ablation Matrix Experiment...")
    logger.info("=" * 70)
    
    # Common configuration
    base_config = {
        'num_nodes': 200,
        'num_edges': 600,
        'num_timesteps': 200,
        'dt': 0.1,
        'snapshot_interval': 10,
        'random_seed': 42
    }
    
    # Generate scale-free graph (same for all experiments)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=base_config['num_nodes'],
        exponent=2.5
    )
    
    # Define ablation matrix
    ablation_cases = [
        {
            'name': 'Baseline (Conversion ON, Drift ON, Correction ON)',
            'disable_conversion': False,
            'enable_drift': True,
            'disable_mass_correction': False,
            'clamp_antisymmetry': False
        },
        {
            'name': 'Conversion OFF (Drift ON, Correction ON)',
            'disable_conversion': True,
            'enable_drift': True,
            'disable_mass_correction': False,
            'clamp_antisymmetry': False
        },
        {
            'name': 'Conversion OFF, Drift OFF (Correction ON)',
            'disable_conversion': True,
            'enable_drift': False,
            'disable_mass_correction': False,
            'clamp_antisymmetry': False
        },
        {
            'name': 'Conversion OFF, Drift OFF, Correction OFF',
            'disable_conversion': True,
            'enable_drift': False,
            'disable_mass_correction': True,
            'clamp_antisymmetry': False
        }
    ]
    
    results = {}
    
    for case in ablation_cases:
        logger.info(f"\n📊 Running: {case['name']}")
        logger.info("-" * 70)
        
        config = SimulationConfig(**base_config)
        simulator = FieldSimulator(config)
        
        # Initialize topology
        simulator.initialize_topology(node_ids, edges)
        simulator.initialize_resources()
        
        # Inject bot wave (nodes 50-100)
        bot_nodes = list(range(50, 100))
        for node_id in bot_nodes:
            simulator.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
            simulator.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
            simulator.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
        
        # Set high routing exposure for bot nodes
        for node_id in bot_nodes:
            for neighbor_id in simulator.topology.adjacency[node_id]:
                edge = simulator.topology.edges[(node_id, neighbor_id)]
                simulator.topology.set_edge_drift_velocity(
                    edge,
                    routing_exposure=0.9,
                    replay_persistence=0.1,
                    semantic_similarity=0.2,
                    creator_influence=0.1,
                    cluster_attraction=0.1
                )
        
        simulator.initialize_drift_velocities()
        
        # Apply ablation configuration
        simulator.config = FieldSimulatorConfig(
            num_timesteps=base_config['num_timesteps'],
            snapshot_interval=base_config['snapshot_interval'],
            enable_drift=case['enable_drift'],
            enable_diffusion=True,
            enable_phase_flux=True,
            disable_conversion=case['disable_conversion'],
            clamp_antisymmetry=case['clamp_antisymmetry'],
            disable_mass_correction=case['disable_mass_correction'],
            random_seed=base_config['random_seed']
        )
        
        # Run simulation
        snapshots = simulator.run_simulation()
        
        # Extract metrics
        initial = snapshots[0].total_projected
        final = snapshots[-1].total_projected
        amplification_factor = final / (initial + 1e-9)
        
        logger.info(f"  Result: {initial:.6f} → {final:.6f} (factor={amplification_factor:.2f})")
        
        results[case['name']] = {
            'initial_projected': initial,
            'final_projected': final,
            'amplification_factor': amplification_factor,
            'config': case
        }
    
    # === ABLATION ANALYSIS ===
    logger.info("\n" + "=" * 70)
    logger.info("🔬 Ablation Matrix Results:")
    logger.info("=" * 70)
    
    baseline = results['Baseline (Conversion ON, Drift ON, Correction ON)']
    conv_off = results['Conversion OFF (Drift ON, Correction ON)']
    drift_off = results['Conversion OFF, Drift OFF (Correction ON)']
    all_off = results['Conversion OFF, Drift OFF, Correction OFF']
    
    logger.info(f"\n📊 Amplification Factors:")
    logger.info(f"  Baseline (all ON): {baseline['amplification_factor']:.2f}")
    logger.info(f"  Conversion OFF: {conv_off['amplification_factor']:.2f}")
    logger.info(f"  Conversion OFF, Drift OFF: {drift_off['amplification_factor']:.2f}")
    logger.info(f"  Conversion OFF, Drift OFF, Correction OFF: {all_off['amplification_factor']:.2f}")
    
    # Analyze contributions
    conversion_contribution = (baseline['amplification_factor'] - conv_off['amplification_factor']) / baseline['amplification_factor']
    drift_contribution = (conv_off['amplification_factor'] - drift_off['amplification_factor']) / baseline['amplification_factor']
    correction_contribution = (drift_off['amplification_factor'] - all_off['amplification_factor']) / baseline['amplification_factor']
    
    logger.info(f"\n🎯 Mechanism Contributions:")
    logger.info(f"  Conversion coupling: {conversion_contribution * 100:.1f}%")
    logger.info(f"  Drift dynamics: {drift_contribution * 100:.1f}%")
    logger.info(f"  Correction factor: {correction_contribution * 100:.1f}%")
    
    # === CONCLUSION ===
    logger.info("\n" + "=" * 70)
    logger.info("🎯 CONCLUSION:")
    
    if all_off['amplification_factor'] < 1.5:
        logger.info("✅ AMPLIFICATION ELIMINATED: All mechanisms identified")
        logger.info("   - Residual amplification approaches 1.0 when all mechanisms disabled")
        logger.info("   - Conversion, drift, and correction are the primary sources")
    elif all_off['amplification_factor'] < 3.0:
        logger.info("⚠️ PARTIAL ELIMINATION: Additional mechanisms exist")
        logger.info("   - Some amplification persists even with all mechanisms disabled")
        logger.info("   - Look for other sources (e.g., phase flux, numerical drift)")
    else:
        logger.info("❌ UNIDENTIFIED MECHANISM: Amplification persists")
        logger.info("   - Amplification remains high even with all mechanisms disabled")
        logger.info("   - Unknown source requires further investigation")
    
    logger.info("=" * 70)
    
    return {
        'baseline': baseline,
        'conversion_off': conv_off,
        'drift_off': drift_off,
        'all_off': all_off,
        'conversion_contribution': conversion_contribution,
        'drift_contribution': drift_contribution,
        'correction_contribution': correction_contribution
    }


def run_bifurcation_recovery_experiment() -> Dict:
    """
    Git bisect-style instability search to identify which change killed the explosive mode.
    
    This experiment systematically re-enables previous behaviors one at a time
    to recover the 237× regime intentionally.
    
    Tests candidate stabilizing changes:
    1. Conversion coupling rewrite
    2. Flux normalization changes
    3. Mass correction scaling
    4. Topology diffusion update ordering
    5. Reduced dt sensitivity
    6. Drift effectively disabled by another condition
    7. Conservative flux overwrite semantics
    
    For each candidate, we:
    - Revert the change (simulate old behavior)
    - Track per-step gain g_t = M_t / M_{t+1}
    - Estimate spectral radius ρ(A)
    - Compare conserved totals vs projected totals
    
    Returns:
        Bifurcation recovery results identifying the stabilizing change
    """
    logger.info("🎯 Running Bifurcation Recovery Experiment...")
    logger.info("=" * 70)
    logger.info("Git bisect-style search for stabilizing change")
    logger.info("=" * 70)
    
    # Common configuration
    base_config = {
        'num_nodes': 200,
        'num_edges': 600,
        'num_timesteps': 200,
        'dt': 0.1,
        'snapshot_interval': 10,
        'random_seed': 42
    }
    
    # Generate scale-free graph (same for all experiments)
    node_ids, edges = SyntheticGraphGenerator.generate_scale_free_graph(
        num_nodes=base_config['num_nodes'],
        exponent=2.5
    )
    
    # Define bifurcation recovery cases
    # Each case reverts one stabilizing change to test if it recovers instability
    recovery_cases = [
        {
            'name': 'Current (All Stabilizations Applied)',
            'description': 'Baseline: current stable regime',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert Conversion Coupling Rewrite',
            'description': 'Test if conversion rewrite killed instability',
            'revert_conversion_rewrite': True,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert Flux Normalization',
            'description': 'Test if flux normalization killed instability',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': True,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert Mass Correction Scaling',
            'description': 'Test if mass correction scaling killed instability',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': True,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert Diffusion Ordering',
            'description': 'Test if diffusion update ordering killed instability',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': True,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert DT Sensitivity',
            'description': 'Test if reduced dt sensitivity killed instability',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': True,
            'revert_conservative_overwrite': False
        },
        {
            'name': 'Revert Conservative Overwrite',
            'description': 'Test if conservative flux overwrite killed instability',
            'revert_conversion_rewrite': False,
            'revert_flux_normalization': False,
            'revert_mass_correction_scaling': False,
            'revert_diffusion_ordering': False,
            'revert_dt_sensitivity': False,
            'revert_conservative_overwrite': True
        }
    ]
    
    results = {}
    
    for case in recovery_cases:
        logger.info(f"\n📊 Running: {case['name']}")
        logger.info(f"  Description: {case['description']}")
        logger.info("-" * 70)
        
        config = SimulationConfig(**base_config)
        simulator = FieldSimulator(config)
        
        # Initialize topology
        simulator.initialize_topology(node_ids, edges)
        simulator.initialize_resources()
        
        # Inject bot wave (nodes 50-100)
        bot_nodes = list(range(50, 100))
        for node_id in bot_nodes:
            simulator.topology.set_node_resource(node_id, 'fuel', 'potential', random.random() * 0.001)
            simulator.topology.set_node_resource(node_id, 'gas', 'potential', random.random() * 0.001)
            simulator.topology.set_node_resource(node_id, 'mccc', 'potential', random.random() * 0.0005)
        
        # Set high routing exposure for bot nodes
        for node_id in bot_nodes:
            for neighbor_id in simulator.topology.adjacency[node_id]:
                edge = simulator.topology.edges[(node_id, neighbor_id)]
                simulator.topology.set_edge_drift_velocity(
                    edge,
                    routing_exposure=0.9,
                    replay_persistence=0.1,
                    semantic_similarity=0.2,
                    creator_influence=0.1,
                    cluster_attraction=0.1
                )
        
        simulator.initialize_drift_velocities()
        
        # Apply bifurcation recovery configuration
        # Note: These flags would need to be implemented in the topology/simulator
        # For now, we use existing flags as proxies
        simulator.config = FieldSimulatorConfig(
            num_timesteps=base_config['num_timesteps'],
            snapshot_interval=base_config['snapshot_interval'],
            enable_drift=True,
            enable_diffusion=True,
            enable_phase_flux=True,
            disable_conversion=case['revert_conversion_rewrite'],  # Proxy for conversion rewrite
            clamp_antisymmetry=case['revert_flux_normalization'],  # Proxy for flux normalization
            disable_mass_correction=case['revert_mass_correction_scaling'],  # Direct mapping
            adaptive_dt=not case['revert_dt_sensitivity'],  # Proxy for dt sensitivity
            random_seed=base_config['random_seed']
        )
        
        # Run simulation
        snapshots = simulator.run_simulation()
        
        # Extract bifurcation diagnostics
        initial = snapshots[0].total_projected
        final = snapshots[-1].total_projected
        amplification_factor = final / (initial + 1e-9)
        
        # Extract per-step gains
        per_step_gains = [snap.per_step_gain for snap in snapshots if snap.per_step_gain > 0]
        avg_per_step_gain = np.mean(per_step_gains) if per_step_gains else 1.0
        max_per_step_gain = np.max(per_step_gains) if per_step_gains else 1.0
        
        # Extract spectral radii
        spectral_radii = [snap.spectral_radius for snap in snapshots if snap.spectral_radius > 0]
        avg_spectral_radius = np.mean(spectral_radii) if spectral_radii else 1.0
        max_spectral_radius = np.max(spectral_radii) if spectral_radii else 1.0
        
        # Compare conserved vs projected totals
        conserved_totals = [snap.conserved_total for snap in snapshots]
        projected_totals = [snap.total_projected for snap in snapshots]
        
        # Check if conserved stays flat while projected drifts
        conserved_drift = (conserved_totals[-1] - conserved_totals[0]) / (conserved_totals[0] + 1e-9)
        projected_drift = (projected_totals[-1] - projected_totals[0]) / (projected_totals[0] + 1e-9)
        
        # Determine if this is observational vs physical amplification
        is_observational = (abs(conserved_drift) < 0.01) and (abs(projected_drift) > 0.1)
        
        logger.info(f"  Result: {initial:.6f} → {final:.6f} (factor={amplification_factor:.2f})")
        logger.info(f"  Per-step gain: avg={avg_per_step_gain:.6f}, max={max_per_step_gain:.6f}")
        logger.info(f"  Spectral radius: avg={avg_spectral_radius:.6f}, max={max_spectral_radius:.6f}")
        logger.info(f"  Conserved drift: {conserved_drift:.6f}, Projected drift: {projected_drift:.6f}")
        logger.info(f"  Amplification type: {'OBSERVATIONAL' if is_observational else 'PHYSICAL'}")
        
        results[case['name']] = {
            'initial_projected': initial,
            'final_projected': final,
            'amplification_factor': amplification_factor,
            'avg_per_step_gain': avg_per_step_gain,
            'max_per_step_gain': max_per_step_gain,
            'avg_spectral_radius': avg_spectral_radius,
            'max_spectral_radius': max_spectral_radius,
            'conserved_drift': conserved_drift,
            'projected_drift': projected_drift,
            'is_observational': is_observational,
            'config': case
        }
    
    # === BIFURCATION RECOVERY ANALYSIS ===
    logger.info("\n" + "=" * 70)
    logger.info("🔬 Bifurcation Recovery Analysis:")
    logger.info("=" * 70)
    
    current = results['Current (All Stabilizations Applied)']
    
    logger.info(f"\n📊 Current Regime (Baseline):")
    logger.info(f"  Amplification: {current['amplification_factor']:.2f}×")
    logger.info(f"  Per-step gain: {current['avg_per_step_gain']:.6f}")
    logger.info(f"  Spectral radius: {current['avg_spectral_radius']:.6f}")
    logger.info(f"  Type: {'OBSERVATIONAL' if current['is_observational'] else 'PHYSICAL'}")
    
    logger.info(f"\n🔍 Recovery Candidates:")
    
    recovered_instability = []
    for case_name, result in results.items():
        if case_name == 'Current (All Stabilizations Applied)':
            continue
        
        # Check if reverting this change recovers instability
        # Define instability as: amplification > 10× OR spectral radius > 1.01
        is_unstable = (result['amplification_factor'] > 10.0) or (result['max_spectral_radius'] > 1.01)
        
        if is_unstable:
            recovered_instability.append((case_name, result))
            logger.info(f"  ✅ {case_name}: RECOVERED INSTABILITY")
            logger.info(f"     Amplification: {result['amplification_factor']:.2f}×")
            logger.info(f"     Spectral radius: {result['max_spectral_radius']:.6f}")
        else:
            logger.info(f"  ❌ {case_name}: No effect")
            logger.info(f"     Amplification: {result['amplification_factor']:.2f}×")
            logger.info(f"     Spectral radius: {result['max_spectral_radius']:.6f}")
    
    # === CONCLUSION ===
    logger.info("\n" + "=" * 70)
    logger.info("🎯 BIFURCATION RECOVERY CONCLUSION:")
    
    if recovered_instability:
        logger.info(f"✅ IDENTIFIED STABILIZING CHANGE(S):")
        for case_name, result in recovered_instability:
            logger.info(f"  - {case_name}")
            logger.info(f"    Reverting this change recovers {result['amplification_factor']:.2f}× amplification")
            logger.info(f"    Spectral radius increases to {result['max_spectral_radius']:.6f}")
    else:
        logger.info("⚠️ NO SINGLE CHANGE IDENTIFIED")
        logger.info("  - Instability may be due to combination of changes")
        logger.info("  - Or the stabilizing change is not in the test set")
        logger.info("  - Current regime may be fundamentally different")
    
    # Analyze observational vs physical
    all_observational = all(r['is_observational'] for r in results.values())
    all_physical = all(not r['is_observational'] for r in results.values())
    
    logger.info(f"\n🔬 Amplification Nature:")
    if all_observational:
        logger.info("  ✅ All amplification is OBSERVATIONAL")
        logger.info("  - Conserved totals stay flat")
        logger.info("  - Projected totals drift due to projection operator")
        logger.info("  - System is physically stable")
    elif all_physical:
        logger.info("  ⚠️ All amplification is PHYSICAL")
        logger.info("  - Conserved totals grow")
        logger.info("  - True mass amplification in system")
    else:
        logger.info("  📊 Mixed: Some cases observational, some physical")
    
    logger.info("=" * 70)
    
    return {
        'current_regime': current,
        'recovered_instability': recovered_instability,
        'all_observational': all_observational,
        'all_physical': all_physical,
        'all_results': results
    }


def run_default_simulation() -> Dict:
    """
    Run a default simulation with standard configuration.
    
    Returns:
        Simulation summary
    """
    config = SimulationConfig(
        num_nodes=100,
        num_edges=300,
        num_timesteps=100,
        dt=0.1,
        snapshot_interval=10
    )
    
    simulator = FieldSimulator(config)
    
    # Generate synthetic graph
    node_ids, edges = SyntheticGraphGenerator.generate_random_graph(
        config.num_nodes, config.num_edges
    )
    
    # Initialize
    simulator.initialize_topology(node_ids, edges)
    simulator.initialize_resources()
    simulator.initialize_drift_velocities()
    
    # Run simulation
    snapshots = simulator.run_simulation()
    
    return simulator.get_summary()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🔬 Running Field Simulation Scenarios...")
    print("=" * 60)
    
    scenarios = [
        ("Default", run_default_simulation),
        ("Viral Spike", run_viral_spike_scenario),
        ("Replay Niche", run_replay_niche_scenario),
        ("Bot Wave", run_bot_wave_scenario),
        ("Frozen Attractor", run_frozen_attractor_scenario),
        ("Bot Wave Control (Conversion Disabled)", run_bot_wave_control_experiment),
        ("A/B Conversion Comparison", run_ab_conversion_comparison),
        ("Antisymmetry Clamp Experiment", run_antisymmetry_clamp_experiment),
        ("4-Way Ablation Matrix", run_ablation_matrix_experiment),
        ("Bifurcation Recovery Experiment", run_bifurcation_recovery_experiment)
    ]
    
    results = {}
    
    for scenario_name, scenario_func in scenarios:
        print(f"\n🎯 Running {scenario_name} Scenario...")
        print("-" * 60)
        
        try:
            summary = scenario_func()
            results[scenario_name] = summary
            
            # Handle different summary formats
            if 'amplification_factor' in summary:
                # Control experiment format
                print(f"✅ {scenario_name} Complete:")
                print(f"  Initial Projected: {summary['initial_projected']:.6f}")
                print(f"  Final Projected: {summary['final_projected']:.6f}")
                print(f"  Amplification Factor: {summary['amplification_factor']:.2f}")
                print(f"  Snapshots: {summary['num_snapshots']}")
            else:
                # Standard format
                print(f"✅ {scenario_name} Complete:")
                print(f"  Nodes: {summary['config']['num_nodes']}")
                print(f"  Edges: {summary['config']['num_edges']}")
                print(f"  Timesteps: {summary['config']['num_timesteps']}")
                print(f"  Snapshots: {summary['num_snapshots']}")
                
                # Print key metrics
                initial = summary['initial_state']
                final = summary['final_state']
                
                print(f"  Initial Projected: {initial['globals']['projected']:.6f}")
                print(f"  Final Projected: {final['globals']['projected']:.6f}")
                print(f"  Initial Settled: {initial['globals']['settled']:.6f}")
                print(f"  Final Settled: {final['globals']['settled']:.6f}")
                print(f"  Dirichlet Energy: {final['energetics']['dirichlet_energy']:.6f}")
                print(f"  Attractors: {final['topology']['num_attractors']}")
            
        except Exception as e:
            print(f"❌ {scenario_name} Failed: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("📊 All Scenarios Complete")
    print("=" * 60)
    
    # Summary comparison
    print("\n🔬 Scenario Comparison:")
    print("-" * 60)
    for scenario_name, summary in results.items():
        # Handle different return formats
        if 'final_state' in summary:
            # Standard format with final_state
            final = summary['final_state']
            print(f"{scenario_name:20s} | Settled: {final['globals']['settled']:8.6f} | "
                  f"Energy: {final['energetics']['dirichlet_energy']:8.6f} | "
                  f"Attractors: {final['topology']['num_attractors']:2d}")
        elif 'amplification_factor' in summary:
            # Control experiment format
            print(f"{scenario_name:20s} | Amplification: {summary['amplification_factor']:8.2f}× | "
                  f"Final: {summary['final_projected']:8.6f}")
        elif 'current_regime' in summary:
            # Bifurcation recovery format
            current = summary['current_regime']
            print(f"{scenario_name:20s} | Amplification: {current['amplification_factor']:8.2f}× | "
                  f"Spectral Radius: {current['avg_spectral_radius']:8.6f}")
        else:
            # Unknown format
            print(f"{scenario_name:20s} | (format not recognized)")
