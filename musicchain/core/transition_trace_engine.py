"""
Transition Trace Engine

Log interactions, compute flow weights, dynamic transition graph.

This is the seed of morphogenesis - the foundation that everything else
grows from. It captures every interaction transition and begins building
the dynamic transition graph that shapes semantic space.

Core functionality:
- Log every interaction transition with temporal context
- Compute flow weights based on frequency and patterns
- Build dynamic transition graph that evolves with usage
- Extract sequence patterns and temporal deformation paths
- Provide foundation for self-shaping semantic geometry

This transforms from static database to living semantic landscape.
"""

from typing import Dict, Any, List, Optional, Tuple, Set, Union
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class InteractionEvent:
    """
    Raw interaction event from input layer.
    
    Captures the atomic units of user interaction that become
    the foundation of semantic morphogenesis.
    """
    
    event_id: str
    user_id: str
    timestamp: datetime
    event_type: str  # 'play', 'skip', 'replay', 'session_transition'
    track_id: Optional[str] = None
    context_data: Dict[str, Any] = field(default_factory=dict)
    session_id: Optional[str] = None
    sequence_position: int = 0
    
    def __str__(self) -> str:
        return f"InteractionEvent({self.event_type}:{self.track_id or 'N/A'}@{self.timestamp})"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            'event_id': self.event_id,
            'user_id': self.user_id,
            'timestamp': self.timestamp.isoformat(),
            'event_type': self.event_type,
            'track_id': self.track_id,
            'context_data': self.context_data,
            'session_id': self.session_id,
            'sequence_position': self.sequence_position
        }


@dataclass(frozen=True, slots=True)
class Transition:
    """
    Semantic transition between interaction events.
    
    Represents A → B transition with temporal and semantic context.
    """
    
    transition_id: str
    from_event: InteractionEvent
    to_event: InteractionEvent
    transition_type: str
    temporal_distance: float  # Time between events
    semantic_distance: float  # Computed semantic distance
    flow_weight: float = 0.0  # Dynamic flow weight
    
    def __str__(self) -> str:
        return f"Transition({self.from_event.track_id}→{self.to_event.track_id}:{self.flow_weight:.3f})"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            'transition_id': self.transition_id,
            'from_event_id': self.from_event.event_id,
            'to_event_id': self.to_event.event_id,
            'transition_type': self.transition_type,
            'temporal_distance': self.temporal_distance,
            'semantic_distance': self.semantic_distance,
            'flow_weight': self.flow_weight
        }


@dataclass(frozen=True, slots=True)
class FlowWeight:
    """
    Dynamic flow weight for transition.
    
    Encodes frequency, recency, and pattern strength.
    """
    
    transition_key: str  # Hash of transition pair
    frequency: int  # How often this transition occurs
    recency_score: float  # How recent (0.0 to 1.0)
    pattern_strength: float  # Pattern coherence strength
    total_weight: float  # Combined flow weight
    
    def __str__(self) -> str:
        return f"FlowWeight({self.transition_key[:8]}...:{self.total_weight:.3f})"
    
    def update_weight(self, new_frequency: int, new_recency: float, 
                   new_pattern_strength: float) -> None:
        """Update flow weight components."""
        # Weighted combination of factors
        frequency_weight = min(1.0, self.frequency / 100.0)  # Normalize frequency
        recency_weight = self.recency_score
        pattern_weight = self.pattern_strength
        
        # Combined weight with emphasis on recent patterns
        self.total_weight = (0.3 * frequency_weight + 
                           0.4 * recency_weight + 
                           0.3 * pattern_weight)


