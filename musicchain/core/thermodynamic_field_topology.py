"""
Thermodynamic Field Topology Layer

Implements spatial structure R(k,p,t,x) on actual topology.

This layer adds:
- Discrete gradients ∇R(k,p,t) on graph edges
- Laplacian operator (Lf)_i = Σ w_ij (f_i - f_j) for diffusion
- Dirichlet energy for topological tension measurement
- Resource-specific diffusion dynamics

Architecture:
State Space R(k,p,t)
    ↓
Temporal Dynamics ∂_t R = F(Φ, Γ, Σ, κ, Ξ)
    ↓
Transition Operators T_{p_i→p_j}
    ↓
Spatial Structure ∇R(k,p,t) ← NEW
    ↓
Diffusion Dynamics ∂_t R = F_phase + F_diffusion + F_drift
"""

from typing import Dict, Any, List, Optional, Tuple, Set
from dataclasses import dataclass, field
from datetime import datetime
import math
import numpy as np
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GraphEdge:
    """
    Graph edge representing connection between users/tracks.
    
    Edge weight w_ij represents:
    - Semantic similarity
    - Interaction strength
    - Topological coupling
    """
    
    source_id: int
    target_id: int
    weight: float  # w_ij
    edge_type: str  # 'user_user', 'user_track', 'track_track'
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_gradient(self, source_value: float, target_value: float) -> float:
        """
        Compute discrete gradient along edge: ∇f = f_v - f_u
        
        This represents field voltage along the edge.
        """
        return target_value - source_value
    
    def get_weighted_gradient(self, source_value: float, target_value: float) -> float:
        """
        Compute weighted gradient: w_ij · (f_v - f_u)
        """
        return self.weight * (target_value - source_value)


Edge = GraphEdge  # API alias for field_thermodynamics_bp


@dataclass(frozen=True, slots=True)
class FieldGradient:
    """
    Discrete gradient ∇R(k,p,t) on graph topology.
    
    Represents field voltage along edges.
    """
    
    edge: GraphEdge
    resource_type: str  # 'mccc', 'fuel', 'gas'
    phase: str  # 'potential', 'active', 'settled'
    gradient_value: float  # ∇f = f_v - f_u
    weighted_gradient: float  # w_ij · ∇f
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_gradient_magnitude(self) -> float:
        """Get magnitude of gradient."""
        return abs(self.gradient_value)
    
    def get_tension(self) -> float:
        """
        Get tension along edge.
        
        High tension = large difference between connected nodes.
        """
        return abs(self.weighted_gradient)


@dataclass(frozen=True, slots=True)
class LaplacianField:
    """
    Laplacian operator (Lf)_i = Σ_j w_ij (f_i - f_j)
    
    Measures:
    - Diffusion pressure
    - Field mass excess/deficit
    - Attractor potential
    """
    
    node_id: int
    resource_type: str
    phase: str
    laplacian_value: float  # (Lf)_i
    neighbor_contributions: Dict[int, float]  # w_ij (f_i - f_j) for each neighbor
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_field_mass_excess(self) -> float:
        """
        Get field mass excess.
        
        (Lf)_i > 0: Node has more field mass than surroundings (overpressure)
        (Lf)_i < 0: Node is under-supplied (suction field)
        """
        return self.laplacian_value
    
    def is_attractor_candidate(self) -> bool:
        """
        Check if node is attractor candidate.
        
        Attractor candidates have positive Laplacian (field mass excess).
        """
        return self.laplacian_value > 0
    
    def is_sink_candidate(self) -> bool:
        """
        Check if node is sink candidate.
        
        Sink candidates have negative Laplacian (field mass deficit).
        """
        return self.laplacian_value < 0


@dataclass(frozen=True, slots=True)
class DriftVelocity:
    """
    Drift velocity field v_ij for directed field flow.
    
    Represents directed transport along edges (not just diffusion).
    
    Sources of drift:
    - Routing exposure (network centrality)
    - Replay persistence (attractor strength)
    - Semantic similarity (content alignment)
    - Creator influence (authority)
    - Latent cluster attraction (community structure)
    """
    
    source_id: int
    target_id: int
    velocity: float  # v_ij (positive = flow from source to target)
    routing_component: float  # From routing exposure
    replay_component: float  # From replay persistence
    semantic_component: float  # From semantic similarity
    influence_component: float  # From creator influence
    cluster_component: float  # From latent cluster attraction
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_total_drift_flux(self, resource_value: float) -> float:
        """
        Get drift flux: J_drift = v_ij · R
        
        This is the directed transport component.
        """
        return self.velocity * resource_value


@dataclass(frozen=True, slots=True)
class DirichletEnergy:
    """
    Dirichlet energy E = Σ_e w_e (f_v - f_u)^2
    
    Measures:
    - Topological tension
    - Inhomogeneous field energy
    - Cluster stability
    """
    
    resource_type: str
    phase: str
    total_energy: float
    edge_contributions: List[Tuple[GraphEdge, float]]  # (edge, w_e (f_v - f_u)^2)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_energy_density(self, num_edges: int) -> float:
        """Get energy density per edge."""
        if num_edges == 0:
            return 0.0
        return self.total_energy / num_edges
    
    def is_high_tension(self, threshold: float = 0.1) -> bool:
        """
        Check if field has high tension.
        
        High energy = inhomogeneous, unstable, potential for emergence
        """
        return self.total_energy > threshold
    
    def is_stable(self, threshold: float = 0.01) -> bool:
        """
        Check if field is stable.
        
        Low energy = homogeneous, stable, attractor landscape
        """
        return self.total_energy < threshold


