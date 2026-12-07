"""
Semantic Separation - Transport vs Meaning

This aggressively separates:
- Transport (ingress mechanism)
- Meaning (semantic intent)
- Execution (transition logic)

Current conflated identifiers like:
transport.track.like_async

Will be split into:
- capability.track.like (semantic meaning)
- transport.redis.async_ingress (transport mechanism)
- transition.AppendTrackLike (execution logic)

This separation becomes HUGE for:
- Pluggable transports
- Semantic clarity
- Execution isolation
- Testing capabilities
"""

from enum import Enum
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


class SemanticLayer(Enum):
    """Semantic layers in the architecture."""
    CAPABILITY = "capability"      # What it means
    TRANSPORT = "transport"        # How it arrives
    TRANSITION = "transition"       # What it does
    AUTHORITY = "authority"        # Who executes


class TransportMechanism(Enum):
    """Transport mechanisms for ingress."""
    REDIS_ASYNC = "redis.async_ingress"
    HTTP_SYNC = "http.sync_ingress"
    WEBSOCKET_STREAM = "websocket.stream_ingress"
    QUEUE_BATCH = "queue.batch_ingress"
    DIRECT_CALL = "direct.call_ingress"


class SemanticDomain(Enum):
    """Semantic domains for capabilities."""
    TRACK = "track"
    USER = "user"
    PLAYLIST = "playlist"
    ADVERTISING = "advertising"
    INTERACTION = "interaction"
    SOCIAL = "social"


@dataclass(frozen=True)
class SemanticIdentifier:
    """Separate semantic identifier for each layer."""
    layer: SemanticLayer
    domain: SemanticDomain
    action: str
    mechanism: Optional[TransportMechanism] = None
    authority: Optional[str] = None
    
    def to_capability_id(self) -> str:
        """Generate capability identifier."""
        return f"{self.domain.value}.{self.action}"
    
    def to_transport_id(self) -> str:
        """Generate transport identifier."""
        if not self.mechanism:
            raise ValueError("No mechanism defined for transport identifier")
        return f"{self.mechanism.value}"
    
    def to_transition_id(self) -> str:
        """Generate transition identifier."""
        return f"Append{self.domain.value.title()}{self.action.title()}"