class DynamicTransitionGraph:
    """
    Dynamic transition graph that evolves with usage.
    
    Represents the living semantic landscape shaped by interaction flow.
    """
    
    def __init__(self, graph_id: str = "dynamic_transition_graph_v1"):
        """
        Initialize dynamic transition graph.
        
        Args:
            graph_id: Unique identifier for this graph
        """
        self.graph_id = graph_id
        self.nodes: Set[str] = set()  # Track IDs
        self.edges: Dict[str, Dict[str, FlowWeight]] = {}  # from_track -> to_track -> FlowWeight
        self.flow_weights: Dict[str, FlowWeight] = {}  # transition_key -> FlowWeight
        self.global_stats: Dict[str, Any] = {
            'total_transitions': 0,
            'unique_tracks': 0,
            'average_flow_weight': 0.0,
            'graph_density': 0.0
        }
        
        logger.info(f"🌊 Dynamic Transition Graph initialized: {graph_id}")
    
    def add_transition(self, transition: Transition) -> None:
        """
        Add transition to dynamic graph.
        
        Args:
            transition: Transition to add
        """
        from_track = transition.from_event.track_id
        to_track = transition.to_event.track_id
        
        if not from_track or not to_track:
            return
        
        # Add nodes
        self.nodes.add(from_track)
        self.nodes.add(to_track)
        
        # Create transition key
        transition_key = f"{from_track}→{to_track}"
        
        # Update or create flow weight
        if transition_key in self.flow_weights:
            flow_weight = self.flow_weights[transition_key]
            flow_weight.frequency += 1
            flow_weight.recency_score = self._compute_recency(transition.to_event.timestamp)
            flow_weight.pattern_strength = self._compute_pattern_strength(transition)
            flow_weight.update_weight(flow_weight.frequency, flow_weight.recency_score, 
                                 flow_weight.pattern_strength)
        else:
            # Create new flow weight
            new_flow_weight = FlowWeight(
                transition_key=transition_key,
                frequency=1,
                recency_score=self._compute_recency(transition.to_event.timestamp),
                pattern_strength=self._compute_pattern_strength(transition),
                total_weight=0.0
            )
            new_flow_weight.update_weight(1, new_flow_weight.recency_score, 
                                     new_flow_weight.pattern_strength)
            
            self.flow_weights[transition_key] = new_flow_weight
        
        # Update edge structure
        if from_track not in self.edges:
            self.edges[from_track] = {}
        self.edges[from_track][to_track] = self.flow_weights[transition_key]
        
        # Update global statistics
        self._update_global_stats()
    
    def _compute_recency(self, timestamp: datetime) -> float:
        """
        Compute recency score for timestamp.
        
        Args:
            timestamp: Event timestamp
            
        Returns:
            Recency score (0.0 to 1.0)
        """
        now = datetime.now()
        time_diff = (now - timestamp).total_seconds()
        
        # Recency decays over time (24-hour window)
        max_age_seconds = 24 * 3600
        recency = max(0.0, 1.0 - (time_diff / max_age_seconds))
        
        return recency
    
    def _compute_pattern_strength(self, transition: Transition) -> float:
        """
        Compute pattern strength for transition.
        
        Args:
            transition: Transition to analyze
            
        Returns:
            Pattern strength (0.0 to 1.0)
        """
        # Simplified pattern strength based on transition characteristics
        pattern_strength = 0.5  # Base strength
        
        # Boost for same-session transitions
        if (transition.from_event.session_id and 
            transition.from_event.session_id == transition.to_event.session_id):
            pattern_strength += 0.3
        
        # Boost for temporal proximity
        if transition.temporal_distance < 300:  # 5 minutes
            pattern_strength += 0.2
        
        return min(1.0, pattern_strength)
    
    def _update_global_stats(self) -> None:
        """Update global graph statistics."""
        total_transitions = sum(fw.frequency for fw in self.flow_weights.values())
        unique_tracks = len(self.nodes)
        
        average_flow_weight = (sum(fw.total_weight for fw in self.flow_weights.values()) / 
                            len(self.flow_weights)) if self.flow_weights else 0.0
        
        # Graph density: actual edges / possible edges
        possible_edges = unique_tracks * (unique_tracks - 1)
        actual_edges = len(self.flow_weights)
        graph_density = actual_edges / possible_edges if possible_edges > 0 else 0.0
        
        self.global_stats.update({
            'total_transitions': total_transitions,
            'unique_tracks': unique_tracks,
            'average_flow_weight': average_flow_weight,
            'graph_density': graph_density
        })
    
    def get_flow_weight(self, from_track: str, to_track: str) -> Optional[FlowWeight]:
        """
        Get flow weight for specific transition.
        
        Args:
            from_track: Source track
            to_track: Target track
            
        Returns:
            Flow weight if exists
        """
        transition_key = f"{from_track}→{to_track}"
        return self.flow_weights.get(transition_key)
    
    def get_outgoing_flows(self, track: str) -> Dict[str, FlowWeight]:
        """
        Get all outgoing flows from track.
        
        Args:
            track: Source track
            
        Returns:
            Dictionary of target tracks to flow weights
        """
        return self.edges.get(track, {})
    
    def get_incoming_flows(self, track: str) -> Dict[str, FlowWeight]:
        """
        Get all incoming flows to track.
        
        Args:
            track: Target track
            
        Returns:
            Dictionary of source tracks to flow weights
        """
        incoming = {}
        for from_track, targets in self.edges.items():
            if track in targets:
                incoming[from_track] = targets[track]
        return incoming
    
    def find_high_flow_paths(self, min_flow_weight: float = 0.1, 
                           max_path_length: int = 5) -> List[List[str]]:
        """
        Find high-flow paths through the graph.
        
        Args:
            min_flow_weight: Minimum flow weight threshold
            max_path_length: Maximum path length
            
        Returns:
            List of high-flow paths
        """
        high_flow_paths = []
        
        # Find all paths starting from high-flow nodes
        for start_track in self.nodes:
            path = [start_track]
            self._find_paths_recursive(start_track, path, min_flow_weight, 
                                 max_path_length, high_flow_paths)
        
        return high_flow_paths
    
    def _find_paths_recursive(self, current_track: str, current_path: List[str],
                           min_flow_weight: float, max_length: int,
                           all_paths: List[List[str]]) -> None:
        """
        Recursively find paths from current track.
        
        Args:
            current_track: Current track in path
            current_path: Current path being built
            min_flow_weight: Minimum flow weight threshold
            max_length: Maximum path length
            all_paths: Collection of all found paths
        """
        if len(current_path) >= max_length:
            all_paths.append(current_path.copy())
            return
        
        outgoing = self.get_outgoing_flows(current_track)
        
        for next_track, flow_weight in outgoing.items():
            if flow_weight.total_weight >= min_flow_weight and next_track not in current_path:
                current_path.append(next_track)
                self._find_paths_recursive(next_track, current_path, min_flow_weight,
                                       max_length, all_paths)
                current_path.pop()
    
    def get_graph_statistics(self) -> Dict[str, Any]:
        """Get comprehensive graph statistics."""
        return {
            'graph_id': self.graph_id,
            'nodes': len(self.nodes),
            'edges': len(self.flow_weights),
            'global_stats': self.global_stats.copy(),
            'flow_distribution': self._compute_flow_distribution(),
            'connectivity_metrics': self._compute_connectivity_metrics()
        }
    
    def _compute_flow_distribution(self) -> Dict[str, Any]:
        """Compute flow weight distribution statistics."""
        if not self.flow_weights:
            return {'mean': 0.0, 'std': 0.0, 'min': 0.0, 'max': 0.0}
        
        weights = [fw.total_weight for fw in self.flow_weights.values()]
        
        return {
            'mean': sum(weights) / len(weights),
            'min': min(weights),
            'max': max(weights),
            'count': len(weights)
        }
    
    def _compute_connectivity_metrics(self) -> Dict[str, float]:
        """Compute graph connectivity metrics."""
        if not self.nodes:
            return {'average_degree': 0.0, 'clustering_coefficient': 0.0}
        
        # Average degree
        total_degree = sum(len(targets) for targets in self.edges.values())
        average_degree = total_degree / len(self.nodes)
        
        # Simplified clustering coefficient
        clustering_coefficient = min(1.0, average_degree / (len(self.nodes) - 1))
        
        return {
            'average_degree': average_degree,
            'clustering_coefficient': clustering_coefficient
        }


