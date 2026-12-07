"""
Latent Field Compression Layer

Φ(x,t) → Z(t) encoding/decoding for scalability.

This transforms the system from explicit spatial field simulation
to scalable latent dynamical geometry with O(d) complexity instead of O(N²).

Core transformation:
- From: Φ(x,t) = full spatial field (dense, expensive, unscalable)
- To: Z(t) ∈ ℝ^d = compressed field state (global geometry)

Encoding/Decoding:
Z(t) = E_φ(Φ(x,t))  (Encoder: field → latent)
Φ(x,t) ≈ D_θ(Z(t), x)  (Decoder: latent → field)

Compressed system equation:
Z_{t+1} = Z_t + Δt·F_θ(Z_t, O(D_t), ξ_t)

Where:
- Z_t = compressed field state (global geometry)
- O(D_t) = observation operator (event embedding)
- F_θ = learned vector field (approximates -∇E + μ(u)I)
- ξ_t = noise/exploration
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
class LatentFieldState:
    """
    Compressed field state Z(t) in latent space.
    
    Replaces explicit spatial field with global geometry vector.
    """
    
    timestep: int
    timestamp: datetime
    latent_vector: np.ndarray  # d-dimensional latent representation
    field_energy: float = 0.0
    stability_measure: float = 0.0
    bifurcation_measure: float = 0.0
    
    def get_latent_norm(self) -> float:
        """Get L2 norm of latent vector."""
        return np.linalg.norm(self.latent_vector)
    
    def get_latent_entropy(self) -> float:
        """Compute entropy of latent vector distribution."""
        # Simplified entropy measure
        normalized = self.latent_vector / (self.get_latent_norm() + 1e-8)
        entropy = -np.sum(np.abs(normalized) * np.log(np.abs(normalized) + 1e-8))
        return entropy
    
    def __str__(self) -> str:
        return f"LatentFieldState(t={self.timestep}, norm={self.get_latent_norm():.3f})"


@dataclass(frozen=True, slots=True)
class EventEmbedding:
    """
    Event embedding E_φ(D_t) in latent space.
    
    Compressed representation of observation operator output.
    """
    
    event_id: str
    event_type: str
    embedding_vector: np.ndarray
    user_id: str = ""
    track_id: str = ""
    embedding_magnitude: float = 0.0
    
    def get_embedding_norm(self) -> float:
        """Get L2 norm of embedding vector."""
        return np.linalg.norm(self.embedding_vector)
    
    def __str__(self) -> str:
        return f"EventEmbedding({self.event_type}:{self.embedding_magnitude:.3f})"


@dataclass(frozen=True, slots=True)
class LatentDynamics:
    """
    Learned vector field F_θ(Z_t, O(D_t), ξ_t).
    
    Approximates energy gradient + user coupling in latent space.
    """
    
    timestep: int
    dynamics_vector: np.ndarray  # F_θ(Z, e, ξ)
    stability_jacobian: np.ndarray = None  # ∂F_θ/∂Z for stability analysis
    bifurcation_spectrum: np.ndarray = None  # Eigenvalues for bifurcation detection
    dynamics_magnitude: float = 0.0
    
    def get_dynamics_norm(self) -> float:
        """Get L2 norm of dynamics vector."""
        return np.linalg.norm(self.dynamics_vector)
    
    def get_stability_eigenvalues(self) -> np.ndarray:
        """Get eigenvalues of stability Jacobian."""
        if self.stability_jacobian is not None:
            return np.linalg.eigvals(self.stability_jacobian)
        return np.array([])
    
    def __str__(self) -> str:
        return f"LatentDynamics(t={self.timestep}, magnitude={self.get_dynamics_norm():.3f})"


class FieldEncoder:
    """
    Encoder E_φ: Φ(x,t) → Z(t).
    
    Compresses spatial field to latent representation.
    """
    
    def __init__(self, latent_dim: int = 32, encoder_type: str = "linear"):
        """
        Initialize field encoder.
        
        Args:
            latent_dim: Dimension of latent space
            encoder_type: Type of encoder (linear, nonlinear, attention)
        """
        self.latent_dim = latent_dim
        self.encoder_type = encoder_type
        self.encoding_weights = np.random.randn(latent_dim, 4) * 0.1  # 4 field components
        
        # For nonlinear encoder
        self.hidden_dim = 64
        self.hidden_weights = np.random.randn(self.hidden_dim, 4) * 0.1
        self.output_weights = np.random.randn(latent_dim, self.hidden_dim) * 0.1
    
    def encode_field(self, field_data: Dict[str, Dict[str, float]]) -> np.ndarray:
        """
        Encode spatial field to latent vector.
        
        Args:
            field_data: Dictionary with density_grid, coherence_grid, etc.
            
        Returns:
            Latent vector Z(t)
        """
        # Extract field statistics
        density_grid = field_data.get('density_grid', {})
        coherence_grid = field_data.get('coherence_grid', {})
        entropy_grid = field_data.get('entropy_grid', {})
        stability_grid = field_data.get('stability_grid', {})
        
        # Compute global field statistics
        if density_grid:
            density_stats = [
                np.mean(list(density_grid.values())),
                np.std(list(density_grid.values())),
                np.max(list(density_grid.values())),
                np.min(list(density_grid.values()))
            ]
        else:
            density_stats = [0.0, 0.0, 0.0, 0.0]
        
        if coherence_grid:
            coherence_stats = [
                np.mean(list(coherence_grid.values())),
                np.std(list(coherence_grid.values())),
                np.max(list(coherence_grid.values())),
                np.min(list(coherence_grid.values()))
            ]
        else:
            coherence_stats = [0.0, 0.0, 0.0, 0.0]
        
        if entropy_grid:
            entropy_stats = [
                np.mean(list(entropy_grid.values())),
                np.std(list(entropy_grid.values())),
                np.max(list(entropy_grid.values())),
                np.min(list(entropy_grid.values()))
            ]
        else:
            entropy_stats = [0.0, 0.0, 0.0, 0.0]
        
        if stability_grid:
            stability_stats = [
                np.mean(list(stability_grid.values())),
                np.std(list(stability_grid.values())),
                np.max(list(stability_grid.values())),
                np.min(list(stability_grid.values()))
            ]
        else:
            stability_stats = [0.0, 0.0, 0.0, 0.0]
        
        # Combine all field statistics
        field_features = np.array([
            np.mean(density_stats),  # Average density
            np.mean(coherence_stats),  # Average coherence
            np.mean(entropy_stats),  # Average entropy
            np.mean(stability_stats)  # Average stability
        ])
        
        # Encode based on encoder type
        if self.encoder_type == "linear":
            # Simple linear encoding
            latent_vector = self.encoding_weights @ field_features
            
        elif self.encoder_type == "nonlinear":
            # Two-layer neural encoding
            hidden = np.tanh(self.hidden_weights @ field_features)
            latent_vector = self.output_weights @ hidden
            
        else:
            # Default linear encoding
            latent_vector = self.encoding_weights @ field_features
        
        # Add small noise for numerical stability
        latent_vector += np.random.randn(self.latent_dim) * 0.01
        
        return latent_vector
    
    def encode_field_state(self, field_state) -> np.ndarray:
        """
        Encode FieldState object to latent vector.
        
        Args:
            field_state: FieldState object from discrete simulation kernel
            
        Returns:
            Latent vector Z(t)
        """
        field_data = {
            'density_grid': field_state.density_grid,
            'coherence_grid': field_state.coherence_grid,
            'entropy_grid': field_state.entropy_grid,
            'stability_grid': field_state.stability_grid
        }
        
        return self.encode_field(field_data)


class FieldDecoder:
    """
    Decoder D_θ: Z(t) → Φ(x,t).
    
    Reconstructs spatial field from latent representation.
    """
    
    def __init__(self, latent_dim: int = 32, decoder_type: str = "linear", grid_size: Tuple[int, int] = (50, 50)):
        """
        Initialize field decoder.
        
        Args:
            latent_dim: Dimension of latent space
            decoder_type: Type of decoder (linear, nonlinear, attention)
            grid_size: Size of reconstructed spatial grid
        """
        self.latent_dim = latent_dim
        self.decoder_type = decoder_type
        self.grid_size = grid_size
        
        # Reconstruction weights
        self.reconstruction_weights = np.random.randn(4, latent_dim) * 0.1
        
        # For nonlinear decoder
        self.hidden_dim = 64
        self.hidden_weights = np.random.randn(self.hidden_dim, latent_dim) * 0.1
        self.output_weights = np.random.randn(4, self.hidden_dim) * 0.1
    
    def decode_field(self, latent_vector: np.ndarray) -> Dict[str, Dict[str, float]]:
        """
        Decode latent vector to spatial field.
        
        Args:
            latent_vector: Latent representation Z(t)
            
        Returns:
            Reconstructed field data
        """
        # Decode based on decoder type
        if self.decoder_type == "linear":
            # Simple linear decoding
            field_features = self.reconstruction_weights @ latent_vector
            
        elif self.decoder_type == "nonlinear":
            # Two-layer neural decoding
            hidden = np.tanh(self.hidden_weights @ latent_vector)
            field_features = self.output_weights @ hidden
            
        else:
            # Default linear decoding
            field_features = self.reconstruction_weights @ latent_vector
        
        # Generate spatial grids from field features
        grid_width, grid_height = self.grid_size
        
        # Create spatial variations using simple patterns
        density_grid = {}
        coherence_grid = {}
        entropy_grid = {}
        stability_grid = {}
        
        for i in range(grid_width):
            for j in range(grid_height):
                position_hash = f"pos_{i}_{j}"
                
                # Create spatial variation using sinusoidal patterns
                spatial_factor_x = np.sin(2 * np.pi * i / grid_width)
                spatial_factor_y = np.cos(2 * np.pi * j / grid_height)
                spatial_factor = (spatial_factor_x + spatial_factor_y) / 2.0
                
                # Apply field features with spatial variation
                density_grid[position_hash] = max(0.0, field_features[0] * (1 + 0.3 * spatial_factor))
                coherence_grid[position_hash] = max(0.0, min(1.0, field_features[1] * (1 + 0.2 * spatial_factor)))
                entropy_grid[position_hash] = max(0.0, min(1.0, field_features[2] * (1 + 0.1 * spatial_factor)))
                stability_grid[position_hash] = max(0.0, min(1.0, field_features[3] * (1 + 0.2 * spatial_factor)))
        
        return {
            'density_grid': density_grid,
            'coherence_grid': coherence_grid,
            'entropy_grid': entropy_grid,
            'stability_grid': stability_grid
        }


class EventEmbeddingEncoder:
    """
    Event embedding encoder E_φ: D_t → e_t.
    
    Encodes observation operator output to latent event embeddings.
    """
    
    def __init__(self, embedding_dim: int = 16):
        """
        Initialize event embedding encoder.
        
        Args:
            embedding_dim: Dimension of event embedding space
        """
        self.embedding_dim = embedding_dim
        self.event_type_embeddings = {
            'listening': np.random.randn(embedding_dim) * 0.1,
            'play': np.random.randn(embedding_dim) * 0.1,
            'skip': np.random.randn(embedding_dim) * 0.1,
            'replay': np.random.randn(embedding_dim) * 0.1,
            'like': np.random.randn(embedding_dim) * 0.1,
            'dislike': np.random.randn(embedding_dim) * 0.1,
            'trade': np.random.randn(embedding_dim) * 0.1,
            'session': np.random.randn(embedding_dim) * 0.1
        }
    
    def encode_events(self, events: List[Dict[str, Any]]) -> List[EventEmbedding]:
        """
        Encode events to latent embeddings.
        
        Args:
            events: List of event data
            
        Returns:
            List of event embeddings
        """
        embeddings = []
        
        for event_data in events:
            event_type = event_data.get('event_type', 'unknown')
            user_id = event_data.get('user_id', 'unknown')
            track_id = event_data.get('track_id', 'unknown')
            
            # Get base embedding for event type
            base_embedding = self.event_type_embeddings.get(event_type, np.random.randn(self.embedding_dim) * 0.1)
            
            # Add user and track context
            user_hash = hash(user_id) % 1000
            track_hash = hash(track_id) % 1000
            
            # Modulate embedding with context
            context_factor = (user_hash + track_hash) / 2000.0  # Normalize to [0, 1]
            embedding_vector = base_embedding * (1 + 0.1 * context_factor)
            
            # Add small noise
            embedding_vector += np.random.randn(self.embedding_dim) * 0.01
            
            embedding = EventEmbedding(
                event_id=f"{event_type}_{user_id}_{track_id}",
                event_type=event_type,
                embedding_vector=embedding_vector,
                user_id=user_id,
                track_id=track_id,
                embedding_magnitude=np.linalg.norm(embedding_vector)
            )
            
            embeddings.append(embedding)
        
        return embeddings
    
    def aggregate_embeddings(self, embeddings: List[EventEmbedding]) -> np.ndarray:
        """
        Aggregate multiple event embeddings into single vector.
        
        Args:
            embeddings: List of event embeddings
            
        Returns:
            Aggregated embedding vector
        """
        if not embeddings:
            return np.zeros(self.embedding_dim)
        
        # Simple average aggregation
        aggregated = np.mean([emb.embedding_vector for emb in embeddings], axis=0)
        
        # Weight by embedding magnitudes
        weights = np.array([emb.embedding_magnitude for emb in embeddings])
        weights = weights / (np.sum(weights) + 1e-8)
        
        weighted_aggregated = np.sum([
            weights[i] * embeddings[i].embedding_vector 
            for i in range(len(embeddings))
        ], axis=0)
        
        return weighted_aggregated


class LatentDynamicsEngine:
    """
    Latent dynamics engine implementing F_θ(Z_t, O(D_t), ξ_t).
    
    Learned vector field that approximates energy gradient + user coupling.
    """
    
    def __init__(self, latent_dim: int = 32, dynamics_type: str = "linear"):
        """
        Initialize latent dynamics engine.
        
        Args:
            latent_dim: Dimension of latent space
            dynamics_type: Type of dynamics model (linear, nonlinear, neural)
        """
        self.latent_dim = latent_dim
        self.dynamics_type = dynamics_type
        
        # Dynamics parameters
        if dynamics_type == "linear":
            # Simple linear dynamics: dZ/dt = A*Z + B*e + C*ξ
            self.dynamics_matrix_A = np.random.randn(latent_dim, latent_dim) * 0.1
            self.event_coupling_B = np.random.randn(latent_dim, 16) * 0.1  # 16 = embedding dim
            self.noise_coupling_C = np.random.randn(latent_dim, latent_dim) * 0.05
            
        elif dynamics_type == "nonlinear":
            # Two-layer neural dynamics
            self.hidden_dim = 64
            self.input_weights = np.random.randn(self.hidden_dim, latent_dim + 16) * 0.1
            self.hidden_weights = np.random.randn(self.hidden_dim, self.hidden_dim) * 0.1
            self.output_weights = np.random.randn(latent_dim, self.hidden_dim) * 0.1
    
    def _compute_dynamics_vector(self,
                                 latent_state: np.ndarray,
                                 event_embedding: np.ndarray,
                                 noise: np.ndarray = None) -> np.ndarray:
        """Compute dZ/dt vector only (no Jacobian — safe for finite-difference loops)."""
        if noise is None:
            noise = np.zeros(self.latent_dim)

        if self.dynamics_type == "linear":
            latent_term = self.dynamics_matrix_A @ latent_state
            event_term = self.event_coupling_B @ event_embedding
            noise_term = self.noise_coupling_C @ noise
            return latent_term + event_term + noise_term

        if self.dynamics_type == "nonlinear":
            combined_input = np.concatenate([latent_state, event_embedding])
            hidden1 = np.tanh(self.input_weights @ combined_input)
            hidden2 = np.tanh(self.hidden_weights @ hidden1)
            return self.output_weights @ hidden2 + noise

        return np.zeros(self.latent_dim)

    def compute_dynamics(self, latent_state: np.ndarray, 
                        event_embedding: np.ndarray,
                        noise: np.ndarray = None) -> LatentDynamics:
        """
        Compute latent dynamics F_θ(Z_t, O(D_t), ξ_t).
        
        Args:
            latent_state: Current latent state Z(t)
            event_embedding: Event embedding E_φ(D_t)
            noise: Noise vector ξ_t
            
        Returns:
            Latent dynamics object
        """
        if noise is None:
            noise = np.zeros(self.latent_dim)

        dynamics_vector = self._compute_dynamics_vector(latent_state, event_embedding, noise)

        if self.dynamics_type == "linear":
            stability_jacobian = self.dynamics_matrix_A
        elif self.dynamics_type == "nonlinear":
            stability_jacobian = self._compute_numerical_jacobian(latent_state, event_embedding)
        else:
            stability_jacobian = np.eye(self.latent_dim)
        
        # Compute bifurcation spectrum (eigenvalues)
        bifurcation_spectrum = np.linalg.eigvals(stability_jacobian)
        
        return LatentDynamics(
            timestep=0,  # Will be updated by caller
            dynamics_vector=dynamics_vector,
            stability_jacobian=stability_jacobian,
            bifurcation_spectrum=bifurcation_spectrum,
            dynamics_magnitude=np.linalg.norm(dynamics_vector)
        )
    
    def _compute_numerical_jacobian(self, latent_state: np.ndarray, 
                                  event_embedding: np.ndarray,
                                  epsilon: float = 1e-6) -> np.ndarray:
        """
        Compute numerical Jacobian for stability analysis.
        
        Args:
            latent_state: Current latent state
            event_embedding: Event embedding
            epsilon: Small perturbation for finite differences
            
        Returns:
            Jacobian matrix ∂F_θ/∂Z
        """
        jacobian = np.zeros((self.latent_dim, self.latent_dim))
        
        for i in range(self.latent_dim):
            # Perturb i-th dimension
            perturbed_state = latent_state.copy()
            perturbed_state[i] += epsilon
            
            zero_noise = np.zeros(self.latent_dim)
            perturbed_vector = self._compute_dynamics_vector(
                perturbed_state, event_embedding, zero_noise
            )
            original_vector = self._compute_dynamics_vector(
                latent_state, event_embedding, zero_noise
            )
            jacobian[:, i] = (perturbed_vector - original_vector) / epsilon
        
        return jacobian


class LatentFieldCompressionEngine:
    """
    Main engine for latent field compression and dynamics.
    
    Orchestrates encoding, dynamics, and decoding for scalable field simulation.
    """
    
    def __init__(self, engine_id: str = "latent_field_compression",
                 latent_dim: int = 32, grid_size: Tuple[int, int] = (50, 50)):
        """
        Initialize latent field compression engine.
        
        Args:
            engine_id: Unique identifier
            latent_dim: Dimension of latent space
            grid_size: Size of spatial grid for reconstruction
        """
        self.engine_id = engine_id
        self.latent_dim = latent_dim
        self.grid_size = grid_size
        
        # Initialize components
        self.field_encoder = FieldEncoder(latent_dim, encoder_type="nonlinear")
        self.field_decoder = FieldDecoder(latent_dim, decoder_type="nonlinear", grid_size=grid_size)
        self.event_encoder = EventEmbeddingEncoder(embedding_dim=16)
        self.dynamics_engine = LatentDynamicsEngine(latent_dim, dynamics_type="nonlinear")
        
        # State tracking
        self.current_latent_state: Optional[LatentFieldState] = None
        self.latent_history: List[LatentFieldState] = []
        self.dynamics_history: List[LatentDynamics] = []
        
        logger.info(f"🗜️ Latent Field Compression Engine initialized: {engine_id} (latent_dim={latent_dim})")
    
    def encode_field_to_latent(self, field_data: Dict[str, Dict[str, float]], 
                              timestep: int = 0) -> LatentFieldState:
        """
        Encode spatial field to latent representation.
        
        Args:
            field_data: Spatial field data
            timestep: Current timestep
            
        Returns:
            Latent field state
        """
        # Encode field
        latent_vector = self.field_encoder.encode_field(field_data)
        
        # Compute field energy (simplified)
        field_energy = np.sum(latent_vector**2)
        
        # Create latent state
        latent_state = LatentFieldState(
            timestep=timestep,
            timestamp=datetime.now(),
            latent_vector=latent_vector,
            field_energy=field_energy
        )
        
        self.current_latent_state = latent_state
        self.latent_history.append(latent_state)
        
        # Keep history manageable
        if len(self.latent_history) > 1000:
            self.latent_history = self.latent_history[-500:]
        
        return latent_state
    
    def encode_events_to_embedding(self, events: List[Dict[str, Any]]) -> np.ndarray:
        """
        Encode events to aggregated embedding.
        
        Args:
            events: List of events
            
        Returns:
            Aggregated event embedding
        """
        embeddings = self.event_encoder.encode_events(events)
        return self.event_encoder.aggregate_embeddings(embeddings)
    
    def evolve_latent_dynamics(self, events: List[Dict[str, Any]], 
                              noise_strength: float = 0.01) -> LatentFieldState:
        """
        Evolve latent field using dynamics: Z_{t+1} = Z_t + Δt·F_θ(Z_t, O(D_t), ξ_t)
        
        Args:
            events: Events at current timestep
            noise_strength: Strength of stochastic noise
            
        Returns:
            Updated latent field state
        """
        if self.current_latent_state is None:
            # Initialize with zero state
            self.current_latent_state = LatentFieldState(
                timestep=0,
                timestamp=datetime.now(),
                latent_vector=np.zeros(self.latent_dim)
            )
        
        # Encode events
        event_embedding = self.encode_events_to_embedding(events)
        
        # Generate noise
        noise = np.random.randn(self.latent_dim) * noise_strength
        
        # Compute dynamics
        dynamics = self.dynamics_engine.compute_dynamics(
            self.current_latent_state.latent_vector,
            event_embedding,
            noise
        )
        
        # Evolve state: Z_{t+1} = Z_t + Δt·F_θ
        dt = 0.1  # Time step
        new_latent_vector = self.current_latent_state.latent_vector + dt * dynamics.dynamics_vector
        
        # Update stability and bifurcation measures
        eigenvalues = dynamics.get_stability_eigenvalues()
        stability_measure = float(np.real(np.min(eigenvalues))) if len(eigenvalues) > 0 else 0.0
        bifurcation_measure = float(np.max(np.abs(eigenvalues))) if len(eigenvalues) > 0 else 0.0
        
        # Create new latent state
        new_latent_state = LatentFieldState(
            timestep=self.current_latent_state.timestep + 1,
            timestamp=datetime.now(),
            latent_vector=new_latent_vector,
            field_energy=np.sum(new_latent_vector**2),
            stability_measure=stability_measure,
            bifurcation_measure=bifurcation_measure
        )
        
        # Update state and history
        self.current_latent_state = new_latent_state
        self.latent_history.append(new_latent_state)
        self.dynamics_history.append(dynamics)
        
        # Keep history manageable
        if len(self.latent_history) > 1000:
            self.latent_history = self.latent_history[-500:]
            self.dynamics_history = self.dynamics_history[-500:]
        
        return new_latent_state
    
    def decode_latent_to_field(self, latent_state: LatentFieldState = None) -> Dict[str, Dict[str, float]]:
        """
        Decode latent state to spatial field.
        
        Args:
            latent_state: Latent state to decode (uses current if None)
            
        Returns:
            Reconstructed spatial field
        """
        if latent_state is None:
            latent_state = self.current_latent_state
        
        if latent_state is None:
            return {'density_grid': {}, 'coherence_grid': {}, 'entropy_grid': {}, 'stability_grid': {}}
        
        return self.field_decoder.decode_field(latent_state.latent_vector)
    
    def get_compression_metrics(self) -> Dict[str, Any]:
        """Get compression and dynamics metrics."""
        if not self.latent_history:
            return {'error': 'No latent history available'}
        
        # Compute compression statistics
        latent_norms = [state.get_latent_norm() for state in self.latent_history]
        energy_values = [state.field_energy for state in self.latent_history]
        stability_values = [state.stability_measure for state in self.latent_history]
        bifurcation_values = [state.bifurcation_measure for state in self.latent_history]
        
        # Compute dynamics statistics
        dynamics_norms = [dyn.get_dynamics_norm() for dyn in self.dynamics_history]
        
        return {
            'engine_id': self.engine_id,
            'latent_dimension': self.latent_dim,
            'grid_size': self.grid_size,
            'compression_ratio': f"{self.latent_dim}D vs {self.grid_size[0]*self.grid_size[1]}D",
            'avg_latent_norm': np.mean(latent_norms) if latent_norms else 0.0,
            'avg_field_energy': np.mean(energy_values) if energy_values else 0.0,
            'avg_stability': np.mean(stability_values) if stability_values else 0.0,
            'avg_bifurcation': np.mean(bifurcation_values) if bifurcation_values else 0.0,
            'avg_dynamics_magnitude': np.mean(dynamics_norms) if dynamics_norms else 0.0,
            'total_timesteps': len(self.latent_history),
            'current_stability': self.current_latent_state.stability_measure if self.current_latent_state else 0.0,
            'current_bifurcation': self.current_latent_state.bifurcation_measure if self.current_latent_state else 0.0
        }


# Global latent field compression engine
_latent_field_compression_engine = None


def get_latent_field_compression_engine(engine_id: str = "latent_field_compression",
                                      latent_dim: int = 32,
                                      grid_size: Tuple[int, int] = (50, 50)) -> LatentFieldCompressionEngine:
    """Get global latent field compression engine."""
    global _latent_field_compression_engine
    if _latent_field_compression_engine is None:
        _latent_field_compression_engine = LatentFieldCompressionEngine(engine_id, latent_dim, grid_size)
    return _latent_field_compression_engine


def compress_field_to_latent(field_data: Dict[str, Dict[str, float]], timestep: int = 0) -> LatentFieldState:
    """Compress spatial field to latent representation."""
    engine = get_latent_field_compression_engine()
    return engine.encode_field_to_latent(field_data, timestep)


def evolve_latent_field(events: List[Dict[str, Any]], noise_strength: float = 0.01) -> LatentFieldState:
    """Evolve latent field using compressed dynamics."""
    engine = get_latent_field_compression_engine()
    return engine.evolve_latent_dynamics(events, noise_strength)


def decode_latent_to_field(latent_state: LatentFieldState = None) -> Dict[str, Dict[str, float]]:
    """Decode latent state to spatial field."""
    engine = get_latent_field_compression_engine()
    return engine.decode_latent_to_field(latent_state)
