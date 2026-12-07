"""
Membership Coupling Engine

Create μ(u) field coupling strength, role emergence, influence decay.

This transforms membership from discrete reward scaling to field coupling
in the core equation: ∂tΦ = -∇E(Φ) + Σ[μ(u) · I(u,T,t)] + ξ(t)

Membership becomes field coupling strength (physics parameter) rather than
reward scaling (economic parameter).

Key transformation:
- From: tier → multiplier → reward scaling
- To: μ(u) = coupling strength → field deformation capability

Each user affects the interaction field with different geometric operators:
(A) Field Penetration Depth: P(u) = how far user can deform Φ
(B) Coherence Injection Strength: C(u) = how much structure is stabilized
(C) Noise Filtering Power: N(u) = how much entropy they suppress
(D) Temporal Persistence: T(u) = how long interactions persist in Φ
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import hashlib
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class MembershipTensor:
    """
    Membership coupling tensor μ(u) - NOT scalar reward multiplier.
    
    μ(u) = membership coupling strength (physics parameter)
    Defines how user deforms interaction field geometry.
    """
    
    user_id: str
    membership_tier: str  # 'bronze', 'gold', 'diamond', 'emergent'
    
    # Geometric coupling parameters
    field_penetration_depth: float = 1.0  # P(u): how far user can deform Φ
    coherence_injection_strength: float = 1.0  # C(u): structure stabilization
    noise_filtering_power: float = 1.0  # N(u): entropy suppression
    temporal_persistence: float = 1.0  # T(u): interaction persistence
    
    # Tensor components (for future multi-dimensional coupling)
    tensor_components: Dict[str, float] = field(default_factory=dict)
    tensor_hash: str = ""
    
    def __post_init__(self):
        if not self.tensor_hash:
            # Compute tensor hash from all components
            components_str = f"{self.user_id}:{self.membership_tier}:"
            components_str += f"{self.field_penetration_depth}:{self.coherence_injection_strength}:"
            components_str += f"{self.noise_filtering_power}:{self.temporal_persistence}"
            
            object.__setattr__(self, 'tensor_hash', hashlib.sha256(components_str.encode()).hexdigest())
    
    def compute_coupling_strength(self) -> float:
        """
        Compute overall coupling strength μ(u).
        
        Returns:
            Combined coupling strength
        """
        # Weighted combination of geometric operators
        penetration_weight = 0.3
        coherence_weight = 0.3
        noise_weight = 0.2
        temporal_weight = 0.2
        
        coupling = (
            penetration_weight * self.field_penetration_depth +
            coherence_weight * self.coherence_injection_strength +
            noise_weight * self.noise_filtering_power +
            temporal_weight * self.temporal_persistence
        )
        
        return coupling
    
    def get_influence_radius(self) -> float:
        """
        Get influence radius based on field penetration depth.
        
        Returns:
            Influence radius in semantic space
        """
        return self.field_penetration_depth * 2.0  # Scale penetration to radius
    
    def get_decay_rate(self) -> float:
        """
        Get decay rate based on temporal persistence.
        
        Returns:
            Decay rate (higher = faster decay)
        """
        return 1.0 / (1.0 + self.temporal_persistence)
    
    def __str__(self) -> str:
        return f"MembershipTensor({self.user_id}:{self.membership_tier}:{self.compute_coupling_strength():.2f})"


@dataclass(frozen=True, slots=True)
class InteractionImpulse:
    """
    Interaction impulse I(u, T, t) in field equation.
    
    I(u, T, t) = interaction impulse from user u on track T at time t
    """
    
    impulse_id: str
    user_id: str
    track_id: str
    timestamp: datetime
    impulse_magnitude: float = 1.0
    impulse_direction: Tuple[float, ...] = (0.0, 0.0)  # Direction in semantic space
    context_data: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        return f"InteractionImpulse({self.user_id}→{self.track_id}:{self.impulse_magnitude:.2f})"


@dataclass(frozen=True, slots=True)
class FieldDeformation:
    """
    Field deformation caused by coupled interaction.
    
    Result of μ(u) · I(u, T, t) in field equation.
    """
    
    deformation_id: str
    user_id: str
    track_id: str
    timestamp: datetime
    deformation_magnitude: float
    deformation_gradient: Tuple[float, ...] = (0.0, 0.0)
    affected_region: float = 1.0  # Size of affected region
    persistence_duration: float = 1.0  # How long deformation persists
    
    def __str__(self) -> str:
        return f"FieldDeformation({self.user_id}:{self.deformation_magnitude:.3f})"


class MembershipCouplingEngine:
    """
    Membership coupling engine - governance physics layer.
    
    Implements μ(u) field coupling strength and transforms membership
    from reward scaling to field deformation capability.
    """
    
    def __init__(self, engine_id: str = "membership_coupling_engine"):
        """
        Initialize membership coupling engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.membership_tensors: Dict[str, MembershipTensor] = {}  # user_id -> tensor
        self.interaction_impulses: Dict[str, InteractionImpulse] = {}  # impulse_id -> impulse
        self.field_deformations: Dict[str, FieldDeformation] = {}  # deformation_id -> deformation
        
        # Tier configuration (geometric parameters)
        self.tier_config = {
            'bronze': {
                'field_penetration_depth': 0.5,    # Local micro-fluctuations
                'coherence_injection_strength': 0.3,  # Low structure stabilization
                'noise_filtering_power': 0.2,     # Minimal entropy suppression
                'temporal_persistence': 0.4        # Fast decay
            },
            'gold': {
                'field_penetration_depth': 1.0,    # Medium-range influence
                'coherence_injection_strength': 0.6,  # Moderate structure stabilization
                'noise_filtering_power': 0.5,     # Moderate entropy suppression
                'temporal_persistence': 0.8        # Medium decay
            },
            'diamond': {
                'field_penetration_depth': 2.0,    # Global structure influence
                'coherence_injection_strength': 1.0,  # Strong structure stabilization
                'noise_filtering_power': 0.8,     # Strong entropy suppression
                'temporal_persistence': 1.5        # Slow decay
            },
            'emergent': {
                'field_penetration_depth': 1.5,    # Dynamic influence
                'coherence_injection_strength': 0.8,  # Adaptive stabilization
                'noise_filtering_power': 0.6,     # Adaptive filtering
                'temporal_persistence': 1.2        # Adaptive persistence
            }
        }
        
        # Role emergence tracking
        self.user_roles: Dict[str, str] = {}  # user_id -> role
        self.role_patterns: Dict[str, List[str]] = {}  # role -> list of user_ids
        
        logger.info(f"🔗 Membership Coupling Engine initialized: {engine_id}")
    
    def register_user_membership(self, user_id: str, membership_tier: str) -> MembershipTensor:
        """
        Register user membership with coupling tensor.
        
        Args:
            user_id: User identifier
            membership_tier: Membership tier
            
        Returns:
            Membership tensor for user
        """
        if membership_tier not in self.tier_config:
            membership_tier = 'bronze'  # Default tier
        
        config = self.tier_config[membership_tier]
        
        tensor = MembershipTensor(
            user_id=user_id,
            membership_tier=membership_tier,
            field_penetration_depth=config['field_penetration_depth'],
            coherence_injection_strength=config['coherence_injection_strength'],
            noise_filtering_power=config['noise_filtering_power'],
            temporal_persistence=config['temporal_persistence']
        )
        
        self.membership_tensors[user_id] = tensor
        
        # Update role classification
        self._update_user_role(user_id)
        
        logger.info(f"👤 Registered membership: {user_id} → {membership_tier} (μ={tensor.compute_coupling_strength():.2f})")
        return tensor
    
    def create_interaction_impulse(self, user_id: str, track_id: str, 
                                impulse_magnitude: float = 1.0,
                                context: Dict[str, Any] = None) -> InteractionImpulse:
        """
        Create interaction impulse for user.
        
        Args:
            user_id: User identifier
            track_id: Track identifier
            impulse_magnitude: Impulse magnitude
            context: Interaction context
            
        Returns:
            Interaction impulse
        """
        impulse_id = hashlib.sha256(
            f"{user_id}:{track_id}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        impulse = InteractionImpulse(
            impulse_id=impulse_id,
            user_id=user_id,
            track_id=track_id,
            timestamp=datetime.now(),
            impulse_magnitude=impulse_magnitude,
            context_data=context or {}
        )
        
        self.interaction_impulses[impulse_id] = impulse
        
        # Create field deformation from coupled interaction
        self._create_field_deformation(impulse)
        
        return impulse
    
    def _create_field_deformation(self, impulse: InteractionImpulse) -> None:
        """
        Create field deformation from coupled interaction.
        
        Implements μ(u) · I(u, T, t) in field equation.
        
        Args:
            impulse: Interaction impulse
        """
        user_tensor = self.membership_tensors.get(impulse.user_id)
        if not user_tensor:
            # Register default bronze membership if not exists
            user_tensor = self.register_user_membership(impulse.user_id, 'bronze')
        
        # Compute deformation magnitude: μ(u) · I(u, T, t)
        coupling_strength = user_tensor.compute_coupling_strength()
        deformation_magnitude = coupling_strength * impulse.impulse_magnitude
        
        # Compute deformation gradient (simplified)
        gradient_magnitude = user_tensor.field_penetration_depth * deformation_magnitude
        deformation_gradient = (gradient_magnitude, gradient_magnitude * 0.5)
        
        # Compute affected region size
        affected_region = user_tensor.get_influence_radius()
        
        # Compute persistence duration
        persistence_duration = user_tensor.temporal_persistence * 3600  # Convert to seconds
        
        deformation_id = hashlib.sha256(
            f"{impulse.impulse_id}:{deformation_magnitude}".encode()
        ).hexdigest()[:16]
        
        deformation = FieldDeformation(
            deformation_id=deformation_id,
            user_id=impulse.user_id,
            track_id=impulse.track_id,
            timestamp=impulse.timestamp,
            deformation_magnitude=deformation_magnitude,
            deformation_gradient=deformation_gradient,
            affected_region=affected_region,
            persistence_duration=persistence_duration
        )
        
        self.field_deformations[deformation_id] = deformation
    
    def _update_user_role(self, user_id: str) -> None:
        """
        Update user role based on interaction patterns.
        
        Args:
            user_id: User identifier
        """
        tensor = self.membership_tensors.get(user_id)
        if not tensor:
            return
        
        # Count user's recent deformations
        user_deformations = [
            d for d in self.field_deformations.values()
            if d.user_id == user_id
        ]
        
        # Analyze deformation patterns
        if len(user_deformations) < 5:
            role = 'explorer'  # New user
        else:
            # Compute deformation statistics
            total_magnitude = sum(d.deformation_magnitude for d in user_deformations)
            avg_magnitude = total_magnitude / len(user_deformations)
            
            # Classify role based on patterns
            if avg_magnitude > 1.5 and tensor.field_penetration_depth > 1.5:
                role = 'attractor_builder'  # High influence, global impact
            elif tensor.noise_filtering_power > 0.7:
                role = 'entropy_suppressor'  # Strong signal shaping
            elif tensor.coherence_injection_strength > 0.7:
                role = 'cluster_stabilizer'  # Structure reinforcement
            else:
                role = 'diversity_injector'  # Local exploration
        
        # Update role tracking
        old_role = self.user_roles.get(user_id)
        self.user_roles[user_id] = role
        
        # Update role patterns
        if old_role and old_role != role:
            self.role_patterns[old_role].remove(user_id)
        
        if role not in self.role_patterns:
            self.role_patterns[role] = []
        self.role_patterns[role].append(user_id)
    
    def compute_field_coupling_sum(self, track_id: str, time_window: timedelta = None) -> float:
        """
        Compute Σ[μ(u) · I(u, T, t)] for field equation.
        
        Args:
            track_id: Track identifier
            time_window: Time window for interactions
            
        Returns:
            Coupling sum for field evolution
        """
        if time_window is None:
            time_window = timedelta(hours=1)  # Default 1-hour window
        
        cutoff_time = datetime.now() - time_window
        
        # Filter deformations by track and time window
        relevant_deformations = [
            d for d in self.field_deformations.values()
            if d.track_id == track_id and d.timestamp >= cutoff_time
        ]
        
        # Sum coupling contributions
        coupling_sum = sum(d.deformation_magnitude for d in relevant_deformations)
        
        return coupling_sum
    
    def get_user_influence_profile(self, user_id: str) -> Dict[str, Any]:
        """
        Get comprehensive influence profile for user.
        
        Args:
            user_id: User identifier
            
        Returns:
            User influence profile
        """
        tensor = self.membership_tensors.get(user_id)
        if not tensor:
            return {'user_id': user_id, 'error': 'User not registered'}
        
        # Get user's deformations
        user_deformations = [
            d for d in self.field_deformations.values()
            if d.user_id == user_id
        ]
        
        # Compute influence statistics
        if user_deformations:
            total_influence = sum(d.deformation_magnitude for d in user_deformations)
            avg_influence = total_influence / len(user_deformations)
            max_influence = max(d.deformation_magnitude for d in user_deformations)
            
            # Compute affected tracks
            affected_tracks = set(d.track_id for d in user_deformations)
        else:
            total_influence = avg_influence = max_influence = 0.0
            affected_tracks = set()
        
        return {
            'user_id': user_id,
            'membership_tier': tensor.membership_tier,
            'coupling_strength': tensor.compute_coupling_strength(),
            'role': self.user_roles.get(user_id, 'unknown'),
            'geometric_operators': {
                'field_penetration_depth': tensor.field_penetration_depth,
                'coherence_injection_strength': tensor.coherence_injection_strength,
                'noise_filtering_power': tensor.noise_filtering_power,
                'temporal_persistence': tensor.temporal_persistence
            },
            'influence_statistics': {
                'total_deformations': len(user_deformations),
                'total_influence': total_influence,
                'average_influence': avg_influence,
                'max_influence': max_influence,
                'affected_tracks': len(affected_tracks)
            }
        }
    
    def get_role_distribution(self) -> Dict[str, Any]:
        """
        Get distribution of user roles.
        
        Returns:
            Role distribution statistics
        """
        role_counts = {}
        for role, users in self.role_patterns.items():
            role_counts[role] = len(users)
        
        total_users = len(self.user_roles)
        
        return {
            'total_users': total_users,
            'role_counts': role_counts,
            'role_percentages': {
                role: (count / total_users * 100) if total_users > 0 else 0.0
                for role, count in role_counts.items()
            }
        }
    
    def decay_field_deformations(self, decay_factor: float = 0.1) -> int:
        """
        Decay field deformations over time.
        
        Args:
            decay_factor: Decay factor (0.0 to 1.0)
            
        Returns:
            Number of deformations removed
        """
        current_time = datetime.now()
        removed_count = 0
        
        # Remove expired deformations
        expired_deformations = []
        for deform_id, deformation in self.field_deformations.items():
            age = (current_time - deformation.timestamp).total_seconds()
            
            if age > deformation.persistence_duration:
                expired_deformations.append(deform_id)
        
        for deform_id in expired_deformations:
            del self.field_deformations[deform_id]
            removed_count += 1
        
        # Apply decay to remaining deformations
        for deformation in self.field_deformations.values():
            deformation.deformation_magnitude *= (1.0 - decay_factor)
        
        # Update user roles after decay
        for user_id in self.user_roles:
            self._update_user_role(user_id)
        
        return removed_count
    
    def get_engine_statistics(self) -> Dict[str, Any]:
        """Get comprehensive engine statistics."""
        return {
            'engine_id': self.engine_id,
            'registered_users': len(self.membership_tensors),
            'total_impulses': len(self.interaction_impulses),
            'active_deformations': len(self.field_deformations),
            'membership_distribution': {
                tier: len([t for t in self.membership_tensors.values() if t.membership_tier == tier])
                for tier in self.tier_config.keys()
            },
            'role_distribution': self.get_role_distribution(),
            'average_coupling_strength': (
                sum(t.compute_coupling_strength() for t in self.membership_tensors.values()) /
                len(self.membership_tensors) if self.membership_tensors else 0.0
            )
        }


# Global membership coupling engine
_membership_coupling_engine = None


def get_membership_coupling_engine(engine_id: str = "membership_coupling_engine") -> MembershipCouplingEngine:
    """Get global membership coupling engine."""
    global _membership_coupling_engine
    if _membership_coupling_engine is None:
        _membership_coupling_engine = MembershipCouplingEngine(engine_id)
    return _membership_coupling_engine


def register_user_membership(user_id: str, membership_tier: str) -> MembershipTensor:
    """Register user membership using global engine."""
    engine = get_membership_coupling_engine()
    return engine.register_user_membership(user_id, membership_tier)


def create_coupled_interaction(user_id: str, track_id: str, impulse_magnitude: float = 1.0,
                             context: Dict[str, Any] = None) -> InteractionImpulse:
    """Create coupled interaction using global engine."""
    engine = get_membership_coupling_engine()
    return engine.create_interaction_impulse(user_id, track_id, impulse_magnitude, context)


def compute_field_coupling(track_id: str, time_window: timedelta = None) -> float:
    """Compute field coupling sum using global engine."""
    engine = get_membership_coupling_engine()
    return engine.compute_field_coupling_sum(track_id, time_window)