class TransitionTraceEngine:
    """
    Transition trace engine - core of morphogenesis.
    
    Logs every interaction transition, computes flow weights,
    and builds the dynamic transition graph that shapes semantic space.
    """
    
    def __init__(self, engine_id: str = "transition_trace_engine_v1"):
        """
        Initialize transition trace engine.
        
        Args:
            engine_id: Unique identifier for this engine
        """
        self.engine_id = engine_id
        self.events: Dict[str, InteractionEvent] = {}  # event_id -> event
        self.transitions: Dict[str, Transition] = {}  # transition_id -> transition
        self.transition_graph = DynamicTransitionGraph(f"{engine_id}_graph")
        self.session_contexts: Dict[str, List[InteractionEvent]] = {}  # session_id -> events
        self.user_contexts: Dict[str, List[InteractionEvent]] = {}  # user_id -> events
        
        logger.info(f"🔍 Transition Trace Engine initialized: {engine_id}")
    
    def log_interaction(self, user_id: str, event_type: str, track_id: str = None,
                      context_data: Dict[str, Any] = None, session_id: str = None) -> str:
        """
        Log interaction event.
        
        Args:
            user_id: User identifier
            event_type: Type of event ('play', 'skip', 'replay', 'session_transition')
            track_id: Track identifier
            context_data: Additional context data
            session_id: Session identifier
            
        Returns:
            Event ID
        """
        event_id = hashlib.sha256(
            f"{user_id}:{event_type}:{track_id}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        event = InteractionEvent(
            event_id=event_id,
            user_id=user_id,
            timestamp=datetime.now(),
            event_type=event_type,
            track_id=track_id,
            context_data=context_data or {},
            session_id=session_id,
            sequence_position=len(self.events)
        )
        
        # Store event
        self.events[event_id] = event
        
        # Update contexts
        if session_id:
            if session_id not in self.session_contexts:
                self.session_contexts[session_id] = []
            self.session_contexts[session_id].append(event)
        
        if user_id not in self.user_contexts:
            self.user_contexts[user_id] = []
        self.user_contexts[user_id].append(event)
        
        # Extract transitions from this event
        self._extract_transitions_from_event(event)
        
        logger.info(f"📝 Logged interaction: {event}")
        return event_id
    
    def _extract_transitions_from_event(self, current_event: InteractionEvent) -> None:
        """
        Extract transitions from interaction event.
        
        Args:
            current_event: Current interaction event
        """
        # Get previous events in same session
        session_events = self.session_contexts.get(current_event.session_id, [])
        
        if len(session_events) < 2:
            return
        
        # Find previous event in session
        previous_event = None
        for event in reversed(session_events[:-1]):
            if event.event_id != current_event.event_id:
                previous_event = event
                break
        
        if not previous_event:
            return
        
        # Create transition
        transition_id = hashlib.sha256(
            f"{previous_event.event_id}→{current_event.event_id}".encode()
        ).hexdigest()[:16]
        
        # Compute temporal distance
        temporal_distance = (current_event.timestamp - previous_event.timestamp).total_seconds()
        
        # Compute semantic distance (simplified)
        semantic_distance = self._compute_semantic_distance(previous_event, current_event)
        
        transition = Transition(
            transition_id=transition_id,
            from_event=previous_event,
            to_event=current_event,
            transition_type=f"{previous_event.event_type}→{current_event.event_type}",
            temporal_distance=temporal_distance,
            semantic_distance=semantic_distance
        )
        
        # Store transition
        self.transitions[transition_id] = transition
        
        # Add to dynamic graph
        self.transition_graph.add_transition(transition)
        
        logger.info(f"🔄 Extracted transition: {transition}")
    
    def _compute_semantic_distance(self, event1: InteractionEvent, 
                               event2: InteractionEvent) -> float:
        """
        Compute semantic distance between events.
        
        Args:
            event1: First event
            event2: Second event
            
        Returns:
            Semantic distance (0.0 to 1.0)
        """
        # Simplified semantic distance based on event characteristics
        distance = 0.0
        
        # Event type difference
        if event1.event_type != event2.event_type:
            distance += 0.3
        
        # Track difference
        if event1.track_id != event2.track_id:
            distance += 0.5
        
        # Temporal distance factor
        time_diff = (event2.timestamp - event1.timestamp).total_seconds()
        if time_diff > 3600:  # More than 1 hour
            distance += 0.2
        
        return min(1.0, distance)
    
    def get_transition_graph(self) -> DynamicTransitionGraph:
        """Get the dynamic transition graph."""
        return self.transition_graph
    
    def get_user_flow_patterns(self, user_id: str) -> Dict[str, Any]:
        """
        Get flow patterns for specific user.
        
        Args:
            user_id: User identifier
            
        Returns:
            User flow pattern analysis
        """
        user_events = self.user_contexts.get(user_id, [])
        
        if len(user_events) < 2:
            return {'user_id': user_id, 'patterns': []}
        
        # Extract user-specific transitions
        user_transitions = []
        for transition in self.transitions.values():
            if transition.from_event.user_id == user_id:
                user_transitions.append(transition)
        
        # Analyze patterns
        pattern_analysis = {
            'user_id': user_id,
            'total_transitions': len(user_transitions),
            'unique_tracks': len(set(event.track_id for event in user_events if event.track_id)),
            'favorite_transitions': self._get_favorite_transitions(user_transitions),
            'temporal_patterns': self._analyze_temporal_patterns(user_transitions)
        }
        
        return pattern_analysis
    
    def _get_favorite_transitions(self, transitions: List[Transition], 
                               top_n: int = 5) -> List[Dict[str, Any]]:
        """
        Get favorite transitions for user.
        
        Args:
            transitions: List of user transitions
            top_n: Number of top transitions to return
            
        Returns:
            List of favorite transitions
        """
        # Count transition frequencies
        transition_counts = {}
        for transition in transitions:
            key = f"{transition.from_event.track_id}→{transition.to_event.track_id}"
            transition_counts[key] = transition_counts.get(key, 0) + 1
        
        # Sort by frequency
        sorted_transitions = sorted(transition_counts.items(), 
                                key=lambda x: x[1], reverse=True)
        
        return [
            {
                'transition': key,
                'frequency': count,
                'flow_weight': self.transition_graph.get_flow_weight(
                    key.split('→')[0], key.split('→')[1]
                ).total_weight if '→' in key else 0.0
            }
            for key, count in sorted_transitions[:top_n]
        ]
    
    def _analyze_temporal_patterns(self, transitions: List[Transition]) -> Dict[str, Any]:
        """
        Analyze temporal patterns in transitions.
        
        Args:
            transitions: List of transitions
            
        Returns:
            Temporal pattern analysis
        """
        if not transitions:
            return {}
        
        # Analyze time gaps
        time_gaps = [t.temporal_distance for t in transitions]
        avg_gap = sum(time_gaps) / len(time_gaps)
        
        # Analyze session continuity
        session_transitions = sum(1 for t in transitions 
                             if (t.from_event.session_id and 
                                 t.from_event.session_id == t.to_event.session_id))
        continuity_ratio = session_transitions / len(transitions)
        
        return {
            'average_time_gap': avg_gap,
            'session_continuity': continuity_ratio,
            'total_transitions': len(transitions)
        }
    
    def get_engine_statistics(self) -> Dict[str, Any]:
        """Get comprehensive engine statistics."""
        return {
            'engine_id': self.engine_id,
            'total_events': len(self.events),
            'total_transitions': len(self.transitions),
            'active_sessions': len(self.session_contexts),
            'active_users': len(self.user_contexts),
            'transition_graph_stats': self.transition_graph.get_graph_statistics()
        }


# Global transition trace engine
_transition_trace_engine = None


def get_transition_trace_engine(engine_id: str = "transition_trace_engine_v1") -> TransitionTraceEngine:
    """Get global transition trace engine."""
    global _transition_trace_engine
    if _transition_trace_engine is None:
        _transition_trace_engine = TransitionTraceEngine(engine_id)
    return _transition_trace_engine


def log_user_interaction(user_id: str, event_type: str, track_id: str = None,
                     context_data: Dict[str, Any] = None, 
                     session_id: str = None) -> str:
    """Log user interaction using global engine."""
    engine = get_transition_trace_engine()
    return engine.log_interaction(user_id, event_type, track_id, context_data, session_id)


def get_dynamic_transition_graph() -> DynamicTransitionGraph:
    """Get dynamic transition graph using global engine."""
    engine = get_transition_trace_engine()
    return engine.get_transition_graph()