class ThermodynamicFieldTopology:
    """
    Main engine for thermodynamic field topology on graph structure.
    
    Implements:
    - Graph topology management
    - Discrete gradient computation
    - Laplacian operator
    - Dirichlet energy calculation
    - Diffusion dynamics
    """
    
    def __init__(self, engine_id: str = "thermodynamic_field_topology"):
        """Initialize field topology engine."""
        self.engine_id = engine_id
        
        # Graph structure
        self.nodes: Set[int] = set()
        self.edges: Dict[Tuple[int, int], GraphEdge] = {}
        self.adjacency: Dict[int, List[int]] = defaultdict(list)
        
        # Resource values on nodes
        self.node_resources: Dict[int, Dict[str, Dict[str, float]]] = defaultdict(
            lambda: defaultdict(dict)
        )  # node_id -> resource_type -> phase -> value
        
        # Diffusion parameters (resource-specific)
        self.diffusion_coefficients: Dict[str, float] = {
            'fuel': 0.1,      # High diffusion
            'gas': 0.05,      # Moderate diffusion with turbulence
            'mccc': 0.01      # Low diffusion (sedimentary)
        }
        
        # Phase-specific diffusion (only projected/active diffuse)
        self.phase_diffusion: Dict[str, float] = {
            'potential': 1.0,
            'active': 1.0,
            'settled': 0.0    # Settled does not diffuse
        }
        
        # Drift velocity components (edge-specific)
        self.drift_velocities: Dict[Tuple[int, int], DriftVelocity] = {}
        
        # Drift component weights
        self.drift_weights: Dict[str, float] = {
            'routing': 0.3,
            'replay': 0.3,
            'semantic': 0.2,
            'influence': 0.1,
            'cluster': 0.1
        }
        
        # Numerical stability parameters
        self.max_velocity = 10.0  # Maximum drift velocity
        self.velocity_damping = 0.98  # Damping factor (0 < gamma < 1)
        self.max_node_mass = 1e6  # Maximum resource value per node
        self.max_total_energy = 1e9  # Maximum Dirichlet energy threshold
        
        logger.info(f"🌐 Thermodynamic Field Topology initialized: {engine_id}")
    
    def add_node(self, node_id: int) -> None:
        """Add node to topology."""
        self.nodes.add(node_id)
    
    def add_edge(self, source_id: int, target_id: int, weight: float, 
                 edge_type: str = 'user_user') -> None:
        """
        Add edge to topology.
        
        Args:
            source_id: Source node ID
            target_id: Target node ID
            weight: Edge weight w_ij
            edge_type: Type of edge
        """
        # Add nodes if not present
        self.add_node(source_id)
        self.add_node(target_id)
        
        # Create edge
        edge = GraphEdge(
            source_id=source_id,
            target_id=target_id,
            weight=weight,
            edge_type=edge_type
        )
        
        # Store edge (undirected)
        self.edges[(source_id, target_id)] = edge
        self.edges[(target_id, source_id)] = edge
        
        # Update adjacency
        self.adjacency[source_id].append(target_id)
        self.adjacency[target_id].append(source_id)
        
        logger.debug(f"🔗 Added edge: {source_id} <-> {target_id} (w={weight:.3f})")
    
    def set_node_resource(self, node_id: int, resource_type: str, 
                         phase: str, value: float) -> None:
        """
        Set resource value for a node with hard clamping.
        
        CRITICAL: Values are clamped to prevent numerical explosion.
        
        Args:
            node_id: Node ID
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            value: Resource value
        """
        # CRITICAL: Clamp to prevent numerical explosion
        clamped_value = np.clip(value, 0.0, self.max_node_mass)
        
        # Assert finite
        assert np.isfinite(clamped_value), f"Non-finite resource value: {value}"
        
        self.node_resources[node_id][resource_type][phase] = clamped_value
    
    def get_node_resource(self, node_id: int, resource_type: str, 
                         phase: str) -> float:
        """Get resource value for a node."""
        return self.node_resources[node_id][resource_type].get(phase, 0.0)
    
    def compute_drift_velocity(self, edge: GraphEdge,
                              routing_exposure: float = 0.0,
                              replay_persistence: float = 0.0,
                              semantic_similarity: float = 0.0,
                              creator_influence: float = 0.0,
                              cluster_attraction: float = 0.0) -> DriftVelocity:
        """
        Compute drift velocity for an edge with clamping.
        
        v_ij = w_routing * routing + w_replay * replay + w_semantic * semantic + 
               w_influence * influence + w_cluster * cluster
        
        CRITICAL: Velocity is clamped to prevent unbounded growth.
        
        Args:
            edge: Graph edge
            routing_exposure: Network centrality component
            replay_persistence: Attractor strength component
            semantic_similarity: Content alignment component
            creator_influence: Authority component
            cluster_attraction: Community structure component
        
        Returns:
            DriftVelocity object with clamped velocity
        """
        # Weighted combination of components
        velocity = (self.drift_weights['routing'] * routing_exposure +
                   self.drift_weights['replay'] * replay_persistence +
                   self.drift_weights['semantic'] * semantic_similarity +
                   self.drift_weights['influence'] * creator_influence +
                   self.drift_weights['cluster'] * cluster_attraction)
        
        # CRITICAL: Clamp velocity to prevent explosion
        velocity = np.clip(velocity, -self.max_velocity, self.max_velocity)
        
        # Assert finite
        assert np.isfinite(velocity), f"Non-finite velocity computed: {velocity}"
        
        return DriftVelocity(
            source_id=edge.source_id,
            target_id=edge.target_id,
            velocity=velocity,
            routing_component=routing_exposure,
            replay_component=replay_persistence,
            semantic_component=semantic_similarity,
            influence_component=creator_influence,
            cluster_component=cluster_attraction
        )
    
    def set_edge_drift_velocity(self, edge: GraphEdge,
                               routing_exposure: float = 0.0,
                               replay_persistence: float = 0.0,
                               semantic_similarity: float = 0.0,
                               creator_influence: float = 0.0,
                               cluster_attraction: float = 0.0) -> None:
        """
        Set drift velocity for an edge.
        """
        drift = self.compute_drift_velocity(
            edge, routing_exposure, replay_persistence,
            semantic_similarity, creator_influence, cluster_attraction
        )
        self.drift_velocities[(edge.source_id, edge.target_id)] = drift
        self.drift_velocities[(edge.target_id, edge.source_id)] = drift
    
    def compute_drift_flux(self, edge: GraphEdge, resource_type: str,
                          phase: str) -> float:
        """
        Compute drift flux along edge: J_drift = v_ij · R
        
        This is the directed transport component.
        """
        if (edge.source_id, edge.target_id) not in self.drift_velocities:
            return 0.0
        
        drift = self.drift_velocities[(edge.source_id, edge.target_id)]
        resource_value = self.get_node_resource(edge.source_id, resource_type, phase)
        
        return drift.get_total_drift_flux(resource_value)
    
    def apply_drift_dynamics(self, resource_type: str, phase: str,
                           dt: float = 0.1) -> Dict[int, float]:
        """
        Apply drift dynamics to all nodes using edge-based conservative flux.
        
        F_drift = -∇·(vR)
        
        CRITICAL: Drift must be mass-conserving like diffusion.
        For each edge: flux from i to j, and -flux from j to i.
        
        CRITICAL FIX: Two-phase update to prevent live mutation during iteration.
        Phase 1: Compute all fluxes
        Phase 2: Apply all changes
        Phase 3: Apply damping to velocities (prevent positive feedback)
        
        Returns dictionary of node_id -> drift change.
        """
        # Phase 1: Compute all drift fluxes (no state mutation)
        drift_fluxes = {}
        processed_edges = set()
        
        for (source_id, target_id), edge in self.edges.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            # Compute drift flux from source to target
            drift_flux = self.compute_drift_flux(edge, resource_type, phase)
            drift_fluxes[edge_key] = drift_flux
        
        # Phase 2: Compute net changes for each node
        changes = defaultdict(float)
        
        for (source_id, target_id), drift_flux in drift_fluxes.items():
            # Apply drift (mass-conserving)
            # delta[i] -= flux, delta[j] += flux
            changes[source_id] -= drift_flux * dt
            changes[target_id] += drift_flux * dt
        
        # Verify mass conservation
        total_change = sum(changes.values())
        if abs(total_change) > 1e-6:
            logger.warning(f"⚠️ Drift mass conservation violation: {total_change:.6f}")
        
        # Phase 3: Apply changes to nodes (single pass)
        for node_id in self.nodes:
            drift_change = changes[node_id]
            current_value = self.get_node_resource(node_id, resource_type, phase)
            new_value = max(0.0, current_value + drift_change)
            self.set_node_resource(node_id, resource_type, phase, new_value)
        
        # Phase 4: Apply damping to drift velocities to prevent positive feedback
        # v_{t+1} = gamma * v_t, where 0 < gamma < 1
        for edge_key, drift in self.drift_velocities.items():
            damped_velocity = drift.velocity * self.velocity_damping
            # Re-clamp after damping
            damped_velocity = np.clip(damped_velocity, -self.max_velocity, self.max_velocity)
            
            # Update the drift velocity
            self.drift_velocities[edge_key] = DriftVelocity(
                source_id=drift.source_id,
                target_id=drift.target_id,
                velocity=damped_velocity,
                routing_component=drift.routing_component,
                replay_component=drift.replay_component,
                semantic_component=drift.semantic_component,
                influence_component=drift.influence_component,
                cluster_component=drift.cluster_component
            )
        
        logger.debug(f"🌊 Applied conservative drift dynamics for {resource_type}/{phase}: "
                    f"avg_change={np.mean(list(changes.values())):.6f}, "
                    f"mass_error={total_change:.6f}, "
                    f"damping={self.velocity_damping}")
        
        return dict(changes)
    
    def compute_edge_gradient(self, edge: GraphEdge, resource_type: str, 
                             phase: str) -> FieldGradient:
        """
        Compute discrete gradient along edge.
        
        ∇f = f_v - f_u
        """
        source_value = self.get_node_resource(edge.source_id, resource_type, phase)
        target_value = self.get_node_resource(edge.target_id, resource_type, phase)
        
        gradient_value = edge.get_gradient(source_value, target_value)
        weighted_gradient = edge.get_weighted_gradient(source_value, target_value)
        
        return FieldGradient(
            edge=edge,
            resource_type=resource_type,
            phase=phase,
            gradient_value=gradient_value,
            weighted_gradient=weighted_gradient
        )
    
    def compute_laplacian(self, node_id: int, resource_type: str, 
                         phase: str) -> LaplacianField:
        """
        Compute Laplacian operator for a node.
        
        (Lf)_i = Σ_j w_ij (f_i - f_j)
        """
        if node_id not in self.adjacency:
            return LaplacianField(
                node_id=node_id,
                resource_type=resource_type,
                phase=phase,
                laplacian_value=0.0,
                neighbor_contributions={}
            )
        
        node_value = self.get_node_resource(node_id, resource_type, phase)
        neighbor_contributions = {}
        laplacian_value = 0.0
        
        for neighbor_id in self.adjacency[node_id]:
            edge = self.edges[(node_id, neighbor_id)]
            neighbor_value = self.get_node_resource(neighbor_id, resource_type, phase)
            
            contribution = edge.weight * (node_value - neighbor_value)
            neighbor_contributions[neighbor_id] = contribution
            laplacian_value += contribution
        
        return LaplacianField(
            node_id=node_id,
            resource_type=resource_type,
            phase=phase,
            laplacian_value=laplacian_value,
            neighbor_contributions=neighbor_contributions
        )
    
    def compute_dirichlet_energy(self, resource_type: str, 
                                 phase: str) -> DirichletEnergy:
        """
        Compute Dirichlet energy for the field.
        
        E = Σ_e w_e (f_v - f_u)^2
        """
        edge_contributions = []
        total_energy = 0.0
        
        # Use unique edges (undirected)
        processed_edges = set()
        
        for (source_id, target_id), edge in self.edges.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            gradient = self.compute_edge_gradient(edge, resource_type, phase)
            contribution = edge.weight * (gradient.gradient_value ** 2)
            edge_contributions.append((edge, contribution))
            total_energy += contribution
        
        return DirichletEnergy(
            resource_type=resource_type,
            phase=phase,
            total_energy=total_energy,
            edge_contributions=edge_contributions
        )
    
    def compute_edge_flux(self, edge: GraphEdge, resource_type: str, 
                         phase: str, dt: float = 0.1) -> float:
        """
        Compute flux along edge: F_i→j = λ w_ij (R_i - R_j)
        
        This is flux-conservative and antisymmetric:
        - Flux from i to j = -Flux from j to i
        - Total mass conserved
        """
        source_value = self.get_node_resource(edge.source_id, resource_type, phase)
        target_value = self.get_node_resource(edge.target_id, resource_type, phase)
        
        # Get diffusion coefficients
        resource_diffusion = self.diffusion_coefficients.get(resource_type, 0.05)
        phase_diffusion = self.phase_diffusion.get(phase, 1.0)
        
        # Combined diffusion coefficient
        lambda_diffusion = resource_diffusion * phase_diffusion
        
        # Edge flux (positive = flow from source to target)
        flux = lambda_diffusion * edge.weight * (source_value - target_value) * dt
        
        return flux
    
    def compute_all_edge_fluxes(self, resource_type: str, 
                                phase: str, dt: float = 0.1,
                                clamp_antisymmetry: bool = False) -> Dict[Tuple[int, int], float]:
        """
        Compute fluxes for all edges.
        
        Args:
            resource_type: Type of resource (mccc, fuel, gas)
            phase: Phase of resource (potential, active, settled)
            dt: Timestep
            clamp_antisymmetry: If True, enforce exact antisymmetry: flux_ij = -flux_ji
        
        Returns dictionary of (source_id, target_id) -> flux
        """
        fluxes = {}
        
        # Use unique edges (undirected)
        processed_edges = set()
        
        for (source_id, target_id), edge in self.edges.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            if clamp_antisymmetry:
                # Compute flux once and enforce exact antisymmetry
                flux = self.compute_edge_flux(edge, resource_type, phase, dt)
                fluxes[(source_id, target_id)] = flux
                fluxes[(target_id, source_id)] = -flux  # Exact antisymmetry
            else:
                # Compute flux independently (may have antisymmetry errors)
                flux = self.compute_edge_flux(edge, resource_type, phase, dt)
                fluxes[(source_id, target_id)] = flux
        
        return fluxes
    
    def apply_flux_conservative_diffusion(self, resource_type: str, 
                                         phase: str, dt: float = 0.1,
                                         clamp_antisymmetry: bool = False,
                                         disable_mass_correction: bool = False) -> Dict[int, float]:
        """
        Apply flux-conservative diffusion to all nodes with mass enforcement.
        
        Process:
        1. Compute all edge fluxes
        2. Apply fluxes to nodes (mass-conserving)
        3. Enforce mass conservation with renormalization if needed
        4. Track raw flux diagnostics for positive drift bias analysis
        5. Track edge antisymmetry error (E_ij + E_ji ≈ 0)
        
        Args:
            resource_type: Type of resource (mccc, fuel, gas)
            phase: Phase of resource (potential, active, settled)
            dt: Timestep
            clamp_antisymmetry: If True, enforce exact antisymmetry: flux_ij = -flux_ji
            disable_mass_correction: If True, skip mass correction renormalization
        
        Returns dictionary of node_id -> net flux change.
        """
        # Store total mass before diffusion
        total_mass_before = 0.0
        for node_id in self.nodes:
            total_mass_before += self.get_node_resource(node_id, resource_type, phase)
        
        # Compute all edge fluxes
        edge_fluxes = self.compute_all_edge_fluxes(resource_type, phase, dt, clamp_antisymmetry)
        
        # DIAGNOSTIC: Track raw flux per edge
        total_in_flux = 0.0
        total_out_flux = 0.0
        flux_magnitudes = []
        
        for (source_id, target_id), flux in edge_fluxes.items():
            flux_magnitude = abs(flux)
            flux_magnitudes.append(flux_magnitude)
            
            if flux > 0:
                # Positive flux = flow from source to target
                total_in_flux += flux
                total_out_flux += flux
            else:
                # Negative flux = flow from target to source
                total_in_flux += abs(flux)
                total_out_flux += abs(flux)
        
        # Compute net flux error (should be zero for perfect conservation)
        net_flux_error = abs(total_in_flux - total_out_flux)
        
        # DIAGNOSTIC: Track edge antisymmetry error
        # For each undirected edge, check if E_ij + E_ji ≈ 0
        antisymmetry_errors = []
        processed_edges = set()
        
        for (source_id, target_id), flux in edge_fluxes.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            # Get flux in both directions
            flux_ij = edge_fluxes.get((source_id, target_id), 0.0)
            flux_ji = edge_fluxes.get((target_id, source_id), 0.0)
            
            # Antisymmetry error: E_ij + E_ji should be 0
            antisymmetry_error = abs(flux_ij + flux_ji)
            antisymmetry_errors.append(antisymmetry_error)
        
        avg_antisymmetry_error = np.mean(antisymmetry_errors) if antisymmetry_errors else 0.0
        max_antisymmetry_error = np.max(antisymmetry_errors) if antisymmetry_errors else 0.0
        
        # Compute net flux for each node
        net_fluxes = defaultdict(float)
        
        for (source_id, target_id), flux in edge_fluxes.items():
            # Flux from source to target
            net_fluxes[source_id] -= flux
            net_fluxes[target_id] += flux
        
        # Apply fluxes to nodes
        changes = {}
        for node_id in self.nodes:
            net_flux = net_fluxes[node_id]
            current_value = self.get_node_resource(node_id, resource_type, phase)
            new_value = max(0.0, current_value + net_flux)
            self.set_node_resource(node_id, resource_type, phase, new_value)
            changes[node_id] = net_flux
        
        # Store total mass after diffusion
        total_mass_after = 0.0
        for node_id in self.nodes:
            total_mass_after += self.get_node_resource(node_id, resource_type, phase)
        
        # Verify mass conservation
        total_change = sum(changes.values())
        mass_error = abs(total_mass_after - total_mass_before)
        
        # DIAGNOSTIC: Log flux statistics
        if mass_error > 1e-6:
            logger.warning(f"⚠️ Mass conservation violation: {mass_error:.6f} "
                         f"(before={total_mass_before:.6f}, after={total_mass_after:.6f})")
            logger.warning(f"📊 Flux diagnostics: "
                         f"total_in={total_in_flux:.6f}, "
                         f"total_out={total_out_flux:.6f}, "
                         f"net_error={net_flux_error:.6f}, "
                         f"avg_flux_mag={np.mean(flux_magnitudes):.6f}, "
                         f"max_flux_mag={np.max(flux_magnitudes):.6f}")
            logger.warning(f"🔍 Antisymmetry diagnostics: "
                         f"avg_error={avg_antisymmetry_error:.10f}, "
                         f"max_error={max_antisymmetry_error:.10f}")
            
            # CRITICAL: Enforce mass conservation with renormalization
            # Skip if disable_mass_correction is True (for ablation experiments)
            if not disable_mass_correction and total_mass_after > 1e-9:
                correction_factor = total_mass_before / total_mass_after
                logger.info(f"🔧 Applying mass correction factor: {correction_factor:.6f}")
                
                for node_id in self.nodes:
                    current_value = self.get_node_resource(node_id, resource_type, phase)
                    corrected_value = current_value * correction_factor
                    self.set_node_resource(node_id, resource_type, phase, corrected_value)
        
        logger.debug(f"🌊 Applied flux-conservative diffusion for {resource_type}/{phase}: "
                    f"avg_flux={np.mean(list(changes.values())):.6f}, "
                    f"mass_error={mass_error:.6f}, "
                    f"antisymmetry_error={avg_antisymmetry_error:.10f}")
        
        return changes
    
    def compute_diffusion_step(self, node_id: int, resource_type: str, 
                               phase: str, dt: float = 0.1) -> float:
        """
        Compute diffusion step for a node (legacy method).
        
        ∂_t R = -λ · L · R
        
        Where λ is diffusion coefficient (resource-specific).
        
        Note: For mass conservation, use apply_flux_conservative_diffusion instead.
        """
        laplacian = self.compute_laplacian(node_id, resource_type, phase)
        
        # Get diffusion coefficients
        resource_diffusion = self.diffusion_coefficients.get(resource_type, 0.05)
        phase_diffusion = self.phase_diffusion.get(phase, 1.0)
        
        # Combined diffusion coefficient
        lambda_diffusion = resource_diffusion * phase_diffusion
        
        # Diffusion step
        diffusion_change = -lambda_diffusion * laplacian.laplacian_value * dt
        
        return diffusion_change
    
    def apply_diffusion_dynamics(self, resource_type: str, phase: str, 
                                dt: float = 0.1, use_flux_conservative: bool = True,
                                clamp_antisymmetry: bool = False,
                                disable_mass_correction: bool = False) -> Dict[int, float]:
        """
        Apply diffusion dynamics to all nodes.
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            dt: Time step
            use_flux_conservative: If True, use mass-conserving edge fluxes
            clamp_antisymmetry: If True, enforce exact antisymmetry: flux_ij = -flux_ji
            disable_mass_correction: If True, skip mass correction renormalization
        
        Returns dictionary of node_id -> resource change.
        """
        if use_flux_conservative:
            # Use flux-conservative edge-based diffusion
            return self.apply_flux_conservative_diffusion(resource_type, phase, dt, clamp_antisymmetry, disable_mass_correction)
        else:
            # Legacy node-based diffusion (not mass-conserving)
            changes = {}
            
            for node_id in self.nodes:
                diffusion_change = self.compute_diffusion_step(
                    node_id, resource_type, phase, dt
                )
                changes[node_id] = diffusion_change
                
                # Apply change
                current_value = self.get_node_resource(node_id, resource_type, phase)
                new_value = max(0.0, current_value + diffusion_change)
                self.set_node_resource(node_id, resource_type, phase, new_value)
            
            logger.debug(f"🌊 Applied legacy diffusion for {resource_type}/{phase}: "
                        f"avg_change={np.mean(list(changes.values())):.6f}")
            
            return changes
    
    def apply_reaction_diffusion_drift(self, resource_type: str, phase: str,
                                      phase_flux: Dict[int, float],
                                      dt: float = 0.1,
                                      use_flux_conservative: bool = True) -> Dict[int, float]:
        """
        Apply complete reaction-diffusion-drift dynamics.
        
        ∂_t R = F_phase + F_diffusion + F_drift
        
        Where:
        - F_phase: Local phase transitions (mass creation/destruction)
        - F_diffusion: Isotropic diffusion (-λLR)
        - F_drift: Directed field flow (-∇·(vR))
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            phase_flux: Dictionary of node_id -> phase flux (F_phase)
            dt: Time step
            use_flux_conservative: If True, use mass-conserving diffusion
        
        Returns:
            Dictionary of node_id -> total change
        """
        # Apply diffusion
        diffusion_changes = self.apply_diffusion_dynamics(
            resource_type, phase, dt, use_flux_conservative
        )
        
        # Apply drift
        drift_changes = self.apply_drift_dynamics(resource_type, phase, dt)
        
        # Apply phase flux (local mass creation/destruction)
        total_changes = {}
        for node_id in self.nodes:
            diffusion_change = diffusion_changes.get(node_id, 0.0)
            drift_change = drift_changes.get(node_id, 0.0)
            phase_change = phase_flux.get(node_id, 0.0)
            
            total_change = diffusion_change + drift_change + phase_change
            current_value = self.get_node_resource(node_id, resource_type, phase)
            new_value = max(0.0, current_value + total_change)
            self.set_node_resource(node_id, resource_type, phase, new_value)
            
            total_changes[node_id] = total_change
        
        # Compute mass balance
        total_phase_flux = sum(phase_flux.values())
        total_diffusion_flux = sum(diffusion_changes.values())
        total_drift_flux = sum(drift_changes.values())
        total_system_change = sum(total_changes.values())
        
        logger.info(f"🌊 Applied reaction-diffusion-drift for {resource_type}/{phase}: "
                   f"phase_flux={total_phase_flux:.6f}, "
                   f"diffusion_flux={total_diffusion_flux:.6f}, "
                   f"drift_flux={total_drift_flux:.6f}, "
                   f"total_change={total_system_change:.6f}")
        
        return total_changes
    
    def identify_attractor_centers(self, resource_type: str, 
                                  phase: str) -> List[int]:
        """
        Identify attractor centers.
        
        Attractor centers have positive Laplacian (field mass excess).
        """
        attractors = []
        
        for node_id in self.nodes:
            laplacian = self.compute_laplacian(node_id, resource_type, phase)
            if laplacian.is_attractor_candidate():
                attractors.append(node_id)
        
        return attractors
    
    def identify_sink_regions(self, resource_type: str, 
                             phase: str) -> List[int]:
        """
        Identify sink regions.
        
        Sink regions have negative Laplacian (field mass deficit).
        """
        sinks = []
        
        for node_id in self.nodes:
            laplacian = self.compute_laplacian(node_id, resource_type, phase)
            if laplacian.is_sink_candidate():
                sinks.append(node_id)
        
        return sinks
    
    def identify_bridge_nodes(self, resource_type: str, 
                             phase: str, threshold: float = 0.5) -> List[int]:
        """
        Identify bridge nodes.
        
        Bridge nodes have high gradient transfer between regions.
        """
        bridges = []
        
        for node_id in self.nodes:
            # Compute total gradient magnitude for all edges
            total_gradient = 0.0
            for neighbor_id in self.adjacency[node_id]:
                edge = self.edges[(node_id, neighbor_id)]
                gradient = self.compute_edge_gradient(edge, resource_type, phase)
                total_gradient += gradient.get_gradient_magnitude()
            
            # Normalize by degree
            degree = len(self.adjacency[node_id])
            avg_gradient = total_gradient / degree if degree > 0 else 0.0
            
            if avg_gradient > threshold:
                bridges.append(node_id)
        
        return bridges
    
    def compute_propagation_matrix(self, resource_type: str, phase: str, dt: float = 0.1) -> np.ndarray:
        """
        Compute the propagation matrix for spectral analysis.
        
        The propagation matrix P represents the linearized dynamics:
        R_{t+1} = P * R_t
        
        This is used to compute spectral radius and identify amplification modes.
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            dt: Time step
        
        Returns:
            Propagation matrix P (n x n where n = num_nodes)
        """
        num_nodes = len(self.nodes)
        node_list = sorted(self.nodes)
        node_index = {node_id: i for i, node_id in enumerate(node_list)}
        
        # Initialize propagation matrix
        P = np.zeros((num_nodes, num_nodes))
        
        # Get diffusion coefficient
        diffusion_coeff = self.diffusion_coefficients.get(resource_type, 0.05)
        phase_diff = self.phase_diffusion.get(phase, 1.0)
        lambda_diff = diffusion_coeff * phase_diff
        
        # Build propagation matrix from edge fluxes
        processed_edges = set()
        
        for (source_id, target_id), edge in self.edges.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            # Diffusion contribution
            # Flux from i to j: lambda * w_ij * (R_i - R_j) * dt
            # This contributes to P[i,i] and P[i,j], P[j,i], P[j,j]
            
            i = node_index[source_id]
            j = node_index[target_id]
            
            # Diffusion matrix entries
            # dR_i/dt = -lambda * w_ij * (R_i - R_j)
            # dR_j/dt = -lambda * w_ij * (R_j - R_i)
            
            weight = edge.weight
            diffusion_rate = lambda_diff * weight * dt
            
            # Diagonal terms (self-influence)
            P[i, i] += (1.0 - diffusion_rate)
            P[j, j] += (1.0 - diffusion_rate)
            
            # Off-diagonal terms (coupling)
            P[i, j] += diffusion_rate
            P[j, i] += diffusion_rate
        
        # Add drift contribution if available
        for edge_key, drift in self.drift_velocities.items():
            source_id, target_id = edge_key
            if source_id not in node_index or target_id not in node_index:
                continue
            
            i = node_index[source_id]
            j = node_index[target_id]
            
            # Drift contribution
            # Flux from i to j: v_ij * R_i * dt
            drift_rate = drift.velocity * dt
            
            # Clamp drift rate for stability
            drift_rate = np.clip(drift_rate, -0.5, 0.5)
            
            P[i, i] -= drift_rate
            P[j, j] += drift_rate
        
        return P
    
    def compute_spectral_radius(self, resource_type: str, phase: str, dt: float = 0.1) -> float:
        """
        Compute spectral radius of propagation matrix.
        
        The spectral radius ρ(P) = max|λ_i| where λ_i are eigenvalues of P.
        
        If ρ(P) > 1, the system has amplification modes (unstable).
        If ρ(P) < 1, the system is dissipative (stable).
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            dt: Time step
        
        Returns:
            Spectral radius
        """
        P = self.compute_propagation_matrix(resource_type, phase, dt)
        
        # Compute eigenvalues
        eigenvalues = np.linalg.eigvals(P)
        
        # Spectral radius = max absolute eigenvalue
        spectral_radius = np.max(np.abs(eigenvalues))
        
        # Assert finite
        assert np.isfinite(spectral_radius), f"Non-finite spectral radius: {spectral_radius}"
        
        # Log if amplification detected
        if spectral_radius > 1.0:
            logger.warning(f"⚠️ Amplification mode detected for {resource_type}/{phase}: "
                         f"ρ(P)={spectral_radius:.6f} > 1.0")
        
        return spectral_radius
    
    def compute_field_entropy(self, resource_type: str, phase: str) -> float:
        """
        Compute Shannon entropy of the field distribution.
        
        S = -Σ p_i * log(p_i)
        
        where p_i = R_i / Σ R (normalized resource distribution)
        
        High entropy = uniform distribution (disordered)
        Low entropy = concentrated distribution (ordered/attractor)
        
        This helps detect:
        - Viral concentration (entropy decrease)
        - Bot condensation (entropy decrease)
        - Replay loops (entropy decrease)
        - Frozen states (very low entropy)
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
        
        Returns:
            Shannon entropy
        """
        # Get all resource values
        values = []
        for node_id in self.nodes:
            value = self.get_node_resource(node_id, resource_type, phase)
            values.append(value)
        
        values = np.array(values)
        total = np.sum(values)
        
        # Handle zero total mass
        if total < 1e-9:
            return 0.0
        
        # Normalize to probabilities
        probabilities = values / total
        
        # Remove zero probabilities to avoid log(0)
        probabilities = probabilities[probabilities > 0]
        
        # Compute Shannon entropy
        entropy = -np.sum(probabilities * np.log(probabilities))
        
        # Assert finite
        assert np.isfinite(entropy), f"Non-finite entropy: {entropy}"
        
        return entropy
    
    def compute_gini_coefficient(self, resource_type: str, phase: str) -> float:
        """
        Compute Gini coefficient for resource inequality.
        
        G = 1 - 2 * Σ (n+1-i) * x_i / (n * Σ x_i)
        
        where x_i are sorted resource values.
        
        G = 0: Perfect equality (uniform distribution)
        G = 1: Perfect inequality (all mass on one node)
        
        This helps detect:
        - Resource concentration
        - Attractor strength
        - Bot amplification (high Gini)
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
        
        Returns:
            Gini coefficient [0, 1]
        """
        # Get all resource values
        values = []
        for node_id in self.nodes:
            value = self.get_node_resource(node_id, resource_type, phase)
            values.append(value)
        
        values = np.array(values)
        values = np.sort(values)
        n = len(values)
        
        # Handle zero or single node
        if n < 2 or np.sum(values) < 1e-9:
            return 0.0
        
        # Compute Gini coefficient
        cumulative = np.cumsum(values, dtype=float)
        gini = (n + 1 - 2 * np.sum(cumulative) / cumulative[-1]) / n
        
        # Clamp to [0, 1]
        gini = max(0.0, min(1.0, gini))
        
        # Assert finite
        assert np.isfinite(gini), f"Non-finite Gini coefficient: {gini}"
        
        return gini
    
    def compute_divergence_field(self, resource_type: str, phase: str, dt: float = 0.1) -> Dict[int, float]:
        """
        Compute divergence field per node (∇·F).
        
        Divergence measures net flux out of a node:
        ∇·F_i = Σ_j F_ij
        
        where F_ij is flux from i to j.
        
        Positive divergence = net outflow (mass leaving)
        Negative divergence = net inflow (mass entering)
        Zero divergence = mass-conserving at node
        
        This helps identify:
        - Where synthetic mass appears (non-zero divergence in conservative ops)
        - Source/sink regions
        - Attractor centers (negative divergence)
        - Source regions (positive divergence)
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
            dt: Time step
        
        Returns:
            Dictionary of node_id -> divergence
        """
        # Compute all edge fluxes
        edge_fluxes = self.compute_all_edge_fluxes(resource_type, phase, dt)
        
        # Compute divergence for each node
        divergence = defaultdict(float)
        
        for (source_id, target_id), flux in edge_fluxes.items():
            # Flux from source to target
            # Divergence at source: -flux (outflow)
            # Divergence at target: +flux (inflow)
            divergence[source_id] -= flux
            divergence[target_id] += flux
        
        # For mass-conserving operations, divergence should be ~0
        # Non-zero divergence indicates synthetic mass creation/destruction
        
        return dict(divergence)
    
    def compute_diffusion_operator(self, resource_type: str, phase: str) -> np.ndarray:
        """
        Compute the diffusion operator matrix (Laplacian-based).
        
        The diffusion operator L represents:
        ∂_t R = -λ * L * R
        
        where L is the weighted graph Laplacian.
        
        This is used for spectral analysis to identify:
        - Diffusion stability (eigenvalues should be non-negative)
        - Amplification modes (eigenvalues < 0 indicate instability)
        - Relaxation timescales (inverse of eigenvalues)
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
        
        Returns:
            Diffusion operator matrix L (n x n)
        """
        num_nodes = len(self.nodes)
        node_list = sorted(self.nodes)
        node_index = {node_id: i for i, node_id in enumerate(node_list)}
        
        # Initialize Laplacian matrix
        L = np.zeros((num_nodes, num_nodes))
        
        # Get diffusion coefficient
        diffusion_coeff = self.diffusion_coefficients.get(resource_type, 0.05)
        phase_diff = self.phase_diffusion.get(phase, 1.0)
        lambda_diff = diffusion_coeff * phase_diff
        
        # Build weighted Laplacian
        processed_edges = set()
        
        for (source_id, target_id), edge in self.edges.items():
            edge_key = tuple(sorted((source_id, target_id)))
            if edge_key in processed_edges:
                continue
            processed_edges.add(edge_key)
            
            i = node_index[source_id]
            j = node_index[target_id]
            
            weight = edge.weight
            
            # Laplacian entries
            L[i, i] += weight
            L[j, j] += weight
            L[i, j] -= weight
            L[j, i] -= weight
        
        # Scale by diffusion coefficient
        L = lambda_diff * L
        
        return L
    
    def analyze_diffusion_spectrum(self, resource_type: str, phase: str) -> Dict[str, Any]:
        """
        Perform spectral analysis of the diffusion operator.
        
        Computes eigenvalues and eigenvectors to identify:
        - Stability (all eigenvalues should be non-negative)
        - Amplification modes (negative eigenvalues)
        - Relaxation timescales
        - Dominant modes
        
        Args:
            resource_type: 'mccc', 'fuel', 'gas'
            phase: 'potential', 'active', 'settled'
        
        Returns:
            Dictionary with spectral analysis results
        """
        L = self.compute_diffusion_operator(resource_type, phase)
        
        # Compute eigenvalues
        eigenvalues = np.linalg.eigvals(L)
        
        # Sort eigenvalues
        eigenvalues_sorted = np.sort(eigenvalues)
        
        # Spectral analysis
        min_eigenvalue = np.min(eigenvalues)
        max_eigenvalue = np.max(eigenvalues)
        spectral_radius = np.max(np.abs(eigenvalues))
        
        # Check for instability (negative eigenvalues)
        negative_eigenvalues = eigenvalues[eigenvalues < 0]
        num_negative = len(negative_eigenvalues)
        
        # Check for zero eigenvalue (should be exactly 1 for connected graph)
        zero_eigenvalues = eigenvalues[np.abs(eigenvalues) < 1e-6]
        num_zero = len(zero_eigenvalues)
        
        # Assert finite
        assert np.isfinite(spectral_radius), f"Non-finite spectral radius: {spectral_radius}"
        
        results = {
            'min_eigenvalue': min_eigenvalue,
            'max_eigenvalue': max_eigenvalue,
            'spectral_radius': spectral_radius,
            'num_negative_eigenvalues': num_negative,
            'num_zero_eigenvalues': num_zero,
            'is_stable': num_negative == 0,
            'eigenvalues': eigenvalues_sorted
        }
        
        # Log if unstable
        if num_negative > 0:
            logger.warning(f"⚠️ Diffusion operator unstable for {resource_type}/{phase}: "
                         f"{num_negative} negative eigenvalues, "
                         f"min={min_eigenvalue:.6f}")
        
        return results
    
    def compute_phase_flux(self, resource_type=None, phase_type=None):
        """
        Spectral-compatible phase flux accessor.
        Returns signed flux field for operator analysis.
        
        Computes flux by building a field array from node_resources and applying
        centered finite-difference divergence.
        """
        # Determine which resources and phases to process
        resource_types = [resource_type] if resource_type else ['mccc', 'fuel', 'gas']
        phases = [phase_type] if phase_type else ['potential', 'active']
        
        # Get sorted node IDs for consistent field layout
        sorted_nodes = sorted(self.nodes)
        num_nodes = len(sorted_nodes)
        
        if num_nodes == 0:
            return np.array([])
        
        # Initialize flux accumulator
        flux = np.zeros(num_nodes)
        
        for rt in resource_types:
            for phase in phases:
                # Build field array for this resource/phase
                field = np.zeros(num_nodes)
                for i, node_id in enumerate(sorted_nodes):
                    field[i] = self.node_resources[node_id][rt][phase]
                
                # Compute 1D finite-difference divergence (since nodes are not spatially arranged)
                # Use neighbor-based flux instead of spatial roll
                node_flux = np.zeros(num_nodes)
                
                for i, node_id in enumerate(sorted_nodes):
                    if node_id in self.adjacency:
                        # Sum flux from all neighbors
                        for neighbor_id in self.adjacency[node_id]:
                            neighbor_idx = sorted_nodes.index(neighbor_id)
                            # Flux = difference between node and neighbor
                            node_flux[i] += (field[i] - field[neighbor_idx])
                
                # Normalize by degree
                for i, node_id in enumerate(sorted_nodes):
                    degree = len(self.adjacency.get(node_id, []))
                    if degree > 0:
                        node_flux[i] /= degree
                
                flux += node_flux
        
        return flux

    def get_topology_summary(self) -> Dict[str, Any]:
        """Get summary of field topology with entropy and inequality metrics."""
        # Compute statistics for each resource/phase combination
        resource_types = ['mccc', 'fuel', 'gas']
        phases = ['potential', 'active', 'settled']
        
        summary = {
            'engine_id': self.engine_id,
            'num_nodes': len(self.nodes),
            'num_edges': len(self.edges) // 2,  # Undirected
            'resources': {}
        }
        
        for resource_type in resource_types:
            summary['resources'][resource_type] = {}
            for phase in phases:
                dirichlet_energy = self.compute_dirichlet_energy(resource_type, phase)
                attractors = self.identify_attractor_centers(resource_type, phase)
                sinks = self.identify_sink_regions(resource_type, phase)
                
                # Compute spectral radius for potential/active phases
                spectral_radius = 0.0
                if phase in ['potential', 'active']:
                    try:
                        spectral_radius = self.compute_spectral_radius(resource_type, phase, dt=0.1)
                    except Exception as e:
                        logger.warning(f"Could not compute spectral radius: {e}")
                
                # Compute entropy and Gini coefficient
                entropy = self.compute_field_entropy(resource_type, phase)
                gini = self.compute_gini_coefficient(resource_type, phase)
                
                summary['resources'][resource_type][phase] = {
                    'dirichlet_energy': dirichlet_energy.total_energy,
                    'energy_density': dirichlet_energy.get_energy_density(
                        len(self.edges) // 2
                    ),
                    'is_high_tension': dirichlet_energy.is_high_tension(),
                    'is_stable': dirichlet_energy.is_stable(),
                    'num_attractors': len(attractors),
                    'num_sinks': len(sinks),
                    'diffusion_coefficient': self.diffusion_coefficients[resource_type],
                    'phase_diffusion': self.phase_diffusion[phase],
                    'spectral_radius': spectral_radius,
                    'entropy': entropy,
                    'gini_coefficient': gini
                }
        
        return summary


