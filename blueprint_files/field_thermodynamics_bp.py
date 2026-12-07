"""
Field Thermodynamics API Blueprint

Phase C: Integration Layer

This module provides REST API endpoints for:
- Predictive thermodynamic credit assignment
- Field topology analysis
- Field simulation and observation
- Experiment management

These endpoints enable external systems to interact with the
thermodynamic field simulation and analysis capabilities.
"""

from flask import Blueprint, request, jsonify
import logging
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Create blueprint
field_thermodynamics_bp = Blueprint('field_thermodynamics', __name__)


# Import field thermodynamics modules
try:
    from extensions import db
    from musicchain.core.predictive_thermodynamic_credit import (
        FieldPrediction, ConfidenceDynamics, FieldPredictionEngine,
        PredictiveCreditEngine, get_predictive_credit_engine
    )
    from musicchain.core.thermodynamic_resource_projection import (
        InfluenceGeometry, FieldTopologyMetrics
    )
    from musicchain.core.thermodynamic_field_topology import (
        ThermodynamicFieldTopology, Edge, DriftVelocity
    )
    from musicchain.core.field_simulator import (
        FieldSimulator, SimulationConfig, FieldSnapshot
    )
    from musicchain.core.field_observatory import (
        FieldObservatory, RegimePersistenceAnalysis, BasinGenealogy,
        EventDetector, BasinColoring
    )
    from musicchain.core.experiment_manifest import (
        ExperimentManifest, ExperimentRegistry
    )
    from musicchain.core.thermodynamic_integration import (
        get_system_thermodynamic_summary
    )
    MODULES_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Field thermodynamics modules not available: {e}")
    MODULES_AVAILABLE = False


def _ensure_predicted_resource_table() -> None:
    """Create predicted_resource_state table if missing."""
    try:
        from blockchain_models import PredictedResourceState
        PredictedResourceState.__table__.create(bind=db.engine, checkfirst=True)
    except Exception as exc:
        logger.warning("predicted_resource_state table ensure skipped: %s", exc)


def _build_influence_geometry(data: Dict, user_id) -> InfluenceGeometry:
    """Map API influence_geometry payload to projection-layer InfluenceGeometry."""
    ig = data.get('influence_geometry') or {}
    return InfluenceGeometry(
        user_id=str(user_id),
        creation=float(ig.get('creation_persistence', ig.get('creation', 0.0))),
        persistence=float(ig.get('contribution_persistence', ig.get('persistence', 0.0))),
        resonance=float(ig.get('resonance_score', ig.get('resonance', 0.0))),
        exploration_entropy=float(ig.get('exploration_entropy', 0.0)),
        coherence=float(ig.get('coherence', 0.0)),
    )


def _build_topology_metrics(data: Dict) -> FieldTopologyMetrics:
    """Map API topology_metrics payload to projection-layer FieldTopologyMetrics."""
    tm = data.get('topology_metrics') or {}
    return FieldTopologyMetrics(
        stability_landscape=float(tm.get('stability_landscape', 0.5)),
        bifurcation_pressure=float(tm.get('bifurcation_pressure', 0.3)),
        global_entropy=float(tm.get('global_entropy', 0.4)),
        user_deformation=float(tm.get('user_deformation', 0.0)),
    )


def _geometry_from_prediction(user_id, prediction: Dict) -> InfluenceGeometry:
    """Derive minimal influence geometry when only predicted resources are supplied."""
    mccc = float(prediction.get('predicted_mccc', 0.0))
    fuel = float(prediction.get('predicted_fuel', 0.0))
    gas = float(prediction.get('predicted_gas', 0.0))
    total = mccc + fuel + gas + 1e-8
    return InfluenceGeometry(
        user_id=str(user_id),
        creation=mccc / total,
        persistence=0.5,
        resonance=gas / total,
        exploration_entropy=fuel / total,
        coherence=0.5,
    )


# ============================================================================
# Predictive Credit Assignment Endpoints
# ============================================================================

