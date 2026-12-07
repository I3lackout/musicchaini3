"""
Thermodynamic Resource Projection Engine

This layer converts:
- latent field geometry
- role mixtures
- topology influence
- entropy efficiency

into:
- MCCC, Fuel, Gas
- dynamic exchange rates

WITHOUT collapsing back into a reward system.

Core Principle:
Resources are conserved projections of field transformation modes:
- structure generation → MCCC
- exploration propagation → Fuel
- topology perturbation → Gas

Architecture Position:
Observation Operator
    ↓
Latent Field Evolution Φ
    ↓
Influence Geometry (Ψ,H,R,T,C)
    ↓
Stability/Bifurcation Layer
    ↓
Role Mixture Evolution r_u
    ↓
Thermodynamic Resource Projection Engine ← NEW
"""

from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import numpy as np
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RoleMixture:
    """
    Dynamic role composition r_u = (r_c, r_k, r_f)
    
    where:
    - r_c = creator component (basin formation, novelty generation)
    - r_k = contributor component (connectivity, coherence, timing)
    - r_f = fan/listener component (exploration, validation, signal confirmation)
    
    Constraint: r_c + r_k + r_f = 1
    """
    
    user_id: str
    creator_weight: float  # r_c
    contributor_weight: float  # r_k
    fan_weight: float  # r_f
    timestamp: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Ensure role weights sum to 1."""
        total = self.creator_weight + self.contributor_weight + self.fan_weight
        if abs(total - 1.0) > 1e-6:
            logger.warning(f"Role weights sum to {total}, normalizing")
            # Normalize in-place (frozen dataclass workaround)
            object.__setattr__(self, 'creator_weight', self.creator_weight / total)
            object.__setattr__(self, 'contributor_weight', self.contributor_weight / total)
            object.__setattr__(self, 'fan_weight', self.fan_weight / total)
    
    def get_dominant_role(self) -> str:
        """Get the dominant role for this user."""
        weights = {
            'creator': self.creator_weight,
            'contributor': self.contributor_weight,
            'fan': self.fan_weight
        }
        return max(weights, key=weights.get)
    
    def get_role_entropy(self) -> float:
        """
        Compute entropy of role distribution.
        
        High entropy = balanced roles
        Low entropy = specialized role
        """
        weights = np.array([self.creator_weight, self.contributor_weight, self.fan_weight])
        # Avoid log(0)
        weights = np.clip(weights, 1e-10, 1.0)
        entropy = -np.sum(weights * np.log(weights))
        return entropy
    
    def to_vector(self) -> np.ndarray:
        """Convert role mixture to vector."""
        return np.array([self.creator_weight, self.contributor_weight, self.fan_weight])
    
    @classmethod
    def from_vector(cls, user_id: str, vector: np.ndarray, timestamp: datetime = None) -> 'RoleMixture':
        """Create role mixture from vector."""
        # Normalize to ensure sum = 1
        normalized = vector / (np.sum(vector) + 1e-8)
        return cls(
            user_id=user_id,
            creator_weight=float(normalized[0]),
            contributor_weight=float(normalized[1]),
            fan_weight=float(normalized[2]),
            timestamp=timestamp or datetime.now()
        )
    
    def __str__(self) -> str:
        return f"RoleMixture({self.user_id}: C={self.creator_weight:.2f}, K={self.contributor_weight:.2f}, F={self.fan_weight:.2f})"


@dataclass(frozen=True, slots=True)
class ResourceTensor:
    """
    Resource tensor R(u,t) = (M_u, F_u, G_u)
    
    where:
    - M_u = MCCC (structural value density)
    - F_u = Fuel (exploratory propagation energy)
    - G_u = Gas (local perturbation capacity)
    
    These are NOT rewards. They are conserved projections of field transformation modes.
    """
    
    user_id: str
    mccc: float  # Structural value density
    fuel: float  # Exploratory propagation energy
    gas: float  # Local perturbation capacity
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Projection coefficients (for analysis)
    creator_projection: float = 0.0  # Contribution from creator role
    contributor_projection: float = 0.0  # Contribution from contributor role
    fan_projection: float = 0.0  # Contribution from fan role
    
    # Efficiency metrics
    influence_efficiency: float = 1.0  # η(u)
    entropy_penalty: float = 0.0  # Ξ(u)
    
    def get_total_resources(self) -> float:
        """Get total resource magnitude."""
        return self.mccc + self.fuel + self.gas
    
    def get_resource_ratio(self) -> Tuple[float, float, float]:
        """Get normalized resource ratios."""
        total = self.get_total_resources() + 1e-8
        return (self.mccc / total, self.fuel / total, self.gas / total)
    
    def apply_entropy_penalty(self, penalty: float) -> 'ResourceTensor':
        """
        Apply entropy penalty: R'(u) = R(u) / (1 + Ξ(u))
        
        This suppresses spam and chaotic farming.
        """
        suppression_factor = 1.0 / (1.0 + penalty)
        
        return ResourceTensor(
            user_id=self.user_id,
            mccc=self.mccc * suppression_factor,
            fuel=self.fuel * suppression_factor,
            gas=self.gas * suppression_factor,
            timestamp=self.timestamp,
            creator_projection=self.creator_projection,
            contributor_projection=self.contributor_projection,
            fan_projection=self.fan_projection,
            influence_efficiency=self.influence_efficiency,
            entropy_penalty=penalty
        )
    
    def __str__(self) -> str:
        return f"ResourceTensor({self.user_id}: M={self.mccc:.6f}, F={self.fuel:.6f}, G={self.gas:.6f})"


@dataclass(frozen=True, slots=True)
class InfluenceGeometry:
    """
    Influence geometry metrics from latent field analysis.
    
    These represent the physical contributions of a user to field dynamics:
    - C(u): Creation/Novelty (basin formation, long-term replay)
    - T(u): Persistence/Time (trajectory stability, basin longevity)
    - R(u): Resonance (connectivity, coherence, timing)
    - H(u): Exploration entropy (diversity, discovery)
    - Ψ(u): Coherence (traversal quality, semantic flow)
    """
    
    user_id: str
    creation: float  # C(u) - novelty generation, basin creation
    persistence: float  # T(u) - trajectory stability, replay persistence
    resonance: float  # R(u) - connectivity, coherence, timing
    exploration_entropy: float  # H(u) - exploration diversity
    coherence: float  # Ψ(u) - traversal quality, semantic flow
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_vector(self) -> np.ndarray:
        """Convert to vector for computation."""
        return np.array([self.creation, self.persistence, self.resonance, 
                        self.exploration_entropy, self.coherence])
    
    @classmethod
    def from_vector(cls, user_id: str, vector: np.ndarray, timestamp: datetime = None) -> 'InfluenceGeometry':
        """Create from vector."""
        return cls(
            user_id=user_id,
            creation=float(vector[0]),
            persistence=float(vector[1]),
            resonance=float(vector[2]),
            exploration_entropy=float(vector[3]),
            coherence=float(vector[4]),
            timestamp=timestamp or datetime.now()
        )


@dataclass(frozen=True, slots=True)
class FieldTopologyMetrics:
    """
    Global field topology metrics.
    
    - S(Z): Stability landscape (attractor basin stability)
    - B(Z): Bifurcation pressure (topology deformation potential)
    - E(Z): Global entropy state (system disorder)
    - ΔZ_u: Latent topology deformation by user
    """
    
    stability_landscape: float  # S(Z)
    bifurcation_pressure: float  # B(Z)
    global_entropy: float  # E(Z)
    user_deformation: float = 0.0  # ΔZ_u
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_system_phase(self) -> str:
        """
        Determine current system phase.
        
        Returns:
            'stable_attractor', 'exploration', 'chaotic_bifurcation'
        """
        if self.stability_landscape > 0.7 and self.bifurcation_pressure < 0.3:
            return 'stable_attractor'
        elif self.global_entropy > 0.6 and self.stability_landscape < 0.5:
            return 'exploration'
        elif self.bifurcation_pressure > 0.6:
            return 'chaotic_bifurcation'
        else:
            return 'transition'

    def to_dict(self) -> Dict[str, Any]:
        return {
            'stability_landscape': self.stability_landscape,
            'bifurcation_pressure': self.bifurcation_pressure,
            'global_entropy': self.global_entropy,
            'user_deformation': self.user_deformation,
            'system_phase': self.get_system_phase(),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass(frozen=True, slots=True)
class ExchangeRates:
    """
    Dynamic exchange rates between resources.
    
    Rates emerge from scarcity pressure, not fixed constants.
    """
    
    mccc_to_fuel: float  # P_M/F
    fuel_to_gas: float  # P_F/G
    mccc_to_gas: float  # P_M/G
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Supply tensors
    mccc_supply: float = 0.0  # Σ_M
    fuel_supply: float = 0.0  # Σ_F
    gas_supply: float = 0.0  # Σ_G
    
    # Demand tensors
    mccc_demand: float = 0.0  # D_M
    fuel_demand: float = 0.0  # D_F
    gas_demand: float = 0.0  # D_G

    def to_dict(self) -> Dict[str, Any]:
        return {
            'mccc_to_fuel': self.mccc_to_fuel,
            'fuel_to_gas': self.fuel_to_gas,
            'mccc_to_gas': self.mccc_to_gas,
            'mccc_supply': self.mccc_supply,
            'fuel_supply': self.fuel_supply,
            'gas_supply': self.gas_supply,
            'mccc_demand': self.mccc_demand,
            'fuel_demand': self.fuel_demand,
            'gas_demand': self.gas_demand,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }
    
    def get_phase_adjusted_rates(self, system_phase: str) -> 'ExchangeRates':
        """
        Adjust rates based on system phase.
        
        Phase-dependent pricing:
        - Stable attractor: MCCC expensive, Fuel cheap
        - Exploration: Fuel expensive, MCCC lower
        - Chaotic bifurcation: Gas extremely expensive
        """
        if system_phase == 'stable_attractor':
            # MCCC expensive, Fuel cheap
            return ExchangeRates(
                mccc_to_fuel=self.mccc_to_fuel * 1.5,
                fuel_to_gas=self.fuel_to_gas * 0.8,
                mccc_to_gas=self.mccc_to_gas * 1.2,
                timestamp=self.timestamp,
                mccc_supply=self.mccc_supply,
                fuel_supply=self.fuel_supply,
                gas_supply=self.gas_supply,
                mccc_demand=self.mccc_demand,
                fuel_demand=self.fuel_demand,
                gas_demand=self.gas_demand
            )
        elif system_phase == 'exploration':
            # Fuel expensive, MCCC lower
            return ExchangeRates(
                mccc_to_fuel=self.mccc_to_fuel * 0.7,
                fuel_to_gas=self.fuel_to_gas * 1.3,
                mccc_to_gas=self.mccc_to_gas * 0.9,
                timestamp=self.timestamp,
                mccc_supply=self.mccc_supply,
                fuel_supply=self.fuel_supply,
                gas_supply=self.gas_supply,
                mccc_demand=self.mccc_demand,
                fuel_demand=self.fuel_demand,
                gas_demand=self.gas_demand
            )
        elif system_phase == 'chaotic_bifurcation':
            # Gas extremely expensive
            return ExchangeRates(
                mccc_to_fuel=self.mccc_to_fuel * 1.0,
                fuel_to_gas=self.fuel_to_gas * 2.0,
                mccc_to_gas=self.mccc_to_gas * 1.8,
                timestamp=self.timestamp,
                mccc_supply=self.mccc_supply,
                fuel_supply=self.fuel_supply,
                gas_supply=self.gas_supply,
                mccc_demand=self.mccc_demand,
                fuel_demand=self.fuel_demand,
                gas_demand=self.gas_demand
            )
        else:
            # Transition phase - moderate rates
            return self


class ThermodynamicResourceProjectionEngine:
    """
    Main engine for thermodynamic resource projection.
    
    Implements the unified resource projection equation:
    R(u,t) = Π(r_u(t), ΔZ_u, η(u), S(Z), B(Z), E(Z))
    
    Where:
    - r_u = dynamic role mixture
    - ΔZ_u = latent topology deformation
    - η(u) = influence efficiency
    - S(Z) = stability landscape
    - B(Z) = bifurcation pressure
    - E(Z) = global entropy state
    - Π = resource projection operator
    """
    
    def __init__(self, engine_id: str = "thermodynamic_resource_projection"):
        """
        Initialize thermodynamic resource projection engine.
        
        Args:
            engine_id: Unique identifier
        """
        self.engine_id = engine_id
        
        # Projection coefficients (tunable parameters)
        self.alpha = 1.0  # MCCC projection coefficient
        self.beta = 1.0  # Fuel projection coefficient
        self.gamma = 1.0  # Gas projection coefficient
        
        # Role evolution parameters
        self.role_learning_rate = 0.1  # λ for role evolution
        
        # Entropy penalty parameters
        self.entropy_penalty_weight = 1.0
        
        # State tracking
        self.role_mixtures: Dict[str, RoleMixture] = {}
        self.resource_history: Dict[str, List[ResourceTensor]] = {}
        self.exchange_rates_history: List[ExchangeRates] = []
        
        logger.info(f"🧬 Thermodynamic Resource Projection Engine initialized: {engine_id}")
    
    def compute_influence_efficiency(self, 
                                    influence_geometry: InfluenceGeometry,
                                    topology_metrics: FieldTopologyMetrics) -> float:
        """
        Compute influence efficiency η(u).
        
        Efficiency = coherent deformation / total influence
        High efficiency = low-entropy, coherent influence
        Low efficiency = chaotic, noisy influence
        """
        # Total influence magnitude
        total_influence = float(np.linalg.norm(influence_geometry.to_vector()))
        
        if total_influence < 1e-8:
            return 0.0
        
        # Coherence component (higher is better) — geometry is clamped ≥ 0 upstream
        coherence_score = max(0.0, float(influence_geometry.coherence))
        
        # Stability alignment (higher is better)
        stability_alignment = max(0.0, float(topology_metrics.stability_landscape))
        
        # Entropy penalty (lower is better)
        entropy_penalty = max(0.0, float(influence_geometry.exploration_entropy)) * 0.5
        
        # Primary signal + resonance/persistence fallback when Ψ is weak
        primary = coherence_score * stability_alignment
        fallback = (
            max(0.0, float(influence_geometry.resonance)) * 0.35
            + max(0.0, float(influence_geometry.persistence)) * 0.25
        )
        signal = max(primary, fallback)
        
        efficiency = signal / (1.0 + entropy_penalty)
        
        # Floor for real influence events (avoids η≈0 shadow rows when tier rewards exist)
        if signal > 1e-6:
            efficiency = max(efficiency, 0.05)
        
        return float(np.clip(efficiency, 0.0, 1.0))
    
    def compute_entropy_penalty(self,
                               influence_geometry: InfluenceGeometry,
                               topology_metrics: FieldTopologyMetrics) -> float:
        """
        Compute entropy injection Ξ(u).
        
        Ξ(u) = coherent deformation / noise introduced
        
        High penalty = spam, chaotic farming
        Low penalty = coherent, low-noise influence
        """
        # Coherent deformation (positive)
        coherent_deformation = (
            max(0.0, float(influence_geometry.coherence))
            * max(0.0, float(influence_geometry.resonance))
            * max(0.0, float(topology_metrics.stability_landscape))
        )
        
        # Noise introduced (negative)
        noise_introduced = (
            max(0.0, float(influence_geometry.exploration_entropy))
            * max(0.0, float(topology_metrics.global_entropy))
        )
        
        if coherent_deformation < 1e-8:
            return min(10.0, 1.0 + noise_introduced * 5.0)
        
        # Entropy penalty
        penalty = self.entropy_penalty_weight * (noise_introduced / coherent_deformation)
        
        return penalty
    
    def project_mccc(self,
                    role_mixture: RoleMixture,
                    influence_geometry: InfluenceGeometry,
                    topology_metrics: FieldTopologyMetrics,
                    efficiency: float) -> float:
        """
        Project MCCC (structural value density).
        
        M_u = α·r_c·C(u)·T(u)·S(Z)·η(u)
        
        Interpretation:
        - creator-heavy role
        - persistent basin formation
        - stable long-term topology
        - efficient low-entropy influence
        """
        creator_component = role_mixture.creator_weight
        creation = influence_geometry.creation
        persistence = influence_geometry.persistence
        stability = topology_metrics.stability_landscape
        
        mccc = (self.alpha * 
                creator_component * 
                creation * 
                persistence * 
                stability * 
                efficiency)
        
        return max(0.0, mccc)
    
    def project_fuel(self,
                    role_mixture: RoleMixture,
                    influence_geometry: InfluenceGeometry,
                    efficiency: float) -> float:
        """
        Project Fuel (exploratory propagation energy).
        
        F_u = β·r_f·H(u)·Ψ(u)·η(u)
        
        Interpretation:
        - exploration diversity
        - coherent traversal
        - efficient semantic movement
        """
        fan_component = role_mixture.fan_weight
        exploration_entropy = influence_geometry.exploration_entropy
        coherence = influence_geometry.coherence
        
        fuel = (self.beta * 
                fan_component * 
                exploration_entropy * 
                coherence * 
                efficiency)
        
        return max(0.0, fuel)
    
    def project_gas(self,
                   role_mixture: RoleMixture,
                   influence_geometry: InfluenceGeometry,
                   topology_metrics: FieldTopologyMetrics,
                   efficiency: float) -> float:
        """
        Project Gas (local perturbation capacity).
        
        G_u = γ·r_k·R(u)·B(Z)·ΔZ_u
        
        Interpretation:
        - timing influence
        - routing
        - resonance shaping
        - local topology steering
        """
        contributor_component = role_mixture.contributor_weight
        resonance = influence_geometry.resonance
        bifurcation = topology_metrics.bifurcation_pressure
        deformation = topology_metrics.user_deformation
        
        gas = (self.gamma * 
               contributor_component * 
               resonance * 
               bifurcation * 
               deformation * 
               efficiency)
        
        return max(0.0, gas)
    
    def project_resources(self,
                         role_mixture: RoleMixture,
                         influence_geometry: InfluenceGeometry,
                         topology_metrics: FieldTopologyMetrics) -> ResourceTensor:
        """
        Project resources using unified equation:
        R(u,t) = Π(r_u(t), ΔZ_u, η(u), S(Z), B(Z), E(Z))
        """
        # Compute influence efficiency
        efficiency = self.compute_influence_efficiency(influence_geometry, topology_metrics)
        
        # Compute entropy penalty
        entropy_penalty = self.compute_entropy_penalty(influence_geometry, topology_metrics)
        
        # Project individual resources
        mccc = self.project_mccc(role_mixture, influence_geometry, topology_metrics, efficiency)
        fuel = self.project_fuel(role_mixture, influence_geometry, efficiency)
        gas = self.project_gas(role_mixture, influence_geometry, topology_metrics, efficiency)
        
        # Create resource tensor
        resource_tensor = ResourceTensor(
            user_id=role_mixture.user_id,
            mccc=mccc,
            fuel=fuel,
            gas=gas,
            creator_projection=role_mixture.creator_weight,
            contributor_projection=role_mixture.contributor_weight,
            fan_projection=role_mixture.fan_weight,
            influence_efficiency=efficiency,
            entropy_penalty=entropy_penalty
        )
        
        # Apply entropy penalty
        resource_tensor = resource_tensor.apply_entropy_penalty(entropy_penalty)
        
        return resource_tensor
    
    def evolve_role_mixture(self,
                           current_mixture: RoleMixture,
                           influence_geometry: InfluenceGeometry) -> RoleMixture:
        """
        Evolve role mixture dynamically:
        r_u(t+1) = softmax(r_u(t) + λ·[ΔC, ΔR, ΔH])
        
        Meaning:
        - creator weight rises from basin creation
        - fan weight rises from exploration quality
        - contributor weight rises from resonance shaping
        """
        # Compute role deltas
        delta_creation = influence_geometry.creation * 0.1
        delta_resonance = influence_geometry.resonance * 0.1
        delta_exploration = influence_geometry.exploration_entropy * 0.1
        
        # Apply learning rate
        delta_vector = np.array([delta_creation, delta_resonance, delta_exploration])
        delta_vector = delta_vector * self.role_learning_rate
        
        # Update role weights
        current_vector = current_mixture.to_vector()
        updated_vector = current_vector + delta_vector
        
        # Apply softmax to ensure sum = 1
        exp_vector = np.exp(updated_vector - np.max(updated_vector))  # Numerical stability
        normalized_vector = exp_vector / np.sum(exp_vector)
        
        # Create new role mixture
        new_mixture = RoleMixture.from_vector(
            user_id=current_mixture.user_id,
            vector=normalized_vector,
            timestamp=datetime.now()
        )
        
        # Store updated mixture
        self.role_mixtures[current_mixture.user_id] = new_mixture
        
        return new_mixture
    
    def compute_exchange_rates(self,
                             resource_tensors: List[ResourceTensor],
                             topology_metrics: FieldTopologyMetrics) -> ExchangeRates:
        """
        Compute dynamic exchange rates from scarcity pressure.
        
        Rate(M↔F) ~ demand for structure / available structural stability
        Rate(F↔G) ~ exploration pressure / local perturbation capacity
        """
        # Compute supply tensors
        mccc_supply = sum(rt.mccc for rt in resource_tensors) + 1e-8
        fuel_supply = sum(rt.fuel for rt in resource_tensors) + 1e-8
        gas_supply = sum(rt.gas for rt in resource_tensors) + 1e-8
        
        # Compute demand tensors (inverse of supply for scarcity)
        mccc_demand = 1.0 / (mccc_supply + 1e-8)
        fuel_demand = 1.0 / (fuel_supply + 1e-8)
        gas_demand = 1.0 / (gas_supply + 1e-8)
        
        # Compute exchange rates
        mccc_to_fuel = (mccc_demand / fuel_demand) * (fuel_supply / mccc_supply)
        fuel_to_gas = (fuel_demand / gas_demand) * (gas_supply / fuel_supply)
        mccc_to_gas = (mccc_demand / gas_demand) * (gas_supply / mccc_supply)
        
        # Normalize rates
        total_rate = mccc_to_fuel + fuel_to_gas + mccc_to_gas + 1e-8
        mccc_to_fuel /= total_rate
        fuel_to_gas /= total_rate
        mccc_to_gas /= total_rate
        
        exchange_rates = ExchangeRates(
            mccc_to_fuel=mccc_to_fuel,
            fuel_to_gas=fuel_to_gas,
            mccc_to_gas=mccc_to_gas,
            mccc_supply=mccc_supply,
            fuel_supply=fuel_supply,
            gas_supply=gas_supply,
            mccc_demand=mccc_demand,
            fuel_demand=fuel_demand,
            gas_demand=gas_demand
        )
        
        # Store in history
        self.exchange_rates_history.append(exchange_rates)
        if len(self.exchange_rates_history) > 1000:
            self.exchange_rates_history = self.exchange_rates_history[-500:]
        
        return exchange_rates
    
    def process_user_resources(self,
                              user_id: str,
                              influence_geometry: InfluenceGeometry,
                              topology_metrics: FieldTopologyMetrics) -> ResourceTensor:
        """
        Complete resource projection pipeline for a single user.
        
        Pipeline:
        1. Get or initialize role mixture
        2. Evolve role mixture based on influence
        3. Project resources
        4. Store in history
        """
        # Get or initialize role mixture
        if user_id not in self.role_mixtures:
            # Initialize with balanced roles
            self.role_mixtures[user_id] = RoleMixture(
                user_id=user_id,
                creator_weight=0.33,
                contributor_weight=0.34,
                fan_weight=0.33
            )
        
        current_mixture = self.role_mixtures[user_id]
        
        # Evolve role mixture
        evolved_mixture = self.evolve_role_mixture(current_mixture, influence_geometry)
        
        # Project resources
        resource_tensor = self.project_resources(evolved_mixture, influence_geometry, topology_metrics)
        
        # Store in history
        if user_id not in self.resource_history:
            self.resource_history[user_id] = []
        self.resource_history[user_id].append(resource_tensor)
        
        # Keep history manageable
        if len(self.resource_history[user_id]) > 1000:
            self.resource_history[user_id] = self.resource_history[user_id][-500:]
        
        return resource_tensor
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system-wide resource metrics."""
        # Aggregate all resource tensors
        all_tensors = []
        for user_tensors in self.resource_history.values():
            all_tensors.extend(user_tensors)
        
        if not all_tensors:
            return {'error': 'No resource history available'}
        
        # Compute statistics
        total_mccc = sum(rt.mccc for rt in all_tensors)
        total_fuel = sum(rt.fuel for rt in all_tensors)
        total_gas = sum(rt.gas for rt in all_tensors)
        
        avg_efficiency = np.mean([rt.influence_efficiency for rt in all_tensors])
        avg_entropy_penalty = np.mean([rt.entropy_penalty for rt in all_tensors])
        
        # Role distribution
        role_distributions = [rm.to_vector() for rm in self.role_mixtures.values()]
        avg_creator = np.mean([rd[0] for rd in role_distributions]) if role_distributions else 0.0
        avg_contributor = np.mean([rd[1] for rd in role_distributions]) if role_distributions else 0.0
        avg_fan = np.mean([rd[2] for rd in role_distributions]) if role_distributions else 0.0
        
        return {
            'engine_id': self.engine_id,
            'total_users': len(self.role_mixtures),
            'total_mccc': total_mccc,
            'total_fuel': total_fuel,
            'total_gas': total_gas,
            'avg_efficiency': avg_efficiency,
            'avg_entropy_penalty': avg_entropy_penalty,
            'avg_creator_weight': avg_creator,
            'avg_contributor_weight': avg_contributor,
            'avg_fan_weight': avg_fan,
            'total_resource_tensors': len(all_tensors),
            'exchange_rates_count': len(self.exchange_rates_history)
        }


