"""
Stability Bifurcation Engine

Compute local Hessians of E(Φ), detect attractor basins, identify phase transition regions.

This implements the missing unifying variational principle that makes all vectors
(Ψ/H/R/T/C, μ(u), MCCC/Fuel/Gas) derived consequences rather
than independent axes.

Core transformation:
- From: Independent axes (skill ranking, resource counters, membership tiers)
- To: Unified variational principle E(Φ) with stability tensor S(x,t) and bifurcation trigger B(x,t)

Key components:
🔻 Stability Tensor S(x,t): resistance to deformation, basin depth, attractor rigidity
🔻 Bifurcation Trigger B(x,t): when small μ(u) causes large topology change
🔻 Critical Mass Function C(x): ∂²E/∂Φ² - how close region is to phase change

This provides the scalar "what system prefers locally" functional that answers:
- Where is system structurally fragile or locked?
- What determines virality thresholds, skill ceilings, attractor collapse?
- When will system reorganize next?

Unifying equation:
∂tΦ = -∇E(Φ) + Σμ(u)·I(u,t) + ξ(t)
E(Φ) = α·H(Φ) + β·Ω(Φ) - γ·C(Φ) + δ·S(Φ)
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import numpy as np
import hashlib
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class StabilityTensor:
    """
    Stability Tensor S(x,t) - local field stability metrics.
    
    Measures resistance to deformation, basin depth, attractor rigidity.
    """
    
    position_hash: str
    timestamp: datetime
    
    # Tensor components (2x2 for 2D semantic space)
    deformation_resistance: float = 1.0  # Resistance to field changes
    basin_depth: float = 0.0          # Depth of attractor basin
    attractor_rigidity: float = 1.0     # How rigid the attractor is
    stability_determinant: float = 1.0     # Determinant of stability matrix
    
    def __post_init__(self):
        # Compute stability determinant from components
        self.stability_determinant = (
            self.deformation_resistance * self.attractor_rigidity - 
            self.basin_depth * self.basin_depth  # Simplified 2x2 determinant
        )
    
    def compute_local_stability(self) -> float:
        """Compute overall local stability measure."""
        # Higher determinant = more stable
        return min(1.0, self.stability_determinant / 2.0)
    
    def is_stable_basin(self) -> bool:
        """Check if this is a stable attractor basin."""
        return (self.stability_determinant > 0.5 and 
                self.basin_depth > 0.3 and 
                self.attractor_rigidity > 0.6)
    
    def get_deformation_resistance_matrix(self) -> np.ndarray:
        """Get full deformation resistance matrix."""
        return np.array([
            [self.deformation_resistance, self.basin_depth],
            [self.basin_depth, self.attractor_rigidity]
        ])
    
    def __str__(self) -> str:
        return f"StabilityTensor({self.position_hash[:8]}...:{self.compute_local_stability():.2f})"


@dataclass(frozen=True, slots=True)
class BifurcationTrigger:
    """
    Bifurcation Trigger B(x,t) - detects topology changes.
    
    Identifies when small μ(u) causes large topology change.
    """
    
    position_hash: str
    timestamp: datetime
    
    # Bifurcation metrics
    sensitivity: float = 0.0          # Sensitivity to perturbations
    topology_change_threshold: float = 1.0  # Threshold for topology change
    phase_transition_probability: float = 0.0  # Probability of phase transition
    critical_perturbation_magnitude: float = 1.0  # Critical perturbation size
    
    def compute_bifurcation_strength(self) -> float:
        """Compute overall bifurcation strength."""
        return self.sensitivity * self.phase_transition_probability
    
    def is_near_bifurcation(self) -> bool:
        """Check if system is near bifurcation point."""
        return (self.sensitivity > 0.7 and 
                self.phase_transition_probability > 0.5)
    
    def get_critical_threshold(self) -> float:
        """Get critical perturbation threshold."""
        return self.topology_change_threshold * self.critical_perturbation_magnitude
    
    def __str__(self) -> str:
        return f"BifurcationTrigger({self.position_hash[:8]}...:{self.compute_bifurcation_strength():.2f})"


@dataclass(frozen=True, slots=True)
class CriticalMassFunction:
    """
    Critical Mass Function C(x) = ∂²E/∂Φ² - phase change proximity.
    
    Measures how close region is to phase transition.
    """
    
    position_hash: str
    timestamp: datetime
    
    # Critical mass components
    energy_curvature: float = 0.0      # ∂²E/∂Φ²
    phase_distance: float = 1.0          # Distance to phase boundary
    transition_barrier: float = 1.0        # Energy barrier to transition
    critical_mass_threshold: float = 1.0  # Critical mass for transition
    
    def compute_criticality(self) -> float:
        """Compute overall criticality measure."""
        # Higher curvature + lower phase distance = more critical
        curvature_factor = min(1.0, abs(self.energy_curvature) / 2.0)
        distance_factor = max(0.0, 1.0 - self.phase_distance)
        
        return (curvature_factor + distance_factor) / 2.0
    
    def is_near_critical_point(self) -> bool:
        """Check if near critical point."""
        return (self.compute_criticality() > 0.6 and 
                self.phase_distance < 0.3)
    
    def get_transition_probability(self) -> float:
        """Get probability of phase transition."""
        if self.phase_distance <= 0:
            return 1.0
        
        # Exponential decay with distance
        return math.exp(-self.phase_distance / self.transition_barrier)
    
    def __str__(self) -> str:
        return f"CriticalMass({self.position_hash[:8]}...:{self.compute_criticality():.2f})"


class StabilityBifurcationEngine:
    """
    Stability bifurcation engine - unifying variational principle.
    
    Provides the scalar "what system prefers locally" functional that makes
    all other vectors derived consequences rather than independent axes.
    """
    
    def __init__(self, engine_id: str = "stability_bifurcation_engine"):
        """
        Initialize stability bifurcation engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.stability_tensors: Dict[str, StabilityTensor] = {}  # position_hash -> tensor
        self.bifurcation_triggers: Dict[str, BifurcationTrigger] = {}  # position_hash -> trigger
        self.critical_mass_functions: Dict[str, CriticalMassFunction] = {}  # position_hash -> function
        
        # Energy functional parameters
        self.energy_alpha = 0.3   # Entropy weight
        self.energy_beta = 0.2      # Interaction friction weight
        self.energy_gamma = 0.4     # Coherence weight
        self.energy_delta = 0.1     # Stability weight
        
        # Bifurcation detection parameters
        self.bifurcation_sensitivity = 0.1
        self.critical_mass_threshold = 0.7
        
        logger.info(f"🔻 Stability Bifurcation Engine initialized: {engine_id}")
    
    def compute_energy_functional(self, field_density: Dict[str, float],
                            field_coherence: Dict[str, float],
                            field_entropy: Dict[str, float],
                            field_stability: Dict[str, float]) -> float:
        """
        Compute unified energy functional E(Φ).
        
        E(Φ) = α·H(Φ) + β·Ω(Φ) - γ·C(Φ) + δ·S(Φ)
        
        Args:
            field_density: Interaction density values
            field_coherence: Coherence density values
            field_entropy: Entropy density values
            field_stability: Stability density values
            
        Returns:
            Total energy functional value
        """
        # Compute integrals over space
        total_density = sum(field_density.values())
        total_coherence = sum(field_coherence.values())
        total_entropy = sum(field_entropy.values())
        total_stability = sum(field_stability.values())
        
        # Energy functional
        energy = (self.energy_alpha * total_entropy +
                  self.energy_beta * total_density +
                  -self.energy_gamma * total_coherence +
                  self.energy_delta * total_stability)
        
        return energy
    
    def compute_local_hessian(self, position_hash: str,
                          field_values: Dict[str, float]) -> np.ndarray:
        """
        Compute local Hessian of energy functional.
        
        Hessian = ∇²E(Φ) - matrix of second derivatives
        """
        # Simplified Hessian computation (2x2 matrix)
        # In full implementation would compute actual second derivatives
        
        # Get local field values
        local_density = field_values.get('density', 0.0)
        local_coherence = field_values.get('coherence', 0.0)
        local_stability = field_values.get('stability', 1.0)
        
        # Compute second derivatives (simplified)
        d2E_ddensity = self.energy_beta  # ∂²E/∂density²
        d2E_dcoherence = -self.energy_gamma  # ∂²E/∂coherence²
        d2E_dstability = self.energy_delta  # ∂²E/∂stability²
        
        # Cross derivatives (simplified)
        d2E_density_coherence = 0.01  # Small coupling
        d2E_density_stability = 0.01
        d2E_coherence_stability = 0.01
        
        # Construct Hessian matrix
        hessian = np.array([
            [d2E_ddensity, d2E_density_coherence],
            [d2E_density_coherence, d2E_dcoherence]
        ])
        
        return hessian
    
    def create_stability_tensor(self, position_hash: str,
                           field_values: Dict[str, float]) -> StabilityTensor:
        """
        Create stability tensor for position.
        
        Args:
            position_hash: Position identifier
            field_values: Local field values
            
        Returns:
            Stability tensor
        """
        # Compute local Hessian
        hessian = self.compute_local_hessian(position_hash, field_values)
        
        # Extract stability metrics from Hessian
        eigenvalues = np.linalg.eigvals(hessian)
        
        # Deformation resistance = minimum eigenvalue (stability)
        deformation_resistance = max(0.1, min(eigenvalues))
        
        # Basin depth = trace of Hessian (overall curvature)
        basin_depth = abs(np.trace(hessian)) / 2.0
        
        # Attractor rigidity = condition number (stability vs flexibility)
        condition_number = np.linalg.cond(hessian)
        attractor_rigidity = min(2.0, condition_number / 10.0)
        
        tensor = StabilityTensor(
            position_hash=position_hash,
            timestamp=datetime.now(),
            deformation_resistance=deformation_resistance,
            basin_depth=basin_depth,
            attractor_rigidity=attractor_rigidity
        )
        
        self.stability_tensors[position_hash] = tensor
        return tensor
    
    def create_bifurcation_trigger(self, position_hash: str,
                                field_values: Dict[str, float],
                                user_coupling: Dict[str, float]) -> BifurcationTrigger:
        """
        Create bifurcation trigger for position.
        
        Args:
            position_hash: Position identifier
            field_values: Local field values
            user_coupling: User coupling strengths
            
        Returns:
            Bifurcation trigger
        """
        # Compute sensitivity to perturbations
        total_coupling = sum(user_coupling.values())
        sensitivity = min(1.0, total_coupling / 5.0)  # Normalize
        
        # Compute topology change threshold
        stability_tensor = self.stability_tensors.get(position_hash)
        if stability_tensor:
            threshold = stability_tensor.deformation_resistance * 2.0
        else:
            threshold = 1.0
        
        # Compute phase transition probability
        critical_function = self.critical_mass_functions.get(position_hash)
        if critical_function:
            phase_probability = critical_function.get_transition_probability()
        else:
            phase_probability = 0.1  # Default
        
        # Critical perturbation magnitude
        critical_perturbation = threshold * (1.0 + phase_probability)
        
        trigger = BifurcationTrigger(
            position_hash=position_hash,
            timestamp=datetime.now(),
            sensitivity=sensitivity,
            topology_change_threshold=threshold,
            phase_transition_probability=phase_probability,
            critical_perturbation_magnitude=critical_perturbation
        )
        
        self.bifurcation_triggers[position_hash] = trigger
        return trigger
    
    def create_critical_mass_function(self, position_hash: str,
                                  field_values: Dict[str, float]) -> CriticalMassFunction:
        """
        Create critical mass function for position.
        
        Args:
            position_hash: Position identifier
            field_values: Local field values
            
        Returns:
            Critical mass function
        """
        # Compute energy curvature (∂²E/∂Φ²)
        hessian = self.compute_local_hessian(position_hash, field_values)
        energy_curvature = np.trace(hessian)  # Simplified curvature
        
        # Compute phase distance (distance to phase boundary)
        field_density = field_values.get('density', 0.0)
        field_coherence = field_values.get('coherence', 0.0)
        
        # Phase distance based on stability vs activity
        phase_distance = abs(field_coherence - field_density) / (1.0 + field_density)
        
        # Transition barrier
        transition_barrier = 1.0 + energy_curvature * 0.5
        
        # Critical mass threshold
        critical_threshold = self.critical_mass_threshold
        
        function = CriticalMassFunction(
            position_hash=position_hash,
            timestamp=datetime.now(),
            energy_curvature=energy_curvature,
            phase_distance=phase_distance,
            transition_barrier=transition_barrier,
            critical_mass_threshold=critical_threshold
        )
        
        self.critical_mass_functions[position_hash] = function
        return function
    
    def detect_attractor_basins(self, field_values: Dict[str, Dict[str, float]]) -> List[str]:
        """
        Detect attractor basins in the field.
        
        Args:
            field_values: Field values for all positions
            
        Returns:
            List of position hashes that are attractor basins
        """
        basins = []
        
        for position_hash, local_values in field_values.items():
            stability_tensor = self.stability_tensors.get(position_hash)
            if stability_tensor and stability_tensor.is_stable_basin():
                basins.append(position_hash)
        
        return basins
    
    def identify_phase_transition_regions(self, field_values: Dict[str, Dict[str, float]]) -> List[str]:
        """
        Identify regions near phase transitions.
        
        Args:
            field_values: Field values for all positions
            
        Returns:
            List of position hashes near critical points
        """
        critical_regions = []
        
        for position_hash, local_values in field_values.items():
            critical_function = self.critical_mass_functions.get(position_hash)
            if critical_function and critical_function.is_near_critical_point():
                critical_regions.append(position_hash)
        
        return critical_regions
    
    def compute_system_stability_metrics(self) -> Dict[str, Any]:
        """
        Compute overall system stability metrics.
        
        Returns:
            System stability statistics
        """
        if not self.stability_tensors:
            return {'error': 'No stability tensors computed'}
        
        # Aggregate stability metrics
        stabilities = [tensor.compute_local_stability() for tensor in self.stability_tensors.values()]
        basin_depths = [tensor.basin_depth for tensor in self.stability_tensors.values()]
        rigidities = [tensor.attractor_rigidity for tensor in self.stability_tensors.values()]
        
        # Bifurcation metrics
        bifurcation_strengths = [
            trigger.compute_bifurcation_strength() 
            for trigger in self.bifurcation_triggers.values()
        ]
        
        # Critical mass metrics
        criticalities = [
            function.compute_criticality() 
            for function in self.critical_mass_functions.values()
        ]
        
        return {
            'total_positions': len(self.stability_tensors),
            'average_stability': sum(stabilities) / len(stabilities) if stabilities else 0.0,
            'average_basin_depth': sum(basin_depths) / len(basin_depths) if basin_depths else 0.0,
            'average_rigidity': sum(rigidities) / len(rigidities) if rigidities else 0.0,
            'stable_basins': len([t for t in self.stability_tensors.values() if t.is_stable_basin()]),
            'bifurcation_regions': len([t for t in self.bifurcation_triggers.values() if t.is_near_bifurcation()]),
            'critical_regions': len([f for f in self.critical_mass_functions.values() if f.is_near_critical_point()]),
            'average_criticality': sum(criticalities) / len(criticalities) if criticalities else 0.0,
            'system_phase_state': self._classify_system_phase(stabilities, criticalities)
        }
    
    def _classify_system_phase(self, stabilities: List[float], criticalities: List[float]) -> str:
        """Classify overall system phase state."""
        avg_stability = sum(stabilities) / len(stabilities) if stabilities else 0.0
        avg_criticality = sum(criticalities) / len(criticalities) if criticalities else 0.0
        
        if avg_criticality > 0.7:
            return "critical_transition"
        elif avg_stability > 0.7:
            return "stable_attractor"
        elif avg_stability > 0.4:
            return "metastable"
        else:
            return "unstable"
    
    def predict_system_reorganization(self, field_values: Dict[str, Dict[str, float]],
                               time_horizon: timedelta = None) -> Dict[str, Any]:
        """
        Predict where system will reorganize next.
        
        Args:
            field_values: Current field values
            time_horizon: Time horizon for prediction
            
        Returns:
            Reorganization prediction
        """
        if time_horizon is None:
            time_horizon = timedelta(hours=24)  # Default 24 hours
        
        # Identify critical regions
        critical_regions = self.identify_phase_transition_regions(field_values)
        
        # Compute reorganization probability
        if not critical_regions:
            return {
                'reorganization_probability': 0.1,
                'critical_regions': [],
                'predicted_changes': [],
                'time_horizon_hours': time_horizon.total_seconds() / 3600
            }
        
        # Analyze bifurcation triggers
        bifurcation_regions = [
            pos_hash for pos_hash, trigger in self.bifurcation_triggers.items()
            if trigger.is_near_bifurcation()
        ]
        
        # Predict changes based on critical regions and bifurcations
        predicted_changes = []
        for region in critical_regions:
            bifurcation_trigger = self.bifurcation_triggers.get(region)
            if bifurcation_trigger:
                predicted_changes.append({
                    'region': region,
                    'change_type': 'phase_transition',
                    'probability': bifurcation_trigger.phase_transition_probability,
                    'critical_perturbation': bifurcation_trigger.critical_perturbation_magnitude
                })
        
        # Overall reorganization probability
        reorganization_prob = min(1.0, len(critical_regions) * 0.3)
        
        return {
            'reorganization_probability': reorganization_prob,
            'critical_regions': critical_regions,
            'bifurcation_regions': bifurcation_regions,
            'predicted_changes': predicted_changes,
            'time_horizon_hours': time_horizon.total_seconds() / 3600,
            'system_phase': self._classify_system_phase(
                [t.compute_local_stability() for t in self.stability_tensors.values()],
                [f.compute_criticality() for f in self.critical_mass_functions.values()]
            )
        }
    
    def get_engine_statistics(self) -> Dict[str, Any]:
        """Get comprehensive engine statistics."""
        return {
            'engine_id': self.engine_id,
            'stability_tensors': len(self.stability_tensors),
            'bifurcation_triggers': len(self.bifurcation_triggers),
            'critical_mass_functions': len(self.critical_mass_functions),
            'energy_parameters': {
                'alpha': self.energy_alpha,
                'beta': self.energy_beta,
                'gamma': self.energy_gamma,
                'delta': self.energy_delta
            },
            'system_stability': self.compute_system_stability_metrics()
        }


# Global stability bifurcation engine
_stability_bifurcation_engine = None


def get_stability_bifurcation_engine(engine_id: str = "stability_bifurcation_engine") -> StabilityBifurcationEngine:
    """Get global stability bifurcation engine."""
    global _stability_bifurcation_engine
    if _stability_bifurcation_engine is None:
        _stability_bifurcation_engine = StabilityBifurcationEngine(engine_id)
    return _stability_bifurcation_engine


def compute_field_stability(position_hash: str, field_values: Dict[str, float]) -> StabilityTensor:
    """Compute field stability using global engine."""
    engine = get_stability_bifurcation_engine()
    return engine.create_stability_tensor(position_hash, field_values)


def detect_system_bifurcations(field_values: Dict[str, Dict[str, float]]) -> List[str]:
    """Detect system bifurcations using global engine."""
    engine = get_stability_bifurcation_engine()
    return engine.identify_phase_transition_regions(field_values)


def predict_system_reorganization(field_values: Dict[str, Dict[str, float]], 
                             time_horizon: timedelta = None) -> Dict[str, Any]:
    """Predict system reorganization using global engine."""
    engine = get_stability_bifurcation_engine()
    return engine.predict_system_reorganization(field_values, time_horizon)
