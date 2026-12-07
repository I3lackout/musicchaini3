"""
Thermodynamic Resource Integration Layer

This layer integrates the Thermodynamic Resource Projection Engine
with the existing Latent Field Compression Engine.

Architecture:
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
Thermodynamic Resource Projection Engine
    ↓
Database Persistence ← INTEGRATION LAYER
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import numpy as np
import logging

from musicchain.core.latent_field_compression import (
    LatentFieldState,
    get_latent_field_compression_engine
)
from musicchain.core.thermodynamic_resource_projection import (
    ThermodynamicResourceProjectionEngine,
    RoleMixture,
    ResourceTensor,
    InfluenceGeometry,
    FieldTopologyMetrics,
    ExchangeRates,
    get_thermodynamic_resource_projection_engine
)

logger = logging.getLogger(__name__)


def ensure_shadow_thermodynamic_tables(db_session) -> None:
    """Create shadow projection tables if missing (safe on existing DBs)."""
    from blockchain_models import UserResourceProjection, UserInfluenceGeometry

    bind = db_session.get_bind()
    for model in (UserResourceProjection, UserInfluenceGeometry):
        model.__table__.create(bind=bind, checkfirst=True)


def _clamp_shadow_geometry(influence_geometry: InfluenceGeometry) -> InfluenceGeometry:
    """Non-negative influence geometry for shadow resource projection."""
    return InfluenceGeometry(
        user_id=influence_geometry.user_id,
        creation=max(0.0, float(influence_geometry.creation)),
        persistence=max(0.0, abs(float(influence_geometry.persistence))),
        resonance=max(0.0, abs(float(influence_geometry.resonance))),
        exploration_entropy=max(0.0, float(influence_geometry.exploration_entropy)),
        coherence=max(0.0, abs(float(influence_geometry.coherence))),
        timestamp=influence_geometry.timestamp,
    )


def _resolve_shadow_resources(
    engine: ThermodynamicResourceProjectionEngine,
    resource_tensor: ResourceTensor,
    influence_geometry: InfluenceGeometry,
    tier_rewards: Optional[Dict[str, float]] = None,
) -> Tuple[float, float, float, str]:
    """
    Resolve mccc/fuel/gas for shadow DB rows.

    Returns (mccc, fuel, gas, source) where source is ``tier_ledger`` or
    ``projection``. Tier ledger mirrors wallet economics; projection stores the
    field-transformed tensor.
    """
    mccc = float(resource_tensor.mccc)
    fuel = float(resource_tensor.fuel)
    gas = float(resource_tensor.gas)
    proj_total = abs(mccc) + abs(fuel) + abs(gas)

    tier_mccc = tier_fuel = tier_gas = 0.0
    tier_total = 0.0
    if tier_rewards:
        tier_mccc = float(tier_rewards.get("mccc", 0) or 0)
        tier_fuel = float(tier_rewards.get("fuel", 0) or 0)
        tier_gas = float(tier_rewards.get("gas", 0) or 0)
        tier_total = abs(tier_mccc) + abs(tier_fuel) + abs(tier_gas)

    # Prefer tier ledger when economics dominate (incl. negative fuel burns)
    if tier_total > 1e-12 and (proj_total < tier_total * 0.25 or tier_total > proj_total * 2.0):
        return tier_mccc, tier_fuel, tier_gas, "tier_ledger"

    if mccc > 0.0 or fuel > 0.0 or gas > 0.0:
        return mccc, fuel, gas, "projection"

    rc = float(resource_tensor.creator_projection)
    rk = float(resource_tensor.contributor_projection)
    rf = float(resource_tensor.fan_projection)
    if rc > 0.0 or rk > 0.0 or rf > 0.0:
        mixture = RoleMixture(
            user_id=resource_tensor.user_id,
            creator_weight=rc,
            contributor_weight=rk,
            fan_weight=rf,
        )
        clamped = _clamp_shadow_geometry(influence_geometry)
        eta = max(float(resource_tensor.influence_efficiency), 0.05)
        topology = FieldTopologyMetrics(
            stability_landscape=0.5,
            bifurcation_pressure=0.3,
            global_entropy=0.2,
            user_deformation=0.1,
        )
        mccc = engine.project_mccc(mixture, clamped, topology, eta)
        fuel = engine.project_fuel(mixture, clamped, eta)
        gas = engine.project_gas(mixture, clamped, topology, eta)
        reproj_total = abs(mccc) + abs(fuel) + abs(gas)
        if reproj_total > 0.0:
            if tier_total > 1e-12 and reproj_total < tier_total * 0.25:
                return tier_mccc, tier_fuel, tier_gas, "tier_ledger"
            return mccc, fuel, gas, "projection"

    if tier_total > 1e-12:
        return tier_mccc, tier_fuel, tier_gas, "tier_ledger"

    return mccc, fuel, gas, "projection"


def _apply_phase_circulation(
    mccc: float,
    fuel: float,
    gas: float,
    influence_geometry: InfluenceGeometry,
    resource_tensor: ResourceTensor,
) -> Tuple[float, float, float, Optional[Dict[str, Any]]]:
    """
    One continuity step on projected shadow liquidity before persistence.

    Returns (mccc, fuel, gas) totals across non-dissipated phases plus diagnostics.
    """
    try:
        from musicchain.core.resource_phase_circulation import (
            FieldContinuityDrivers,
            continuity_step_with_diagnostics,
        )
        from musicchain.core.resource_phase_tensor import (
            ResourceKind,
            ThermodynamicPhase,
            tensor_from_internal_projected_hat,
        )

        R0 = tensor_from_internal_projected_hat({"mccc": mccc, "fuel": fuel, "gas": gas})
        eta = max(0.05, float(resource_tensor.influence_efficiency))
        xi = max(0.0, float(resource_tensor.entropy_penalty))
        for kind, amount in (
            (ResourceKind.MCCC, mccc),
            (ResourceKind.FUEL, fuel),
            (ResourceKind.GAS, gas),
        ):
            if amount > 0.0:
                R0.add(kind, ThermodynamicPhase.ACTIVE, amount * eta * 0.15)

        drivers = FieldContinuityDrivers(
            phi_stability=max(0.0, float(influence_geometry.coherence)),
            gamma_confidence=eta,
            sigma_settlement_efficiency=None,
            kappa_resistance=1.0 + xi,
            xi_entropy_pressure=xi,
        )
        R1, diag = continuity_step_with_diagnostics(R0, drivers, dt=1.0)
        out_mccc = R1.total_for_kind(ResourceKind.MCCC) - R1.get(
            ResourceKind.MCCC, ThermodynamicPhase.DISSIPATED
        )
        out_fuel = R1.total_for_kind(ResourceKind.FUEL) - R1.get(
            ResourceKind.FUEL, ThermodynamicPhase.DISSIPATED
        )
        out_gas = R1.total_for_kind(ResourceKind.GAS) - R1.get(
            ResourceKind.GAS, ThermodynamicPhase.DISSIPATED
        )
        diag["phase_tensor"] = R1.as_nested_dict()
        return out_mccc, out_fuel, out_gas, diag
    except Exception as exc:
        logger.debug("Phase circulation skipped: %s", exc)
        return mccc, fuel, gas, None


def _latent_metrics_from_persisted_geometry(
    persisted: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Synthesize latent-field summary from persisted influence geometry when the
    in-memory latent engine was reset (worker restart / separate request).
    """
    geom_meta = (persisted.get("shadow_tables") or {}).get("user_influence_geometry") or {}
    geom_agg = persisted.get("geometry_aggregate")
    if not geom_agg or int(geom_meta.get("row_count") or 0) <= 0:
        return None

    avg_psi = max(0.0, float(geom_agg.get("avg_coherence", 0.0)))
    avg_stability = max(0.0, float(geom_agg.get("avg_persistence", 0.0)))
    avg_entropy = max(0.0, float(geom_agg.get("avg_exploration_entropy", 0.0)))
    avg_resonance = max(0.0, float(geom_agg.get("avg_resonance", 0.0)))
    avg_creation = max(0.0, float(geom_agg.get("avg_creation", 0.0)))

    return {
        "engine_id": "latent_field_compression",
        "source": "database_influence_geometry",
        "latent_dimension": 32,
        "grid_size": [50, 50],
        "compression_ratio": "32D vs 2500D",
        "avg_latent_norm": avg_psi + avg_stability * 0.5,
        "avg_field_energy": avg_resonance,
        "avg_stability": avg_stability,
        "avg_bifurcation": max(0.0, 1.0 - avg_stability) * 0.4,
        "avg_dynamics_magnitude": avg_entropy,
        "total_timesteps": int(geom_meta.get("row_count") or 0),
        "current_stability": avg_stability,
        "current_bifurcation": avg_creation,
        "avg_coherence_psi": avg_psi,
    }


