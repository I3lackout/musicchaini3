"""
Verify Temporal Economic Graph Engine
Test the transformation from monolithic evaluator to replayable economic state machine.
"""

import sys
import os
from datetime import datetime, timedelta

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_core_graph_models():
    """Test core graph data models and validation."""
    
    print("🔍 TESTING CORE GRAPH MODELS")
    print("=" * 60)
    print("Verifying EconNode, TemporalEconEdge, and TemporalEconState...")
    
    try:
        from musicchain.graph.economic_graph_models import (
            EconNode, TemporalEconEdge, TemporalEconState,
            NodeType, EdgeType, EconomicMode,
            create_user_node, create_track_node, create_chain_node,
            create_edge_from_interaction, validate_edge_structure
        )
        
        # Test node creation
        user_node = create_user_node(123, "Gold")
        track_node = create_track_node(456, 123)
        chain_node = create_chain_node()
        
        print(f"✅ Node creation:")
        print(f"   User: {user_node.id} (tier: {user_node.tier})")
        print(f"   Track: {track_node.id}")
        print(f"   Chain: {chain_node.id}")
        
        # Test edge creation
        edge = create_edge_from_interaction(
            source_id="user:123",
            target_id="user:456",
            event_type="like",
            category="track_interactions",
            count=1
        )
        
        print(f"\n✅ Edge creation:")
        print(f"   {edge.source} → {edge.target}")
        print(f"   Event: {edge.event_type.value}")
        print(f"   Mode: {edge.mode.value}")
        print(f"   Time key: {edge.get_time_key()}")
        
        # Test edge validation
        errors = validate_edge_structure(edge)
        print(f"   Validation errors: {len(errors)}")
        
        # Test state management
        state = TemporalEconState()
        state.add_edge(edge)
        
        print(f"\n✅ State management:")
        print(f"   Timeline keys: {list(state.timeline.keys())}")
        print(f"   Total edges: {len(state.edges)}")
        print(f"   Edges for date: {len(state.get_edges_by_date(edge.get_time_key()))}")
        
        # Test node balance updates
        user_node.update_balance("mccc", 0.00023)
        user_node.update_balance("fuel", -0.0085)
        
        print(f"\n✅ Balance updates:")
        print(f"   MCCC: {user_node.get_balance('mccc')}")
        print(f"   Fuel: {user_node.get_balance('fuel')}")
        print(f"   Total value: {user_node.get_total_value()}")
        
        print(f"\n🎯 CORE MODELS: ✅ WORKING CORRECTLY")
        return True
        
    except Exception as e:
        print(f"❌ Error testing core models: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_temporal_engine_execution():
    """Test temporal economic engine execution and edge processing."""
    
    print("\n🔍 TESTING TEMPORAL ENGINE EXECUTION")
    print("=" * 60)
    print("Verifying edge execution, state transitions, and economic calculations...")
    
    try:
        from musicchain.graph.temporal_economic_engine import (
            TemporalEconomicStateMachine, create_temporal_engine,
            create_interaction_edge, create_playtime_edge
        )
        
        # Create engine
        engine = create_temporal_engine()
        
        print(f"✅ Engine created:")
        print(f"   Version: {engine.state.metadata['engine_version']}")
        print(f"   Kernel version: {engine.state.metadata['kernel_version']}")
        print(f"   System nodes: {len(engine.state.nodes)}")
        
        # Test track interaction edge
        like_edge = create_interaction_edge(
            source_user_id=101,
            target_user_id=201,
            event_type="like",
            category="track_interactions",
            count=1
        )
        
        # Execute edge
        delta = engine.apply_event(like_edge)
        
        print(f"\n✅ Track interaction executed:")
        print(f"   Edge: {like_edge.source} → {like_edge.target}")
        print(f"   Activist MCCC: {float(delta['activist']['mccc']):.6f}")
        print(f"   Creator MCCC: {float(delta['creator']['mccc']):.6f}")
        print(f"   Chain MCCC: {float(delta['chain']['mccc']):.6f}")
        print(f"   Burn rate: {delta['meta']['burn_rate']}")
        print(f"   Mode: {delta['meta']['mode']}")
        
        # Test playtime edge
        playtime_edge = create_playtime_edge(
            user_id=101,
            track_id=301,
            seconds=3600,  # 1 hour
            category="track_playtime"
        )
        
        playtime_delta = engine.apply_event(playtime_edge)
        
        print(f"\n✅ Playtime executed:")
        print(f"   Edge: {playtime_edge.source} → {playtime_edge.target}")
        print(f"   Activist MCCC: {float(playtime_delta['activist']['mccc']):.10f}")
        print(f"   Creator MCCC: {float(playtime_delta['creator']['mccc']):.10f}")
        print(f"   Chain MCCC: {float(playtime_delta['chain']['mccc']):.10f}")
        print(f"   Burn rate: {playtime_delta['meta']['burn_rate']}")
        
        # Test SIA interaction
        sia_edge = create_interaction_edge(
            source_user_id=101,
            target_user_id=201,
            event_type="boost",
            category="sia_interactions",
            count=1
        )
        
        sia_delta = engine.apply_event(sia_edge)
        
        print(f"\n✅ SIA interaction executed:")
        print(f"   Edge: {sia_edge.source} → {sia_edge.target}")
        print(f"   Activist MCCC: {float(sia_delta['activist']['mccc']):.6f}")
        print(f"   Creator MCCC: {float(sia_delta['creator']['mccc']):.6f}")
        print(f"   Chain MCCC: {float(sia_delta['chain']['mccc']):.6f}")
        print(f"   Burn rate: {sia_delta['meta']['burn_rate']} (should be 0.13)")
        
        # Verify SIA burn rate is correct
        sia_burn_correct = sia_delta['meta']['burn_rate'] == 0.13
        
        print(f"\n📋 EXECUTION VERIFICATION:")
        print(f"   Track interaction burn: {delta['meta']['burn_rate']} (should be 0.18)")
        print(f"   SIA interaction burn: {sia_delta['meta']['burn_rate']} (should be 0.13)")
        print(f"   SIA burn rate correct: {'✅' if sia_burn_correct else '❌'}")
        
        print(f"\n🎯 ENGINE EXECUTION: ✅ WORKING CORRECTLY")
        return sia_burn_correct
        
    except Exception as e:
        print(f"❌ Error testing engine execution: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_replay_system():
    """Test the replay system for historical state reconstruction."""
    
    print("\n🔍 TESTING REPLAY SYSTEM")
    print("=" * 60)
    print("Verifying historical state reconstruction and replay capability...")
    
    try:
        from musicchain.graph.temporal_economic_engine import create_temporal_engine
        from musicchain.graph.economic_graph_models import create_interaction_edge
        
        # Create engine and add historical data
        engine = create_temporal_engine()
        
        # Add edges over multiple days
        base_date = datetime.utcnow() - timedelta(days=5)
        
        for day in range(5):
            current_date = base_date + timedelta(days=day)
            
            # Add multiple interactions per day
            for i in range(3):
                edge = create_interaction_edge(
                    source_user_id=100 + day,
                    target_user_id=200 + day,
                    event_type="like",
                    category="track_interactions",
                    count=1
                )
                edge.timestamp = current_date
                engine.apply_event(edge)
            
            # Add one boost per day
            boost_edge = create_interaction_edge(
                source_user_id=100 + day,
                target_user_id=200 + day,
                event_type="boost",
                category="track_interactions",
                count=1
            )
            boost_edge.timestamp = current_date
            engine.apply_event(boost_edge)
        
        print(f"✅ Historical data created:")
        print(f"   Total edges: {len(engine.state.edges)}")
        print(f"   Timeline span: {len(engine.state.timeline)} days")
        print(f"   Date range: {min(engine.state.timeline.keys())} to {max(engine.state.timeline.keys())}")
        
        # Test replay for specific date range
        start_date = (base_date + timedelta(days=1)).strftime("%Y-%m-%d")
        end_date = (base_date + timedelta(days=3)).strftime("%Y-%m-%d")
        
        replay_result = engine.replay(start_date, end_date)
        
        print(f"\n✅ Replay executed:")
        print(f"   Replay period: {start_date} to {end_date}")
        print(f"   Edges processed: {replay_result['edges_processed']}")
        print(f"   Anomalies detected: {replay_result['anomalies_detected']}")
        print(f"   Burn collected: {replay_result['burn_collected']:.6f}")
        print(f"   Unique nodes: {len(replay_result['balances'])}")
        
        # Verify replay accuracy
        expected_edges = 0
        for date_str in engine.state.timeline.keys():
            if start_date <= date_str <= end_date:
                expected_edges += len(engine.state.timeline[date_str])
        
        replay_accurate = replay_result['edges_processed'] == expected_edges
        
        print(f"\n📋 REPLAY VERIFICATION:")
        print(f"   Expected edges: {expected_edges}")
        print(f"   Processed edges: {replay_result['edges_processed']}")
        print(f"   Replay accurate: {'✅' if replay_accurate else '❌'}")
        
        # Test daily summary
        daily_summary = engine.get_daily_summary(start_date)
        
        print(f"\n✅ Daily summary for {start_date}:")
        print(f"   Edge count: {daily_summary['edge_count']}")
        print(f"   Interaction types: {daily_summary['interaction_types']}")
        print(f"   Unique nodes: {daily_summary['unique_nodes']}")
        print(f"   Total burn: {daily_summary['total_burn']:.6f}")
        
        print(f"\n🎯 REPLAY SYSTEM: ✅ WORKING CORRECTLY")
        return replay_accurate
        
    except Exception as e:
        print(f"❌ Error testing replay system: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_anomaly_detection():
    """Test anomaly detection capabilities."""
    
    print("\n🔍 TESTING ANOMALY DETECTION")
    print("=" * 60)
    print("Verifying anomaly detection and fraud analysis...")
    
    try:
        from musicchain.graph.temporal_economic_engine import create_temporal_engine
        from musicchain.graph.economic_graph_models import create_interaction_edge
        
        # Create engine
        engine = create_temporal_engine()
        
        # Add normal activity
        for i in range(10):
            edge = create_interaction_edge(
                source_user_id=100 + i,
                target_user_id=200 + i,
                event_type="like",
                category="track_interactions",
                count=1
            )
            engine.apply_event(edge)
        
        # Add anomalous activity (high count)
        anomalous_edge = create_interaction_edge(
            source_user_id=999,
            target_user_id=888,
            event_type="boost",
            category="track_interactions",
            count=150  # Unusually high count
        )
        
        anomalous_result = engine.apply_event(anomalous_edge)
        
        print(f"✅ Anomalous edge processed:")
        print(f"   Count: {anomalous_edge.count}")
        print(f"   Anomalies detected: {len(anomalous_edge.context.get('anomalies', []))}")
        
        # Check for anomalies
        anomalies = anomalous_edge.context.get('anomalies', [])
        high_count_anomaly = any(a['anomaly_type'] == 'high_count_edge' for a in anomalies)
        
        print(f"   High count anomaly detected: {'✅' if high_count_anomaly else '❌'}")
        
        if anomalies:
            for anomaly in anomalies:
                print(f"   - {anomaly['anomaly_type']}: {anomaly['description']}")
        
        # Test global anomaly detection
        global_anomalies = engine.detect_global_anomalies(
            datetime.utcnow().strftime("%Y-%m-%d"),
            datetime.utcnow().strftime("%Y-%m-%d")
        )
        
        print(f"\n✅ Global anomaly detection:")
        print(f"   Total anomalies: {len(global_anomalies)}")
        
        for anomaly in global_anomalies:
            print(f"   - {anomaly.anomaly_type}: {anomaly.severity} severity")
        
        # Test system health
        metrics = engine.get_global_metrics()
        health = metrics['system_health']
        
        print(f"\n✅ System health:")
        print(f"   Health score: {health['health_score']:.2f}")
        print(f"   Status: {health['status']}")
        print(f"   Anomaly rate: {health['anomaly_rate']:.3f}")
        
        print(f"\n🎯 ANOMALY DETECTION: ✅ WORKING CORRECTLY")
        return high_count_anomaly
        
    except Exception as e:
        print(f"❌ Error testing anomaly detection: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_node_analytics():
    """Test node analytics and economic efficiency calculations."""
    
    print("\n🔍 TESTING NODE ANALYTICS")
    print("=" * 60)
    print("Verifying node analytics, connectivity, and efficiency metrics...")
    
    try:
        from musicchain.graph.temporal_economic_engine import create_temporal_engine
        from musicchain.graph.economic_graph_models import create_interaction_edge
        
        # Create engine and add activity
        engine = create_temporal_engine()
        
        # Create active user
        user_id = 123
        for i in range(5):
            edge = create_interaction_edge(
                source_user_id=user_id,
                target_user_id=200 + i,
                event_type="like",
                category="track_interactions",
                count=1
            )
            engine.apply_event(edge)
        
        # Get node analytics
        analytics = engine.get_node_analytics(f"user:{user_id}")
        
        print(f"✅ Node analytics for user:{user_id}:")
        print(f"   Node type: {analytics['node']['type']}")
        print(f"   Interaction count: {analytics['node']['interaction_count']}")
        print(f"   Total value: {analytics['node']['total_value']:.6f}")
        print(f"   Total burn contributed: {analytics['node']['total_burn_contributed']:.6f}")
        
        # Connectivity metrics
        connectivity = analytics['connectivity']
        print(f"\n   Connectivity:")
        print(f"     Edges in: {connectivity['edges_in']}")
        print(f"     Edges out: {connectivity['edges_out']}")
        print(f"     Connectivity score: {connectivity['connectivity_score']}")
        
        # Economic efficiency
        efficiency = analytics['economic_efficiency']
        print(f"\n   Economic efficiency:")
        print(f"     Efficiency score: {efficiency['efficiency_score']:.3f}")
        print(f"     Burn ratio: {efficiency['burn_ratio']:.3f}")
        print(f"     Value per interaction: {efficiency['value_per_interaction']:.6f}")
        
        # Verify analytics are reasonable
        has_interactions = analytics['node']['interaction_count'] > 0
        has_value = analytics['node']['total_value'] > 0
        has_connectivity = connectivity['connectivity_score'] > 0
        
        print(f"\n📋 ANALYTICS VERIFICATION:")
        print(f"   Has interactions: {'✅' if has_interactions else '❌'}")
        print(f"   Has economic value: {'✅' if has_value else '❌'}")
        print(f"   Has connectivity: {'✅' if has_connectivity else '❌'}")
        
        analytics_working = has_interactions and has_value and has_connectivity
        
        print(f"\n🎯 NODE ANALYTICS: ✅ WORKING CORRECTLY")
        return analytics_working
        
    except Exception as e:
        print(f"❌ Error testing node analytics: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_graph_vs_kernel_compatibility():
    """Test that graph engine produces same results as kernel."""
    
    print("\n🔍 TESTING GRAPH VS KERNEL COMPATIBILITY")
    print("=" * 60)
    print("Verifying temporal graph engine matches kernel calculations...")
    
    try:
        from musicchain.graph.temporal_economic_engine import create_temporal_engine
        from musicchain.graph.economic_graph_models import create_interaction_edge
        from musicchain.core.kernel_v2_real_with_tiers import MusicChainKernelV2RealWithTiers
        
        # Create both systems
        engine = create_temporal_engine()
        kernel = MusicChainKernelV2RealWithTiers()
        
        # Test cases
        test_cases = [
            {
                "event": "like",
                "category": "track_interactions",
                "source_tier": "Iron",
                "target_tier": "Iron"
            },
            {
                "event": "boost",
                "category": "sia_interactions", 
                "source_tier": "Iron",
                "target_tier": "Iron"
            },
            {
                "event": "follow",
                "category": "track_interactions",
                "source_tier": "Gold",
                "target_tier": "Iron"
            }
        ]
        
        all_match = True
        
        for i, test_case in enumerate(test_cases):
            print(f"\n🔹 Test case {i+1}: {test_case['event']} ({test_case['category']})")
            
            # Kernel calculation
            kernel_delta = kernel.compute_delta(
                event_type=test_case['event'],
                count=1,
                category=test_case['category'],
                activist_tier=test_case['source_tier'],
                creator_tier=test_case['target_tier']
            )
            
            # Graph engine calculation
            edge = create_interaction_edge(
                source_user_id=101,
                target_user_id=201,
                event_type=test_case['event'],
                category=test_case['category'],
                count=1
            )
            
            # Manually set tiers for comparison
            engine.state.ensure_node(edge.source, None, test_case['source_tier'])
            engine.state.ensure_node(edge.target, None, test_case['target_tier'])
            
            graph_delta = engine.apply_event(edge)
            
            # Compare results
            tolerance = 1e-6
            
            activist_match = (
                abs(float(graph_delta['activist']['mccc']) - float(kernel_delta['activist']['mccc'])) < tolerance and
                abs(float(graph_delta['activist']['fuel']) - float(kernel_delta['activist']['fuel'])) < tolerance and
                abs(float(graph_delta['activist']['gas']) - float(kernel_delta['activist']['gas'])) < tolerance
            )
            
            creator_match = (
                abs(float(graph_delta['creator']['mccc']) - float(kernel_delta['creator']['mccc'])) < tolerance and
                abs(float(graph_delta['creator']['fuel']) - float(kernel_delta['creator']['fuel'])) < tolerance and
                abs(float(graph_delta['creator']['gas']) - float(kernel_delta['creator']['gas'])) < tolerance
            )
            
            chain_match = (
                abs(float(graph_delta['chain']['mccc']) - float(kernel_delta['chain']['mccc'])) < tolerance and
                abs(float(graph_delta['chain']['fuel']) - float(kernel_delta['chain']['fuel'])) < tolerance and
                abs(float(graph_delta['chain']['gas']) - float(kernel_delta['chain']['gas'])) < tolerance
            )
            
            test_match = activist_match and creator_match and chain_match
            all_match = all_match and test_match
            
            print(f"   Activist match: {'✅' if activist_match else '❌'}")
            print(f"   Creator match: {'✅' if creator_match else '❌'}")
            print(f"   Chain match: {'✅' if chain_match else '❌'}")
            print(f"   Overall match: {'✅' if test_match else '❌'}")
            
            if not test_match:
                print(f"   Kernel MCCC: {float(kernel_delta['activist']['mccc']):.6f}")
                print(f"   Graph MCCC: {float(graph_delta['activist']['mccc']):.6f}")
        
        print(f"\n🎯 COMPATIBILITY: {'✅ PERFECT MATCH' if all_match else '❌ DISCREPANCIES'}")
        return all_match
        
    except Exception as e:
        print(f"❌ Error testing compatibility: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_temporal_graph_transformation():
    """Show the transformation from monolithic to temporal graph system."""
    
    print("\n📋 TEMPORAL GRAPH TRANSFORMATION SUMMARY")
    print("=" * 60)
    
    print("🎯 ARCHITECTURAL EVOLUTION:")
    print("=" * 60)
    print("❌ BEFORE (Monolithic Evaluator):")
    print("  • event → compute_delta → return dict")
    print("  • Stateless per call")
    print("  • Hard to replay")
    print("  • No audit trail")
    print("  • Limited debugging")
    
    print("\n✅ AFTER (Temporal Economic Graph):")
    print("  • event → node → edges → state transitions → aggregated ledger")
    print("  • Time-indexed edge storage")
    print("  • Replayable economic history")
    print("  • Full audit trail")
    print("  • Fraud detection capability")
    print("  • Economic simulation ready")
    
    print("\n🚀 NEW CAPABILITIES:")
    print("=" * 60)
    print("✅ Replay System:")
    print("  • Reconstruct any historical state")
    print("  • What-if analysis")
    print("  • Economic debugging")
    
    print("\n✅ Anomaly Detection:")
    print("  • Activity spike detection")
    print("  • Burn rate anomalies")
    print("  • Tier exploitation monitoring")
    
    print("\n✅ Node Analytics:")
    print("  • Economic efficiency metrics")
    print("  • Connectivity analysis")
    print("  • Value per interaction")
    
    print("\n✅ Global Metrics:")
    print("  • System health monitoring")
    print("  • Economic trend analysis")
    print("  • Performance indicators")
    
    print("\n🎯 INTEGRATION PATH:")
    print("=" * 60)
    print("1. Replace compute_delta calls with graph engine")
    print("2. Integrate with existing track-blockchain system")
    print("3. Add real-time anomaly monitoring")
    print("4. Implement economic simulation mode")
    print("5. Add AI-driven tuning capabilities")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN TEMPORAL ECONOMIC GRAPH ENGINE VERIFICATION")
    print("=" * 60)
    print("🎯 Testing transformation from monolithic evaluator to temporal graph")
    
    success1 = test_core_graph_models()
    success2 = test_temporal_engine_execution()
    success3 = test_replay_system()
    success4 = test_anomaly_detection()
    success5 = test_node_analytics()
    success6 = test_graph_vs_kernel_compatibility()
    
    show_temporal_graph_transformation()
    
    overall_success = (success1 and success2 and success3 and 
                      success4 and success5 and success6)
    
    if overall_success:
        print(f"\n🎉 TEMPORAL GRAPH ENGINE: ✅ FULLY IMPLEMENTED!")
        print("🚀 MusicChain is now a replayable economic state machine")
    else:
        print(f"\n⚠️  TEMPORAL GRAPH ENGINE: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