@field_thermodynamics_bp.route('/api/field/predict', methods=['POST'])
def predict_field_resources():
    """
    Predict field resources for a user based on field topology.
    
    Request body:
    {
        "user_id": int,
        "role_mixture": {
            "creator": float,
            "contributor": float,
            "fan": float
        },
        "influence_geometry": {
            "creation_persistence": float,
            "contribution_persistence": float,
            "resonance_score": float,
            "exploration_entropy": float,
            "coherence": float
        },
        "topology_metrics": {
            "stability_landscape": float,
            "bifurcation_pressure": float,
            "global_entropy": float,
            "user_deformation": float
        }
    }
    
    Returns:
    {
        "predicted_resources": {
            "mccc": float,
            "fuel": float,
            "gas": float
        },
        "confidence": {
            "mccc": float,
            "fuel": float,
            "gas": float
        },
        "prediction_metadata": {
            "timestamp": str,
            "model_version": str
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json() or {}
        user_id = data.get('user_id', 'unknown')
        influence_geometry = _build_influence_geometry(data, user_id)
        topology_metrics = _build_topology_metrics(data)

        credit_engine = get_predictive_credit_engine()
        field_prediction = credit_engine.field_prediction_engine.predict_field_evolution(
            str(user_id), influence_geometry, topology_metrics
        )
        estimates = credit_engine.estimate_future_resources(
            str(user_id), influence_geometry, topology_metrics
        )
        confidence = float(
            estimates.get('structural_probability', field_prediction.confidence)
        )

        return jsonify({
            'predicted_resources': {
                'mccc': estimates['mccc'],
                'fuel': estimates['fuel'],
                'gas': estimates['gas'],
            },
            'confidence': {
                'mccc': confidence,
                'fuel': confidence,
                'gas': confidence,
            },
            'field_prediction': {
                'attractor_formation': field_prediction.attractor_formation,
                'replay_persistence': field_prediction.replay_persistence,
                'routing_dependence': field_prediction.routing_dependence,
                'coherence_stabilization': field_prediction.coherence_stabilization,
                'structural_probability': field_prediction.structural_probability,
            },
            'prediction_metadata': {
                'timestamp': datetime.now().isoformat(),
                'model_version': '1.0',
                'kappa': estimates.get('kappa'),
                'topology_phase': estimates.get('topology_phase'),
            }
        })
    
    except Exception as e:
        logger.error(f"Error in predict_field_resources: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/credit/assign', methods=['POST'])
def assign_predictive_credit():
    """
    Assign predictive credit to a user based on field prediction.
    
    Request body:
    {
        "user_id": int,
        "prediction": {
            "predicted_mccc": float,
            "predicted_fuel": float,
            "predicted_gas": float
        },
        "confidence_threshold": float (optional, default 0.7)
    }
    
    Returns:
    {
        "assignment_result": {
            "mccc_assigned": float,
            "fuel_assigned": float,
            "gas_assigned": float,
            "confidence": float
        },
        "assignment_metadata": {
            "timestamp": str,
            "status": str
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json() or {}
        user_id = data.get('user_id')
        if user_id is None:
            return jsonify({'error': 'user_id is required'}), 400

        _ensure_predicted_resource_table()
        credit_engine = get_predictive_credit_engine()

        if data.get('influence_geometry'):
            influence_geometry = _build_influence_geometry(data, user_id)
            topology_metrics = _build_topology_metrics(data)
        else:
            prediction = data.get('prediction') or {}
            influence_geometry = _geometry_from_prediction(user_id, prediction)
            topology_metrics = _build_topology_metrics(data)

        predicted_state = credit_engine.bootstrap_new_user(
            user_id=int(user_id),
            influence_geometry=influence_geometry,
            topology_metrics=topology_metrics,
        )

        confidence_threshold = float(data.get('confidence_threshold', 0.7))
        if predicted_state.confidence >= confidence_threshold:
            credit_engine.process_activation(predicted_state)

        db.session.add(predicted_state)
        db.session.commit()

        return jsonify({
            'assignment_result': {
                'mccc_assigned': predicted_state.potential_mccc,
                'fuel_assigned': predicted_state.potential_fuel,
                'gas_assigned': predicted_state.potential_gas,
                'confidence': predicted_state.confidence,
            },
            'assignment_metadata': {
                'timestamp': datetime.now().isoformat(),
                'status': predicted_state.state,
                'predicted_state_id': predicted_state.id,
            }
        })
    
    except Exception as e:
        logger.error(f"Error in assign_predictive_credit: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/credit/settle', methods=['POST'])
def settle_predictive_credit():
    """
    Settle predictive credit when actual resources are realized.
    
    Request body:
    {
        "user_id": int,
        "actual_mccc": float,
        "actual_fuel": float,
        "actual_gas": float
    }
    
    Returns:
    {
        "settlement_result": {
            "prediction_error": {
                "mccc": float,
                "fuel": float,
                "gas"
            },
            "confidence_update": {
                "mccc": float,
                "fuel": float,
                "gas"
            },
            "settlement_metadata": {
                "timestamp": str,
                "status": str
            }
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json() or {}
        user_id = data.get('user_id')
        if user_id is None:
            return jsonify({'error': 'user_id is required'}), 400

        from blockchain_models import PredictedResourceState

        _ensure_predicted_resource_table()
        credit_engine = get_predictive_credit_engine()

        predicted_state = (
            PredictedResourceState.query.filter_by(user_id=int(user_id))
            .filter(PredictedResourceState.state.in_(['potential', 'active']))
            .order_by(PredictedResourceState.created_at.desc())
            .first()
        )
        if predicted_state is None:
            return jsonify({'error': 'No pending predicted resource state for user'}), 404

        if predicted_state.state == 'potential':
            credit_engine.process_activation(predicted_state)

        actual_mccc = float(data['actual_mccc'])
        actual_fuel = float(data['actual_fuel'])
        actual_gas = float(data['actual_gas'])
        effective = predicted_state.get_effective_resources()
        prediction_error = {
            'mccc': actual_mccc - effective['mccc'],
            'fuel': actual_fuel - effective['fuel'],
            'gas': actual_gas - effective['gas'],
        }

        current_stability = data.get('current_stability')
        if current_stability is None:
            predicted_total = predicted_state.get_total_potential()
            actual_total = actual_mccc + actual_fuel + actual_gas
            current_stability = (
                min(1.0, actual_total / (predicted_total + 1e-8))
                if predicted_total > 0 else 0.5
            )

        credit_engine.process_settlement(predicted_state, float(current_stability))
        db.session.commit()

        confidence = float(predicted_state.confidence)
        return jsonify({
            'settlement_result': {
                'prediction_error': prediction_error,
                'confidence_update': {
                    'mccc': confidence,
                    'fuel': confidence,
                    'gas': confidence,
                },
            },
            'settlement_metadata': {
                'timestamp': datetime.now().isoformat(),
                'status': predicted_state.state,
                'predicted_state_id': predicted_state.id,
            }
        })
    
    except Exception as e:
        logger.error(f"Error in settle_predictive_credit: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Field Topology Endpoints
# ============================================================================

@field_thermodynamics_bp.route('/api/field/topology/analyze', methods=['POST'])
def analyze_field_topology():
    """
    Analyze field topology from graph structure.
    
    Request body:
    {
        "nodes": [int],
        "edges": [
            {"source": int, "target": int, "weight": float}
        ],
        "resources": {
            "node_id": {
                "fuel": {
                    "potential": float,
                    "active": float,
                    "settled": float
                }
            }
        }
    }
    
    Returns:
    {
        "topology_metrics": {
            "dirichlet_energy": float,
            "laplacian_spectrum": [float],
            "num_attractors": int,
            "attractor_basins": [...]
        },
        "analysis_metadata": {
            "timestamp": str,
            "num_nodes": int,
            "num_edges": int
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json()
        
        # Create topology
        topology = ThermodynamicFieldTopology(
            nodes=data['nodes'],
            edges=[Edge(**e) for e in data['edges']]
        )
        
        # Set resources
        for node_id, resources in data.get('resources', {}).items():
            for resource_type, phases in resources.items():
                for phase, value in phases.items():
                    topology.set_node_resource(int(node_id), resource_type, phase, value)
        
        # Compute topology metrics
        dirichlet_energy = topology.compute_dirichlet_energy()
        laplacian_spectrum = topology.compute_laplacian_spectrum()
        attractors = topology.identify_attractors()
        
        return jsonify({
            'topology_metrics': {
                'dirichlet_energy': dirichlet_energy,
                'laplacian_spectrum': laplacian_spectrum[:10],  # First 10 eigenvalues
                'num_attractors': len(attractors),
                'attractor_basins': attractors
            },
            'analysis_metadata': {
                'timestamp': datetime.now().isoformat(),
                'num_nodes': len(data['nodes']),
                'num_edges': len(data['edges'])
            }
        })
    
    except Exception as e:
        logger.error(f"Error in analyze_field_topology: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/topology/drift', methods=['POST'])
def compute_drift_velocity():
    """
    Compute drift velocity field for topology.
    
    Request body:
    {
        "nodes": [int],
        "edges": [
            {"source": int, "target": int, "weight": float}
        ],
        "drift_weights": {
            "routing": float,
            "replay": float,
            "semantic": float,
            "influence": float,
            "cluster": float
        }
    }
    
    Returns:
    {
        "drift_field": {
            "edges": [
                {
                    "source": int,
                    "target": int,
                    "velocity": float
                }
            ]
        },
        "drift_metadata": {
            "timestamp": str,
            "total_flux": float
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json()
        
        # Create topology
        topology = ThermodynamicFieldTopology(
            nodes=data['nodes'],
            edges=[Edge(**e) for e in data['edges']]
        )
        
        # Set drift velocities
        drift_weights = data.get('drift_weights', {})
        topology.set_edge_drift_velocity(
            routing_weight=drift_weights.get('routing', 0.2),
            replay_weight=drift_weights.get('replay', 0.2),
            semantic_weight=drift_weights.get('semantic', 0.2),
            influence_weight=drift_weights.get('influence', 0.2),
            cluster_weight=drift_weights.get('cluster', 0.2)
        )
        
        # Compute drift flux
        drift_flux = topology.compute_drift_flux()
        
        # Extract drift velocities
        drift_edges = []
        for (source, target), drift in topology.drift_velocities.items():
            drift_edges.append({
                'source': source,
                'target': target,
                'velocity': drift.velocity
            })
        
        return jsonify({
            'drift_field': {
                'edges': drift_edges
            },
            'drift_metadata': {
                'timestamp': datetime.now().isoformat(),
                'total_flux': drift_flux
            }
        })
    
    except Exception as e:
        logger.error(f"Error in compute_drift_velocity: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Field Simulation Endpoints
# ============================================================================

@field_thermodynamics_bp.route('/api/field/simulate', methods=['POST'])
def run_field_simulation():
    """
    Run a field simulation with given configuration.
    
    Request body:
    {
        "config": {
            "num_nodes": int,
            "num_edges": int,
            "num_timesteps": int,
            "dt": float,
            "drift_routing_weight": float,
            "drift_replay_weight": float,
            "drift_semantic_weight": float,
            "drift_influence_weight": float,
            "drift_cluster_weight": float,
            "random_seed": int
        }
    }
    
    Returns:
    {
        "simulation_result": {
            "final_metrics": {
                "total_projected": float,
                "total_active": float,
                "total_settled": float,
                "dirichlet_energy": float,
                "entropy_pressure": float,
                "num_attractors": int
            },
            "snapshots": [...],
            "simulation_metadata": {
                "timestamp": str,
                "timesteps_completed": int,
                "duration_seconds": float
            }
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json()
        config_data = data['config']

        simulator, duration = _initialize_and_run_simulator(config_data)

        # Get final metrics
        final_snapshot = simulator.snapshots[-1]
        
        # Export snapshots (limit to last 50 for response)
        snapshots_data = []
        for snapshot in simulator.snapshots[-50:]:
            snapshots_data.append({
                'timestep': snapshot.timestep,
                'total_projected': snapshot.total_projected,
                'total_active': snapshot.total_active,
                'total_settled': snapshot.total_settled,
                'dirichlet_energy': snapshot.dirichlet_energy,
                'entropy_pressure': snapshot.entropy_pressure,
                'num_attractors': snapshot.num_attractors
            })
        
        return jsonify({
            'simulation_result': {
                'final_metrics': {
                    'total_projected': final_snapshot.total_projected,
                    'total_active': final_snapshot.total_active,
                    'total_settled': final_snapshot.total_settled,
                    'dirichlet_energy': final_snapshot.dirichlet_energy,
                    'entropy_pressure': final_snapshot.entropy_pressure,
                    'num_attractors': final_snapshot.num_attractors
                },
                'snapshots': snapshots_data
            },
            'simulation_metadata': {
                'timestamp': datetime.now().isoformat(),
                'timesteps_completed': simulator.current_timestep,
                'duration_seconds': duration
            }
        })
    
    except Exception as e:
        logger.error(f"Error in run_field_simulation: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Experiment Management Endpoints
# ============================================================================

@field_thermodynamics_bp.route('/api/field/experiments', methods=['POST'])
def create_experiment():
    """
    Create a new experiment manifest.
    
    Request body:
    {
        "name": str,
        "description": str,
        "config": {
            "num_nodes": int,
            "num_edges": int,
            ...
        }
    }
    
    Returns:
    {
        "experiment": {
            "manifest_id": str,
            "name": str,
            "description": str,
            "config": {...},
            "created_at": str
        }
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        data = request.get_json()
        config_data = data['config']
        
        # Create manifest
        manifest = ExperimentManifest(
            name=data['name'],
            description=data['description'],
            num_nodes=config_data['num_nodes'],
            num_edges=config_data['num_edges'],
            num_timesteps=config_data.get('num_timesteps', 500),
            dt=config_data.get('dt', 0.1),
            drift_routing_weight=config_data.get('drift_routing_weight', 0.2),
            drift_replay_weight=config_data.get('drift_replay_weight', 0.2),
            drift_semantic_weight=config_data.get('drift_semantic_weight', 0.2),
            drift_influence_weight=config_data.get('drift_influence_weight', 0.2),
            drift_cluster_weight=config_data.get('drift_cluster_weight', 0.2),
            random_seed=config_data.get('random_seed', 42)
        )
        
        # Register manifest
        registry = ExperimentRegistry()
        registry.register(manifest)
        
        return jsonify({
            'experiment': {
                'manifest_id': manifest.manifest_id,
                'name': manifest.name,
                'description': manifest.description,
                'config': manifest.to_dict(),
                'created_at': datetime.now().isoformat()
            }
        })
    
    except Exception as e:
        logger.error(f"Error in create_experiment: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/experiments', methods=['GET'])
def list_experiments():
    """
    List all registered experiments.
    
    Returns:
    {
        "experiments": [
            {
                "manifest_id": str,
                "name": str,
                "description": str,
                "created_at": str
            }
        ]
    }
    """
    if not MODULES_AVAILABLE:
        return jsonify({
            'error': 'Field thermodynamics modules not available'
        }), 503
    
    try:
        registry = ExperimentRegistry()
        experiments = registry.list_all()
        
        return jsonify({
            'experiments': [
                {
                    'manifest_id': exp.manifest_id,
                    'name': exp.name,
                    'description': exp.description,
                    'created_at': exp.created_at.isoformat()
                }
                for exp in experiments
            ]
        })
    
    except Exception as e:
        logger.error(f"Error in list_experiments: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Field Observatory & System Summary
# ============================================================================

def _initialize_and_run_simulator(config_data: Dict):
    """Shared simulator setup for simulate and observatory endpoints."""
    import time
    from musicchain.core.field_simulator import SyntheticGraphGenerator

    config = SimulationConfig(
        num_nodes=config_data['num_nodes'],
        num_edges=config_data['num_edges'],
        num_timesteps=config_data['num_timesteps'],
        dt=config_data['dt'],
        drift_routing_weight=config_data.get('drift_routing_weight', 0.2),
        drift_replay_weight=config_data.get('drift_replay_weight', 0.2),
        drift_semantic_weight=config_data.get('drift_semantic_weight', 0.2),
        drift_influence_weight=config_data.get('drift_influence_weight', 0.2),
        drift_cluster_weight=config_data.get('drift_cluster_weight', 0.2),
        random_seed=config_data.get('random_seed', 42),
    )

    simulator = FieldSimulator(config)
    node_ids, edges = SyntheticGraphGenerator.generate_random_graph(
        config.num_nodes, config.num_edges,
        config.edge_weight_mean, config.edge_weight_std,
    )
    simulator.initialize_topology(node_ids, edges)
    simulator.initialize_resources()
    simulator.initialize_drift_velocities()

    start_time = time.time()
    simulator.run_simulation()
    duration = time.time() - start_time
    return simulator, duration


@field_thermodynamics_bp.route('/api/field/observatory/analyze', methods=['POST'])
def observatory_analyze():
    """
    Run field simulation and analyze with FieldObservatory.

    Request body: same shape as /api/field/simulate (config object).
    """
    if not MODULES_AVAILABLE:
        return jsonify({'error': 'Field thermodynamics modules not available'}), 503

    try:
        data = request.get_json() or {}
        config_data = data.get('config') or data
        simulator, duration = _initialize_and_run_simulator(config_data)

        observatory = FieldObservatory(simulator)
        observatory.regimes = observatory.timeline.detect_regimes()
        observatory.transitions = observatory.timeline.detect_critical_transitions()

        final_snapshot = simulator.snapshots[-1]
        return jsonify({
            'observatory_result': {
                'final_metrics': {
                    'total_projected': final_snapshot.total_projected,
                    'total_active': final_snapshot.total_active,
                    'total_settled': final_snapshot.total_settled,
                    'dirichlet_energy': final_snapshot.dirichlet_energy,
                    'entropy_pressure': final_snapshot.entropy_pressure,
                    'num_attractors': final_snapshot.num_attractors,
                },
                'regimes': [r.to_dict() for r in observatory.regimes],
                'transitions': [t.to_dict() for t in observatory.transitions],
            },
            'analysis_metadata': {
                'timestamp': datetime.now().isoformat(),
                'timesteps_completed': simulator.current_timestep,
                'duration_seconds': duration,
                'snapshots_analyzed': len(simulator.snapshots),
            },
        })
    except Exception as e:
        logger.error(f"Error in observatory_analyze: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/track-pressure/<int:track_id>', methods=['GET'])
def track_field_pressure(track_id: int):
    """Deterministic TFPS for one track (optional ?window_end=YYYY-MM-DD as evaluation day)."""
    if not MODULES_AVAILABLE:
        return jsonify({'error': 'Field thermodynamics modules not available'}), 503

    try:
        from datetime import date as date_type

        from musicchain.core.track_field_pressure_loader import (
            compute_tfps_for_track,
            enrich_progression_with_field_pressure,
            resolve_as_of_date,
            tfps_to_response,
        )
        from routes.helpers.helpers_complete import compute_progression_json

        raw_end = request.args.get('window_end')
        eval_day = resolve_as_of_date(
            date_type.fromisoformat(raw_end) if raw_end else None
        )

        tfps = compute_tfps_for_track(db.session, track_id, as_of=eval_day)
        progression = compute_progression_json(db.session, track_id)
        pressured = enrich_progression_with_field_pressure(
            db.session, track_id, progression, window_end=eval_day
        )
        return jsonify({
            'track_id': track_id,
            'field_pressure': tfps_to_response(tfps, eval_day),
            'resources': {
                'base_mccc': pressured.get('base_mccc'),
                'base_fuel': pressured.get('base_fuel'),
                'base_gas': pressured.get('base_gas'),
                'mccc': pressured.get('mccc'),
                'fuel': pressured.get('fuel'),
                'gas': pressured.get('gas'),
            },
        })
    except Exception as e:
        logger.error(f"Error in track_field_pressure: {e}")
        return jsonify({'error': str(e)}), 500


@field_thermodynamics_bp.route('/api/field/system/summary', methods=['GET'])
def system_thermodynamic_summary():
    """System-wide thermodynamic summary from the integration layer."""
    if not MODULES_AVAILABLE:
        return jsonify({'error': 'Field thermodynamics modules not available'}), 503

    try:
        return jsonify(get_system_thermodynamic_summary())
    except Exception as e:
        logger.error(f"Error in system_thermodynamic_summary: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Health Check
# ============================================================================

@field_thermodynamics_bp.route('/api/field/health', methods=['GET'])
def health_check():
    """
    Health check endpoint for field thermodynamics API.
    
    Returns:
    {
        "status": "ok",
        "modules_available": bool,
        "timestamp": str
    }
    """
    return jsonify({
        'status': 'ok',
        'modules_available': MODULES_AVAILABLE,
        'timestamp': datetime.now().isoformat()
    })