# Global field topology engine
_thermodynamic_field_topology = None


def get_thermodynamic_field_topology(engine_id: str = "thermodynamic_field_topology") -> ThermodynamicFieldTopology:
    """Get global thermodynamic field topology engine."""
    global _thermodynamic_field_topology
    if _thermodynamic_field_topology is None:
        _thermodynamic_field_topology = ThermodynamicFieldTopology(engine_id)
    return _thermodynamic_field_topology


def build_user_topology_from_interactions(user_interactions: List[Dict[str, Any]]) -> ThermodynamicFieldTopology:
    """
    Build user topology from interaction data.
    
    Args:
        user_interactions: List of interaction records with user_id, target_id, strength
    
    Returns:
        Configured field topology engine
    """
    topology = get_thermodynamic_field_topology()
    
    for interaction in user_interactions:
        source_id = interaction.get('user_id')
        target_id = interaction.get('target_id')
        strength = interaction.get('strength', 0.5)
        
        if source_id and target_id:
            topology.add_edge(source_id, target_id, strength, 'user_user')
    
    logger.info(f"🌐 Built topology from {len(user_interactions)} interactions")
    
    return topology


def compute_field_diffusion(resource_type: str, phase: str, dt: float = 0.1) -> Dict[int, float]:
    """Compute diffusion step for all nodes."""
    topology = get_thermodynamic_field_topology()
    return topology.apply_diffusion_dynamics(resource_type, phase, dt)


def get_topology_attractors(resource_type: str, phase: str) -> List[int]:
    """Get attractor centers for a resource/phase."""
    topology = get_thermodynamic_field_topology()
    return topology.identify_attractor_centers(resource_type, phase)


def get_topology_summary() -> Dict[str, Any]:
    """Get topology summary."""
    topology = get_thermodynamic_field_topology()
    return topology.get_topology_summary()
