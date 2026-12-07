"""
Observation Operator Layer

O(D) → ΔΦ mapping real events to field excitations.

This is the missing bridge that grounds the abstract field physics
to real MusicChaini3 data, transforming the system from
"physics simulator" to "reality-calibrated dynamical inference system".

Core transformation:
- From: Abstract field evolution with theoretical inputs
- To: Event-driven field excitation where reality becomes forcing function

Every real MusicChaini3 event becomes a field excitation:
play(track) → local density increase + coherence injection
skip(track) → repulsive energy gradient  
replay(track) → attractor reinforcement
like → stability reinforcement (S↑)
dislike → bifurcation pressure (B↑)
trade → cross-user coupling transfer
session → trajectory bundle in Φ

Formal operator:
ΔΦ(x,t) = Σ_{e∈D_t} O(e,x)

Where:
- D_t = events at timestep t
- O(e,x) = field effect of event e at position x
- Reality is no longer input, but a forcing function on field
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
class FieldExcitation:
    """
    Field excitation ΔΦ(x,t) from a single event.
    
    Represents the effect of one real MusicChaini3 event on the field.
    """
    
    event_id: str
    event_type: str  # play, skip, replay, like, dislike, trade, session
    position_hash: str
    excitation_vector: Tuple[float, float] = (0.0, 0.0)  # (density_change, coherence_change)
    excitation_magnitude: float = 0.0
    spatial_decay: float = 0.1  # How quickly excitation decays with distance
    temporal_decay: float = 0.05  # How quickly excitation decays over time
    
    def get_excitation_at_position(self, target_position: str, distance: float) -> Tuple[float, float]:
        """
        Get field excitation at target position.
        
        Args:
            target_position: Position to compute excitation for
            distance: Spatial distance from event position
            
        Returns:
            Excitation vector (density_change, coherence_change)
        """
        # Spatial decay: excitation decreases with distance
        spatial_factor = math.exp(-distance * self.spatial_decay)
        
        # Apply spatial decay to excitation
        density_change = self.excitation_vector[0] * spatial_factor
        coherence_change = self.excitation_vector[1] * spatial_factor
        
        return (density_change, coherence_change)
    
    def __str__(self) -> str:
        return f"FieldExcitation({self.event_type}:{self.excitation_magnitude:.3f})"


@dataclass(frozen=True, slots=True)
class EventToFieldMapping:
    """
    Mapping from event type to field excitation pattern.
    
    Defines how each real MusicChaini3 event affects the field.
    """
    
    event_type: str
    density_effect: float = 0.0
    coherence_effect: float = 0.0
    stability_effect: float = 0.0
    bifurcation_effect: float = 0.0
    spatial_radius: float = 1.0  # How far event spreads in space
    temporal_duration: float = 1.0  # How long event effect persists
    
    def compute_base_excitation(self, event_data: Dict[str, Any]) -> Tuple[float, float]:
        """
        Compute base field excitation for this event type.
        
        Args:
            event_data: Event data including user_id, track_id, etc.
            
        Returns:
            Base excitation vector (density_change, coherence_change)
        """
        # Base excitation from event type
        density_change = self.density_effect
        coherence_change = self.coherence_effect
        
        # Modulate by event intensity
        intensity = self._extract_event_intensity(event_data)
        
        return (density_change * intensity, coherence_change * intensity)
    
    def _extract_event_intensity(self, event_data: Dict[str, Any]) -> float:
        """Extract intensity factor from event data."""
        # Different event types have different intensity measures
        if self.event_type == "play":
            # Play intensity based on duration or user engagement
            return event_data.get('play_duration', 1.0) / 60.0  # Normalize by minute
        elif self.event_type == "skip":
            # Skip intensity is binary but can be weighted by skip position
            return event_data.get('skip_position', 0.5) / 10.0
        elif self.event_type == "like":
            # Like intensity is simple
            return 1.0
        elif self.event_type == "dislike":
            # Dislike might have stronger effect
            return 1.5
        elif self.event_type == "replay":
            # Replay intensity based on replay count
            return min(2.0, event_data.get('replay_count', 1))
        elif self.event_type == "trade":
            # Trade intensity based on amount
            return event_data.get('trade_amount', 1.0)
        else:
            return 1.0
    
    def __str__(self) -> str:
        return f"EventMapping({self.event_type}:ρ={self.density_effect:.2f},γ={self.coherence_effect:.2f})"


@dataclass(frozen=True, slots=True)
class ObservationOperator:
    """
    Observation operator O(D) that maps real events to field excitations.
    
    Core bridge between reality and abstract field physics.
    """
    
    operator_id: str
    event_mappings: Dict[str, EventToFieldMapping] = field(default_factory=dict)
    spatial_decay_function: str = "exponential"  # exponential, gaussian, power_law
    temporal_decay_function: str = "exponential"  # exponential, linear, step
    
    def __post_init__(self):
        """Initialize default event mappings."""
        if not self.event_mappings:
            self._initialize_default_mappings()
    
    def _initialize_default_mappings(self) -> None:
        """Initialize default event-to-field mappings."""
        self.event_mappings = {
            # play(track) → local density increase + coherence injection
            'play': EventToFieldMapping(
                event_type='play',
                density_effect=1.0,  # Increase local density
                coherence_effect=0.3,  # Inject coherence
                stability_effect=0.1,  # Slight stability increase
                bifurcation_effect=0.0,
                spatial_radius=1.5,  # Affects nearby positions
                temporal_duration=2.0   # Effect lasts 2 timesteps
            ),
            
            # skip(track) → repulsive energy gradient
            'skip': EventToFieldMapping(
                event_type='skip',
                density_effect=-0.5,  # Decrease local density
                coherence_effect=-0.2,  # Reduce coherence
                stability_effect=-0.3,  # Reduce stability
                bifurcation_effect=0.2,  # Increase bifurcation pressure
                spatial_radius=1.0,
                temporal_duration=1.0
            ),
            
            # replay(track) → attractor reinforcement
            'replay': EventToFieldMapping(
                event_type='replay',
                density_effect=0.8,  # Moderate density increase
                coherence_effect=0.5,  # Strong coherence injection
                stability_effect=0.4,  # Stability reinforcement
                bifurcation_effect=-0.1,  # Reduce bifurcation pressure
                spatial_radius=2.0,  # Wider spatial effect
                temporal_duration=3.0   # Longer duration
            ),
            
            # like → stability reinforcement (S↑)
            'like': EventToFieldMapping(
                event_type='like',
                density_effect=0.3,  # Small density increase
                coherence_effect=0.2,  # Coherence boost
                stability_effect=0.6,  # Strong stability increase
                bifurcation_effect=-0.2,  # Reduce bifurcation
                spatial_radius=0.8,
                temporal_duration=1.5
            ),
            
            # dislike → bifurcation pressure (B↑)
            'dislike': EventToFieldMapping(
                event_type='dislike',
                density_effect=-0.2,  # Small density decrease
                coherence_effect=-0.3,  # Coherence reduction
                stability_effect=-0.4,  # Stability reduction
                bifurcation_effect=0.8,  # Strong bifurcation pressure
                spatial_radius=1.2,
                temporal_duration=2.0
            ),
            
            # trade → cross-user coupling transfer
            'trade': EventToFieldMapping(
                event_type='trade',
                density_effect=0.0,  # Neutral density effect
                coherence_effect=0.1,  # Small coherence effect
                stability_effect=0.2,  # Stability transfer
                bifurcation_effect=0.0,  # Neutral bifurcation
                spatial_radius=3.0,  # Wide spatial effect (cross-user)
                temporal_duration=2.5
            ),
            
            # session → trajectory bundle in Φ
            'session': EventToFieldMapping(
                event_type='session',
                density_effect=0.4,  # Moderate density
                coherence_effect=0.3,  # Coherence from session consistency
                stability_effect=0.5,  # Stability from session patterns
                bifurcation_effect=0.0,  # Neutral bifurcation
                spatial_radius=2.5,  # Wide spatial effect (trajectory)
                temporal_duration=4.0   # Long duration (session memory)
            )
        }
    
    def map_event_to_excitation(self, event_data: Dict[str, Any]) -> FieldExcitation:
        """
        Map a single event to field excitation.
        
        Args:
            event_data: Event data including event_type, user_id, track_id, position
            
        Returns:
            Field excitation object
        """
        event_type = event_data.get('event_type', 'unknown')
        user_id = event_data.get('user_id', 'unknown')
        track_id = event_data.get('track_id', 'unknown')
        
        # Get mapping for this event type
        mapping = self.event_mappings.get(event_type)
        if not mapping:
            # Default mapping for unknown events
            mapping = EventToFieldMapping(
                event_type=event_type,
                density_effect=0.1,
                coherence_effect=0.1,
                spatial_radius=1.0,
                temporal_duration=1.0
            )
        
        # Compute base excitation
        base_excitation = mapping.compute_base_excitation(event_data)
        
        # Determine position hash
        position_hash = self._compute_position_hash(event_data)
        
        # Create field excitation
        excitation = FieldExcitation(
            event_id=f"{event_type}_{user_id}_{track_id}",
            event_type=event_type,
            position_hash=position_hash,
            excitation_vector=base_excitation,
            excitation_magnitude=math.sqrt(base_excitation[0]**2 + base_excitation[1]**2),
            spatial_decay=1.0 / mapping.spatial_radius,
            temporal_decay=1.0 / mapping.temporal_duration
        )
        
        return excitation
    
    def _compute_position_hash(self, event_data: Dict[str, Any]) -> str:
        """
        Compute position hash for event.
        
        Args:
            event_data: Event data
            
        Returns:
            Position hash string
        """
        # Use track_id as primary position
        track_id = event_data.get('track_id', 'unknown')
        user_id = event_data.get('user_id', 'unknown')
        
        # Create position hash from track and user context
        position_data = f"{track_id}_{user_id}"
        return hashlib.md5(position_data.encode()).hexdigest()[:16]
    
    def aggregate_excitations(self, events: List[Dict[str, Any]]) -> Dict[str, FieldExcitation]:
        """
        Aggregate multiple events into field excitation field.
        
        Args:
            events: List of events at current timestep
            
        Returns:
            Dictionary mapping position_hash to aggregated excitation
        """
        position_excitations: Dict[str, List[FieldExcitation]] = {}
        
        # Map each event to excitation
        for event_data in events:
            excitation = self.map_event_to_excitation(event_data)
            position = excitation.position_hash
            
            if position not in position_excitations:
                position_excitations[position] = []
            position_excitations[position].append(excitation)
        
        # Aggregate excitations by position
        aggregated_excitations: Dict[str, FieldExcitation] = {}
        
        for position_hash, excitations in position_excitations.items():
            # Sum excitation vectors
            total_density = sum(exc.excitation_vector[0] for exc in excitations)
            total_coherence = sum(exc.excitation_vector[1] for exc in excitations)
            total_magnitude = sum(exc.excitation_magnitude for exc in excitations)
            
            # Use average decay parameters
            avg_spatial_decay = sum(exc.spatial_decay for exc in excitations) / len(excitations)
            avg_temporal_decay = sum(exc.temporal_decay for exc in excitations) / len(excitations)
            
            aggregated = FieldExcitation(
                event_id=f"aggregated_{position_hash}",
                event_type="aggregated",
                position_hash=position_hash,
                excitation_vector=(total_density, total_coherence),
                excitation_magnitude=total_magnitude,
                spatial_decay=avg_spatial_decay,
                temporal_decay=avg_temporal_decay
            )
            
            aggregated_excitations[position_hash] = aggregated
        
        return aggregated_excitations
    
    def compute_field_delta(self, events: List[Dict[str, Any]], 
                         current_field: Dict[str, float] = None) -> Dict[str, Tuple[float, float]]:
        """
        Compute total field delta ΔΦ from events.
        
        Core observation operator: ΔΦ(x,t) = Σ_{e∈D_t} O(e,x)
        
        Args:
            events: Events at current timestep
            current_field: Current field state for context
            
        Returns:
            Field delta mapping position_hash -> (density_change, coherence_change)
        """
        # Aggregate excitations
        aggregated_excitations = self.aggregate_excitations(events)
        
        # Compute field delta
        field_delta: Dict[str, Tuple[float, float]] = {}
        
        for position_hash, excitation in aggregated_excitations.items():
            # Apply spatial decay if current field provided
            if current_field and position_hash in current_field:
                # Excitation effect modulated by current field state
                current_density = current_field.get(position_hash, 0.0)
                field_strength_factor = min(1.0, current_density + 1.0)  # Prevent division by zero
                
                # Modulate excitation by field strength
                modulated_excitation = (
                    excitation.excitation_vector[0] / field_strength_factor,
                    excitation.excitation_vector[1] / field_strength_factor
                )
            else:
                modulated_excitation = excitation.excitation_vector
            
            field_delta[position_hash] = modulated_excitation
        
        return field_delta
    
    def get_event_statistics(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Get statistics about observed events.
        
        Args:
            events: List of events to analyze
            
        Returns:
            Event statistics
        """
        if not events:
            return {'total_events': 0, 'event_types': {}}
        
        # Count event types
        event_counts = {}
        for event in events:
            event_type = event.get('event_type', 'unknown')
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        # Compute statistics
        total_events = len(events)
        event_distribution = {
            event_type: count / total_events 
            for event_type, count in event_counts.items()
        }
        
        return {
            'total_events': total_events,
            'event_counts': event_counts,
            'event_distribution': event_distribution,
            'dominant_event_type': max(event_counts.items(), key=lambda x: x[1])[0] if event_counts else 'none'
        }
    
    def validate_observability(self, field_states: List[Dict[str, float]], 
                           event_sequences: List[List[Dict[str, Any]]]) -> Dict[str, Any]:
        """
        Validate identifiability: different Φ states produce different observable behaviors.
        
        Args:
            field_states: Sequence of field states
            event_sequences: Corresponding sequence of events
            
        Returns:
            Identifiability metrics
        """
        if len(field_states) != len(event_sequences):
            return {'error': 'Field states and event sequences must have same length'}
        
        # Compute observability metrics
        uniqueness_scores = []
        correlation_scores = []
        
        for i, (field_state, events) in enumerate(zip(field_states, event_sequences)):
            # Field state uniqueness
            field_signature = tuple(sorted(field_state.items()))
            
            # Event sequence signature
            event_signature = tuple(
                sorted([event.get('event_type', 'unknown') for event in events])
            )
            
            # Compute uniqueness (how different from others)
            other_field_signatures = [
                tuple(sorted(fs.items())) 
                for j, fs in enumerate(field_states) 
                if j != i
            ]
            
            uniqueness = len(set([field_signature] + other_field_signatures)) / len(field_states)
            uniqueness_scores.append(uniqueness)
            
            # Compute correlation between field and events
            correlation = len(set(event_signature)) / max(1, len(event_signature))
            correlation_scores.append(correlation)
        
        return {
            'identifiability_score': sum(uniqueness_scores) / len(uniqueness_scores) if uniqueness_scores else 0.0,
            'event_field_correlation': sum(correlation_scores) / len(correlation_scores) if correlation_scores else 0.0,
            'state_uniqueness': uniqueness_scores,
            'event_correlations': correlation_scores,
            'total_states': len(field_states)
        }


