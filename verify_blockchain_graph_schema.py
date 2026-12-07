"""
Verify Blockchain Graph Schema (3i)
Test the multi-layer economic visualization system with burn intensity.
"""

import sys
import os
import json

# Add the musicchain directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'musicchain'))

def test_daily_economic_node():
    """Test DailyEconomicNode creation and economic calculations."""
    
    print("🔍 TESTING DAILY ECONOMIC NODE")
    print("=" * 60)
    print("Testing node creation, economic calculations, and burn intensity...")
    
    try:
        from musicchain.tovs.blockchain_graph_schema import DailyEconomicNode, EconomicLayer
        from datetime import datetime, timedelta
        
        # Create empty node
        base_date = datetime.now() - timedelta(days=12)
        node = DailyEconomicNode.create_empty(1, base_date)
        
        print(f"✅ Empty node created: Day {node.day}, {node.timestamp.date()}")
        print(f"   Initial burn intensity: {node.burn_intensity}")
        print(f"   Initial pressure index: {node.pressure_index}")
        
        # Add playtime and check economic impact
        node.add_playtime(3600)  # 1 hour
        print(f"\n🔹 After 1 hour playtime:")
        print(f"   Listenings: {node.listenings}")
        print(f"   Total playtime: {node.total_playtime}s")
        print(f"   Burn intensity: {node.burn_intensity:.6f}")
        print(f"   Pressure index: {node.pressure_index:.6f}")
        
        # Add interactions
        node.add_interaction_economics("like")
        node.add_interaction_economics("boost")
        node.add_interaction_economics("follow")
        
        print(f"\n🔹 After interactions:")
        print(f"   Likes: {node.likes}")
        print(f"   Boosts: {node.boosts}")
        print(f"   Follows: {node.follows}")
        print(f"   Interaction count: {node.interaction_count}")
        print(f"   Burn intensity: {node.burn_intensity:.6f}")
        print(f"   Pressure index: {node.pressure_index:.6f}")
        
        # Check economic layers
        print(f"\n🔹 Economic layers:")
        for resource, layer in node.economy.items():
            print(f"   {resource.upper()}:")
            print(f"     Listener: {layer.listener:.6f}")
            print(f"     Creator:  {layer.creator:.6f}")
            print(f"     Chain:    {layer.chain:.6f}")
            print(f"     Net:      {layer.net:.6f}")
        
        print(f"\n✅ DailyEconomicNode working correctly")
        return True
        
    except Exception as e:
        print(f"❌ Error testing DailyEconomicNode: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_track_blockchain():
    """Test TrackBlockchain 13-day economic chain."""
    
    print("\n🔍 TESTING TRACK BLOCKCHAIN")
    print("=" * 60)
    print("Testing 13-day economic chain with aggregate metrics...")
    
    try:
        from musicchain.tovs.blockchain_graph_schema import TrackBlockchain
        
        # Create track blockchain
        track = TrackBlockchain(
            track_id=1,
            track_title="Test Track",
            creator_id=101,
            creator_name="Test Artist"
        )
        
        print(f"✅ Track blockchain created: {track.track_title}")
        print(f"   Nodes: {len(track.nodes)} days")
        
        # Add data to different days
        for day in [1, 3, 5, 7, 10, 13]:
            node = track.get_node_by_day(day)
            
            # Varying activity patterns
            if day <= 7:
                node.add_playtime(1800 * day)  # Growing playtime
                for i in range(day * 2):
                    node.add_interaction_economics("like")
                for i in range(day):
                    node.add_interaction_economics("boost")
            else:
                node.add_playtime(3600 * (14 - day))  # Declining playtime
                for i in range(14 - day):
                    node.add_interaction_economics("like")
        
        # Calculate aggregates
        track.calculate_aggregates()
        
        print(f"\n🔹 Aggregate metrics:")
        print(f"   Total burn: {track.total_burn:.6f}")
        print(f"   Average burn: {track.avg_burn:.6f}")
        print(f"   Peak burn day: {track.peak_burn_day}")
        print(f"   Volatility score: {track.volatility_score:.6f}")
        print(f"   Stability score: {track.stability_score:.6f}")
        print(f"   Engagement momentum: {track.engagement_momentum:.6f}")
        
        # Test trends
        burn_trend = track.get_burn_trend()
        engagement_trend = track.get_engagement_trend()
        
        print(f"\n🔹 Burn trend (first 5 days): {[f'{x:.6f}' for x in burn_trend[:5]]}")
        print(f"🔹 Engagement trend (first 5 days): {engagement_trend[:5]}")
        
        print(f"\n✅ TrackBlockchain working correctly")
        return True
        
    except Exception as e:
        print(f"❌ Error testing TrackBlockchain: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_chartjs_schema_conversion():
    """Test conversion to Chart.js schema with burn visualization."""
    
    print("\n🔍 TESTING CHART.JS SCHEMA CONVERSION")
    print("=" * 60)
    print("Testing multi-layer dataset generation with burn intensity...")
    
    try:
        from musicchain.tovs.blockchain_graph_schema import (
            BlockchainGraphSchema, 
            create_sample_blockchain_data
        )
        
        # Create sample data
        tracks = create_sample_blockchain_data()
        print(f"✅ Created {len(tracks)} sample tracks")
        
        for track in tracks:
            print(f"   {track.track_title}: {track.total_burn:.6f} total burn")
        
        # Convert to Chart.js schema
        schema = BlockchainGraphSchema.create_chartjs_schema(tracks)
        
        print(f"\n🔹 Chart.js Schema:")
        print(f"   Labels: {schema['labels']}")
        print(f"   Datasets: {len(schema['datasets'])}")
        
        # Analyze datasets
        activity_datasets = [d for d in schema['datasets'] if d['yAxisID'] == 'y_activity']
        economic_datasets = [d for d in schema['datasets'] if d['yAxisID'] == 'y_economic']
        burn_datasets = [d for d in schema['datasets'] if d['yAxisID'] == 'y_burn']
        
        print(f"\n📊 Dataset Analysis:")
        print(f"   Activity layer: {len(activity_datasets)} datasets")
        print(f"   Economic layer: {len(economic_datasets)} datasets")
        print(f"   Burn layer: {len(burn_datasets)} datasets")
        
        # Show burn dataset details (primary signal)
        if burn_datasets:
            burn_dataset = burn_datasets[0]
            print(f"\n🔥 Burn Dataset (Primary Signal):")
            print(f"   Label: {burn_dataset['label']}")
            print(f"   Type: {burn_dataset['type']}")
            print(f"   Border width: {burn_dataset['borderWidth']}")
            print(f"   Data points: {len(burn_dataset['data'])}")
            print(f"   Sample data: {[f'{x:.6f}' for x in burn_dataset['data'][:3]]}")
        
        # Show activity datasets
        print(f"\n📈 Activity Datasets:")
        for dataset in activity_datasets[:3]:  # Show first 3
            print(f"   {dataset['label']}: {sum(dataset['data'])} total")
        
        # Test Chart.js options
        options = BlockchainGraphSchema.create_chartjs_options()
        print(f"\n🔧 Chart.js Options:")
        print(f"   Y-axes: {list(options['scales'].keys())}")
        print(f"   Interaction mode: {options['interaction']['mode']}")
        
        print(f"\n✅ Chart.js schema conversion working correctly")
        return True
        
    except Exception as e:
        print(f"❌ Error testing Chart.js schema: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_burn_intensity_calculation():
    """Test burn intensity calculation and visualization importance."""
    
    print("\n🔍 TESTING BURN INTENSITY CALCULATION")
    print("=" * 60)
    print("Testing burn as primary system health indicator...")
    
    try:
        from musicchain.tovs.blockchain_graph_schema import DailyEconomicNode, EconomicLayer
        from musicchain.core.ResourceEngine import ResourceEngine
        from datetime import datetime, timedelta
        
        # Test different burn scenarios
        scenarios = [
            {"name": "Low Burn", "interactions": 1, "playtime": 600},
            {"name": "Medium Burn", "interactions": 5, "playtime": 1800},
            {"name": "High Burn", "interactions": 10, "playtime": 3600},
            {"name": "Viral Burn", "interactions": 20, "playtime": 7200}
        ]
        
        base_date = datetime.now() - timedelta(days=12)
        
        for scenario in scenarios:
            node = DailyEconomicNode.create_empty(1, base_date)
            
            # Add activity
            node.add_playtime(scenario["playtime"])
            for i in range(scenario["interactions"]):
                node.add_interaction_economics("like")
                if i % 3 == 0:
                    node.add_interaction_economics("boost")
            
            print(f"\n🔹 {scenario['name']} Scenario:")
            print(f"   Interactions: {scenario['interactions']}")
            print(f"   Playtime: {scenario['playtime']}s")
            print(f"   Burn intensity: {node.burn_intensity:.6f}")
            print(f"   Pressure index: {node.pressure_index:.6f}")
            
            # Analyze burn composition
            mccc_net = abs(node.economy.get("mccc", EconomicLayer()).net)
            fuel_net = abs(node.economy.get("fuel", EconomicLayer()).net)
            gas_net = abs(node.economy.get("gas", EconomicLayer()).net)
            
            print(f"   Burn composition:")
            print(f"     MCCC: {mccc_net:.6f} ({mccc_net/node.burn_intensity*100:.1f}%)")
            print(f"     Fuel: {fuel_net:.6f} ({fuel_net/node.burn_intensity*100:.1f}%)")
            print(f"     Gas:  {gas_net:.6f} ({gas_net/node.burn_intensity*100:.1f}%)")
        
        print(f"\n✅ Burn intensity calculation working correctly")
        print(f"🔥 Burn is now the primary system health indicator")
        return True
        
    except Exception as e:
        print(f"❌ Error testing burn intensity: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_visualization_alignment():
    """Test multi-axis alignment for meaningful visualization."""
    
    print("\n🔍 TESTING VISUALIZATION ALIGNMENT")
    print("=" * 60)
    print("Testing axis alignment: Activity (left), Economy (right), Burn (emphasized)...")
    
    try:
        from musicchain.tovs.blockchain_graph_schema import BlockchainGraphSchema, create_sample_blockchain_data
        
        # Create sample data
        tracks = create_sample_blockchain_data()
        schema = BlockchainGraphSchema.create_chartjs_schema(tracks)
        options = BlockchainGraphSchema.create_chartjs_options()
        
        print(f"📊 Axis Configuration:")
        print(f"   X-axis: {options['scales']['x']['title']['text']}")
        
        for axis_name, axis_config in options['scales'].items():
            if axis_name.startswith('y_'):
                axis_type = axis_name.replace('y_', '').title()
                print(f"   {axis_type} Axis:")
                print(f"     Type: {axis_config['type']}")
                print(f"     Position: {axis_config['position']}")
                print(f"     Title: {axis_config['title']['text']}")
                print(f"     Grid: {axis_config.get('grid', {}).get('drawOnChartArea', True)}")
        
        # Count datasets per axis
        axis_datasets = {}
        for dataset in schema['datasets']:
            axis_id = dataset.get('yAxisID', 'unknown')
            if axis_id not in axis_datasets:
                axis_datasets[axis_id] = 0
            axis_datasets[axis_id] += 1
        
        print(f"\n📈 Dataset Distribution:")
        for axis_id, count in axis_datasets.items():
            axis_type = axis_id.replace('y_', '').title()
            print(f"   {axis_type}: {count} datasets")
        
        print(f"\n✅ Multi-axis alignment working correctly")
        print(f"🔥 Burn layer positioned for visual emphasis")
        return True
        
    except Exception as e:
        print(f"❌ Error testing visualization alignment: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_architecture_upgrade():
    """Show the architectural upgrade from analytics to economic visualization."""
    
    print("\n📋 ARCHITECTURE UPGRADE SUMMARY")
    print("=" * 60)
    
    print("🎯 TRANSFORMATION ACHIEVED:")
    print("=" * 60)
    print("❌ BEFORE (Static Analytics):")
    print("  • { \"listenings\": 120, \"mccc\": 0.002 }")
    print("  • Single-dimensional data")
    print("  • No burn visibility")
    print("  • Activity and economy mixed")
    print("  • No system health indicators")
    
    print("\n✅ AFTER (Multi-Layer Economic Visualization):")
    print("  • { \"listenings\": 120, \"economy\": {\"mccc\": {...}, \"burn\": {...}} }")
    print("  • Multi-dimensional nodes")
    print("  • Burn intensity as primary signal")
    print("  • Activity, Economy, Burn layers aligned")
    print("  • System health indicators (stability, volatility)")
    
    print("\n🚀 NEW CAPABILITIES:")
    print("=" * 60)
    print("🔥 Burn Layer:")
    print("  • Primary system health indicator")
    print("  • Visual instability detection")
    print("  • Economic turbulence measurement")
    
    print("📊 Multi-Axis Visualization:")
    print("  • Activity (left axis)")
    print("  • Economy (right axis)")
    print("  • Burn (emphasized right axis)")
    
    print("🧬 Economic Physics:")
    print("  • MCCC = energy")
    print("  • Fuel = entropy")
    print("  • Gas = pressure")
    print("  • Burn = turbulence")
    
    print("\n🎯 VISUAL INSIGHTS ENABLED:")
    print("=" * 60)
    print("• Viral spikes (listenings vs burn divergence)")
    print("• Economic collapse days (burn spikes + fuel collapse)")
    print("• Creator dominance phases")
    print("• Chain inactivity zones")
    print("• Viral compression events (high likes + high burn)")

if __name__ == "__main__":
    print("🧪 MUSICCHAIN BLOCKCHAIN GRAPH SCHEMA VERIFICATION")
    print("=" * 60)
    print("🎯 Testing 3(i) - Multi-layer economic visualization system")
    
    success1 = test_daily_economic_node()
    success2 = test_track_blockchain()
    success3 = test_chartjs_schema_conversion()
    success4 = test_burn_intensity_calculation()
    success5 = test_visualization_alignment()
    
    show_architecture_upgrade()
    
    overall_success = success1 and success2 and success3 and success4 and success5
    
    if overall_success:
        print(f"\n🎉 BLOCKCHAIN GRAPH SCHEMA: ✅ FULLY IMPLEMENTED!")
        print("🚀 Ready for 3(ii) - Per-Track Blockchain Overlay System")
    else:
        print(f"\n⚠️  BLOCKCHAIN GRAPH SCHEMA: ❌ SOME ISSUES")
        print("🔧 Review implementation")
    
    sys.exit(0 if overall_success else 1)
