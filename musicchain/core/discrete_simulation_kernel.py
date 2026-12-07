"""
Discrete Simulation Kernel

Φ(t+1) = Φ(t) + Δt·(-∇E(Φ) + Σμ(u)I + ξ(t))

Transforms unified PDE system into computable iteration where MusicChaini3
becomes runnable physics rather than architecture.

Core transformation:
- From: ∂tΦ = -∇E(Φ) + Σμ(u)I + ξ(t) (continuous field law)
- To: Φ(t+1) = Φ(t) + Δt·(-∇E(Φ) + Σμ(u)I + ξ(t)) (discrete iteration)

This is the first time MusicChaini3 becomes actual execution system.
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
class FieldState:
    """
    Discrete field state Φ(t) at timestep t.
    
    Represents interaction density field over semantic+social manifold.
    """
    
    timestep: int
    timestamp: datetime
    density_grid: Dict[str, float] = field(default_factory=dict)  # position_hash -> density
    coherence_grid: Dict[str, float] = field(default_factory=dict)  # position_hash -> coherence
    entropy_grid: Dict[str, float] = field(default_factory=dict)  # position_hash -> entropy
    stability_grid: Dict[str, float] = field(default_factory=dict)  # position_hash -> stability
    
    def get_total_density(self) -> float:
        """Get total field density."""
        return sum(self.density_grid.values())
    
    def get_field_energy(self) -> float:
        """Compute total field energy."""
        # E(Φ) = α·H + β·Ω - γ·C + δ·S
        total_entropy = sum(self.entropy_grid.values())
        total_coherence = sum(self.coherence_grid.values())
        total_stability = sum(self.stability_grid.values())
        
        # Simplified energy parameters
        alpha, beta, gamma, delta = 0.3, 0.2, 0.4, 0.1
        
        energy = (alpha * total_entropy + 
                 beta * self.get_total_density() - 
                 gamma * total_coherence + 
                 delta * total_stability)
        
        return energy
    
    def __str__(self) -> str:
        return f"FieldState(t={self.timestep}, density={self.get_total_density():.2f})"


@dataclass(frozen=True, slots=True)
class UserImpulse:
    """
    Discrete user impulse μ(u)I(u,Φ,t) at timestep t.
    
    User coupling strength applied to interaction impulse.
    """
    
    user_id: str
    position_hash: str
    impulse_magnitude: float
    coupling_strength: float  # μ(u)
    force_vector: Tuple[float, float] = (0.0, 0.0)  # Force on field
    
    def compute_force_on_field(self) -> Tuple[float, float]:
        """Compute force vector applied to field."""
        # Force = coupling_strength * impulse_magnitude * direction
        force_magnitude = self.coupling_strength * self.impulse_magnitude
        
        # Simplified direction (radial from position)
        return (force_magnitude, force_magnitude * 0.5)
    
    def __str__(self) -> str:
        return f"UserImpulse({self.user_id}:{self.coupling_strength:.2f})"


@dataclass(frozen=True, slots=True)
class NoiseInjection:
    """
    Stochastic noise injection ξ(t) for novelty and exploration.
    
    Prevents system from getting stuck in local minima.
    """
    
    timestep: int
    noise_field: Dict[str, float] = field(default_factory=dict)  # position_hash -> noise
    noise_strength: float = 0.1
    noise_type: str = "gaussian"  # gaussian, uniform, etc.
    
    def get_noise_at_position(self, position_hash: str) -> float:
        """Get noise value at specific position."""
        return self.noise_field.get(position_hash, 0.0)
    
    def __str__(self) -> str:
        return f"NoiseInjection(t={self.timestep}, strength={self.noise_strength})"


@dataclass(frozen=True, slots=True)
class EnergyGradient:
    """
    Energy gradient ∇E(Φ) that drives field movement.
    
    Computed from unified energy functional.
    """
    
    timestep: int
    gradient_field: Dict[str, Tuple[float, float]] = field(default_factory=dict)  # position_hash -> gradient
    gradient_magnitude: float = 0.0
    
    def get_gradient_at_position(self, position_hash: str) -> Tuple[float, float]:
        """Get gradient at specific position."""
        return self.gradient_field.get(position_hash, (0.0, 0.0))
    
    def __str__(self) -> str:
        return f"EnergyGradient(t={self.timestep}, magnitude={self.gradient_magnitude:.3f})"


class DiscreteSimulationKernel:
    """
    Discrete simulation kernel - actual execution layer.
    
    Implements Φ(t+1) = Φ(t) + Δt·(-∇E(Φ) + Σμ(u)I + ξ(t))
    This transforms MusicChaini3 from architecture to runnable physics.
    """
    
    def __init__(self, kernel_id: str = "discrete_simulation_kernel",
                 grid_size: Tuple[int, int] = (50, 50),
                 dt: float = 0.1):
        """
        Initialize discrete simulation kernel.
        
        Args:
            kernel_id: Unique identifier for this kernel
            grid_size: Size of discretized field grid
            dt: Time step for simulation
        """
        self.kernel_id = kernel_id
        self.grid_size = grid_size
        self.dt = dt
        self.current_timestep = 0
        
        # Field state
        self.field_state = FieldState(timestep=0, timestamp=datetime.now())
        
        # User impulses
        self.user_impulses: List[UserImpulse] = []
        
        # Energy gradient
        self.energy_gradient = EnergyGradient(timestep=0)
        
        # Noise injection
        self.noise_injection = NoiseInjection(timestep=0)
        
        # Simulation parameters
        self.energy_alpha = 0.3   # Entropy weight
        self.energy_beta = 0.2     # Interaction friction weight
        self.energy_gamma = 0.4    # Coherence weight
        self.energy_delta = 0.1     # Stability weight
        
        # History for analysis
        self.state_history: List[FieldState] = []
        self.energy_history: List[float] = []
        
        logger.info(f"⚡ Discrete Simulation Kernel initialized: {kernel_id} (grid={grid_size}, dt={dt})")
    
    def initialize_field_grid(self, initial_density: float = 0.01) -> None:
        """
        Initialize field grid with small random perturbations.
        
        Args:
            initial_density: Initial density value
        """
        grid_width, grid_height = self.grid_size
        
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Small random perturbation around initial value
                density = initial_density + (np.random.random() - 0.5) * 0.001
                
                self.field_state.density_grid[position_hash] = max(0.0, density)
                self.field_state.coherence_grid[position_hash] = 0.1  # Low initial coherence
                self.field_state.entropy_grid[position_hash] = 0.5  # Medium initial entropy
                self.field_state.stability_grid[position_hash] = 0.3  # Medium initial stability
        
        logger.info(f"🌐 Initialized field grid: {grid_width}x{grid_height} positions")
    
    def compute_energy_gradient(self) -> EnergyGradient:
        """
        Compute energy gradient ∇E(Φ) for current field state.
        
        Returns:
            Energy gradient field
        """
        gradient_field = {}
        grid_width, grid_height = self.grid_size
        
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Compute local energy gradient (simplified finite differences)
                gradient_x, gradient_y = self._compute_local_gradient(position_hash, i, j)
                
                gradient_field[position_hash] = (gradient_x, gradient_y)
        
        # Compute overall gradient magnitude
        gradient_magnitudes = [
            math.sqrt(gx**2 + gy**2) 
            for gx, gy in gradient_field.values()
        ]
        
        energy_gradient = EnergyGradient(
            timestep=self.current_timestep,
            gradient_field=gradient_field,
            gradient_magnitude=sum(gradient_magnitudes) / len(gradient_magnitudes) if gradient_magnitudes else 0.0
        )
        
        return energy_gradient
    
    def _compute_local_gradient(self, position_hash: str, i: int, j: int) -> Tuple[float, float]:
        """
        Compute local energy gradient using finite differences.
        
        Args:
            position_hash: Position identifier
            i, j: Grid coordinates
            
        Returns:
            Gradient (dx, dy)
        """
        # Get neighboring positions
        current_density = self.field_state.density_grid.get(position_hash, 0.0)
        current_coherence = self.field_state.coherence_grid.get(position_hash, 0.0)
        current_entropy = self.field_state.entropy_grid.get(position_hash, 0.0)
        current_stability = self.field_state.stability_grid.get(position_hash, 0.0)
        
        # Compute local energy
        local_energy = (self.energy_alpha * current_entropy +
                      self.energy_beta * current_density -
                      self.energy_gamma * current_coherence +
                      self.energy_delta * current_stability)
        
        # Finite difference gradients
        gradients = []
        
        # Check neighbors (with boundary conditions)
        for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            ni, nj = i + di, j + dj
            
            # Boundary conditions
            if 0 <= ni < self.grid_size[0] and 0 <= nj < self.grid_size[1]:
                neighbor_hash = f"pos_{ni}_{nj}"
                
                neighbor_density = self.field_state.density_grid.get(neighbor_hash, 0.0)
                neighbor_coherence = self.field_state.coherence_grid.get(neighbor_hash, 0.0)
                neighbor_entropy = self.field_state.entropy_grid.get(neighbor_hash, 0.0)
                neighbor_stability = self.field_state.stability_grid.get(neighbor_hash, 0.0)
                
                neighbor_energy = (self.energy_alpha * neighbor_entropy +
                                self.energy_beta * neighbor_density -
                                self.energy_gamma * neighbor_coherence +
                                self.energy_delta * neighbor_stability)
                
                # Gradient component
                if di != 0 or dj != 0:  # Avoid division by zero
                    gradient_component = (neighbor_energy - local_energy) / 1.0  # Unit distance
                    gradients.append(gradient_component)
        
        # Average gradients (smoothing)
        if gradients:
            avg_gradient = sum(gradients) / len(gradients)
        else:
            avg_gradient = 0.0
        
        # Split into x and y components based on direction
        if len(gradients) >= 2:
            # Use actual directional gradients
            gx = (gradients[1] if len(gradients) > 1 else gradients[0]) if dj != 0 else 0.0
            gy = (gradients[2] if len(gradients) > 2 else gradients[0]) if di != 0 else 0.0
        else:
            gx, gy = 0.0, 0.0
        
        return (gx, gy)
    
    def aggregate_user_impulses(self, user_interactions: List[Dict[str, Any]]) -> List[UserImpulse]:
        """
        Aggregate user impulses Σμ(u)I(u,Φ,t) for current timestep.
        
        Args:
            user_interactions: List of user interactions at current timestep
            
        Returns:
            List of user impulses
        """
        impulses = []
        
        for interaction in user_interactions:
            user_id = interaction.get('user_id')
            position_hash = interaction.get('position_hash', 'pos_0_0')  # Default position
            
            # Get user coupling strength (from membership engine)
            coupling_strength = interaction.get('coupling_strength', 1.0)
            impulse_magnitude = interaction.get('impulse_magnitude', 1.0)
            
            impulse = UserImpulse(
                user_id=user_id,
                position_hash=position_hash,
                impulse_magnitude=impulse_magnitude,
                coupling_strength=coupling_strength
            )
            
            impulses.append(impulse)
        
        self.user_impulses = impulses
        return impulses
    
    def inject_noise(self, noise_strength: float = 0.1) -> NoiseInjection:
        """
        Inject stochastic noise ξ(t) for novelty and exploration.
        
        Args:
            noise_strength: Strength of noise injection
            
        Returns:
            Noise injection object
        """
        grid_width, grid_height = self.grid_size
        
        # Generate noise field
        noise_field = {}
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Gaussian noise
                noise = np.random.normal(0.0, noise_strength)
                noise_field[position_hash] = noise
        
        noise_injection = NoiseInjection(
            timestep=self.current_timestep,
            noise_field=noise_field,
            noise_strength=noise_strength
        )
        
        self.noise_injection = noise_injection
        return noise_injection
    
    def evolve_field_timestep(self, user_interactions: List[Dict[str, Any]] = None,
                           noise_strength: float = 0.1) -> FieldState:
        """
        Evolve field by one timestep: Φ(t+1) = Φ(t) + Δt·(-∇E(Φ) + Σμ(u)I + ξ(t))
        
        Core simulation equation:
        Φ(t+1) = Φ(t) + Δt·(-∇E(Φ) + Σμ(u)I + ξ(t))
        
        Args:
            user_interactions: User interactions at current timestep
            noise_strength: Strength of stochastic noise injection
            
        Returns:
            New field state
        """
        # 1. Compute energy gradient ∇E(Φ)
        energy_gradient = self.compute_energy_gradient()
        
        # 2. Aggregate user impulses Σμ(u)I
        user_impulses = self.aggregate_user_impulses(user_interactions or [])
        
        # 3. Inject noise ξ(t)
        noise_injection = self.inject_noise(noise_strength)
        
        # 4. Compute total force field
        total_force_field = {}
        grid_width, grid_height = self.grid_size
        
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Sum all user forces at this position
                total_force_x = 0.0
                total_force_y = 0.0
                
                for impulse in user_impulses:
                    if impulse.position_hash == position_hash:
                        fx, fy = impulse.compute_force_on_field()
                        total_force_x += fx
                        total_force_y += fy
                
                # Add noise
                noise = noise_injection.get_noise_at_position(position_hash)
                total_force_x += noise
                total_force_y += noise * 0.5
                
                total_force_field[position_hash] = (total_force_x, total_force_y)
        
        # 5. Update field state using discrete evolution
        new_density_grid = {}
        new_coherence_grid = {}
        new_entropy_grid = {}
        new_stability_grid = {}
        
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Current state
                current_density = self.field_state.density_grid.get(position_hash, 0.0)
                current_coherence = self.field_state.coherence_grid.get(position_hash, 0.0)
                current_entropy = self.field_state.entropy_grid.get(position_hash, 0.0)
                current_stability = self.field_state.stability_grid.get(position_hash, 0.0)
                
                # Energy gradient at position
                grad_x, grad_y = energy_gradient.get_gradient_at_position(position_hash)
                
                # Total force at position
                force_x, force_y = total_force_field.get(position_hash, (0.0, 0.0))
                
                # Field evolution: ΔΦ = Δt·(-∇E(Φ) + F + ξ)
                # where F = Σμ(u)I (user forces) and ξ = noise
                delta_density = self.dt * (-grad_x + force_x)
                delta_coherence = self.dt * (-grad_y * 0.1 + force_y * 0.1)  # Simplified coupling
                delta_entropy = self.dt * (abs(force_x) + abs(force_y)) * 0.05  # Noise increases entropy
                delta_stability = self.dt * (-grad_x * 0.1 - force_y * 0.1)  # Forces affect stability
                
                # Update state
                new_density_grid[position_hash] = max(0.0, current_density + delta_density)
                new_coherence_grid[position_hash] = max(0.0, min(1.0, current_coherence + delta_coherence))
                new_entropy_grid[position_hash] = max(0.0, min(1.0, current_entropy + delta_entropy))
                new_stability_grid[position_hash] = max(0.0, min(1.0, current_stability + delta_stability))
        
        # Create new field state
        new_field_state = FieldState(
            timestep=self.current_timestep + 1,
            timestamp=datetime.now(),
            density_grid=new_density_grid,
            coherence_grid=new_coherence_grid,
            entropy_grid=new_entropy_grid,
            stability_grid=new_stability_grid
        )
        
        # Update kernel state
        self.field_state = new_field_state
        self.energy_gradient = energy_gradient
        self.noise_injection = noise_injection
        self.current_timestep += 1
        
        # Store in history
        self.state_history.append(new_field_state)
        self.energy_history.append(new_field_state.get_field_energy())
        
        # Keep history manageable
        if len(self.state_history) > 1000:
            self.state_history = self.state_history[-500:]
            self.energy_history = self.energy_history[-500:]
        
        return new_field_state
    
    def run_simulation(self, num_timesteps: int,
                    user_interactions_sequence: List[List[Dict[str, Any]]] = None,
                    noise_schedule: List[float] = None) -> List[FieldState]:
        """
        Run complete simulation for specified timesteps.
        
        Args:
            num_timesteps: Number of timesteps to simulate
            user_interactions_sequence: Sequence of user interactions per timestep
            noise_schedule: Noise strength per timestep
            
        Returns:
            History of field states
        """
        if user_interactions_sequence is None:
            user_interactions_sequence = [[] for _ in range(num_timesteps)]
        
        if noise_schedule is None:
            noise_schedule = [0.1 for _ in range(num_timesteps)]
        
        logger.info(f"🚀 Starting simulation: {num_timesteps} timesteps")
        
        # Initialize field
        self.initialize_field_grid()
        
        # Run simulation loop
        field_history = [self.field_state]
        
        for t in range(num_timesteps):
            if t >= len(user_interactions_sequence):
                break
                
            # Evolve field
            timestep_interactions = user_interactions_sequence[t]
            noise_strength = noise_schedule[t] if t < len(noise_schedule) else 0.1
            
            new_state = self.evolve_field_timestep(timestep_interactions, noise_strength)
            field_history.append(new_state)
            
            # Log progress
            if t % 10 == 0:
                logger.info(f"  Timestep {t+1}/{num_timesteps}: "
                           f"density={new_state.get_total_density():.3f}, "
                           f"energy={new_state.get_field_energy():.2f}")
        
        logger.info(f"✅ Simulation complete: {len(field_history)} timesteps")
        return field_history
    
    def get_simulation_statistics(self) -> Dict[str, Any]:
        """Get comprehensive simulation statistics."""
        if not self.state_history:
            return {'error': 'No simulation data available'}
        
        # Energy statistics
        energies = [state.get_field_energy() for state in self.state_history]
        density_stats = [state.get_total_density() for state in self.state_history]
        
        return {
            'kernel_id': self.kernel_id,
            'current_timestep': self.current_timestep,
            'total_timesteps': len(self.state_history),
            'grid_size': self.grid_size,
            'time_step': self.dt,
            'energy_stats': {
                'min': min(energies) if energies else 0.0,
                'max': max(energies) if energies else 0.0,
                'avg': sum(energies) / len(energies) if energies else 0.0,
                'final': energies[-1] if energies else 0.0
            },
            'density_stats': {
                'min': min(density_stats) if density_stats else 0.0,
                'max': max(density_stats) if density_stats else 0.0,
                'avg': sum(density_stats) / len(density_stats) if density_stats else 0.0,
                'final': density_stats[-1] if density_stats else 0.0
            },
            'parameter_summary': {
                'energy_alpha': self.energy_alpha,
                'energy_beta': self.energy_beta,
                'energy_gamma': self.energy_gamma,
                'energy_delta': self.energy_delta
            }
        }


# Global discrete simulation kernel
_discrete_simulation_kernel = None


def get_discrete_simulation_kernel(kernel_id: str = "discrete_simulation_kernel",
                                grid_size: Tuple[int, int] = (50, 50),
                                dt: float = 0.1) -> DiscreteSimulationKernel:
    """Get global discrete simulation kernel."""
    global _discrete_simulation_kernel
    if _discrete_simulation_kernel is None:
        _discrete_simulation_kernel = DiscreteSimulationKernel(kernel_id, grid_size, dt)
    return _discrete_simulation_kernel


def run_musicchaini3_simulation(num_timesteps: int,
                               user_interactions_sequence: List[List[Dict[str, Any]]] = None,
                               noise_schedule: List[float] = None) -> List[FieldState]:
    """Run MusicChaini3 simulation using global kernel."""
    kernel = get_discrete_simulation_kernel()
    return kernel.run_simulation(num_timesteps, user_interactions_sequence, noise_schedule)


def get_current_field_state() -> Optional[FieldState]:
    """Get current field state from global kernel."""
    kernel = get_discrete_simulation_kernel()
    return kernel.field_state if kernel else None