class ThermodynamicIntegrationLayer:
    """
    Integration layer that bridges latent field compression
    with thermodynamic resource projection.
    
    Responsibilities:
    1. Extract influence geometry from latent field state
    2. Compute field topology metrics from latent dynamics
    3. Coordinate role mixture evolution
    4. Project resources and persist to database
    5. Compute and store dynamic exchange rates
    """
    
    def __init__(self):
        """Initialize integration layer."""
        self.latent_engine = get_latent_field_compression_engine()
        self.thermodynamic_engine = get_thermodynamic_resource_projection_engine()
        
        # Cache for computed metrics
        self.influence_geometry_cache: Dict[str, InfluenceGeometry] = {}
        self.topology_metrics_cache: List[FieldTopologyMetrics] = []
        
        logger.info("🔗 Thermodynamic Integration Layer initialized")
    
    def extract_influence_geometry_from_latent(self,
                                              user_id: str,
                                              latent_state: LatentFieldState,
                                              user_events: List[Dict[str, Any]]) -> InfluenceGeometry:
        """
        Extract influence geometry from latent field state and user events.
        
        Maps latent field dynamics to physical influence metrics:
        - C(u): Creation/Novelty (from basin formation in latent space)
        - T(u): Persistence/Time (from trajectory stability)
        - R(u): Resonance (from coherence patterns)
        - H(u): Exploration entropy (from latent entropy)
        - Ψ(u): Coherence (from field coherence)
        """
        # Get latent field metrics
        latent_norm = latent_state.get_latent_norm()
        latent_entropy = latent_state.get_latent_entropy()
        stability = latent_state.stability_measure
        bifurcation = latent_state.bifurcation_measure
        
        # Compute creation metric (C)
        # Based on novel basin formation (high bifurcation + low stability = new structure)
        creation = float(np.clip(bifurcation * (1.0 - stability) * 0.5, 0.0, 1.0))
        
        # Compute persistence metric (T)
        # Based on trajectory stability over time
        persistence = float(np.clip(stability * 0.8 + latent_norm * 0.2, 0.0, 1.0))
        
        # Compute resonance metric (R)
        # Based on coherence and field energy
        resonance = float(np.clip(latent_state.field_energy * 0.3 + stability * 0.7, 0.0, 1.0))
        
        # Compute exploration entropy (H)
        # Based on latent entropy and event diversity
        event_diversity = len(set(e.get('event_type', 'unknown') for e in user_events)) / 10.0
        exploration_entropy = float(np.clip(latent_entropy * 0.6 + event_diversity * 0.4, 0.0, 1.0))
        
        # Compute coherence (Ψ)
        # Based on stability and low bifurcation (clamped — negative Ψ broke η)
        coherence = float(np.clip(stability * 0.9 - bifurcation * 0.1, 0.0, 1.0))

        # Event magnitude boosts (listening playtime, etc.)
        for event in user_events:
            if event.get("event_type") == "listening":
                play_signal = min(1.0, float(event.get("play_seconds", 0) or 0) / 120.0)
                persistence = max(persistence, play_signal * 0.5)
                coherence = max(coherence, play_signal * 0.35)
                resonance = max(resonance, play_signal * 0.25)
            elif event.get("event_type") in ("like", "pia_mindblown", "pia_favourite", "pia_stalk"):
                persistence = max(persistence, 0.15)
                coherence = max(coherence, 0.12)
                resonance = max(resonance, 0.1)
        
        influence_geometry = InfluenceGeometry(
            user_id=user_id,
            creation=creation,
            persistence=persistence,
            resonance=resonance,
            exploration_entropy=exploration_entropy,
            coherence=coherence,
            timestamp=datetime.now()
        )
        
        # Cache for later use
        self.influence_geometry_cache[user_id] = influence_geometry
        
        return influence_geometry
    
    def compute_topology_metrics_from_latent(self,
                                           latent_state: LatentFieldState,
                                           user_deformation: float = 0.0) -> FieldTopologyMetrics:
        """
        Compute field topology metrics from latent field state.
        
        Maps latent field state to topology metrics:
        - S(Z): Stability landscape
        - B(Z): Bifurcation pressure
        - E(Z): Global entropy state
        - ΔZ_u: User deformation
        """
        stability_landscape = min(1.0, max(0.0, latent_state.stability_measure))
        bifurcation_pressure = min(1.0, max(0.0, latent_state.bifurcation_measure))
        global_entropy = min(1.0, latent_state.get_latent_entropy() / 10.0)
        
        topology_metrics = FieldTopologyMetrics(
            stability_landscape=stability_landscape,
            bifurcation_pressure=bifurcation_pressure,
            global_entropy=global_entropy,
            user_deformation=user_deformation,
            timestamp=datetime.now()
        )
        
        # Cache for later use
        self.topology_metrics_cache.append(topology_metrics)
        
        # Keep cache manageable
        if len(self.topology_metrics_cache) > 100:
            self.topology_metrics_cache = self.topology_metrics_cache[-50:]
        
        return topology_metrics
    
    def process_user_event(self,
                          user_id: str,
                          event_data: Dict[str, Any],
                          track_id: str = None) -> Tuple[ResourceTensor, InfluenceGeometry]:
        """
        Complete pipeline for processing a user event through the thermodynamic system.
        
        Pipeline:
        1. Evolve latent field with event
        2. Extract influence geometry
        3. Compute topology metrics
        4. Project resources
        5. Return resource tensor
        """
        # Step 1: Evolve latent field with event
        events = [event_data]
        latent_state = self.latent_engine.evolve_latent_dynamics(events)
        
        # Step 2: Extract influence geometry
        influence_geometry = self.extract_influence_geometry_from_latent(
            user_id=user_id,
            latent_state=latent_state,
            user_events=events
        )
        
        # Step 3: Compute topology metrics
        topology_metrics = self.compute_topology_metrics_from_latent(latent_state)
        
        # Step 4: Project resources
        resource_tensor = self.thermodynamic_engine.process_user_resources(
            user_id=user_id,
            influence_geometry=influence_geometry,
            topology_metrics=topology_metrics
        )
        
        logger.debug(f"🧬 Processed event for user {user_id}: M={resource_tensor.mccc:.6f}, F={resource_tensor.fuel:.6f}, G={resource_tensor.gas:.6f}")
        
        return resource_tensor, influence_geometry

    def persist_shadow_projection(self,
                                  user_id: str,
                                  resource_tensor: ResourceTensor,
                                  influence_geometry: InfluenceGeometry,
                                  db_session,
                                  tier_rewards: Optional[Dict[str, float]] = None) -> None:
        """
        Shadow-mode persistence of thermodynamic projections.

        Writes UserResourceProjection + UserInfluenceGeometry rows without
        affecting tier balance calculations or wallet state.
        """
        try:
            from blockchain_models import UserResourceProjection, UserInfluenceGeometry

            ensure_shadow_thermodynamic_tables(db_session)
            uid = int(user_id)
            mccc, fuel, gas, resource_source = _resolve_shadow_resources(
                self.thermodynamic_engine,
                resource_tensor,
                influence_geometry,
                tier_rewards=tier_rewards,
            )
            if resource_source == "projection":
                mccc, fuel, gas, phase_diag = _apply_phase_circulation(
                    mccc,
                    fuel,
                    gas,
                    influence_geometry,
                    resource_tensor,
                )
                if phase_diag:
                    logger.debug(
                        "Phase circulation for user_id=%s: %s",
                        user_id,
                        phase_diag.get("phase_tensor"),
                    )
            else:
                logger.debug(
                    "Shadow resources from tier_ledger for user_id=%s "
                    "(skipping phase circulation)",
                    user_id,
                )
            db_session.add(UserResourceProjection(
                user_id=uid,
                mccc=mccc,
                fuel=fuel,
                gas=gas,
                creator_projection=float(resource_tensor.creator_projection),
                contributor_projection=float(resource_tensor.contributor_projection),
                fan_projection=float(resource_tensor.fan_projection),
                influence_efficiency=float(resource_tensor.influence_efficiency),
                entropy_penalty=float(resource_tensor.entropy_penalty),
            ))
            db_session.add(UserInfluenceGeometry(
                user_id=uid,
                creation=float(influence_geometry.creation),
                persistence=float(influence_geometry.persistence),
                resonance=float(influence_geometry.resonance),
                exploration_entropy=float(influence_geometry.exploration_entropy),
                coherence=float(influence_geometry.coherence),
            ))
            db_session.flush()
            logger.info(
                "Shadow thermodynamic projection flushed for user_id=%s "
                "(mccc=%.8f fuel=%.8f gas=%.8f)",
                uid,
                mccc,
                fuel,
                gas,
            )
        except Exception as exc:
            logger.warning(
                "Shadow thermodynamic persistence failed for user_id=%s: %s",
                user_id,
                exc,
                exc_info=True,
            )
            raise
    
    def process_batch_events(self,
                            events: List[Dict[str, Any]]) -> Tuple[List[ResourceTensor], ExchangeRates]:
        """
        Process a batch of events and compute system-wide exchange rates.
        
        Pipeline:
        1. Evolve latent field with all events
        2. Extract influence geometry for each user
        3. Compute topology metrics
        4. Project resources for all users
        5. Compute exchange rates
        """
        # Step 1: Evolve latent field with all events
        latent_state = self.latent_engine.evolve_latent_dynamics(events)
        
        # Step 2: Group events by user
        user_events: Dict[str, List[Dict[str, Any]]] = {}
        for event in events:
            user_id = event.get('user_id', 'unknown')
            if user_id not in user_events:
                user_events[user_id] = []
            user_events[user_id].append(event)
        
        # Step 3: Process each user
        resource_tensors = []
        for user_id, user_event_list in user_events.items():
            influence_geometry = self.extract_influence_geometry_from_latent(
                user_id=user_id,
                latent_state=latent_state,
                user_events=user_event_list
            )
            
            topology_metrics = self.compute_topology_metrics_from_latent(latent_state)
            
            resource_tensor = self.thermodynamic_engine.process_user_resources(
                user_id=user_id,
                influence_geometry=influence_geometry,
                topology_metrics=topology_metrics
            )
            
            resource_tensors.append(resource_tensor)
        
        # Step 4: Compute topology metrics for exchange rates
        topology_metrics = self.compute_topology_metrics_from_latent(latent_state)
        
        # Step 5: Compute exchange rates
        exchange_rates = self.thermodynamic_engine.compute_exchange_rates(
            resource_tensors=resource_tensors,
            topology_metrics=topology_metrics
        )
        
        logger.info(f"🧬 Processed batch of {len(events)} events for {len(user_events)} users")
        logger.info(f"💹 Exchange rates: M/F={exchange_rates.mccc_to_fuel:.4f}, F/G={exchange_rates.fuel_to_gas:.4f}, M/G={exchange_rates.mccc_to_gas:.4f}")
        
        return resource_tensors, exchange_rates
    
    def get_user_role_mixture(self, user_id: str) -> RoleMixture:
        """Get current role mixture for a user."""
        if user_id in self.thermodynamic_engine.role_mixtures:
            return self.thermodynamic_engine.role_mixtures[user_id]
        
        # Initialize with balanced roles
        return RoleMixture(
            user_id=user_id,
            creator_weight=0.33,
            contributor_weight=0.34,
            fan_weight=0.33
        )
    
    def get_user_influence_summary(self, user_id: str) -> Dict[str, Any]:
        """Get summary of user's influence and resources."""
        role_mixture = self.get_user_role_mixture(user_id)
        
        if user_id in self.thermodynamic_engine.resource_history:
            resource_history = self.thermodynamic_engine.resource_history[user_id]
            if resource_history:
                latest_resource = resource_history[-1]
                
                return {
                    'user_id': user_id,
                    'role_mixture': {
                        'creator': role_mixture.creator_weight,
                        'contributor': role_mixture.contributor_weight,
                        'fan': role_mixture.fan_weight,
                        'dominant': role_mixture.get_dominant_role(),
                        'entropy': role_mixture.get_role_entropy()
                    },
                    'resources': {
                        'mccc': latest_resource.mccc,
                        'fuel': latest_resource.fuel,
                        'gas': latest_resource.gas,
                        'total': latest_resource.get_total_resources(),
                        'ratio': latest_resource.get_resource_ratio()
                    },
                    'efficiency': latest_resource.influence_efficiency,
                    'entropy_penalty': latest_resource.entropy_penalty,
                    'timestamp': latest_resource.timestamp.isoformat()
                }
        
        return {
            'user_id': user_id,
            'role_mixture': {
                'creator': role_mixture.creator_weight,
                'contributor': role_mixture.contributor_weight,
                'fan': role_mixture.fan_weight,
                'dominant': role_mixture.get_dominant_role(),
                'entropy': role_mixture.get_role_entropy()
            },
            'resources': None,
            'message': 'No resource history available'
        }

    def get_system_summary(self) -> Dict[str, Any]:
        """Get system-wide thermodynamic summary (in-memory + persisted shadow/credit)."""
        thermodynamic_metrics = self.thermodynamic_engine.get_system_metrics()
        latent_metrics = self.latent_engine.get_compression_metrics()
        persisted = _fetch_persisted_thermodynamic_summary()
        if latent_metrics.get("error") and persisted:
            latent_fallback = _latent_metrics_from_persisted_geometry(persisted)
            if latent_fallback:
                latent_metrics = latent_fallback

        in_memory_users = len(self.thermodynamic_engine.resource_history)
        in_memory_tensors = sum(
            len(tensors) for tensors in self.thermodynamic_engine.resource_history.values()
        )
        memory_empty = bool(thermodynamic_metrics.get('error'))

        if memory_empty and persisted:
            shadow_agg = persisted.get('shadow_aggregate') or {}
            if shadow_agg.get('distinct_users', 0) > 0:
                thermodynamic_metrics = {
                    'engine_id': self.thermodynamic_engine.engine_id,
                    'source': 'database_shadow',
                    'total_users': shadow_agg.get('distinct_users', 0),
                    'total_mccc': shadow_agg.get('total_mccc', 0.0),
                    'total_fuel': shadow_agg.get('total_fuel', 0.0),
                    'total_gas': shadow_agg.get('total_gas', 0.0),
                    'avg_efficiency': shadow_agg.get('avg_efficiency', 0.0),
                    'avg_entropy_penalty': shadow_agg.get('avg_entropy_penalty', 0.0),
                    'avg_creator_weight': shadow_agg.get('avg_creator_projection', 0.0),
                    'avg_contributor_weight': shadow_agg.get('avg_contributor_projection', 0.0),
                    'avg_fan_weight': shadow_agg.get('avg_fan_projection', 0.0),
                    'total_resource_tensors': persisted['shadow_tables'][
                        'user_resource_projection'
                    ]['row_count'],
                    'exchange_rates_count': len(
                        self.thermodynamic_engine.exchange_rates_history
                    ),
                }
            elif persisted.get('predicted_resource_state', {}).get('row_count', 0) > 0:
                prs_agg = persisted['predicted_resource_state'].get('aggregate') or {}
                thermodynamic_metrics = {
                    'engine_id': self.thermodynamic_engine.engine_id,
                    'source': 'database_predicted_resource_state',
                    'total_users': persisted['predicted_resource_state'].get(
                        'distinct_users', 0
                    ),
                    'total_mccc': prs_agg.get('settled_mccc', 0.0) + prs_agg.get(
                        'active_mccc', 0.0
                    ),
                    'total_fuel': prs_agg.get('settled_fuel', 0.0) + prs_agg.get(
                        'active_fuel', 0.0
                    ),
                    'total_gas': prs_agg.get('settled_gas', 0.0) + prs_agg.get(
                        'active_gas', 0.0
                    ),
                    'avg_efficiency': prs_agg.get('avg_confidence', 0.0),
                    'avg_entropy_penalty': 0.0,
                    'total_resource_tensors': persisted['predicted_resource_state'][
                        'row_count'
                    ],
                    'exchange_rates_count': len(
                        self.thermodynamic_engine.exchange_rates_history
                    ),
                }
        elif not memory_empty:
            thermodynamic_metrics = dict(thermodynamic_metrics)
            thermodynamic_metrics['source'] = 'in_memory'

        latest_topology = self.topology_metrics_cache[-1] if self.topology_metrics_cache else None
        latest_rates = (
            self.thermodynamic_engine.exchange_rates_history[-1]
            if self.thermodynamic_engine.exchange_rates_history
            else None
        )

        summary: Dict[str, Any] = {
            'thermodynamic_engine': thermodynamic_metrics,
            'latent_field_engine': latent_metrics,
            'topology_metrics': latest_topology.to_dict() if latest_topology else None,
            'exchange_rates': latest_rates.to_dict() if latest_rates else None,
            'in_memory_history': {
                'users_with_history': in_memory_users,
                'total_resource_tensors': in_memory_tensors,
                'exchange_rates_samples': len(
                    self.thermodynamic_engine.exchange_rates_history
                ),
            },
            'timestamp': datetime.now().isoformat(),
        }
        if persisted:
            summary['shadow_persistence'] = {
                'tables': persisted['shadow_tables'],
                'aggregate': persisted.get('shadow_aggregate'),
                'geometry_aggregate': persisted.get('geometry_aggregate'),
                'latest_per_user': persisted.get('latest_shadow_per_user'),
            }
            summary['predicted_resource_state'] = persisted.get(
                'predicted_resource_state'
            )
        return summary