# Global thermodynamic resource projection engine
_thermodynamic_resource_projection_engine = None


def get_thermodynamic_resource_projection_engine(engine_id: str = "thermodynamic_resource_projection") -> ThermodynamicResourceProjectionEngine:
    """Get global thermodynamic resource projection engine."""
    global _thermodynamic_resource_projection_engine
    if _thermodynamic_resource_projection_engine is None:
        _thermodynamic_resource_projection_engine = ThermodynamicResourceProjectionEngine(engine_id)
    return _thermodynamic_resource_projection_engine


def project_user_resources(user_id: str,
                           influence_geometry: InfluenceGeometry,
                           topology_metrics: FieldTopologyMetrics) -> ResourceTensor:
    """Project resources for a single user."""
    engine = get_thermodynamic_resource_projection_engine()
    return engine.process_user_resources(user_id, influence_geometry, topology_metrics)


def compute_system_exchange_rates(resource_tensors: List[ResourceTensor],
                                 topology_metrics: FieldTopologyMetrics) -> ExchangeRates:
    """Compute system-wide exchange rates."""
    engine = get_thermodynamic_resource_projection_engine()
    return engine.compute_exchange_rates(resource_tensors, topology_metrics)


def get_system_metrics() -> Dict[str, Any]:
    """Get system-wide resource metrics."""
    engine = get_thermodynamic_resource_projection_engine()
    return engine.get_system_metrics()
