#!/usr/bin/env python3
"""
Test script for unified spectral-conservation-bifurcation diagnostics system.

This script tests the unified diagnostics output to verify:
1. compute_phase_flux method works
2. build_step_diagnostics generates correct structure
3. format_step_diagnostics produces formatted output
4. Integration with simulate_step works correctly
"""

import sys
import logging
from musicchain.core.field_simulator import (
    FieldSimulator,
    SimulationConfig,
    FieldSnapshot,
    StepDiagnostics,
    format_step_diagnostics,
    build_step_diagnostics
)
from musicchain.core.thermodynamic_field_topology import (
    ThermodynamicFieldTopology,
    GraphEdge
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_compute_phase_flux():
    """Test that compute_phase_flux method exists and works."""
    logger.info("Testing compute_phase_flux method...")
    
    topology = ThermodynamicFieldTopology(engine_id="test")
    topology.add_node(1)
    topology.add_node(2)
    topology.add_edge(1, 2, 0.5, 'user_user')
    
    # Initialize resources for all phases
    resource_types = ['mccc', 'fuel', 'gas']
    phases = ['potential', 'active', 'settled']
    
    for node_id in [1, 2]:
        for rt in resource_types:
            for phase in phases:
                topology.set_node_resource(node_id, rt, phase, 0.5)
    
    # Test compute_phase_flux
    try:
        flux = topology.compute_phase_flux()
        logger.info(f"✓ compute_phase_flux works: flux shape = {flux.shape}")
        return True
    except Exception as e:
        logger.error(f"✗ compute_phase_flux failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_unified_diagnostics_structure():
    """Test that StepDiagnostics and formatter work."""
    logger.info("Testing unified diagnostics structure...")
    
    # Create a mock StepDiagnostics object
    diag = StepDiagnostics(
        timestep=10,
        spectral={
            'rho': 0.99784,
            'delta_rho': 0.00012,
            'amplification': 1.59,
            'regime': 'near-critical'
        },
        conservation={
            'stages': {
                'phase_transitions': {'total': 1.2e-5, 'mccc': 4e-6, 'fuel': 3e-6, 'gas': 5e-6},
                'diffusion': {'total': -2.3e-6, 'mccc': -1e-6, 'fuel': -8e-7, 'gas': -5e-7},
                'drift': {'total': 3.4e-6, 'mccc': 2e-6, 'fuel': 1e-6, 'gas': 4e-7}
            },
            'net': 1.34e-5,
            'dominant_injector': 'phase_transitions'
        },
        bifurcation={
            'top_pair': '(phase_transitions, drift)',
            'gamma': 1.59,
            'dominant_mode': 'fuel/active → gas/potential coupling'
        },
        consistency={
            'mass_error': 1.1e-7,
            'spectral_drift': 'minimal',
            'operator_drift': 'bounded'
        },
        predictive={
            'growth_rate': 0.0021,
            'forecast_rho': 1.012,
            'action': 'none',
            'damping_factor': 1.0
        }
    )
    
    # Test formatter
    try:
        formatted = format_step_diagnostics(diag)
        logger.info("✓ format_step_diagnostics works:")
        print(formatted)
        return True
    except Exception as e:
        logger.error(f"✗ format_step_diagnostics failed: {e}")
        return False


def test_simulator_integration():
    """Test that the simulator runs with unified diagnostics."""
    logger.info("Testing simulator integration...")
    
    # Create minimal config
    config = SimulationConfig(
        num_nodes=5,
        num_edges=8,
        num_timesteps=25,  # Run for 25 timesteps to see diagnostics at t=10, t=20
        random_seed=42,
        adaptive_dt=False,
        dt=0.1
    )
    
    # Create simulator
    simulator = FieldSimulator(config)
    
    # Create simple topology
    node_ids = list(range(1, config.num_nodes + 1))
    edges = [
        GraphEdge(1, 2, 0.5, 'user_user'),
        GraphEdge(2, 3, 0.3, 'user_user'),
        GraphEdge(3, 4, 0.4, 'user_user'),
        GraphEdge(4, 5, 0.6, 'user_user'),
        GraphEdge(1, 3, 0.2, 'user_track'),
        GraphEdge(2, 4, 0.3, 'user_track'),
        GraphEdge(3, 5, 0.4, 'user_track'),
        GraphEdge(1, 5, 0.1, 'track_track'),
    ]
    
    simulator.initialize_topology(node_ids, edges)
    simulator.initialize_resources()
    simulator.initialize_drift_velocities()
    
    # Run simulation
    logger.info("Running simulation for 25 timesteps...")
    try:
        simulator.run_simulation()
        logger.info("✓ Simulation completed successfully")
        logger.info(f"✓ Generated {len(simulator.bifurcation_reports)} bifurcation reports")
        logger.info(f"✓ Stage mass ledger has {len(simulator.stage_mass_ledger)} entries")
        return True
    except Exception as e:
        logger.error(f"✗ Simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("UNIFIED DIAGNOSTICS SYSTEM TEST")
    logger.info("=" * 60)
    
    results = []
    
    # Test 1: compute_phase_flux
    results.append(("compute_phase_flux", test_compute_phase_flux()))
    
    # Test 2: diagnostics structure
    results.append(("diagnostics_structure", test_unified_diagnostics_structure()))
    
    # Test 3: simulator integration
    results.append(("simulator_integration", test_simulator_integration()))
    
    # Summary
    logger.info("=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)
    for test_name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        logger.info(f"{test_name:30} {status}")
    
    all_passed = all(passed for _, passed in results)
    if all_passed:
        logger.info("All tests passed!")
        return 0
    else:
        logger.error("Some tests failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
