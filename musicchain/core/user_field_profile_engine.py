"""
User Field Profile Engine

Compute Ψ/H/R/T/C live, emergent roles, temporal influence geometry.

This implements the hidden state layer that transforms from simple skill ranking
to multi-dimensional influence vectors measuring how users sculpt the future topology
of the system.

Core transformation:
- From: skill = rank (single axis, global comparability)
- To: Skill(u) = F(Ψ, H, R, T, C) (multi-dimensional influence geometry)

Hidden State Layer:
🟣 Ψ(u) Trajectory Coherence: stability of user's path through semantic space
🟡 H(u) Exploration Entropy: diversity of traversal (explorer vs stabilizer)
🔵 R(u) Field Resonance: alignment with existing attractors
🟠 T(u) Temporal Persistence: memory depth of user impact
🔴 C(u) Structural Contribution: creation of new stable basins

Emergent Archetypes:
🧲 Attractor Builders: high C, high T, medium R → create genre clusters
🌊 Explorers: high H, medium Ψ, low R → discover new regions
🧱 Stabilizers: low H, high R, high T → maintain coherence
⚡ Perturbers: low Ψ, high H spikes, low persistence → inject novelty noise
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import hashlib
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TrajectoryCoherence:
    """
    Trajectory Coherence Ψ(u) - stability of user's path through semantic space.
    
    Measures whether user forms meaningful semantic paths or jumps randomly.
    """
    
    user_id: str
    coherence_score: float = 0.0
    path_stability: float = 0.0
    semantic_consistency: float = 0.0
    temporal_regularity: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def compute_overall_coherence(self) -> float:
        """Compute overall trajectory coherence."""
        # Weighted combination of coherence components
        return (0.4 * self.path_stability + 
                0.3 * self.semantic_consistency + 
                0.3 * self.temporal_regularity)
    
    def is_structurally_meaningful(self) -> bool:
        """Check if user shows structural meaning vs random jumping."""
        return self.compute_overall_coherence() > 0.6
    
    def __str__(self) -> str:
        return f"TrajectoryCoherence({self.user_id}:{self.compute_overall_coherence():.2f})"


@dataclass(frozen=True, slots=True)
class ExplorationEntropy:
    """
    Exploration Entropy H(u) - diversity of traversal patterns.
    
    High H = explorer (novelty generator)
    Low H = stabilizer (attractor reinforcement)
    """
    
    user_id: str
    entropy_score: float = 0.0
    track_diversity: float = 0.0
    genre_spread: float = 0.0
    temporal_variance: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def compute_overall_entropy(self) -> float:
        """Compute overall exploration entropy."""
        return (0.4 * self.track_diversity + 
                0.3 * self.genre_spread + 
                0.3 * self.temporal_variance)
    
    def is_explorer(self) -> bool:
        """Check if user is explorer vs stabilizer."""
        return self.compute_overall_entropy() > 0.7
    
    def is_stabilizer(self) -> bool:
        """Check if user is stabilizer vs explorer."""
        return self.compute_overall_entropy() < 0.3
    
    def __str__(self) -> str:
        return f"ExplorationEntropy({self.user_id}:{self.compute_overall_entropy():.2f})"


@dataclass(frozen=True, slots=True)
class FieldResonance:
    """
    Field Resonance R(u) - alignment with existing attractors.
    
    Measures whether user reinforces trends or distorts them.
    """
    
    user_id: str
    resonance_score: float = 0.0
    attractor_alignment: float = 0.0
    trend_contribution: float = 0.0
    coherence_amplification: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def compute_overall_resonance(self) -> float:
        """Compute overall field resonance."""
        return (0.4 * self.attractor_alignment + 
                0.3 * self.trend_contribution + 
                0.3 * self.coherence_amplification)
    
    def reinforces_trends(self) -> bool:
        """Check if user reinforces existing trends."""
        return self.compute_overall_resonance() > 0.6
    
    def distorts_trends(self) -> bool:
        """Check if user distorts existing trends."""
        return self.compute_overall_resonance() < 0.4
    
    def __str__(self) -> str:
        return f"FieldResonance({self.user_id}:{self.compute_overall_resonance():.2f})"


@dataclass(frozen=True, slots=True)
class TemporalPersistence:
    """
    Temporal Persistence T(u) - memory depth of user impact.
    
    Diamond users = long-lived deformation traces
    New users = short-lived perturbations
    """
    
    user_id: str
    persistence_score: float = 0.0
    influence_decay_rate: float = 0.1  # Lower = longer persistence
    impact_duration: float = 3600.0  # Seconds
    memory_depth: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def compute_overall_persistence(self) -> float:
        """Compute overall temporal persistence."""
        # Inverse relationship between decay rate and persistence
        decay_factor = 1.0 / (1.0 + self.influence_decay_rate)
        return (0.5 * decay_factor + 
                0.3 * (self.impact_duration / 7200.0) +  # Normalize to 12 hours
                0.2 * self.memory_depth)
    
    def has_long_lived_impact(self) -> bool:
        """Check if user has long-lived vs short-lived impact."""
        return self.compute_overall_persistence() > 0.7
    
    def __str__(self) -> str:
        return f"TemporalPersistence({self.user_id}:{self.compute_overall_persistence():.2f})"


@dataclass(frozen=True, slots=True)
class StructuralContribution:
    """
    Structural Contribution C(u) - creation of new stable basins.
    
    Closest thing to "true skill": do they create new attractors?
    """
    
    user_id: str
    contribution_score: float = 0.0
    basin_creation_rate: float = 0.0
    attractor_formation: float = 0.0
    novelty_generation: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def compute_overall_contribution(self) -> float:
        """Compute overall structural contribution."""
        return (0.4 * self.basin_creation_rate + 
                0.3 * self.attractor_formation + 
                0.3 * self.novelty_generation)
    
    def creates_new_structure(self) -> bool:
        """Check if user creates new stable basins."""
        return self.compute_overall_contribution() > 0.6
    
    def __str__(self) -> str:
        return f"StructuralContribution({self.user_id}:{self.compute_overall_contribution():.2f})"


@dataclass(frozen=True, slots=True)
class UserFieldProfile:
    """
    User field profile - multi-dimensional influence vector.
    
    Skill(u) = F(Ψ, H, R, T, C) - role signature in field space
    """
    
    user_id: str
    trajectory_coherence: TrajectoryCoherence
    exploration_entropy: ExplorationEntropy
    field_resonance: FieldResonance
    temporal_persistence: TemporalPersistence
    structural_contribution: StructuralContribution
    emergent_role: str = "unknown"
    role_confidence: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def get_influence_vector(self) -> Tuple[float, float, float, float, float]:
        """Get 5-dimensional influence vector."""
        return (
            self.trajectory_coherence.compute_overall_coherence(),
            self.exploration_entropy.compute_overall_entropy(),
            self.field_resonance.compute_overall_resonance(),
            self.temporal_persistence.compute_overall_persistence(),
            self.structural_contribution.compute_overall_contribution()
        )
    
    def compute_skill_signature(self) -> str:
        """Compute skill signature (role signature in field space)."""
        vector = self.get_influence_vector()
        # Create hash from influence vector
        vector_str = ",".join(map(str, vector))
        return hashlib.sha256(vector_str.encode()).hexdigest()[:16]
    
    def __str__(self) -> str:
        return f"UserFieldProfile({self.user_id}:{self.emergent_role})"


class UserFieldProfileEngine:
    """
    User field profile engine - temporal influence geometry.
    
    Computes Ψ/H/R/T/C live and creates emergent roles.
    """
    
    def __init__(self, engine_id: str = "user_field_profile_engine"):
        """
        Initialize user field profile engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.user_profiles: Dict[str, UserFieldProfile] = {}  # user_id -> profile
        self.role_definitions = {
            'attractor_builder': {
                'description': 'Creates genre clusters',
                'pattern': {'high_C': True, 'high_T': True, 'medium_R': True}
            },
            'explorer': {
                'description': 'Discovers new regions',
                'pattern': {'high_H': True, 'medium_Ψ': True, 'low_R': True}
            },
            'stabilizer': {
                'description': 'Maintains coherence',
                'pattern': {'low_H': True, 'high_R': True, 'high_T': True}
            },
            'perturber': {
                'description': 'Injects novelty noise',
                'pattern': {'low_Ψ': True, 'high_H_spikes': True, 'low_persistence': True}
            }
        }
        
        logger.info(f"🧠 User Field Profile Engine initialized: {engine_id}")
    
    def compute_trajectory_coherence(self, user_id: str, 
                                   user_interactions: List[Dict[str, Any]]) -> TrajectoryCoherence:
        """
        Compute trajectory coherence Ψ(u) for user.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            
        Returns:
            Trajectory coherence metrics
        """
        if len(user_interactions) < 2:
            return TrajectoryCoherence(user_id)
        
        # Path stability: consistency of transitions
        path_stability = self._compute_path_stability(user_interactions)
        
        # Semantic consistency: similarity of track contexts
        semantic_consistency = self._compute_semantic_consistency(user_interactions)
        
        # Temporal regularity: consistency of timing patterns
        temporal_regularity = self._compute_temporal_regularity(user_interactions)
        
        coherence = TrajectoryCoherence(
            user_id=user_id,
            path_stability=path_stability,
            semantic_consistency=semantic_consistency,
            temporal_regularity=temporal_regularity
        )
        
        return coherence
    
    def _compute_path_stability(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute path stability from interaction patterns."""
        if len(interactions) < 3:
            return 0.5  # Default for insufficient data
        
        # Analyze transition patterns
        transitions = []
        for i in range(1, len(interactions)):
            prev_track = interactions[i-1].get('track_id')
            curr_track = interactions[i].get('track_id')
            if prev_track and curr_track:
                transitions.append((prev_track, curr_track))
        
        if not transitions:
            return 0.5
        
        # Count repeated transitions (stability indicator)
        transition_counts = {}
        for transition in transitions:
            transition_counts[transition] = transition_counts.get(transition, 0) + 1
        
        # Stability based on repetition rate
        total_transitions = len(transitions)
        repeated_transitions = sum(1 for count in transition_counts.values() if count > 1)
        
        stability = repeated_transitions / total_transitions if total_transitions > 0 else 0.5
        return min(1.0, stability * 2)  # Scale to [0,1]
    
    def _compute_semantic_consistency(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute semantic consistency of track contexts."""
        # Simplified semantic consistency based on track diversity
        unique_tracks = set()
        for interaction in interactions:
            track_id = interaction.get('track_id')
            if track_id:
                unique_tracks.add(track_id)
        
        total_interactions = len(interactions)
        unique_ratio = len(unique_tracks) / total_interactions if total_interactions > 0 else 1.0
        
        # Consistency is inverse of diversity (for this metric)
        consistency = 1.0 - unique_ratio
        return max(0.0, consistency)
    
    def _compute_temporal_regularity(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute temporal regularity of interaction patterns."""
        if len(interactions) < 3:
            return 0.5
        
        # Extract timestamps
        timestamps = []
        for interaction in interactions:
            timestamp = interaction.get('timestamp')
            if timestamp:
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                timestamps.append(timestamp)
        
        if len(timestamps) < 3:
            return 0.5
        
        # Compute time intervals
        intervals = []
        for i in range(1, len(timestamps)):
            interval = (timestamps[i] - timestamps[i-1]).total_seconds()
            intervals.append(interval)
        
        if not intervals:
            return 0.5
        
        # Regularity based on variance of intervals
        mean_interval = sum(intervals) / len(intervals)
        variance = sum((interval - mean_interval) ** 2 for interval in intervals) / len(intervals)
        
        # Lower variance = higher regularity
        regularity = 1.0 / (1.0 + variance / 3600)  # Normalize by hour
        return min(1.0, regularity)
    
    def compute_exploration_entropy(self, user_id: str,
                                  user_interactions: List[Dict[str, Any]]) -> ExplorationEntropy:
        """
        Compute exploration entropy H(u) for user.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            
        Returns:
            Exploration entropy metrics
        """
        if not user_interactions:
            return ExplorationEntropy(user_id)
        
        # Track diversity
        track_diversity = self._compute_track_diversity(user_interactions)
        
        # Genre spread (simplified)
        genre_spread = self._compute_genre_spread(user_interactions)
        
        # Temporal variance
        temporal_variance = self._compute_temporal_variance(user_interactions)
        
        entropy = ExplorationEntropy(
            user_id=user_id,
            track_diversity=track_diversity,
            genre_spread=genre_spread,
            temporal_variance=temporal_variance
        )
        
        return entropy
    
    def _compute_track_diversity(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute track diversity from interactions."""
        unique_tracks = set()
        for interaction in interactions:
            track_id = interaction.get('track_id')
            if track_id:
                unique_tracks.add(track_id)
        
        total_interactions = len(interactions)
        diversity = len(unique_tracks) / total_interactions if total_interactions > 0 else 0.0
        return min(1.0, diversity)
    
    def _compute_genre_spread(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute genre spread (simplified)."""
        # Simplified genre spread based on track diversity
        return self._compute_track_diversity(interactions)
    
    def _compute_temporal_variance(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute temporal variance of interactions."""
        if len(interactions) < 2:
            return 0.0
        
        # Extract timestamps
        timestamps = []
        for interaction in interactions:
            timestamp = interaction.get('timestamp')
            if timestamp:
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                timestamps.append(timestamp)
        
        if len(timestamps) < 2:
            return 0.0
        
        # Compute time span
        time_span = (max(timestamps) - min(timestamps)).total_seconds()
        
        # Normalize to [0,1] based on 24-hour window
        variance = min(1.0, time_span / (24 * 3600))
        return variance
    
    def compute_field_resonance(self, user_id: str,
                              user_interactions: List[Dict[str, Any]],
                              global_attractors: Dict[str, float] = None) -> FieldResonance:
        """
        Compute field resonance R(u) for user.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            global_attractors: Global attractor strengths
            
        Returns:
            Field resonance metrics
        """
        if not user_interactions:
            return FieldResonance(user_id)
        
        # Attractor alignment
        attractor_alignment = self._compute_attractor_alignment(user_interactions, global_attractors)
        
        # Trend contribution
        trend_contribution = self._compute_trend_contribution(user_interactions)
        
        # Coherence amplification
        coherence_amplification = self._compute_coherence_amplification(user_interactions)
        
        resonance = FieldResonance(
            user_id=user_id,
            attractor_alignment=attractor_alignment,
            trend_contribution=trend_contribution,
            coherence_amplification=coherence_amplification
        )
        
        return resonance
    
    def _compute_attractor_alignment(self, interactions: List[Dict[str, Any]],
                                   global_attractors: Dict[str, float] = None) -> float:
        """Compute alignment with existing attractors."""
        if not global_attractors:
            return 0.5  # Default when no attractor data
        
        # Count interactions with attractor tracks
        attractor_interactions = 0
        total_interactions = 0
        
        for interaction in interactions:
            track_id = interaction.get('track_id')
            if track_id:
                total_interactions += 1
                if track_id in global_attractors:
                    attractor_interactions += 1
        
        alignment = attractor_interactions / total_interactions if total_interactions > 0 else 0.5
        return alignment
    
    def _compute_trend_contribution(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute trend contribution from interactions."""
        # Simplified trend contribution based on interaction frequency
        if len(interactions) < 2:
            return 0.5
        
        # High frequency interactions contribute more to trends
        return min(1.0, len(interactions) / 50.0)  # Normalize to 50 interactions
    
    def _compute_coherence_amplification(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute coherence amplification from interactions."""
        # Simplified coherence amplification based on transition stability
        return self._compute_path_stability(interactions)
    
    def compute_temporal_persistence(self, user_id: str,
                                   user_interactions: List[Dict[str, Any]]) -> TemporalPersistence:
        """
        Compute temporal persistence T(u) for user.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            
        Returns:
            Temporal persistence metrics
        """
        if not user_interactions:
            return TemporalPersistence(user_id)
        
        # Influence decay rate (inverse of persistence)
        decay_rate = self._compute_decay_rate(user_interactions)
        
        # Impact duration
        impact_duration = self._compute_impact_duration(user_interactions)
        
        # Memory depth
        memory_depth = self._compute_memory_depth(user_interactions)
        
        persistence = TemporalPersistence(
            user_id=user_id,
            influence_decay_rate=decay_rate,
            impact_duration=impact_duration,
            memory_depth=memory_depth
        )
        
        return persistence
    
    def _compute_decay_rate(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute influence decay rate."""
        # Simplified decay rate based on interaction consistency
        consistency = self._compute_path_stability(interactions)
        # Higher consistency = lower decay rate
        return 0.1 + 0.4 * (1.0 - consistency)
    
    def _compute_impact_duration(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute impact duration in seconds."""
        if len(interactions) < 2:
            return 3600.0  # Default 1 hour
        
        # Extract timestamps
        timestamps = []
        for interaction in interactions:
            timestamp = interaction.get('timestamp')
            if timestamp:
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                timestamps.append(timestamp)
        
        if len(timestamps) < 2:
            return 3600.0
        
        # Duration based on time span of interactions
        time_span = (max(timestamps) - min(timestamps)).total_seconds()
        return max(3600.0, time_span)  # Minimum 1 hour
    
    def _compute_memory_depth(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute memory depth of user impact."""
        # Simplified memory depth based on interaction diversity
        diversity = self._compute_track_diversity(interactions)
        # Higher diversity = deeper memory
        return min(1.0, diversity * 1.5)
    
    def compute_structural_contribution(self, user_id: str,
                                     user_interactions: List[Dict[str, Any]],
                                     system_attractors: Dict[str, float] = None) -> StructuralContribution:
        """
        Compute structural contribution C(u) for user.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            system_attractors: Current system attractors
            
        Returns:
            Structural contribution metrics
        """
        if not user_interactions:
            return StructuralContribution(user_id)
        
        # Basin creation rate
        basin_creation_rate = self._compute_basin_creation_rate(user_interactions, system_attractors)
        
        # Attractor formation
        attractor_formation = self._compute_attractor_formation(user_interactions)
        
        # Novelty generation
        novelty_generation = self._compute_novelty_generation(user_interactions)
        
        contribution = StructuralContribution(
            user_id=user_id,
            basin_creation_rate=basin_creation_rate,
            attractor_formation=attractor_formation,
            novelty_generation=novelty_generation
        )
        
        return contribution
    
    def _compute_basin_creation_rate(self, interactions: List[Dict[str, Any]],
                                  system_attractors: Dict[str, float] = None) -> float:
        """Compute basin creation rate."""
        # Simplified basin creation based on unique track introduction
        unique_tracks = set()
        for interaction in interactions:
            track_id = interaction.get('track_id')
            if track_id:
                unique_tracks.add(track_id)
        
        # Rate based on unique tracks per interaction
        creation_rate = len(unique_tracks) / len(interactions) if interactions else 0.0
        return min(1.0, creation_rate * 2)
    
    def _compute_attractor_formation(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute attractor formation potential."""
        # Simplified attractor formation based on interaction consistency
        return self._compute_path_stability(interactions)
    
    def _compute_novelty_generation(self, interactions: List[Dict[str, Any]]) -> float:
        """Compute novelty generation."""
        # Simplified novelty generation based on exploration entropy
        entropy = self.compute_exploration_entropy("temp", interactions)
        return entropy.compute_overall_entropy()
    
    def classify_emergent_role(self, profile: UserFieldProfile) -> Tuple[str, float]:
        """
        Classify emergent role based on field profile.
        
        Args:
            profile: User field profile
            
        Returns:
            Tuple of (role, confidence)
        """
        vector = profile.get_influence_vector()
        psi, h, r, t, c = vector
        
        role_scores = {}
        
        # Attractor Builder: high C, high T, medium R
        if c > 0.6 and t > 0.6 and 0.4 < r < 0.8:
            role_scores['attractor_builder'] = (c + t) / 2
        
        # Explorer: high H, medium Ψ, low R
        if h > 0.7 and 0.4 < psi < 0.8 and r < 0.4:
            role_scores['explorer'] = h
        
        # Stabilizer: low H, high R, high T
        if h < 0.3 and r > 0.6 and t > 0.6:
            role_scores['stabilizer'] = (r + t) / 2
        
        # Perturber: low Ψ, high H spikes, low persistence
        if psi < 0.4 and h > 0.7 and t < 0.4:
            role_scores['perturber'] = h
        
        # Select best matching role
        if role_scores:
            best_role = max(role_scores.items(), key=lambda x: x[1])
            return best_role[0], best_role[1]
        
        return 'unknown', 0.0
    
    def create_user_profile(self, user_id: str, user_interactions: List[Dict[str, Any]],
                          global_attractors: Dict[str, float] = None) -> UserFieldProfile:
        """
        Create comprehensive user field profile.
        
        Args:
            user_id: User identifier
            user_interactions: List of user interactions
            global_attractors: Global attractor data
            
        Returns:
            User field profile
        """
        # Compute all hidden state components
        trajectory_coherence = self.compute_trajectory_coherence(user_id, user_interactions)
        exploration_entropy = self.compute_exploration_entropy(user_id, user_interactions)
        field_resonance = self.compute_field_resonance(user_id, user_interactions, global_attractors)
        temporal_persistence = self.compute_temporal_persistence(user_id, user_interactions)
        structural_contribution = self.compute_structural_contribution(user_id, user_interactions, global_attractors)
        
        # Create profile
        profile = UserFieldProfile(
            user_id=user_id,
            trajectory_coherence=trajectory_coherence,
            exploration_entropy=exploration_entropy,
            field_resonance=field_resonance,
            temporal_persistence=temporal_persistence,
            structural_contribution=structural_contribution
        )
        
        # Classify emergent role
        role, confidence = self.classify_emergent_role(profile)
        profile.emergent_role = role
        profile.role_confidence = confidence
        
        # Store profile
        self.user_profiles[user_id] = profile
        
        return profile
    
    def get_user_profile(self, user_id: str) -> Optional[UserFieldProfile]:
        """Get user field profile."""
        return self.user_profiles.get(user_id)
    
    def get_role_distribution(self) -> Dict[str, int]:
        """Get distribution of emergent roles."""
        role_counts = {}
        for profile in self.user_profiles.values():
            role = profile.emergent_role
            role_counts[role] = role_counts.get(role, 0) + 1
        return role_counts
    
    def get_engine_statistics(self) -> Dict[str, Any]:
        """Get engine statistics."""
        return {
            'engine_id': self.engine_id,
            'total_profiles': len(self.user_profiles),
            'role_distribution': self.get_role_distribution(),
            'average_coherence': (
                sum(p.trajectory_coherence.compute_overall_coherence() for p in self.user_profiles.values()) /
                len(self.user_profiles) if self.user_profiles else 0.0
            ),
            'average_entropy': (
                sum(p.exploration_entropy.compute_overall_entropy() for p in self.user_profiles.values()) /
                len(self.user_profiles) if self.user_profiles else 0.0
            )
        }


# Global user field profile engine
_user_field_profile_engine = None


def get_user_field_profile_engine(engine_id: str = "user_field_profile_engine") -> UserFieldProfileEngine:
    """Get global user field profile engine."""
    global _user_field_profile_engine
    if _user_field_profile_engine is None:
        _user_field_profile_engine = UserFieldProfileEngine(engine_id)
    return _user_field_profile_engine


def create_user_field_profile(user_id: str, user_interactions: List[Dict[str, Any]],
                            global_attractors: Dict[str, float] = None) -> UserFieldProfile:
    """Create user field profile using global engine."""
    engine = get_user_field_profile_engine()
    return engine.create_user_profile(user_id, user_interactions, global_attractors)


def get_user_influence_vector(user_id: str) -> Optional[Tuple[float, float, float, float, float]]:
    """Get user influence vector using global engine."""
    engine = get_user_field_profile_engine()
    profile = engine.get_user_profile(user_id)
    return profile.get_influence_vector() if profile else None