def _fetch_persisted_thermodynamic_summary(
    latest_user_limit: int = 25,
) -> Optional[Dict[str, Any]]:
    """
    Load shadow projection + predicted credit rows from the database.

    Returns None when Flask/SQLAlchemy is unavailable (import smoke tests, etc.).
    """
    try:
        from sqlalchemy import func

        from blockchain_models import (
            PredictedResourceState,
            UserInfluenceGeometry,
            UserResourceProjection,
            db,
        )
    except ImportError:
        return None

    try:
        proj_count = db.session.query(func.count(UserResourceProjection.id)).scalar() or 0
        geom_count = db.session.query(func.count(UserInfluenceGeometry.id)).scalar() or 0
        prs_count = db.session.query(func.count(PredictedResourceState.id)).scalar() or 0

        proj_users = (
            db.session.query(func.count(func.distinct(UserResourceProjection.user_id))).scalar()
            or 0
        )
        geom_users = (
            db.session.query(func.count(func.distinct(UserInfluenceGeometry.user_id))).scalar()
            or 0
        )
        prs_users = (
            db.session.query(func.count(func.distinct(PredictedResourceState.user_id))).scalar()
            or 0
        )

        proj_latest_ts = db.session.query(func.max(UserResourceProjection.timestamp)).scalar()
        geom_latest_ts = db.session.query(func.max(UserInfluenceGeometry.timestamp)).scalar()
        prs_latest_ts = db.session.query(func.max(PredictedResourceState.created_at)).scalar()

        latest_proj_subq = (
            db.session.query(
                UserResourceProjection.user_id,
                func.max(UserResourceProjection.id).label('max_id'),
            )
            .group_by(UserResourceProjection.user_id)
            .subquery()
        )
        latest_projections = (
            db.session.query(UserResourceProjection)
            .join(
                latest_proj_subq,
                (UserResourceProjection.user_id == latest_proj_subq.c.user_id)
                & (UserResourceProjection.id == latest_proj_subq.c.max_id),
            )
            .all()
        )

        shadow_aggregate = None
        if latest_projections:
            shadow_aggregate = {
                'distinct_users': proj_users,
                'total_mccc': float(sum(p.mccc for p in latest_projections)),
                'total_fuel': float(sum(p.fuel for p in latest_projections)),
                'total_gas': float(sum(p.gas for p in latest_projections)),
                'avg_efficiency': float(
                    np.mean([max(0.0, float(p.influence_efficiency)) for p in latest_projections])
                ),
                'avg_entropy_penalty': float(
                    np.mean([p.entropy_penalty for p in latest_projections])
                ),
                'avg_creator_projection': float(
                    np.mean([p.creator_projection for p in latest_projections])
                ),
                'avg_contributor_projection': float(
                    np.mean([p.contributor_projection for p in latest_projections])
                ),
                'avg_fan_projection': float(
                    np.mean([p.fan_projection for p in latest_projections])
                ),
            }

        latest_shadow_per_user = [
            {
                'user_id': p.user_id,
                'mccc': p.mccc,
                'fuel': p.fuel,
                'gas': p.gas,
                'total_resources': p.get_total_resources(),
                'influence_efficiency': p.influence_efficiency,
                'entropy_penalty': p.entropy_penalty,
                'timestamp': p.timestamp.isoformat() if p.timestamp else None,
            }
            for p in sorted(
                latest_projections,
                key=lambda row: row.timestamp or datetime.min,
                reverse=True,
            )[:latest_user_limit]
        ]

        geometry_aggregate = None
        latest_geom_subq = (
            db.session.query(
                UserInfluenceGeometry.user_id,
                func.max(UserInfluenceGeometry.id).label("max_id"),
            )
            .group_by(UserInfluenceGeometry.user_id)
            .subquery()
        )
        latest_geometries = (
            db.session.query(UserInfluenceGeometry)
            .join(
                latest_geom_subq,
                (UserInfluenceGeometry.user_id == latest_geom_subq.c.user_id)
                & (UserInfluenceGeometry.id == latest_geom_subq.c.max_id),
            )
            .all()
        )
        if latest_geometries:
            geometry_aggregate = {
                "avg_creation": float(
                    np.mean([max(0.0, g.creation) for g in latest_geometries])
                ),
                "avg_persistence": float(
                    np.mean([max(0.0, g.persistence) for g in latest_geometries])
                ),
                "avg_resonance": float(
                    np.mean([max(0.0, g.resonance) for g in latest_geometries])
                ),
                "avg_exploration_entropy": float(
                    np.mean([max(0.0, g.exploration_entropy) for g in latest_geometries])
                ),
                "avg_coherence": float(
                    np.mean([max(0.0, g.coherence) for g in latest_geometries])
                ),
            }

        prs_by_state_rows = (
            db.session.query(PredictedResourceState.state, func.count(PredictedResourceState.id))
            .group_by(PredictedResourceState.state)
            .all()
        )
        prs_by_state = {state: count for state, count in prs_by_state_rows}

        latest_prs_subq = (
            db.session.query(
                PredictedResourceState.user_id,
                func.max(PredictedResourceState.id).label('max_id'),
            )
            .group_by(PredictedResourceState.user_id)
            .subquery()
        )
        latest_prs = (
            db.session.query(PredictedResourceState)
            .join(
                latest_prs_subq,
                (PredictedResourceState.user_id == latest_prs_subq.c.user_id)
                & (PredictedResourceState.id == latest_prs_subq.c.max_id),
            )
            .all()
        )

        prs_aggregate = None
        latest_prs_per_user = []
        if latest_prs:
            effective_totals = [p.get_effective_resources()['total'] for p in latest_prs]
            prs_aggregate = {
                'total_potential': float(sum(p.get_total_potential() for p in latest_prs)),
                'total_active': float(sum(p.get_total_active() for p in latest_prs)),
                'total_settled': float(sum(p.get_total_settled() for p in latest_prs)),
                'total_effective': float(sum(effective_totals)),
                'avg_confidence': float(np.mean([p.confidence for p in latest_prs])),
                'active_mccc': float(sum(p.active_mccc for p in latest_prs)),
                'active_fuel': float(sum(p.active_fuel for p in latest_prs)),
                'active_gas': float(sum(p.active_gas for p in latest_prs)),
                'settled_mccc': float(sum(p.settled_mccc for p in latest_prs)),
                'settled_fuel': float(sum(p.settled_fuel for p in latest_prs)),
                'settled_gas': float(sum(p.settled_gas for p in latest_prs)),
            }
            latest_prs_per_user = [
                {
                    'user_id': p.user_id,
                    'track_id': p.track_id,
                    'state': p.state,
                    'confidence': p.confidence,
                    'effective': p.get_effective_resources(),
                    'potential_total': p.get_total_potential(),
                    'active_total': p.get_total_active(),
                    'settled_total': p.get_total_settled(),
                    'created_at': p.created_at.isoformat() if p.created_at else None,
                }
                for p in sorted(
                    latest_prs,
                    key=lambda row: row.created_at or datetime.min,
                    reverse=True,
                )[:latest_user_limit]
            ]

        return {
            'shadow_tables': {
                'user_resource_projection': {
                    'row_count': int(proj_count),
                    'distinct_users': int(proj_users),
                    'latest_timestamp': (
                        proj_latest_ts.isoformat() if proj_latest_ts else None
                    ),
                },
                'user_influence_geometry': {
                    'row_count': int(geom_count),
                    'distinct_users': int(geom_users),
                    'latest_timestamp': (
                        geom_latest_ts.isoformat() if geom_latest_ts else None
                    ),
                },
            },
            'shadow_aggregate': shadow_aggregate,
            'geometry_aggregate': geometry_aggregate,
            'latest_shadow_per_user': latest_shadow_per_user,
            'predicted_resource_state': {
                'row_count': int(prs_count),
                'distinct_users': int(prs_users),
                'latest_timestamp': prs_latest_ts.isoformat() if prs_latest_ts else None,
                'by_state': prs_by_state,
                'aggregate': prs_aggregate,
                'latest_per_user': latest_prs_per_user,
            },
        }
    except Exception as exc:
        logger.warning('Persisted thermodynamic summary unavailable: %s', exc)
        return None