class SemanticRegistry:
    """
    Registry for semantic separation.
    
    Maps old conflated identifiers to new separated semantic layers.
    """
    
    # Registry of semantic mappings
    _semantic_mappings: Dict[str, SemanticIdentifier] = {}
    _capability_registry: Dict[str, SemanticIdentifier] = {}
    _transport_registry: Dict[str, SemanticIdentifier] = {}
    _transition_registry: Dict[str, SemanticIdentifier] = {}
    
    @classmethod
    def register_semantic_mapping(
        cls,
        old_identifier: str,
        semantic_id: SemanticIdentifier
    ) -> None:
        """
        Register a semantic mapping.
        
        Args:
            old_identifier: Old conflated identifier
            semantic_id: New separated semantic identifier
        """
        cls._semantic_mappings[old_identifier] = semantic_id
        
        # Register in specific registries
        capability_id = semantic_id.to_capability_id()
        cls._capability_registry[capability_id] = semantic_id
        
        if semantic_id.mechanism:
            transport_id = semantic_id.to_transport_id()
            cls._transport_registry[transport_id] = semantic_id
        
        transition_id = semantic_id.to_transition_id()
        cls._transition_registry[transition_id] = semantic_id
        
        logger.info(f"Registered semantic mapping: {old_identifier} → {semantic_id}")
    
    @classmethod
    def migrate_existing_capabilities(cls) -> None:
        """Migrate existing conflated capabilities to separated semantics."""
        
        # Define migrations from old conflated identifiers
        migrations = [
            # Track interactions
            {
                "old": "transport.track.like_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.TRACK,
                    action="like",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            {
                "old": "transport.track.boost_async", 
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.TRACK,
                    action="boost",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            {
                "old": "transport.track.play_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.TRACK,
                    action="play",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            {
                "old": "transport.track.share_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.TRACK,
                    action="share",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            # User interactions
            {
                "old": "transport.user.follow_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.USER,
                    action="follow",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            {
                "old": "transport.user.profile_view_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.USER,
                    action="profile_view",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            # Advertising interactions
            {
                "old": "transport.advertising.view_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.ADVERTISING,
                    action="view",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            {
                "old": "transport.advertising.click_async",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.ADVERTISING,
                    action="click",
                    mechanism=TransportMechanism.REDIS_ASYNC,
                    authority="python"
                )
            },
            # Observation capabilities
            {
                "old": "observation.async_event_status",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.INTERACTION,
                    action="async_event_status",
                    mechanism=TransportMechanism.HTTP_SYNC,
                    authority="python"
                )
            },
            {
                "old": "observation.track_stats_realtime",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.TRACK,
                    action="stats_realtime",
                    mechanism=TransportMechanism.HTTP_SYNC,
                    authority="python"
                )
            },
            # Consensus transaction
            {
                "old": "consensus.transaction",
                "semantic": SemanticIdentifier(
                    layer=SemanticLayer.CAPABILITY,
                    domain=SemanticDomain.INTERACTION,
                    action="transaction",
                    mechanism=TransportMechanism.HTTP_SYNC,
                    authority="rust"
                )
            }
        ]
        
        for migration in migrations:
            cls.register_semantic_mapping(migration["old"], migration["semantic"])
        
        logger.info(f"Migrated {len(migrations)} capabilities to semantic separation")
    
    @classmethod
    def get_capability_semantic(cls, capability_id: str) -> Optional[SemanticIdentifier]:
        """Get semantic identifier for a capability."""
        return cls._capability_registry.get(capability_id)
    
    @classmethod
    def get_transport_semantic(cls, transport_id: str) -> Optional[SemanticIdentifier]:
        """Get semantic identifier for a transport."""
        return cls._transport_registry.get(transport_id)
    
    @classmethod
    def get_transition_semantic(cls, transition_id: str) -> Optional[SemanticIdentifier]:
        """Get semantic identifier for a transition."""
        return cls._transition_registry.get(transition_id)
    
    @classmethod
    def resolve_old_identifier(cls, old_identifier: str) -> Optional[SemanticIdentifier]:
        """Resolve old conflated identifier to new semantic."""
        return cls._semantic_mappings.get(old_identifier)
    
    @classmethod
    def get_all_capabilities(cls) -> List[SemanticIdentifier]:
        """Get all registered capabilities."""
        return list(cls._capability_registry.values())
    
    @classmethod
    def get_all_transports(cls) -> List[SemanticIdentifier]:
        """Get all registered transports."""
        return [sem for sem in cls._transport_registry.values() if sem.mechanism]
    
    @classmethod
    def get_all_transitions(cls) -> List[SemanticIdentifier]:
        """Get all registered transitions."""
        return list(cls._transition_registry.values())
    
    @classmethod
    def get_semantic_graph(cls) -> Dict[str, Dict[str, List[str]]]:
        """
        Get semantic graph showing relationships between layers.
        
        Returns:
            Dictionary mapping semantic layers to their components
        """
        graph = {
            "capabilities": {},
            "transports": {},
            "transitions": {},
            "mappings": {}
        }
        
        # Group capabilities by domain
        for sem_id in cls._capability_registry.values():
            domain = sem_id.domain.value
            if domain not in graph["capabilities"]:
                graph["capabilities"][domain] = []
            graph["capabilities"][domain].append(sem_id.to_capability_id())
        
        # Group transports by mechanism
        for sem_id in cls._transport_registry.values():
            if sem_id.mechanism:
                mechanism = sem_id.mechanism.value
                if mechanism not in graph["transports"]:
                    graph["transports"][mechanism] = []
                graph["transports"][mechanism].append(sem_id.to_transport_id())
        
        # Group transitions by domain
        for sem_id in cls._transition_registry.values():
            domain = sem_id.domain.value
            if domain not in graph["transitions"]:
                graph["transitions"][domain] = []
            graph["transitions"][domain].append(sem_id.to_transition_id())
        
        # Show old → new mappings
        for old_id, sem_id in cls._semantic_mappings.items():
            graph["mappings"][old_id] = {
                "capability": sem_id.to_capability_id(),
                "transport": sem_id.to_transport_id() if sem_id.mechanism else None,
                "transition": sem_id.to_transition_id()
            }
        
        return graph
    
    @classmethod
    def validate_semantic_consistency(cls) -> List[str]:
        """
        Validate semantic consistency across all registries.
        
        Returns:
            List of validation errors
        """
        errors = []
        
        # Check that all capabilities have corresponding transitions
        for cap_id, sem_id in cls._capability_registry.items():
            transition_id = sem_id.to_transition_id()
            if transition_id not in cls._transition_registry:
                errors.append(f"Capability {cap_id} missing transition {transition_id}")
        
        # Check that all transports have corresponding capabilities
        for transport_id, sem_id in cls._transport_registry.items():
            capability_id = sem_id.to_capability_id()
            if capability_id not in cls._capability_registry:
                errors.append(f"Transport {transport_id} missing capability {capability_id}")
        
        # Check for semantic consistency
        for sem_id in cls._capability_registry.values():
            # Domain should match across layers
            if sem_id.mechanism:
                transport_sem = cls._transport_registry.get(sem_id.to_transport_id())
                if transport_sem and transport_sem.domain != sem_id.domain:
                    errors.append(
                        f"Domain mismatch: capability {sem_id.domain} vs transport {transport_sem.domain}"
                    )
        
        return errors


# Initialize semantic separation
def initialize_semantic_separation():
    """Initialize semantic separation with existing capabilities."""
    logger.info("🔧 Initializing Semantic Separation...")
    
    # Migrate existing capabilities
    SemanticRegistry.migrate_existing_capabilities()
    
    # Validate consistency
    errors = SemanticRegistry.validate_semantic_consistency()
    if errors:
        logger.warning(f"⚠️ Semantic consistency errors: {errors}")
    else:
        logger.info("✅ Semantic separation initialized successfully")
    
    # Show semantic graph
    graph = SemanticRegistry.get_semantic_graph()
    logger.info(f"📊 Semantic graph: {len(graph['capabilities'])} capability domains, "
                f"{len(graph['transports'])} transport mechanisms, "
                f"{len(graph['transitions'])} transition types")


# Global semantic registry
_semantic_registry = SemanticRegistry()


def get_semantic_registry() -> SemanticRegistry:
    """Get the global semantic registry."""
    return _semantic_registry
