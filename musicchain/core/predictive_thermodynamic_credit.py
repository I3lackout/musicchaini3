"""
Predictive Thermodynamic Credit Assignment Layer

Implements R^(u,t+τ) = E[R_{t+τ} | Φ_t]

This layer enables:
- New user bootstrap (pre-realization resource estimation)
- Early creator activation
- Exploration funding
- Passive growth prediction
- Delayed settlement
- Anti-zero-state deadlock

Core Equation:
R_effective = R_settled + Γ · R_future

Where Γ = P(future topology persistence)

Architecture:
Field Prediction Layer
    ↓
Confidence Dynamics (Γ)
    ↓
3-State Resource System (Potential → Active → Settled)
    ↓
Settlement & Decay Logic
"""

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import math
import numpy as np
import logging
import json

from musicchain.core.thermodynamic_resource_projection import (
    ThermodynamicResourceProjectionEngine,
    RoleMixture,
    ResourceTensor,
    InfluenceGeometry,
    FieldTopologyMetrics,
    ExchangeRates,
    get_thermodynamic_resource_projection_engine
)
from musicchain.core.thermodynamic_field_topology import (
    ThermodynamicFieldTopology,
    get_thermodynamic_field_topology,
    LaplacianField,
    DirichletEnergy
)
from musicchain.core.projection_resistance_memory import (
    ProjectionResistanceContext,
    ProjectionResistanceRegistry,
    current_temporal_wave_id,
)
from musicchain.core.projection_field_physics import (
    TopologyCongestionSignals,
    emergent_kappa,
    projected_stock_vector_norm,
    settlement_efficiency,
    step_projected_scalar,
    visibility_routing_exposure,
)
from musicchain.core.resource_phase_tensor import tensor_from_internal_projected_hat

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FieldPrediction:
    """
    Field prediction metrics for future structural contribution.
    
    Estimates:
    - Attractor formation probability
    - Replay persistence likelihood
    - Routing dependence strength
    - Coherence stabilization potential
    """
    
    attractor_formation: float  # P(basin formation)
    replay_persistence: float  # P(replay clustering)
    routing_dependence: float  # P(routing importance)
    coherence_stabilization: float  # P(coherence emergence)
    structural_probability: float  # P(topology stabilization)
    confidence: float  # Γ = P(future topology persistence)
    realization_horizon: int  # Seconds until settlement
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_prediction_vector(self) -> np.ndarray:
        """Get prediction vector for computation."""
        return np.array([
            self.attractor_formation,
            self.replay_persistence,
            self.routing_dependence,
            self.coherence_stabilization
        ])
    
    def get_overall_confidence(self) -> float:
        """
        Compute overall confidence from individual predictions.
        
        Γ = weighted average of prediction components.
        """
        weights = np.array([0.3, 0.3, 0.2, 0.2])  # Attractor and replay weighted higher
        predictions = self.get_prediction_vector()
        confidence = np.dot(weights, predictions)
        return np.clip(confidence, 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class ConfidenceDynamics:
    """
    Confidence dynamics Γ(u,t) = P(future topology persistence).
    
    Confidence evolves based on:
    - Observed topology stability
    - Replay persistence
    - Attractor formation
    - Entropy reduction
    """
    
    user_id: str
    current_confidence: float  # Γ_t
    confidence_velocity: float  # dΓ/dt
    confidence_acceleration: float  # d²Γ/dt²
    stability_history: List[float] = field(default_factory=list)
    prediction_accuracy: float = 0.0  # Historical accuracy
    timestamp: datetime = field(default_factory=datetime.now)
    
    def predict_future_confidence(self, horizon_seconds: int) -> float:
        """
        Predict confidence at future time t+τ.
        
        Uses second-order Taylor expansion:
        Γ(t+τ) ≈ Γ(t) + τ·dΓ/dt + 0.5·τ²·d²Γ/dt²
        """
        tau = horizon_seconds / 3600.0  # Convert to hours
        future_confidence = (self.current_confidence + 
                           tau * self.confidence_velocity + 
                           0.5 * tau**2 * self.confidence_acceleration)
        return np.clip(future_confidence, 0.0, 1.0)
    
    def update_confidence(self, observed_stability: float, 
                         predicted_stability: float) -> 'ConfidenceDynamics':
        """
        Update confidence based on observation.
        
        Uses Bayesian update:
        Γ_new = Γ_old · P(observation | prediction)
        """
        # Compute prediction error
        error = abs(observed_stability - predicted_stability)
        
        # Update accuracy (frozen dataclass — compute locally, return new instance)
        accuracy = 1.0 - error
        new_prediction_accuracy = 0.9 * self.prediction_accuracy + 0.1 * accuracy
        
        # Update confidence based on accuracy
        confidence_change = (accuracy - 0.5) * 0.1
        new_confidence = np.clip(self.current_confidence + confidence_change, 0.0, 1.0)
        
        # Update velocity and acceleration
        new_velocity = confidence_change
        new_acceleration = new_velocity - self.confidence_velocity
        
        # Update stability history
        new_history = self.stability_history + [observed_stability]
        if len(new_history) > 100:
            new_history = new_history[-100:]
        
        return ConfidenceDynamics(
            user_id=self.user_id,
            current_confidence=new_confidence,
            confidence_velocity=new_velocity,
            confidence_acceleration=new_acceleration,
            stability_history=new_history,
            prediction_accuracy=new_prediction_accuracy,
            timestamp=datetime.now()
        )


class FieldPredictionEngine:
    """
    Field prediction layer for estimating future structural contribution.
    
    Analyzes latent field dynamics to predict:
    - Future attractor formation
    - Replay persistence
    - Routing dependence
    - Coherence stabilization
    """
    
    def __init__(self, engine_id: str = "field_prediction"):
        """Initialize field prediction engine."""
        self.engine_id = engine_id
        
        # Prediction model parameters
        self.attractor_threshold = 0.6
        self.persistence_threshold = 0.5
        self.routing_threshold = 0.4
        self.coherence_threshold = 0.7
        
        # Prediction history
        self.prediction_history: Dict[str, List[FieldPrediction]] = {}
        
        logger.info(f"🔮 Field Prediction Engine initialized: {engine_id}")
    
    def predict_attractor_formation(self, 
                                   influence_geometry: 'InfluenceGeometry',
                                   topology_metrics: 'FieldTopologyMetrics') -> float:
        """
        Predict probability of attractor basin formation.
        
        Based on:
        - Creation metric (novelty generation)
        - Coherence (semantic structure)
        - Stability landscape (attractor stability)
        """
        creation = influence_geometry.creation
        coherence = influence_geometry.coherence
        stability = topology_metrics.stability_landscape
        
        # Attractor formation probability
        attractor_prob = (creation * 0.4 + 
                         coherence * 0.4 + 
                         stability * 0.2)
        
        return np.clip(attractor_prob, 0.0, 1.0)
    
    def predict_replay_persistence(self,
                                  influence_geometry: 'InfluenceGeometry',
                                  topology_metrics: 'FieldTopologyMetrics') -> float:
        """
        Predict probability of replay clustering.
        
        Based on:
        - Persistence metric (trajectory stability)
        - Resonance (connectivity)
        - Low bifurcation pressure (stable topology)
        """
        persistence = influence_geometry.persistence
        resonance = influence_geometry.resonance
        bifurcation = topology_metrics.bifurcation_pressure
        
        # Replay persistence probability
        replay_prob = (persistence * 0.5 + 
                     resonance * 0.3 + 
                     (1.0 - bifurcation) * 0.2)
        
        return np.clip(replay_prob, 0.0, 1.0)
    
    def predict_routing_dependence(self,
                                   influence_geometry: 'InfluenceGeometry',
                                   topology_metrics: 'FieldTopologyMetrics') -> float:
        """
        Predict probability of routing importance.
        
        Based on:
        - Resonance (connectivity strength)
        - User deformation (topology impact)
        - Exploration entropy (discovery potential)
        """
        resonance = influence_geometry.resonance
        deformation = topology_metrics.user_deformation
        entropy = influence_geometry.exploration_entropy
        
        # Routing dependence probability
        routing_prob = (resonance * 0.4 + 
                       deformation * 0.3 + 
                       entropy * 0.3)
        
        return np.clip(routing_prob, 0.0, 1.0)
    
    def predict_coherence_stabilization(self,
                                       influence_geometry: 'InfluenceGeometry',
                                       topology_metrics: 'FieldTopologyMetrics') -> float:
        """
        Predict probability of coherence emergence.
        
        Based on:
        - Current coherence
        - Stability landscape
        - Low entropy (ordered structure)
        """
        coherence = influence_geometry.coherence
        stability = topology_metrics.stability_landscape
        entropy = topology_metrics.global_entropy
        
        # Coherence stabilization probability
        coherence_prob = (coherence * 0.5 + 
                        stability * 0.3 + 
                        (1.0 - entropy) * 0.2)
        
        return np.clip(coherence_prob, 0.0, 1.0)
    
    def compute_structural_probability(self,
                                      attractor_prob: float,
                                      replay_prob: float,
                                      routing_prob: float,
                                      coherence_prob: float) -> float:
        """
        Compute overall structural probability P(topology stabilization).
        
        Weighted combination of individual predictions.
        """
        weights = np.array([0.3, 0.3, 0.2, 0.2])
        probs = np.array([attractor_prob, replay_prob, routing_prob, coherence_prob])
        structural_prob = np.dot(weights, probs)
        return np.clip(structural_prob, 0.0, 1.0)
    
    def predict_field_evolution(self,
                               user_id: str,
                               influence_geometry: 'InfluenceGeometry',
                               topology_metrics: 'FieldTopologyMetrics',
                               horizon_seconds: int = 3600) -> FieldPrediction:
        """
        Complete field prediction pipeline.
        
        Predicts all field metrics and computes confidence.
        """
        # Predict individual components
        attractor_prob = self.predict_attractor_formation(influence_geometry, topology_metrics)
        replay_prob = self.predict_replay_persistence(influence_geometry, topology_metrics)
        routing_prob = self.predict_routing_dependence(influence_geometry, topology_metrics)
        coherence_prob = self.predict_coherence_stabilization(influence_geometry, topology_metrics)
        
        # Compute structural probability
        structural_prob = self.compute_structural_probability(
            attractor_prob, replay_prob, routing_prob, coherence_prob
        )
        
        # Compute confidence
        prediction = FieldPrediction(
            attractor_formation=attractor_prob,
            replay_persistence=replay_prob,
            routing_dependence=routing_prob,
            coherence_stabilization=coherence_prob,
            structural_probability=structural_prob,
            confidence=structural_prob,  # Initial confidence = structural probability
            realization_horizon=horizon_seconds
        )
        
        # Store in history
        if user_id not in self.prediction_history:
            self.prediction_history[user_id] = []
        self.prediction_history[user_id].append(prediction)
        
        # Keep history manageable
        if len(self.prediction_history[user_id]) > 100:
            self.prediction_history[user_id] = self.prediction_history[user_id][-50:]
        
        logger.debug(f"🔮 Field prediction for {user_id}: "
                    f"A={attractor_prob:.3f}, R={replay_prob:.3f}, "
                    f"RT={routing_prob:.3f}, C={coherence_prob:.3f}, "
                    f"S={structural_prob:.3f}")
        
        return prediction


class PredictiveCreditEngine:
    """
    Main engine for predictive thermodynamic credit assignment.
    
    Orchestrates:
    - Field prediction
    - Confidence dynamics
    - Resource state management
    - Settlement and decay
    """
    
    def __init__(self, engine_id: str = "predictive_credit"):
        """Initialize predictive credit engine."""
        self.engine_id = engine_id
        
        # Sub-engines
        self.field_prediction_engine = FieldPredictionEngine()
        
        # Confidence dynamics tracking
        self.confidence_dynamics: Dict[str, ConfidenceDynamics] = {}
        
        # Resource state tracking
        self.resource_states: Dict[str, List['PredictedResourceState']] = {}
        
        # Configuration
        self.confidence_activation_threshold = 0.5
        self.stability_settlement_threshold = 0.7
        self.decay_confidence_threshold = 0.2

        # Emergent κ / projection saturation (internal stocks, not wallet balances)
        self.kappa_0: float = 0.35
        self.projection_saturation_scale: float = 0.01
        self.projected_stock_decay: float = 0.015
        self._projected_hat: Dict[str, Dict[str, float]] = {}
        self.resistance_registry = ProjectionResistanceRegistry()
        self._ledger_settled: float = 0.0
        self._ledger_projected: float = 0.0
        
        logger.info(f"💎 Predictive Credit Engine initialized: {engine_id}")
    
    def estimate_future_resources(self,
                                 user_id: str,
                                 influence_geometry: 'InfluenceGeometry',
                                 topology_metrics: 'FieldTopologyMetrics',
                                 horizon_seconds: int = 3600,
                                 visibility_boost: float = 0.0,
                                 resistance_context: Optional[ProjectionResistanceContext] = None,
                                 auto_temporal_wave: bool = True) -> Dict[str, Any]:
        """
        Estimate future resources based on field prediction.
        
        R^(u,t+τ) = E[R_{t+τ} | Φ_t]
        
        Returns estimated MCCC, Fuel, Gas for this tick (damped increments), plus
        diagnostics. Structural probability drives raw ΔΦ; emergent κ damps using
        internal projected stocks so projection cannot linearly outrun topology.

        visibility_boost biases *routing exposure only* and must not feed Γ.

        resistance_context scopes bankruptcy memory to cluster/genre/region/wave so
        collective hallucination raises κ regionally, not only per user.
        """
        uid = str(user_id)
        ctx = resistance_context or ProjectionResistanceContext(user_id=uid)
        if str(ctx.user_id) != uid:
            ctx = replace(ctx, user_id=uid)
        if auto_temporal_wave and ctx.temporal_wave is None:
            ctx = ctx.with_defaults(temporal_wave=current_temporal_wave_id())

        field_prediction = self.field_prediction_engine.predict_field_evolution(
            user_id, influence_geometry, topology_metrics, horizon_seconds
        )

        structural = float(field_prediction.structural_probability)
        confidence = float(field_prediction.confidence)

        # Raw field deltas (avoid multiplying by Γ here — Γ is for settlement dynamics)
        scale = 0.001
        delta_mccc = structural * float(influence_geometry.creation) * scale
        delta_fuel = structural * float(influence_geometry.exploration_entropy) * scale
        delta_gas = structural * float(influence_geometry.resonance) * scale

        hat = self._projected_hat.setdefault(uid, {"mccc": 0.0, "fuel": 0.0, "gas": 0.0})
        decay = max(0.0, min(0.5, float(self.projected_stock_decay)))
        for k in hat:
            hat[k] *= 1.0 - decay

        attractor_density = float(np.clip(
            float(topology_metrics.bifurcation_pressure)
            * max(0.0, 1.0 - float(topology_metrics.stability_landscape)),
            0.0,
            1.0,
        ))
        omega = float(np.clip(
            projected_stock_vector_norm(hat["mccc"], hat["fuel"], hat["gas"])
            / max(self.projection_saturation_scale, 1e-12),
            0.0,
            1.0,
        ))
        signals = TopologyCongestionSignals.from_field_topology(
            global_entropy=float(topology_metrics.global_entropy),
            bifurcation_pressure=float(topology_metrics.bifurcation_pressure),
            attractor_density=attractor_density,
            projection_saturation=omega,
        )
        b_multi = self.resistance_registry.combined_multiplier(ctx)
        kappa = emergent_kappa(signals, self.kappa_0, b_multi)

        m0, f0, g0 = hat["mccc"], hat["fuel"], hat["gas"]
        hat["mccc"] = step_projected_scalar(m0, delta_mccc, kappa)
        hat["fuel"] = step_projected_scalar(f0, delta_fuel, kappa)
        hat["gas"] = step_projected_scalar(g0, delta_gas, kappa)

        inc_m = hat["mccc"] - m0
        inc_f = hat["fuel"] - f0
        inc_g = hat["gas"] - g0
        self._ledger_projected += max(0.0, inc_m + inc_f + inc_g)

        routing = visibility_routing_exposure(
            exploration_entropy=float(influence_geometry.exploration_entropy),
            resonance=float(influence_geometry.resonance),
            visibility_boost=float(visibility_boost),
            structural_coherence=float(influence_geometry.coherence),
        )

        res_parts = self.resistance_registry.multipliers_for_context(ctx)

        return {
            "mccc": inc_m,
            "fuel": inc_f,
            "gas": inc_g,
            # Prefer structural_probability for UI; keep confidence for internal/ops only.
            "structural_probability": structural,
            "confidence": confidence,
            "kappa": kappa,
            "projection_saturation": omega,
            "topology_phase": topology_metrics.get_system_phase(),
            "public_routing_surface": routing,
            "_internal_field": {
                "entropy_pressure": signals.entropy_pressure,
                "bifurcation_pressure": signals.bifurcation_pressure,
                "attractor_density": signals.attractor_density,
                "projection_saturation_signal": signals.projection_saturation,
                "projected_hat": dict(hat),
                "bankruptcy_multiplier_effective": b_multi,
                "bankruptcy_multipliers_by_scope": res_parts,
                "resistance_context": {
                    "user_id": ctx.user_id,
                    "cluster_id": ctx.cluster_id,
                    "genre": ctx.genre,
                    "topology_region": ctx.topology_region,
                    "temporal_wave": ctx.temporal_wave,
                },
                "resource_phase_hat": tensor_from_internal_projected_hat(hat).as_nested_dict(),
            },
        }

    def observe_topology_outcome(
        self,
        user_id: str,
        predicted_stability: float,
        observed_stability: float,
        resistance_context: Optional[ProjectionResistanceContext] = None,
    ) -> float:
        """Record failed coherence; returns user-scope failure EWMA after update."""
        uid = str(user_id)
        ctx = resistance_context or ProjectionResistanceContext(user_id=uid)
        if str(ctx.user_id) != uid:
            ctx = replace(ctx, user_id=uid)
        if ctx.temporal_wave is None:
            ctx = ctx.with_defaults(temporal_wave=current_temporal_wave_id())
        self.resistance_registry.observe_failure(ctx, predicted_stability, observed_stability)
        return self.resistance_registry.failure_ewma("user", uid)

    def record_settlement_volume(self, settled_amount: float) -> None:
        """Accumulate settled resources for Σ = R_settled / R_projected diagnostics."""
        self._ledger_settled += max(0.0, float(settled_amount))

    def get_settlement_efficiency(self) -> Optional[float]:
        return settlement_efficiency(self._ledger_settled, self._ledger_projected)

    def get_projection_headroom(self, user_id: str) -> Dict[str, float]:
        """Snapshot of internal projected saturation stocks (ops / sims; not for UI scores)."""
        return dict(self._projected_hat.get(str(user_id), {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}))
    
    def create_predicted_resource_state(self,
                                       user_id: int,
                                       track_id: Optional[int],
                                       estimated_resources: Dict[str, float],
                                       field_prediction: FieldPrediction) -> 'PredictedResourceState':
        """
        Create a new PredictedResourceState record.
        
        This should be called from the database layer.
        Returns the model instance (not yet committed to DB).
        """
        from blockchain_models import PredictedResourceState
        
        predicted_state = PredictedResourceState(
            user_id=user_id,
            track_id=track_id,
            potential_mccc=estimated_resources['mccc'],
            potential_fuel=estimated_resources['fuel'],
            potential_gas=estimated_resources['gas'],
            confidence=field_prediction.confidence,
            structural_probability=field_prediction.structural_probability,
            realization_horizon=field_prediction.realization_horizon,
            predicted_attractor_formation=field_prediction.attractor_formation,
            predicted_replay_persistence=field_prediction.replay_persistence,
            predicted_routing_dependence=field_prediction.routing_dependence,
            predicted_coherence_stabilization=field_prediction.coherence_stabilization,
            state='potential'
        )
        
        return predicted_state
    
    def update_confidence_dynamics(self,
                                   user_id: str,
                                   observed_stability: float,
                                   predicted_stability: float) -> ConfidenceDynamics:
        """
        Update confidence dynamics based on observation.
        """
        if user_id not in self.confidence_dynamics:
            # Initialize with default dynamics
            self.confidence_dynamics[user_id] = ConfidenceDynamics(
                user_id=user_id,
                current_confidence=predicted_stability,
                confidence_velocity=0.0,
                confidence_acceleration=0.0
            )
        
        # Update dynamics
        updated_dynamics = self.confidence_dynamics[user_id].update_confidence(
            observed_stability, predicted_stability
        )
        self.confidence_dynamics[user_id] = updated_dynamics
        
        return updated_dynamics
    
    def process_settlement(self,
                          predicted_state: 'PredictedResourceState',
                          current_stability: float,
                          resistance_context: Optional[ProjectionResistanceContext] = None) -> bool:
        """
        Process settlement of predicted resources.
        
        Returns True if settlement occurred.
        """
        uid = str(predicted_state.user_id)
        ctx = resistance_context or ProjectionResistanceContext(user_id=uid)
        if str(ctx.user_id) != uid:
            ctx = replace(ctx, user_id=uid)
        if ctx.temporal_wave is None:
            ctx = ctx.with_defaults(temporal_wave=current_temporal_wave_id())

        # Update confidence based on observed stability
        confidence_dynamics = self.update_confidence_dynamics(
            uid,
            current_stability,
            predicted_state.structural_probability
        )
        
        # Update confidence in predicted state
        predicted_state.update_confidence(confidence_dynamics.current_confidence)
        
        # Attempt settlement
        settled = predicted_state.settle(self.stability_settlement_threshold)
        
        if settled:
            try:
                settled_amt = float(
                    getattr(predicted_state, "settled_mccc", 0.0)
                    + getattr(predicted_state, "settled_fuel", 0.0)
                    + getattr(predicted_state, "settled_gas", 0.0)
                )
                self.record_settlement_volume(settled_amt)
            except Exception:
                logger.debug("Settlement volume ledger skipped (model shape)", exc_info=True)
            self.resistance_registry.relieve_success(ctx, rate=0.02)
            logger.info(f"💎 Settled resources for user {predicted_state.user_id}: "
                       f"M={predicted_state.settled_mccc:.6f}, "
                       f"F={predicted_state.settled_fuel:.6f}, "
                       f"G={predicted_state.settled_gas:.6f}")
        else:
            self.observe_topology_outcome(
                uid,
                float(getattr(predicted_state, "structural_probability", 0.0) or 0.0),
                float(current_stability),
                resistance_context=ctx,
            )
        
        return settled
    
    def process_activation(self,
                           predicted_state: 'PredictedResourceState') -> bool:
        """
        Process activation of potential resources.
        
        Returns True if activation occurred.
        """
        activated = predicted_state.activate(self.confidence_activation_threshold)
        
        if activated:
            logger.info(f"⚡ Activated resources for user {predicted_state.user_id}: "
                       f"M={predicted_state.active_mccc:.6f}, "
                       f"F={predicted_state.active_fuel:.6f}, "
                       f"G={predicted_state.active_gas:.6f}")
        
        return activated
    
    def process_decay(self,
                     predicted_state: 'PredictedResourceState',
                     reason: str = 'low_confidence') -> None:
        """
        Process decay of predicted resources.
        """
        if predicted_state.confidence < self.decay_confidence_threshold:
            predicted_state.decay(reason)
            logger.info(f"📉 Decayed resources for user {predicted_state.user_id}: "
                       f"reason={reason}, "
                       f"decay_rate={predicted_state.decay_rate:.3f}")
    
    def get_user_effective_resources(self, user_id: int) -> Dict[str, float]:
        """
        Get effective resources for a user.
        
        R_effective = R_settled + Γ · R_active
        """
        from blockchain_models import PredictedResourceState
        
        # Get all predicted states for user
        predicted_states = PredictedResourceState.query.filter_by(user_id=user_id).all()
        
        total_effective_mccc = 0.0
        total_effective_fuel = 0.0
        total_effective_gas = 0.0
        
        for state in predicted_states:
            effective = state.get_effective_resources()
            total_effective_mccc += effective['mccc']
            total_effective_fuel += effective['fuel']
            total_effective_gas += effective['gas']
        
        return {
            'mccc': total_effective_mccc,
            'fuel': total_effective_fuel,
            'gas': total_effective_gas,
            'total': total_effective_mccc + total_effective_fuel + total_effective_gas
        }
    
    def bootstrap_new_user(self,
                          user_id: int,
                          influence_geometry: 'InfluenceGeometry',
                          topology_metrics: 'FieldTopologyMetrics') -> 'PredictedResourceState':
        """
        Bootstrap a new user with predicted resources.
        
        This is the critical function that enables:
        - New user bootstrap
        - Early creator activation
        - Anti-zero-state deadlock
        """
        # Estimate future resources
        estimated_resources = self.estimate_future_resources(
            str(user_id), influence_geometry, topology_metrics
        )
        
        # Get field prediction
        field_prediction = self.field_prediction_engine.predict_field_evolution(
            str(user_id), influence_geometry, topology_metrics
        )
        
        # Create predicted resource state
        predicted_state = self.create_predicted_resource_state(
            user_id=user_id,
            track_id=None,
            estimated_resources=estimated_resources,
            field_prediction=field_prediction
        )
        
        logger.info(f"🚀 Bootstrapped new user {user_id} with predicted resources: "
                   f"M={estimated_resources['mccc']:.6f}, "
                   f"F={estimated_resources['fuel']:.6f}, "
                   f"G={estimated_resources['gas']:.6f}, "
                   f"Γ={estimated_resources['confidence']:.3f}")
        
        return predicted_state


# Global predictive credit engine
_predictive_credit_engine = None


def get_predictive_credit_engine(engine_id: str = "predictive_credit") -> PredictiveCreditEngine:
    """Get global predictive credit engine."""
    global _predictive_credit_engine
    if _predictive_credit_engine is None:
        _predictive_credit_engine = PredictiveCreditEngine(engine_id)
    return _predictive_credit_engine


def estimate_user_future_resources(user_id: str,
                                    influence_geometry: 'InfluenceGeometry',
                                    topology_metrics: 'FieldTopologyMetrics',
                                    horizon_seconds: int = 3600,
                                    visibility_boost: float = 0.0,
                                    resistance_context: Optional[ProjectionResistanceContext] = None,
                                    auto_temporal_wave: bool = True) -> Dict[str, Any]:
    """Estimate future resources for a user."""
    engine = get_predictive_credit_engine()
    return engine.estimate_future_resources(
        user_id,
        influence_geometry,
        topology_metrics,
        horizon_seconds,
        visibility_boost,
        resistance_context,
        auto_temporal_wave,
    )


def bootstrap_user_with_predicted_resources(user_id: int,
                                           influence_geometry: 'InfluenceGeometry',
                                           topology_metrics: 'FieldTopologyMetrics') -> 'PredictedResourceState':
    """Bootstrap a new user with predicted resources."""
    engine = get_predictive_credit_engine()
    return engine.bootstrap_new_user(user_id, influence_geometry, topology_metrics)


def get_user_effective_resources(user_id: int) -> Dict[str, float]:
    """Get effective resources for a user."""
    engine = get_predictive_credit_engine()
    return engine.get_user_effective_resources(user_id)