# Global integration layer instance
_thermodynamic_integration_layer = None


def get_thermodynamic_integration_layer() -> ThermodynamicIntegrationLayer:
    """Get global thermodynamic integration layer."""
    global _thermodynamic_integration_layer
    if _thermodynamic_integration_layer is None:
        _thermodynamic_integration_layer = ThermodynamicIntegrationLayer()
    return _thermodynamic_integration_layer


def process_user_thermodynamic_event(user_id: str,
                                    event_data: Dict[str, Any],
                                    track_id: str = None) -> Tuple[ResourceTensor, InfluenceGeometry]:
    """Process a single user event through thermodynamic system."""
    integration = get_thermodynamic_integration_layer()
    return integration.process_user_event(user_id, event_data, track_id)


def process_batch_thermodynamic_events(events: List[Dict[str, Any]]) -> Tuple[List[ResourceTensor], ExchangeRates]:
    """Process a batch of events through thermodynamic system."""
    integration = get_thermodynamic_integration_layer()
    return integration.process_batch_events(events)


def get_user_thermodynamic_summary(user_id: str) -> Dict[str, Any]:
    """Get thermodynamic summary for a user."""
    integration = get_thermodynamic_integration_layer()
    return integration.get_user_influence_summary(user_id)


def get_system_thermodynamic_summary() -> Dict[str, Any]:
    """Get system-wide thermodynamic summary."""
    integration = get_thermodynamic_integration_layer()
    return integration.get_system_summary()
