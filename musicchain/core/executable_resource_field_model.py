"""
Executable Resource Field Model

Implement MCCC/Fuel/Gas as continuous densities over semantic space.

This transforms discrete counters into continuous multi-field system driven by
interaction density, coherence, and strain, creating self-regulating semantic
ecosystem.

Core transformation:
- From: resources = counters +1 per play -1 per cost
- To: resources = fields over interaction geometry MCCC(x,t), Fuel(x,t), Gas(x,t)

Where:
- x = track-state (semantic + structural position)
- t = time
- system evolves by interaction flow, not events

Field equations:
∂t MCCC = α · coherence(Φ) · engagement_density - β · entropy(Φ)
∂t Fuel = γ · novelty_flux(Φ) - δ · saturation(Φ)
∂t Gas = κ · interaction_pressure(Φ) - λ · relaxation_rate(Φ)
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import numpy as np
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SemanticPosition:
    """
    Position in semantic + social manifold.
    
    Each track becomes point/region in manifold ℳ.
    """
    
    track_id: str
    semantic_coordinates: Tuple[float, ...]  # Position in semantic space
    social_coordinates: Tuple[float, ...]   # Position in social space
    position_hash: str
    
    def __post_init__(self):
        if not self.position_hash:
            combined_coords = self.semantic_coordinates + self.social_coordinates
            coord_str = f"{self.track_id}:{','.join(map(str, combined_coords))}"
            object.__setattr__(self, 'position_hash', hashlib.sha256(coord_str.encode()).hexdigest())
    
    def distance_to(self, other: 'SemanticPosition') -> float:
        """Compute distance to another semantic position."""
        # Euclidean distance in combined semantic+social space
        combined_self = self.semantic_coordinates + self.social_coordinates
        combined_other = other.semantic_coordinates + other.social_coordinates
        
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(combined_self, combined_other)))
    
    def __str__(self) -> str:
        return f"SemanticPosition({self.track_id}@{self.position_hash[:8]}...)"


@dataclass(frozen=True, slots=True)
class InteractionField:
    """
    Interaction density field Φ(x,t).
    
    Φ(x,t) = interaction density field over semantic + social space.
    """
    
    field_id: str
    timestamp: datetime
    density_grid: Dict[str, float]  # position_hash -> density value
    total_density: float = 0.0
    coherence_score: float = 0.0
    novelty_flux: float = 0.0
    interaction_pressure: float = 0.0
    
    def get_density_at_position(self, position: SemanticPosition) -> float:
        """Get interaction density at specific position."""
        return self.density_grid.get(position.position_hash, 0.0)
    
    def update_density(self, position: SemanticPosition, delta: float) -> None:
        """Update density at position."""
        current_density = self.density_grid.get(position.position_hash, 0.0)
        new_density = max(0.0, current_density + delta)  # Non-negative density
        self.density_grid[position.position_hash] = new_density
        self.total_density = sum(self.density_grid.values())
    
    def compute_field_statistics(self) -> Dict[str, Any]:
        """Compute field statistics."""
        densities = list(self.density_grid.values())
        
        if not densities:
            return {'mean': 0.0, 'std': 0.0, 'max': 0.0, 'min': 0.0, 'active_positions': 0}
        
        mean_density = sum(densities) / len(densities)
        variance = sum((d - mean_density) ** 2 for d in densities) / len(densities)
        std_density = math.sqrt(variance)
        
        return {
            'mean': mean_density,
            'std': std_density,
            'max': max(densities),
            'min': min(densities),
            'active_positions': len([d for d in densities if d > 0])
        }


@dataclass(frozen=True, slots=True)
class ResourceField:
    """
    Base class for resource fields (MCCC, Fuel, Gas).
    
    Resources are continuous densities over semantic space.
    """
    
    field_id: str
    field_type: str  # 'MCCC', 'Fuel', 'Gas'
    density_grid: Dict[str, float] = field(default_factory=dict)  # position_hash -> field value
    total_field_value: float = 0.0
    field_gradient: Dict[str, float] = field(default_factory=dict)  # position_hash -> gradient magnitude
    evolution_rate: float = 0.0
    
    def get_field_value(self, position: SemanticPosition) -> float:
        """Get field value at specific position."""
        return self.density_grid.get(position.position_hash, 0.0)
    
    def set_field_value(self, position: SemanticPosition, value: float) -> None:
        """Set field value at specific position."""
        self.density_grid[position.position_hash] = max(0.0, value)  # Non-negative
        self.total_field_value = sum(self.density_grid.values())
    
    def update_field_value(self, position: SemanticPosition, delta: float) -> None:
        """Update field value at specific position."""
        current_value = self.get_field_value(position)
        new_value = max(0.0, current_value + delta)
        self.set_field_value(position, new_value)
    
    def compute_total_field(self) -> float:
        """Compute total field value (integral over space)."""
        return sum(self.density_grid.values())
    
    def get_field_statistics(self) -> Dict[str, Any]:
        """Get field statistics."""
        values = list(self.density_grid.values())
        
        if not values:
            return {'mean': 0.0, 'std': 0.0, 'max': 0.0, 'min': 0.0, 'active_positions': 0}
        
        mean_value = sum(values) / len(values)
        variance = sum((v - mean_value) ** 2 for v in values) / len(values)
        std_value = math.sqrt(variance)
        
        return {
            'field_type': self.field_type,
            'mean': mean_value,
            'std': std_value,
            'max': max(values),
            'min': min(values),
            'total': self.total_field_value,
            'active_positions': len([v for v in values if v > 0])
        }


class CoherenceCapitalField(ResourceField):
    """
    MCCC — Coherence Capital Field.
    
    ∂t MCCC = α · coherence(Φ) · engagement_density - β · entropy(Φ)
    
    Interpretation:
    - Increases when interactions are stable + meaningful
    - Decreases when system becomes noisy or repetitive
    - MCCC = "semantic stability reward"
    """
    
    def __init__(self, field_id: str = "coherence_capital_field"):
        super().__init__(field_id, "MCCC")
        self.coherence_alpha = 0.1  # Coherence gain coefficient
        self.entropy_beta = 0.05   # Entropy loss coefficient
    
    def evolve_field(self, interaction_field: InteractionField, dt: float = 1.0) -> None:
        """
        Evolve MCCC field based on interaction dynamics.
        
        Args:
            interaction_field: Current interaction density field
            dt: Time step for evolution
        """
        for position_hash, density in interaction_field.density_grid.items():
            if density <= 0:
                continue
            
            # Compute coherence contribution
            coherence_contribution = self.coherence_alpha * interaction_field.coherence_score * density
            
            # Compute entropy contribution (simplified)
            entropy_contribution = self.entropy_beta * interaction_field.total_density * 0.1
            
            # Net change
            delta_mccc = (coherence_contribution - entropy_contribution) * dt
            
            # Update field value
            current_value = self.density_grid.get(position_hash, 0.0)
            new_value = max(0.0, current_value + delta_mccc)
            self.density_grid[position_hash] = new_value
        
        # Update total field value
        self.total_field_value = self.compute_total_field()


class ActivationPotentialField(ResourceField):
    """
    Fuel — Activation Potential Field.
    
    ∂t Fuel = γ · novelty_flux(Φ) - δ · saturation(Φ)
    
    Interpretation:
    - New users / new patterns → fuel rises
    - Repetition / exhaustion → fuel decays
    - Fuel = "future motion capacity"
    """
    
    def __init__(self, field_id: str = "activation_potential_field"):
        super().__init__(field_id, "Fuel")
        self.novelty_gamma = 0.15  # Novelty gain coefficient
        self.saturation_delta = 0.08  # Saturation loss coefficient
    
    def evolve_field(self, interaction_field: InteractionField, dt: float = 1.0) -> None:
        """
        Evolve Fuel field based on interaction dynamics.
        
        Args:
            interaction_field: Current interaction density field
            dt: Time step for evolution
        """
        for position_hash, density in interaction_field.density_grid.items():
            if density <= 0:
                continue
            
            # Compute novelty contribution
            novelty_contribution = self.novelty_gamma * interaction_field.novelty_flux
            
            # Compute saturation contribution
            saturation_contribution = self.saturation_delta * density * 0.1
            
            # Net change
            delta_fuel = (novelty_contribution - saturation_contribution) * dt
            
            # Update field value
            current_value = self.density_grid.get(position_hash, 0.0)
            new_value = max(0.0, current_value + delta_fuel)
            self.density_grid[position_hash] = new_value
        
        # Update total field value
        self.total_field_value = self.compute_total_field()


class ConstraintCostField(ResourceField):
    """
    Gas — Constraint / Cost Field.
    
    ∂t Gas = κ · interaction_pressure(Φ) - λ · relaxation_rate(Φ)
    
    Interpretation:
    - High concurrency / rush hours → gas increases
    - Smooth, balanced flow → gas decreases
    - Gas = "friction of the system"
    """
    
    def __init__(self, field_id: str = "constraint_cost_field"):
        super().__init__(field_id, "Gas")
        self.pressure_kappa = 0.12   # Pressure gain coefficient
        self.relaxation_lambda = 0.06 # Relaxation loss coefficient
    
    def evolve_field(self, interaction_field: InteractionField, dt: float = 1.0) -> None:
        """
        Evolve Gas field based on interaction dynamics.
        
        Args:
            interaction_field: Current interaction density field
            dt: Time step for evolution
        """
        for position_hash, density in interaction_field.density_grid.items():
            if density <= 0:
                continue
            
            # Compute pressure contribution
            pressure_contribution = self.pressure_kappa * interaction_field.interaction_pressure
            
            # Compute relaxation contribution
            relaxation_contribution = self.relaxation_lambda * (1.0 - density / 10.0)  # Relaxation when low density
            
            # Net change
            delta_gas = (pressure_contribution - relaxation_contribution) * dt
            
            # Update field value
            current_value = self.density_grid.get(position_hash, 0.0)
            new_value = max(0.0, current_value + delta_gas)
            self.density_grid[position_hash] = new_value
        
        # Update total field value
        self.total_field_value = self.compute_total_field()


class SaturationFunction:
    """
    Saturation function S(ρ) = ρ / (1 + ρ).
    
    Prevents explosion by naturally limiting scaling.
    """
    
    @staticmethod
    def apply_saturation(density: float) -> float:
        """
        Apply saturation function to density.
        
        Args:
            density: Raw interaction density
            
        Returns:
            Saturated density value
        """
        return density / (1.0 + density)
    
    @staticmethod
    def saturation_derivative(density: float) -> float:
        """
        Compute derivative of saturation function.
        
        Args:
            density: Interaction density
            
        Returns:
            Derivative value
        """
        return 1.0 / ((1.0 + density) ** 2)


class InteractionDynamicsEngine:
    """
    Interaction dynamics engine with saturation and field evolution.
    
    Implements the core loop:
    ∂t Φ = -∇E(Φ) + InteractionInjection(u, T, t)
    and resources are derived from field integrals.
    """
    
    def __init__(self, engine_id: str = "interaction_dynamics_engine"):
        """
        Initialize interaction dynamics engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.saturation_function = SaturationFunction()
        self.semantic_positions: Dict[str, SemanticPosition] = {}  # track_id -> position
        self.interaction_field = InteractionField(f"{engine_id}_interaction", datetime.now(), {})
        self.mccc_field = CoherenceCapitalField(f"{engine_id}_mccc")
        self.fuel_field = ActivationPotentialField(f"{engine_id}_fuel")
        self.gas_field = ConstraintCostField(f"{engine_id}_gas")
        
        # Evolution parameters
        self.field_energy_alpha = 0.1  # Field relaxation rate
        self.injection_beta = 1.0       # Interaction injection strength
        
        logger.info(f"⚡ Interaction Dynamics Engine initialized: {engine_id}")
    
    def add_semantic_position(self, track_id: str, semantic_coords: Tuple[float, ...],
                           social_coords: Tuple[float, ...]) -> SemanticPosition:
        """
        Add semantic position for track.
        
        Args:
            track_id: Track identifier
            semantic_coords: Semantic coordinates
            social_coords: Social coordinates
            
        Returns:
            Semantic position
        """
        position = SemanticPosition(track_id, semantic_coords, social_coords, "")
        self.semantic_positions[track_id] = position
        return position
    
    def inject_interaction(self, user_id: str, track_id: str, context: Dict[str, Any] = None) -> None:
        """
        Inject interaction into field dynamics.
        
        Args:
            user_id: User identifier
            track_id: Track identifier
            context: Interaction context
        """
        if track_id not in self.semantic_positions:
            # Create default position if not exists
            position = self.add_semantic_position(track_id, (0.0, 0.0), (0.0, 0.0))
        else:
            position = self.semantic_positions[track_id]
        
        # Apply saturation to interaction injection
        current_density = self.interaction_field.get_density_at_position(position)
        saturated_density = self.saturation_function.apply_saturation(current_density + 1.0)
        delta_density = saturated_density - current_density
        
        # Update interaction field
        self.interaction_field.update_density(position, delta_density)
        
        # Update field properties
        self._update_field_properties()
        
        logger.info(f"💉 Injected interaction: {user_id}→{track_id} (density: {delta_density:.3f})")
    
    def _update_field_properties(self) -> None:
        """Update interaction field properties (coherence, novelty, pressure)."""
        densities = list(self.interaction_field.density_grid.values())
        
        if not densities:
            self.interaction_field.coherence_score = 0.0
            self.interaction_field.novelty_flux = 0.0
            self.interaction_field.interaction_pressure = 0.0
            return
        
        # Coherence: inverse of variance (stable = high coherence)
        mean_density = sum(densities) / len(densities)
        variance = sum((d - mean_density) ** 2 for d in densities) / len(densities)
        self.interaction_field.coherence_score = 1.0 / (1.0 + variance)
        
        # Novelty: temporal change (simplified)
        self.interaction_field.novelty_flux = math.sin(datetime.now().timestamp() * 0.1) * 0.5 + 0.5
        
        # Pressure: total density with saturation
        total_pressure = sum(self.saturation_function.apply_saturation(d) for d in densities)
        self.interaction_field.interaction_pressure = total_pressure / len(densities)
    
    def evolve_fields(self, dt: float = 1.0) -> None:
        """
        Evolve all resource fields based on interaction dynamics.
        
        Args:
            dt: Time step for evolution
        """
        # Update field properties
        self._update_field_properties()
        
        # Evolve each resource field
        self.mccc_field.evolve_field(self.interaction_field, dt)
        self.fuel_field.evolve_field(self.interaction_field, dt)
        self.gas_field.evolve_field(self.interaction_field, dt)
        
        # Relax interaction field (gradient descent on system energy)
        self._relax_interaction_field(dt)
        
        logger.info(f"🌊 Evolved fields (dt={dt}): MCCC={self.mccc_field.total_field_value:.2f}, "
                   f"Fuel={self.fuel_field.total_field_value:.2f}, Gas={self.gas_field.total_field_value:.2f}")
    
    def _relax_interaction_field(self, dt: float) -> None:
        """
        Relax interaction field toward lower energy state.
        
        Implements ∂t Φ = -∇E(Φ) (simplified).
        
        Args:
            dt: Time step for relaxation
        """
        # Simplified energy relaxation: density decays over time
        decay_rate = 0.05  # Relaxation rate
        
        for position_hash, density in list(self.interaction_field.density_grid.items()):
            # Apply decay
            new_density = density * (1.0 - decay_rate * dt)
            
            if new_density < 0.01:  # Remove very low density
                del self.interaction_field.density_grid[position_hash]
            else:
                self.interaction_field.density_field[position_hash] = new_density
        
        # Update total density
        self.interaction_field.total_density = sum(self.interaction_field.density_grid.values())
    
    def get_resource_integrals(self) -> Dict[str, float]:
        """
        Get resource field integrals (total values over space).
        
        Returns:
            Dictionary of resource totals
        """
        return {
            'MCCC': self.mccc_field.compute_total_field(),
            'Fuel': self.fuel_field.compute_total_field(),
            'Gas': self.gas_field.compute_total_field()
        }
    
    def get_field_at_position(self, track_id: str) -> Dict[str, float]:
        """
        Get all field values at specific track position.
        
        Args:
            track_id: Track identifier
            
        Returns:
            Dictionary of field values at position
        """
        if track_id not in self.semantic_positions:
            return {'MCCC': 0.0, 'Fuel': 0.0, 'Gas': 0.0, 'interaction_density': 0.0}
        
        position = self.semantic_positions[track_id]
        
        return {
            'MCCC': self.mccc_field.get_field_value(position),
            'Fuel': self.fuel_field.get_field_value(position),
            'Gas': self.gas_field.get_field_value(position),
            'interaction_density': self.interaction_field.get_density_at_position(position)
        }
    
    def get_engine_statistics(self) -> Dict[str, Any]:
        """Get comprehensive engine statistics."""
        return {
            'engine_id': self.engine_id,
            'semantic_positions': len(self.semantic_positions),
            'interaction_field_stats': self.interaction_field.compute_field_statistics(),
            'mccc_field_stats': self.mccc_field.get_field_statistics(),
            'fuel_field_stats': self.fuel_field.get_field_statistics(),
            'gas_field_stats': self.gas_field.get_field_statistics(),
            'resource_integrals': self.get_resource_integrals()
        }


# Global interaction dynamics engine
_interaction_dynamics_engine = None


def get_interaction_dynamics_engine(engine_id: str = "interaction_dynamics_engine") -> InteractionDynamicsEngine:
    """Get global interaction dynamics engine."""
    global _interaction_dynamics_engine
    if _interaction_dynamics_engine is None:
        _interaction_dynamics_engine = InteractionDynamicsEngine(engine_id)
    return _interaction_dynamics_engine


def inject_user_interaction(user_id: str, track_id: str, context: Dict[str, Any] = None) -> None:
    """Inject user interaction using global engine."""
    engine = get_interaction_dynamics_engine()
    engine.inject_interaction(user_id, track_id, context)


def evolve_resource_fields(dt: float = 1.0) -> Dict[str, float]:
    """Evolve resource fields using global engine."""
    engine = get_interaction_dynamics_engine()
    engine.evolve_fields(dt)
    return engine.get_resource_integrals()