class ObservationOperatorEngine:
    """
    Engine for managing observation operators and field excitation.
    
    Provides the bridge between real MusicChaini3 events and field dynamics.
    """
    
    def __init__(self, engine_id: str = "observation_operator_engine"):
        """
        Initialize observation operator engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.observation_operators: Dict[str, ObservationOperator] = {}
        self.event_history: List[List[Dict[str, Any]]] = []
        self.field_delta_history: List[Dict[str, Tuple[float, float]]] = []
        
        logger.info(f"👁️ Observation Operator Engine initialized: {engine_id}")
    
    def create_observation_operator(self, operator_id: str,
                               spatial_decay: str = "exponential",
                               temporal_decay: str = "exponential") -> ObservationOperator:
        """
        Create new observation operator.
        
        Args:
            operator_id: Unique identifier
            spatial_decay: Spatial decay function type
            temporal_decay: Temporal decay function type
            
        Returns:
            Observation operator instance
        """
        operator = ObservationOperator(
            operator_id=operator_id,
            spatial_decay_function=spatial_decay,
            temporal_decay_function=temporal_decay
        )
        
        self.observation_operators[operator_id] = operator
        return operator
    
    def process_events_batch(self, events: List[Dict[str, Any]], 
                          operator_id: str = "default",
                          current_field: Dict[str, float] = None) -> Dict[str, Tuple[float, float]]:
        """
        Process batch of events through observation operator.
        
        Args:
            events: Events to process
            operator_id: Which observation operator to use
            current_field: Current field state for context
            
        Returns:
            Field delta ΔΦ
        """
        operator = self.observation_operators.get(operator_id)
        if not operator:
            # Use default operator
            operator = self.create_observation_operator("default")
        
        # Compute field delta
        field_delta = operator.compute_field_delta(events, current_field)
        
        # Store in history
        self.event_history.append(events)
        self.field_delta_history.append(field_delta)
        
        # Keep history manageable
        if len(self.event_history) > 1000:
            self.event_history = self.event_history[-500:]
            self.field_delta_history = self.field_delta_history[-500:]
        
        return field_delta
    
    def get_observability_metrics(self) -> Dict[str, Any]:
        """Get comprehensive observability metrics."""
        if not self.event_history:
            return {'error': 'No event history available'}
        
        # Compute event statistics
        total_events = sum(len(batch) for batch in self.event_history)
        event_types = set()
        for batch in self.event_history:
            for event in batch:
                event_types.add(event.get('event_type', 'unknown'))
        
        # Compute field delta statistics
        total_deltas = sum(len(delta) for delta in self.field_delta_history)
        avg_delta_magnitude = 0.0
        
        if self.field_delta_history:
            magnitudes = []
            for delta in self.field_delta_history:
                for density_change, coherence_change in delta.values():
                    magnitude = math.sqrt(density_change**2 + coherence_change**2)
                    magnitudes.append(magnitude)
            avg_delta_magnitude = sum(magnitudes) / len(magnitudes) if magnitudes else 0.0
        
        return {
            'engine_id': self.engine_id,
            'total_events_processed': total_events,
            'event_types_observed': list(event_types),
            'total_field_deltas': total_deltas,
            'average_delta_magnitude': avg_delta_magnitude,
            'observation_operators': list(self.observation_operators.keys()),
            'history_length': len(self.event_history)
        }


# Global observation operator engine
_observation_operator_engine = None


def get_observation_operator_engine(engine_id: str = "observation_operator_engine") -> ObservationOperatorEngine:
    """Get global observation operator engine."""
    global _observation_operator_engine
    if _observation_operator_engine is None:
        _observation_operator_engine = ObservationOperatorEngine(engine_id)
    return _observation_operator_engine


def map_events_to_field_excitations(events: List[Dict[str, Any]], 
                                 operator_id: str = "default") -> Dict[str, Tuple[float, float]]:
    """Map events to field excitations using global engine."""
    engine = get_observation_operator_engine()
    return engine.process_events_batch(events, operator_id)


def create_default_observation_operator() -> ObservationOperator:
    """Create default observation operator."""
    engine = get_observation_operator_engine()
    return engine.create_observation_operator("default")
